# InfluxDB metrics archive

## Purpose and history

InfluxDB supplements Home Assistant Recorder with reduced-resolution numeric
history. Recorder's hourly long-term statistics are useful, including for BMW
mileage, but do not cover every entity or attribute.

The original installation was documented as completed on April 9, 2026 in
[issue #8](https://github.com/Vavro/HomeAssistant-Config/issues/8#issuecomment-4213800659).
On December 18 the app was missing. Its disappearance could not be attributed to
an update: retained logs did not contain an uninstall event. The current backup
listings lacked the app, and a host-level search found no surviving database
files. Recovery was abandoned at the owner's request.

The replacement starts a **new archive**. It does not recover the missing
InfluxDB history or automatically import HA's surviving statistics. Historical
mileage arrays embedded in `lovelace-domov.yaml` and HA long-term statistics
remain separate.

## Components and connections

| Component | Configuration |
|---|---|
| Database app | Community **InfluxDB v1**, slug `a0d7b954_influxdb`; app version 6.0.1 at rebuild |
| Internal HTTP API | `http://a0d7b954-influxdb:8086` |
| Administration | App's **Open Web UI**, through authenticated HA ingress / Chronograf |
| HA exporter | Existing UI-managed InfluxDB integration, API version 1, database `homeassistant` |
| Glances exporter | Glances app options: enabled, API version 1, database `glances`, prefix `localhost`, interval 60 seconds |
| Grafana | Existing `Homeassistant` and `Glances` InfluxQL datasources; their UIDs are preserved |

The database app has authentication enabled, anonymous reporting disabled,
automatic boot and watchdog enabled, and automatic updates disabled. All host
port mappings are disabled, including 8086 and 8088. Clients communicate over
HA's internal app network; the administration UI uses HA ingress.

The app's `ssl: false` setting concerns the optional direct Chronograf web
interface, **not** InfluxDB API TLS. Direct web access is not exposed and no
local certificate files are required. The internal API uses HTTP; do not expose
it to untrusted networks without an appropriate TLS/access-control design.

### HA configuration

Connection settings belong in **Settings > Devices & services > InfluxDB**,
using Reconfigure when necessary. Do not put host or credentials back into
`configuration.yaml`.

The supported nonconnection options remain:

```yaml
influxdb:
  max_retries: 3
  default_measurement: state
```

There are no entity include/exclude filters. The integration exports supported
state changes, not a periodic complete snapshot of all entities. Unchanged
entities may not appear in the new archive until they change. Failed writes are
not automatically replayed from Recorder after an outage.

The March 2026 migration to the UI and December 2026 removal of YAML connection
import did **not** obsolete InfluxDB or replace it with HA-only storage.

### Accounts and secrets

| Account purpose | Permissions |
|---|---|
| HA writer | WRITE on `homeassistant` only |
| Glances writer | WRITE on `glances` only |
| `grafana` | READ on both databases |
| `copilot` diagnostic reader | READ on both databases |
| App-managed Chronograf / Kapacitor | Administrative accounts created by the app |

HA and Glances retain their existing UI-managed credentials. The HA credential
in `secrets.yaml` was synchronized with the authoritative HA UI entry during
the rebuild; the old secret value was stale.

The Grafana database password is stored as `influxdb_grafana_password` in HA's
gitignored `secrets.yaml` and in Grafana's encrypted datasource settings.
`influxdb_grafana_username` records its username. HA's corresponding secret keys
are `influxdb_homeassistant_username` and `influxdb_homeassistant_password`.
Glances credentials remain in its app options. The existing diagnostic reader
password is in `.influxdb_reader_token`; `.grafana_token` is a separate Grafana
Viewer API token, not an InfluxDB password.

Never commit these files, print their contents, or publish raw backup/API
configuration responses: those responses can contain encryption credentials.
Changing only `secrets.yaml` does not update UI-managed clients or database users;
coordinate password rotations across the database and affected clients.

## Retention and aggregation

Both `homeassistant` and `glances` use the following policies:

| Policy | Resolution | Retention | Shard duration |
|---|---|---|---|
| `autogen` (default) | Original incoming samples | 30 days | 1 day |
| `rp_5m` | Five-minute numeric means | 52 weeks (364 days) | 7 days |
| `rp_10m` | Ten-minute numeric means | Indefinite | 7 days |

The exact executable definitions are in
[`influxdb-retention.sql`](influxdb-retention.sql). Apply them through Chronograf's
administrative query interface when provisioning an **empty** replacement.
Client users and grants must also be provisioned; their passwords are
intentionally absent from the SQL file.

This is not a destructive reset script or a general migration tool. Do not drop
an existing database or blindly reapply the file: existing continuous queries
may cause errors, and `CREATE DATABASE` does not guarantee changing an existing
raw retention policy. Inspect existing policies and validate rollups before
shortening retention on a populated database.

Each database has two continuous queries:

| Query | Reads | Writes | Schedule | Recomputed window |
|---|---|---|---|---|
| `cq_5m` | `autogen` | `rp_5m` | Every 5 minutes | Previous 1 hour |
| `cq_10m` | `autogen` | `rp_10m` | Every 10 minutes | Previous 2 hours |

Both read original samples directly, avoiding an average of five-minute means.
`GROUP BY time(...), *` preserves all tag dimensions and `:MEASUREMENT`
preserves measurement names. `mean(*)` produces prefixed numeric field names:
HA's raw `value` becomes `mean_value`; Glances' `user` becomes `mean_user`.
Late samples inside the resampling window are incorporated by later executions.
Empty buckets are not filled with invented values.

InfluxDB removes expired **shard groups**, not individual points exactly at
their retention boundary. Disk usage can temporarily include an additional
shard interval and cleanup delay. Ten-minute history is intentionally
unbounded, so storage and backups still grow, but without indefinite raw data.

### What these summaries do not preserve

This recreates the documented **sample-mean** design. It is not a lossless
all-events archive:

- String/categorical fields are not retained by `mean(*)`; nonnumeric raw fields
  expire with `autogen`.
- Arithmetic means of irregular state changes are not time-weighted averages.
- Peaks, exact counter boundaries/resets and time spent in a state cannot be
  reconstructed from these means. Do not derive exact energy consumption or
  mileage increments by treating averaged counter levels as counter readings.
- There is no automatic fill-forward for a sensor that does not change, and no
  durable aggregation watermark/backfill worker.

Keep HA's existing statistics for supported cumulative metrics. More demanding
energy, occupancy or prediction calculations need an explicitly designed
type-aware aggregation rather than assuming these means provide it.

## Queries and Grafana

Unqualified measurements use `autogen`, so old raw-only dashboards show at most
the last 30 days. Choose a policy and its corresponding fields explicitly:

```sql
SELECT "value" FROM "homeassistant"."autogen"."°C"
WHERE "entity_id" = 'living_room_temperature_sensor_cf5ca3fe_temperature'
  AND time > now() - 1d;

SELECT "mean_value" FROM "homeassistant"."rp_5m"."°C"
WHERE "entity_id" = 'living_room_temperature_sensor_cf5ca3fe_temperature'
  AND time > now() - 90d;

SELECT "mean_value" FROM "homeassistant"."rp_10m"."°C"
WHERE "entity_id" = 'living_room_temperature_sensor_cf5ca3fe_temperature'
  AND time > now() - 2y;
```

The existing **Temperatures** dashboard already queries `rp_10m.mean_value`.
Its first points require a scheduled rollup and matching entity state changes.
The existing **Glances - 2022** dashboard primarily queries raw fields. Its
unchanged raw queries are limited to 30 days; older data remain queryable in
Chronograf or with explicit rollup queries, for example:

```sql
SELECT "mean_user" FROM "glances"."rp_10m"."localhost.cpu"
WHERE time > now() - 2y;
```

No automatic Grafana policy/field switching is configured. Datasource health
does not validate every panel in the legacy dashboard.

## Verification and maintenance

Run these through Chronograf's administrative query interface:

```sql
SHOW RETENTION POLICIES ON "homeassistant";
SHOW RETENTION POLICIES ON "glances";
SHOW CONTINUOUS QUERIES;
SHOW USERS;
SHOW GRANTS FOR "grafana";
SHOW GRANTS FOR "copilot";

SELECT last("value") FROM "homeassistant"."autogen"./.*/
WHERE time > now() - 15m GROUP BY "entity_id";

SELECT last("mean_value") FROM "homeassistant"."rp_5m"./.*/
WHERE time > now() - 30m GROUP BY "entity_id";

SELECT last("mean_value") FROM "homeassistant"."rp_10m"./.*/
WHERE time > now() - 30m GROUP BY "entity_id";

SELECT last("user") FROM "glances"."autogen"."localhost.cpu";
SELECT last("mean_user") FROM "glances"."rp_10m"."localhost.cpu";
```

Check HA's InfluxDB integration is **loaded**, both Grafana datasource health
checks succeed, and real raw timestamps keep advancing. After at least one
ten-minute boundary, check both rollup policies in **both** databases. Inspect
numeric field keys and compare completed buckets against the same source
window; point presence alone does not establish correct values.

Watchdog restarts an unhealthy installed app; it does not detect an uninstalled
app or prove ingestion/rollup freshness. No separate freshness-alert automation
is installed by this rebuild.

### After an outage

The CQs resample only the windows listed above. If raw writes continued while a
CQ was unavailable longer than its window, backfill the missing range before
the 30-day source retention expires. For example, with deliberately chosen UTC
boundaries:

```sql
SELECT mean(*) INTO "homeassistant"."rp_10m".:MEASUREMENT
FROM "homeassistant"."autogen"./.*/
WHERE time >= '2026-12-18T00:00:00Z' AND time < '2026-12-18T01:00:00Z'
GROUP BY time(10m), *;
```

Use the corresponding five-minute interval/policy or `glances` database as
needed. Use half-open, bucket-aligned bounds; running again overwrites the same
bucket/tag/field values rather than creating duplicate points. This aggregates
existing raw data only; it cannot recreate missed ingestion or purged samples.

## Backups and recovery

HA's automatic backup configuration includes **all installed apps**, so it
includes the new InfluxDB app without maintaining an explicit app allowlist.
Existing scheduled destination selection, encryption and three-copy retention
are preserved. Verify the **next completed backup's actual app payload** rather
than treating configuration alone as proof that a backup succeeded.

An InfluxDB app backup includes its database files, retention policies,
continuous queries, app-generated secret, Chronograf and Kapacitor data.
HA configuration backups preserve the UI integration and `secrets.yaml`;
Grafana and Glances app backups preserve their own connection settings. An HA
Recorder-only backup is not an InfluxDB backup.

Before any future uninstall or replacement:

1. Make and verify a backup containing the InfluxDB app.
2. Keep a known-good older copy outside the short rolling backup set.
3. Preserve the backup encryption key outside the backup itself.
4. Restore to a compatible **InfluxDB v1** app, then verify users, policies,
   CQs, newest data timestamps and Grafana before resuming normal operation.

The normal SSH app cannot inspect private app data. Current host storage is
`/mnt/data/supervisor/apps/data/a0d7b954_influxdb`; older HA versions used
`addons/data` instead of `apps/data`. Host SSH on port 22222 is separate from the
SSH app and was left disabled after the recovery inspection. Do not enable it
or edit `.storage` files merely to update connection settings.

## Rebuild verification record (December 18, 2026)

The rebuilt app was running with the settings above. HA configuration validation
passed before one targeted InfluxDB integration reload; no additional HA core
restart was required. Glances reconnected through its existing exporter retry
loop without an app restart.

Real HA and Glances samples arrived in `autogen`. All four scheduled CQs produced
data without a manual backfill. Three completed HA buckets per policy and one
completed Glances CPU bucket per policy were compared with direct means of the
same raw samples and matched. These are representative checks, not a claim that
every entity has changed or that every legacy Grafana panel has been checked.
Both existing Grafana datasource health checks succeeded. Account grants and
all six policy durations/defaults were read back from InfluxDB.

An initial encrypted, compressed, **InfluxDB-only** local backup was created and
its metadata checked: slug `50aac5f5`, size 1,495,040 bytes (about 1.43 MiB),
protected, with the InfluxDB app payload present. The database remained running.
This small new archive is not a forecast of mature backup sizes, and the backup
has not been test-restored. It does not replace a full HA/Grafana/Glances backup;
the existing next automatic backup is configured to include all apps across its
four selected destinations.

## Upstream references

- [HA InfluxDB integration](https://www.home-assistant.io/integrations/influxdb/)
- [Community InfluxDB v1 app](https://github.com/hassio-addons/app-influxdb)
- [App administration and backup documentation](https://github.com/hassio-addons/app-influxdb/blob/main/influxdb/DOCS.md)
- [InfluxDB downsampling and retention](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/)
- [Continuous queries, resampling and backfill](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
- [Actual YAML connection-import removal](https://github.com/home-assistant/core/pull/189851)
