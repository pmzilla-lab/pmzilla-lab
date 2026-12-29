#!/bin/bash
# Test de l'admission de "build" de l'arbre courant au seul run avant poussée, dans tools/ci_local.sh (change test-strategy-run-prerequisites,
# design D9, H-6 ; exigence « The CI script admits build of the current tree in a session only to the pre-push run » de la spec tooling-local-ci).
# Écrit avant le code, d'après la spécification seule. Le script est COPIÉ dans un dépôt temporaire, de sorte que sa racine, celle du dépôt courant et
# celle du « tests/run_all.sh » parent soient la même racine physique. Parent admis : un faux tests/run_all.sh de ce dépôt, lancé « bash <racine>/tests/run_all.sh --avant-poussee ».
# Doublures seulement : faux Docker et faux Colima de aide_ci_local.sh, PATH isolé ; aucune vraie image, aucun conteneur, aucun réseau.
# Lancement à la main : bash tests/ci_local/test_build_run_avant_poussee.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

MSG61="lancement refusé : session Claude Code ; build se lance dans le Terminal de l'auteur"
nouveau_depot; depot1=$(cd -P "$depot" && pwd -P)
mkdir -p "$depot1/tools"; cp "$SCRIPT" "$depot1/tools/ci_local.sh"; cp "$racine/tools/finish_lock.sh" "$depot1/tools/finish_lock.sh" 2>/dev/null
( cd "$depot1" && git add -A && git commit -q -m "script copié" )
nouveau_depot; depot2=$(cd -P "$depot" && pwd -P)    # une autre racine, avec son propre tests/run_all.sh
depot="$depot1"; CIL="$depot1/tools/ci_local.sh"

# Parents (faux tests/run_all.sh) : ils appellent « build » du script de la racine 1, comme le run avant poussée le ferait.
parent_stub() { # <racine du faux run_all.sh> <dossier courant de l'appel> : réécrit le faux run_all.sh de la racine et le commite
  printf '#!/bin/bash\ncd %s && bash %s build\n' "'$2'" "'$CIL'" > "$1/tests/run_all.sh"
  ( cd "$1" && git add -A && git commit -q -m "parent" )
}
parent_stub "$depot1" "$depot1"; parent_stub "$depot2" "$depot1"   # le parent de la racine 2 appelle le script de la racine 1 DEPUIS la racine 1
# un faux "ps" placé en tête du PATH par la session : il prétend que le parent est le run avant poussée (le script ne doit pas s'y fier)
fp="$tmp/fauxps"; mkdir -p "$fp"
printf '#!/bin/bash\necho "bash %s/tests/run_all.sh --avant-poussee"\n' "$depot1" > "$fp/ps"; chmod +x "$fp/ps"
# un script de la session, hors tests/run_all.sh, qui nomme le run avant poussée dans ses arguments
mkdir -p "$tmp/session"; printf '#!/bin/bash\n# tests/run_all.sh --avant-poussee\ncd %s && bash %s build\n' "'$depot1'" "'$CIL'" > "$tmp/session/run_all.sh"

remise_b() { : > "$FAUX_LOG"; : > "$FX/images"; rm -f "$FX/contexte.tar"; }
refus61() { [ "$code" -eq 61 ] && grep -qF "$MSG61" "$tmp/s" && [ "$(n_appels '^docker build')" -eq 0 ]; }

# --- Scénario « Direct build in a session »
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$CIL" build ) > "$tmp/s" 2>&1; code=$?
verifie "build direct en session : code 61, phrase inchangée, aucune construction (faux Docker)" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 PATH="$fp:$PATH" bash "$CIL" build ) > "$tmp/s" 2>&1; code=$?
verifie "build direct en session avec un faux « ps » en tête du PATH : code 61, aucune construction" "$(refus61; echo $?)"

# --- Scénario « Build from a script of the session »
remise_b
( cd "$depot1" && CLAUDECODE=1 RUN_ALL_AVANT_POUSSEE=1 PMZILLA_AVANT_POUSSEE=1 CI_LOCAL_APPELANT=run_all RUN_ALL_ROOT="$depot1" HOME="$tmp/maison" bash -c "bash '$CIL' build" ) > "$tmp/s" 2>&1; code=$?
verifie "bash -c de la session + variables imitant le run + HOME : code 61, aucune construction" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$tmp/session/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "fichier de la session nommé run_all.sh hors de tests/ du dépôt, avec --avant-poussee : code 61, aucune construction" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$CIL" build --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "argument --avant-poussee passé à build : usage refusé, aucune construction" "$([ $code -ne 0 ] && [ "$(n_appels '^docker build')" -eq 0 ]; echo $?)"

# --- Parent d'une autre racine, ou du même dépôt sans --avant-poussee
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot2/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "parent run_all.sh --avant-poussee d'une AUTRE racine : code 61, aucune construction" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" ) > "$tmp/s" 2>&1; code=$?
verifie "parent run_all.sh de la même racine sans --avant-poussee : code 61, aucune construction" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" --autre ) > "$tmp/s" 2>&1; code=$?
verifie "parent run_all.sh de la même racine avec un autre argument : code 61, aucune construction" "$(refus61; echo $?)"

# --- Scénario « Build called by the pre-push run »
remise_b
cle12=$( cd "$depot1" && bash "$CIL" cle 2>&1 | sed -n 's/.*clé \([0-9a-f]\{12\}\).*/\1/p' | head -1 )   # la clé de HEAD (12 caractères), lue hors session, image absente
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
cle_attendue=$(cut -d' ' -f1 "$FX/images" | head -1)
verifie "parent tests/run_all.sh --avant-poussee de la même racine : code différent de 61" "$([ "$code" -ne 61 ] && ! grep -qF "$MSG61" "$tmp/s"; echo $?)"
verifie "admis : exactement une construction, étiquetée de la clé de HEAD" "$([ "$(n_appels '^docker build')" -eq 1 ] && [ -n "$cle12" ] && [ "${cle_attendue:0:12}" = "$cle12" ] && grep '^docker build' "$FAUX_LOG" | grep -qF "pmzilla-ci:$cle_attendue"; echo $?)"
verifie "admis : l'image de la clé de HEAD est maintenant connue" "$(grep -q "^$cle_attendue " "$FX/images"; echo $?)"
verifie "admis : ni docker run, ni create, ni start (ni up, ni passage, ni autre construction)" "$([ "$(n_appels '^docker run')" -eq 0 ] && [ "$(n_appels '^docker create')" -eq 0 ] && [ "$(n_appels '^docker start')" -eq 0 ]; echo $?)"

# --- Jamais up, même depuis le run avant poussée
printf '#!/bin/bash\ncd %s && bash %s up\n' "'$depot1'" "'$CIL'" > "$depot1/tests/run_all.sh"; ( cd "$depot1" && git add -A && git commit -q -m "parent up" )
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "up depuis le run avant poussée : code 61, aucune construction ni conteneur" "$([ "$code" -eq 61 ] && [ "$(n_appels '^docker build')" -eq 0 ] && [ "$(n_appels '^docker run')" -eq 0 ]; echo $?)"

# --- Scénario « mesure-masquage inchangée » : hors du refus 61 en session, sans appelant reconnu
remise_b; ( cd "$depot1" && git branch -q feat/x main 2>/dev/null; CLAUDECODE=1 bash "$CIL" mesure-masquage feat/x ) > "$tmp/s" 2>&1; code=$?
verifie "mesure-masquage en session directe : jamais le refus 61 (inchangé)" "$([ "$code" -ne 61 ] && ! grep -qF "$MSG61" "$tmp/s"; echo $?)"

# --- Relais borné du build (python3 -I -B -c <relais> entre run_all et ci_local.sh) : processus réels, la table des processus (ps, lsof) est lue telle quelle
# Le relais n'est admis que si SON parent est « bash tests/run_all.sh --avant-poussee » de la même racine ; le chemin relatif est résolu par le dossier courant (lsof) de ce parent.
RELAIS="import os, signal, subprocess, sys; sys.exit(subprocess.call(['bash', '$CIL', 'build'], cwd='$depot1'))"
parent_relais() { # <racine du faux run_all.sh> : run_all.sh qui appelle le script de la racine 1 PAR le relais borné (sous-processus, le parent garde sa ligne de commande et son dossier)
  printf '#!/bin/bash\npython3 -I -B -c "$RELAIS_PY"\n' > "$1/tests/run_all.sh"
  ( cd "$1" && git add -A && git commit -q -m "parent relais" )
}
export RELAIS_PY="$RELAIS"
cle_h=$cle_attendue

# relais dont le parent est le run avant poussée de la même racine (chemin absolu) : admis
parent_relais "$depot1"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "relais admis : parent run_all.sh --avant-poussee de la même racine (chemin absolu) : code différent de 61, une construction" "$([ "$code" -ne 61 ] && ! grep -qF "$MSG61" "$tmp/s" && [ "$(n_appels '^docker build')" -eq 1 ]; echo $?)"
verifie "relais admis : ni docker run, ni create, ni start" "$([ "$(n_appels '^docker run')" -eq 0 ] && [ "$(n_appels '^docker create')" -eq 0 ] && [ "$(n_appels '^docker start')" -eq 0 ]; echo $?)"
# chemin relatif, dossier courant de la même racine (résolu par lsof) : admis
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash tests/run_all.sh --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "relais admis : parent « bash tests/run_all.sh --avant-poussee » relatif, dossier courant de la même racine : code différent de 61, une construction" "$([ "$code" -ne 61 ] && ! grep -qF "$MSG61" "$tmp/s" && [ "$(n_appels '^docker build')" -eq 1 ]; echo $?)"

# relais seul, parent quelconque : 61
printf '#!/bin/bash\npython3 -I -B -c "$RELAIS_PY"\n' > "$tmp/session/relais_seul.sh"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$tmp/session/relais_seul.sh" ) > "$tmp/s" 2>&1; code=$?
verifie "relais seul, parent quelconque (script de la session) : code 61, aucune construction" "$(refus61; echo $?)"
printf '#!/bin/bash\npython3 -I -B -c "$RELAIS_PY"\n' > "$tmp/session/run_all.sh"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$tmp/session/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "relais dont le parent est un run_all.sh --avant-poussee HORS de tests/ du dépôt : code 61, aucune construction" "$(refus61; echo $?)"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" ) > "$tmp/s" 2>&1; code=$?
verifie "relais dont le parent est run_all.sh de la même racine sans --avant-poussee : code 61, aucune construction" "$(refus61; echo $?)"
# relais dont le parent est le run avant poussée d'une AUTRE racine : 61
parent_relais "$depot2"
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot2/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "relais dont le parent est run_all.sh --avant-poussee d'une AUTRE racine (chemin absolu) : code 61, aucune construction" "$(refus61; echo $?)"
# chemin relatif résolu par le dossier courant d'une autre racine (lsof) : 61 ; le sous-shell appelle le script de la racine 1 depuis la racine 1
parent_relais "$depot2"   # le relais appelle le script de la racine 1 depuis la racine 1 (cwd du sous-processus) ; le parent garde SON dossier courant
remise_b; ( cd "$depot2" && CLAUDECODE=1 bash tests/run_all.sh --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "relais, parent « bash tests/run_all.sh --avant-poussee » relatif au dossier courant d'une AUTRE racine (lsof) : code 61, aucune construction" "$(refus61; echo $?)"
# up par le relais : jamais admis
printf '#!/bin/bash\npython3 -I -B -c "import os, signal, subprocess, sys; sys.exit(subprocess.call([\x27bash\x27, \x27%s\x27, \x27up\x27], cwd=\x27%s\x27))"\n' "$CIL" "$depot1" > "$depot1/tests/run_all.sh"; ( cd "$depot1" && git add -A && git commit -q -m "parent relais up" )
remise_b; ( cd "$depot1" && CLAUDECODE=1 bash "$depot1/tests/run_all.sh" --avant-poussee ) > "$tmp/s" 2>&1; code=$?
verifie "up par le relais depuis le run avant poussée : code 61, aucune construction ni conteneur" "$([ "$code" -eq 61 ] && [ "$(n_appels '^docker build')" -eq 0 ] && [ "$(n_appels '^docker run')" -eq 0 ]; echo $?)"

echo "---"; echo "$ok réussis, $ko échecs"
[ "$ko" -eq 0 ]
