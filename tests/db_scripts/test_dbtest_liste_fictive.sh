#!/bin/bash
# Test de tools/dbtest.sh : la liste fictive des projets interdits (change jira-flow-forbidden-project-lock, constat R1 du tour 2, revue d'Argus).
# Point commun attendu : chaque suite lancee par dbtest.sh recoit PMZILLA_LAB_FLOW_CONFIG = tests/mothra_donnees/reglages_fictifs.yaml DE L'ARBRE qui
# lance le script (liste SUPX seule), meme si l'appelant en a posé une autre (celle de l'auteur) : aucune suite avec base ne migre sans liste ni sur la
# vraie liste. Faux docker et faux lanceur, aucun appel a Docker, a la base, au Trousseau ni au reseau. Aucune donnee reelle.
# Lancement a la main : bash tests/db_scripts/test_dbtest_liste_fictive.sh
set -u
unset FINISH_LOCK_TOKEN
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin"
ok=0; ko=0
verifie() { if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi; }

export GIT_CEILING_DIRECTORIES="$tmp"
r="$tmp/racine-lance"; mkdir -p "$r/tools" "$r/tests/db" "$r/tests/flow_store" "$r/tests/mothra_donnees"
cp "$racine/tools/dbtest.sh" "$racine/tools/e2e_steps.sh" "$racine/tools/lab_paths.sh" "$r/tools/"; cp "$racine/docker-compose.yml" "$r/"
cp "$racine/tests/mothra_donnees/reglages_fictifs.yaml" "$r/tests/mothra_donnees/"
printf '#!/bin/bash\n' > "$r/tests/run_all.sh"

cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
case "${1:-}" in
  info) exit 0 ;;
  ps) exit 0 ;;
  run) echo "id-nouveau"; exit 0 ;;
  exec) exit 0 ;;
  rm) exit 0 ;;
esac
exit 0
SCRIPT
cat > "$tmp/run_all_faux.sh" <<'SCRIPT'
#!/bin/bash
echo "suite=$1 flux=${PMZILLA_LAB_FLOW_CONFIG-absente}" >> "$FX/suites"
exit 0
SCRIPT
chmod +x "$bin/docker" "$tmp/run_all_faux.sh"
printf '#!/bin/bash\nexit 0\n' > "$tmp/sonde_ok.sh"; chmod +x "$tmp/sonde_ok.sh"
export FX="$tmp/fx"; mkdir -p "$FX"
export PATH="$bin:$PATH" DBTEST_RUN_ALL="$tmp/run_all_faux.sh" DBTEST_ATTENTE=1 DBTEST_SONDE="$tmp/sonde_ok.sh"
unset PMZILLA_LAB_DB_PASSWORD PMZILLA_LAB_DB_PORT PMZILLA_LAB_DB_URL POSTGRES_PASSWORD

lance() { python3 -I -B -c 'import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); os.execvp("/bin/bash", ["/bin/bash"] + sys.argv[1:])' "$r/tools/dbtest.sh" "$@" > "$tmp/s" 2>&1; code=$?; }
attendu="$r/tests/mothra_donnees/reglages_fictifs.yaml"

: > "$FX/suites"; lance db flow_store
verifie "dbtest : la passe se termine en code 0 (faux lanceur)" "$([ $code -eq 0 ]; echo $?)"
[ $code -eq 0 ] || sed -n 1,15p "$tmp/s"
verifie "dbtest : chaque suite recoit PMZILLA_LAB_FLOW_CONFIG = la liste fictive de l'arbre qui lance le script" \
  "$([ "$(grep -c "flux=$attendu\$" "$FX/suites")" -eq 2 ]; echo $?)"

: > "$FX/suites"; PMZILLA_LAB_FLOW_CONFIG="$tmp/flux-de-l-auteur.yaml" lance db
verifie "dbtest : une liste posee par l'appelant n'atteint jamais les suites (la liste fictive la remplace)" \
  "$([ "$(grep -c "flux=$attendu\$" "$FX/suites")" -eq 1 ] && ! grep -q 'flux-de-l-auteur' "$FX/suites"; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
