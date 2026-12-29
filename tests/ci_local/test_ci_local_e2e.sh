#!/bin/bash
# Test de tools/ci_local.sh, suite ci_local_e2e : texte intérieur, phase e2e, rejeu, ligne de preuve (change workflow-pruning, design E-D9, R-20261204-16 : découpage de l'ancien test_ci_local.sh à ses trois séparateurs de bande ; aucune assertion changée).
# Fixtures partagées : tests/ci_local/aide_ci_local.sh (faux Docker, faux Colima, dépôts temporaires). Aucune vraie image, aucun conteneur, aucun réseau.
# Lancement à la main : bash tests/ci_local/test_ci_local_e2e.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

# =================================================================================================================================
# Tranche 2 du change ci-local-runner (tâches 9.1 à 9.4 ; R-20261101-113, R-20261101-116) : phase e2e dans le conteneur, étapes de tools/e2e_steps.sh
# concaténées devant ci/passage.sh, Chromium dans l'image, preuve enregistrée (D6), rejeu (Q220), phrase du code 5 avec le worktree (Q222 a).
# =================================================================================================================================
unset FAUX_INFO FAUX_BASE_ABSENTE FAUX_CREATE_ECHEC FAUX_PASSAGE FINISH_LOCK_TOKEN FAUX_DOCKER_ARRETE
nouveau_depot
: > "$FX/images"
construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-t2"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-t2"; : > "$CI_LOCAL_PREUVES"
wt_depot=$(cd "$depot" && git rev-parse --show-toplevel)

# --- ci/Dockerfile : Chromium de Playwright (9.3), version du verrou, lisible par node
verifie "ci/Dockerfile (tranche 2) : PLAYWRIGHT_BROWSERS_PATH hors du dossier personnel, dépendances système en root puis navigateur en node, par la CLI de l'image" "$(grep -qF 'ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ci/ms-playwright' "$DOCKERFILE" && grep -qF './node_modules/.bin/playwright install-deps chromium' "$DOCKERFILE" && grep -qF './node_modules/.bin/playwright install chromium' "$DOCKERFILE" && [ "$(grep -n '^USER root' "$DOCKERFILE" | tail -1 | cut -d: -f1)" -lt "$(grep -n 'playwright install-deps' "$DOCKERFILE" | cut -d: -f1)" ] && [ "$(grep -n 'playwright install-deps' "$DOCKERFILE" | cut -d: -f1)" -lt "$(grep -n 'playwright install chromium' "$DOCKERFILE" | cut -d: -f1)" ] && [ "$(grep '^USER ' "$DOCKERFILE" | tail -1)" = "USER node" ]; echo $?)"
verifie "ci/Dockerfile (tranche 2) : après npm ci (version de @playwright/test du verrou), jamais npx ni une version écrite ici" "$([ "$(grep -n '^ && npm ci' "$DOCKERFILE" | cut -d: -f1)" -lt "$(grep -n 'playwright install-deps' "$DOCKERFILE" | cut -d: -f1)" ] && ! grep -Eq '^[^#]*(npx |playwright@|install chromium@)' "$DOCKERFILE"; echo $?)"

# --- texte intérieur : e2e_steps.sh puis passage.sh, du dépôt de l'outil (R-94), --shm-size 1g
remise; FAUX_PASSAGE=phases_e2e lance run
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')
cmd_s=$(printf '%s\n' "$ligne_run" | head -1)
verifie "ci_local (tranche 2) : le texte lancé est tools/e2e_steps.sh puis ci/passage.sh : les fonctions d'étapes précèdent le refus sur Darwin" "$([ $code -eq 0 ] && printf '%s' "$ligne_run" | grep -qF 'e2e_enchainer()' && [ "$(printf '%s\n' "$ligne_run" | grep -n 'e2e_enchainer()' | head -1 | cut -d: -f1)" -lt "$(printf '%s\n' "$ligne_run" | grep -n 'réservé au conteneur' | head -1 | cut -d: -f1)" ]; echo $?)"
verifie "ci_local (tranche 2) : --shm-size 1g aussi pour le conteneur des suites (Chromium), en plus de la base" "$(printf '%s' "$cmd_s" | grep -qF -- '--shm-size 1g' && grep '^docker create' "$FAUX_LOG" | grep -qF -- '--shm-size 1g'; echo $?)"
mkdir -p "$tmp/outil2/tools" "$tmp/outil2/ci"; cp "$racine/tools/ci_local.sh" "$racine/tools/finish_lock.sh" "$racine/tools/lab_paths.sh" "$tmp/outil2/tools/"; cp "$racine/ci/passage.sh" "$tmp/outil2/ci/"
remise; ( cd "$depot" && bash "$tmp/outil2/tools/ci_local.sh" run ) > "$tmp/s" 2>&1; code=$?
verifie "ci_local (tranche 2) : tools/e2e_steps.sh absent du dépôt de l'outil : code 4, phrase, aucun conteneur" "$([ $code -eq 4 ] && grep -qxF "ci_local : script intérieur introuvable (tools/e2e_steps.sh) ; rien n'est lancé" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
nouveau_depot
mkdir -p "$depot/tools"; echo '# MARQUEUR_ARBRE_TESTE_E2E' > "$depot/tools/e2e_steps.sh"; commit_depot "etapes de l'arbre testé"
construire_image
remise; FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local (tranche 2) : un tools/e2e_steps.sh de l'arbre testé n'est jamais lu (R-94) : le texte lancé est celui du dépôt de l'outil" "$([ $code -eq 0 ] && ! grep -qF 'MARQUEUR_ARBRE_TESTE_E2E' "$FAUX_LOG" && grep -qF 'e2e_enchainer()' "$FAUX_LOG"; echo $?)"

# --- code 5 : la commande exacte de construction depuis le worktree de l'arbre (R-20261101-116, Q222 a)
nouveau_depot
wt_depot=$(cd "$depot" && git rev-parse --show-toplevel)
: > "$FX/images"
remise; lance run
verifie "ci_local (tranche 2) : image absente : la phrase donne « cd <worktree> && bash tools/ci_local.sh up » avec le dossier de l'arbre testé" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : cd $wt_depot && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
# R-20261101-118 (Q229 a) : la phrase du code 5 nomme le worktree RÉEL de la branche visée (git worktree list --porcelain), non le dépôt courant ;
# sans worktree pour cette branche, elle donne git worktree add <chemin> <branche> avec le chemin de la convention de tools/worktree.sh.
# Les valeurs attendues qui suivent la phrase (l. 210, 331, 367, 806, 971) restent vraies sans changement : la branche visée y est main,
# ouverte dans le dépôt courant. Remplace : rien. Retrait : permanent.
git -C "$depot" branch feat/avec-worktree
git -C "$depot" worktree add -q "$tmp/wt-avec" feat/avec-worktree
git -C "$depot" branch feat/sans-worktree
wt_avec=$(git -C "$tmp/wt-avec" rev-parse --show-toplevel)
remise; lance run feat/avec-worktree
verifie "ci_local (R-118, Q229 a) : branche visée ouverte dans un autre worktree : la phrase nomme ce worktree, non le dépôt courant" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : cd $wt_avec && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
remise; PMZILLA_LAB_WORKTREES="$tmp/wts-q229" lance run feat/sans-worktree
verifie "ci_local (R-118, Q229 a) : branche sans worktree : la phrase donne git worktree add <chemin> <branche> puis cd, chemin wt-<branche avec / remplacé par ->" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : git worktree add $tmp/wts-q229/wt-feat-sans-worktree feat/sans-worktree && cd $tmp/wts-q229/wt-feat-sans-worktree && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ ! -e "$tmp/wts-q229" ]; echo $?)"
git -C "$depot" branch 'a;b'
remise; PMZILLA_LAB_WORKTREES="$tmp/wts-q229" lance run 'a;b'
verifie "ci_local (R-118, revue) : branche « a;b » sans worktree : nom et chemins cités par printf %q (a\\;b), jamais un ; nu" "$([ $code -eq 5 ] && grep -qF 'git worktree add '"$tmp"'/wts-q229/wt-a\;b a\;b && cd '"$tmp"'/wts-q229/wt-a\;b && bash tools/ci_local.sh up)' "$tmp/s"; echo $?)"
# R-20261101-120 (Q237) : HEAD détaché (train) : commande sur le worktree principal, puis la ligne fixe préfixée « ci_local : » (image absente).
git -C "$depot" checkout -q --detach
remise; lance run
verifie "ci_local (R-120, Q237) : HEAD détaché, image absente : commande sur le worktree principal, puis la ligne fixe" "$([ $code -eq 5 ] && [ "$(sed -n 1p "$tmp/s")" = "ci_local : image absente ou périmée pour cet arbre (lancer : cd $wt_depot && bash tools/ci_local.sh up)" ] && [ "$(sed -n 2p "$tmp/s")" = "ci_local : si une branche du train change la clé (ci/Dockerfile, verrou npm, bloc # /// script, engines.npm), construire l'image depuis le worktree de cette branche" ] && [ "$(wc -l < "$tmp/s" | tr -d ' ')" -eq 2 ]; echo $?)"
git -C "$depot" checkout -q main
construire_image

# --- ci/passage.sh : phase e2e (9.1, 9.3), avec les VRAIES étapes de tools/e2e_steps.sh et de faux uv, npm, node, sonde et passe
fe="$tmp/fauxe"; mkdir -p "$fe"
cat > "$fe/uv" <<'SCRIPT'
#!/bin/bash
echo "uv $*" >> "$FX/uv-args"
case "$*" in
  *"tools/db.py migrate"*) echo migrer >> "$FX/ordre"; echo "port=${DBTEST_PORT:-absente} pw_longueur=${#PMZILLA_LAB_DB_PASSWORD}" > "$FX/migrer-env"; exit "${FAUX_MIGRER_CODE:-0}" ;;
  *jeu_synthetique.py*|*tranche1.py*) echo chargeur >> "$FX/ordre"; echo "port=${DBTEST_PORT:-absente} pw_longueur=${#PMZILLA_LAB_DB_PASSWORD}" > "$FX/chargeur-env"; exit "${FAUX_CHARGEUR_CODE:-0}" ;;
  *" -c "*)
    n=$(( $(cat "$FX/sql-n" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FX/sql-n"
    cat >> "$FX/sql-recu"
    echo sql >> "$FX/ordre"; echo "pw_longueur=${#PMZILLA_LAB_DB_PASSWORD} port=${DBTEST_PORT:-absente}" >> "$FX/sql-env"
    [ "$n" = "${FAUX_SQL_KO:-0}" ] && exit 1
    exit 0 ;;
esac
exit 0
SCRIPT
cat > "$fe/npm" <<'SCRIPT'
#!/bin/bash
echo build >> "$FX/ordre"
echo "cwd=$(basename "$PWD") args=$* mothra=$(compgen -v MOTHRA_ | sort | tr '\n' ',') base=$(compgen -v PMZILLA_LAB_DB_ | sort | tr '\n' ',')" > "$FX/build-env"
exit "${FAUX_BUILD_CODE:-0}"
SCRIPT
cat > "$fe/node" <<'SCRIPT'
#!/bin/bash
echo serveur >> "$FX/ordre"
echo "pid=$$ cwd=$(basename "$PWD") jeu=${MOTHRA_DATASET-absent} port=${MOTHRA_PORT:-} base=${DBTEST_PORT:-} vues_longueur=${#PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS} stockage_longueur=${#PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA} superutilisateur=${PMZILLA_LAB_DB_PASSWORD-absent}" > "$FX/serveur-env"
echo "VUES=${PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS:-}" > "$FX/serveur-secret"
echo "STOCKAGE=${PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA:-}" > "$FX/serveur-secret-stockage"
[ "${FAUX_SERVEUR_SORT:-0}" = 1 ] && exit 0
# À l'arrêt (TERM), le faux serveur le note dans $FX/arrets : la sonde ne répond plus pour un serveur arrêté (la seconde passe vérifie le port libre, sans délai fixe).
/bin/sleep 120 & s=$!
trap 'echo arret >> "$FX/arrets"; kill "$s" 2>/dev/null; exit 0' TERM
wait "$s"
SCRIPT
cat > "$fe/sonde" <<'SCRIPT'
#!/bin/bash
echo "sonde $1" >> "$FX/sondes"
[ "${FAUX_SONDE_KO:-0}" = 1 ] && exit 1
# Deux passes : un serveur lancé puis arrêté ne répond plus (arrêts >= lancements) ; FAUX_SONDE_APRES_ARRET=1 simule un port encore tenu après l'arrêt.
lances=$(grep -c '^serveur$' "$FX/ordre" 2>/dev/null); arretes=$(wc -l < "$FX/arrets" 2>/dev/null | tr -d ' ')
[ "${FAUX_SONDE_APRES_ARRET:-0}" != 1 ] && [ "${lances:-0}" -gt 0 ] && [ "${arretes:-0}" -ge "${lances:-0}" ] && exit 1
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
  [ -s "$FX/serveur-env" ] && exit 0
  /bin/sleep 0.1
done
exit 1
SCRIPT
chmod +x "$fe/uv" "$fe/npm" "$fe/node" "$fe/sonde"
rm -rf "$tmp/arbre-e"; mkdir -p "$tmp/arbre-e"; cp -R "$tmp/arbre-q/." "$tmp/arbre-e/"
mkdir -p "$tmp/arbre-e/mothra/server" "$tmp/arbre-e/tests/e2e"; : > "$tmp/arbre-e/mothra/server/.gitkeep"
: > "$tmp/arbre-e/tests/e2e/exemple.spec.ts"   # R-20261103-6 (Q1) : une spécification de bout en bout dans l'arbre, sans quoi la phase e2e est « sans objet »
# Faux run_all propre au scénario e2e (le partagé, copié de arbre-q, imprime le mot de passe pour le test de la phase base et reste tel quel) :
# il n'imprime que la longueur du mot de passe reçu, pour que le contrôle « aucun secret dans la sortie » garde son grep entier.
cat > "$tmp/arbre-e/tests/run_all.sh" <<'SCRIPT'
#!/bin/bash
echo "ARGS=$*"
echo "RUN_ALL_JOBS=${RUN_ALL_JOBS:-}"
echo "DBPORT=${DBTEST_PORT:-}/${PMZILLA_LAB_DB_PORT:-}"
echo "MDP_LONGUEUR=${#PMZILLA_LAB_DB_PASSWORD}"
if [ "$1" = --portable ] && [ "${FAUX_PORTABLE_ROUGE:-0}" = 1 ]; then
  echo "TOTAL : 5 tests dans 2 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"; exit 1
fi
case " ${FAUX_SUITES_ROUGES:-} " in
  *" $1 "*) echo "TOTAL : 1 tests dans 1 suites · 1 suite(s) en échec : $1 · durée totale 1,0 s"; exit 1 ;;
esac
echo "TOTAL : 1 tests dans 1 suites · tous réussis · durée totale 1,0 s"
SCRIPT
cat > "$tmp/arbre-e/tests/run_e2e.sh" <<'SCRIPT'
#!/bin/bash
echo passe >> "$FX/ordre"
echo "port=${DBTEST_PORT:-absente} url=${MOTHRA_E2E_URL:-absente} superutilisateur=${PMZILLA_LAB_DB_PASSWORD-absent}" > "$FX/passe-env"
# Ligne de fin du rapporteur « line » de Playwright (R-20261103-6, Q1) : FAUX_PASSE_SORTIE la remplace, vide = rien d'imprimé
# Seconde passe (projet empreinte) : FAUX_PASSE_SORTIE_EMPREINTE, à défaut FAUX_PASSE_SORTIE
if [ "${MOTHRA_E2E_PROJET:-}" = empreinte ] && [ -n "${FAUX_PASSE_SORTIE_EMPREINTE+x}" ]; then printf '%s\n' "$FAUX_PASSE_SORTIE_EMPREINTE"; else printf '%s\n' "${FAUX_PASSE_SORTIE-  7 passed (3s)}"; fi
# test-strategy-mac-part : FAUX_PASSE_CODE_EMPREINTE donne son propre code à la seconde passe (rouge de la seule passe empreinte)
if [ "${MOTHRA_E2E_PROJET:-}" = empreinte ] && [ -n "${FAUX_PASSE_CODE_EMPREINTE+x}" ]; then exit "$FAUX_PASSE_CODE_EMPREINTE"; fi
exit "${FAUX_PASSE_CODE:-0}"
SCRIPT
tar -cf "$tmp/arbre-e.tar" -C "$tmp/arbre-e" tests tools mothra
rm -rf "$tmp/arbre-e-sans"; mkdir -p "$tmp/arbre-e-sans"; cp -R "$tmp/arbre-e/." "$tmp/arbre-e-sans/"; rm -rf "$tmp/arbre-e-sans/tests/e2e"   # sans aucune spécification
tar -cf "$tmp/arbre-e-sans.tar" -C "$tmp/arbre-e-sans" tests tools mothra
cat "$racine/tools/e2e_steps.sh" "$PASSAGE" > "$tmp/interieur-e.sh"   # ce que ci_local lance : les étapes, puis passage.sh
mkdir -p "$tmp/navigateurs/chromium-1234" "$tmp/sans-navigateur"
pw_e="pw-faux-e"   # valeur témoin du mot de passe de la base, posée par référence
# R-20261124-49 : préparation seule. Le faux uname donne Linux, d'où /usr/local/bin/python3 absent sur le Mac : l'interpréteur de l'image est injecté (E2E_PYTHON_IMAGE), un vrai interpréteur hors des racines refusées.
py_e=$(cd / && uv python find 2>/dev/null) || py_e=/usr/local/bin/python3
lance_passage_e() { # <archive> ; variables en préfixe ; sortie dans $tmp/spe, code dans $code
  rm -rf "$tmp/hp"; mkdir -p "$tmp/hp"
  rm -f "$FX/ordre" "$FX/sql-recu" "$FX/sql-env" "$FX/sql-n" "$FX/uv-args" "$FX/serveur-env" "$FX/serveur-secret" "$FX/serveur-secret-stockage" "$FX/passe-env" "$FX/build-env" "$FX/sondes" "$FX/arrets" "$FX/migrer-env" "$FX/chargeur-env"
  ( cd "$tmp" && HOME="$tmp/hp" FAUX_SONDES="$tmp/sondes" E2E_CMD_SONDE="$fe/sonde" E2E_PYTHON_IMAGE="$py_e" PATH="$fe:$fq:$fp:$PATH" PMZILLA_LAB_DB_PASSWORD="$pw_e" CI_PASSAGE_CPUS=3 bash "$tmp/interieur-e.sh" < "$1" ) > "$tmp/spe" 2>&1; code=$?
}
ordre_e() { tr '\n' ' ' < "$FX/ordre" 2>/dev/null; }
rouge_e() { # <cause> : la ligne rouge de la phase e2e, code 1, jamais de ligne verte pour elle
  [ "$code" -eq 1 ] && grep -Eq "^ci_passage : phase e2e : rouge · [0-9]+ s : $1\$" "$tmp/spe" && ! grep -q 'phase e2e : verte' "$tmp/spe"
}
export PLAYWRIGHT_BROWSERS_PATH="$tmp/navigateurs"
lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : trois phases vertes : code 0, lignes portable, base puis e2e dans cet ordre" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase e2e : verte · 7 tests · [0-9]+ s$' "$tmp/spe" && [ "$(grep -n 'phase portable : verte' "$tmp/spe" | cut -d: -f1)" -lt "$(grep -n 'phase base : verte' "$tmp/spe" | cut -d: -f1)" ] && [ "$(grep -n 'phase base : verte' "$tmp/spe" | cut -d: -f1)" -lt "$(grep -n 'phase e2e : verte' "$tmp/spe" | cut -d: -f1)" ]; echo $?)"
# Assertion modifiée (revue C6) : la chaîne lance deux passes (principale puis empreinte), l'ordre attendu porte « serveur passe » deux fois.
verifie "ci_passage e2e : ordre des étapes : migrations, jeu synthétique, deux rôles, construction du bundle, serveur, passe, serveur (mode par défaut), passe empreinte" "$([ "$(ordre_e)" = "migrer chargeur sql sql build serveur passe serveur passe " ]; echo $?)"
attendu_seuils="SET ROLE pmzilla_mothra; DO \$\$ BEGIN IF EXISTS (SELECT 1 FROM pg_catalog.pg_attribute WHERE attrelid = 'mothra.threshold_history'::regclass AND attname = 'set_by_role' AND NOT attisdropped) THEN INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by, set_by_role) VALUES ('sample_median_min_items', 5, DATE '2026-10-27', 'author-1', 'not_recorded'), ('sample_p85_min_items', 20, DATE '2026-10-27', 'author-1', 'not_recorded'); ELSE INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by) VALUES ('sample_median_min_items', 5, DATE '2026-10-27', 'author-1'), ('sample_p85_min_items', 20, DATE '2026-10-27', 'author-1'); END IF; END \$\$; RESET ROLE;"
# R-20261116-58 : forme conditionnelle (set_by_role = not_recorded seulement si la colonne existe, schéma après la migration 0041)
# Q270 (R-20261101-129) : les deux seuils d'échantillon sont posés par l'appel SQL du rôle de stockage, sous ce rôle (la fonction SQL de la base jetable du passage)
# Valeur de la médiane : 5 (R-20261102-5, Q281 (a) : plancher de masquage, tailles du jeu synthétique 5, 5, 9 et 5), qui remplace 10 (Q270)
verifie "ci_passage e2e : seuils d'échantillon : une ligne datée par seuil (5 et 20) dans mothra.threshold_history, posée après SET ROLE pmzilla_mothra, dans l'appel du rôle de stockage" "$(grep 'pmzilla_mothra LOGIN PASSWORD' "$FX/sql-recu" | grep -qF "$attendu_seuils"; echo $?)"
verifie "ci_passage e2e : les seuils ne comptent pas comme un appel de plus : deux appels SQL en tout" "$([ "$(cat "$FX/sql-n")" = 2 ]; echo $?)"
s_vues=$(sed 's/^VUES=//' "$FX/serveur-secret"); s_stockage=$(sed 's/^STOCKAGE=//' "$FX/serveur-secret-stockage")
verifie "ci_passage e2e : les deux rôles reçoivent leur mot de passe par l'entrée standard de la fonction SQL (psycopg via uv, SQL et secret sur l'entrée), jamais en argument ; aucun client psql" "$([ "$(grep -c '^ALTER ROLE' "$FX/sql-recu")" -eq 2 ] && grep -q 'pmzilla_mothra_views' "$FX/sql-recu" && grep -q 'pmzilla_mothra LOGIN' "$FX/sql-recu" && grep -qF "$s_vues" "$FX/sql-recu" && grep -qF "$s_stockage" "$FX/sql-recu" && ! grep -qF "$s_vues" "$FX/uv-args" && ! grep -qF "$s_stockage" "$FX/uv-args" && ! grep -qF "$pw_e" "$FX/uv-args" && grep -q 'uv run --no-project --with psycopg\[binary\] python -I -c' "$FX/uv-args" && ! grep -q psql "$FX/uv-args"; echo $?)"
verifie "ci_passage e2e : le mot de passe du superutilisateur est lu dans l'environnement par le processus (fonction SQL, migrations, chargeur : ${#pw_e} caractères), avec le port de la base du conteneur voisin" "$(grep -qx "pw_longueur=${#pw_e} port=55432" "$FX/sql-env" && grep -qx "port=55432 pw_longueur=${#pw_e}" "$FX/migrer-env" && grep -qx "port=55432 pw_longueur=${#pw_e}" "$FX/chargeur-env"; echo $?)"
verifie "ci_passage e2e : le serveur reçoit les deux secrets de rôle (32 caractères), jamais celui du superutilisateur, sur 3210, jeu synthétique, depuis mothra/server ; la passe vise 127.0.0.1:3210 sans mot de passe" "$(grep -q 'cwd=server jeu=synthetic port=3210 base=55432 vues_longueur=32 stockage_longueur=32 superutilisateur=absent' "$FX/serveur-env" && grep -qx 'port=55432 url=http://127.0.0.1:3210 superutilisateur=absent' "$FX/passe-env"; echo $?)"
verifie "ci_passage e2e : la construction tourne dans mothra/ (npm run build) sans variable MOTHRA_* ni PMZILLA_LAB_DB_*" "$(grep -qx 'cwd=mothra args=run build mothra= base=' "$FX/build-env"; echo $?)"
verifie "ci_passage e2e : le serveur est arrêté à la fin" "$(! kill -0 "$(sed 's/^pid=\([0-9]*\) .*/\1/' "$FX/serveur-env")" 2>/dev/null; echo $?)"
verifie "ci_passage e2e : la suite de la phase base a bien reçu le mot de passe (longueur ${#pw_e}, non nulle), sans qu'il soit imprimé" "$([ "${#pw_e}" -gt 0 ] && grep -qx "MDP_LONGUEUR=${#pw_e}" "$tmp/spe"; echo $?)"
verifie "ci_passage e2e : ni secret de rôle ni mot de passe du superutilisateur dans la sortie du passage" "$(! grep -qF -e "$s_vues" -e "$s_stockage" -e "$pw_e" "$tmp/spe"; echo $?)"
verifie "ci/passage.sh (tranche 2) : le mot de passe est lu par Python (os.environ), jamais développé par le shell ; aucun client psql ; psycopg" "$(grep -qF 'os.environ["PMZILLA_LAB_DB_PASSWORD"]' "$PASSAGE" && grep -qF 'psycopg' "$PASSAGE" && ! grep -Eq '^[^#]*psql' "$PASSAGE"; echo $?)"

# Fiche du 2026-11-22 (a), R-20261122-39 : une E2E_CMD_PASSE héritée de l'environnement (faux qui écrit « 1 passed ») n'est jamais lancée : la vraie
# passe de l'arbre tourne, et le compte de la phase verte est celui de son script (7), pas celui du faux (1).
cat > "$fe/passe-heritee" <<'SCRIPT'
#!/bin/bash
echo heritee >> "$FX/ordre"
echo "  1 passed (1s)"
SCRIPT
chmod +x "$fe/passe-heritee"
E2E_CMD_PASSE="$fe/passe-heritee" lance_passage_e "$tmp/arbre-e.tar"
# Assertion modifiée (revue C6) : ordre à deux passes.
verifie "ci_passage e2e : une E2E_CMD_PASSE héritée n'est pas lancée : la passe de l'arbre tourne (ordre sans « heritee »), la phase verte compte ses 7 tests et non le « 1 passed » du faux" "$([ "$code" -eq 0 ] && [ "$(ordre_e)" = "migrer chargeur sql sql build serveur passe serveur passe " ] && grep -Eq '^ci_passage : phase e2e : verte · 7 tests · [0-9]+ s$' "$tmp/spe"; echo $?)"
FAUX_MIGRER_CODE=3 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : migrations en échec : phase rouge « migrations », rien après" "$(rouge_e migrations && [ "$(ordre_e)" = "migrer " ]; echo $?)"
FAUX_CHARGEUR_CODE=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : jeu synthétique en échec : phase rouge « jeu synthétique »" "$(rouge_e 'jeu synthétique' && [ "$(ordre_e)" = "migrer chargeur " ]; echo $?)"
FAUX_SQL_KO=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : rôle des vues en échec : phase rouge « rôle des vues »" "$(rouge_e 'rôle des vues' && [ "$(ordre_e)" = "migrer chargeur sql " ]; echo $?)"
FAUX_SQL_KO=2 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : rôle de stockage en échec : phase rouge « rôle de stockage »" "$(rouge_e 'rôle de stockage' && [ "$(ordre_e)" = "migrer chargeur sql sql " ]; echo $?)"
FAUX_BUILD_CODE=7 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : construction en échec : phase rouge « construction du bundle », ni serveur ni passe" "$(rouge_e 'construction du bundle' && [ "$(ordre_e)" = "migrer chargeur sql sql build " ]; echo $?)"
FAUX_SONDE_KO=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : le serveur n'écoute jamais : phase rouge « serveur », phrase, passe non lancée, serveur arrêté" "$(rouge_e serveur && grep -q "Le serveur Mothra n'écoute pas" "$tmp/spe" && ! grep -q '^passe$' "$FX/ordre" && ! kill -0 "$(sed 's/^pid=\([0-9]*\) .*/\1/' "$FX/serveur-env")" 2>/dev/null; echo $?)"
FAUX_SERVEUR_SORT=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : le serveur sort aussitôt alors que la sonde réussit : phase rouge « serveur », passe non lancée" "$(rouge_e serveur && grep -q "s'est arrêté alors que le port répond" "$tmp/spe" && ! grep -q '^passe$' "$FX/ordre"; echo $?)"
py_e=/chemin/absent-de-l-image lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : interpréteur de l'image absent (MOTHRA_PYTHON) : phase rouge « serveur », raison imprimée, le faux serveur n'est jamais lancé (R-20261124-49, revue O1 D2)" "$(rouge_e serveur && grep -q 'MOTHRA_PYTHON : interpréteur introuvable (chemin absent)' "$tmp/spe" && ! grep -q 'serveur' "$FX/ordre" && [ ! -e "$FX/serveur-env" ]; echo $?)"
FAUX_PASSE_CODE=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : passe rouge : phase rouge « passe », code 1, serveur arrêté" "$(rouge_e passe && ! kill -0 "$(sed 's/^pid=\([0-9]*\) .*/\1/' "$FX/serveur-env")" 2>/dev/null; echo $?)"
PLAYWRIGHT_BROWSERS_PATH="$tmp/sans-navigateur" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : image sans Chromium : phrase exacte, phase rouge « navigateur absent », aucune étape lancée, pas de preuve (Q210)" "$(rouge_e 'navigateur absent' && grep -qxF "ci_passage : navigateur absent de l'image (rebaser sur main ou reconstruire l'image)" "$tmp/spe" && [ ! -e "$FX/ordre" ]; echo $?)"
PLAYWRIGHT_BROWSERS_PATH="" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : PLAYWRIGHT_BROWSERS_PATH absente (ancienne image) : même phase rouge" "$(rouge_e 'navigateur absent' && [ ! -e "$FX/ordre" ]; echo $?)"
FAUX_SUITES_ROUGES="flow_store" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : phase base rouge : la phase e2e est lancée quand même (étapes et passe, ligne verte), le verdict reste rouge (code 1) et nomme la suite rouge" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : flow_store$' "$tmp/spe" && grep -Eq '^ci_passage : phase e2e : verte · 7 tests · [0-9]+ s$' "$tmp/spe" && grep -q '^passe$' "$FX/ordre"; echo $?)"
FAUX_PORTABLE_ROUGE=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : phase portable rouge : base et e2e lancées quand même et vertes, le verdict reste rouge (code 1)" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s' "$tmp/spe" && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spe" && grep -Eq '^ci_passage : phase e2e : verte · 7 tests · [0-9]+ s$' "$tmp/spe" && grep -q '^passe$' "$FX/ordre"; echo $?)"
FAUX_PORTABLE_ROUGE=1 FAUX_SUITES_ROUGES="flow_store" FAUX_PASSE_CODE=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e : les trois phases rouges : une ligne rouge par phase, code 1, aucune phase sautée" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s' "$tmp/spe" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : flow_store$' "$tmp/spe" && grep -Eq '^ci_passage : phase e2e : rouge · [0-9]+ s : passe$' "$tmp/spe" && ! grep -q 'sautée' "$tmp/spe"; echo $?)"
PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-e.tar"
verifie "ci_passage e2e : ci/passage.sh lancé sans les étapes devant lui : « phase e2e : non lancée », code inchangé (0), jamais une ligne verte pour e2e" "$([ $code -eq 0 ] && grep -qxF 'ci_passage : phase e2e : non lancée (étapes de bout en bout absentes du script intérieur)' "$tmp/spq" && ! grep -q 'phase e2e : verte' "$tmp/spq"; echo $?)"

# --- garde du nombre de tests de la phase e2e (R-20261103-6, Q1) : verte seulement si la passe a lancé au moins un test, le nombre sur sa ligne
lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : la ligne verte porte le nombre de tests lus dans « N passed » de la passe : « verte · 7 tests · <durée> s », la sortie de la passe reste affichée" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase e2e : verte · 7 tests · [0-9]+ s$' "$tmp/spe" && grep -qxF '  7 passed (3s)' "$tmp/spe"; echo $?)"
FAUX_PASSE_SORTIE=$'\033[32m  1 passed\033[39m (1s)' lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : un seul test, avec des séquences de couleur autour du compte : « verte · 1 test · <durée> s »" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase e2e : verte · 1 test · [0-9]+ s$' "$tmp/spe"; echo $?)"
FAUX_PASSE_SORTIE="" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : passe de code 0 qui n'imprime aucun compte, alors que l'arbre porte une spécification : phase rouge « aucun test lancé », code 1, jamais verte" "$(rouge_e 'aucun test lancé'; echo $?)"
FAUX_PASSE_SORTIE="  0 passed (1s)" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : « 0 passed » : phase rouge « aucun test lancé »" "$(rouge_e 'aucun test lancé'; echo $?)"
FAUX_PASSE_SORTIE="  3 skipped" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : que des tests sautés : phase rouge « aucun test lancé »" "$(rouge_e 'aucun test lancé'; echo $?)"
FAUX_PASSE_SORTIE="  3 skipped" FAUX_PASSE_SORTIE_EMPREINTE="  3 passed (1s)" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (revue C6/C7) : passe principale de code 0 à « 3 skipped », empreinte à « 3 passed » : rouge « aucun test lancé », aucune seconde passe lancée" "$(rouge_e 'aucun test lancé' && [ "$(ordre_e)" = "migrer chargeur sql sql build serveur passe " ]; echo $?)"
FAUX_SONDE_APRES_ARRET=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (revue C6) : le port répond encore après l'arrêt du premier serveur : rouge « serveur », phrase, aucune seconde passe lancée" "$(rouge_e serveur && grep -q "répond encore après son arrêt" "$tmp/spe" && [ "$(ordre_e)" = "migrer chargeur sql sql build serveur passe " ]; echo $?)"
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE="  7 passed (3s)" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e (Q1) : passe de code 1 : la cause reste « passe » (le compte ne la masque pas)" "$(rouge_e passe; echo $?)"
lance_passage_e "$tmp/arbre-e-sans.tar"
verifie "ci_passage e2e (Q1) : aucune spécification de bout en bout dans l'arbre : « sans objet » (phrase exacte), jamais « verte » ni « rouge », aucune étape lancée, code 0" "$([ $code -eq 0 ] && grep -qxF "ci_passage : phase e2e : sans objet (aucune spécification de bout en bout dans l'arbre)" "$tmp/spe" && ! grep -q 'phase e2e : verte' "$tmp/spe" && ! grep -q 'phase e2e : rouge' "$tmp/spe" && [ ! -e "$FX/ordre" ]; echo $?)"
verifie "ci/passage.sh (Q1) : la règle neuve dit ce qu'elle remplace (rien) et sa condition de retrait" "$(grep -qF 'Garde du nombre de tests (R-20261103-6, Q1). Remplace : rien. Retrait : permanent, tant que la phase e2e existe.' "$PASSAGE"; echo $?)"

# --- noms des tests de bout en bout rouges (test-strategy-mac-part, « The end-to-end phase names its red tests ») : une ligne par test de la liste « <n> failed », avant la ligne rouge
noms_e2e() { grep '^ci_passage : e2e en échec : ' "$tmp/spe"; }
nom_a='[chromium] › sheet.spec.ts:12:3 › opens the sheet'
nom_b='[chromium] › other.spec.ts:4:1 › group › l’état é & 100 %'
nom_emp='[empreinte] › sheet.empreinte.spec.ts:8:3 › shows no name'
ligne_noms() { printf 'ci_passage : e2e en échec : %s\n' "$@"; }
avant_la_ligne_rouge() { [ "$(grep -n '^ci_passage : e2e en échec : ' "$tmp/spe" | tail -1 | cut -d: -f1)" -lt "$(grep -n '^ci_passage : phase e2e : rouge' "$tmp/spe" | cut -d: -f1)" ]; }
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE=$'  1 failed\n    [chromium] › sheet.spec.ts:12:3 › opens the sheet\n  41 passed (3m)' lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : un test rouge : une seule ligne de nom, avant la ligne rouge « passe », code 1" "$(rouge_e passe && [ "$(noms_e2e)" = "$(ligne_noms "$nom_a")" ] && avant_la_ligne_rouge; echo $?)"
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE=$'\033[31m  1 failed\033[39m\n\033[31m    [chromium] › sheet.spec.ts:12:3 › opens the sheet ──────────\033[39m\r\n  41 passed (3m)' lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : couleurs, retour chariot et traits retirés : la même ligne" "$(rouge_e passe && [ "$(noms_e2e)" = "$(ligne_noms "$nom_a")" ]; echo $?)"
FAUX_PASSE_SORTIE="  41 passed (3m)" FAUX_PASSE_SORTIE_EMPREINTE=$'  1 failed\n    [empreinte] › sheet.empreinte.spec.ts:8:3 › shows no name' FAUX_PASSE_CODE_EMPREINTE=1 lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : passe empreinte rouge après un « passed » de la passe principale : son seul nom, cause « passe empreinte »" "$(rouge_e 'passe empreinte' && [ "$(noms_e2e)" = "$(ligne_noms "$nom_emp")" ]; echo $?)"
autres=$'[1/42] [chromium] › progress.spec.ts:1:1 › in progress\n  1) [chromium] › sheet.spec.ts:12:3 › opens the sheet ────\n\n    Error: expect failed\n\n  2 failed\n    [chromium] › sheet.spec.ts:12:3 › opens the sheet ───\n    [chromium] › other.spec.ts:4:1 › group › l’état é & 100 % ───\n  1 interrupted\n    [chromium] › interrupted.spec.ts:2:1 › cut\n  1 flaky\n    [chromium] › flaky.spec.ts:2:1 › sometimes\n  1 did not run\n  41 passed (3m)'
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE="$autres" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : seuls les tests de la liste « 2 failed » (ni détail numéroté, ni progression, ni interrompu, ni instable)" "$(rouge_e passe && [ "$(noms_e2e)" = "$(ligne_noms "$nom_a" "$nom_b")" ]; echo $?)"
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE=$'  2 failed\n    [chromium] › sheet.spec.ts:12:3 › opens the sheet\n    [chromium] › sheet.spec.ts:12:3 › opens the sheet\n  41 passed (3m)' lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : le même test listé deux fois : une seule ligne" "$(rouge_e passe && [ "$(noms_e2e)" = "$(ligne_noms "$nom_a")" ]; echo $?)"
FAUX_PASSE_CODE=1 FAUX_PASSE_SORTIE="Error: la passe s'est arrêtée" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : rouge sans liste lisible : « nom illisible », cause « passe »" "$(rouge_e passe && [ "$(noms_e2e)" = "ci_passage : e2e en échec : nom illisible" ]; echo $?)"
FAUX_PASSE_SORTIE="  42 passed (3m)" lance_passage_e "$tmp/arbre-e.tar"
verifie "ci_passage e2e noms : phase verte : aucune ligne de nom" "$([ $code -eq 0 ] && ! grep -q '^ci_passage : e2e en échec :' "$tmp/spe"; echo $?)"

# --- rejeu dans ci/passage.sh (Q220) : les suites en arguments, sans base ni phase base ou e2e
lance_rejeu() { # <archive> <suites...> ; variables en préfixe ; sortie dans $tmp/spj
  local a=$1; shift
  rm -rf "$tmp/hp"; mkdir -p "$tmp/hp"; : > "$tmp/sondes"
  ( cd "$tmp" && HOME="$tmp/hp" FAUX_SONDES="$tmp/sondes" PATH="$fq:$fp:$PATH" bash "$PASSAGE" --rejeu "$@" < "$a" ) > "$tmp/spj" 2>&1; code=$?
}
PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_rejeu "$tmp/arbre-q.tar" alpha beta
verifie "ci_passage rejeu : les suites nommées seules (ARGS=alpha beta, ni --portable ni phase), RUN_ALL_JOBS = processeurs du passage, aucun mot de passe de base, base non sondée, ligne verte, code 0" "$([ $code -eq 0 ] && [ "$(grep -c '^ARGS=' "$tmp/spj")" -eq 1 ] && grep -qx 'ARGS=alpha beta' "$tmp/spj" && grep -qx 'RUN_ALL_JOBS=3' "$tmp/spj" && grep -qx 'MDP=absent' "$tmp/spj" && grep -qx 'DBPORT=/' "$tmp/spj" && [ ! -s "$tmp/sondes" ] && grep -Eq '^ci_passage : rejeu : verte · [0-9]+ s$' "$tmp/spj" && ! grep -q 'ci_passage : phase' "$tmp/spj"; echo $?)"
FAUX_SUITES_ROUGES="beta" CI_PASSAGE_CPUS=3 lance_rejeu "$tmp/arbre-q.tar" beta alpha
verifie "ci_passage rejeu : une suite rouge : « rejeu : rouge · <durée> s : beta », code 1" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : rejeu : rouge · [0-9]+ s : beta$' "$tmp/spj"; echo $?)"
CI_PASSAGE_CPUS=3 lance_rejeu "$tmp/arbre-q.tar" 'x$(echo pwned)'
verifie "ci_passage rejeu : un nom passe en argument du shell, jamais interpolé" "$(grep -qF 'ARGS=x$(echo pwned)' "$tmp/spj" && ! grep -q '^pwned' "$tmp/spj"; echo $?)"

# --- ci_local run --rejeu portable <suites> (Q220, R-20261101-116)
nouveau_depot
wt_depot=$(cd "$depot" && git rev-parse --show-toplevel)
: > "$FX/images"; construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-j"; printf '%s\tvert\t%s\n' "$ARBRE_MAIN" "$(printf 'c%.0s' $(seq 64))" > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-j"; printf '%s\t%s\tportable,base,e2e\n' "$ARBRE_MAIN" "$(printf 'c%.0s' $(seq 64))" > "$CI_LOCAL_PREUVES"
verdicts_avant=$(cat "$CI_LOCAL_VERDICTS"); preuves_avant=$(cat "$CI_LOCAL_PREUVES")
n_rapports_avant=$(ls "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | wc -l | tr -d ' ')
remise; FAUX_PASSAGE=rejeu_vert lance run --rejeu portable alpha beta
verifie "ci_local rejeu : vert, code 0, dernière ligne « rejeu vert (arbre, image) : alpha beta »" "$([ $code -eq 0 ] && derniere | grep -Eq "^ci_local : rejeu vert \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}\) : alpha beta\$"; echo $?)"
cmd_j=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | head -1)
verifie "ci_local rejeu : pas de base (aucun create ni start), une seule option --network none, --shm-size 1g, les noms en arguments après ci_passage --rejeu, aucune variable de base, texte intérieur sans les étapes e2e" "$([ "$(n_appels 'docker create')" -eq 0 ] && [ "$(n_appels 'docker start')" -eq 0 ] && [ "$(printf '%s' "$cmd_j" | grep -o -- '--network [^ ]*' | wc -l | tr -d ' ')" -eq 1 ] && printf '%s' "$cmd_j" | grep -qF -- '--network none' && printf '%s' "$cmd_j" | grep -qF -- '--shm-size 1g' && grep -qF 'ci_passage --rejeu alpha beta' "$FAUX_LOG" && ! printf '%s' "$cmd_j" | grep -q 'PMZILLA_LAB_DB' && ! grep -qF 'e2e_enchainer()' "$FAUX_LOG"; echo $?)"
verifie "ci_local rejeu : le conteneur est retiré, aucune place ni ticket gardés" "$(grep -q '^docker rm -f pmzilla-ci-[0-9a-f]*$' "$FAUX_LOG" && ! grep -q '^docker rm -f -v pmzilla-ci-[0-9a-f]*-base' "$FAUX_LOG" && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
verifie "ci_local rejeu : ni verdict (la ligne de l'arbre n'est ni retirée ni changée), ni preuve, ni rapport (Q227 3)" "$([ "$(cat "$CI_LOCAL_VERDICTS")" = "$verdicts_avant" ] && [ "$(cat "$CI_LOCAL_PREUVES")" = "$preuves_avant" ] && [ "$(ls "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | wc -l | tr -d ' ')" = "$n_rapports_avant" ] && ! grep -q 'verdict enregistré\|preuve enregistrée' "$tmp/s"; echo $?)"
remise; FAUX_PASSAGE=rejeu_rouge lance run --rejeu portable beta
verifie "ci_local rejeu : rouge, code 1, dernière ligne « rejeu rouge (arbre, image) : beta », verdicts inchangés" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : rejeu rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}\) : beta\$" && [ "$(cat "$CI_LOCAL_VERDICTS")" = "$verdicts_avant" ]; echo $?)"
remise; FAUX_PASSAGE=sans_verdict lance run --rejeu portable beta
verifie "ci_local rejeu : conteneur sans ligne du lanceur : code 1, « aucun verdict du lanceur (code 125) »" "$([ $code -eq 1 ] && derniere | grep -q 'rejeu rouge .* : aucun verdict du lanceur (code 125)$'; echo $?)"
# R-20261116-14 (Q4 a) et R-20261116-16 : « run --rejeu portable a-b » sort de cette liste de refus (le nom à tiret interne est accepté, cas plus bas) ;
# un tiret en tête (« -a ») y entre
for args in "run --rejeu" "run --rejeu portable" "run --rejeu complet alpha" "run --rejeu portable a;b" "run --rejeu portable --x" "run --rejeu portable -a" "run --rejeu portable é"; do
  remise; lance $args
  verifie "ci_local rejeu : usage « $args » refusé (code 2, phrase d'usage de D9 pour le rejeu), aucun appel à Docker" "$([ $code -eq 2 ] && grep -qxF "ci_local : usage : run --rejeu portable <suite> [<suite>…]" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
remise; FAUX_PASSAGE=rejeu_vert lance run --rejeu portable lock-hooks a-b
verifie "ci_local rejeu : des noms à tiret interne sont acceptés (R-20261116-14, R-20261116-16) : code 0, reçus comme arguments séparés après ci_passage --rejeu" "$([ $code -eq 0 ] && grep -qF 'ci_passage --rejeu lock-hooks a-b' "$FAUX_LOG"; echo $?)"
remise; lance up --rejeu portable alpha
verifie "ci_local rejeu : « up --rejeu » reste une erreur d'usage générale (code 2)" "$([ $code -eq 2 ] && grep -qxF "ci_local : usage : bash tools/ci_local.sh run [<branche>] | build | up" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
# passage.sh sans étapes : « phase e2e : non lancée » ne donne jamais un verdict vert ni une preuve (revue de la tranche 2)
export CI_LOCAL_PREUVES="$tmp/preuves-nl"; : > "$CI_LOCAL_PREUVES"
remise; FAUX_PASSAGE=phases_e2e_non_lancee lance run
verifie "ci_local : phase e2e non lancée : verdict rouge (code 1) qui la nomme, aucune ligne vert pour l'arbre, aucune preuve" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : verdict rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable,base\) : phase e2e non lancée\$" && ! grep -q "^${ARBRE_MAIN}${TAB}vert" "$CI_LOCAL_VERDICTS" && [ ! -s "$CI_LOCAL_PREUVES" ] && ! grep -q 'preuve enregistrée' "$tmp/s"; echo $?)"
unset CI_LOCAL_PREUVES
remise; FAUX_DOCKER_ARRETE=1 lance run --rejeu portable alpha
verifie "ci_local rejeu : Docker arrêté : code 3, aucun conteneur" "$([ $code -eq 3 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
echo "nouveau" > "$depot/non-suivi.txt"
remise; lance run --rejeu portable alpha
verifie "ci_local rejeu : arbre non propre : code 4, aucun conteneur" "$([ $code -eq 4 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
rm -f "$depot/non-suivi.txt"
commun=$(git -C "$depot" rev-parse --path-format=absolute --git-common-dir)
verrou="$commun/pmzilla-fin-en-cours"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre" > "$verrou/branche"; echo "jeton-verrou-j" > "$verrou/jeton"
remise; lance run --rejeu portable alpha
verifie "ci_local rejeu : verrou d'une autre fin : code 7, aucun conteneur" "$([ $code -eq 7 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
remise; FINISH_LOCK_TOKEN=jeton-verrou-j FAUX_PASSAGE=rejeu_vert lance run --rejeu portable alpha
verifie "ci_local rejeu : avec le jeton de la fin, le rejeu a lieu" "$([ $code -eq 0 ] && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
rm -rf "$verrou"
: > "$FX/images"
remise; lance run --rejeu portable alpha
verifie "ci_local rejeu : image absente : code 5 avec la commande exacte depuis le worktree (R-20261101-116)" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : cd $wt_depot && bash tools/ci_local.sh up)" "$tmp/s"; echo $?)"
construire_image
lacher_places
tenir_place 1
remise
( cd "$depot" && exec env FAUX_PASSAGE=rejeu_vert bash "$SCRIPT" run --rejeu portable alpha ) > "$tmp/sq" 2>&1 &
q=$!
attendre_ligne "$tmp/sq" 'ci_local : en file (position 1, 1 passage(s) en cours sur 1 places)' 100; vu=$?
avant_liberation=$(n_appels 'docker run')
set -- $HOLDERS; kill "$1" 2>/dev/null; wait "$1" 2>/dev/null
attendre_fin "$q" 150
verifie "ci_local rejeu : il passe par la file comme un passage (en file tant que la place est tenue, aucun conteneur), puis prend la place et va au bout" "$([ "$vu" -eq 0 ] && [ "$avant_liberation" -eq 0 ] && [ $code -eq 0 ] && grep -Eq '^ci_local : place 1 prise, départ$' "$tmp/sq"; echo $?)"
lacher_places

# --- preuve enregistrée (9.4, D6)
export CI_LOCAL_VERDICTS="$tmp/verdicts-pr"; printf 'ffffffffffffffffffffffffffffffffffffffff\tvert\t%s\n' "$(printf 'e%.0s' $(seq 64))" > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-pr"; printf 'eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee\t%s\tportable,base,e2e\n' "$(printf 'd%.0s' $(seq 64))" > "$CI_LOCAL_PREUVES"
autre_preuve=$(cat "$CI_LOCAL_PREUVES")
remise; FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local preuve : trois phases vertes : « phases portable,base,e2e » dans le verdict, code 0" "$([ $code -eq 0 ] && derniere | grep -Eq "^ci_local : verdict vert \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable,base,e2e, 2 suites, 2 suites Mac non lancées\)\$"; echo $?)"
verifie "ci_local preuve : « preuve enregistrée pour l'arbre <court> (phases portable,base,e2e) » juste avant le verdict, après « verdict enregistré »" "$(n=$(wc -l < "$tmp/s"); [ "$(sed -n "$((n-1))p" "$tmp/s")" = "ci_local : preuve enregistrée pour l'arbre ${ARBRE_MAIN:0:12} (phases portable,base,e2e)" ] && [ "$(sed -n "$((n-2))p" "$tmp/s")" = "ci_local : verdict enregistré pour l'arbre ${ARBRE_MAIN:0:12}" ]; echo $?)"
cle_v=$(grep "^$ARBRE_MAIN$TAB" "$CI_LOCAL_VERDICTS" | cut -f3)
verifie "ci_local preuve : ligne <arbre><TAB><clé d'image><TAB><phases><TAB><empreinte du runner> (quatre champs, workflow-pruning U-D2 ; tâche 5.5), autre ligne de trois champs inchangée, droits 600, aucun verrou laissé" "$(grep -qx "${ARBRE_MAIN}${TAB}${cle_v}${TAB}portable,base,e2e${TAB}$(bash "$SCRIPT" runner)" "$CI_LOCAL_PREUVES" && printf '%s' "$cle_v" | grep -Eq '^[0-9a-f]{64}$' && grep -qxF "$autre_preuve" "$CI_LOCAL_PREUVES" && [ "$(wc -l < "$CI_LOCAL_PREUVES" | tr -d ' ')" -eq 2 ] && [ "$(droits "$CI_LOCAL_PREUVES")" = 600 ] && [ ! -e "$CI_LOCAL_PREUVES.lock" ]; echo $?)"
verifie "ci_local preuve : le fichier des verdicts garde son format de trois champs (arbre, vert, clé)" "$(grep -Eq "^${ARBRE_MAIN}${TAB}vert${TAB}[0-9a-f]{64}\$" "$CI_LOCAL_VERDICTS" && ! grep -Eq "portable" "$CI_LOCAL_VERDICTS"; echo $?)"
remise; FAUX_PASSAGE=phases_e2e_rouge lance run
verifie "ci_local preuve : phase e2e rouge : code 1, verdict rouge qui nomme la cause, la ligne de preuve de l'arbre, retirée au départ, ne revient pas ; l'autre reste" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : verdict rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable,base\) : passe\$" && ! grep -q "^$ARBRE_MAIN$TAB" "$CI_LOCAL_PREUVES" && grep -qxF "$autre_preuve" "$CI_LOCAL_PREUVES" && ! grep -q 'preuve' "$tmp/s"; echo $?)"
cp "$CI_LOCAL_PREUVES" "$tmp/preuves-avant"
remise; FAUX_PASSAGE=phases_base lance run
verifie "ci_local preuve : vert sans phase e2e : ni preuve ni phrase de preuve, fichier inchangé (jamais une preuve sans e2e)" "$([ $code -eq 0 ] && ! grep -q 'preuve' "$tmp/s" && cmp -s "$CI_LOCAL_PREUVES" "$tmp/preuves-avant"; echo $?)"
unset CI_LOCAL_PREUVES
remise; FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local preuve : faux Docker sans CI_LOCAL_PREUVES : rien n'est lu ni écrit (aucun fichier de preuve dans le dossier de données), aucune phrase" "$([ $code -eq 0 ] && [ ! -e "$PMZILLA_LAB_DATA/ci/preuves" ] && ! grep -q 'preuve' "$tmp/s"; echo $?)"
export CI_LOCAL_PREUVES="$tmp/dossier-absent-pr/preuves"
remise; FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local preuve : écriture impossible : « preuve non enregistrée (écriture impossible) » juste avant le verdict, code inchangé (0)" "$(n=$(wc -l < "$tmp/s"); [ $code -eq 0 ] && [ "$(sed -n "$((n-1))p" "$tmp/s")" = "ci_local : preuve non enregistrée (écriture impossible)" ] && [ ! -e "$tmp/dossier-absent-pr" ]; echo $?)"
unset CI_LOCAL_PREUVES

# --- empreinte du runner (workflow-pruning, design U-D2 ; tâche 5.5 ; requirement « The proof line carries the runner fingerprint »)
empreinte_attendue=$(cat "$SCRIPT" "$racine/tools/e2e_steps.sh" "$racine/ci/passage.sh" | { shasum -a 256 2>/dev/null || sha256sum; } | cut -c1-64)
sortie_runner=$(bash "$SCRIPT" runner 2>&1); code_runner=$?
verifie "ci_local runner : imprime le SHA-256 (64 hexadécimaux) de tools/ci_local.sh, tools/e2e_steps.sh et ci/passage.sh dans cet ordre, code 0" "$([ $code_runner -eq 0 ] && [ "$sortie_runner" = "$empreinte_attendue" ] && printf '%s' "$sortie_runner" | grep -Eq '^[0-9a-f]{64}$'; echo $?)"
# copie des trois fichiers : un octet changé change l'empreinte ; un fichier absent donne le code 4 et la phrase ; rien n'est écrit
rt="$tmp/runner-copie"; mkdir -p "$rt/tools" "$rt/ci"
cp "$SCRIPT" "$rt/tools/ci_local.sh"; cp "$racine/tools/e2e_steps.sh" "$rt/tools/e2e_steps.sh"; cp "$racine/ci/passage.sh" "$rt/ci/passage.sh"
cp "$racine/tools"/*.sh "$rt/tools/" 2>/dev/null; cp "$racine/tools"/*.py "$rt/tools/" 2>/dev/null; cp "$racine/tools"/*.txt "$rt/tools/" 2>/dev/null
avant_copie=$(bash "$rt/tools/ci_local.sh" runner 2>&1)
verifie "ci_local runner : la copie intacte donne la même empreinte" "$([ "$avant_copie" = "$sortie_runner" ]; echo $?)"
for fichier in tools/e2e_steps.sh ci/passage.sh; do
  cp "$rt/$fichier" "$tmp/runner-sauve"; printf '#' >> "$rt/$fichier"
  apres=$(bash "$rt/tools/ci_local.sh" runner 2>&1); c=$?
  verifie "ci_local runner : un octet de plus dans $fichier change l'empreinte (code 0, 64 hexadécimaux)" "$([ $c -eq 0 ] && [ "$apres" != "$sortie_runner" ] && printf '%s' "$apres" | grep -Eq '^[0-9a-f]{64}$'; echo $?)"
  cp "$tmp/runner-sauve" "$rt/$fichier"
done
printf '#' >> "$rt/tools/ci_local.sh"
apres=$(bash "$rt/tools/ci_local.sh" runner 2>&1); c=$?
verifie "ci_local runner : un octet de plus dans tools/ci_local.sh change l'empreinte" "$([ $c -eq 0 ] && [ "$apres" != "$sortie_runner" ]; echo $?)"
cp "$SCRIPT" "$rt/tools/ci_local.sh"
find "$rt" -type f | sort > "$tmp/rt-avant"; : > "$FAUX_LOG"
rm "$rt/tools/e2e_steps.sh"
manque=$(bash "$rt/tools/ci_local.sh" runner 2>&1); c=$?
verifie "ci_local runner : tools/e2e_steps.sh manquant : code 4 et « script intérieur introuvable (tools/e2e_steps.sh) ; rien n'est lancé »" "$([ $c -eq 4 ] && printf '%s' "$manque" | grep -qF "ci_local : script intérieur introuvable (tools/e2e_steps.sh) ; rien n'est lancé"; echo $?)"
cp "$racine/tools/e2e_steps.sh" "$rt/tools/e2e_steps.sh"; rm "$rt/ci/passage.sh"
manque=$(bash "$rt/tools/ci_local.sh" runner 2>&1); c=$?
verifie "ci_local runner : ci/passage.sh manquant : code 4 et la phrase du fichier" "$([ $c -eq 4 ] && printf '%s' "$manque" | grep -qF "ci_local : script intérieur introuvable (ci/passage.sh) ; rien n'est lancé"; echo $?)"
cp "$racine/ci/passage.sh" "$rt/ci/passage.sh"
find "$rt" -type f | sort > "$tmp/rt-apres"
verifie "ci_local runner : ne lance aucun conteneur, n'écrit aucun fichier (arbre de la copie inchangé, journal de Docker vide)" "$(cmp -s "$tmp/rt-avant" "$tmp/rt-apres" 2>/dev/null; [ ! -s "$FAUX_LOG" ]; echo $?)"
verifie "ci_local runner : un argument de plus est refusé (usage, code 2)" "$(bash "$SCRIPT" runner x >/dev/null 2>&1; [ $? -eq 2 ]; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
