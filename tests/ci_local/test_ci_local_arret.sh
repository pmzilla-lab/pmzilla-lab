#!/bin/bash
# Test de la ligne de journal à l'arrêt d'une preuve de tools/ci_local.sh (fix/ci-local-arret-137, relevé des places du 15/12 : deux preuves tuées à la même milliseconde, code 137, cause non établie).
# Cas : code 137 avec base OOMKilled (signal KILL, durée, horodatage, OOMKilled des suites « non lisible » car retirées par --rm, base lue avant son retrait), code 1 sans signal,
# code 0, ligne reprise dans le rapport, ordre inspect puis retrait. Aucune vraie image, aucun conteneur, aucun réseau : faux Docker de tests/ci_local/aide_ci_local.sh.
# Écrit pour le code de journal_arret ; tests unitaires de l'auteur du code seulement. Retrait : avec journal_arret.
# Lancement à la main : bash tests/ci_local/test_ci_local_arret.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

# Faux Docker complété : FAUX_PASSAGE=tue137 : le conteneur des suites est tué (code 137) ; « inspect » ne lit que la base (nom en -base), valeur de FAUX_OOM_BASE.
export bin
mv "$bin/docker" "$bin/docker.aide"
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
case "${1:-}" in
  inspect)
    echo "docker $*" >> "$FAUX_LOG"
    case "$*" in *-base) echo "${FAUX_OOM_BASE:-false}"; exit 0 ;; esac
    exit 1 ;;
  run)
    if [ "${FAUX_PASSAGE:-}" = tue137 ]; then
      echo "docker $*" >> "$FAUX_LOG"
      cat > "$FX/archive.tar"
      exit 137
    fi ;;
esac
exec "$bin/docker.aide" "$@"
SCRIPT
chmod +x "$bin/docker"

nouveau_depot
: > "$FX/images"; construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-arret"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-arret"; : > "$CI_LOCAL_PREUVES"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"

# --- code 137, base tuée par manque de mémoire
remise; FAUX_PASSAGE=tue137 FAUX_OOM_BASE=true lance run
verifie "arrêt : preuve tuée, code 1 (verdict rouge), le code 137 reste dit" "$([ $code -eq 1 ] && grep -q '^ci_local : verdict rouge' "$tmp/s"; echo $?)"
verifie "arrêt : une ligne de journal : code 137, signal KILL, durée en secondes, horodatage" "$([ "$(grep -c '^ci_local : arrêt : ' "$tmp/s")" -eq 1 ] && grep -Eq '^ci_local : arrêt : code 137 · signal KILL · durée [0-9]+ s · à [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:]{8} · ' "$tmp/s"; echo $?)"
verifie "arrêt : OOMKilled des suites non lisible (conteneur retiré par --rm), de la base lu : true" "$(grep -q 'OOMKilled suites non lisible, base true$' "$tmp/s"; echo $?)"
verifie "arrêt : la base est lue avant son retrait (inspect puis rm -f -v)" "$(i=$(grep -n '^docker inspect .*-base$' "$FAUX_LOG" | head -1 | cut -d: -f1); r=$(grep -n '^docker rm -f -v .*-base' "$FAUX_LOG" | head -1 | cut -d: -f1); [ -n "$i" ] && [ -n "$r" ] && [ "$i" -lt "$r" ]; echo $?)"
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-[0-9]*[0-9a-f].txt 2>/dev/null | head -1)
verifie "arrêt : la ligne est dans le rapport, section passage, sans chemin ni nom de branche" "$([ -n "$rapport" ] && grep -q '^arrêt : code 137 · signal KILL' "$rapport" && ! grep -Eq "$tmp|$depot|/home/" "$rapport"; echo $?)"

# --- code 1 (suites rouges) : aucun signal
remise; FAUX_PASSAGE=rouge lance run
verifie "arrêt : code 1, signal aucun, OOMKilled base false" "$(grep -Eq '^ci_local : arrêt : code 1 · signal aucun · durée [0-9]+ s · .* · OOMKilled suites non lisible, base false$' "$tmp/s"; echo $?)"

# --- code 0 : la ligne est là aussi (une preuve verte a aussi une durée)
remise; FAUX_PASSAGE=vert lance run
verifie "arrêt : code 0, verdict vert inchangé, une seule ligne d'arrêt" "$([ $code -eq 0 ] && derniere | grep -q '^ci_local : verdict vert' && [ "$(grep -c '^ci_local : arrêt : code 0 · signal aucun' "$tmp/s")" -eq 1 ]; echo $?)"

echo "---"; echo "$ok réussis, $ko échecs"
[ "$ko" -eq 0 ]
