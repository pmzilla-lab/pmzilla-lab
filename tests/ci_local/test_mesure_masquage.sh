#!/bin/bash
# Test du mode `mesure-masquage <branche>` de tools/ci_local.sh et de l'alerte précoce de `run <branche>` pour une branche de masquage (change trains-sans-auteur, tâche 8.3,
# design D9 ; R-20261128-36). Écrit avant le code, d'après la spécification seule (design D8 à D11, spec tooling-masking-gate), sans lire tools/ci_local.sh ni ci/passage.sh.
# Même méthode que tests/ci_local/test_ci_local.sh : dépôts Git temporaires, faux Docker et faux Colima qui journalisent leurs arguments, fichier des verdicts et dossier de
# données factices. Aucune vraie image, aucun conteneur, aucun réseau, aucune donnée réelle.
# Lancement à la main : bash tests/ci_local/test_mesure_masquage.sh
set -u
racine="$(cd "$(dirname "$0")/../.." && pwd)"
SCRIPT="$racine/tools/ci_local.sh"
tmp=$(mktemp -d) || exit 1
trap 'chmod -R u+w "$tmp" 2>/dev/null; rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin" "$tmp/t"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi
}
export FX="$tmp/fx"; mkdir -p "$FX"
export FAUX_LOG="$tmp/log"; : > "$FAUX_LOG"

# Faux Docker : « run » garde l'archive reçue sur l'entrée (archive-<n>.tar) et le texte intérieur (interieur-<n>), puis imprime selon FAUX_MODE :
#   mesure_ok    deux lignes de compte « ci_passage : mesure masquage : <vue> : <cellules> <masquees> » suivies d'une ligne de clé par cellule masquée, code 0
#   mesure_vide  aucune ligne, code 1 (un générateur ou une fonction de masquage qui échoue)
#   base_vert    la ligne TOTAL, « phase portable : verte » puis « phase base : verte », code 0
#   base_ecart   comme base_vert mais la phase base est rouge avec la cause du design D9, code 1
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
echo "docker $*" >> "$FAUX_LOG"
case "${1:-}" in
  info) [ "${FAUX_DOCKER_ARRETE:-0}" = "1" ] && exit 1; [ -n "${FAUX_INFO:-}" ] && echo "$FAUX_INFO"; exit 0 ;;
  image)
    [ "${2:-}" = inspect ] || exit 0
    case "${3:-}" in
      pmzilla-ci:*) cle=${3#pmzilla-ci:}; grep -q "^$cle " "$FX/images" 2>/dev/null; exit $? ;;
      *) exit 0 ;;
    esac ;;
  create|start) exit 0 ;;
  images)
    if printf '%s ' "$@" | grep -q 'reference=pmzilla-ci '; then [ -f "$FX/images" ] && cut -d' ' -f1 "$FX/images"; exit 0; fi
    base=""; for a in "$@"; do case "$a" in label=pmzilla.ci.base=*) base=${a#label=pmzilla.ci.base=} ;; esac; done
    grep -q " $base\$" "$FX/images" 2>/dev/null && echo "id-image"; exit 0 ;;
  build)
    cat > "$FX/contexte.tar"
    cle=""; base=""; prec=""
    for a in "$@"; do
      case "$prec" in --tag) cle=${a#pmzilla-ci:} ;; --label) case "$a" in pmzilla.ci.base=*) base=${a#pmzilla.ci.base=} ;; esac ;; esac
      prec=$a
    done
    echo "$cle $base" >> "$FX/images"; exit 0 ;;
  run)
    n=$(( $(cat "$FX/n_run" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FX/n_run"
    cat > "$FX/archive-$n.tar"
    prec=""; for a in "$@"; do [ "$prec" = -c ] && printf '%s' "$a" > "$FX/interieur-$n"; prec=$a; done
    case "${FAUX_MODE:-mesure_ok}" in
      mesure_ok)
        echo "ci_passage : mesure masquage : vue_a : 40 27"
        for n in $(seq 1 27); do printf 'ci_passage : cle masquage : vue_a : tickets : %064x : masquee\n' "$n"; done
        echo "ci_passage : mesure masquage : vue_b : 12 3"
        for n in 1 2 3; do printf 'ci_passage : cle masquage : vue_b : tickets : %064x : masquee\n' "$n"; done
        exit 0 ;;
      mesure_vide) echo "erreur : le chargeur du jeu synthétique a échoué" >&2; exit 1 ;;
      base_vert)
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "TOTAL : 1 tests dans 1 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase base : verte · 9 s"
        echo "ci_passage : phase e2e : verte · 3 tests · 12 s"   # Aligné par le développeur (hypothèse de forme du testeur) : la preuve de D6 exige les trois phases vertes
        exit 0 ;;
      base_ecart)
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "ci_passage : phase base : rouge · 9 s : mesure du masquage hors de la prédiction (vue_a : hors-bande)"
        exit 1 ;;
    esac ;;
  rm) exit 0 ;;
esac
exit 0
SCRIPT
cat > "$bin/colima" <<'SCRIPT'
#!/bin/bash
echo "colima $*" >> "$FAUX_LOG"
if [ "${1:-}" = ssh ]; then
  echo "Filesystem     1024-blocks      Used Available Capacity Mounted on"
  echo "/dev/vda1        100000000  50000000 50000000      50% /var/lib/docker"
fi
exit 0
SCRIPT
chmod +x "$bin/docker" "$bin/colima"
export PATH="$bin:$PATH"
export CI_LOCAL_DOCKER="$bin/docker" CI_LOCAL_COLIMA="$bin/colima"
export PMZILLA_LAB_DATA="$tmp/donnees"; mkdir -p "$PMZILLA_LAB_DATA"
export TMPDIR="$tmp/t"
export GIT_CONFIG_GLOBAL="$tmp/gitconfig" GIT_CONFIG_NOSYSTEM=1
: > "$GIT_CONFIG_GLOBAL"
export GIT_AUTHOR_NAME=essai GIT_AUTHOR_EMAIL=essai@exemple.invalid GIT_COMMITTER_NAME=essai GIT_COMMITTER_EMAIL=essai@exemple.invalid
unset CI_LOCAL_VERDICTS CI_LOCAL_PREUVES CI_LOCAL_PREUVES_INDEX FINISH_LOCK_TOKEN FAUX_MODE FAUX_DOCKER_ARRETE DBTEST_PORT FAUX_INFO CLAUDECODE
export CI_LOCAL_COLIMA_PROFIL="$tmp/profil-colima.yaml"; : > "$CI_LOCAL_COLIMA_PROFIL"
export CI_LOCAL_VERDICTS="$tmp/verdicts"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves"; : > "$CI_LOCAL_PREUVES"

image_outil=$(grep -E '^[[:space:]]+image:' "$racine/docker-compose.yml" | head -1 | sed -E 's/^[[:space:]]+image:[[:space:]]*//; s/["[:space:]]//g')
depot="$tmp/depot"; mkdir -p "$depot"
( cd "$depot" && git init -q && git checkout -q -b main
  mkdir -p ci docs/pmzilla tests tools
  printf 'FROM node:26-slim@sha256:%s\n' "$(printf 'b%.0s' $(seq 64))" > ci/Dockerfile
  printf 'components:\n  - {name: library/node, kind: docker-image, pinned_in: CI Dockerfile, upstream: Docker Hub tags, procedure: Update the CI image}\n' > docs/pmzilla/composants.yaml
  echo "3.14" > .python-version
  printf '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml}"\n' > tests/run_all.sh
  printf 'local.txt\n' > .gitignore
  echo "a" > a.txt
  echo "MARQUE-MAIN-UNIQUE" > principal.txt
  echo "# vues" > tools/flow_views.py
  printf 'tools/flow_views.py\n' > tools/finish_masking_paths.txt            # le classeur est fermé sans ses deux listes (suivi-bascule)
  printf '# liste unique du banc : un motif inerte\ntools/inerte_du_banc.py\n' > tools/voie_protegee_paths.txt
  printf 'services:\n  db:\n    image: %s\n' "$image_outil" > docker-compose.yml
  git add -A && git commit -q -m "départ"
  git update-ref refs/remotes/origin/main main
  # branche de masquage : touche le chemin des vues (liste du masquage) ; branche ordinaire : touche un fichier sans rapport
  git checkout -q -b feat/masquage-t1 && echo "MARQUE-BRANCHE-MASQUAGE" > principal.txt && echo "# vues changées" > tools/flow_views.py && git add -A && git commit -q -m "masquage"
  git checkout -q main && git checkout -q -b feat/ordinaire && echo "MARQUE-BRANCHE-ORDINAIRE" > principal.txt && echo "b" > a.txt && git add -A && git commit -q -m "ordinaire"
  git checkout -q main && git checkout -q -b feat/liste-retiree && git rm -q tools/finish_masking_paths.txt && echo "# vues retirées" > tools/flow_views.py && git add -A && git commit -q -m "liste retirée"   # le classeur répond en code 4
  git checkout -q main )
remise() { : > "$FAUX_LOG"; rm -f "$FX"/archive-*.tar "$FX"/interieur-* "$FX/n_run" "$FX/contexte.tar"; : > "$CI_LOCAL_VERDICTS"; : > "$CI_LOCAL_PREUVES"; }
lance() { ( cd "$depot" && bash "$SCRIPT" "$@" ) > "$tmp/s" 2>&1; code=$?; }
n_appels() { grep -c -- "$1" "$FAUX_LOG"; }
derniere() { tail -1 "$tmp/s"; }
etat_depot() { ( cd "$depot" && { git for-each-ref; git ls-files -s; git rev-parse HEAD; } | cksum ); }
rapports() { ls "$PMZILLA_LAB_DATA"/ci/rapport-* 2>/dev/null | wc -l | tr -d ' '; }
dans_archive() { grep -aqF -- "$2" "$FX/archive-$1.tar"; }   # <n> <texte> : le texte est dans l'archive reçue par le n-ième conteneur

: > "$FX/images"
( cd "$depot" && bash "$SCRIPT" build ) > "$tmp/b" 2>&1
etat0=$(etat_depot)

# --- mode mesure-masquage <branche> (design D9 : un passage par arbre, des lignes seulement, jamais une preuve)
remise; FAUX_MODE=mesure_ok lance mesure-masquage feat/masquage-t1
verifie "mesure-masquage : un seul conteneur lancé pour la branche, code 0 (« one run per tree »)" "$([ $code -eq 0 ] && [ "$(n_appels '^docker run')" -eq 1 ]; echo $?)"
verifie "mesure-masquage : le conteneur reçoit l'arbre de la branche demandée et pas celui de main (« one run per tree, main's tree and the tip's »)" "$(dans_archive 1 MARQUE-BRANCHE-MASQUAGE && ! dans_archive 1 MARQUE-MAIN-UNIQUE; echo $?)"
verifie "mesure-masquage : la sortie porte une ligne « ci_passage : mesure masquage : <vue> : <cellules> <masquees> » par vue (deux nombres, jamais la marque « - »), telle que le conteneur l'imprime (« prints one line per view »)" "$(grep -qxF 'ci_passage : mesure masquage : vue_a : 40 27' "$tmp/s" && grep -qxF 'ci_passage : mesure masquage : vue_b : 12 3' "$tmp/s" && [ "$(grep -c '^ci_passage : mesure masquage : ' "$tmp/s")" -eq 2 ] && ! grep -q '^ci_passage : mesure masquage : .* -$' "$tmp/s"; echo $?)"
verifie "mesure-masquage : la sortie porte une ligne de clé par cellule masquée de chaque vue (27 et 3), de la forme « ci_passage : cle masquage : <vue> : <colonne> : <empreinte> : masquee » (scénario « Keys printed per tree »)" "$([ "$(grep -c '^ci_passage : cle masquage : vue_a : tickets : [0-9a-f]\{64\} : masquee$' "$tmp/s")" -eq 27 ] && [ "$(grep -c '^ci_passage : cle masquage : vue_b : tickets : [0-9a-f]\{64\} : masquee$' "$tmp/s")" -eq 3 ]; echo $?)"
verifie "mesure-masquage : aucun verdict, aucune preuve, aucun rapport (« never a proof, a verdict or a report »)" "$([ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ] && [ "$(rapports)" -eq 0 ] && ! grep -q 'verdict' "$tmp/s"; echo $?)"
verifie "mesure-masquage : le dépôt n'est pas modifié (aucune référence, aucun fichier suivi)" "$([ "$(etat_depot)" = "$etat0" ] && [ -z "$(git -C "$depot" status --porcelain)" ]; echo $?)"
verifie "mesure-masquage : le texte intérieur ne lance aucune suite (« runs only the migrations, the loader and the reader »)" "$([ -s "$FX/interieur-1" ] && ! grep -q 'run_all' "$FX/interieur-1"; echo $?)"
# Change test-strategy-test-database-mark (design D4, scénario « Measure poses after each reset ») : le script de remise à zéro envoie l'instruction de pose juste après CREATE DATABASE pmzilla, dans la même connexion (aucune connexion ouverte entre les deux)
verifie "mesure-masquage : la remise à zéro pose la marque (ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui') après CREATE DATABASE pmzilla, dans la même connexion" "$(python3 -I -c '
import re, sys
texte = open(sys.argv[1], encoding="utf-8").read()
creation = texte.find("CREATE DATABASE pmzilla")
pose = re.search(r"ALTER DATABASE pmzilla SET pmzilla_lab\.base_jetable\s*=\s*." + chr(123) + "0,12" + chr(125) + "oui", texte[creation:]) if creation >= 0 else None
sys.exit(0 if pose and "psycopg.connect" not in texte[creation:creation + pose.start()] else 1)
' "$FX/interieur-1"; echo $?)"

remise; FAUX_MODE=mesure_ok lance mesure-masquage main
verifie "mesure-masquage main : l'arbre de main seul est envoyé (le second passage du design D9)" "$([ $code -eq 0 ] && [ "$(n_appels '^docker run')" -eq 1 ] && dans_archive 1 MARQUE-MAIN-UNIQUE && ! dans_archive 1 MARQUE-BRANCHE-MASQUAGE; echo $?)"

remise; FAUX_MODE=mesure_vide lance mesure-masquage feat/masquage-t1
verifie "mesure-masquage : conteneur en échec sans ligne de mesure, code non nul, aucun verdict vert, aucune ligne de mesure inventée (« recalculation impossible »)" "$([ $code -ne 0 ] && ! grep -q '^ci_passage : mesure masquage : ' "$tmp/s" && ! grep -q 'verdict vert' "$tmp/s" && [ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ]; echo $?)"

# --- usage et refus d'entrée du mode
remise; lance mesure-masquage
verifie "mesure-masquage sans branche : usage refusé (code 2), Docker non appelé" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance mesure-masquage feat/masquage-t1 en-trop
verifie "mesure-masquage avec un argument en trop : usage refusé (code 2), Docker non appelé" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance mesure-masquage inconnue
verifie "mesure-masquage d'une branche inconnue : code 4 et la phrase « ci_local : branche inconnue : inconnue » comme pour run, aucun conteneur" "$([ $code -eq 4 ] && grep -qxF 'ci_local : branche inconnue : inconnue' "$tmp/s" && [ "$(n_appels '^docker run')" -eq 0 ]; echo $?)"
remise; FAUX_DOCKER_ARRETE=1 lance mesure-masquage feat/masquage-t1
verifie "mesure-masquage : Docker ne répond pas, code 3, aucun conteneur" "$([ $code -eq 3 ] && [ "$(n_appels '^docker run')" -eq 0 ]; echo $?)"

# --- preuve complète d'une branche de masquage (design D9, « In the session's complete proof too ») : l'archive d'origin/main part en plus, un écart rend la phase base rouge
remise; FAUX_MODE=base_vert lance run feat/masquage-t1
verifie "run d'une branche de masquage : l'archive d'origin/main est envoyée en plus de celle de la branche (« sends in addition the archive of origin/main »)" "$([ "$(n_appels '^docker run')" -eq 1 ] && dans_archive 1 MARQUE-MAIN-UNIQUE && dans_archive 1 MARQUE-BRANCHE-MASQUAGE; echo $?)"
verifie "run d'une branche de masquage conforme : verdict vert et une ligne de preuve écrite (témoin : l'absence de ligne du cas suivant vient de l'écart, pas du dispositif)" "$([ $code -eq 0 ] && derniere | grep -q 'verdict vert' && [ -s "$CI_LOCAL_PREUVES" ]; echo $?)"
remise; FAUX_MODE=base_vert lance run feat/ordinaire
verifie "run d'une branche sans masquage : l'archive d'origin/main n'est pas envoyée, le comportement existant ne change pas" "$([ $code -eq 0 ] && [ "$(n_appels '^docker run')" -eq 1 ] && dans_archive 1 MARQUE-BRANCHE-ORDINAIRE && ! dans_archive 1 MARQUE-MAIN-UNIQUE; echo $?)"
remise; FAUX_MODE=base_vert lance run feat/liste-retiree
verifie "alerte précoce : le classeur répond en code 4 (liste du masquage retirée au sommet) : le run continue et DIT que l'alerte n'est pas lancée, l'archive d'origin/main n'est pas envoyée (revue d'Argus, P4)" "$([ $code -eq 0 ] && grep -qF 'alerte précoce du masquage non lancée' "$tmp/s" && ! dans_archive 1 ci-origin-main.tar; echo $?)"   # le fichier de l'archive d'origin/main n'est pas dans l'entrée (principal.txt, lui, est celui de main dans toute branche)
verifie "témoin de l'alerte précoce : une branche de masquage conforme porte bien le fichier ci-origin-main.tar dans son archive" "$(remise; FAUX_MODE=base_vert lance run feat/masquage-t1; dans_archive 1 ci-origin-main.tar; echo $?)"
remise; FAUX_MODE=base_ecart lance run feat/masquage-t1
verifie "run d'une branche de masquage dont la mesure sort de la prédiction : phase base rouge, code 1, la cause du design D9 relayée, verdict rouge" "$([ $code -eq 1 ] && grep -qF 'ci_passage : phase base : rouge · 9 s : mesure du masquage hors de la prédiction (vue_a : hors-bande)' "$tmp/s" && derniere | grep -q 'verdict rouge'; echo $?)"
verifie "run d'une branche de masquage dont la mesure sort de la prédiction : aucune ligne de preuve écrite, donc la preuve manque (« no proof line is written »)" "$([ ! -s "$CI_LOCAL_PREUVES" ]; echo $?)"

# --- alerte précoce : les fonctions ms_* du texte intérieur, exécutées pour de vrai (B3 de la revue, tour 2). Seul ms_arbre est remplacé par un faux qui rend les lignes
# posées dans $MA/main.txt (arbre d'origin/main) et $MA/sommet.txt (arbre de la branche) ; la comparaison est celle de tools/porte_masquage.py. Faux déclaré : le conteneur, la base,
# le chargeur et le lecteur (couverts par le mode mesure-masquage et la mesure de la tâche 7.5).
debut_m=$(grep -n '^read -r -d .. MESURE_SH' "$SCRIPT" | head -1 | cut -d: -f1)
fin_m=$(grep -n '^FIN_MESURE$' "$SCRIPT" | head -1 | cut -d: -f1)
sed -n "$((debut_m + 1)),$((fin_m - 1))p" "$SCRIPT" > "$tmp/mesure.sh"
export MA="$tmp/ma"
pose() { # <change> <prediction json ou rien> : l'arbre de main avec sa prédiction
  rm -rf "$MA"; mkdir -p "$MA/main-tree/openspec/changes/$1"
  [ -z "${2:-}" ] || printf '%s\n' "$2" > "$MA/main-tree/openspec/changes/$1/prediction-masquage.json"
}
lignes() { # <masquees> [<publiees> [<absentes>]] : la ligne de compte puis les clés (publiées 1..p, absentes ensuite sans ligne, masquées après) ; main : 27 masquées, clés 1 à 27
  local m=$1 p=0 s=0 n
  [ $# -ge 2 ] && p=$2; [ $# -ge 3 ] && s=$3
  printf 'ci_passage : mesure masquage : v_demo : 100 %s\n' "$m"
  for ((n = 1; n <= p; n++)); do printf 'ci_passage : cle masquage : v_demo : tickets : %064x : publiee\n' "$n"; done
  for ((n = p + s + 1; n <= p + s + m; n++)); do printf 'ci_passage : cle masquage : v_demo : tickets : %064x : masquee\n' "$n"; done
}
alerte() { # <change> : rend le code dans acode, la sortie dans $tmp/al
  ( cd "$racine" && HOME="$MA" CI_MASQUAGE_CHANGE="$1" bash -c 'source "$MA/../mesure.sh"; ms_arbre() { case "$1" in */main-tree) cat "$MA/main.txt" ;; *) cat "$MA/sommet.txt" ;; esac; }; ms_alerte' ) > "$tmp/al" 2>&1
  acode=$?
}
PREDIT='{"format": 1, "vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}], "decision": null}'
PERMIS='{"format": 1, "vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "permises"}], "decision": "R-20261130-12"}'

pose demo ""; mkdir -p "$MA"; lignes 27 > "$MA/main.txt"; lignes 28 > "$MA/sommet.txt"
alerte demo
verifie "alerte : prédiction absente à origin/main (masking-cross-measure) : l'invariant par défaut s'applique, branche neutre : code 0 et aucune sortie (remplace la ligne « non lancée » de l'ancien format)" "$([ $acode -eq 0 ] && [ ! -s "$tmp/al" ]; echo $?)"
lignes 28 1 > "$MA/sommet.txt"
alerte demo
verifie "alerte : sans prédiction, une clé masquée sur main publiée au sommet : code 1 et la cause demasquees-interdites" "$([ $acode -eq 1 ] && grep -qxF 'mesure du masquage hors de la prédiction (v_demo : demasquees-interdites)' "$tmp/al"; echo $?)"
alerte 'a b'
verifie "alerte : change de la branche illisible : code 0 et une ligne « non lancée »" "$([ $acode -eq 0 ] && [ "$(wc -l < "$tmp/al" | tr -d ' ')" -eq 1 ] && grep -qF 'alerte précoce du masquage non lancée' "$tmp/al"; echo $?)"

pose demo "$PREDIT"; lignes 27 > "$MA/main.txt"; lignes 40 > "$MA/sommet.txt"
alerte demo
verifie "alerte : une mesure hors de la prédiction : code 1 et la cause (seul écart qui rend la phase rouge)" "$([ $acode -eq 1 ] && grep -qxF 'mesure du masquage hors de la prédiction (v_demo : hors-bande)' "$tmp/al"; echo $?)"

lignes 27 > "$MA/main.txt"; lignes 28 0 1 > "$MA/sommet.txt"
alerte demo
verifie "alerte : clé masquée sur main absente au sommet avec « aucune », dans la bande : code 0 (phase non rouge) et une seule ligne qui dit l'inconnu" "$([ $acode -eq 0 ] && [ "$(wc -l < "$tmp/al" | tr -d ' ')" -eq 1 ] && grep -qF 'inconnu' "$tmp/al" && grep -qF 'v_demo' "$tmp/al"; echo $?)"

pose demo "$PERMIS"; lignes 27 > "$MA/main.txt"; lignes 28 0 1 > "$MA/sommet.txt"
alerte demo
verifie "alerte : témoin, vue « permises » dans la bande avec clé inconnue : code 0 et aucune sortie" "$([ $acode -eq 0 ] && [ ! -s "$tmp/al" ]; echo $?)"

# --- la mesure n'imprime plus de marque d'inconnu ni de troisième nombre : le texte intérieur lit les clés du lecteur de l'arbre
verifie "mesure : le texte intérieur lit les clés par masked-cell-keys et n'imprime ni la marque « - » ni un troisième nombre en dur" "$(grep -qF 'masked-cell-keys' "$tmp/mesure.sh" && ! grep -qF '\3 \2 -' "$tmp/mesure.sh" && ! grep -qF '\3 \2 0' "$tmp/mesure.sh"; echo $?)"

# --- masking-gate-simple-flow, tache 1.6 (spec tooling-masking-gate, scenario « Early warning on a branch named freely » ; design D5) : l'alerte precoce ne prend plus le change du nom de la branche.
# Ecrit depuis la specification seule. Faux declare : Docker (journal des arguments) ; le texte interieur n'est pas execute ici, seule l'entree donnee au conteneur est lue (hypothese H-8 : la valeur
# du change ne vient plus du nom de la branche ; son transport exact reste au choix du code).
( cd "$depot" && git checkout -q main && git checkout -q -b feat/correctif-nuit && mkdir -p openspec/changes/masking-example \
  && echo "spec" > openspec/changes/masking-example/spec.md && echo "# vues changees (nuit)" > tools/flow_views.py && git add -A && git commit -q -m "correctif libre" \
  && git checkout -q main && git checkout -q -b fix/zz-autre-nom-t4 feat/correctif-nuit && git checkout -q main )
remise; FAUX_MODE=base_vert lance run feat/correctif-nuit
verifie "alerte precoce, branche nommee librement : le run part (code 0) et l'archive d'origin/main est envoyee (la branche touche le masquage)" "$([ $code -eq 0 ] && [ "$(n_appels '^docker run')" -eq 1 ] && dans_archive 1 ci-origin-main.tar; echo $?)"
verifie "alerte precoce, branche nommee librement : le change n'est pas pris du nom de la branche (aucun CI_MASQUAGE_CHANGE=correctif-nuit dans les arguments du conteneur)" "$(! grep -qF 'CI_MASQUAGE_CHANGE=correctif-nuit' "$FAUX_LOG"; echo $?)"
cp "$FAUX_LOG" "$tmp/log-nom-1"
remise; FAUX_MODE=base_vert lance run fix/zz-autre-nom-t4
verifie "alerte precoce : deux branches au meme sommet, de noms differents, recoivent la meme valeur du change dans les arguments du conteneur (le nom n'est pas lu)" "$([ "$(grep -o 'CI_MASQUAGE_CHANGE=[^ ]*' "$tmp/log-nom-1" | sort -u)" = "$(grep -o 'CI_MASQUAGE_CHANGE=[^ ]*' "$FAUX_LOG" | sort -u)" ]; echo $?)"

# --- masking-gate-simple-flow, tache 1.6 : valeur EXACTE du change donnee au conteneur (revue d'Argus au sommet f1e6511ea, F2 : une valeur vide, lecteur en echec, laissait tout vert)
valeurs() { grep -o -- '--env CI_MASQUAGE_CHANGE=[^ ]*' "$FAUX_LOG" | sed 's/^--env CI_MASQUAGE_CHANGE=//' | sort -u; }
( cd "$depot" && git checkout -q main && git checkout -q -b feat/deux-changes && mkdir -p openspec/changes/masking-example openspec/changes/masking-other \
  && echo "spec" > openspec/changes/masking-example/spec.md && echo "spec" > openspec/changes/masking-other/spec.md && echo "# vues a deux changes" > tools/flow_views.py \
  && git add -A && git commit -q -m "deux changes" && git checkout -q main )
remise; FAUX_MODE=base_vert lance run feat/correctif-nuit
verifie "alerte precoce, un change propre : le conteneur recoit exactement CI_MASQUAGE_CHANGE=masking-example" "$([ "$(valeurs)" = "masking-example" ]; echo $?)"
remise; FAUX_MODE=base_vert lance run feat/masquage-t1
verifie "alerte precoce, aucun change propre : le conteneur recoit exactement CI_MASQUAGE_CHANGE=-" "$([ "$(valeurs)" = "-" ]; echo $?)"
remise; FAUX_MODE=base_vert lance run feat/deux-changes
verifie "alerte precoce, plusieurs changes propres : le conteneur recoit exactement CI_MASQUAGE_CHANGE=+" "$([ "$(valeurs)" = "+" ]; echo $?)"

# --- revue d'Argus au sommet f1e6511ea, F1 : la copie figee ne contient que les fichiers de tools/outils_figes/liste.txt ; l'alerte precoce doit y recevoir la meme valeur que depuis le depot
copie_figee() { # <dossier> : les seules lignes « C <chemin> » de la liste fermee, meme disposition que rafraichir.sh
  local type chemin
  while read -r type chemin _; do
    [ "$type" = C ] || continue
    mkdir -p "$1/$(dirname "$chemin")" && cp "$racine/$chemin" "$1/$chemin" || return 1
  done < "$racine/tools/outils_figes/liste.txt"
}
lance_fige() { # <dossier> <arguments...>
  local d=$1; shift
  ( cd "$depot" && bash "$d/tools/ci_local.sh" "$@" ) > "$tmp/s" 2>&1; code=$?
}
copie_figee "$tmp/fige"
remise; FAUX_MODE=base_vert lance_fige "$tmp/fige" run feat/correctif-nuit
verifie "copie figee (temoin) : le run d'une branche de masquage part (code 0) avec l'archive d'origin/main" "$([ $code -eq 0 ] && dans_archive 1 ci-origin-main.tar; echo $?)"
verifie "copie figee faite des seuls fichiers de liste.txt : le conteneur recoit CI_MASQUAGE_CHANGE=masking-example, comme depuis le depot (F1)" "$([ "$(valeurs)" = "masking-example" ]; echo $?)"

# --- alerte precoce avec les valeurs « - » et « + » (D5)
pose demo ""; mkdir -p "$MA"; lignes 27 > "$MA/main.txt"; lignes 28 1 > "$MA/sommet.txt"
alerte -
verifie "alerte « - » : aucun change propre, une cle masquee sur main publiee au sommet : code 1 et demasquees-interdites (invariant)" "$([ $acode -eq 1 ] && grep -qF 'demasquees-interdites' "$tmp/al"; echo $?)"
lignes 28 > "$MA/sommet.txt"
alerte -
verifie "alerte « - » : aucun change propre, branche neutre : code 0, aucune sortie" "$([ $acode -eq 0 ] && [ ! -s "$tmp/al" ]; echo $?)"
alerte +
verifie "alerte « + » : plusieurs changes propres : code 0 et une seule ligne qui le dit" "$([ $acode -eq 0 ] && [ "$(wc -l < "$tmp/al" | tr -d ' ')" -eq 1 ] && grep -qF 'plusieurs changes propres' "$tmp/al"; echo $?)"

# --- F1, suite : un lecteur en echec se dit par sa cause, distincte d'un nom de change illisible (un ancien porte_masquage.py, sans examiner, comme celui reste dans la copie figee).
# Hypothese : la ligne nomme le « lecteur » ; elle peut venir de l'hote ou de ms_alerte, les deux sorties sont lues.
copie_figee "$tmp/fige-ancien"
printf 'def change_de(branche):\n    return branche\n' > "$tmp/fige-ancien/tools/porte_masquage.py"
remise; FAUX_MODE=base_vert lance_fige "$tmp/fige-ancien" run feat/correctif-nuit
cp "$tmp/s" "$tmp/s-ancien"
alerte "$(valeurs)"
verifie "lecteur du change en echec : une ligne nomme le lecteur comme cause, pas « change de la branche illisible »" "$(cat "$tmp/s-ancien" "$tmp/al" | grep -a 'alerte précoce du masquage non lancée' | grep -qi 'lecteur' && ! grep -qF 'change de la branche illisible' "$tmp/al"; echo $?)"

# --- scenario « Early warning on a branch named freely » de bout en bout : change archive par la branche, prediction d'origin/main en bande 0 a 0, une cellule de plus masquee au sommet (en dernier : origin/main avance)
( cd "$depot" && git checkout -q main && mkdir -p openspec/changes/masking-example \
  && printf '%s\n' '{"format": 1, "vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 0}, "demasquees": "aucune"}], "decision": null}' > openspec/changes/masking-example/prediction-masquage.json \
  && git add -A && git commit -q -m "prediction sur main" && git update-ref refs/remotes/origin/main main \
  && git checkout -q -b feat/nuit-archive && mkdir -p openspec/changes/archive && git mv openspec/changes/masking-example openspec/changes/archive/2026-12-20-masking-example \
  && echo "# vues changees (archive)" > tools/flow_views.py && git add -A && git commit -q -m "archive" && git checkout -q main )
remise; FAUX_MODE=base_vert lance run feat/nuit-archive
recu=$(valeurs)
pose masking-example '{"format": 1, "vues": [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 0}, "demasquees": "aucune"}], "decision": null}'
lignes 27 > "$MA/main.txt"; lignes 28 > "$MA/sommet.txt"
alerte "$recu"
verifie "branche nommee librement qui archive son change : la valeur recue est masking-example et la phase base est rouge hors-bande" "$([ "$recu" = masking-example ] && [ $acode -eq 1 ] && grep -qF 'mesure du masquage hors de la prédiction (v_demo : hors-bande)' "$tmp/al"; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
