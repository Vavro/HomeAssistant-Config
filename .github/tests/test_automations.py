import unittest
from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined


ROOT = Path(__file__).resolve().parents[2]
PEOPLE = ("person.petr_vavro", "person.hanka")


class VacuumPresenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        automations = yaml.safe_load(
            (ROOT / "automations.yaml").read_text(encoding="utf-8")
        )
        vacuum = next(a for a in automations if a["id"] == "1744780129269")
        cls.template = Environment(undefined=StrictUndefined).from_string(
            vacuum["conditions"][0]["value_template"]
        )

    def allows_cleaning(self, first, second):
        states = {
            entity: value
            for entity, value in zip(PEOPLE, (first, second))
            if value is not None
        }
        rendered = self.template.render(
            has_value=lambda entity: states.get(entity, "unknown")
            not in ("unknown", "unavailable"),
            is_state=lambda entity, value: states.get(entity) == value,
        )
        return rendered.strip() == "True"

    def test_both_away_including_named_zones(self):
        for pair in (("not_home", "not_home"), ("work", "not_home"),
                     ("not_home", "work")):
            with self.subTest(pair=pair):
                self.assertTrue(self.allows_cleaning(*pair))

    def test_either_person_still_home(self):
        for pair in (("home", "not_home"), ("not_home", "home"), ("home", "home")):
            with self.subTest(pair=pair):
                self.assertFalse(self.allows_cleaning(*pair))

    def test_unknown_unavailable_or_missing_person_fails_closed(self):
        for state in ("unknown", "unavailable", None):
            for pair in ((state, "not_home"), ("not_home", state)):
                with self.subTest(pair=pair):
                    self.assertFalse(self.allows_cleaning(*pair))


if __name__ == "__main__":
    unittest.main()
