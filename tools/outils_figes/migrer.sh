#!/bin/bash
# PMZilla Lab : enveloppe figée des migrations (change guard-delegation-migrations-envelope, design D1 à D6 ; R-20261221-20, -22, -24, -26) : la session applique les migrations poussées, une par une.
#
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/migrer.sh
#
# Une seule forme, sans argument (tout argument : 96, « argument refusé », sans imprimer sa valeur). Dans cet ordre, au premier échec l'arrêt :
#  - le relevé des empreintes (97) : l'enveloppe, enveloppe.sh, dossiers.conf, la liste des vues refusées de la copie figée ; puis la clé migrer de dossiers.conf : tant qu'elle n'est pas actif, 95
#    « pas encore en service : migrer non activé » ; puis les arguments (96) ; le marqueur 99 ouvert (95) ; le verrou des gestes sur la vraie base (95) ;
#  - D2 : main = refs/heads/main du dépôt de la clé workspace, égal à origin/main (lu par ls-remote) ; db/migrations/ de la copie épinglée (clé copie_epinglee) identique à main, blob par blob ; la liste « db.py pending »
#    et « db.py applied » de la copie épinglée ; toute autre différence : 95 ; pour chaque migration en attente : la poussée par pousser_main.sh (<donnees>/trunk/poussees.tsv), la revue d'Argus verte de l'arbre exact
#    (<donnees>/revue-poussee/<arbre>.json), la nuit complète verte d'un commit qui la contient (<donnees>/nuit/derniere-verte.json : {commit, verdict, suite}) ;
#  - D3 : le classement du contenu (le classeur Python ci-dessous, sous python3 -I ; liste d'admission fermée) ; un refus : 91 « geste de l'auteur : <cause> : <migration> », rien n'est fait ; le rôle de lecture ne passe qu'avec la revue
#    d'Argus de forme role-lecture (<donnees>/migrer/revue-role/<nom>.md) ;
#  - D4 : sauvegarde de la copie épinglée (DB_BACKUP_DATE=<date>-migrer<HHMM>) puis restauration à blanc ; l'un ou l'autre en échec : 95 « sauvegarde vérifiée absente » ;
#  - D5 : une migration à la fois (« db.py migrate --une »), le marqueur « application en cours » ; au premier échec : restauration (db.py restaurer) puis empreinte du catalogue relue : égale, 98 ; sinon 99, marqueur 99 posé, verrou gardé ;
#  - D6 : <donnees>/migrer/journal.tsv, une ligne par migration et une par appel : date de Paris, code, cause, nom (ou -), durée en secondes ; jamais une sortie d'outil, un texte SQL, un compte ou une adresse.
# Codes : 0 appliquées ou rien en attente ; 91 geste de l'auteur ; 95 état refusé, rien n'a été fait ; 96 argument refusé ; 97 empreinte ou outil absent ; 98 migration en échec, sauvegarde restaurée ; 99 restauration non prouvée.
# Les sorties de db.py, de db_backup.sh et de db_restore_test.sh ne sont jamais imprimées : seuls leurs codes et les lignes de forme connue sont lus.
# Installation : A6, par l'auteur. Remplace : le geste groupé de l'auteur pour les migrations (tools/etapes/migrations_groupees.zsh). Retrait : avec l'enveloppe.
# R-20261111-13, -15 : première instruction, avant tout nom de commande (relance sous env -i, marqueur = PID ; voir enveloppe.sh). Bash 3.2 (macOS).
if [[ ${FIGE_RELANCE-} != "$$" ]]; then
  exec /usr/bin/env -i "FIGE_RELANCE=$$" /bin/bash --noprofile --norc "$0" "$@"
fi
unset FIGE_RELANCE
case "$0" in */*) ICI=${0%/*} ;; *) ICI=. ;; esac
ICI=$(cd -P -- "$ICI" 2>/dev/null && pwd -P) || exit 97
FIGES=$ICI
if [ ! -r "$FIGES/enveloppe.sh" ]; then
  printf "outil figé : empreinte différente de son relevé, rien n'est lancé : enveloppe.sh\n" >&2
  exit 97
fi
. "$FIGES/enveloppe.sh"
fige_verifier migrer.sh enveloppe.sh dossiers.conf copie/contrats/vues-refusees.json
fige_conf_controle
[ "$(fige_conf migrer)" = actif ] || fige_etat_refuse "état refusé : pas encore en service : migrer non activé"

# Aucun argument. Aucune valeur d'argument n'est imprimée.
[ $# -eq 0 ] || fige_refuse 96 "argument refusé"

maison=$(fige_conf_exige maison) || exit 97
workspace=$(fige_conf_exige workspace) || exit 97
donnees=$(fige_conf_exige donnees) || exit 97
crochets=$(fige_conf_exige crochets) || exit 97
interp=$(fige_conf_exige python) || exit 97
epinglee=$(fige_conf_exige copie_epinglee) || exit 97
[ -x "$interp" ] || fige_97 "interpréteur de contrôle absent (python3 -I)"
fige_env
fige_git_cfg "$crochets"
fige_git() {
  /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "GIT_TERMINAL_PROMPT=0" "LC_ALL=C" "${GIT_CFG[@]}" git "$@"
}

# Les noms repères (H-8 : la nuit ; H-9 : la revue du rôle de lecture ; D4 : le verrou et les marqueurs).
NOM_VERROU=gestes-base-reelle.verrou
NOM_99=gestes-base-reelle.99
verrou="$donnees/$NOM_VERROU"
marqueur99="$donnees/$NOM_99"
dossier_journal="$donnees/migrer"
journal_fichier="$dossier_journal/journal.tsv"
en_cours="$dossier_journal/application-en-cours"
fichier_nuit="$donnees/nuit/derniere-verte.json"
dossier_revue_role="$donnees/migrer/revue-role"   # sous le dossier du journal, déjà refusé en écriture à une session par la garde (D8)
dossier_revue_poussee="$donnees/revue-poussee"
fichier_poussees="$donnees/trunk/poussees.tsv"

# Le classeur de D3 et les lecteurs stricts des enregistrements : un petit programme Python, sous python3 -I, entièrement en ASCII ; il refuse (code 9) tout enregistrement non conforme.
IFS= read -r -d '' PYC <<'PYEOF' || true
import hashlib, json, os, re, sys

SCHEMAS = ("knowledge", "cases", "flow", "mothra")
HORS = "instruction hors liste d'admission"
SQ = r"[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*"
ROLE = r"[a-z_][a-z0-9_]{0,62}"


class Refus(Exception):
    pass


def ecrire(texte):
    sys.stdout.buffer.write((texte + "\n").encode("utf-8"))


def dup(paires):
    d = {}
    for k, v in paires:
        if k in d:
            raise ValueError("cle repetee")
        d[k] = v
    return d


def charge(chemin):
    if os.path.islink(chemin) or not os.path.isfile(chemin) or os.path.getsize(chemin) > 65536:
        raise ValueError("fichier")
    with open(chemin, "rb") as f:
        return json.loads(f.read().decode("utf-8"), object_pairs_hook=dup)


def decouper(t):
    n, i, cur, out = len(t), 0, [], []
    while i < n:
        c = t[i]
        if t.startswith("--", i):
            j = t.find("\n", i)
            i = n if j < 0 else j
            cur.append(" ")
            continue
        if t.startswith("/*", i):
            prof, j = 1, i + 2
            while j < n and prof:
                if t.startswith("/*", j):
                    prof, j = prof + 1, j + 2
                elif t.startswith("*/", j):
                    prof, j = prof - 1, j + 2
                else:
                    j += 1
            if prof:
                raise ValueError("commentaire")
            i = j
            cur.append(" ")
            continue
        if c in "'\"":
            if c == "'" and i > 0 and ((t[i - 1] in "Ee" and (i < 2 or not (t[i - 2].isalnum() or t[i - 2] == "_"))) or t[max(0, i - 2):i].lower() == "u&"):
                raise ValueError("chaine echappee")
            j = i + 1
            while True:
                k = t.find(c, j)
                if k < 0:
                    raise ValueError("guillemet")
                if t.startswith(c + c, k):
                    j = k + 2
                    continue
                break
            cur.append(t[i:k + 1])
            i = k + 1
            continue
        if c == "$":
            m = re.match(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$", t[i:i + 80])
            if m:
                bal = m.group(0)
                k = t.find(bal, i + len(bal))
                if k < 0:
                    raise ValueError("dollar")
                cur.append(t[i:k + len(bal)])
                i = k + len(bal)
                continue
        if c == ";":
            out.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    reste = "".join(cur).strip()
    if reste:
        out.append(reste)
    return [s for s in out if s]


def norm(s):
    s = re.sub(r"\s+", " ", s.lower()).strip()
    return re.sub(r" ?([;(),]) ?", r"\1", s)


def role_stmt(n):
    m = re.match(r"^do \$([a-z_]*)\$ ?begin if not exists\(select 1 from pg_roles where rolname = '(" + ROLE + r")'\)then create role (" + ROLE + r") nologin((?: nosuperuser| nocreatedb| nocreaterole| noreplication| noinherit| nobypassrls)*);end if;execute format\('grant connect on database %i to (" + ROLE + r")',current_database\(\)\);end \$([a-z_]*)\$$", n)
    if m and m.group(1) == m.group(6) and m.group(2) == m.group(3) == m.group(5):
        return ("do", m.group(2))
    m = re.match(r"^grant usage on schema public to (" + ROLE + r")$", n)
    if m:
        return ("usage", m.group(1))
    m = re.match(r"^grant select on public\.schema_migrations to (" + ROLE + r")$", n)
    if m:
        return ("select", m.group(1))
    return None


def vues_refusees(chemin):
    try:
        o = charge(chemin)
        return {e["view"] for e in o["refused"]}
    except Exception:
        return set()


def classe_grant(n, refusees):
    m = re.match(r"^(grant|revoke) .*? on (?:(table|sequence|function|schema|database|all tables in schema|all sequences in schema|all functions in schema|type|domain|language|tablespace|large object|foreign data wrapper|foreign server) )?([a-z0-9_.\",]+) (?:to|from) ", n)
    if not m or m.group(2) not in (None, "table"):
        raise Refus(HORS)
    cause = "table brute"
    for rel in m.group(3).split(","):
        base = rel.split(".")[-1]
        if base in refusees:
            return "vue refus\xe9e"
        if base.startswith("v_"):
            cause = "vue masqu\xe9e"
    return cause


MOTS_INTERDITS = {"select", "returning", "union", "intersect", "except", "join", "lateral", "copy", "execute", "call", "perform", "cascade", "like", "inherits",
                  "partition", "tablespace", "conflict", "do", "grant", "revoke", "owner", "truncate", "vacuum", "analyze", "listen", "notify", "refresh", "reindex"}
AVANT_PAREN = {"values", "in", "check", "key", "unique", "references", "as", "default", "and", "or", "not", "when", "then", "else", "where", "set", "on", "using", "is", "type",
               "varchar", "char", "character", "varying", "numeric", "decimal", "timestamp", "timestamptz", "time", "timetz", "interval", "bit", "varbit", "float", "cast", "to", "exists"}
APPELS = {"now", "gen_random_uuid", "nextval"}
AVANT_RELATION = {"table", "into", "on", "references", "index", "sequence", "exists", "update", "from"}
PREMIERS_ALTER = ("add column ", "alter column ", "drop column ", "add constraint ", "drop constraint ", "rename column ")
JETON = r"[a-z_][a-z0-9_]*|\d+(?:\.\d+)?|'s'|::|<=|>=|<>|!=|\|\||[-+*/%=<>(),.]"


def clauses(texte):
    prof, cur, out = 0, [], []
    for c in texte:
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
        if c == "," and prof == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    out.append("".join(cur))
    return out


def admis(n):
    if '"' in n or "$" in n or "\\" in n:
        raise Refus(HORS)
    s = re.sub(r"'(?:[^']|'')*'", "'s'", n)
    if re.sub(JETON + r"|\s+", "", s):
        raise Refus(HORS)
    jetons = re.findall(JETON, s)
    mots = [j for j in jetons if re.match(r"[a-z_]", j)]
    if any(m in MOTS_INTERDITS for m in mots):
        raise Refus(HORS)
    if mots.count("from") != (1 if s.startswith("delete from ") else 0) or mots.count("into") != (1 if s.startswith("insert into ") else 0):
        raise Refus(HORS)
    if "using" in mots and not s.startswith(("create index ", "create unique index ", "alter table ")):
        raise Refus(HORS)
    for i, j in enumerate(jetons):
        if j == "with" and jetons[i + 1:i + 3] != ["time", "zone"]:
            raise Refus(HORS)
    for i, j in enumerate(jetons):
        if j != "(" or i == 0:
            continue
        p = jetons[i - 1]
        if not re.match(r"[a-z_]", p) or p in AVANT_PAREN or p in APPELS:
            continue
        k = i - 1
        if k >= 2 and jetons[k - 1] == ".":
            k -= 2
        if k >= 1 and (jetons[k - 1] in AVANT_RELATION or (jetons[k - 1] == "using" and s.startswith(("create index ", "create unique index ")))):
            continue
        raise Refus(HORS)
    for m in re.finditer(r"nextval\('([^']*)'\)", n):
        if not re.match(r"^[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*$", m.group(1)):
            raise Refus(HORS)
    schemas = set(re.findall(r"(?<![a-z0-9_.])([a-z_][a-z0-9_]*)\.[a-z_]", s))
    if any(x not in SCHEMAS for x in schemas):
        raise Refus(HORS)
    if re.match(r"^create table (if not exists )?" + SQ + r" ?\(.*\)$", s):
        pass
    elif s.startswith("alter table "):
        m = re.match(r"^alter table (if exists )?" + SQ + r" (.*)$", s)
        if not m or any(not c.strip().startswith(PREMIERS_ALTER) for c in clauses(m.group(2))):
            raise Refus(HORS)
    elif re.match(r"^create (unique )?index (if not exists )?[a-z_][a-z0-9_]* on " + SQ + r"( using [a-z]+)? ?\(.*\)( where .*)?$", s):
        pass
    elif re.match(r"^drop index (if exists )?" + SQ + r"$", s):
        pass
    elif re.match(r"^(create|alter) sequence (if not exists |if exists )?" + SQ + r"( (as [a-z]+|increment( by)? \d+|minvalue \d+|maxvalue \d+|start( with)? \d+|restart( with \d+)?|cache \d+|no cycle|cycle|no minvalue|no maxvalue))*$", s):
        pass
    elif re.match(r"^comment on (table|column|index) [a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*){1,2} is ('s'|null)$", s):
        pass
    elif re.match(r"^insert into " + SQ + r" ?(\([a-z0-9_,]+\) ?)?values ?\(.*\)$", s):
        pass
    elif re.match(r"^update " + SQ + r" set .+$", s):
        pass
    elif re.match(r"^delete from " + SQ + r"( where .+)?$", s):
        pass
    elif re.match(r"^(begin|commit)$", s) or re.match(r"^set local (lock_timeout|statement_timeout) (to |= ?)?('s'|\d+)$", s):
        pass
    else:
        raise Refus(HORS)
    return schemas


def classer(brut, refusees):
    try:
        t = brut.decode("utf-8")
        instr = decouper(t)
    except ValueError:
        return "REFUS illisible"
    if not instr:
        return "REFUS illisible"
    plein = norm("\n".join(instr))
    if "masqu" in plein or "mask" in plein:
        return "REFUS masquage"
    if "quality" in plein:
        return "REFUS sch\xe9ma quality"
    if "forbidden_project" in plein:
        return "REFUS projet interdit"
    if "garde_jira" in plein:
        return "REFUS garde Jira"
    roles, autres, schemas = [], 0, set()
    try:
        for s in instr:
            n = norm(s)
            r = role_stmt(n)
            if r:
                roles.append(r)
                continue
            if re.search(r"\b(create (or replace )?(temp(orary)? )?(recursive )?(materialized )?view|alter (materialized )?view|drop (materialized )?view)\b", n):
                return "REFUS vue refus\xe9e"
            if n.startswith("grant ") or n.startswith("revoke "):
                return "REFUS " + classe_grant(n, refusees)
            if any(re.search(r"\b" + re.escape(v) + r"\b", n) for v in refusees):
                return "REFUS vue refus\xe9e"
            schemas |= admis(n)
            autres += 1
    except Refus as e:
        return "REFUS " + str(e)
    if roles:
        noms = {r[1] for r in roles}
        if autres or len(noms) != 1 or [r[0] for r in roles].count("do") != 1:
            return "REFUS " + HORS
        return "ROLE " + noms.pop() + " " + hashlib.sha256(brut).hexdigest()
    return "OK " + " ".join(sorted(schemas))


mode = sys.argv[1]
try:
    if mode == "classe":
        brut = sys.stdin.buffer.read(1048577)
        ecrire(classer(brut, vues_refusees(sys.argv[2])) if 0 < len(brut) <= 1048576 else "REFUS illisible")
    elif mode == "revue":
        chemin, sommet = sys.argv[2], sys.argv[3]
        if os.path.islink(chemin) or not os.path.isfile(chemin) or os.path.getsize(chemin) > 65536:
            raise ValueError("fichier")
        with open(chemin, "rb") as f:
            lignes = f.read().decode("utf-8").split("\n")
        if not lignes[0].startswith("revue :") or not lignes[1].startswith("relations : "):
            raise ValueError("forme")
        champs = {}
        for c in lignes[0][len("revue :"):].split(";"):
            k, _, v = c.strip().partition("=")
            champs[k] = v
        if champs.get("forme") != "role-lecture" or champs.get("verdict") != "passe" or champs.get("bloquants") != "0" or champs.get("sommet") != sommet:
            raise ValueError("revue")
        ecrire("RELATIONS " + ",".join(sorted(x.strip() for x in lignes[1][len("relations : "):].split(","))))
    elif mode == "revue-poussee":
        o = charge(sys.argv[2])
        if not isinstance(o, dict) or o.get("format") != 1 or isinstance(o.get("format"), bool) or o.get("arbre") != sys.argv[3] or o.get("verdict") != "vert":
            raise ValueError("revue")
        ecrire("VERT")
    elif mode == "nuit":
        o = charge(sys.argv[2])
        c = o.get("commit")
        if not isinstance(o, dict) or o.get("verdict") != "vert" or o.get("suite") != "complete" or not isinstance(c, str) or not re.fullmatch(r"[0-9a-f]{40}", c):
            raise ValueError("nuit")
        ecrire("NUIT " + c)
    else:
        raise ValueError("mode")
except Exception:
    sys.exit(9)

PYEOF
pj() { /usr/bin/env -i "$interp" -I -c "$PYC" "$@" 2>/dev/null; }

# Le journal (D6) : une ligne tabulée, jamais une sortie d'outil. Un échec d'écriture est dit, jamais fatal.
debut=$(date +%s)
journaliser() {   # journaliser <cause> <code> <nom ou -> <durée en secondes>
  local cause
  cause=$(printf '%s' "$1" | tr ' ' '-')
  if mkdir -p -- "$dossier_journal" 2>/dev/null && [ ! -L "$journal_fichier" ] && printf '%s\t%s\t%s\t%s\t%s\n' "$(TZ=Europe/Paris date '+%Y-%m-%d %H:%M:%S')" "$2" "$cause" "$3" "$4" >> "$journal_fichier" 2>/dev/null; then
    return 0
  fi
  fige_dire "ligne du journal des migrations non écrite"
}
# terminer <code> <cause> <nom ou -> <phrase> : la ligne du journal pour l'appel, la phrase (sortie standard pour 0, erreur sinon), la sortie.
terminer() {
  journaliser "$2" "$1" "$3" "$(( $(date +%s) - debut ))"
  if [ "$1" -eq 0 ]; then printf '%s\n' "$4"; else fige_dire "$4"; fi
  exit "$1"
}
refus95() { terminer 95 "$1" - "état refusé : $2"; }
nom_sain() { case "$1" in *[!A-Za-z0-9_.-]*|"") printf '?' ;; *) printf '%s' "${1%.sql}" ;; esac; }

# Le marqueur 99 ouvert : plus rien ne tourne (95), avant le verrou.
if [ -e "$marqueur99" ]; then fige_etat_refuse "état refusé : échec 99 ouvert"; fi

# Le verrou des gestes sur la vraie base (D4) : mkdir, le pid dedans ; rendu à chaque sortie sauf 99.
verrou_pris=0
verrou_garde=0
liberer_verrou() {
  if [ "$verrou_pris" -eq 1 ] && [ "$verrou_garde" -eq 0 ]; then
    rm -f -- "$verrou/pid" 2>/dev/null
    rmdir -- "$verrou" 2>/dev/null
  fi
  return 0
}
trap liberer_verrou EXIT
prendre_verrou() {
  local pid=""
  if mkdir -- "$verrou" 2>/dev/null; then verrou_pris=1; printf '%s\n' "$$" > "$verrou/pid"; return 0; fi
  { IFS= read -r pid < "$verrou/pid"; } 2>/dev/null || true
  case "$pid" in ''|*[!0-9]*) fige_etat_refuse "état refusé : verrou posé" ;; esac
  if kill -0 "$pid" 2>/dev/null; then fige_etat_refuse "état refusé : verrou posé"; fi
  # Verrou d'un processus mort : si l'appel interrompu avait ouvert « application en cours », l'état est inconnu (99) ; sinon le verrou est périmé.
  if [ -e "$en_cours" ]; then
    verrou_pris=1; verrou_garde=1
    : > "$marqueur99" 2>/dev/null
    terminer 99 interrompu - "restauration non prouvée : geste de l'auteur"
  fi
  rm -f -- "$verrou/pid" 2>/dev/null
  rmdir -- "$verrou" 2>/dev/null
  mkdir -- "$verrou" 2>/dev/null || fige_etat_refuse "état refusé : verrou posé"
  verrou_pris=1
  printf '%s\n' "$$" > "$verrou/pid"
}
prendre_verrou

# --- D2 : main, origin/main, la copie épinglée, les migrations appliquées et en attente -------------------------------------------------------------------------------------------------------------
M=$(fige_git -C "$workspace" rev-parse --verify -q "refs/heads/main^{commit}") || M=""
case "$M" in ""|*[!0-9a-f]*) refus95 main-illisible "main illisible" ;; esac
distant=$(fige_git -C "$workspace" ls-remote origin refs/heads/main 2>/dev/null) || distant=""
distant=${distant%%[[:space:]]*}
[ "$distant" = "$M" ] || refus95 origine-differente "origin/main différent de main"

run_db() { ( cd -- "$epinglee" && /usr/bin/env -i "${ENV_FIGE[@]}" uv run --script "$epinglee/tools/db.py" "$@" 2>/dev/null ); }
[ -f "$epinglee/tools/db.py" ] && [ -f "$epinglee/tools/db_backup.sh" ] && [ -f "$epinglee/tools/db_restore_test.sh" ] || fige_97 "outils de la copie épinglée absents"

modele_nom='^[0-9]{4}_[a-z0-9]+(_[a-z0-9]+)*\.sql$'
liste_main=$(fige_git -C "$workspace" ls-tree -r --name-only "$M" -- db/migrations 2>/dev/null) || refus95 main-illisible "main illisible"
fichiers=()
while IFS= read -r chemin; do
  [ -n "$chemin" ] || continue
  fichiers[${#fichiers[@]}]=${chemin#db/migrations/}
done <<< "$liste_main"
for f in "${fichiers[@]}"; do
  [[ $f =~ $modele_nom ]] || refus95 difference "différence dans db/migrations : $(nom_sain "$f")"
done
# Les fichiers se suivent sans trou depuis 0001 (ls-tree les rend triés).
attendu_numero=1
for f in "${fichiers[@]}"; do
  [ "$((10#${f:0:4}))" -eq "$attendu_numero" ] || refus95 difference "différence dans db/migrations : $(nom_sain "$f")"
  attendu_numero=$((attendu_numero + 1))
done
# La copie épinglée : mêmes noms et mêmes blobs que main (H-3).
liste_copie=$(cd -- "$epinglee/db/migrations" 2>/dev/null && /bin/ls -1 2>/dev/null) || liste_copie=""
attendu=$(printf '%s\n' "${fichiers[@]}")
[ "$liste_copie" = "$attendu" ] || refus95 copie-differente "copie épinglée différente de main pour db/migrations"
for f in "${fichiers[@]}"; do
  blob_main=$(fige_git -C "$workspace" rev-parse --verify -q "$M:db/migrations/$f") || blob_main=x
  blob_copie=$(fige_git -C "$workspace" hash-object --no-filters -- "$epinglee/db/migrations/$f" 2>/dev/null) || blob_copie=y
  [ "$blob_main" = "$blob_copie" ] || refus95 copie-differente "copie épinglée différente de main pour db/migrations"
done

# Les appliquées : « <nom> <sha256> » ; chacune doit être dans main avec la même empreinte.
sortie_applied=$(run_db applied) || refus95 base-illisible "état des migrations illisible"
max_appliquee=0
while IFS= read -r ligne; do
  [[ $ligne =~ ^([0-9A-Za-z_.-]+\.sql)\ ([0-9a-f]{64})$ ]] || continue
  nom=${BASH_REMATCH[1]}
  empreinte=${BASH_REMATCH[2]}
  actuelle=$(fige_git -C "$workspace" show "$M:db/migrations/$nom" 2>/dev/null | /usr/bin/shasum -a 256 | cut -d' ' -f1)
  vu=$(fige_git -C "$workspace" rev-parse --verify -q "$M:db/migrations/$nom" 2>/dev/null) || vu=""
  if [ -z "$vu" ] || [ "$actuelle" != "$empreinte" ]; then refus95 difference "différence dans db/migrations : $(nom_sain "$nom")"; fi
  [[ $nom =~ ^[0-9]{4}_ ]] && [ "$((10#${nom:0:4}))" -gt "$max_appliquee" ] && max_appliquee=$((10#${nom:0:4}))
done <<< "$sortie_applied"

sortie_pending=$(run_db pending) || refus95 base-illisible "état des migrations illisible"
attente=()
while IFS= read -r ligne; do
  case "$ligne" in "En attente : "*) ;; *) continue ;; esac
  nom=${ligne#En attente : }
  [[ $nom =~ $modele_nom ]] || refus95 difference "différence dans db/migrations : $(nom_sain "$nom")"
  attente[${#attente[@]}]=$nom
done <<< "$sortie_pending"
if [ "${#attente[@]}" -eq 0 ]; then
  terminer 0 aucune - "migrations en attente : 0"
fi
precedent=0
# La première en attente est la plus haute appliquée + 1.
[ "$((10#${attente[0]:0:4}))" -eq $((max_appliquee + 1)) ] || refus95 difference "différence dans db/migrations : $(nom_sain "${attente[0]}")"
for nom in "${attente[@]}"; do
  present=0
  for f in "${fichiers[@]}"; do [ "$f" = "$nom" ] && present=1; done
  [ "$present" -eq 1 ] || refus95 difference "différence dans db/migrations : $(nom_sain "$nom")"
  numero=$((10#${nom:0:4}))
  # une en attente plus ancienne qu'une appliquée, ou un trou entre deux en attente, ou un numéro répété
  if [ "$numero" -le "$max_appliquee" ] || { [ "$precedent" -ne 0 ] && [ "$numero" -ne $((precedent + 1)) ]; }; then
    refus95 difference "différence dans db/migrations : $(nom_sain "$nom")"
  fi
  precedent=$numero
done

# Pour chaque migration en attente : poussée par pousser_main.sh, revue d'Argus verte, nuit complète verte (D2, point 5).
for nom in "${attente[@]}"; do
  court_nom=$(nom_sain "$nom")
  C=""
  premier=$(fige_git -C "$workspace" log --first-parent --diff-filter=A --reverse --format=%H "$M" -- "db/migrations/$nom" 2>/dev/null) || premier=""
  read -r C _ <<< "$premier"
  case "$C" in ""|*[!0-9a-f]*) refus95 non-poussee "migration non poussée par pousser_main.sh : $court_nom" ;; esac
  poussee=0; revue=0
  # R-20261221-24 : liste fermée de trois noms admis sans la ligne de poussée ni le verdict d'Argus de poussée (appliqués auparavant par le geste de l'auteur) ; la nuit verte reste exigée. Toute autre migration suit la règle 3.
  case "$nom" in
    0055_forbidden_project_lock.sql|0056_flow_t3_suites_trimestres.sql|0057_releve_ro_role.sql) poussee=1; revue=1 ;;
  esac
  if [ "$revue" -eq 0 ] && [ -f "$fichier_poussees" ] && [ ! -L "$fichier_poussees" ]; then
    while IFS=$'\t' read -r _date _forme avant apres court cause _reste; do
      [ "$cause" = poussee ] || continue
      case "$avant$apres" in *[!0-9a-f]*) continue ;; esac
      [ "${#avant}" -eq 40 ] && [ "${#apres}" -eq 40 ] || continue
      fige_git -C "$workspace" merge-base --is-ancestor "$C" "$apres" 2>/dev/null || continue
      fige_git -C "$workspace" cat-file -e "$avant^{commit}" 2>/dev/null || continue
      ! fige_git -C "$workspace" merge-base --is-ancestor "$C" "$avant" 2>/dev/null || continue
      fige_git -C "$workspace" merge-base --is-ancestor "$apres" "$M" 2>/dev/null || continue
      arbre=$(fige_git -C "$workspace" rev-parse --verify -q "$apres^{tree}") || continue
      [ "${arbre:0:12}" = "$court" ] || continue
      poussee=1
      if [ "$(pj revue-poussee "$dossier_revue_poussee/$arbre.json" "$arbre")" = VERT ]; then revue=1; break; fi
    done < "$fichier_poussees"
  fi
  [ "$poussee" -eq 1 ] || refus95 non-poussee "migration non poussée par pousser_main.sh : $court_nom"
  [ "$revue" -eq 1 ] || refus95 revue-absente "revue d'Argus absente : $court_nom"
  nuit=$(pj nuit "$fichier_nuit") || nuit=""
  nuit=${nuit#NUIT }
  case "$nuit" in ""|*[!0-9a-f]*) refus95 nuit-absente "nuit verte absente : $court_nom" ;; esac
  fige_git -C "$workspace" merge-base --is-ancestor "$C" "$nuit" 2>/dev/null || refus95 nuit-absente "nuit verte absente : $court_nom"
done

# --- D3 : le classement du contenu ; rien n'est fait tant qu'une migration est refusée ------------------------------------------------------------------------------------------------------
roles_des=()      # un rôle par migration en attente (vide quand ce n'est pas un rôle de lecture)
schemas_des=()    # les schémas touchés, par migration
relations_des=()  # les relations de la revue du rôle de lecture
i=0
for nom in "${attente[@]}"; do
  court_nom=$(nom_sain "$nom")
  res=$(fige_git -C "$workspace" show "$M:db/migrations/$nom" 2>/dev/null | pj classe "$FIGES/copie/contrats/vues-refusees.json") || res="REFUS illisible"
  case "$res" in
    "OK"*) roles_des[$i]=""; schemas_des[$i]=${res#OK}; relations_des[$i]="" ;;
    "ROLE "*)
      lu=${res#ROLE }
      role=${lu%% *}
      sommet=${lu##* }
      revue_role=$(pj revue "$dossier_revue_role/$court_nom.md" "$sommet") || revue_role=""
      if [ "$revue_role" != "RELATIONS public.schema_migrations" ]; then
        terminer 91 role-non-verifie "$court_nom" "geste de l'auteur : rôle de lecture non vérifié : $court_nom"
      fi
      roles_des[$i]=$role; schemas_des[$i]=""; relations_des[$i]=${revue_role#RELATIONS } ;;
    "REFUS "*) terminer 91 "${res#REFUS }" "$court_nom" "geste de l'auteur : ${res#REFUS } : $court_nom" ;;
    *) terminer 91 illisible "$court_nom" "geste de l'auteur : illisible : $court_nom" ;;
  esac
  i=$((i + 1))
done

# --- Relevés avant toute écriture : (1) un rôle de lecture déjà présent n'est pas créé par cet appel (91, jamais supprimé par restaurer) ; (2) aucun objet hors des schémas touchés ne dépend d'un schéma touché (91) ---
for i in "${!roles_des[@]}"; do
  [ -n "${roles_des[$i]}" ] || continue
  existe=$(run_db role-existe "${roles_des[$i]}") || refus95 base-illisible "état des migrations illisible"
  case "$existe" in
    non) ;;
    oui) terminer 91 role-existant "$(nom_sain "${attente[$i]}")" "geste de l'auteur : rôle de lecture déjà présent : $(nom_sain "${attente[$i]}")" ;;
    *) refus95 base-illisible "état des migrations illisible" ;;
  esac
done
args_dep=()
for i in "${!schemas_des[@]}"; do
  for s in ${schemas_des[$i]}; do args_dep[${#args_dep[@]}]=--schema; args_dep[${#args_dep[@]}]=$s; done
done
if [ "${#args_dep[@]}" -gt 0 ]; then
  dependances=$(run_db dependances-externes "${args_dep[@]}") || refus95 base-illisible "état des migrations illisible"
  [ "$dependances" = 0 ] || terminer 91 dependance-externe - "geste de l'auteur : objet hors des schémas touchés qui en dépend"
fi

# --- D4 : la sauvegarde vérifiée --------------------------------------------------------------------------------------------------------------------------------------------------------
etiquette="$(TZ=Europe/Paris date +%Y-%m-%d)-migrer$(TZ=Europe/Paris date +%H%M)"
dossier_sauvegarde="$donnees/sauvegardes/db-$etiquette"
[ ! -e "$dossier_sauvegarde" ] || refus95 sauvegarde "sauvegarde vérifiée absente"
noms_attente="${attente[*]}"
( cd -- "$epinglee" && /usr/bin/env -i "${ENV_FIGE[@]}" "DB_BACKUP_DATE=$etiquette" /bin/bash "$epinglee/tools/db_backup.sh" >/dev/null 2>&1 ) || refus95 sauvegarde "sauvegarde vérifiée absente"
( cd -- "$epinglee" && /usr/bin/env -i "${ENV_FIGE[@]}" /bin/bash "$epinglee/tools/db_restore_test.sh" --backup "$dossier_sauvegarde" --migrations-attente "$noms_attente" >/dev/null 2>&1 ) || refus95 sauvegarde "sauvegarde vérifiée absente"
lire_empreinte() {
  local sortie ligne="" derniere=""
  sortie=$(run_db empreinte-catalogue) || return 1
  while IFS= read -r ligne; do [ -z "$ligne" ] || derniere=$ligne; done <<< "$sortie"
  [[ $derniere =~ ^[0-9A-Za-z]{1,128}$ ]] || return 1
  printf '%s' "$derniere"
}
empreinte_avant=$(lire_empreinte) || refus95 empreinte "empreinte du catalogue illisible"

# --- D5 : une migration à la fois, la restauration au premier échec ---------------------------------------------------------------------------------------------------------------
mkdir -p -- "$dossier_journal" 2>/dev/null
printf '%s\n' "$$" > "$en_cours" 2>/dev/null
appliquees=()
schemas_touches=""
roles_crees=()
echec() {   # echec <nom> : la restauration, puis 98 ou 99
  local nom=$1 args k s
  journaliser echec 1 "$(nom_sain "$nom")" 0
  args=(restaurer "$dossier_sauvegarde")
  for s in $schemas_touches; do args[${#args[@]}]=--schema; args[${#args[@]}]=$s; done
  for k in "${appliquees[@]}" "$nom"; do args[${#args[@]}]=--migration; args[${#args[@]}]=$k; done
  for k in "${roles_crees[@]}"; do [ -n "$k" ] && { args[${#args[@]}]=--role-cree; args[${#args[@]}]=$k; }; done
  if run_db "${args[@]}" >/dev/null && empreinte_apres=$(lire_empreinte) && [ "$empreinte_apres" = "$empreinte_avant" ]; then
    rm -f -- "$en_cours"
    terminer 98 echec "$(nom_sain "$nom")" "migration en échec : $(nom_sain "$nom") ; sauvegarde restaurée"
  fi
  : > "$marqueur99" 2>/dev/null
  verrou_garde=1
  terminer 99 echec "$(nom_sain "$nom")" "restauration non prouvée : geste de l'auteur"
}
i=0
for nom in "${attente[@]}"; do
  court_nom=$(nom_sain "$nom")
  debut_migration=$(date +%s)
  schemas_touches="$schemas_touches ${schemas_des[$i]}"
  roles_crees[$i]=${roles_des[$i]}   # un rôle absent avant l'appel (relevé plus haut) : l'appel seul peut l'avoir créé
  if ! run_db migrate --une "$nom" >/dev/null; then
    echec "$nom"
  fi
  if [ -n "${roles_des[$i]}" ]; then
    droits=$(run_db droits-role "${roles_des[$i]}") || droits=""
    relations=""
    while IFS= read -r ligne; do
      [[ $ligne =~ ^[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*$ ]] && relations="$relations${relations:+,}$ligne"
    done < <(printf '%s\n' "$droits" | LC_ALL=C sort -u)
    if [ "$relations" != "${relations_des[$i]}" ]; then
      echec "$nom"
    fi
  fi
  appliquees[${#appliquees[@]}]=$nom
  journaliser appliquee 0 "$court_nom" "$(( $(date +%s) - debut_migration ))"
  i=$((i + 1))
done
rm -f -- "$en_cours"
terminer 0 appliquees - "appliquées : ${#appliquees[@]}"
