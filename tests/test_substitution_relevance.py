"""Tests for matching substitution entries to the child's own timetable."""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "sph"


def _load_api(name: str):
    package = "sph_api_under_test"
    if package not in sys.modules:
        module = types.ModuleType(package)
        module.__path__ = [str(ROOT / "api")]
        sys.modules[package] = module
    full = f"{package}.{name}"
    if full in sys.modules:
        return sys.modules[full]
    spec = importlib.util.spec_from_file_location(full, ROOT / "api" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[full] = module
    spec.loader.exec_module(module)
    return module


_load_api("subjects")
substitutions = _load_api("substitutions")


def lesson(index, subject, teacher, duration=2):
    return {"index": index, "duration": duration, "subject": subject, "teacher": teacher}


def entry(stunden, klasse, fach, lehrer, art="Vertretung", vertreter="", fach_alt="", entfall=False):
    return {
        "stunden": stunden,
        "klasse": klasse,
        "fach": fach,
        "fach_alt": fach_alt,
        "lehrer": lehrer,
        "vertreter": vertreter,
        "art": art,
        "entfall": entfall,
    }


# Wednesday of a 6th grader: Ethik in lessons 5-6 instead of religion.
WEDNESDAY = [
    lesson(1, "Deu", "STUM"),
    lesson(3, "Math", "FERR"),
    lesson(5, "Ethik", "KLAN"),
]


class SubstitutionRelevanceTest(unittest.TestCase):
    def test_other_religion_group_is_dropped(self):
        result = substitutions.relevant_entries(
            [entry([5, 6], "06a, 06d, 06c, 06b", "Katholische Religion", "KRAE", "Betreuung", "BIRK")],
            WEDNESDAY,
            "06b",
        )
        self.assertEqual(result, [])

    def test_year_wide_entry_without_own_lesson_is_dropped(self):
        result = substitutions.relevant_entries(
            [entry([8, 9], "09a, 08a, 08b, 07a, Q1/2", "PEC7", "TROE", "Entfall", entfall=True)],
            WEDNESDAY,
            "08b",
        )
        self.assertEqual(result, [])

    def test_room_change_of_own_lesson_is_kept_without_subject_change(self):
        result = substitutions.relevant_entries(
            [entry([1], "08b", "Chemie", "PRIB", "Raumvertretung", "PRIB")],
            [lesson(1, "Chem", "PRIB", duration=1)],
            "08b",
        )
        self.assertEqual(len(result), 1)
        self.assertFalse(result[0]["fachwechsel"])
        self.assertEqual(result[0]["plan_fach"], "Chem")

    def test_subject_change_is_detected_via_regular_teacher(self):
        result = substitutions.relevant_entries(
            [entry([3, 4], "06b", "Englisch", "FERR", vertreter="KOEN")],
            WEDNESDAY,
            "06b",
        )
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]["fachwechsel"])

    def test_cancellation_is_never_a_subject_change(self):
        result = substitutions.relevant_entries(
            [entry([1, 2], "06b", "Deutsch", "STUM", "Entfall", entfall=True)],
            WEDNESDAY,
            "06b",
        )
        self.assertEqual(len(result), 1)
        self.assertFalse(result[0]["fachwechsel"])

    def test_extra_lesson_of_own_class_is_kept(self):
        result = substitutions.relevant_entries(
            [entry([7], "06b", "Klassenlehrer", "KOEN", "Zusatzunterricht")],
            WEDNESDAY,
            "06b",
        )
        self.assertEqual(len(result), 1)

    def test_without_own_plan_nothing_is_filtered(self):
        days = [{"datum": "2026-12-16", "eintraege": [entry([5], "06a, 06b", "Kath", "KRAE")]}]
        self.assertIs(substitutions.filter_substitution_days(days, [], "06b"), days)

    def test_days_use_the_weekday_of_their_date(self):
        own = [[], [], WEDNESDAY, [], []]
        days = [
            {
                "datum": "2026-12-16",
                "eintraege": [
                    entry([5, 6], "06a, 06b", "Katholische Religion", "KRAE"),
                    entry([1, 2], "06b", "Deutsch", "STUM", "Entfall", entfall=True),
                ],
            }
        ]
        result = substitutions.filter_substitution_days(days, own, "06b")
        self.assertEqual(result[0]["anzahl"], 1)
        self.assertEqual(result[0]["entfaelle"], 1)

    def test_notes_hidden_terms_and_duplicates(self):
        notes = [
            'Pflichtveranstaltung "Wege nach dem Abitur" für die Q1',
            "Die Mensa öffnet erst um 12 Uhr.",
            "Die Mensa öffnet erst um 12 Uhr.",
        ]
        self.assertEqual(
            substitutions.visible_notes(notes, ["Abitur"]),
            ["Die Mensa öffnet erst um 12 Uhr."],
        )


if __name__ == "__main__":
    unittest.main()
