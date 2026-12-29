#!/bin/bash
# Test de tools/ci_local.sh, suite ci_local_base : conteneur de la base, phases portable et base, places (change workflow-pruning, design E-D9, R-20261204-16 : découpage de l'ancien test_ci_local.sh à ses trois séparateurs de bande ; aucune assertion changée).
# Fixtures partagées : tests/ci_local/aide_ci_local.sh (faux Docker, faux Colima, dépôts temporaires). Aucune vraie image, aucun conteneur, aucun réseau.
# Lancement à la main : bash tests/ci_local/test_ci_local_base.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

# =================================================================================================================================
# Tranche 1 du change ci-local-runner (D1 à D3, D11 ; R-20261101-59, -73, -74, -76, -78) : deux conteneurs, phase base, places et file.
# Faux Docker : « create » garde le fichier d'environnement de la base tel qu'il est à la création, « run » garde le mot de passe reçu
# dans l'environnement du processus docker (FX/mdp-suites). Les attentes de la file se font sur de vrais processus de fond.
# =================================================================================================================================
nouveau_depot
: > "$FX/images"
construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-t1"; : > "$CI_LOCAL_VERDICTS"
unset FAUX_BASE_ABSENTE FAUX_CREATE_ECHEC FAUX_INFO FAUX_BASE_INJOIGNABLE FAUX_PORTABLE_ROUGE FAUX_SUITES_ROUGES PMZILLA_LAB_DB_PORT PMZILLA_LAB_DB_PASSWORD
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"
retraits_ok() { # les suites sont retirées, puis la base (avec son volume), dans cet ordre
  local l1 l2
  l1=$(grep -n '^docker rm -f pmzilla-ci-[0-9a-f]*$' "$FAUX_LOG" | head -1 | cut -d: -f1)
  l2=$(grep -n '^docker rm -f -v pmzilla-ci-[0-9a-f]*-base$' "$FAUX_LOG" | head -1 | cut -d: -f1)
  [ -n "$l1" ] && [ -n "$l2" ] && [ "$l1" -lt "$l2" ]
}

# --- D1 : deux conteneurs, aucun réseau, aucun port, aucune variable de l'appelant, mot de passe hors des arguments
remise; rm -f "$FX"/envfile* "$FX/mdp-suites"
PMZILLA_LAB_DB_PASSWORD="$faux_mdp" DBTEST_PORT=55999 PMZILLA_LAB_DB_PORT=55998 GH_TOKEN=faux-jeton-x lance run
cree=$(grep '^docker create' "$FAUX_LOG")
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')
nom_s=$(printf '%s\n' "$ligne_run" | sed -n 's/.*--name \(pmzilla-ci-[0-9a-f]*\) .*/\1/p' | head -1)
mdp_b=$(sed -n 's/^POSTGRES_PASSWORD=//p' "$FX/envfile" 2>/dev/null)
img_compose=$(grep -E '^[[:space:]]+image:' "$racine/docker-compose.yml" | head -1 | sed -E 's/^[[:space:]]+image:[[:space:]]*//; s/["[:space:]]//g')
verifie "ci_local : deux conteneurs : une création et un démarrage de la base, un seul docker run (les suites), code 0" "$([ $code -eq 0 ] && [ "$(n_appels 'docker create')" -eq 1 ] && [ "$(n_appels 'docker start')" -eq 1 ] && [ "$(n_appels 'docker run')" -eq 1 ] && [ -n "$nom_s" ]; echo $?)"
verifie "ci_local : base : <suites>-base, --network none, --tmpfs, --shm-size 1g, --cpus 1, --memory 2048m, port 55432, image de docker-compose.yml (une seule source)" "$(printf '%s' "$cree" | grep -qF -- "--name ${nom_s}-base" && printf '%s' "$cree" | grep -qF -- '--network none' && printf '%s' "$cree" | grep -qF -- '--tmpfs ' && printf '%s' "$cree" | grep -qF -- '--shm-size 1g' && printf '%s' "$cree" | grep -qF -- '--cpus 1 ' && printf '%s' "$cree" | grep -qF -- '--memory 2048m' && printf '%s' "$cree" | grep -qF -- " $img_compose" && grep -qx 'PGPORT=55432' "$FX/envfile" && printf '%s' "$cree" | grep -qF -- '--label pmzilla-lab-ci=1' && [ -n "$img_compose" ]; echo $?)"
cmd_run=$(printf '%s\n' "$ligne_run" | head -1)   # la commande docker run seule (le texte du script intérieur, plus bas, contient « mkdir -p »)
verifie "ci_local : aucun port publié, aucun montage, volume, périphérique ni socket, dans la base comme dans les suites" "$(! printf '%s\n%s' "$cree" "$cmd_run" | grep -Eq -- '(^| )(-p|-P|--publish|--publish-all|-v|--volume|--mount|--device|--privileged)( |=)|docker\.sock'; echo $?)"
verifie "ci_local : les suites partagent la boucle locale de la base (--network container:<base>), aucun réseau Docker créé" "$(printf '%s' "$ligne_run" | grep -qF -- "--network container:${nom_s}-base" && ! printf '%s' "$ligne_run" | grep -qF -- '--network none' && ! grep -q '^docker network' "$FAUX_LOG"; echo $?)"
verifie "ci_local : mot de passe de la base : dans un fichier d'environnement de droits 600 à la création, retiré aussitôt" "$([ -n "$mdp_b" ] && [ "${#mdp_b}" -ge 16 ] && [ "$(cat "$FX/envfile.mode")" = 600 ] && [ ! -e "$(cat "$FX/envfile.chemin")" ]; echo $?)"
verifie "ci_local : mot de passe jamais dans un argument enregistré ni dans la sortie ; les suites le reçoivent par l'environnement du processus docker (--env sans valeur)" "$(! grep -qF "$mdp_b" "$FAUX_LOG" && ! grep -qF "$mdp_b" "$tmp/s" && printf '%s' "$ligne_run" | grep -q -- '--env PMZILLA_LAB_DB_PASSWORD ' && [ "$(cat "$FX/mdp-suites")" = "$mdp_b" ]; echo $?)"
verifie "ci_local : rien de l'appelant n'atteint un conteneur (mot de passe, ports, jeton) : ni valeur, et le mot de passe reçu est celui de la base du passage" "$(! printf '%s\n%s' "$cree" "$ligne_run" | grep -Eq 'mdp-appelant-x|55999|55998|faux-jeton-x' && [ "$(cat "$FX/mdp-suites")" != "$faux_mdp" ]; echo $?)"
verifie "ci_local : fin verte : les suites sont retirées, puis la base" "$(retraits_ok; echo $?)"
remise; FAUX_PASSAGE=rouge lance run
verifie "ci_local : fin rouge : les suites sont retirées, puis la base" "$([ $code -eq 1 ] && retraits_ok; echo $?)"
remise; FAUX_PASSAGE=interrompre lance_relais run
verifie "ci_local : interruption (INT) : code 130, les suites puis la base retirées, aucune place gardée" "$([ $code -eq 130 ] && retraits_ok && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ]; echo $?)"
remise; FAUX_CREATE_ECHEC=1 lance run
verifie "ci_local : base non créée : code 1, phrase, aucun conteneur de suites, base retirée, place rendue" "$([ $code -eq 1 ] && grep -qxF "ci_local : base du conteneur non démarrée ; rien n'est lancé" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && grep -q '^docker rm -f -v pmzilla-ci-[0-9a-f]*-base$' "$FAUX_LOG" && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ]; echo $?)"
unset FAUX_CREATE_ECHEC

# --- Revue a posteriori de 4.1 (R-20261105-12) : TERM au seul script pendant le tube du passage ou du rejeu, TERM pendant « docker create »
attendre_marque() { # <fichier> <dixièmes de seconde au plus> : 0 dès que le fichier existe
  local i=0
  while [ ! -e "$1" ] && [ "$i" -lt "$2" ]; do sleep 0.1; i=$((i + 1)); done
  [ -e "$1" ]
}
remise; rm -f "$FX/run-en-cours" "$FX/run-fini" "$FX/run.pid"
( cd "$depot" && exec env FAUX_PASSAGE=long bash "$SCRIPT" run ) > "$tmp/sq" 2>&1 &
q=$!
attendre_marque "$FX/run-en-cours" 100; vu=$?
kill -TERM "$q" 2>/dev/null
attendre_fin "$q" 150
verifie "ci_local : TERM au seul script pendant le docker run du passage : code 143, les suites puis la base retirées AVANT la fin naturelle du faux run, place rendue" "$([ "$vu" -eq 0 ] && [ $code -eq 143 ] && [ ! -e "$FX/run-fini" ] && retraits_ok && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ]; echo $?)"
remise; rm -f "$FX/run-en-cours" "$FX/run-fini" "$FX/run.pid"
( cd "$depot" && exec env FAUX_PASSAGE=long bash "$SCRIPT" run --rejeu portable alpha ) > "$tmp/sq" 2>&1 &
q=$!
attendre_marque "$FX/run-en-cours" 100; vu=$?
kill -TERM "$q" 2>/dev/null
attendre_fin "$q" 150
verifie "ci_local : TERM au seul script pendant le docker run du rejeu : code 143, le conteneur retiré AVANT la fin naturelle du faux run, place rendue" "$([ "$vu" -eq 0 ] && [ $code -eq 143 ] && [ ! -e "$FX/run-fini" ] && grep -q '^docker rm -f pmzilla-ci-[0-9a-f]*$' "$FAUX_LOG" && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
sleep 6   # laisse finir les restes du faux run avant la suite
for sig in TERM; do   # INT est ignoré par un script lancé en arrière-plan sans contrôle de tâches (hérité) : TERM seul ici
  remise; rm -f "$FX/create-en-cours" "$FX/create.pid" "$TMPDIR"/ci_local_base.*
  ( cd "$depot" && exec env FAUX_CREATE_LONG=1 bash "$SCRIPT" run ) > "$tmp/sq" 2>&1 &
  q=$!
  attendre_marque "$FX/create-en-cours" 100; vu=$?
  kill -"$sig" "$q" 2>/dev/null
  kill -TERM "$(cat "$FX/create.pid" 2>/dev/null)" 2>/dev/null   # le faux client « docker create » s'arrête avec le script, comme sur un Ctrl-C
  attendre_fin "$q" 150
  restes=$(ls "$TMPDIR"/ci_local_base.* 2>/dev/null | wc -l | tr -d ' ')
  verifie "ci_local : $sig pendant docker create de la base : aucun fichier d'environnement de la base ne reste dans TMPDIR, la base retirée, place rendue" "$([ "$vu" -eq 0 ] && [ $code -eq 143 ] && [ "$restes" -eq 0 ] && grep -q '^docker rm -f -v pmzilla-ci-[0-9a-f]*-base$' "$FAUX_LOG" && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ]; echo $?)"
done

# --- D11 : image de la base absente = code 5 avant tout conteneur ; jamais tirée ni construite par le script
remise; FAUX_BASE_ABSENTE=1 lance run
verifie "ci_local : image ParadeDB absente : code 5, phrase de D11, aucun docker run ni create ni pull ni build" "$([ $code -eq 5 ] && grep -qxF "ci_local : image de la base absente (à tirer par l'auteur)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ] && [ "$(n_appels 'docker pull')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 0 ]; echo $?)"
verifie "ci_local : le script ne tire jamais d'image (aucun pull hors commentaire)" "$(! grep -Eq '^[^#]*[[:space:]]pull([[:space:]]|$)' "$SCRIPT"; echo $?)"
remise; FAUX_BASE_ABSENTE=1 lance_borne run
verifie "ci_local : image de la base absente avec une place tenue : rendu tout de suite (jamais dans la file)" "$([ $code -eq 5 ]; echo $?)"

# --- change ci-local-base-image-from-tree (D1, D2) : l'image de la base est lue dans l'arbre prouvé, jamais dans le dépôt de l'outil
depot_avant=$depot; arbre_main_avant=$ARBRE_MAIN   # le bloc crée son propre dépôt : les cas suivants reprennent le leur
PHRASE_BASE_INTROUVABLE="ci_local : image de la base introuvable (docker-compose.yml) ; rien n'est lancé"
nouveau_depot; construire_image
printf 'services:\n  db:\n    image: exemple.invalid/base:7777\n' > "$depot/docker-compose.yml"; commit_depot "base 7777"
remise; lance run
verifie "ci_local : image de la base lue dans l'arbre prouvé : le create porte le tag de l'arbre, pas celui du dépôt de l'outil" "$([ $code -eq 0 ] && [ -n "$image_outil" ] && [ "$image_outil" != exemple.invalid/base:7777 ] && grep '^docker create' "$FAUX_LOG" | grep -q -- ' exemple.invalid/base:7777$' && ! grep -qF "$image_outil" "$FAUX_LOG"; echo $?)"
printf 'services:\n  db:\n    image: exemple.invalid/base:2000\n' > "$depot/docker-compose.yml"
( cd "$depot" && git checkout -q -b feat/base-2000 && git add -A && git commit -q -m "base 2000" && git checkout -q main )
remise; lance run feat/base-2000
verifie "ci_local : run <branche> depuis un checkout dont le compose diffère : la base prend le tag du sommet de la branche" "$([ $code -eq 0 ] && grep '^docker create' "$FAUX_LOG" | grep -q -- ' exemple.invalid/base:2000$' && ! grep -q 'exemple.invalid/base:7777' "$FAUX_LOG"; echo $?)"
( cd "$depot" && git checkout -q -b feat/sans-compose && git rm -q docker-compose.yml && git commit -q -m "sans compose" && git checkout -q main )
remise; lance run feat/sans-compose
verifie "ci_local : arbre prouvé sans docker-compose.yml : code 4, phrase de D2, ni run ni create (aucun repli vers le dépôt de l'outil)" "$([ $code -eq 4 ] && grep -qxF "$PHRASE_BASE_INTROUVABLE" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
( cd "$depot" && git checkout -q -b feat/image-illisible && printf 'services:\n  db:\n    build: .\n' > docker-compose.yml && git add -A && git commit -q -m "image illisible" && git checkout -q main )
remise; lance run feat/image-illisible
verifie "ci_local : ligne image: absente de l'arbre prouvé : code 4, phrase de D2, ni run ni create" "$([ $code -eq 4 ] && grep -qxF "$PHRASE_BASE_INTROUVABLE" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
( cd "$depot" && git checkout -q -b feat/image-sans-tag && printf 'services:\n  db:\n    image: sans-tag\n' > docker-compose.yml && git add -A && git commit -q -m "image sans tag" && git checkout -q main )
remise; lance run feat/image-sans-tag
verifie "ci_local : ligne image: mal formée (ni dépôt ni tag numérique) : code 4, phrase de D2, ni run ni create" "$([ $code -eq 4 ] && grep -qxF "$PHRASE_BASE_INTROUVABLE" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
remise; FAUX_BASE_CONNUE="$image_outil" lance run feat/base-2000
verifie "ci_local : image de l'arbre absente alors que celle du dépôt de l'outil est présente : code 5, phrase de D2, aucun create (aucun repli)" "$([ $code -eq 5 ] && grep -qxF "ci_local : image de la base absente (à tirer par l'auteur)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
printf 'services:\n  db:\n    image: exemple.invalid/base:3000\n' > "$depot/docker-compose.yml"   # modifié, non commité : HEAD porte 7777
remise; lance run --travail
verifie "ci_local : run --travail complet : la base prend le tag du compose de l'arbre de travail (non commité), pas celui de HEAD" "$([ $code -eq 0 ] && grep '^docker create' "$FAUX_LOG" | grep -q -- ' exemple.invalid/base:3000$' && ! grep -q 'exemple.invalid/base:7777' "$FAUX_LOG"; echo $?)"
printf 'services:\n  db:\n    image: exemple.invalid/base:7777\n' > "$depot/docker-compose.yml"
depot=$depot_avant; ARBRE_MAIN=$arbre_main_avant

# --- D2 : ci/passage.sh, phases portable puis base (arbre : faux lanceur, vraie ligne de tools/dbtest.sh, vraie liste des suites Mac)
verifie "ci_passage : garde de dérive : la ligne par défaut de tools/dbtest.sh nomme db, mothra et posture_evals, et tests/suites_mac.txt nomme posture_evals" "$(grep -E '^SUITES_PAR_DEFAUT=\(db .*posture_evals.* mothra simulation_geste outils_figes\)' "$racine/tools/dbtest.sh" >/dev/null && grep -q '^posture_evals:python' "$racine/tests/suites_mac.txt"; echo $?)"
verifie "ci_passage : une seule source de la liste par défaut : ci/passage.sh n'en recopie aucune suite" "$(! grep -Eq 'flow_import|flow_store|hybrid_search' "$PASSAGE"; echo $?)"
PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
nb=$(( $(grep -c '^ARGS=' "$tmp/spq") - 1 ))
verifie "ci_passage : portable puis base vertes : code 0, deux lignes de phase dans l'ordre, ligne de mémoire ensuite" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase portable : verte · [0-9]+ s$' "$tmp/spq" && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && [ "$(grep -n 'phase portable : verte' "$tmp/spq" | cut -d: -f1)" -lt "$(grep -n 'phase base : verte' "$tmp/spq" | cut -d: -f1)" ]; echo $?)"
verifie "ci_passage : la phase base lance la liste de la ligne de tools/dbtest.sh moins les suites propres au Mac (db et mothra oui, posture_evals non), et nomme celles qu'elle saute" "$(grep -qx 'ARGS=db' "$tmp/spq" && grep -qx 'ARGS=mothra' "$tmp/spq" && ! grep -qx 'ARGS=posture_evals' "$tmp/spq" && grep -Eq '^ci_passage : suites propres au Mac non lancées en phase base : [0-9]+ \(.*posture_evals' "$tmp/spq"; echo $?)"
verifie "ci_passage : la phase portable n'a ni repère ni mot de passe de base ; chaque suite de la phase base a le port 55432 posé par le script, le mot de passe du passage et les processeurs du passage" "$([ "$nb" -ge 2 ] && [ "$(grep -c '^DBPORT=/$' "$tmp/spq")" -eq 1 ] && [ "$(grep -c '^MDP=absent$' "$tmp/spq")" -eq 1 ] && [ "$(grep -c '^DBPORT=55432/55432$' "$tmp/spq")" -eq "$nb" ] && [ "$(grep -c '^MDP=pw-faux-q$' "$tmp/spq")" -eq "$nb" ] && [ "$(grep -c '^RUN_ALL_JOBS=3$' "$tmp/spq")" -eq $((nb + 1)) ]; echo $?)"
FAUX_BASE_INJOIGNABLE=1 PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : base injoignable au bout de 120 sondes : phrase de D2, phase base rouge, code 1, aucune suite de la phase base lancée" "$([ $code -eq 1 ] && grep -qxF 'ci_passage : base du conteneur injoignable au bout de 120 s' "$tmp/spq" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : base injoignable$' "$tmp/spq" && [ "$(wc -l < "$tmp/sondes" | tr -d ' ')" -eq 120 ] && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
FAUX_PORTABLE_ROUGE=1 PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : phase portable rouge : la phase base est lancée quand même (base sondée, suites lancées, ligne verte), le verdict reste rouge (code 1) et nomme la phase portable" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s' "$tmp/spq" && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && [ -s "$tmp/sondes" ] && grep -qx 'ARGS=db' "$tmp/spq" && grep -qx 'ARGS=mothra' "$tmp/spq" && ! grep -q 'sautée (phase précédente rouge)' "$tmp/spq"; echo $?)"
FAUX_SUITES_ROUGES="flow_store" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : une suite de la phase base en échec : phase base rouge qui la nomme, code 1, les suites suivantes sont lancées quand même" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : flow_store$' "$tmp/spq" && grep -qx 'ARGS=mothra' "$tmp/spq"; echo $?)"
PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q0.tar"
verifie "ci_passage : arbre sans tools/dbtest.sh : phase base rouge et bruyante (liste introuvable), code 1, jamais un vert, base non sondée" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : liste par défaut introuvable \(tools/dbtest\.sh\)$' "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq" && [ ! -s "$tmp/sondes" ]; echo $?)"
# Q269 : garde de la base en trust, en tête de la phase base (faux client : FAUX_TRUST=1 accepte la connexion, sinon la refuse)
: > "$tmp/connexions"
FAUX_CONNEXIONS="$tmp/connexions" FAUX_TRUST=1 PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : base en trust (le faux client accepte la connexion) : ligne exacte, phase base rouge, code 1, aucune suite de la phase base lancée (la phase portable seule)" "$([ $code -eq 1 ] && grep -qxF "ci_passage : base en trust : l'authentification n'est pas vérifiée" "$tmp/spq" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : base en trust$' "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
verifie "ci_passage : la garde se connecte avec un mot de passe construit (jamais celui de la base du passage, jamais le même deux fois) et ne l'écrit pas dans la sortie" "$(faux=$(sed -n '1s/^[0-9]* //p' "$tmp/connexions"); [ -n "$faux" ] && [ "$faux" != "$pw_q" ] && ! grep -qF "$faux" "$tmp/spq" && [ "$(wc -l < "$tmp/connexions" | tr -d ' ')" -eq 1 ]; echo $?)"
: > "$tmp/connexions"

# --- la marque de la base jetable (change test-strategy-test-database-mark, D4) : posée en phase base, après la garde de la base en trust et avant la première suite de base
MARQUE_SQL="ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui'"
: > "$tmp/poses"; : > "$tmp/ordre-marque"
FAUX_POSES="$tmp/poses" FAUX_ORDRE="$tmp/ordre-marque" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage marque : l'instruction de pose (ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui') est envoyée une fois, la phase base reste verte (code 0)" "$([ $code -eq 0 ] && [ "$(grep -c . "$tmp/poses")" -eq 1 ] && grep -qxF "$MARQUE_SQL" "$tmp/poses" && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq"; echo $?)"
verifie "ci_passage marque : la pose vient après la garde de la base en trust et avant la première suite de la phase base (ARGS=db)" "$([ "$(grep -n '^garde$' "$tmp/ordre-marque" | head -1 | cut -d: -f1)" -lt "$(grep -n '^pose$' "$tmp/ordre-marque" | head -1 | cut -d: -f1)" ] && [ "$(grep -n '^pose$' "$tmp/ordre-marque" | head -1 | cut -d: -f1)" -lt "$(grep -n '^suite db$' "$tmp/ordre-marque" | head -1 | cut -d: -f1)" ]; echo $?)"
verifie "ci_passage marque : l'instruction de pose ne porte ni le mot de passe du passage ni celui de la garde de la base en trust" "$(faux=$(sed -n '1s/^[0-9]* //p' "$tmp/connexions"); [ -s "$tmp/poses" ] && ! grep -qF "$pw_q" "$tmp/poses" && { [ -z "$faux" ] || ! grep -qF "$faux" "$tmp/poses"; }; echo $?)"
: > "$tmp/poses"; : > "$tmp/ordre-marque"
FAUX_MARQUE_CODE=1 FAUX_POSES="$tmp/poses" FAUX_ORDRE="$tmp/ordre-marque" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage marque : pose en échec : code 1 et la ligne « phase base : rouge · <durée> s : marque de la base jetable non posée »" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : marque de la base jetable non posée$' "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq"; echo $?)"
verifie "ci_passage marque : pose en échec : aucune suite de la phase base lancée (la phase portable seule)" "$([ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ] && ! grep -q '^suite db$' "$tmp/ordre-marque" && ! grep -qx 'ARGS=db' "$tmp/spq"; echo $?)"
: > "$tmp/poses"; : > "$tmp/ordre-marque"
FAUX_TRUST=1 FAUX_POSES="$tmp/poses" FAUX_ORDRE="$tmp/ordre-marque" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage marque : base en trust : la garde ferme avant la pose, aucune instruction de pose envoyée" "$([ $code -eq 1 ] && [ ! -s "$tmp/poses" ]; echo $?)"
: > "$tmp/connexions"
FAUX_CONNEXIONS="$tmp/connexions" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : base qui refuse le mot de passe faux : la garde a tenté une connexion, la phase base continue et reste verte (code 0, suites lancées)" "$([ $code -eq 0 ] && [ "$(wc -l < "$tmp/connexions" | tr -d ' ')" -eq 1 ] && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && ! grep -q 'base en trust' "$tmp/spq" && grep -qx 'ARGS=mothra' "$tmp/spq"; echo $?)"
verifie "ci_passage : la garde est posée après la sonde de la base et avant les suites, avec son commentaire Remplace / Retrait" "$(grep -qF 'Remplace : rien. Retrait : permanent tant que la phase base crée sa propre base.' "$PASSAGE" && [ "$(grep -n '^      garde_authentification; garde=' "$PASSAGE" | head -1 | cut -d: -f1)" -lt "$(grep -n 'for s in \$a_lancer' "$PASSAGE" | head -1 | cut -d: -f1)" ]; echo $?)"
# Revue Opus : la garde a trois issues (trust / refus d'authentification / garde inopérante). Cas du client lui-même : le vrai texte Python de ci/passage.sh tourne
# sous un faux uv, avec un faux module psycopg (PYTHONPATH) qui joue la réponse choisie par FAUX_PSY ; FAUX_UV=absent joue un uv introuvable (code 127).
PY_REEL=$(command -v python3)   # le vrai interpréteur, pris avant que les faux python3 des passages ne soient en tête du PATH
export PY_REEL
mkdir -p "$tmp/faux-uv-garde" "$tmp/faux-psy/psycopg"
cat > "$tmp/faux-uv-garde/uv" <<'SCRIPT'
#!/bin/bash
[ "${FAUX_UV:-}" = absent ] && { echo "uv: introuvable" >&2; exit 127; }
for dernier in "$@"; do :; done
PYTHONPATH="$FAUX_PSY_DIR" exec "$PY_REEL" -c "$dernier"
SCRIPT
cat > "$tmp/faux-psy/psycopg/__init__.py" <<'SCRIPT'
import os
if os.environ.get("FAUX_PSY") == "absent":
    raise ImportError("No module named psycopg")
class OperationalError(Exception):
    def __init__(self, msg, sqlstate=None):
        super().__init__(msg)
        self.sqlstate = sqlstate
class _Connexion:
    def close(self):
        pass
def connect(**kw):
    if not kw.get("password"):
        raise RuntimeError("pas de mot de passe")
    mode = os.environ.get("FAUX_PSY", "ok")
    if mode == "ok":
        return _Connexion()
    if mode == "28P01":
        raise OperationalError("connexion refusée", "28P01")
    if mode == "message":
        raise OperationalError('connection failed: FATAL:  password authentication failed for user "postgres"', None)
    if mode == "timeout":
        raise OperationalError("timeout expired")
    raise OperationalError("connection refused")
SCRIPT
chmod +x "$tmp/faux-uv-garde/uv"
garde_py() { # <mode FAUX_PSY> [variables en préfixe] : le vrai texte Python de la garde, sous le faux uv
  PATH_AVANT="$tmp/faux-uv-garde" CI_CMD_CONNEXION= FAUX_PSY_DIR="$tmp/faux-psy" FAUX_PSY="$1" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
}
garde_py ok
verifie "ci_passage : garde (client Python) : connexion réussie avec le mot de passe faux : base en trust, phase rouge, aucune suite" "$([ $code -eq 1 ] && grep -qxF "ci_passage : base en trust : l'authentification n'est pas vérifiée" "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
garde_py 28P01
verifie "ci_passage : garde (client Python) : refus SQLSTATE 28P01 : authentification vérifiée, la phase base continue (verte)" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && ! grep -q 'inopérante\|en trust' "$tmp/spq"; echo $?)"
garde_py message
verifie "ci_passage : garde (client Python) : SQLSTATE vide mais message « password authentication failed » : authentification vérifiée, la phase base continue (verte)" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && ! grep -q 'inopérante\|en trust' "$tmp/spq"; echo $?)"
inop="ci_passage : garde de l'authentification inopérante : "
for mode in timeout refuse; do
  garde_py "$mode"
  verifie "ci_passage : garde (client Python) : échec autre que l'authentification ($mode) : garde inopérante avec la cause courte, phase rouge, code 1, aucune suite, jamais un vert" "$([ $code -eq 1 ] && grep -qxF "${inop}OperationalError" "$tmp/spq" && grep -qF " s : garde de l'authentification inopérante : OperationalError" "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
done
garde_py absent
verifie "ci_passage : garde (client Python) : psycopg absent : garde inopérante (ImportError), phase rouge, aucune suite" "$([ $code -eq 1 ] && grep -qxF "ci_passage : garde de l'authentification inopérante : ImportError" "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
FAUX_UV=absent garde_py ok
verifie "ci_passage : garde : uv absent (code 127) : garde inopérante avec le code, phase rouge, aucune suite" "$([ $code -eq 1 ] && grep -qxF "ci_passage : garde de l'authentification inopérante : client terminé avec le code 127" "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
FAUX_CAUSE="plantage du client" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : garde : le client de test rend une autre erreur (code 11) : garde inopérante avec sa cause, aucune suite" "$([ $code -eq 1 ] && grep -qxF "ci_passage : garde de l'authentification inopérante : plantage du client" "$tmp/spq" && [ "$(grep -c '^ARGS=' "$tmp/spq")" -eq 1 ]; echo $?)"
verifie "ci_passage : garde : le mot de passe de la base du passage n'est jamais dans la sortie du passage" "$(! grep -qF "$pw_q" "$tmp/spq"; echo $?)"

# Couverture du serveur de Mothra en phase base (R-20261102-74) : arbre avec mothra/server, faux npm (journal des appels, code et sortie choisis)
mkdir -p "$tmp/arbre-c" "$tmp/fauxnpm-c"
cp -R "$tmp/arbre-q/tests" "$tmp/arbre-q/tools" "$tmp/arbre-c/"; mkdir -p "$tmp/arbre-c/mothra/server" "$tmp/arbre-c/mothra/outils"; echo '{}' > "$tmp/arbre-c/mothra/server/package.json"
echo '{"paquets":{"server":{"provisoire":true}}}' > "$tmp/arbre-c/mothra/outils/planchers-couverture.json"   # la couverture se décide sur le plancher déclaré
tar -cf "$tmp/arbre-c.tar" -C "$tmp/arbre-c" tests tools mothra
# arbre avec le plancher du serveur déclaré mais sans mothra/server ; arbre dont le fichier des planchers ne déclare pas « server »
mkdir -p "$tmp/arbre-c2" "$tmp/arbre-c3/mothra/outils"
cp -R "$tmp/arbre-q/tests" "$tmp/arbre-q/tools" "$tmp/arbre-c2/"; cp -R "$tmp/arbre-q/tests" "$tmp/arbre-q/tools" "$tmp/arbre-c3/"
mkdir -p "$tmp/arbre-c2/mothra/outils"; cp "$tmp/arbre-c/mothra/outils/planchers-couverture.json" "$tmp/arbre-c2/mothra/outils/"
echo '{"paquets":{"contract":{"provisoire":false}}}' > "$tmp/arbre-c3/mothra/outils/planchers-couverture.json"; mkdir -p "$tmp/arbre-c3/mothra/server"; echo '{}' > "$tmp/arbre-c3/mothra/server/package.json"
tar -cf "$tmp/arbre-c2.tar" -C "$tmp/arbre-c2" tests tools mothra; tar -cf "$tmp/arbre-c3.tar" -C "$tmp/arbre-c3" tests tools mothra
cat > "$tmp/fauxnpm-c/npm" <<'SCRIPT'
#!/bin/bash
echo "NPM|$*|$PWD|${DBTEST_PORT:-}/${PMZILLA_LAB_DB_PORT:-}|${PMZILLA_LAB_DB_PASSWORD:-absent}|${PMZILLA_LAB_DB_URL-absent}|${npm_config_offline:-}${npm_config_update_notifier:-}${npm_config_audit:-}${npm_config_fund:-}${NO_COLOR:-}|$(cat 2>/dev/null | wc -c | tr -d ' ')" >> "${FAUX_NPM_LOG:-/dev/null}"
echo "MPY|${MOTHRA_PYTHON-absent}" >> "${FAUX_NPM_LOG:-/dev/null}"
[ "${FAUX_NPM_CODE:-0}" = 127 ] && exit 127
[ "${FAUX_NPM_CODE:-0}" = 2 ] && echo "couverture : lancement impossible (spawn node ENOENT)"
echo "ℹ skipped ${FAUX_NPM_SAUTES:-0}"
[ "${FAUX_NPM_SANS_LIGNE:-0}" = 1 ] || echo "ℹ all files                |  91.37 |    84.02 |   88.00 |"
exit "${FAUX_NPM_CODE:-0}"
SCRIPT
cat > "$tmp/fauxnpm-c/timeout" <<'SCRIPT'
#!/bin/bash
echo "TIMEOUT|$*" >> "${FAUX_NPM_LOG:-/dev/null}"
[ "${FAUX_TIMEOUT_124:-0}" = 1 ] && exit 124
shift 3
exec "$@"
SCRIPT
chmod +x "$tmp/fauxnpm-c/npm" "$tmp/fauxnpm-c/timeout"
lance_couv() { # [variables en préfixe ; ARBRE_C pour un autre arbre] : passage avec faux npm et faux timeout en tête du PATH ; journal dans $tmp/npm.log
  : > "$tmp/npm.log"
  PMZILLA_LAB_DB_URL=x FAUX_NPM_LOG="$tmp/npm.log" PATH_AVANT="$tmp/fauxnpm-c" PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "${ARBRE_C:-$tmp/arbre-c.tar}"
}
lance_couv
verifie "ci_passage : la phase base lance npm run test:coverage dans mothra/server, une seule fois, avec le port de la base jetable et le mot de passe du passage" "$([ "$(grep -c '^NPM|' "$tmp/npm.log")" -eq 1 ] && grep -q '^NPM|run test:coverage|.*/mothra/server|55432/55432|pw-faux-q|' "$tmp/npm.log"; echo $?)"
verifie "ci_passage : la couverture retire PMZILLA_LAB_DB_URL (posée à l'appel), pose l'environnement du relais npm (hors ligne, sans mise à jour ni audit ni couleur), ferme l'entrée, et le mot de passe n'est jamais dans la sortie" "$(grep -q '^NPM|.*|pw-faux-q|absent|truefalsefalsefalse1|0$' "$tmp/npm.log" && ! grep -F "$pw_q" "$tmp/spq" | grep -vq '^MDP='; echo $?)"   # MDP= : la ligne témoin du faux run_all de l'arbre (l. 709), seule à porter le mot de passe
verifie "ci_passage : la couverture passe par timeout -k 5 1200 quand timeout existe" "$(grep -qx 'TIMEOUT|-k 5 1200 npm run test:coverage' "$tmp/npm.log"; echo $?)"
verifie "ci_passage : la couverture reçoit MOTHRA_PYTHON posé sur l'interpréteur de l'image (/usr/local/bin/python3), une seule fois (le serveur de Mothra l'exige, tâche 16.4)" "$([ "$(grep -c '^MPY|' "$tmp/npm.log")" -eq 1 ] && grep -qx 'MPY|/usr/local/bin/python3' "$tmp/npm.log"; echo $?)"
MOTHRA_PYTHON=/usr/bin/true lance_couv
verifie "ci_passage : la couverture ne reprend jamais MOTHRA_PYTHON de l'environnement du passage : l'interpréteur de l'image le remplace" "$(grep -qx 'MPY|/usr/local/bin/python3' "$tmp/npm.log" && ! grep -q '/usr/bin/true' "$tmp/npm.log"; echo $?)"
lance_couv
FAUX_TIMEOUT_124=1 lance_couv
verifie "ci_passage : timeout rend 124 : phase base rouge « couverture serveur (délai dépassé) », message dédié, jamais un vert" "$([ $code -eq 1 ] && grep -qxF 'ci_passage : couverture serveur : délai dépassé' "$tmp/spq" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : couverture serveur \(délai dépassé\)$' "$tmp/spq"; echo $?)"
FAUX_NPM_SAUTES=3 lance_couv
verifie "ci_passage : les tests sautés de la sortie sont imprimés avec la mesure (le plancher ne se fixe qu'à « sautés 0 »)" "$([ $code -eq 0 ] && grep -qxF 'ci_passage : couverture serveur : lignes 91.37, branches 84.02, sautés 3' "$tmp/spq"; echo $?)"
lance_couv
verifie "ci_passage : test:coverage code 0 (plancher provisoire ou tenu) : phase base verte, code 0, ligne de couverture lisible (lignes, branches), imprimée avant la ligne de phase" "$([ $code -eq 0 ] && grep -qxF 'ci_passage : couverture serveur : lignes 91.37, branches 84.02, sautés 0' "$tmp/spq" && grep -Eq '^ci_passage : phase base : verte · [0-9]+ s$' "$tmp/spq" && [ "$(grep -n 'couverture serveur : lignes' "$tmp/spq" | cut -d: -f1)" -lt "$(grep -n 'phase base : verte' "$tmp/spq" | cut -d: -f1)" ]; echo $?)"
FAUX_NPM_CODE=1 lance_couv
verifie "ci_passage : test:coverage code 1 (test en échec ou plancher non atteint) : phase base rouge qui nomme la couverture du serveur, code 1" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : couverture serveur \(tests en échec ou plancher non atteint\)$' "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq"; echo $?)"
FAUX_NPM_CODE=2 lance_couv
verifie "ci_passage : test:coverage code 2 (lancement impossible) : message dédié avec le code, phase base rouge, code 1" "$([ $code -eq 1 ] && grep -qxF 'ci_passage : couverture serveur : lancement impossible (code 2)' "$tmp/spq" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : couverture serveur \(lancement impossible, code 2\)$' "$tmp/spq"; echo $?)"
FAUX_NPM_CODE=127 lance_couv
verifie "ci_passage : npm absent (code 127) : lancement impossible, phase base rouge, jamais un vert" "$([ $code -eq 1 ] && grep -qxF 'ci_passage : couverture serveur : lancement impossible (code 127)' "$tmp/spq" && ! grep -q 'phase base : verte' "$tmp/spq"; echo $?)"
FAUX_NPM_SANS_LIGNE=1 lance_couv
verifie "ci_passage : test:coverage vert sans ligne « all files » : le dit, phase base verte (le code de couverture.mjs fait foi)" "$([ $code -eq 0 ] && grep -qxF 'ci_passage : couverture serveur : ligne « all files » absente de la sortie' "$tmp/spq"; echo $?)"
FAUX_SUITES_ROUGES="flow_store" lance_couv
verifie "ci_passage : une suite rouge et la couverture verte : la phase base nomme la suite seule, la couverture est quand même mesurée" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : flow_store$' "$tmp/spq" && [ "$(grep -c '^NPM|' "$tmp/npm.log")" -eq 1 ]; echo $?)"
PMZILLA_LAB_DB_PASSWORD="$pw_q" CI_PASSAGE_CPUS=3 lance_passage_q "$tmp/arbre-q.tar"
verifie "ci_passage : arbre sans fichier des planchers : couverture non lancée, dite, phase base verte (décision sur le plancher, pas sur le dossier)" "$([ $code -eq 0 ] && grep -qxF "ci_passage : couverture serveur : non lancée (aucun plancher du serveur dans l'arbre)" "$tmp/spq" && grep -Eq '^ci_passage : phase base : verte' "$tmp/spq"; echo $?)"
ARBRE_C="$tmp/arbre-c3.tar" lance_couv
verifie "ci_passage : fichier des planchers sans la clé « server » (mothra/server présent) : couverture non lancée, phase base verte, npm non appelé" "$([ $code -eq 0 ] && grep -qxF "ci_passage : couverture serveur : non lancée (aucun plancher du serveur dans l'arbre)" "$tmp/spq" && [ "$(grep -c '^NPM|' "$tmp/npm.log")" -eq 0 ]; echo $?)"
ARBRE_C="$tmp/arbre-c2.tar" lance_couv
verifie "ci_passage : plancher du serveur déclaré mais mothra/server absent : message propre, phase base rouge, code 1, npm non appelé" "$([ $code -eq 1 ] && grep -qxF 'ci_passage : couverture serveur : plancher déclaré, mothra/server absent' "$tmp/spq" && grep -Eq '^ci_passage : phase base : rouge · [0-9]+ s : couverture serveur \(plancher déclaré, mothra/server absent\)$' "$tmp/spq" && [ "$(grep -c '^NPM|' "$tmp/npm.log")" -eq 0 ]; echo $?)"
verifie "ci_passage : la couverture du serveur porte son commentaire Remplace / Retrait et vient après la boucle des suites" "$(grep -qF 'Retrait : permanent, tant que le plancher du serveur existe' "$PASSAGE" && [ "$(grep -n 'npm run test:coverage </dev/null) 2>&1' "$PASSAGE" | head -1 | cut -d: -f1)" -gt "$(grep -n 'for s in \$a_lancer' "$PASSAGE" | head -1 | cut -d: -f1)" ]; echo $?)"

# --- D2, D5 côté ci_local : phases lues dans la sortie, TOTAL de la phase portable, rapport
remise; FAUX_PASSAGE=phases_base lance run
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : phases portable et base vertes : « phases portable,base » dans la dernière ligne, suites comptées sur la phase portable" "$([ $code -eq 0 ] && derniere | grep -Eq "^ci_local : verdict vert \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable,base, 2 suites, 2 suites Mac non lancées\)$"; echo $?)"
verifie "ci_local : rapport : lignes des deux phases, suites propres au Mac non lancées en phase base, mémoire" "$(grep -qxF 'phase portable : verte · 4 s' "$rapport" && grep -qxF 'phase base : verte · 9 s' "$rapport" && grep -qxF 'suites propres au Mac non lancées en phase base : 1 (posture_evals)' "$rapport" && grep -qxF 'mémoire au plus : 900 Mio' "$rapport"; echo $?)"
remise; FAUX_PASSAGE=phases_base_rouge lance run
verifie "ci_local : phase base rouge : code 1, verdict rouge qui nomme la suite et garde la phase portable verte, aucune ligne vert pour l'arbre" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : verdict rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable\) : flow_store$" && ! grep -q "^${ARBRE_MAIN}${TAB}vert" "$CI_LOCAL_VERDICTS"; echo $?)"

# --- D3 : places et file (vrais processus de fond pour les tenants ; moteur de 8 processeurs et 16 Gio = 2 places)
lacher_places
export FAUX_INFO="8 17179869184"
tenir_place 1; tenir_place 2
remise
( cd "$depot" && exec bash "$SCRIPT" run ) > "$tmp/sq" 2>&1 &
q=$!
attendre_ligne "$tmp/sq" 'ci_local : en file (position 1, 2 passage(s) en cours sur 2 places)' 100; vu=$?
set -- $HOLDERS; kill "$1" 2>/dev/null; wait "$1" 2>/dev/null
attendre_fin "$q" 150
verifie "ci_local : troisième passage avec deux places tenues : « en file (position 1, 2 passage(s) en cours sur 2 places) », aucun conteneur pendant l'attente" "$([ "$vu" -eq 0 ]; echo $?)"
verifie "ci_local : une place libérée : le passage attendu la prend (« place k prise, départ »), va au bout (code 0), ne refuse jamais" "$([ $code -eq 0 ] && grep -Eq '^ci_local : place [12] prise, départ$' "$tmp/sq" && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : l'attente en file est au rapport (au moins 1 s) et le ticket a disparu" "$(grep -Eq '^attente en file : [1-9][0-9]* s$' "$rapport" && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
lacher_places
unset FAUX_INFO
# place tenue par un processus mort : reprise sans attendre
mkdir -p "$PMZILLA_LAB_DATA/ci/places/1"; sleep 0 & mort_p=$!; wait "$mort_p"; echo "$mort_p" > "$PMZILLA_LAB_DATA/ci/places/1/pid"
remise; lance_borne run
verifie "ci_local : place au pid mort reprise sans attendre : code 0, aucune ligne de file, un conteneur de suites" "$([ $code -eq 0 ] && ! grep -q 'en file' "$tmp/s" && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
lacher_places
# attente interrompue : le ticket est retiré et aucun conteneur n'est démarré
tenir_place 1
remise
( cd "$depot" && exec bash "$SCRIPT" run ) > "$tmp/sq" 2>&1 &
q=$!
attendre_ligne "$tmp/sq" 'ci_local : en file (position 1, 1 passage(s) en cours sur 1 places)' 100; vu=$?
tickets_avant=$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null | wc -l | tr -d ' ')
kill -TERM "$q" 2>/dev/null
attendre_fin "$q" 50
verifie "ci_local : attente interrompue (TERM) : un ticket pendant l'attente, aucun après, code 143, aucun conteneur ni création de base" "$([ "$vu" -eq 0 ] && [ "$tickets_avant" -eq 1 ] && [ $code -eq 143 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ] && [ ! -d "$PMZILLA_LAB_DATA/ci/verrou-places" ] && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
lacher_places
# jeton vivant du verrou de fin : le ticket du train passe devant (jamais dans une place tenue)
tenir_place 1
remise
( cd "$depot" && exec bash "$SCRIPT" run ) > "$tmp/sqa" 2>&1 &
qa=$!
attendre_ligne "$tmp/sqa" 'ci_local : en file (position 1, 1 passage(s) en cours sur 1 places)' 100; vu_a=$?
commun=$(git -C "$depot" rev-parse --path-format=absolute --git-common-dir)
verrou="$commun/pmzilla-fin-en-cours"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/train-x" > "$verrou/branche"; echo "jeton-train-x" > "$verrou/jeton"
( cd "$depot" && exec env FINISH_LOCK_TOKEN=jeton-train-x bash "$SCRIPT" run ) > "$tmp/sqb" 2>&1 &
qb=$!
attendre_ligne "$tmp/sqb" 'ci_local : en file (position 1, 1 passage(s) en cours sur 1 places)' 100; vu_b=$?
attendre_ligne "$tmp/sqa" 'ci_local : en file (position 2, 1 passage(s) en cours sur 1 places)' 100; vu_a2=$?
verifie "ci_local : le passage qui porte le jeton vivant du verrou passe en tête de file (position 1), l'autre recule (position 2) ; la place tenue n'est pas prise" "$([ "$vu_a" -eq 0 ] && [ "$vu_b" -eq 0 ] && [ "$vu_a2" -eq 0 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
set -- $HOLDERS; kill "$1" 2>/dev/null; wait "$1" 2>/dev/null
attendre_fin "$qb" 150; code_b=$code
attendre_fin "$qa" 150; code_a=$code
verifie "ci_local : les deux passages vont au bout une fois la place libre (codes 0), file vide" "$([ "$code_a" -eq 0 ] && [ "$code_b" -eq 0 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
rm -rf "$verrou"
lacher_places
# D18 point 4 : la place du train est tenue (marquée « train »), le budget en laisse une autre (2 places) : le passage de session attend quand même
export FAUX_INFO="8 17179869184"
tenir_place 1; : > "$PMZILLA_LAB_DATA/ci/places/1/train"
remise
( cd "$depot" && exec bash "$SCRIPT" run ) > "$tmp/sqt" 2>&1 &
qt=$!
attendre_ligne "$tmp/sqt" 'ci_local : en file (position 1, 1 passage(s) en cours sur 2 places)' 100; vu_t=$?
sleep 2
appels_attente=$(n_appels 'docker run')
set -- $HOLDERS; kill "$1" 2>/dev/null; wait "$1" 2>/dev/null
attendre_fin "$qt" 150
verifie "ci_local : place du train tenue avec une place libre au budget : le passage de session reste en file (position 1), aucun conteneur ; place rendue, il part (« place k prise, départ », code 0)" "$([ "$vu_t" -eq 0 ] && [ "$appels_attente" -eq 0 ] && [ $code -eq 0 ] && grep -Eq '^ci_local : place [12] prise, départ$' "$tmp/sqt"; echo $?)"
verifie "ci_local : prendre_place note « train » pour la place du passage de rang 0 et le retrait de ce marqueur suit la place (commentaire Remplace / Retrait présent)" "$(grep -qF 'PRIO_PLACE:-1' "$SCRIPT" && grep -qF 'Retrait : permanent, avec le gel ciblé' "$SCRIPT"; echo $?)"
lacher_places
unset FAUX_INFO
# codes 2 à 7 rendus avant la file, même quand toutes les places sont tenues
tenir_place 1
remise; FAUX_DOCKER_ARRETE=1 lance_borne run
verifie "ci_local : place tenue et Docker arrêté : code 3 tout de suite, aucun ticket" "$([ $code -eq 3 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
remise; lance_borne run inconnue
verifie "ci_local : place tenue et branche inconnue : code 4 tout de suite, aucun ticket" "$([ $code -eq 4 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
remise; lance_borne run --x
verifie "ci_local : place tenue et usage incorrect : code 2 tout de suite" "$([ $code -eq 2 ]; echo $?)"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre-x" > "$verrou/branche"; echo "jeton-autre-x" > "$verrou/jeton"
remise; lance_borne run
verifie "ci_local : place tenue et verrou de fin d'une autre fin : code 7 tout de suite, aucun ticket" "$([ $code -eq 7 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ]; echo $?)"
rm -rf "$verrou"
lacher_places

# --- interruption : conteneur retiré, aucune ligne pour l'arbre (cas déplacé de la suite ci_local, test-strategy-ci-local-overlap D1 ; assertion inchangée)
export CI_LOCAL_VERDICTS="$tmp/verdicts-int"
autre_ligne="$(printf 'b%.0s' $(seq 40))${TAB}vert${TAB}$(printf 'c%.0s' $(seq 64))"
printf '%s\n' "$autre_ligne" > "$CI_LOCAL_VERDICTS"
unset FAUX_INFO
remise; lance run >/dev/null
remise; FAUX_PASSAGE=interrompre lance_relais run
verifie "ci_local : interruption : code 130, conteneur retiré, aucune ligne pour l'arbre testé" "$([ $code -eq 130 ] && grep -q '^docker rm -f pmzilla-ci-' "$FAUX_LOG" && ! grep -q "^${ARBRE_MAIN}${TAB}" "$CI_LOCAL_VERDICTS" && grep -qxF "$autre_ligne" "$CI_LOCAL_VERDICTS"; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
