# Home Assistant Configuration

Personal [Home Assistant](https://www.home-assistant.io/) setup running on **HA OS**, managing lights, shutters, garden, and more across a family home — fully automated with Zigbee remotes and smart scenes.

---

## Hardware

| Category | Devices |
|----------|---------|
| **Zigbee coordinator** | ZHA via USB stick |
| **Light remotes** | Philips Hue RWL021 dimmers, IKEA STYRBAR (E2001/E2002) |
| **Gesture control** | Aqara Magic Cube |
| **Lights** | Philips Hue bulbs, IKEA TRÅDFRI, Ledvance/OSRAM |
| **Shutters** | Zigbee shutter controllers |
| **Audio** | Samsung Soundbar (living room) |
| **Monitoring** | Glances (system stats) |

---

## Integrations

| Integration | Purpose |
|-------------|---------|
| **ZHA** | All Zigbee devices (lights, remotes, shutters) with automatic OTA firmware updates via IKEA/Ledvance/Sonoff providers |
| **InfluxDB** | [Tiered metrics archive](docs/influxdb.md): raw 30 days, 5-minute means 52 weeks, 10-minute means indefinitely |
| **Glances** | HA host system monitoring (CPU, RAM, disk) |
| **Samsung Soundbar** | Media player control in the living room |
| **Google TTS** | Text-to-speech announcements |
| **Car integration** | Presence/availability tracking |
| **HACS** | Community components (`zha_toolkit`) |

---

## Automations

### 💡 Light Control
All Zigbee remotes use the [Awesome HA Blueprints](https://epmatt.github.io/awesome-ha-blueprints/) controller + hook architecture. Each remote has a **controller** automation (maps hardware ZHA events to abstract actions) and a **hook** automation (translates abstract actions to light service calls with brightness/colour stepping).

Rooms covered: entry hall, staircase, bedroom, wardrobe, living room (main + dining + secondary), kitchen, kids room (x2), office.

**Entry hall**: motion sensor triggers lights on/off automatically.

### 🪟 Shutter Control
IKEA STYRBAR remotes control motorised shutters in the living room, kids room, and office.

### 🌿 Garden
- Lights turn on at dusk, off close to midnight
- Water pump runs on a daily irrigation schedule

### 🚿 Utilities
- Hot water circulation triggered on demand, auto-off after 90 seconds
- Toilet towel heater auto-off after 1 hour

### 🎵 Morning Routine
Living room radio starts automatically when morning lights turn on.
Both soundbar and fallback speaker use the current Evropa 2 directory entry;
if Radio Browser reports "Station does not exist", verify its saved station UUID
rather than changing the playback action format or assuming the stream is down.
The automation retains 50 traces so daytime light changes do not immediately
overwrite evidence from a failed morning run.

### 🧹 Vacuum
Robot vacuum starts when either Person leaves home and both people are away,
on weekdays between 06:45 and 09:00. Unknown or unavailable presence prevents
cleaning; changing phones does not require replacing automation device IDs.

### 🎄 Seasonal
Christmas indoor and outdoor lights on/off schedules (disabled when not in use).
The indoor schedules target the living-room Zigbee plug and LEDVANCE plug:
on at 06:30/17:00, off at 08:00/23:00. The Zigbee plug remains usable while
Tuya Local is disabled; LEDVANCE requires its integration to be repaired and
re-enabled. Missing targets are reported by HA rather than silently ignored.

---

## Blueprint Setup (Awesome HA Blueprints)

The remote control automations use a two-automation pattern:

```
Physical button press
  → ZHA event (e.g. command: "on", cluster 6)
  → Controller blueprint   maps ZHA command → abstract action (button_on_short)
  → fires ahb_controller_event
  → Hook blueprint         maps action → light.turn_on / light.turn_off / brightness step
```

Blueprint files live in [`blueprints/automation/EPMatt/`](blueprints/automation/EPMatt/):

| File | Purpose |
|------|---------|
| `philips_324131092621.yaml` | Philips Hue RWL021 dimmer controller |
| `ikea_e2001_e2002_new.yaml` | IKEA STYRBAR controller |
| `light_new.yaml` | Hook – Light (local modified version, use this) |
| `light.yaml` | Original EPMatt hook (reference copy) |

After editing any blueprint: **Developer Tools → YAML → Reload Automations**.

---

## Repository Structure

```
/
├── configuration.yaml       # Main HA config (ZHA, InfluxDB, Lovelace dashboards, etc.)
├── lovelace-domov.yaml      # Domov dashboard (YAML mode, primary)
├── ui-lovelace.yaml         # Overview dashboard (YAML mode)
├── lovelace-location.yaml   # Location dashboard (YAML mode)
├── automations.yaml         # All automations (UI-managed + manual)
├── scripts.yaml             # Reusable scripts
├── scenes.yaml              # Scenes
├── groups.yaml              # Entity groups
├── customize.yaml           # Entity customizations
├── secrets.fake.yaml        # Dummy secrets for CI config validation
├── .yamllint                # yamllint style config
├── .pre-commit-config.yaml  # Pre-commit hooks (yamllint, prettier, etc.)
├── blueprints/              # Automation blueprints
│   └── automation/EPMatt/   # Awesome HA Blueprints (controller + hook)
├── glances/                 # Glances monitoring config
├── www/                     # Lovelace frontend resources
└── .github/
    ├── copilot-instructions.md          # Copilot workspace context
    ├── workflows/home-assistant.yml     # CI: yamllint + HA config check
    └── skills/                          # Copilot skills (deploy, investigate, traces)
```

Secrets are stored in `secrets.yaml` (gitignored) and referenced with `!secret` throughout.

---

## Development Workflow

- **Local machine / Copilot**: feature branch → PR → automated review
- **HA instance**: pushes UI-edited automations directly to `master` (SSH deploy key)
- Branch protection enforces PRs for all other contributors
- **Git worktrees** preferred for feature branches: `git worktree add ../ha-feature feat/my-feature master`

### Local Development Setup

**Prerequisites:** Python 3, pip, git, Node.js (for prettier)

```bash
# Install pre-commit (runs yamllint, prettier, check-yaml, etc. before every commit)
pip install pre-commit
pre-commit install

# Run all hooks manually on changed files
pre-commit run --files configuration.yaml lovelace-domov.yaml

# Run yamllint standalone
pip install yamllint
yamllint -c .yamllint .

# Focused automation regression checks (requires PyYAML and Jinja2)
python -m unittest discover -s .github/tests
```

Pre-commit hooks (`.pre-commit-config.yaml`):

| Hook | Purpose |
|------|---------|
| `check-yaml` | Validates YAML syntax |
| `yamllint` | Enforces YAML style (`.yamllint` config: 2-space indent, `---` required, unix newlines) |
| `prettier` | Formats Markdown, JSON |
| `check-json` | Validates JSON syntax |
| `detect-private-key` | Catches accidentally committed keys |
| `trailing-whitespace` | Removes trailing spaces |
| `end-of-file-fixer` | Ensures newline at end of file |

### CI Pipeline (GitHub Actions)

Every push and PR triggers `.github/workflows/home-assistant.yml`:

| Check | Status | What it does |
|-------|--------|-------------|
| **yamllint** | Required | Lints all YAML files against `.yamllint` |
| **HA stable** | Required | Runs `check_config` against pinned HA release using `secrets.fake.yaml` |
| **HA beta** | Informational | Same check against HA beta — warns about upcoming breaking changes |
| **Copilot PR review** | Auto | Reviews code changes on PRs |

`secrets.fake.yaml` provides dummy values so CI can validate `!secret` references without real credentials.

### Copilot Skills

| Skill | Purpose | Usage |
|-------|---------|-------|
| **ha-deploy** | Deploy config to HA (git pull → validate → smart reload/restart) | After merging a PR |
| **ha-investigate** | Read-only inspection of HA (logs, entities, storage, status) | Diagnosing issues |
| **analyze-ha-traces** | Analyze automation trace JSON files | When automations misbehave |

### Diagnosing broken automations

Download trace JSON files from **Settings → Automations → [automation] → Traces** and analyze with the built-in skill:

```bash
# All traces in the current directory
python .github/skills/analyze-ha-traces/analyze_trace.py .

# Specific controller + hook pair
python .github/skills/analyze-ha-traces/analyze_trace.py controller.json hook.json
```

See [`.github/skills/analyze-ha-traces/SKILL.md`](.github/skills/analyze-ha-traces/SKILL.md) for interpretation guide and known issues.

### Running skill tests

```bash
python .github/skills/analyze-ha-traces/tests/test_analyze_trace.py
```

---

## Known Issues & Fixes Applied

See [`docs/known-issues.md`](docs/known-issues.md) for a log of breaking changes encountered and the fixes applied — useful context for future updates and debugging.
