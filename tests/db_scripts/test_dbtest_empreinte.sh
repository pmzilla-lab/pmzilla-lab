#!/bin/bash
# Test de la seconde passe de tools/dbtest.sh --e2e (change mothra-conviction-page-published-sheet-fingerprint-e2e, exigence « The end-to-end chain also runs the
# fingerprint pass » de mothra-tooling) : faux docker, faux migrations, faux chargeur, fausse construction, faux serveur qui note son environnement PAR LANCEMENT, fausse
# passe qui note le projet reçu. Aucun Docker, aucune base, aucun navigateur. Fichier voisin de test_dbtest.sh : celui-ci n'est pas modifié (T4).
# Lancement à la main : bash tests/db_scripts/test_dbtest_empreinte.sh
set -u
unset FINISH_LOCK_TOKEN
unset PMZILLA_LAB_WORKSPACE PMZILLA_LAB_DATA PMZILLA_LAB_WORKTREES PMZILLA_LAB_RUN PMZILLA_LAB_CONTEXT
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; [ -z "${3:-}" ] || echo "  détail : $3"; ko=$((ko+1)); fi
}
export GIT_CEILING_DIRECTORIES="$tmp"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export FX="$tmp/fx"; mkdir -p "$FX"
export FAUX_LOG="$tmp/log"; : > "$FAUX_LOG"

cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
echo "docker $*" >> "$FAUX_LOG"
case "${1:-}" in
  info) exit 0 ;;
  ps) [ -s "$FX/conteneurs" ] && echo "id-existant"; exit 0 ;;
  run) echo "pmzilla-lab-test-db" > "$FX/conteneurs"; echo "id-nouveau"; exit 0 ;;
  exec) case " $* " in *" -i "*) cat > "$FX/stdin-exec" ;; esac; exit 0 ;;
  rm) : > "$FX/conteneurs"; exit 0 ;;
esac
exit 0
SCRIPT
cat > "$tmp/e2e_serveur.sh" <<'SCRIPT'
#!/bin/bash
# Un lancement = une ligne de $FX/lancements : le numéro, MOTHRA_SHOW_TEAM_NAMES et les noms des variables MOTHRA_* sans lui, le port. Au deuxième lancement,
# FAUX_SERVEUR2_MUET=1 : le serveur reste là mais n'écoute jamais.
n=$(( $(wc -l < "$FX/lancements" | tr -d ' ') + 1 ))
echo "n=$n affiches=${MOTHRA_SHOW_TEAM_NAMES-absent} port=${MOTHRA_PORT:-} autres=$(compgen -v MOTHRA_ | grep -v '^MOTHRA_SHOW_TEAM_NAMES$' | sort | tr '\n' ',')" >> "$FX/lancements"
echo "serveur$n" >> "$FX/ordre"
if ! { [ "$n" -eq 2 ] && [ "${FAUX_SERVEUR2_MUET:-0}" = "1" ]; }; then : > "$FX/ecoute-$n"; fi
# À l'arrêt (TERM), le faux serveur retire son marqueur d'écoute : la sonde ne répond plus pour un serveur arrêté, sans délai fixe dans le script testé.
sleep 120 & s=$!
trap 'rm -f "$FX/ecoute-$n"; kill "$s" 2>/dev/null; exit 0' TERM
wait
SCRIPT
cat > "$tmp/e2e_sonde.sh" <<'SCRIPT'
#!/bin/bash
# Écoute : seulement si le serveur du dernier lancement l'a signalé ; avant tout lancement, rien n'écoute.
n=$(wc -l < "$FX/lancements" 2>/dev/null | tr -d ' ')
[ "$n" -gt 0 ] && [ -e "$FX/ecoute-$n" ]
SCRIPT
cat > "$tmp/e2e_passe.sh" <<'SCRIPT'
#!/bin/bash
echo "projet=${MOTHRA_E2E_PROJET-absent}" >> "$FX/passes"
echo "passe:${MOTHRA_E2E_PROJET-absent}" >> "$FX/ordre"
if [ "${MOTHRA_E2E_PROJET-}" = "empreinte" ]; then exit "${FAUX_PASSE_EMPREINTE_CODE:-0}"; fi
exit "${FAUX_PASSE_CODE:-0}"
SCRIPT
printf '#!/bin/bash\nexit 0\n' > "$tmp/neutre.sh"
chmod +x "$bin/docker" "$tmp"/*.sh
export PATH="$bin:$PATH"
export DBTEST_ATTENTE=4
export DBTEST_E2E_MIGRER="$tmp/neutre.sh" DBTEST_E2E_CHARGEUR="$tmp/neutre.sh" DBTEST_E2E_BUILD="$tmp/neutre.sh" \
       DBTEST_E2E_SERVEUR="$tmp/e2e_serveur.sh" DBTEST_E2E_SONDE_SERVEUR="$tmp/e2e_sonde.sh" DBTEST_E2E_PASSE="$tmp/e2e_passe.sh"
REC="$tmp/empreintes"; export DBTEST_RECORD="$REC"
printf '#!/bin/bash\nexit 0\n' > "$tmp/sonde_ok.sh"; chmod +x "$tmp/sonde_ok.sh"; export DBTEST_SONDE="$tmp/sonde_ok.sh"   # la sonde de la base depuis l'hôte (le faux Docker ne publie aucun port)
unset FAUX_SERVEUR2_MUET FAUX_PASSE_CODE FAUX_PASSE_EMPREINTE_CODE

depot="$tmp/depot"
depot_neuf() {
  rm -rf "$depot" "$REC"; mkdir -p "$depot/tools" "$depot/tests/mothra_donnees"
  cp "$racine/tools/dbtest.sh" "$racine/tools/e2e_steps.sh" "$racine/tools/lab_paths.sh" "$depot/tools/"; cp "$racine/docker-compose.yml" "$depot/"
  cp "$racine/tests/mothra_donnees/reglages_fictifs.yaml" "$depot/tests/mothra_donnees/"
  printf '#!/bin/bash\nexit 0\n' > "$depot/tests/run_all.sh"
  ( cd "$depot" && git init -q && git add -A && git -c user.email=t@example.org -c user.name=test commit -q -m initial )
}
remise() { : > "$FAUX_LOG"; : > "$FX/conteneurs"; rm -f "$FX"/ecoute-* "$FX/stdin-exec"; : > "$FX/lancements"; : > "$FX/ordre"; : > "$FX/passes"; }
lance_dep() {
  python3 -I -B -c 'import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); os.execvp("/bin/bash", ["/bin/bash"] + sys.argv[1:])' "$depot/tools/dbtest.sh" "$@" > "$tmp/s" 2>&1; code=$?
}
passes() { tr '\n' ' ' < "$FX/passes" 2>/dev/null; }
ordre() { tr '\n' ' ' < "$FX/ordre" 2>/dev/null; }
nlanc() { wc -l < "$FX/lancements" 2>/dev/null | tr -d ' '; }

# --- Second launch without the setting
depot_neuf; remise; MOTHRA_SHOW_TEAM_NAMES=true lance_dep --e2e
verifie "empreinte : le serveur est lancé deux fois, code 0, « Passe de bout en bout verte »" "$([ $code -eq 0 ] && [ "$(nlanc)" = 2 ] && grep -qx 'Passe de bout en bout verte' "$tmp/s"; echo $?)" "code $code ; lancements : $(tr '\n' '|' < "$FX/lancements" 2>/dev/null) ; sortie : $(tail -12 "$tmp/s" | tr '\n' '|')"
verifie "empreinte : le premier lancement a MOTHRA_SHOW_TEAM_NAMES=true, le second n'a pas la variable (absente, pas à false)" "$(sed -n 1p "$FX/lancements" 2>/dev/null | grep -q 'affiches=true ' && sed -n 2p "$FX/lancements" 2>/dev/null | grep -q 'affiches=absent '; echo $?)"
verifie "empreinte : le second lancement garde le même port et les mêmes variables MOTHRA_* que le premier, moins le réglage des noms" "$([ "$(sed -n 1p "$FX/lancements" | sed 's/^n=1 //;s/affiches=[a-z]* //')" = "$(sed -n 2p "$FX/lancements" | sed 's/^n=2 //;s/affiches=[a-z]* //')" ] && sed -n 2p "$FX/lancements" | grep -q 'port=[0-9][0-9]* '; echo $?)"
verifie "empreinte : la passe reçoit le projet chromium (ou rien) puis empreinte, une fois chacun" "$([ "$(passes)" = "projet=chromium projet=empreinte " ] || [ "$(passes)" = "projet=absent projet=empreinte " ]; echo $?)" "passes : $(passes)"
verifie "empreinte : l'ordre est serveur1, passe principale, serveur2, passe empreinte" "$([ "$(ordre)" = "serveur1 passe:chromium serveur2 passe:empreinte " ] || [ "$(ordre)" = "serveur1 passe:absent serveur2 passe:empreinte " ]; echo $?)" "ordre : $(ordre)"
arbre=$(git -C "$depot" rev-parse 'HEAD^{tree}')
verifie "empreinte : les deux passes vertes, l'arbre est inscrit dans l'empreinte e2e" "$([ "$(cat "$REC" 2>/dev/null)" = "$arbre" ] && [ "$(nlanc)" = 2 ] && [ "$(grep -c '^projet=' "$FX/passes")" = 2 ]; echo $?)"

# --- Fingerprint server not listening
depot_neuf; remise; FAUX_SERVEUR2_MUET=1 lance_dep --e2e
verifie "empreinte : le second serveur n'écoute pas : code 1, la phrase de l'attente seule, aucune passe empreinte, aucune empreinte e2e" "$([ $code -eq 1 ] && grep -qF "Le serveur Mothra n'écoute pas (arrêté ou trop lent) ; voir sa sortie ci-dessus" "$tmp/s" && ! grep -q 'projet=empreinte' "$FX/passes" && [ "$(nlanc)" = 2 ] && [ ! -e "$REC" ] && ! grep -q 'en échec (code' "$tmp/s"; echo $?)" "code $code ; $(tail -5 "$tmp/s" | tr '\n' '|')"

# --- Main pass red
depot_neuf; remise; FAUX_PASSE_CODE=1 lance_dep --e2e
verifie "empreinte : passe principale rouge : un seul lancement du serveur, aucune passe empreinte, « Passe de bout en bout en échec », code 1, aucune empreinte" "$([ $code -eq 1 ] && [ "$(nlanc)" = 1 ] && ! grep -q 'projet=empreinte' "$FX/passes" && grep -qx 'Passe de bout en bout en échec' "$tmp/s" && [ ! -e "$REC" ]; echo $?)" "code $code ; passes : $(passes)"

# --- Fingerprint pass red
depot_neuf; remise; FAUX_PASSE_EMPREINTE_CODE=1 lance_dep --e2e
verifie "empreinte : passe empreinte rouge : « dbtest : passe empreinte en échec (code 1) », code 1, aucune empreinte e2e" "$([ $code -eq 1 ] && grep -qxF 'dbtest : passe empreinte en échec (code 1)' "$tmp/s" && [ ! -e "$REC" ]; echo $?)" "code $code ; $(tail -4 "$tmp/s" | tr '\n' '|')"

# --- Mode refused
remise
( cd "$depot" && . ./tools/e2e_steps.sh && E2E_MODE_NOMS=autre E2E_RACINE="$depot" E2E_PORT_BASE=55432 E2E_PORT_SERVEUR=3210 E2E_CMD_SERVEUR="$tmp/e2e_serveur.sh" E2E_RETRAIT_SERVEUR=(-u PMZILLA_NO_EVALS) E2E_MOTHRA_PYTHON=/usr/bin/true E2E_SECRET_VUES=x E2E_SECRET_STOCKAGE=x; e2e_demarrer_serveur > "$tmp/mode" 2>&1; echo "rc=$?" >> "$tmp/mode"; e2e_arreter_serveur )
verifie "empreinte : E2E_MODE_NOMS=autre : « e2e : mode des noms refusé », code 1, aucun serveur lancé" "$(grep -qF 'e2e : mode des noms refusé' "$tmp/mode" && grep -qx 'rc=1' "$tmp/mode" && [ ! -s "$FX/lancements" ]; echo $?)" "$(tr '\n' '|' < "$tmp/mode" 2>/dev/null)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
exit $?
