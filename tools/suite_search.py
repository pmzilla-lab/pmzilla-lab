#!/usr/bin/env python3
"""Search of the test suites a change calls for: by path or name, family, learnt link and import, and the heavy suites to put off.

The module holds no name, folder or rule of a project: its entry gives every value through configure(), all of them required,
none with a default. Before configure(), or with a value it refuses, the functions raise SettingError, which names the value.

    label              prefix of the lines written on the error output
    suites             {name: [places]}; a place that ends with "/" is a folder of tests, any other is a test script
    read_suffixes      suffixes of the files of a folder whose text is searched; None: every file. A script is always read
    module_rules       {"folder", "suffix", "pattern"}: where the modules live and how an import of {module} is written;
                       None: imports are not followed, so nothing is put off
    families_list      path of the list of families, from the root; None: the project has none
    learnt_table       path of the table of learnt links, from the root; None: the project has none
    exact_only         {"pattern", "suites", "reason"}: paths searched by their whole path only, plus these suites
    scopes             {group: scope} of the heavy suites; see SCOPE_KEYS
    no_net_path        a path the safety net never keeps a group for
    is_documentation   path -> bool
    mapped_suites      (path, suites, package_suites) -> the suites a rule of the project gives the path
    is_isolated_suite  name -> bool: a suite of its own kind, which the doubt rule does not count against a group
    isolated_reason    start of the reason of such a suite, which brings no family in the fallback list
    package_suites     {folder: suite} of the package suites
    list_error         the exception raised for a list that cannot be read
    never_deferred     names of the suites never put off; None: unknown, so nothing is put off

The texts shown are those of the project the search was first written for.
"""
import re
import sys
from pathlib import Path

LEARNT_REASON = "lien appris"
FAMILY_REASON = "famille de"
SCOPE_REASON = "périmètre touché"
FAMILY_NAME = re.compile(r"[a-z0-9_]+")
LINKED_SUITE_NAME = re.compile(r"[A-Za-z0-9_.-]+")
PROGRAM_SUFFIXES = (".py", ".sh")
PATH_REASON = "chemin dans la suite"
SCRIPT_REASON = "script de test shell listé"
NAMED_PATH_REASON = "chemin nommé par ses tests"

SCOPE_PATH_KEYS = ("exact", "folders", "patterns", "prefixes")
SCOPE_MARKS = ("chosen_when_touched", "kept_in_doubt", "workshop_group")
SCOPE_KEYS = frozenset(("suites", "excluded", "member_folder") + SCOPE_PATH_KEYS + SCOPE_MARKS)


class SettingError(Exception):
    """A value of the entry is missing, of another type or unknown; also raised before any configure()."""


_values: dict = {}


def _is_names(value: object) -> bool:
    return isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value)


def _is_optional_text(value: object) -> bool:
    return value is None or isinstance(value, str)


def _is_suites(value: object) -> bool:
    return isinstance(value, dict) and all(isinstance(name, str) and _is_names(places) for name, places in value.items())


def _is_module_rules(value: object) -> bool:
    if value is None:
        return True
    return isinstance(value, dict) and set(value) == {"folder", "suffix", "pattern"} and all(isinstance(v, str) for v in value.values())


def _is_exact_only(value: object) -> bool:
    return (isinstance(value, dict) and set(value) == {"pattern", "suites", "reason"} and isinstance(value["pattern"], str)
            and isinstance(value["reason"], str) and _is_names(value["suites"]))


def _is_scope(value: object) -> bool:
    """Every key of SCOPE_KEYS and no other. A group without any path is refused: it would always be put off."""
    if not isinstance(value, dict) or set(value) != SCOPE_KEYS:
        return False
    if not all(_is_names(value[key]) for key in ("suites", "excluded") + SCOPE_PATH_KEYS):
        return False
    if not _is_optional_text(value["member_folder"]) or not all(isinstance(value[key], bool) for key in SCOPE_MARKS):
        return False
    return any(value[key] for key in SCOPE_PATH_KEYS)


_CHECKS = {
    "label": lambda v: isinstance(v, str),
    "suites": _is_suites,
    "read_suffixes": lambda v: v is None or _is_names(v),
    "module_rules": _is_module_rules,
    "families_list": _is_optional_text,
    "learnt_table": _is_optional_text,
    "exact_only": _is_exact_only,
    "scopes": lambda v: isinstance(v, dict) and all(_is_scope(scope) for scope in v.values()),
    "no_net_path": lambda v: isinstance(v, str),
    "is_documentation": callable,
    "mapped_suites": callable,
    "is_isolated_suite": callable,
    "isolated_reason": lambda v: isinstance(v, str),
    "package_suites": lambda v: isinstance(v, dict),
    "list_error": lambda v: isinstance(v, type) and issubclass(v, Exception),
    "never_deferred": lambda v: v is None or isinstance(v, (set, frozenset)),
}


def configure(**values) -> None:
    """Checks every value, then replaces them all; a refusal changes nothing."""
    for name in values:
        if name not in _CHECKS:
            raise SettingError(f"réglage de la recherche inconnu : {name}")
    for name, accepted in _CHECKS.items():
        if name not in values:
            raise SettingError(f"réglage de la recherche absent : {name}")
        if not accepted(values[name]):
            raise SettingError(f"réglage de la recherche refusé : {name}")
    _values.clear()
    _values.update(values)


def _value(name: str):
    if name not in _values:
        raise SettingError(f"réglage de la recherche absent : {name}")
    return _values[name]


def suite_texts(root: Path) -> dict[str, str]:
    """{suite: concatenated text of its test files}."""
    suffixes = _value("read_suffixes")
    texts: dict[str, list[str]] = {}
    for name, places in _value("suites").items():
        for place in places:
            if place.endswith("/"):
                files = [f for f in (root / place).rglob("*") if f.is_file() and (suffixes is None or f.suffix in suffixes)]
            else:
                files = [root / place] if (root / place).is_file() else []
            for file in files:
                texts.setdefault(name, []).append(file.read_text(encoding="utf-8", errors="replace"))
    return {name: "\n".join(parts) for name, parts in texts.items()}


def searched_name(path: str) -> str:
    p = Path(path)
    return p.stem if p.suffix in PROGRAM_SUFFIXES else p.name


def suites_for_path(path: str, texts: dict[str, str]) -> dict[str, str]:
    """{suite: reason} for one changed path: its own folder or script, else the texts that name it."""
    suites = _value("suites")
    found: dict[str, str] = {}
    for name, places in suites.items():
        if any(place.endswith("/") and path.startswith(place) and len(path) > len(place) for place in places):
            found[name] = PATH_REASON
    # a path that is both under the folder and the script of one suite keeps the reason of the script
    for name, places in suites.items():
        if path in places:
            found[name] = SCRIPT_REASON
    exact_only = _value("exact_only")
    if re.fullmatch(exact_only["pattern"], path):
        for suite, text in texts.items():
            if suite not in found and path in text:
                found[suite] = NAMED_PATH_REASON
        for suite in exact_only["suites"]:
            if suite in suites and suite not in found:
                found[suite] = exact_only["reason"]
        return found
    name = searched_name(path)
    pattern = re.compile(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])")
    for suite, text in texts.items():
        if suite in found:
            continue
        if path in text:
            found[suite] = NAMED_PATH_REASON
        elif pattern.search(text):
            found[suite] = f"« {name} » nommé par ses tests"
    return found


def read_families(root: Path) -> dict[str, list[str]]:
    """{origin: [members other than the origin]} of the list of families; no list or no file: {}. Raises list_error."""
    listed = _value("families_list")
    if listed is None or not (root / listed).exists():
        return {}
    error = _value("list_error")
    try:
        text = (root / listed).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise error(f"liste des familles illisible ({listed})") from None
    families: dict[str, list[str]] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        names = raw.split("#", 1)[0].split()
        if not names:
            continue
        if len(names) < 2 or not all(FAMILY_NAME.fullmatch(n) for n in names):
            raise error(f"{listed}, ligne {number} mal formée")
        members = families.setdefault(names[0], [])
        members.extend(n for n in names[1:] if n not in members)
    return families


def family_origin(name: str, families: dict[str, list[str]] | None) -> str | None:
    """The origin of the family that holds the suite (the origin itself or one of its members); None outside any family."""
    for origin, members in (families or {}).items():
        if name == origin or name in members:
            return origin
    return None


def add_families(reasons: dict[str, list[str]], families: dict[str, list[str]] | None, known: set[str]) -> None:
    """Adds every member (origin included) of the family of each chosen suite; a suite already chosen keeps its reasons; never an
    unknown suite name."""
    for name in sorted(reasons):
        origin = family_origin(name, families)
        if origin is None:
            continue
        for member in [origin] + (families or {})[origin]:
            if member in known and member not in reasons:
                reasons[member] = [f"{FAMILY_REASON} {origin}"]


def add_fallback_families(fallback: dict[str, str], families: dict[str, list[str]] | None, known: set[str]) -> None:
    """The same rule on a fallback list ({suite: reason}); a suite of its own kind brings no family."""
    isolated = _value("isolated_reason")
    seeds = {name: [reason] for name, reason in fallback.items() if not reason.startswith(isolated)}
    taken = dict(seeds)
    add_families(taken, families, known)
    for name, reasons in taken.items():
        if name not in seeds:   # the family reason comes before the reason of the isolated suite
            fallback[name] = reasons[0]


def read_learnt_table(root: Path) -> dict[str, list[str]]:
    """{path: [suites]} of the learnt table (two columns, one tab; "#" and empty lines ignored); no table: {}. Raises list_error."""
    listed = _value("learnt_table")
    if listed is None or not (root / listed).exists():
        return {}
    error = _value("list_error")
    try:
        text = (root / listed).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise error(f"table apprise illisible ({listed})") from None
    links: dict[str, list[str]] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip() or raw.startswith("#"):
            continue
        columns = raw.split("\t")
        if len(columns) != 2 or not columns[0].strip() or not LINKED_SUITE_NAME.fullmatch(columns[1]):
            raise error(f"{listed}, ligne {number} mal formée")
        links.setdefault(columns[0], []).append(columns[1])
    return links


def add_learnt_links(root: Path, paths: list[str], reasons: dict[str, list[str]]) -> None:
    """Adds to each path the suites the table links to it, never removing one; a link to an unknown suite is ignored and named on
    the error output. Raises list_error."""
    links = read_learnt_table(root)
    if not links:
        return
    known = set(_value("suites"))
    label = _value("label")
    for path in paths:
        for suite in links.get(path, []):
            if suite in known:
                reasons.setdefault(suite, []).append(f"{path} ({LEARNT_REASON})")
            else:
                print(f"{label}lien appris ignoré : la suite « {suite} » n'existe pas ({path})", file=sys.stderr)


def _module_name(path: str) -> str | None:
    """Module name of a file directly in the module folder; None for any other path."""
    rules = _value("module_rules")
    if rules is None:
        return None
    folder, _, file = path.rpartition("/")
    suffix = rules["suffix"]
    if folder == rules["folder"] and file.endswith(suffix) and file != suffix:
        return file[:-len(suffix)]
    return None


def _imports(text: str, module: str) -> bool:
    """True when the text imports the module, never for a mere mention of its name."""
    rules = _value("module_rules")
    if rules is None:
        return False
    pattern = rules["pattern"].replace("{module}", re.escape(module))
    return bool(re.search(pattern, text, re.MULTILINE))


def _import_closure(root: Path, exact: set[str]) -> set[str]:
    """The modules imported, step by step, by the modules of the set (read under the root); the set itself is included."""
    found = set(exact)
    rules = _value("module_rules")
    if rules is None:
        return found
    folder, suffix = rules["folder"], rules["suffix"]
    modules = {m for m in (_module_name(f"{folder}/{p.name}") for p in (root / folder).glob(f"*{suffix}")) if m}
    to_read = [p for p in exact if _module_name(p)]
    while to_read:
        path = to_read.pop()
        try:
            text = (root / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for module in sorted(modules):
            neighbour = f"{folder}/{module}{suffix}"
            if neighbour not in found and _imports(text, module):
                found.add(neighbour)
                to_read.append(neighbour)
    return found


def _in_scope(path: str, group: str, scope: dict, closed: set[str]) -> bool:
    if path in closed or path.startswith(tuple(scope["folders"])):
        return True
    if any(re.fullmatch(pattern, path) for pattern in scope["patterns"]):
        return True
    return path.startswith(tuple(scope["prefixes"])) and path not in scope["excluded"]


def _named_only_by_doubt_group(path: str, texts: dict[str, str], members: list[str]) -> bool:
    """The doubt rule: only suites of the group and isolated suites name the path, at least one of the group."""
    if _value("is_documentation")(path) or _value("mapped_suites")(path, _value("suites"), _value("package_suites")):
        return False
    found = suites_for_path(path, texts)
    isolated = _value("is_isolated_suite")
    return any(n in members for n in found) and all(n in members or isolated(n) for n in found)


def defer_heavy_suites(root: Path, paths: list[str], reasons: dict[str, list[str]]) -> list[str]:
    """The heavy suites the change does not touch, sorted: to be put off. A group is touched when a path is in its scope (imports
    followed), when a learnt link leads to it, by the safety net (a test of a group that is not a workshop group names, or imports,
    a path that none of those groups holds) or, for a group kept in doubt, by the doubt rule. Never a suite of never_deferred.
    Unknown (never_deferred, imports, an unreadable list): empty list. Adds the reason of a group chosen when touched."""
    never_deferred = _value("never_deferred")
    scopes = _value("scopes")
    if never_deferred is None or _value("module_rules") is None or not scopes:
        return []
    known = set(_value("suites"))
    groups = {group: list(scope["suites"]) for group, scope in scopes.items()}
    try:
        closed = {group: _import_closure(root, set(scope["exact"])) for group, scope in scopes.items()}
        families = read_families(root)
        # the tests of a family member of a workshop group are tests of the group
        widened = {}
        for group, scope in scopes.items():
            folder = scope["member_folder"]
            if scope["workshop_group"] and folder is not None:
                added = tuple(folder.replace("{suite}", member) for member in families.get(group, []))
                scope = {**scope, "folders": tuple(scope["folders"]) + added}
            widened[group] = scope
        texts = suite_texts(root)
    except (_value("list_error"), OSError, UnicodeError):
        return []
    touched: set[str] = set()
    first: dict[str, str] = {}
    for path in paths:
        holders = [group for group, scope in widened.items() if _in_scope(path, group, scope, closed[group])]
        for group in holders:
            touched.add(group)
            first.setdefault(group, path)
        if not holders:
            for group, scope in scopes.items():
                if scope["kept_in_doubt"] and _named_only_by_doubt_group(path, texts, groups[group]):
                    touched.add(group)
        # only the groups outside the workshop cut their safety net
        if path == _value("no_net_path") or any(not scopes[g]["workshop_group"] for g in holders):
            continue
        module = _module_name(path)
        for group, suites in groups.items():
            if not scopes[group]["workshop_group"] and any(
                    path in texts.get(s, "") or (module is not None and _imports(texts.get(s, ""), module)) for s in suites):
                touched.add(group)
                first.setdefault(group, path)
    for group, suites in groups.items():
        if scopes[group]["chosen_when_touched"] and group in touched and group in first:
            for suite in suites:
                if suite in known and not reasons.get(suite):
                    reasons[suite] = [f"{SCOPE_REASON} ({first[group]})"]
    deferred = []
    for group, suites in groups.items():
        workshop = scopes[group]["workshop_group"]
        linked = {s for s in suites if any(LEARNT_REASON in r for r in reasons.get(s, []))}
        # the line of a suite that nothing chose is written only for a workshop group that the repository holds whole
        partial = workshop and not known.issuperset(suites)
        for suite in suites:
            if partial and suite not in reasons:
                continue
            learnt = suite in linked or (bool(linked) and workshop)
            if group not in touched and not learnt and suite in known and suite not in never_deferred:
                deferred.append(suite)
    return sorted(deferred)
