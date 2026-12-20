#!/bin/bash
# Test d'acceptation de l'étape de chargement partagée (change mothra-public-demo-local, tranche 1, tâche 6.1, design DM9 ; ligne G « Demo and end-to-end load the slice 1 dataset ») :
# e2e_charger de tools/e2e_steps.sh lance le chargeur du jeu de la tranche 1 (tests/mothra_donnees/tranche1.py : le jeu de base plus le supplément), pour la démo et pour le mode
# de bout en bout. Faux uv en tête du PATH : il note ses arguments ; aucune base, aucun Docker, aucune donnée réelle. Écrit avant le code : rouge tant que e2e_charger lance
# jeu_synthetique.py seul. Lancement à la main : bash tests/db_scripts/test_charger_tranche1.sh
set -u
unset E2E_CMD_CHARGEUR DBTEST_E2E_CHARGEUR DBTEST_PORT PMZILLA_LAB_DB_PORT PMZILLA_LAB_DB_URL
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi
}
export FAUX_LOG="$tmp/uv.log"; : > "$FAUX_LOG"
printf '#!/bin/bash\necho "uv $*" >> "$FAUX_LOG"\nexit 0\n' > "$bin/uv"; chmod +x "$bin/uv"
export PATH="$bin:$PATH"

charge() { # étape partagée dans un processus neuf, comme la démo et le mode de bout en bout la sourcent
  : > "$FAUX_LOG"
  ( cd "$racine" && bash -c '. tools/e2e_steps.sh; e2e_retraits; E2E_VARIABLES_BASE=(); E2E_PORT_BASE=55432; e2e_charger' ) > "$tmp/s" 2>&1; code=$?
}

charge
verifie "chargement : l'étape se termine avec le code du chargeur (0)" "$([ "$code" -eq 0 ]; echo $?)"
verifie "chargement : le chargeur lancé est celui de la tranche 1 (tests/mothra_donnees/tranche1.py)" "$(grep -q 'tests/mothra_donnees/tranche1\.py' "$FAUX_LOG"; echo $?)"
verifie "chargement : le chargeur du jeu de base seul (jeu_synthetique.py) n'est pas lancé à la place" "$(! grep -q 'jeu_synthetique\.py' "$FAUX_LOG"; echo $?)"
verifie "chargement : un seul chargement" "$([ "$(wc -l < "$FAUX_LOG")" -eq 1 ]; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
exit $?
