"""Tests for hiding school-calendar entries by title terms."""

from __future__ import annotations

import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "sph"


def _load(path: pathlib.Path, names: set[str]) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace: dict = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


hide_calendar_events = _load(
    ROOT / "module" / "kalender" / "coordinator.py", {"hide_calendar_events"}
)["hide_calendar_events"]

EVENTS = [
    {"summary": "SV Stunde", "art": "Konferenzen, Versammlungen und Fristen"},
    {"summary": "Info Elternabend Musik+Französisch", "art": "Konferenzen, Versammlungen und Fristen"},
    {"summary": "Vortrag/Lesung Michael Kibler E-Phase", "art": "sonstige Veranstaltungen"},
    {"summary": "Englisch 08b Arbeit", "art": "Arbeiten"},
    {"summary": "Gesamtkonferenz 3", "art": "Konferenzen, Versammlungen und Fristen"},
]


def _titles(events):
    return [event["summary"] for event in events]


class CalendarHiddenTermsTest(unittest.TestCase):
    def test_no_terms_keeps_everything(self):
        self.assertEqual(hide_calendar_events(EVENTS, []), EVENTS)
        self.assertEqual(hide_calendar_events(EVENTS, None), EVENTS)

    def test_terms_match_title_case_insensitively(self):
        result = hide_calendar_events(EVENTS, ["sv stunde", "E-PHASE", "Gesamtkonferenz"])
        self.assertEqual(
            _titles(result),
            ["Info Elternabend Musik+Französisch", "Englisch 08b Arbeit"],
        )

    def test_terms_do_not_match_category(self):
        result = hide_calendar_events(EVENTS, ["Konferenzen"])
        self.assertEqual(len(result), len(EVENTS))

    def test_blank_terms_are_ignored(self):
        self.assertEqual(hide_calendar_events(EVENTS, ["", "  "]), EVENTS)


if __name__ == "__main__":
    unittest.main()
