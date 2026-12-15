"""Decide which substitution-plan entries concern the child.

For students the SPH substitution plan lists every entry of the child's class,
including entries for courses the child does not attend: the other religion
or ethics groups, choirs, orchestras or year-wide offers spanning many
classes. Once the child's own timetable is known, an entry is kept when it
belongs to one of the child's lessons in the same period, identified by the
subject family or by the regular teacher.

Entries that do not overlap any lesson of the child are kept only when they
name the child's class alone (an additional lesson or an event of the class).
Without a personal timetable nothing is filtered.
"""

from __future__ import annotations

from datetime import date
import re

from .subjects import subject_family


def _codes(value) -> set[str]:
    return {part.casefold() for part in re.split(r"[\s,;/]+", str(value or "")) if part}


def _classes(value) -> list[str]:
    return [part.strip().casefold() for part in re.split(r"[,;/|]+", str(value or "")) if part.strip()]


def _lesson_periods(lesson: dict) -> set[int]:
    try:
        start = int(lesson.get("index"))
    except (TypeError, ValueError):
        return set()
    try:
        duration = max(1, int(lesson.get("duration", 1)))
    except (TypeError, ValueError):
        duration = 1
    return set(range(start, start + duration))


def _entry_periods(entry: dict) -> set[int]:
    result = set()
    for value in entry.get("stunden") or []:
        try:
            result.add(int(value))
        except (TypeError, ValueError):
            continue
    return result


def matching_lesson(entry: dict, lessons: list[dict]) -> dict | None:
    """Return the child's lesson an entry refers to, if any."""
    periods = _entry_periods(entry)
    overlapping = [
        lesson
        for lesson in lessons or []
        if not periods or (_lesson_periods(lesson) & periods)
    ]
    entry_families = {
        family
        for family in (subject_family(entry.get("fach_alt")), subject_family(entry.get("fach")))
        if family
    }
    entry_teachers = _codes(entry.get("lehrer"))
    for lesson in overlapping:
        if entry_families and subject_family(lesson.get("subject")) in entry_families:
            return lesson
        if entry_teachers and entry_teachers & _codes(lesson.get("teacher")):
            return lesson
    return None


def overlaps_any_lesson(entry: dict, lessons: list[dict]) -> bool:
    periods = _entry_periods(entry)
    return any(_lesson_periods(lesson) & periods for lesson in lessons or [])


def subject_changed(entry: dict, lesson: dict) -> bool:
    """True when the entry replaces the lesson by a different subject."""
    if entry.get("entfall"):
        return False
    new_family = subject_family(entry.get("fach"))
    old_family = subject_family(lesson.get("subject"))
    return bool(new_family and old_family and new_family != old_family)


def relevant_entries(
    entries: list[dict],
    lessons: list[dict],
    child_class: str,
) -> list[dict]:
    """Return the entries of one day that concern the child, annotated."""
    wanted_class = str(child_class or "").strip().casefold()
    result = []
    for entry in entries or []:
        lesson = matching_lesson(entry, lessons)
        if lesson is not None:
            result.append(
                dict(
                    entry,
                    plan_fach=lesson.get("subject") or "",
                    plan_lehrer=lesson.get("teacher") or "",
                    fachwechsel=subject_changed(entry, lesson),
                )
            )
            continue
        classes = _classes(entry.get("klasse"))
        only_own_class = not classes or (wanted_class and classes == [wanted_class])
        if only_own_class and not overlaps_any_lesson(entry, lessons):
            result.append(dict(entry, fachwechsel=False))
    return result


def filter_substitution_days(days: list[dict], own_days: list, child_class: str) -> list[dict]:
    """Keep only the entries of each day that concern the child.

    ``own_days`` is the child's weekly timetable (Monday first). When it is
    empty the days are returned unchanged.
    """
    if not own_days or not any(own_days):
        return days
    result = []
    for day in days or []:
        try:
            weekday = date.fromisoformat(str(day.get("datum"))).weekday()
        except ValueError:
            result.append(day)
            continue
        lessons = own_days[weekday] if weekday < len(own_days) else []
        entries = relevant_entries(day.get("eintraege") or [], lessons or [], child_class)
        result.append(
            dict(
                day,
                eintraege=entries,
                anzahl=len(entries),
                entfaelle=sum(1 for entry in entries if entry.get("entfall")),
            )
        )
    return result


def visible_notes(notes: list[str], hidden_terms) -> list[str]:
    """Drop notes containing a hidden term and repeated notes."""
    terms = [str(term).strip().casefold() for term in hidden_terms or [] if str(term).strip()]
    result: list[str] = []
    for note in notes or []:
        text = str(note).strip()
        if not text or text in result:
            continue
        if any(term in text.casefold() for term in terms):
            continue
        result.append(text)
    return result
