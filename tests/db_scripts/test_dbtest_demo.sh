#!/bin/bash
# Test d'acceptation du mode --demo de tools/dbtest.sh (change mothra-public-demo-local, tranche 0, tâche 1.1) : faux Docker, faux étapes DBTEST_E2E_*, aucun appel à Docker, à la base, au Trousseau ni au réseau.
# Écrit avant le code, d'après la spec : rouge tant que --demo n'existe pas. Aucune base réelle, aucune donnée réelle.
# Lancement à la main : bash tests/db_scripts/test_dbtest_demo.sh
set -u
unset FINISH_LOCK_TOKEN CLAUDECODE DBTEST_PORT PMZILLA_LAB_DB_PASSWORD PMZILLA_LAB_DB_PORT PMZILLA_LAB_DB_URL POSTGRES_PASSWORD \
      FAUX_DOCKER_ARRETE FAUX_RUN_ECHEC FAUX_PRET FAUX_BUILD_CODE FAUX_SONDE_OCCUPE FAUX_SERVEUR_CODE FAUX_SERVEUR_SORT FAUX_RM_ECHEC FAUX_GRAINE_CODE DBTEST_E2E_GRAINE
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
cible_pid=""
trap '[ -z "$cible_pid" ] || kill "$cible_pid" 2>/dev/null; rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi
}
export GIT_CEILING_DIRECTORIES="$tmp" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export FX="$tmp/fx"; mkdir -p "$FX"
export FAUX_LOG="$tmp/log"; : > "$FAUX_LOG"
depot="$tmp/depot"; REC="$tmp/empreintes"

# Faux Docker : journal des appels, liste de conteneurs dans $FX/conteneurs.
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
echo "docker $*" >> "$FAUX_LOG"
case "${1:-}" in
  info) exit 0 ;;
  ps) [ -s "$FX/conteneurs" ] && echo "id-existant"; exit 0 ;;
  run) echo "$*" > "$FX/run-args"; echo "conteneur" > "$FX/conteneurs"; echo "id-nouveau"; exit 0 ;;
  exec)
    # change test-strategy-test-database-mark : le faux docker note la pose de la marque (ordre global, journal) et échoue à la demande
    case " $* " in *" -i "*)
      cat > "$FX/stdin-exec"
      if grep -q 'pmzilla_lab.base_jetable' "$FX/stdin-exec"; then
        echo "docker-pose: $(tr '\n' ' ' < "$FX/stdin-exec")" >> "$FAUX_LOG"; echo pose >> "$FX/ordre-global"
        [ "${FAUX_POSE_ECHEC:-0}" = "1" ] && exit 1
      fi ;;
    esac
    exit 0 ;;
  rm) [ "${FAUX_RM_ECHEC:-0}" = "1" ] && exit 1; : > "$FX/conteneurs"; exit 0 ;;
esac
exit 0
SCRIPT
cat > "$tmp/run_all_faux.sh" <<'SCRIPT'
#!/bin/bash
echo "suite=$1" >> "$FX/suites"
exit 0
SCRIPT
cat > "$tmp/e2e_migrer.sh" <<'SCRIPT'
#!/bin/bash
echo migrer >> "$FX/ordre"; echo migrer >> "$FX/ordre-global"; exit 0
SCRIPT
cat > "$tmp/e2e_chargeur.sh" <<'SCRIPT'
#!/bin/bash
echo "chargeur port=${DBTEST_PORT:-absente}" >> "$FX/ordre"; exit 0
SCRIPT
cat > "$tmp/e2e_build.sh" <<'SCRIPT'
#!/bin/bash
echo build >> "$FX/ordre"; exit "${FAUX_BUILD_CODE:-0}"
SCRIPT
# Faux serveur : écrit son environnement, puis reste au premier plan ; avec FAUX_SERVEUR_CODE, sort avec ce code dès que le fichier "$FX/serveur-libere" existe.
cat > "$tmp/e2e_serveur.sh" <<'SCRIPT'
#!/bin/bash
echo serveur >> "$FX/ordre"
echo "pid=$$ jeu=${MOTHRA_DATASET-absent} base=${DBTEST_PORT:-} pgport=${PMZILLA_LAB_DB_PORT-absent} pghote=${PMZILLA_LAB_DB_HOST-absent} pgurl=${PMZILLA_LAB_DB_URL-absent} mothra_hote_base=${MOTHRA_DB_HOST-absent}" > "$FX/serveur-env"
if [ -n "${FAUX_SERVEUR_CODE:-}" ]; then
  while [ ! -e "$FX/serveur-libere" ]; do sleep 0.05; done
  exit "$FAUX_SERVEUR_CODE"
fi
exec sleep 120
SCRIPT
cat > "$tmp/e2e_sonde.sh" <<'SCRIPT'
#!/bin/bash
echo "sonde $1" >> "$FX/ordre"
[ "${FAUX_SONDE_OCCUPE:-0}" = "1" ] && exit 0
[ "$(grep -c '^sonde ' "$FX/ordre")" -gt 1 ] || exit 1
i=0; while [ "$i" -lt 400 ]; do [ -s "$FX/serveur-env" ] && exit 0; i=$((i+1)); sleep 0.05; done
exit 1
SCRIPT
cat > "$tmp/e2e_passe.sh" <<'SCRIPT'
#!/bin/bash
echo passe >> "$FX/ordre"; exit 0
SCRIPT
# Fausse graine des fiches publiées : note son appel (hors du fichier d'ordre) et sort avec FAUX_GRAINE_CODE (0 par défaut).
cat > "$tmp/e2e_graine.sh" <<'SCRIPT'
#!/bin/bash
echo "graine port=${DBTEST_PORT:-absente} url=${MOTHRA_E2E_URL:-absente}" >> "$FX/graine"; exit "${FAUX_GRAINE_CODE:-0}"
SCRIPT
printf '#!/bin/bash\nexit 0\n' > "$tmp/sonde_ok.sh"
chmod +x "$bin/docker" "$tmp"/*.sh
export PATH="$bin:$PATH"
export DBTEST_RUN_ALL="$tmp/run_all_faux.sh" DBTEST_ATTENTE=5 DBTEST_RECORD="$REC" DBTEST_SONDE="$tmp/sonde_ok.sh"
export DBTEST_E2E_MIGRER="$tmp/e2e_migrer.sh" DBTEST_E2E_CHARGEUR="$tmp/e2e_chargeur.sh" DBTEST_E2E_BUILD="$tmp/e2e_build.sh" \
       DBTEST_E2E_SERVEUR="$tmp/e2e_serveur.sh" DBTEST_E2E_SONDE_SERVEUR="$tmp/e2e_sonde.sh" DBTEST_E2E_PASSE="$tmp/e2e_passe.sh" DBTEST_E2E_GRAINE="$tmp/e2e_graine.sh"

GIT_T="git -c user.email=t@example.org -c user.name=test"
depot_neuf() { # dépôt Git temporaire propre : copie du script et de ses étapes
  rm -rf "$depot" "$REC"; mkdir -p "$depot/tools" "$depot/tests/mothra_accounts" "$depot/tests/mothra_donnees"; cp "$racine/tests/mothra_donnees/reglages_fictifs.yaml" "$depot/tests/mothra_donnees/"   # e2e_migrer lit ce fichier de l'arbre (donnée d'entrée, aucune assertion changée)
  cp "$racine/tools/dbtest.sh" "$racine/tools/e2e_steps.sh" "$racine/tools/lab_paths.sh" "$depot/tools/"; cp "$racine/docker-compose.yml" "$depot/"
  : > "$depot/tests/mothra_accounts/.gitkeep"
  printf '#!/bin/bash\nSUITES_NPM=(mothra:mothra)\nexit 0\n' > "$depot/tests/run_all.sh"
  ( cd "$depot" && git init -q && git add -A && $GIT_T commit -q -m initial )
  arbre=$(git -C "$depot" rev-parse 'HEAD^{tree}')
}
remise() { : > "$FAUX_LOG"; : > "$FX/conteneurs"; rm -f "$FX/suites" "$FX/ordre" "$FX/ordre-global" "$FX/stdin-exec" "$FX/graine" "$FX/serveur-env" "$FX/serveur-libere" "$FX/run-args"; }
n_appels() { grep -c -- "$1" "$FAUX_LOG"; }
relais='import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); os.execvp("/bin/bash", ["/bin/bash"] + sys.argv[1:])'
lance_dep() { # au premier plan, jusqu'à la sortie
  python3 -I -B -c "$relais" "$depot/tools/dbtest.sh" "$@" > "$tmp/s" 2>&1; code=$?
}
demarre_dep() { # en arrière-plan : cible_pid ; attend la ligne prête ou la sortie (borne 20 s)
  python3 -I -B -c "$relais" "$depot/tools/dbtest.sh" "$@" > "$tmp/s" 2>&1 &
  cible_pid=$!; i=0
  while [ "$i" -lt 400 ] && kill -0 "$cible_pid" 2>/dev/null && ! grep -q 'Ctrl-C pour arrêter la démo' "$tmp/s"; do i=$((i+1)); sleep 0.05; done
}
attend_fin() { # code de sortie dans $code, borne 20 s
  i=0; while [ "$i" -lt 400 ] && kill -0 "$cible_pid" 2>/dev/null; do i=$((i+1)); sleep 0.05; done
  if kill -0 "$cible_pid" 2>/dev/null; then kill -9 "$cible_pid"; code=999; else wait "$cible_pid"; code=$?; fi
  cible_pid=""
}
ordre() { tr '\n' ' ' < "$FX/ordre" 2>/dev/null | sed 's/sonde [0-9]* //g'; }

# --- démarrage nominal : étapes dans l'ordre, ligne prête, aucune passe, aucune empreinte, conteneur propre à la démo
depot_neuf; remise; demarre_dep --demo
verifie "demo : les étapes tournent dans l'ordre jusqu'au serveur (migrations, jeu synthétique, construction, serveur), sans passe" "$([ "$(ordre)" = "migrer chargeur port=55432 build serveur " ]; echo $?)"
verifie "demo : la ligne « démo prête : http://127.0.0.1:<port> » puis « Ctrl-C pour arrêter la démo » est affichée, le script tourne encore" "$(grep -qE '^démo prête : http://127\.0\.0\.1:[0-9]+$' "$tmp/s" && grep -qx 'Ctrl-C pour arrêter la démo' "$tmp/s" && kill -0 "$cible_pid" 2>/dev/null; echo $?)"
verifie "demo : l'adresse prête porte le port du serveur (3210 par défaut)" "$(grep -qx 'démo prête : http://127.0.0.1:3210' "$tmp/s"; echo $?)"
verifie "demo : le conteneur de la démo porte un nom différent de celui des suites (pmzilla-lab-test-db)" "$(nom=$(sed -n 's/.*--name \([^ ]*\).*/\1/p' "$FX/run-args"); [ -n "$nom" ] && [ "$nom" != "pmzilla-lab-test-db" ]; echo $?)"
verifie "demo : aucune suite lancée, aucune empreinte écrite pendant la démo" "$([ ! -e "$FX/suites" ] && [ ! -e "$REC" ]; echo $?)"
verifie "demo graine : la graine est appelée une fois, avec le port de la base et l'adresse du serveur" "$([ "$(wc -l < "$FX/graine")" -eq 1 ] && grep -q 'port=55432 url=http://127.0.0.1:3210' "$FX/graine"; echo $?)"
# --- la marque de la base jetable (change test-strategy-test-database-mark, D4) : posée avant la première migration, pour la base de la démo aussi
MARQUE_SQL="ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui'"
verifie "demo marque : l'instruction de pose est envoyée dans le conteneur de la démo, avant la première migration" "$([ "$(head -1 "$FX/ordre-global" 2>/dev/null)" = "pose" ] && grep -qx migrer "$FX/ordre-global" && grep '^docker-pose: ' "$FAUX_LOG" | grep -qF "$MARQUE_SQL"; echo $?)"
# --- arrêt par l'auteur : interruption
kill -INT "$cible_pid"; attend_fin
verifie "demo arrêt : interruption, code 0 et la phrase « démo arrêtée : base supprimée »" "$([ $code -eq 0 ] && grep -qxF 'démo arrêtée : base supprimée' "$tmp/s"; echo $?)"
verifie "demo arrêt : le serveur est arrêté, le conteneur et son volume supprimés (docker rm -f -v)" "$(! kill -0 "$(sed 's/^pid=\([0-9]*\) .*/\1/' "$FX/serveur-env")" 2>/dev/null && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ]; echo $?)"
verifie "demo arrêt : l'empreinte de la passe de bout en bout est inchangée (aucune ligne écrite) après une démo sur arbre propre" "$([ ! -e "$REC" ] && ! grep -q 'Empreinte' "$tmp/s"; echo $?)"
# terminaison
depot_neuf; remise; demarre_dep --demo; kill -TERM "$cible_pid"; attend_fin
verifie "demo arrêt : la terminaison (SIGTERM) arrête de même : code 0, phrase, conteneur supprimé" "$([ $code -eq 0 ] && grep -qxF 'démo arrêtée : base supprimée' "$tmp/s" && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ]; echo $?)"

# --- le serveur s'arrête seul
depot_neuf; remise; FAUX_SERVEUR_CODE=7 demarre_dep --demo; : > "$FX/serveur-libere"; attend_fin
verifie "demo serveur : le serveur sort avec 7 : code 1, « démo : serveur arrêté (code 7) », conteneur supprimé" "$([ $code -eq 1 ] && grep -qxF 'démo : serveur arrêté (code 7)' "$tmp/s" && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ]; echo $?)"
# --- graine en échec : code 1, message, conteneur supprimé, aucune ligne prête
depot_neuf; remise; FAUX_GRAINE_CODE=3 lance_dep --demo
verifie "demo graine en échec : « dbtest : graine de démo en échec (code 3) », sortie 1, aucune ligne prête" "$([ $code -eq 1 ] && grep -qxF 'dbtest : graine de démo en échec (code 3)' "$tmp/s" && ! grep -q 'démo prête' "$tmp/s"; echo $?)"
verifie "demo graine en échec : le serveur est arrêté, le conteneur et son volume supprimés" "$(! kill -0 "$(sed 's/^pid=\([0-9]*\) .*/\1/' "$FX/serveur-env")" 2>/dev/null && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ]; echo $?)"
# --- pose de la marque en échec : code 1, la ligne, aucune migration, aucune ligne prête, conteneur supprimé
depot_neuf; remise; FAUX_POSE_ECHEC=1 lance_dep --demo
verifie "demo marque en échec : code 1, « dbtest : marque de la base jetable non posée », aucune migration, aucune ligne prête, conteneur supprimé" "$([ $code -eq 1 ] && grep -qxF 'dbtest : marque de la base jetable non posée' "$tmp/s" && ! grep -qx migrer "$FX/ordre-global" 2>/dev/null && ! grep -q 'démo prête' "$tmp/s" && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ]; echo $?)"
# --- suppression du conteneur en échec à l'arrêt : jamais « base supprimée »
depot_neuf; remise; FAUX_RM_ECHEC=1 demarre_dep --demo; kill -INT "$cible_pid"; attend_fin
verifie "demo suppression en échec : pas de « démo arrêtée : base supprimée », ligne ATTENTION nommant le conteneur, code 1" "$([ $code -eq 1 ] && ! grep -qF 'base supprimée' "$tmp/s" && grep -q '^ATTENTION : le conteneur jetable .* existe encore' "$tmp/s"; echo $?)"

# --- environnement hérité : jamais de donnée réelle
depot_neuf; remise
MOTHRA_DATASET=real PMZILLA_LAB_DB_PORT=55499 PMZILLA_LAB_DB_HOST=base.exemple PMZILLA_LAB_DB_URL=postgresql://autre/base MOTHRA_DB_HOST=base.exemple demarre_dep --demo --port 55433
kill -INT "$cible_pid"; attend_fin
verifie "demo réel hérité : le serveur reçoit MOTHRA_DATASET=synthetic et le seul port du conteneur de la démo (55433), aucune variable de base de l'appelant" "$(grep -q 'jeu=synthetic base=55433 pgport=absent pghote=absent pgurl=absent mothra_hote_base=absent' "$FX/serveur-env"; echo $?)"
depot_neuf; remise; PMZILLA_LAB_DB_PORT=55499 lance_dep --demo --port 55499
verifie "demo port de la vraie base : refus existant (code 2, « Refus : le port 55499 est celui de la vraie base »), rien démarré" "$([ $code -eq 2 ] && grep -q '^Refus : le port 55499 est celui de la vraie base' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
depot_neuf; remise; lance_dep --demo --port 5432
verifie "demo port 5432 : refus (code 2, ligne de refus du port de la vraie base), rien démarré" "$([ $code -eq 2 ] && grep -q '^Refus : le port 5432 est celui de la vraie base' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"

# --- usage
depot_neuf; remise; lance_dep --demo --e2e
verifie "demo usage : --demo avec --e2e refusé (code 2, option connue : l'usage nomme --demo), Docker non appelé" "$([ $code -eq 2 ] && grep -q -- '--demo' "$tmp/s" && [ ! -s "$FAUX_LOG" ] && [ ! -e "$FX/ordre" ]; echo $?)"
depot_neuf; remise; lance_dep --demo flow_store
verifie "demo usage : --demo avec un nom de suite refusé (code 2, option connue : l'usage nomme --demo), Docker non appelé" "$([ $code -eq 2 ] && grep -q -- '--demo' "$tmp/s" && [ ! -s "$FAUX_LOG" ] && [ ! -e "$FX/ordre" ]; echo $?)"

# --- session Claude Code
depot_neuf; remise; CLAUDECODE=1 lance_dep --demo
verifie "demo session : variable de session posée, code 6 et « démo : refusée dans une session Claude Code »" "$([ $code -eq 6 ] && grep -qF 'démo : refusée dans une session Claude Code' "$tmp/s"; echo $?)"
depot_neuf; remise; CLAUDECODE= lance_dep --demo
verifie "demo session : variable posée mais vide, code 6 et la même phrase, aucun conteneur ni serveur" "$([ $code -eq 6 ] && grep -qF 'démo : refusée dans une session Claude Code' "$tmp/s" && [ ! -s "$FAUX_LOG" ] && [ ! -e "$FX/ordre" ]; echo $?)"
verifie "demo session : aucun conteneur, aucune construction, aucun serveur" "$([ ! -s "$FAUX_LOG" ] && [ ! -e "$FX/ordre" ] && [ ! -e "$FX/serveur-env" ]; echo $?)"

# --- gel pendant une fin de branche
pose_verrou() { # pid jeton
  rm -rf "$depot/.git/pmzilla-fin-en-cours"; mkdir "$depot/.git/pmzilla-fin-en-cours"
  printf '%s\n' "$1" > "$depot/.git/pmzilla-fin-en-cours/pid"; date +%s > "$depot/.git/pmzilla-fin-en-cours/debut"
  printf 'feat/autre\n' > "$depot/.git/pmzilla-fin-en-cours/branche"; printf '%s\n' "$2" > "$depot/.git/pmzilla-fin-en-cours/jeton"
}
depot_neuf; pose_verrou $$ jeton-d-un-autre; remise; lance_dep --demo
verifie "demo gel : verrou vivant d'un autre jeton, code 3, aucun appel à Docker, aucune étape" "$([ $code -eq 3 ] && [ ! -s "$FAUX_LOG" ] && [ ! -e "$FX/ordre" ]; echo $?)"

# --- prérequis manquants
depot_neuf; remise; echo "demo-restee" > "$FX/conteneurs"; lance_dep --demo
verifie "demo conteneur restant : code 2, message existant (« existe déjà »), conteneur ni démarré ni supprimé" "$([ $code -eq 2 ] && grep -q 'existe déjà' "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker rm')" -eq 0 ] && [ -s "$FX/conteneurs" ]; echo $?)"
depot_neuf; remise; FAUX_SONDE_OCCUPE=1 lance_dep --demo
verifie "demo port du serveur occupé : code 2, « Refus : le port 3210 répond déjà », aucun conteneur" "$([ $code -eq 2 ] && grep -q '^Refus : le port 3210 répond déjà' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
depot_neuf; remise; FAUX_BUILD_CODE=5 lance_dep --demo
verifie "demo construction en échec : code 4 et « construction du bundle en échec (code 5) »" "$([ $code -eq 4 ] && grep -qF 'construction du bundle en échec (code 5)' "$tmp/s"; echo $?)"
verifie "demo construction en échec : aucun serveur démarré, conteneur supprimé, aucune ligne prête" "$([ ! -e "$FX/serveur-env" ] && ! grep -q '^serveur$' "$FX/ordre" && grep -q 'docker rm -f -v' "$FAUX_LOG" && [ ! -s "$FX/conteneurs" ] && ! grep -q 'démo prête' "$tmp/s"; echo $?)"

# --- aide
depot_neuf; remise; lance_dep --help
verifie "demo aide : --demo, l'arrêt par Ctrl-C et les phrases des codes 0, 1 et 6 sont décrits, Docker non appelé" "$([ $code -eq 0 ] && grep -q -- '--demo' "$tmp/s" && grep -q 'Ctrl-C' "$tmp/s" && grep -qF 'démo arrêtée : base supprimée' "$tmp/s" && grep -qF 'démo : serveur arrêté (code <n>)' "$tmp/s" && grep -qF 'démo : refusée dans une session Claude Code' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
verifie "demo aide : les codes 0, 1, 2, 3, 4 et 6 de la démo sont décrits comme la spec (1 : serveur arrêté seul ; 2 : port du serveur occupé ; 3 : verrou ; 4 : construction, --e2e et --demo ; 6 : --demo seulement)" "$(grep -q 'Code de sortie : 0 ' "$tmp/s" && grep -q -- '--demo : aussi un serveur arrêté seul' "$tmp/s" && grep -q -- '--e2e et --demo : aussi le port du serveur déjà occupé' "$tmp/s" && grep -q '^# *3 une autre fin de branche\|^3 une autre fin de branche' "$tmp/s" && grep -q '4 (--e2e et --demo) la construction du bundle échoue' "$tmp/s" && grep -q '6 (--demo seulement)' "$tmp/s"; echo $?)"
verifie "demo aide : un code 6 est nommé pour la démo" "$(grep -Ei 'démo.*(^|[^0-9])6([^0-9]|$)|(^|[^0-9])6([^0-9]|$).*démo' "$tmp/s" | grep -q .; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
exit $?
