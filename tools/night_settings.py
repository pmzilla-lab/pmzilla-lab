#!/usr/bin/env python3
"""Read the settings of the night tools, `night_settings.json`, in the folder of this module and nowhere else.

Standard library only. No argument, variable or current folder moves the file, and there is no default value: a missing or wrong
setting raises SettingsError, whose text is the place of the first fault (`night_settings.json`, then ` : <key>`, a nested key as
`files.steps`) and never holds a value. The file is read at the first use, not at the import.
Faults are looked for in this order: the file, a key written twice, the unknown keys in alphabetical order, then the missing keys
and the wrong values in the order of SCHEMA.
"""
from __future__ import annotations

import functools
import json
import re
import zoneinfo
from pathlib import Path

NAME = "night_settings.json"
TIME = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")
PHASE = re.compile(r"[a-z0-9]+")
LANE = re.compile(r"[A-Z]+")


class SettingsError(Exception):
    """A missing, unreadable or wrong setting."""


def _integer(value, low, high=None):
    # bool is a subclass of int: true is not a number of the settings.
    return isinstance(value, int) and not isinstance(value, bool) and value >= low and (high is None or value <= high)


def _text(value):
    return isinstance(value, str) and value != ""


def _text_without_field(value):
    """The messages would read a brace as a field."""
    return _text(value) and "{" not in value and "}" not in value


def _word(value):
    return _text_without_field(value) and value.splitlines() == [value]


def _time_zone(value):
    if not _text(value):
        return False
    try:
        zoneinfo.ZoneInfo(value)
    except (KeyError, ValueError, OSError):
        return False
    return True


def _time(value):
    return isinstance(value, str) and TIME.fullmatch(value) is not None


def _list_of(value, accepts):
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and accepts(item) for item in value)


def _lanes(value):
    return isinstance(value, dict) and bool(value) and all(LANE.fullmatch(name) and _integer(days, 1) for name, days in value.items())


def _relative_place(value):
    return _text(value) and not value.startswith("/") and ".." not in value.split("/")


_NOTES = {"proofs_note": _text_without_field, "wt_lane": _text_without_field}
# Every key is required and no other is accepted. A dictionary is an object whose keys are checked one by one.
SCHEMA = {
    "time_zone": _time_zone,
    "place": _word,
    "night_start": lambda value: _integer(value, 12, 23),
    "deadline": _time,
    "late_until": _time,
    "morning_hour": _time,
    "code_branches": lambda value: _list_of(value, lambda item: item.endswith("/")),
    "proof_phases": lambda value: _list_of(value, PHASE.fullmatch),
    "lane_days": _lanes,
    "push_target": lambda value: _integer(value, 1),
    "files": dict.fromkeys(("steps", "deliveries", "heavy_proof", "night_conf", "pass_reports", "push_records", "push_journal"), _relative_place),
    "notes": {"fr": _NOTES, "en": _NOTES},
}


class _Object(dict):
    """A JSON object that remembers its keys written twice."""

    repeated = ()


def _object(pairs):
    values = _Object()
    repeated = []
    for key, value in pairs:
        if key in values:
            repeated.append(key)
        values[key] = value
    values.repeated = repeated
    return values


def _first_repeated(values, prefix=""):
    if not isinstance(values, _Object):
        return None
    if values.repeated:
        return prefix + values.repeated[0]
    for key, value in values.items():
        found = _first_repeated(value, f"{prefix}{key}.")
        if found is not None:
            return found
    return None


def _unknown(values, schema, prefix=""):
    found = []
    for key, value in values.items():
        if key not in schema:
            found.append(prefix + key)
        elif isinstance(schema[key], dict) and isinstance(value, dict):
            found += _unknown(value, schema[key], f"{prefix}{key}.")
    return found


def _first_fault(values, schema, prefix=""):
    for key, rule in schema.items():
        if key not in values:
            return prefix + key
        value = values[key]
        if isinstance(rule, dict):
            if not isinstance(value, dict):
                return prefix + key
            found = _first_fault(value, rule, f"{prefix}{key}.")
            if found is not None:
                return found
        elif not rule(value):
            return prefix + key
    return None


@functools.lru_cache(maxsize=None)
def read():
    """The settings, checked in full, read once. SettingsError when they are refused."""
    path = Path(__file__).resolve().parent / NAME
    if path.is_symlink():
        raise SettingsError(NAME)
    try:
        values = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object)
    except (OSError, ValueError, RecursionError):
        raise SettingsError(NAME) from None
    if not isinstance(values, dict):
        raise SettingsError(NAME)
    fault = _first_repeated(values)
    if fault is None:
        fault = min(_unknown(values, SCHEMA), default=None)
    if fault is None:
        fault = _first_fault(values, SCHEMA)
    if fault is not None:
        raise SettingsError(f"{NAME} : {fault}")
    return values
