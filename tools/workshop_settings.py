#!/usr/bin/env python3
"""Read one value of the settings file of a product, `workshop.json` at the root of the tree worked on.

Standard library only. No search in parent folders, no default value: a missing or wrong setting raises SettingsError, whose text
names the file or the key, and the caller stops before writing anything, with its own exit code. Unknown keys are ignored. A link in
place of the file and a key written twice are refused: the reviewed file must hold the values that apply. The caller chooses `root`
(the launcher never takes it from the tree it judges) and checks that a value makes sense for it: an empty list is returned as is.
The one list of objects, the declared suites of the simple launcher, is read by `suites`, which checks it in full.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

NAME = "workshop.json"
SUITE_FIELDS = ("name", "folder", "command")
# ASCII only, no leading "-": a name is typed as an argument of the launcher.
SUITE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*")


class SettingsError(Exception):
    """A missing, unreadable or wrong setting."""


def _has_kind(value, kind):
    if kind is list:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    # bool is a subclass of int: true is not a number of the settings.
    return isinstance(value, kind) and not isinstance(value, bool)


def _without_duplicates(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise SettingsError(f"{NAME} : clé en double {key}")
        values[key] = value
    return values


def read(root, section, key, kind):
    """The value `section.key` of the settings of the tree `root`; `kind` is str, int or list (of texts)."""
    if kind not in (str, int, list):
        raise ValueError("kind is str, int or list")
    values = _section(root, section, key)
    if not _has_kind(values[key], kind):
        raise SettingsError(f"{NAME} : réglage {section}.{key} d'un type inattendu")
    return values[key]


def suites(root):
    """The list `launcher.suites` of the tree `root`: at least one suite, each with exactly the fields of SUITE_FIELDS.

    `folder` is relative to the root and never goes up; `command` is one line. A folder that does not exist is not a setting error.
    """
    declared = _section(root, "launcher", "suites")["suites"]
    if not isinstance(declared, list) or not declared:
        raise SettingsError(f"{NAME} : réglage launcher.suites : liste de suites non vide attendue")
    names = set()
    for rank, entry in enumerate(declared, 1):
        where = f"{NAME} : launcher.suites, suite {rank}"
        if not isinstance(entry, dict) or set(entry) != set(SUITE_FIELDS):
            raise SettingsError(f"{where} : champs attendus {', '.join(SUITE_FIELDS)}, et eux seuls")
        for field in SUITE_FIELDS:
            value = entry[field]
            if not isinstance(value, str) or not value or any(mark in value for mark in "\n\r\0"):
                raise SettingsError(f"{where} : {field} doit être un texte non vide d'une seule ligne")
        if not SUITE_NAME.fullmatch(entry["name"]):
            raise SettingsError(f"{where} : name invalide")
        if entry["name"] in names:
            raise SettingsError(f"{where} : name en double {entry['name']}")
        names.add(entry["name"])
        if entry["folder"].startswith("/") or ".." in entry["folder"].split("/"):
            raise SettingsError(f"{where} : folder doit être relatif à la racine, sans « .. »")
    return declared


def _section(root, section, key):
    """The object `section` of the settings file, which holds `key`."""
    path = Path(root) / NAME
    if path.is_symlink():
        raise SettingsError(f"{NAME} est un lien")
    try:
        content = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_without_duplicates)
    except FileNotFoundError:
        raise SettingsError(f"{NAME} absent") from None
    except (OSError, ValueError, RecursionError):
        raise SettingsError(f"{NAME} illisible") from None
    if not isinstance(content, dict):
        raise SettingsError(f"{NAME} illisible")
    values = content.get(section)
    if not isinstance(values, dict) or key not in values:
        raise SettingsError(f"{NAME} : réglage {section}.{key} absent")
    return values
