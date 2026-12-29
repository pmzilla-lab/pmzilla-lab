#!/bin/bash
# Test de tools/ci_local.sh, suite ci_local : usage, passages, verdicts, clé de l'image, verrou de fin, up (change workflow-pruning, design E-D9, R-20261204-16 : découpage de l'ancien test_ci_local.sh à ses trois séparateurs de bande ; aucune assertion changée).
# Fixtures partagées : tests/ci_local/aide_ci_local.sh (faux Docker, faux Colima, dépôts temporaires). Aucune vraie image, aucun conteneur, aucun réseau.
# Lancement à la main : bash tests/ci_local/test_ci_local.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

nouveau_depot
remise; lance --help
verifie "ci_local : --help code 0, nomme run, build, up, les codes et le verdict enregistré, aucun appel à Docker" "$([ $code -eq 0 ] && grep -q 'run \[<branche>\]' "$tmp/s" && grep -q 'build' "$tmp/s" && grep -q 'up' "$tmp/s" && grep -q 'CI_LOCAL_VERDICTS' "$tmp/s" && grep -q 'verdicts' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
for args in "" "lancer" "run a b" "build x" "--bidon" "run --x"; do
  remise; lance $args
  verifie "ci_local : usage « $args » refusé (code 2, phrase de D2), aucun appel à Docker" "$([ $code -eq 2 ] && grep -qxF "ci_local : usage : bash tools/ci_local.sh run [<branche>] | build | up" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done

# --- refus d'entrée (code 4)
remise; ( cd "$tmp" && bash "$SCRIPT" run ) > "$tmp/s" 2>&1; code=$?
verifie "ci_local : hors du dépôt, code 4, phrase, Docker non appelé" "$([ $code -eq 4 ] && grep -qxF "ci_local : hors du dépôt" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance run inconnue
verifie "ci_local : branche inconnue, code 4, phrase" "$([ $code -eq 4 ] && grep -qxF "ci_local : branche inconnue : inconnue" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
echo "nouveau" > "$depot/non-suivi.txt"
remise; lance run
verifie "ci_local : fichier non suivi non ignoré sans branche : arbre non propre, code 4, aucun conteneur" "$([ $code -eq 4 ] && grep -qxF "ci_local : arbre non propre ; rien n'est lancé" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
remise; lance build
verifie "ci_local : build sur un arbre non propre, code 4, aucune construction" "$([ $code -eq 4 ] && grep -qxF "ci_local : arbre non propre ; rien n'est lancé" "$tmp/s" && [ "$(n_appels 'docker build')" -eq 0 ]; echo $?)"
rm -f "$depot/non-suivi.txt"

# --- Docker ne répond pas (code 3)
remise; FAUX_DOCKER_ARRETE=1 lance run
verifie "ci_local : Docker arrêté, code 3, phrase avec colima status, aucun conteneur" "$([ $code -eq 3 ] && grep -qxF "ci_local : Docker ne répond pas ; rien n'est lancé (colima status)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"

# --- image absente (code 5)
remise; lance run
verifie "ci_local : aucune image de la clé, code 5, phrase, aucun conteneur" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : cd $(cd "$depot" && git rev-parse --show-toplevel) && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"

# --- construction (D1 build, D4) : clé en étiquette et dans le tag, contexte = archive de l'arbre de HEAD
remise; lance build
verifie "ci_local : build, code 0, phrase « image construite (<clé courte>) »" "$([ $code -eq 0 ] && grep -Eq "^ci_local : image construite \([0-9a-f]{12}\)$" "$tmp/s"; echo $?)"
verifie "ci_local : build depuis ci/Dockerfile, clé en étiquette et dans le tag, contexte sur l'entrée" "$(grep '^docker build' "$FAUX_LOG" | grep -q -- '--file ci/Dockerfile' && grep '^docker build' "$FAUX_LOG" | grep -Eq -- '--tag pmzilla-ci:[0-9a-f]{64}' && grep '^docker build' "$FAUX_LOG" | grep -Eq -- '--label pmzilla.ci.cle=[0-9a-f]{64}' && tar -tf "$FX/contexte.tar" | grep -qx 'ci/Dockerfile'; echo $?)"
: > "$FX/images"
remise; FAUX_BUILD_ECHEC=1 lance build
verifie "ci_local : construction en échec, code 6, phrase, aucune image enregistrée, aucun conteneur" "$([ $code -eq 6 ] && grep -qxF "ci_local : construction de l'image en échec" "$tmp/s" && [ ! -s "$FX/images" ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"

# --- passage vert (D7) et enregistrement (D7b)
construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts"
printf 'ffffffffffffffffffffffffffffffffffffffff\tvert\t%s\n' "$(printf 'e%.0s' $(seq 64))" > "$CI_LOCAL_VERDICTS"
autre_ligne=$(cat "$CI_LOCAL_VERDICTS")
remise; lance run
verifie "ci_local : passage vert, code 0, dernière ligne « ci_local : verdict vert (arbre » avec image, suites et suites Mac" "$([ $code -eq 0 ] && derniere | grep -Eq "^ci_local : verdict vert \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, 2 suites, 2 suites Mac non lancées\)$"; echo $?)"
verifie "ci_local : ligne TOTAL et ligne des suites Mac redites juste avant le verdict, ligne d'enregistrement juste avant lui" "$(n=$(wc -l < "$tmp/s"); [ "$(sed -n "$((n-3))p" "$tmp/s")" = "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s" ] && sed -n "$((n-2))p" "$tmp/s" | grep -q '^run_all : suites propres au Mac non lancées : 2' && [ "$(sed -n "$((n-1))p" "$tmp/s")" = "ci_local : verdict enregistré pour l'arbre ${ARBRE_MAIN:0:12}" ]; echo $?)"
verifie "ci_local : ligne vert de l'arbre testé avec la clé d'image, autre ligne inchangée" "$(grep -Eq "^${ARBRE_MAIN}${TAB}vert${TAB}[0-9a-f]{64}\$" "$CI_LOCAL_VERDICTS" && grep -qxF "$autre_ligne" "$CI_LOCAL_VERDICTS" && [ "$(wc -l < "$CI_LOCAL_VERDICTS" | tr -d ' ')" -eq 2 ]; echo $?)"
verifie "ci_local : ligne « Tests sautés » du lanceur redite avant la ligne TOTAL, et dans le rapport" "$(n=$(wc -l < "$tmp/s"); [ "$(sed -n "$((n-4))p" "$tmp/s")" = "Tests sautés : 0 (suites Python 0, branches shell 0)" ] && grep -qxF 'Tests sautés : 0 (suites Python 0, branches shell 0)' "$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* | head -1)"; echo $?)"
verifie "ci_local : fichier des verdicts lisible par son propriétaire seul" "$([ "$(droits "$CI_LOCAL_VERDICTS")" = 600 ]; echo $?)"
verifie "ci_local : chaque ligne du fichier = arbre, verdict, clé (ni branche, ni chemin, ni date)" "$(! grep -Evq "^[0-9a-f]{40}${TAB}(vert|rouge)${TAB}[0-9a-f]{64}\$" "$CI_LOCAL_VERDICTS"; echo $?)"

# --- isolement (D6, D11) : arguments enregistrés
remise; PMZILLA_LAB_DB_PASSWORD="$faux_mdp" DBTEST_PORT=55999 FINISH_LOCK_TOKEN=jeton-appelant-x GH_TOKEN=faux-jeton-x \
  PMZILLA_LAB_SENSITIVE_NAMES="$tmp/noms-x" PMZILLA_NOMS="$tmp/noms-y" lance run
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')   # le script intérieur tient sur plusieurs lignes
# Amendement R-20261101-109 (Q206) : une seule option --network par conteneur ; suites = container:<nom>-base, base = none.
cmd_s=$(printf '%s\n' "$ligne_run" | head -1); cree_s=$(grep '^docker create' "$FAUX_LOG"); nom_s0=$(printf '%s' "$cmd_s" | sed -n 's/.*--name \(pmzilla-ci-[0-9a-f]*\) .*/\1/p')
verifie "ci_local : réseau : une seule option --network, container:<nom>-base pour les suites, none pour la base ; --rm, utilisateur non root, nom au hasard, entrée sur stdin" "$([ "$(printf '%s' "$cmd_s" | grep -o -- '--network [^ ]*' | wc -l | tr -d ' ')" -eq 1 ] && [ "$(printf '%s' "$cmd_s" | grep -o -- '--network [^ ]*')" = "--network container:${nom_s0}-base" ] && [ "$(printf '%s' "$cree_s" | grep -o -- '--network [^ ]*' | wc -l | tr -d ' ')" -eq 1 ] && [ "$(printf '%s' "$cree_s" | grep -o -- '--network [^ ]*')" = "--network none" ] && printf '%s' "$ligne_run" | grep -q -- '--rm' && printf '%s' "$ligne_run" | grep -q -- '--user node' && printf '%s' "$ligne_run" | grep -Eq -- '--name pmzilla-ci-[0-9a-f]{8,}' && printf '%s' "$ligne_run" | grep -q -- ' -i '; echo $?)"
verifie "ci_local : aucun montage, volume, périphérique ni socket" "$(! printf '%s' "$ligne_run" | grep -Eq -- '(^| )(-v|--volume|--mount|--device|--privileged)( |=)|docker\.sock|--env-file'; echo $?)"
# Amendement R-20261101-109 (Q206) : quatre vérifications (valeurs de l'appelant, noms dans la ligne run, valeur témoin du mot de passe, contenu du fichier d'environnement).
verifie "ci_local : aucune valeur de l'appelant (base, DBTEST_PORT, jetons, noms sensibles) dans le create ni dans la ligne run" "$(! printf '%s\n%s' "$cree_s" "$cmd_s" | grep -Eq 'mdp-appelant-x|55999|jeton-appelant-x|faux-jeton-x|noms-x|noms-y'; echo $?)"
verifie "ci_local : ligne run : seul PMZILLA_LAB_DB_PASSWORD (sans =) parmi les PMZILLA_LAB_DB_*, et ni DBTEST_PORT, FINISH_LOCK_TOKEN, GH_TOKEN, SENSITIVE ni PMZILLA_NOMS" "$([ "$(printf '%s' "$cmd_s" | grep -o 'PMZILLA_LAB_DB_[A-Z_]*' | sort -u)" = PMZILLA_LAB_DB_PASSWORD ] && ! printf '%s' "$cmd_s" | grep -q 'PMZILLA_LAB_DB_PASSWORD[=]' && ! printf '%s' "$cmd_s" | grep -Eq 'DBTEST_PORT|FINISH_LOCK_TOKEN|GH_TOKEN|SENSITIVE|PMZILLA_NOMS'; echo $?)"
verifie "ci_local : valeur témoin du mot de passe de l'appelant : ni dans les arguments, ni dans le fichier d'environnement de la base, ni dans ce que reçoit le conteneur des suites" "$(! grep -qF "$faux_mdp" "$FAUX_LOG" && ! grep -qF "$faux_mdp" "$FX/envfile" && [ "$(cat "$FX/mdp-suites")" != "$faux_mdp" ] && [ -s "$FX/mdp-suites" ]; echo $?)"
verifie "ci_local : le fichier d'environnement de la base impose scram-sha-256 à initdb (hôte et socket local), sinon initdb écrit trust" "$(grep -qx 'POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 --auth-local=scram-sha-256' "$FX/envfile"; echo $?)"
# Liste fermée étendue de POSTGRES_INITDB_ARGS (scram-sha-256, l.246) : R-20261101-130 (Q271 a).
verifie "ci_local : le fichier d'environnement de la base ne contient que POSTGRES_PASSWORD, POSTGRES_DB, POSTGRES_INITDB_ARGS et PGPORT" "$([ "$(sed 's/=.*//' "$FX/envfile" | sort | paste -sd, -)" = "PGPORT,POSTGRES_DB,POSTGRES_INITDB_ARGS,POSTGRES_PASSWORD" ]; echo $?)"
verifie "ci_local : environnement construit par le script (UV_OFFLINE=1, HOME et TMPDIR du conteneur, durées dans le conteneur), lanceur --portable" "$(printf '%s' "$ligne_run" | grep -q -- '--env UV_OFFLINE=1' && printf '%s' "$ligne_run" | grep -q -- '--env HOME=/home/node' && printf '%s' "$ligne_run" | grep -q -- '--env TMPDIR=/tmp' && printf '%s' "$ligne_run" | grep -q -- '--env RUN_ALL_DURATIONS=/tmp/' && printf '%s' "$ligne_run" | grep -q -- 'tests/run_all.sh --portable' && printf '%s' "$ligne_run" | grep -q 'RUN_ALL_JOBS'; echo $?)"
verifie "ci_local : limites de processeurs et de mémoire" "$(printf '%s' "$ligne_run" | grep -q -- '--cpus ' && printf '%s' "$ligne_run" | grep -q -- '--memory '; echo $?)"
verifie "ci_local : conteneur retiré à la fin" "$(grep -q '^docker rm -f pmzilla-ci-' "$FAUX_LOG"; echo $?)"

# --- entrée propre (D5) : archive d'un commit, fichier ignoré absent, branche nommée
echo "secret local" > "$depot/local.txt"
( cd "$depot" && git checkout -q -b feat/branche-temoin-x && echo "b" > b.txt && git add b.txt && git commit -q -m "b" && git checkout -q main )
ARBRE_B=$(git -C "$depot" rev-parse 'feat/branche-temoin-x^{tree}')
remise; lance run feat/branche-temoin-x
verifie "ci_local : branche nommée : arbre de son sommet testé (archive avec b.txt, verdict pour cet arbre)" "$(tar -tf "$FX/archive.tar" | grep -qx 'b.txt' && derniere | grep -q "arbre ${ARBRE_B:0:12}" && grep -q "^${ARBRE_B}${TAB}vert${TAB}" "$CI_LOCAL_VERDICTS"; echo $?)"
verifie "ci_local : fichier ignoré absent de l'archive envoyée" "$(! tar -tf "$FX/archive.tar" | grep -q 'local.txt'; echo $?)"
verifie "ci_local : ni branche ni chemin dans le fichier des verdicts" "$(! grep -Eq "branche-temoin|$tmp|/" "$CI_LOCAL_VERDICTS"; echo $?)"
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : rapport écrit dans le dossier ci du dossier de données, arbre, clé, date, ligne TOTAL, liste Mac, code" "$([ -n "$rapport" ] && grep -q "$ARBRE_B" "$rapport" && grep -Eq '[0-9a-f]{64}' "$rapport" && grep -Eq '[0-9]{4}-[0-9]{2}-[0-9]{2}' "$rapport" && grep -qF "TOTAL : 5 tests dans 2 suites" "$rapport" && grep -q 'finish_branch:shell hooks:shell' "$rapport" && grep -q 'code : 0' "$rapport"; echo $?)"
verifie "ci_local : rapport sans chemin ni nom de branche, lisible par son propriétaire seul" "$([ -n "$rapport" ] && ! grep -Eq "branche-temoin|$tmp|$depot|/home/" "$rapport" && [ "$(droits "$rapport")" = 600 ]; echo $?)"
rm -f "$depot/local.txt"

# --- passage rouge : remplace la ligne vert de l'arbre
remise; FAUX_PASSAGE=rouge lance run
verifie "ci_local : passage rouge, code 1, dernière ligne « verdict rouge (arbre … ) : beta »" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : verdict rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}\) : beta$"; echo $?)"
verifie "ci_local : ligne rouge pour l'arbre, plus de ligne vert pour lui, autres lignes gardées" "$(grep -q "^${ARBRE_MAIN}${TAB}rouge${TAB}" "$CI_LOCAL_VERDICTS" && ! grep -q "^${ARBRE_MAIN}${TAB}vert" "$CI_LOCAL_VERDICTS" && grep -qxF "$autre_ligne" "$CI_LOCAL_VERDICTS" && grep -q "^${ARBRE_B}${TAB}vert" "$CI_LOCAL_VERDICTS"; echo $?)"
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : rapport du passage rouge sans la trace de la suite (chemin du conteneur)" "$(grep -q 'code : 1' "$rapport" && ! grep -q '/home/node' "$rapport"; echo $?)"
# R-20261101-128 : la sortie complète du passage, à côté du rapport (même nom, suffixe -sortie.txt)
sortie_pleine="${rapport%.txt}-sortie.txt"
verifie "ci_local : sortie complète : fichier à côté du rapport (même nom, suffixe -sortie.txt), droits 600, et le rapport en donne le nom" "$([ -f "$sortie_pleine" ] && [ "$(droits "$sortie_pleine")" = 600 ] && grep -qxF "sortie complète : $(basename "$sortie_pleine") (même dossier que ce rapport)" "$rapport"; echo $?)"
verifie "ci_local : sortie complète : contient le détail de l'échec du faux passage (trace de la suite en échec, chemin du conteneur compris)" "$(grep -qF 'ÉCHEC (code 1) : /home/node/arbre/tests/beta trace' "$sortie_pleine" && grep -q '^TOTAL : ' "$sortie_pleine"; echo $?)"
verifie "ci_local : sortie complète : aucune valeur témoin de secret (mot de passe de l'appelant, et mot de passe de base reçu par les suites)" "$(mdp_base_recu=$(cat "$FX/mdp-suites"); [ -n "$faux_mdp" ] && [ -n "$mdp_base_recu" ] && ! grep -qF "$faux_mdp" "$sortie_pleine" && ! grep -qF "$mdp_base_recu" "$sortie_pleine"; echo $?)"

# --- passage sans verdict du lanceur : ligne de l'arbre retirée, rien d'écrit
remise; FAUX_PASSAGE=sans_verdict lance run
verifie "ci_local : conteneur sans verdict du lanceur : code 1, verdict rouge dit, aucune ligne pour l'arbre" "$([ $code -eq 1 ] && derniere | grep -q '^ci_local : verdict rouge (arbre' && ! grep -q "^${ARBRE_MAIN}${TAB}" "$CI_LOCAL_VERDICTS" && grep -qxF "$autre_ligne" "$CI_LOCAL_VERDICTS"; echo $?)"

# --- codes 2 à 7 : la ligne de l'arbre n'est ni retirée ni écrite
lance run >/dev/null
avant=$(cat "$CI_LOCAL_VERDICTS")
remise; FAUX_DOCKER_ARRETE=1 lance run
verifie "ci_local : après le code 3, fichier des verdicts inchangé" "$([ $code -eq 3 ] && [ "$(cat "$CI_LOCAL_VERDICTS")" = "$avant" ]; echo $?)"
remise; lance run inconnue
verifie "ci_local : après le code 4, fichier des verdicts inchangé" "$([ $code -eq 4 ] && [ "$(cat "$CI_LOCAL_VERDICTS")" = "$avant" ]; echo $?)"

# --- retrait de la ligne de départ : seule ligne du fichier (grep -v sans sortie), puis retrait raté, puis verrou des écritures concurrentes
printf '%s\tvert\t%s\n' "$ARBRE_MAIN" "$(printf 'e%.0s' $(seq 64))" > "$tmp/seul"
remise; CI_LOCAL_VERDICTS="$tmp/seul" FAUX_PASSAGE=sans_verdict lance run
verifie "ci_local : la seule ligne du fichier est celle de l'arbre : elle est retirée au départ, sans message de retrait manqué" "$([ ! -s "$tmp/seul" ] && ! grep -q 'non retiré' "$tmp/s"; echo $?)"
mkdir -p "$tmp/ro2"; printf '%s\tvert\t%s\n' "$ARBRE_MAIN" "$(printf 'e%.0s' $(seq 64))" > "$tmp/ro2/verdicts"; chmod 500 "$tmp/ro2"
remise; CI_LOCAL_VERDICTS="$tmp/ro2/verdicts" FAUX_PASSAGE=rouge lance run
verifie "ci_local : retrait de la ligne de départ raté : dit tout de suite, puis « verdict non enregistré (écriture impossible) », code du lanceur" "$([ $code -eq 1 ] && grep -qxF 'ci_local : verdict précédent de cet arbre non retiré (écriture impossible)' "$tmp/s" && grep -qxF 'ci_local : verdict non enregistré (écriture impossible)' "$tmp/s"; echo $?)"
chmod 700 "$tmp/ro2"
mkdir -p "$tmp/vd"; printf '%s\tvert\t%s\n' "ffffffffffffffffffffffffffffffffffffffff" "$(printf 'e%.0s' $(seq 64))" > "$tmp/vd/verdicts"
mkdir "$tmp/vd/verdicts.lock"; touch -t 200001010000 "$tmp/vd/verdicts.lock"
remise; CI_LOCAL_VERDICTS="$tmp/vd/verdicts" lance run
verifie "ci_local : verrou des écritures vieux de plus d'une minute : repris, verdict enregistré, verrou retiré" "$([ $code -eq 0 ] && grep -q "^${ARBRE_MAIN}${TAB}vert" "$tmp/vd/verdicts" && [ ! -e "$tmp/vd/verdicts.lock" ]; echo $?)"
mkdir "$tmp/vd/verdicts.lock"
remise; CI_LOCAL_VERDICTS="$tmp/vd/verdicts" lance run
verifie "ci_local : verrou des écritures tenu par un autre passage : verdict non enregistré (écriture impossible), code inchangé, verrou de l'autre laissé" "$([ $code -eq 0 ] && grep -qxF 'ci_local : verdict non enregistré (écriture impossible)' "$tmp/s" && [ -d "$tmp/vd/verdicts.lock" ]; echo $?)"
rmdir "$tmp/vd/verdicts.lock"
remise; CI_LOCAL_VERDICTS="$tmp/vd/verdicts" lance run
verifie "ci_local : sans verrou, deux passages de suite : un seul verrou à la fois, aucun verrou ne reste, une seule ligne par arbre" "$([ ! -e "$tmp/vd/verdicts.lock" ] && [ "$(grep -c "^${ARBRE_MAIN}${TAB}" "$tmp/vd/verdicts")" -eq 1 ]; echo $?)"

# --- fichier des verdicts impossible à écrire : dit en une ligne, code inchangé
mkdir -p "$tmp/ro"; chmod 500 "$tmp/ro"
remise; CI_LOCAL_VERDICTS="$tmp/ro/verdicts" lance run
verifie "ci_local : verdict non écrit (écriture impossible) dit juste avant le verdict, code 0" "$([ $code -eq 0 ] && n=$(wc -l < "$tmp/s") && [ "$(sed -n "$((n-1))p" "$tmp/s")" = "ci_local : verdict non enregistré (écriture impossible)" ] && derniere | grep -q '^ci_local : verdict vert'; echo $?)"
chmod 700 "$tmp/ro"

# --- faux Docker sans CI_LOCAL_VERDICTS : rien lu ni écrit
unset CI_LOCAL_VERDICTS
remise; lance run
verifie "ci_local : CI_LOCAL_DOCKER sans CI_LOCAL_VERDICTS : code 0, aucun fichier des verdicts créé ni lu" "$([ $code -eq 0 ] && [ ! -e "$PMZILLA_LAB_DATA/ci/verdicts" ] && ! grep -q 'verdict enregistré\|verdict non enregistré' "$tmp/s"; echo $?)"
export CI_LOCAL_VERDICTS="$tmp/verdicts"

# --- rapport impossible : dit en une ligne, code du lanceur
remise; FAUX_PASSAGE=rouge PMZILLA_LAB_DATA="$tmp/absent-x" lance run
verifie "ci_local : dossier de données introuvable : rapport non écrit dit, code du lanceur (1)" "$([ $code -eq 1 ] && grep -q '^ci_local : rapport non écrit (' "$tmp/s"; echo $?)"
mkdir -p "$tmp/donnees-ro"; chmod 500 "$tmp/donnees-ro"
remise; PMZILLA_LAB_DATA="$tmp/donnees-ro" lance run
verifie "ci_local : dossier de données non inscriptible : rapport non écrit (écriture impossible), code 0" "$([ $code -eq 0 ] && grep -qxF 'ci_local : rapport non écrit (écriture impossible)' "$tmp/s"; echo $?)"
chmod 700 "$tmp/donnees-ro"

# --- clé d'image (D4) : changement de ci/Dockerfile ou des dépendances du lanceur => 5
lance run >/dev/null; avant_cle=$(cat "$CI_LOCAL_VERDICTS")
echo "RUN true" >> "$depot/ci/Dockerfile"; commit_depot "dockerfile"
remise; lance run
verifie "ci_local : ci/Dockerfile changé depuis la construction : code 5, phrase de l'image, aucun conteneur" "$([ $code -eq 5 ] && grep -qxF "ci_local : image absente ou périmée pour cet arbre (lancer : cd $(cd "$depot" && git rev-parse --show-toplevel) && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
verifie "ci_local : après le code 5, fichier des verdicts inchangé (ni retrait ni écriture)" "$([ "$(cat "$CI_LOCAL_VERDICTS")" = "$avant_cle" ]; echo $?)"
construire_image
printf '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml --with lxml}"\n' > "$depot/tests/run_all.sh"; commit_depot "deps"
remise; lance run
verifie "ci_local : dépendances du lanceur changées : code 5" "$([ $code -eq 5 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
construire_image
echo "3.13" > "$depot/.python-version"; commit_depot "python"
remise; lance run
verifie "ci_local : .python-version changé : code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
# en-têtes PEP 723 (tools, tests, .claude/skills) : un changement de dépendance d'un en-tête change la clé (5), un changement hors de l'en-tête ne la change pas
mkdir -p "$depot/tools" "$depot/.claude/skills/x"
printf '# /// script\n# dependencies = ["requests"]\n# ///\nprint(1)\n' > "$depot/tools/outil_x.py"
printf '# /// script\n# dependencies = ["pyyaml"]\n# ///\nprint(2)\n' > "$depot/.claude/skills/x/aide_x.py"
printf 'print(3)\n' > "$depot/tools/sans_entete.py"
commit_depot "entetes"
remise; lance run
verifie "ci_local : scripts à en-tête PEP 723 ajoutés : la clé change, code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
printf '# /// script\n# dependencies = ["requests"]\n# ///\nprint(99)\n' > "$depot/tools/outil_x.py"; printf 'print(4)\n' > "$depot/tools/sans_entete.py"; commit_depot "corps"
remise; lance run
verifie "ci_local : corps d'un script et script sans en-tête changés : la clé ne change pas (code 0)" "$([ $code -eq 0 ]; echo $?)"
printf '# /// script\n# dependencies = ["requests", "feedparser"]\n# ///\nprint(99)\n' > "$depot/tools/outil_x.py"; commit_depot "dep"
remise; lance run
verifie "ci_local : dépendance d'un en-tête de tools changée : code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
printf '# /// script\n# dependencies = ["pyyaml", "numpy"]\n# ///\nprint(2)\n' > "$depot/.claude/skills/x/aide_x.py"; commit_depot "dep skills"
remise; lance run
verifie "ci_local : dépendance d'un en-tête de .claude/skills changée : code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
# verrous uv tools/*.py.lock (#718) : un verrou ajouté ou changé change la clé (5) ; un fichier hors de cette liste ne la change pas ; l'ordre de lecture est trié
printf 'version = 1\n[[package]]\nname = "soupsieve"\nversion = "2.8"\n' > "$depot/tools/outil_x.py.lock"
commit_depot "verrou ajoute"
remise; lance run
verifie "ci_local (#718) : verrou tools/<script>.py.lock ajouté : la clé change, code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
printf 'version = 1\n[[package]]\nname = "soupsieve"\nversion = "2.9"\n' > "$depot/tools/outil_x.py.lock"
commit_depot "verrou change"
remise; lance run
verifie "ci_local (#718) : contenu d'un verrou tools/<script>.py.lock changé : la clé change, code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
mkdir -p "$depot/tools/sous" "$depot/docs"
printf 'x\n' > "$depot/tools/autre.lock"; printf 'x\n' > "$depot/tools/outil_x.py.lock.bak"; printf 'x\n' > "$depot/tools/sous/y.py.lock"; printf 'x\n' > "$depot/docs/z.py.lock"
commit_depot "hors liste"
remise; lance run
verifie "ci_local (#718) : fichiers hors de tools/*.py.lock (autre.lock, .lock.bak, sous-dossier, docs) : la clé ne change pas, code 0" "$([ $code -eq 0 ]; echo $?)"
printf 'a1\n' > "$depot/tools/a_outil.py.lock"; printf 'b1\n' > "$depot/tools/b_outil.py.lock"; commit_depot "deux verrous"
remise; lance run
construire_image
remise; lance run
verifie "ci_local (#718) : deux verrous inchangés relus : la clé est stable, code 0 (liste triée)" "$([ $code -eq 0 ]; echo $?)"
printf 'b1\n' > "$depot/tools/a_outil.py.lock"; printf 'a1\n' > "$depot/tools/b_outil.py.lock"; commit_depot "contenus permutes"
remise; lance run
verifie "ci_local (#718) : contenus de deux verrous permutés : la clé change, code 5 (chaque verrou est lié à son nom)" "$([ $code -eq 5 ]; echo $?)"
construire_image

# --- verrou npm déclaré (D10) : clé de base inchangée, verrou absent de l'image => 5 avec la phrase npm
mkdir -p "$depot/mothra"; echo '{"lockfileVersion": 3}' > "$depot/mothra/package-lock.json"
printf 'SUITES_NPM=(mothra:mothra)\n' >> "$depot/tests/run_all.sh"; commit_depot "npm"
remise; lance run
verifie "ci_local : verrou npm déclaré différent de l'image : code 5, phrase npm, aucun conteneur" "$([ $code -eq 5 ] && grep -qxF "ci_local : dépendances npm de l'image différentes du verrou (lancer : cd $(cd "$depot" && git rev-parse --show-toplevel) && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
# R-20261101-120 (Q237) : HEAD détaché (train) : commande sur le worktree principal, puis la ligne fixe préfixée « ci_local : » (forme npm).
git -C "$depot" checkout -q --detach
remise; lance run
verifie "ci_local (R-120, Q237) : HEAD détaché, phrase npm : commande sur le worktree principal, puis la ligne fixe" "$([ $code -eq 5 ] && [ "$(sed -n 1p "$tmp/s")" = "ci_local : dépendances npm de l'image différentes du verrou (lancer : cd $(cd "$depot" && git rev-parse --show-toplevel) && bash tools/ci_local.sh up)" ] && [ "$(sed -n 2p "$tmp/s")" = "ci_local : si une branche du train change la clé (ci/Dockerfile, verrou npm, bloc # /// script, engines.npm), construire l'image depuis le worktree de cette branche" ] && [ "$(wc -l < "$tmp/s" | tr -d ' ')" -eq 2 ]; echo $?)"
git -C "$depot" checkout -q main
remise; lance build
verifie "ci_local : build avec un verrou npm déclaré : plus de refus (la couche npm existe), construction lancée sur le faux Docker (code 0)" "$([ $code -eq 0 ] && [ "$(n_appels 'docker build')" -eq 1 ] && ! grep -q 'pas encore de couche npm' "$tmp/s"; echo $?)"
remise; lance run
verifie "ci_local : image construite pour le verrou npm déclaré : le passage a lieu (code 0)" "$([ $code -eq 0 ]; echo $?)"
printf '26.12.1\n' > "$depot/mothra/.node-version"; commit_depot "node-version"
remise; lance run
verifie "ci_local : .node-version de la suite npm ajouté : la clé change, code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
printf '# registre\n' > "$depot/mothra/.npmrc"; commit_depot "npmrc"
remise; lance run
verifie "ci_local : .npmrc de la suite npm ajouté : la clé change, code 5" "$([ $code -eq 5 ]; echo $?)"
construire_image
printf '{\n  "engines": {\n    "node": "26.12.1",\n    "npm": "12.2.1"\n  }\n}\n' > "$depot/mothra/package.json"; commit_depot "engines npm"
remise; lance run
verifie "ci_local : engines.npm de mothra/package.json ajouté : la clé change, code 5 (R-20261101-112)" "$([ $code -eq 5 ]; echo $?)"
construire_image
remise; lance run
verifie "ci_local : image construite pour engines.npm 12.2.1 : le passage a lieu (code 0)" "$([ $code -eq 0 ]; echo $?)"
printf '{\n  "engines": {\n    "node": "26.12.1",\n    "npm": "12.3.0"\n  }\n}\n' > "$depot/mothra/package.json"; commit_depot "engines npm change"
remise; lance run
# Valeur attendue alignée sur la phrase du code 5 de R-20261101-116 (Q222) et -118 (Q229), comme les trois de R-20261101-117 (l.367) :
# test venu de main au rebase (fix/ci-image-npm), même intention, aussi strict.
verifie "ci_local : engines.npm changé avec une image construite pour l'ancienne clé : code 5, phrase npm, aucun conteneur (R-20261101-112)" "$([ $code -eq 5 ] && grep -qxF "ci_local : dépendances npm de l'image différentes du verrou (lancer : cd $(cd "$depot" && git rev-parse --show-toplevel) && bash tools/ci_local.sh up)" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
( cd "$depot" && git rm -q -r mothra && printf '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml --with lxml}"\n' > tests/run_all.sh && git add -A && git commit -q -m "sans npm" )
remise; lance run
verifie "ci_local : sans verrou npm déclaré, aucun verrou vérifié (l'image de la clé suffit)" "$([ $code -eq 0 ]; echo $?)"

# --- verrou de fin (code 7)
commun=$(git -C "$depot" rev-parse --path-format=absolute --git-common-dir)
verrou="$commun/pmzilla-fin-en-cours"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre" > "$verrou/branche"; echo "jeton-verrou-x" > "$verrou/jeton"
lance run >/dev/null; avant_verrou=$(cat "$CI_LOCAL_VERDICTS")
for sous in run build up; do
  remise; lance $sous
  verifie "ci_local : $sous refusé sous le verrou d'une autre fin (code 7, phrase), Docker et Colima non appelés" "$([ $code -eq 7 ] && grep -qxF "ci_local : fin de branche en cours (feat/autre), lancement refusé" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
remise; FINISH_LOCK_TOKEN=autre-jeton lance run
verifie "ci_local : jeton différent : code 7" "$([ $code -eq 7 ]; echo $?)"
verifie "ci_local : après le code 7, fichier des verdicts inchangé" "$([ "$(cat "$CI_LOCAL_VERDICTS")" = "$avant_verrou" ]; echo $?)"
remise; FINISH_LOCK_TOKEN=jeton-verrou-x lance run
verifie "ci_local : jeton de la fin : le passage a lieu comme sans verrou" "$([ $code -eq 0 ] && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
verifie "ci_local : le verrou n'est ni retiré ni modifié" "$([ -d "$verrou" ] && [ "$(cat "$verrou/jeton")" = jeton-verrou-x ] && [ "$(cat "$verrou/pid")" = "$$" ]; echo $?)"
sleep 0 & mort=$!; wait "$mort"
echo "$mort" > "$verrou/pid"
remise; lance run
verifie "ci_local : verrou périmé dit et ignoré, le passage a lieu, verrou laissé en place" "$([ $code -eq 0 ] && grep -qxF "ci_local : verrou de fin périmé, ignoré" "$tmp/s" && [ -d "$verrou" ]; echo $?)"
rm -rf "$verrou"
# gel ciblé (autonomous-trains-merge, D18 points 3 et 4, tâche 6.4) : `run` suit la liste du verrou (règle unique de tools/finish_lock.py) ; build et up gardent le gel général
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre" > "$verrou/branche"; echo "jeton-verrou-x" > "$verrou/jeton"
printf 'B feat/autre\nW %s\nfin\n' "$tmp/ailleurs" > "$verrou/gel"
remise; lance run
verifie "ci_local : run, verrou d'une autre fin dont la liste ne nomme pas ce worktree : plus de code 7, le passage a lieu" "$([ $code -eq 0 ] && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
printf 'B feat/autre\nW %s\nfin\n' "$depot" > "$verrou/gel"
remise; lance run
verifie "ci_local : run dans un worktree nommé par la liste du verrou : code 7, phrase, Docker non appelé" "$([ $code -eq 7 ] && grep -qxF "ci_local : fin de branche en cours (feat/autre), lancement refusé" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
rm -f "$verrou/gel"
remise; lance run
verifie "ci_local : run sous un verrou sans liste lisible : code 7 (échec fermé)" "$([ $code -eq 7 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
printf 'B feat/autre\nW %s\nfin\n' "$tmp/ailleurs" > "$verrou/gel"
for sous in build up; do
  remise; lance $sous
  verifie "ci_local : $sous garde le gel général : code 7 même hors de la liste" "$([ $code -eq 7 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
rm -rf "$verrou"

# --- up (D9)
nouveau_depot
: > "$FX/images"   # aucune image : le nouveau dépôt a la même clé que le premier
remise; lance up
verifie "ci_local : up sans image : Colima déjà là (aucun démarrage), construction puis passage, code 0" "$([ $code -eq 0 ] && [ "$(n_appels 'colima start')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 1 ] && [ "$(n_appels 'docker run')" -eq 1 ] && [ "$(grep -n '^docker build' "$FAUX_LOG" | cut -d: -f1)" -lt "$(grep -n '^docker run' "$FAUX_LOG" | cut -d: -f1)" ]; echo $?)"
verifie "ci_local : up enregistre le verdict de l'arbre du sommet de main" "$(grep -q "^${ARBRE_MAIN}${TAB}vert${TAB}" "$CI_LOCAL_VERDICTS"; echo $?)"
remise; lance up
verifie "ci_local : up avec image de la clé et Colima qui répond : ni démarrage, ni construction, un seul conteneur" "$([ $code -eq 0 ] && [ "$(n_appels 'colima start')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 0 ] && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
remise; FAUX_COLIMA_ARRETE=1 lance up
# R-20261118-12 (réécriture de ce cas, R-20261112-42 : application littérale d'une décision de l'auteur ; R-20261118-05 (1) et (5)) : `colima start` SANS option, le profil existant
# est repris tel quel ; l'ancienne assertion attendait `colima start --cpu 8 --memory 16`.
verifie "ci_local : up avec Colima qui ne répond pas : colima start sans option (profil existant repris tel quel), une ligne le dit" "$([ "$(n_appels '^colima start$')" -eq 1 ] && [ "$(n_appels '^colima start ')" -eq 0 ] && grep -q "^ci_local : Colima ne répond pas" "$tmp/s"; echo $?)"
remise; FAUX_PASSAGE=rouge lance up
verifie "ci_local : up rend le code du passage (1 si rouge)" "$([ $code -eq 1 ] && derniere | grep -q '^ci_local : verdict rouge'; echo $?)"
( cd "$depot" && git checkout -q -b feat/up-x && echo "c" > c.txt && git add c.txt && git commit -q -m c )
remise; lance up feat/up-x
verifie "ci_local : up <branche> : passage sur le sommet de cette branche" "$([ $code -eq 0 ] && grep -q '^docker run' "$FAUX_LOG" && tar -tf "$FX/archive.tar" | grep -qx 'c.txt'; echo $?)"
remise; FAUX_DOCKER_ARRETE=1 lance up
verifie "ci_local : up avec Docker qui ne répond pas : code 3, aucun conteneur" "$([ $code -eq 3 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
verifie "ci_local : up ne supprime jamais d'instance, de volume ni d'image" "$(! grep -Eq '^colima (delete|stop)|^docker (volume|rmi|image rm|system)' "$FAUX_LOG"; echo $?)"

# --- up et le profil Colima (tâche 1.2 de session-gestures-transfer ; R-20261118-12, R-20261118-03 (5), R-20261118-05 (1) et (5)) : aucun profil, aucun démarrage.
# Code dédié 9 (le prochain code libre de ce script, déclaré dans son en-tête) ; `colima start` nu en créerait un par défaut, ce que seul l'auteur fait (8 processeurs, 16 Go, R-20261103-25).
PHRASE_SANS_PROFIL="ci_local : aucun profil Colima ; recréer le profil (8 processeurs, 16 Go, R-20261103-25) est un geste de l'auteur, jamais de la session ; rien n'est lancé"
remise; FAUX_COLIMA_ARRETE=1 CI_LOCAL_COLIMA_PROFIL="$tmp/absent.yaml" lance up
verifie "ci_local : up avec Colima arrêté et aucun profil : code 9, la phrase exacte, aucun colima start, aucune construction, aucun conteneur" "$([ $code -eq 9 ] && grep -qxF "$PHRASE_SANS_PROFIL" "$tmp/s" && [ "$(n_appels '^colima start')" -eq 0 ] && [ "$(n_appels '^docker build')" -eq 0 ] && [ "$(n_appels '^docker run')" -eq 0 ]; echo $?)"
remise; CI_LOCAL_COLIMA_PROFIL="$tmp/absent.yaml" lance up
verifie "ci_local : up avec Colima qui répond et aucun profil lisible : pas de refus 9, aucun colima start" "$([ $code -ne 9 ] && [ "$(n_appels '^colima start')" -eq 0 ] && ! grep -qF "aucun profil Colima" "$tmp/s"; echo $?)"
# `up --colima-seulement` : le seul démarrage de Colima, appelé par l'enveloppe gestes.sh (une seule mise en œuvre de R-20261118-12) ; ni construction, ni conteneur, ni `colima status`
# (l'appelant l'a lu).
remise; FAUX_COLIMA_ARRETE=1 lance up --colima-seulement
verifie "ci_local : up --colima-seulement avec un profil : colima start nu, code 0, aucun appel à Docker, aucun colima status" "$([ $code -eq 0 ] && [ "$(n_appels '^colima start$')" -eq 1 ] && [ "$(n_appels '^colima start ')" -eq 0 ] && [ "$(n_appels '^docker')" -eq 0 ] && [ "$(n_appels '^colima status')" -eq 0 ]; echo $?)"
remise; CI_LOCAL_COLIMA_PROFIL="$tmp/absent.yaml" lance up --colima-seulement
verifie "ci_local : up --colima-seulement sans profil : code 9, la phrase exacte, rien de lancé" "$([ $code -eq 9 ] && grep -qxF "$PHRASE_SANS_PROFIL" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
for args in "up --colima-seulement main" "up main --colima-seulement" "up --colima" "build --colima-seulement" "run --colima-seulement" "places --colima-seulement"; do
  remise; lance $args
  verifie "ci_local : « $args » refusé (code 2, phrase de D2), rien de lancé" "$([ $code -eq 2 ] && grep -qxF "ci_local : usage : bash tools/ci_local.sh run [<branche>] | build | up" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
# La détection par défaut : le fichier colima.yaml du profil « default », sous le dossier personnel ou sous la configuration XDG ; rien d'autre ne compte (lire un fichier ne lance pas Colima).
mkdir -p "$tmp/maison-p/.colima/default" "$tmp/maison-x/.config/colima/default" "$tmp/maison-v"
: > "$tmp/maison-p/.colima/default/colima.yaml"; : > "$tmp/maison-x/.config/colima/default/colima.yaml"
remise; FAUX_COLIMA_ARRETE=1 HOME="$tmp/maison-p" XDG_CONFIG_HOME= CI_LOCAL_COLIMA_PROFIL= lance up --colima-seulement
verifie "ci_local : profil par défaut trouvé sous <maison>/.colima/default : colima start nu, code 0" "$([ $code -eq 0 ] && [ "$(n_appels '^colima start$')" -eq 1 ]; echo $?)"
remise; FAUX_COLIMA_ARRETE=1 HOME="$tmp/maison-x" XDG_CONFIG_HOME= CI_LOCAL_COLIMA_PROFIL= lance up --colima-seulement
verifie "ci_local : profil par défaut trouvé sous <maison>/.config/colima/default : colima start nu, code 0" "$([ $code -eq 0 ] && [ "$(n_appels '^colima start$')" -eq 1 ]; echo $?)"
remise; HOME="$tmp/maison-v" XDG_CONFIG_HOME= CI_LOCAL_COLIMA_PROFIL= lance up --colima-seulement
verifie "ci_local : aucun fichier de profil sous la maison : code 9, rien de lancé" "$([ $code -eq 9 ] && grep -qxF "$PHRASE_SANS_PROFIL" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
# (les options de docker run, --cpus, --cpuset-cpus et --memory, ne comptent pas : seules les lignes qui lancent ou citent `colima start` sont lues)
verifie "ci_local : aucune option de configuration de Colima dans le code (R-20261118-12) : ni --cpu, --memory, --disk, --runtime, --vm-type ni --profile après colima start" "$(! grep -Eq '^[^#]*(COLIMA"? +start|colima start)[^#]* --(cpu|memory|disk|runtime|vm-type|profile)([^a-z-]|$)' "$SCRIPT"; echo $?)"
verifie "ci_local : un seul appel de colima start dans le code, sans argument" "$([ "$(grep -Ec '^[^#]*"\$COLIMA" start' "$SCRIPT")" -eq 1 ] && grep -Eq '^[^#]*"\$COLIMA" start( \|\||;|$)' "$SCRIPT"; echo $?)"

# --- 61 levé pour `up` seulement depuis la copie figée (tâche 1.2a ; R-20261118-07 G1, R-20261118-03 (1)) : le chemin résolu du script est sous <dossier personnel de la base
# des comptes>/.pmzilla-lab/outils-figes, jamais HOME, une variable ni un argument. Le dossier personnel vient d'UN seul appel de la base des comptes (perl, chemin absolu) ; la
# copie d'essai remplace ce seul appel par une maison simulée, comme le fait tests/run_all (le dossier réel des outils figés n'est jamais touché).
APPEL_COMPTES="/usr/bin/perl -e 'print((getpwuid(\$<))[7])'"
verifie "ci_local : un seul appel de la base des comptes (perl, chemin absolu), sur une ligne de code" "$([ "$(grep -cF "$APPEL_COMPTES" "$SCRIPT")" -eq 1 ] && [ "$(grep -c 'getpwuid' "$SCRIPT")" -eq 1 ] && grep -F "$APPEL_COMPTES" "$SCRIPT" | grep -qv '^[[:space:]]*#'; echo $?)"
verifie "ci_local : la reconnaissance de la copie figée ne lit ni HOME, ni une variable, ni un argument (aucune ligne de code qui nomme outils-figes ne lit HOME)" "$(! grep -E '^[^#]*outils-figes' "$SCRIPT" | grep -q 'HOME'; echo $?)"
copie_avec_maison() { # <dossier tools de destination> <maison simulée> : copie de tools/ci_local.sh dont l'appel de la base des comptes rend la maison simulée, avec ses voisins sourcés
  local texte
  mkdir -p "$1"; cp "$racine/tools/finish_lock.sh" "$racine/tools/lab_paths.sh" "$1/"
  texte=$(cat "$SCRIPT"); texte=${texte//"$APPEL_COMPTES"/"printf '%s' '$2'"}
  printf '%s\n' "$texte" > "$1/ci_local.sh"
}
lance_de() { ( cd "$depot" && bash "$@" ) > "$tmp/s" 2>&1; code=$?; }   # un autre exemplaire du script, dans le dépôt courant
MF="$tmp/maison-f"; FIGE_TOOLS="$MF/.pmzilla-lab/outils-figes/copie/tools"
copie_avec_maison "$FIGE_TOOLS" "$MF"
verifie "ci_local : la copie d'essai a bien reçu la maison simulée (l'appel de la base des comptes remplacé)" "$(grep -qF "printf '%s' '$MF'" "$FIGE_TOOLS/ci_local.sh" && ! grep -q 'getpwuid' "$FIGE_TOOLS/ci_local.sh"; echo $?)"
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de "$FIGE_TOOLS/ci_local.sh" up
verifie "ci_local : up depuis la copie figée, en session : pas de 61 (la suite : Docker arrêté, code 3)" "$([ $code -eq 3 ] && ! grep -q 'lancement refusé : session' "$tmp/s"; echo $?)"
# Levées du point 10 (R-20261130-31, D1) : build suit up, le 61 est levé depuis la copie figée (assertion modifiée, déclarée : avant, « build depuis la copie figée, en session : 61, rien de lancé »)
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de "$FIGE_TOOLS/ci_local.sh" build
verifie "ci_local : build depuis la copie figée, en session : pas de 61 (la suite : refus propre à la construction, aucune construction lancée)" "$([ $code -ne 61 ] && ! grep -q 'lancement refusé : session' "$tmp/s" && [ "$(n_appels 'docker build')" -eq 0 ]; echo $?)"
mkdir -p "$tmp/ailleurs-f"; copie_avec_maison "$tmp/ailleurs-f/tools" "$MF"
remise; CLAUDECODE=1 lance_de "$tmp/ailleurs-f/tools/ci_local.sh" up
verifie "ci_local : up depuis une copie ailleurs (même maison simulée), en session : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; CLAUDECODE=1 lance_de "$tmp/ailleurs-f/tools/ci_local.sh" build
verifie "ci_local : build depuis une copie ailleurs (même maison simulée), en session : 61, rien de lancé (levées du point 10 : build suit up)" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
ln -s "$tmp/ailleurs-f/tools/ci_local.sh" "$MF/.pmzilla-lab/outils-figes/ci_local-lien.sh"
remise; CLAUDECODE=1 lance_de "$MF/.pmzilla-lab/outils-figes/ci_local-lien.sh" up
verifie "ci_local : up par un lien posé dans le dossier des outils figés et qui mène ailleurs : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
ln -s "$tmp/ailleurs-f" "$MF/.pmzilla-lab/outils-figes/copie-lien"
remise; CLAUDECODE=1 lance_de "$MF/.pmzilla-lab/outils-figes/copie-lien/tools/ci_local.sh" up
verifie "ci_local : up par un dossier-lien posé dans le dossier des outils figés et qui mène ailleurs : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
mkdir -p "$MF/.pmzilla-lab/outils-figes-autre/copie"; copie_avec_maison "$MF/.pmzilla-lab/outils-figes-autre/copie/tools" "$MF"
remise; CLAUDECODE=1 lance_de "$MF/.pmzilla-lab/outils-figes-autre/copie/tools/ci_local.sh" up
verifie "ci_local : up depuis un dossier voisin (outils-figes-autre), en session : 61" "$([ $code -eq 61 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
mkdir -p "$tmp/maison-g/.pmzilla-lab/outils-figes/copie/tools"; cp "$SCRIPT" "$racine/tools/finish_lock.sh" "$racine/tools/lab_paths.sh" "$tmp/maison-g/.pmzilla-lab/outils-figes/copie/tools/"
remise; HOME="$tmp/maison-g" CLAUDECODE=1 lance_de "$tmp/maison-g/.pmzilla-lab/outils-figes/copie/tools/ci_local.sh" up
verifie "ci_local : HOME qui désigne le dossier des outils figés ne lève rien (la maison vient de la base des comptes) : 61" "$([ $code -eq 61 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de "$FIGE_TOOLS/ci_local.sh" up main
verifie "ci_local : up <branche> depuis la copie figée : la levée du 61 ne dépend d'aucun argument (l'enveloppe refuse l'argument, 96) ; ici le script passe et rend le code 3" "$([ $code -eq 3 ]; echo $?)"
remise; CLAUDECODE=1 lance_de "$FIGE_TOOLS/ci_local.sh" up --colima-seulement
verifie "ci_local : up --colima-seulement depuis la copie figée en session : même levée que up" "$([ $code -eq 0 ] && ! grep -q 'lancement refusé : session' "$tmp/s"; echo $?)"
remise; CLAUDECODE=1 CI_LOCAL_COLIMA_PROFIL="$tmp/absent.yaml" lance_de "$tmp/ailleurs-f/tools/ci_local.sh" up --colima-seulement
verifie "ci_local : up --colima-seulement depuis une copie ailleurs en session : 61 (le démarrage de Colima n'échappe pas à la règle de up)" "$([ $code -eq 61 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
# Revue Opus de la tranche C1, B1 (R-20261118-07 G1 : « reconnue par son propre chemin résolu, jamais par une variable ou un argument de l'appelant ») : la copie se reconnaît par
# BASH_SOURCE, jamais par $0, que l'appelant fixe quand le script est sourcé. Une copie quelconque sourcée sous `bash -c '. <copie> up' <chemin figé>` garde le 61.
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de -c ". '$tmp/ailleurs-f/tools/ci_local.sh' up" "$FIGE_TOOLS/ci_local.sh"
verifie "ci_local : copie ailleurs sourcée sous bash -c avec \$0 = chemin figé (B1) : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de -c "cd '$tmp/ailleurs-f/tools' && . ./ci_local.sh up" "$FIGE_TOOLS/ci_local.sh"
verifie "ci_local : copie ailleurs sourcée par un chemin relatif, \$0 = chemin figé (B1) : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 lance_de -c ". '$FIGE_TOOLS/ci_local.sh' up" "$tmp/ailleurs-f/tools/ci_local.sh"
verifie "ci_local : copie figée sourcée avec \$0 hors du dossier figé (B1) : pas de 61 (la suite : Docker arrêté, code 3)" "$([ $code -eq 3 ] && ! grep -q 'lancement refusé : session' "$tmp/s"; echo $?)"
verifie "ci_local : la reconnaissance de la copie figée lit BASH_SOURCE et pas \$0, et complète un chemin relatif par pwd -P (B1)" "$(corps=$(awk '/^copie_figee\(\)/,/^}/' "$SCRIPT" | grep -v '^[[:space:]]*#'); grep -q 'BASH_SOURCE' <<< "$corps" && ! grep -q '\$0' <<< "$corps" && ! grep -q '\$PWD' <<< "$corps" && grep -q 'pwd -P' <<< "$corps"; echo $?)"
# Seconde revue de C1, B1bis : un script que aucun fichier ne définit (texte passé à bash -c, ou lu sur l'entrée standard) a un BASH_SOURCE[0] vide ; l'appelant, placé dans un dossier sous
# le dossier figé, ne doit pas lever le 61. Les deux cas partent d'une copie ailleurs, dont le texte seul est donné à bash.
remise; ( cd "$FIGE_TOOLS" && CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 bash -c "$(cat "$tmp/ailleurs-f/tools/ci_local.sh")" x up ) > "$tmp/s" 2>&1; code=$?
verifie "ci_local : texte d'une copie ailleurs passé à bash -c depuis un dossier sous le dossier figé (B1bis) : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; ( cd "$FIGE_TOOLS" && CLAUDECODE=1 FAUX_DOCKER_ARRETE=1 bash -s up < "$tmp/ailleurs-f/tools/ci_local.sh" ) > "$tmp/s" 2>&1; code=$?
verifie "ci_local : script d'une copie ailleurs lu sur l'entrée standard depuis un dossier sous le dossier figé (B1bis) : 61, rien de lancé" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
verifie "ci_local : la reconnaissance de la copie figée refuse un chemin vide et exige le fichier dans le dossier résolu (B1bis)" "$(corps=$(awk '/^copie_figee\(\)/,/^}/' "$SCRIPT" | grep -v '^[[:space:]]*#'); grep -q '\[ -n "\$chemin" \]' <<< "$corps" && grep -q '\[ -f "\$dir/\${chemin##\*/}" \]' <<< "$corps"; echo $?)"

# --- jamais le vrai Docker : le script ne lance que la commande de CI_LOCAL_DOCKER
verifie "ci_local : le script lit CI_LOCAL_DOCKER et CI_LOCAL_COLIMA" "$(grep -q 'CI_LOCAL_DOCKER' "$SCRIPT" && grep -q 'CI_LOCAL_COLIMA' "$SCRIPT"; echo $?)"
verifie "ci_local : le script n'installe jamais de dépendances npm au passage (ni npm install, ni npm ci, ni npx)" "$(! grep -Eq '^[^#]*(npm (install|ci)|npx )' "$SCRIPT"; echo $?)"

# --- couche npm de l'image (D10) : tests statiques sur le vrai ci/Dockerfile et sur le script (aucun Docker, aucune construction)
verifie "ci_local : ci/Dockerfile a une couche npm ci : manifestes de mothra copiés vers /opt/ci/npm/mothra, npm ci à la construction" "$(grep -Eq '^COPY .* mothra/package-lock.json .* /opt/ci/npm/mothra/$' "$DOCKERFILE" && grep -qxF ' && npm ci' "$DOCKERFILE" && grep -q 'dest=/opt/ci/npm/mothra' "$DOCKERFILE"; echo $?)"
verifie "ci_local : ci/Dockerfile ne copie que les manifestes de mothra : COPY ciblés (racine, contract, server, front), jamais tout mothra/" "$(grep -Eq '^COPY .* mothra/package.json .*mothra/\.npmr\[c\] /opt/ci/npm/mothra/$' "$DOCKERFILE" && for p in contract server front; do grep -Eq "^COPY .* mothra/$p/package.json /opt/ci/npm/mothra/$p/\$" "$DOCKERFILE" || exit 1; done && ! grep -Eq '^COPY .* mothra /opt/ci/npm' "$DOCKERFILE"; echo $?)"
verifie "ci_local : la construction vérifie que le Node de l'image est celui de mothra/.node-version, lu et non recopié" "$(grep -qF 'test "$(node --version)" = "v$(tr -d' "$DOCKERFILE" && grep -qF '"$dest/.node-version"' "$DOCKERFILE"; echo $?)"
verifie "ci_local : le passage copie tous les dossiers node_modules de /opt/ci/npm/<dossier>, imbriqués compris" "$(grep -qF 'find . -name node_modules -type d -prune -print' "$PASSAGE" && grep -qF 'cp -a "$d/$m" "$n/$m"' "$PASSAGE"; echo $?)"
verifie "ci_local : l'image est en Node 26.12.1, égal à mothra/.node-version" "$([ "$(grep -o '^FROM node:[0-9.]*' "$DOCKERFILE")" = "FROM node:$(tr -d '[:space:]' < "$racine/mothra/.node-version")" ]; echo $?)"
verifie "ci_local : le passage copie node_modules de l'image dans l'arbre extrait, après le commit de l'archive" "$(grep -q 'cp -a "\$d/\$m" "\$n/\$m"' "$PASSAGE" && [ "$(grep -n 'ci locale"' "$PASSAGE" | head -1 | cut -d: -f1)" -lt "$(grep -n 'cp -a "\$d/\$m"' "$PASSAGE" | head -1 | cut -d: -f1)" ]; echo $?)"
verifie "ci_local : plus aucun refus de construction pour une couche npm absente" "$(! grep -q "pas encore de couche npm" "$SCRIPT"; echo $?)"

# --- ci/passage.sh (change ci-local-runner, D2, tranche 0) : script intérieur lu depuis ci/passage.sh, lancé ici avec un faux uname, un faux cat
# (pour memory.peak) et un faux arbre dont tests/run_all.sh est un faux lanceur ; aucun Docker, aucune suite réelle.
verifie "ci_local : le script intérieur est ci/passage.sh : plus de chaîne tar/commit/phase dans ci_local.sh, et le script est exécutable par bash" "$([ -f "$PASSAGE" ] && ! grep -qF 'tar -xf -' "$SCRIPT" && ! grep -qF 'getconf' "$SCRIPT" && ! grep -qF 'getconf' "$PASSAGE" && bash -n "$PASSAGE"; echo $?)"
lance_passage() { # variables en préfixe ; HOME neuf à chaque passage ; sortie dans $tmp/sp, code dans $code
  rm -rf "$tmp/hp"; mkdir -p "$tmp/hp"
  ( cd "$tmp" && HOME="$tmp/hp" PATH="$fp:$PATH" bash "$PASSAGE" < "$tmp/arbre-p.tar" ) > "$tmp/sp" 2>&1; code=$?
}
FAUX_UNAME=Darwin lance_passage
verifie "ci_passage : sur Darwin, code 2 et la phrase de D2, aucune suite lancée, rien d'extrait" "$([ $code -eq 2 ] && [ "$(cat "$tmp/sp")" = "ci_passage : réservé au conteneur de la CI locale, rien n'est lancé" ] && [ ! -e "$tmp/hp/depot" ]; echo $?)"
FAUX_UNAME=Darwin CI_PASSAGE_CPUS=3 FAUX_PEAK=1048576 lance_passage
verifie "ci_passage : aucune variable ne lève le refus sur Darwin (CPUS et pic de mémoire posés, refus identique)" "$([ $code -eq 2 ] && ! grep -q 'phase' "$tmp/sp"; echo $?)"
CI_PASSAGE_CPUS=5 lance_passage
verifie "ci_passage : phase portable verte : code 0, ligne « phase portable : verte · <durée> s »" "$([ $code -eq 0 ] && grep -Eq '^ci_passage : phase portable : verte · [0-9]+ s$' "$tmp/sp"; echo $?)"
verifie "ci_passage : le lanceur reçoit --portable et RUN_ALL_JOBS égal aux processeurs du passage (5), pas à ceux du système" "$(grep -qx 'ARGS=--portable' "$tmp/sp" && grep -qx 'RUN_ALL_JOBS=5' "$tmp/sp"; echo $?)"
CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : RUN_ALL_JOBS = 3 pour des processeurs de passage égaux à 3" "$(grep -qx 'RUN_ALL_JOBS=3' "$tmp/sp"; echo $?)"
lance_passage
verifie "ci_passage : sans processeurs posés, RUN_ALL_JOBS = 1 (jamais lu dans le système du conteneur)" "$(grep -qx 'RUN_ALL_JOBS=1' "$tmp/sp"; echo $?)"
FAUX_ROUGE=1 CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : phase portable rouge : code du lanceur (1), ligne « rouge · <durée> s : <suites en échec> »" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s : beta$' "$tmp/sp" && ! grep -q 'phase portable : verte' "$tmp/sp"; echo $?)"
FAUX_ROUGE=2 CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : le lanceur de l'arbre refuse l'option : code non nul (2), phase rouge nommant le code, jamais un vert" "$([ $code -eq 2 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s : aucune ligne TOTAL du lanceur \(code 2\)$' "$tmp/sp" && ! grep -q 'phase portable : verte' "$tmp/sp"; echo $?)"
FAUX_ROUGE=3 CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : ligne TOTAL attendue absente et code 0 du lanceur : code 1, phase rouge, jamais un vert" "$([ $code -eq 1 ] && grep -Eq '^ci_passage : phase portable : rouge · [0-9]+ s : aucune ligne TOTAL du lanceur \(code 0\)$' "$tmp/sp" && ! grep -q 'phase portable : verte' "$tmp/sp"; echo $?)"
FAUX_PEAK=$((812 * 1048576)) CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : mémoire lue (memory.peak en octets) : « mémoire au plus : 812 Mio »" "$(grep -qxF 'ci_passage : mémoire au plus : 812 Mio' "$tmp/sp"; echo $?)"
CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : mémoire non lue : « mémoire au plus : non lue », code inchangé (0)" "$([ $code -eq 0 ] && grep -qxF 'ci_passage : mémoire au plus : non lue' "$tmp/sp"; echo $?)"
FAUX_PEAK=abc CI_PASSAGE_CPUS=3 lance_passage
verifie "ci_passage : memory.peak illisible (non numérique) : non lue" "$(grep -qxF 'ci_passage : mémoire au plus : non lue' "$tmp/sp"; echo $?)"
verifie "ci_passage : ni chemin du Mac ni nom dans les lignes de phase et de mémoire" "$(! grep -E '^ci_passage : (phase|mémoire)' "$tmp/sp" | grep -Eq "$tmp|/Users/|/home/"; echo $?)"
# Amendement R-20261101-109 (Q206) : le script ne lit aucune variable de base de l'appelant ; seules affectations et retraits écrits permis.
verifie "ci_passage : le script n'installe jamais de dépendances npm, ne lit aucune variable de base, ne pose que DBTEST_PORT=55432 PMZILLA_LAB_DB_PORT=55432 en valeurs écrites, ne retire que PMZILLA_LAB_DB_URL et PMZILLA_LAB_DB_PASSWORD, et ne nomme aucun jeton" "$(! grep -Eq '^[^#]*(npm (install|ci)|npx )' "$PASSAGE" && ! grep -Eq '\$\{?(PMZILLA_LAB_DB_|DBTEST_PORT)' "$PASSAGE" && ! grep -v 'env -u PMZILLA_LAB_DB_URL' "$PASSAGE" | grep -Eq 'PMZILLA_LAB_DB_(URL|HOST|USER)' && [ "$(grep -c 'DBTEST_PORT=55432 PMZILLA_LAB_DB_PORT=55432' "$PASSAGE")" -eq 1 ] && grep -q 'env -u PMZILLA_LAB_DB_PASSWORD' "$PASSAGE" && ! grep -Eq 'FINISH_LOCK_TOKEN|GH_TOKEN' "$PASSAGE"; echo $?)"

# --- report, derniere ligne et passage (tranche 0) : depot neuf, image de sa cle, faux Docker qui imprime des lignes de phase
nouveau_depot
: > "$FX/images"
construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-p"; : > "$CI_LOCAL_VERDICTS"
remise; FAUX_PASSAGE=phases FAUX_INFO="8 17179869184" lance run
verifie "ci_local : passage vert avec phases lues : « phases portable » après la clé d'image dans la dernière ligne" "$([ $code -eq 0 ] && derniere | grep -Eq "^ci_local : verdict vert \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}, phases portable, 2 suites, 2 suites Mac non lancées\)$"; echo $?)"
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : rapport : ligne de phase (verdict et durée) et ligne de mémoire" "$([ -n "$rapport" ] && grep -qxF 'phase portable : verte · 4 s' "$rapport" && grep -qxF 'mémoire au plus : 812 Mio' "$rapport"; echo $?)"
verifie "ci_local : rapport : ligne des places d'après le moteur (8 processeurs, 16 Gio) et ligne d'attente en file" "$(grep -qxF 'places : 2 (processeurs 8, mémoire 16384 Mio)' "$rapport" && grep -qxF 'attente en file : 0 s' "$rapport"; echo $?)"
verifie "ci_local : rapport : ni chemin, ni nom de branche, ni préfixe ci_passage, lisible par son propriétaire seul" "$(! grep -Eq "$tmp|$depot|/home/|ci_passage" "$rapport" && [ "$(droits "$rapport")" = 600 ]; echo $?)"
remise; FAUX_PASSAGE=phases FAUX_MEM="non lue" lance run
rapport=$(ls -t "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | head -1)
verifie "ci_local : mémoire non lue au rapport : « mémoire au plus : non lue », code 0" "$([ $code -eq 0 ] && grep -qxF 'mémoire au plus : non lue' "$rapport"; echo $?)"
verifie "ci_local : moteur sans CPU ni mémoire lisibles : rapport « places : 1 (processeurs non lus, mémoire non lue) »" "$(grep -qxF 'places : 1 (processeurs non lus, mémoire non lue)' "$rapport"; echo $?)"
remise; FAUX_PASSAGE=phases_rouge lance run
verifie "ci_local : passage rouge sans phase verte : pas de partie « phases » dans la dernière ligne" "$([ $code -eq 1 ] && derniere | grep -Eq "^ci_local : verdict rouge \(arbre ${ARBRE_MAIN:0:12}, image [0-9a-f]{12}\) : beta$"; echo $?)"
remise; lance run
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')
verifie "ci_local : le conteneur reçoit les processeurs du passage (--cpus 3 et CI_PASSAGE_CPUS=3, posés par le script) et le texte de ci/passage.sh" "$(printf '%s' "$ligne_run" | grep -q -- '--cpus 3' && printf '%s' "$ligne_run" | grep -q -- '--env CI_PASSAGE_CPUS=3' && printf '%s' "$ligne_run" | grep -qF 'Darwin' && printf '%s' "$ligne_run" | grep -qF 'ci_passage : phase portable'; echo $?)"
remise; CI_PASSAGE_CPUS=99 lance run
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')
verifie "ci_local : CI_PASSAGE_CPUS de l'appelant n'atteint pas le conteneur (le script pose 3)" "$(printf '%s' "$ligne_run" | grep -q -- '--env CI_PASSAGE_CPUS=3' && ! printf '%s' "$ligne_run" | grep -q '=99'; echo $?)"

# --- places [--json] (D3) : lecture seule, un seul calcul (places_calculees), la forme texte ne fait que formater le JSON
remise; FAUX_INFO="8 17179869184" lance places --json
j=$(cat "$tmp/s")
verifie "ci_local : places --json (moteur de 8 processeurs et 16 Gio) : N = 2 et les champs d'entrée, de limite, de places tenues et de file" "$([ $code -eq 0 ] && printf '%s' "$j" | grep -Eq '^\{"places":2,"processeurs":8,"memoire_mio":16384,"cpus_passage":3,"memoire_passage_mio":4096,"cpus_base":1,"memoire_base_mio":2048,"reserve_mio":3072,"preuve":\{"processeurs":4,"memoire_mio":6144\},"ciblee":\{"processeurs":2,"memoire_mio":3072\},"detenues":\[\],"libres_ciblees":4,"tenues":0,"file":0\}$'; echo $?)"   # T2 (D5, tâche 6.6) : le JSON gagne les places typées, entre reserve_mio et tenues
verifie "ci_local : places n'appelle ni run, ni create, ni start (R-20261101-93) et ne crée aucun fichier dans le dossier de données" "$(! grep -Eq '^docker (run|create|start)' "$FAUX_LOG" && [ ! -e "$PMZILLA_LAB_DATA/ci/places" ] && [ ! -e "$PMZILLA_LAB_DATA/ci/file" ]; echo $?)"
verifie "ci_local : places ne lance aucun conteneur, ne construit rien, ne retire rien et n'écrit aucun dossier de places" "$([ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 0 ] && [ "$(n_appels 'docker rm')" -eq 0 ] && [ ! -e "$PMZILLA_LAB_DATA/ci/places" ] && [ ! -e "$PMZILLA_LAB_DATA/ci/file" ]; echo $?)"
remise; FAUX_INFO="8 17179869184" lance places
verifie "ci_local : places (texte) = le JSON formaté : même N, mêmes processeurs et mémoire" "$([ $code -eq 0 ] && grep -qxF 'ci_local : places : 2 (processeurs 8, mémoire 16384 Mio)' "$tmp/s" && grep -qxF 'ci_local : places tenues : 0, en file : 0' "$tmp/s"; echo $?)"
remise; FAUX_INFO="4 6442450944" lance places --json
verifie "ci_local : instance actuelle (4 processeurs, 6 Gio) : N = 1 (jamais moins de 1)" "$(grep -q '"places":1,"processeurs":4,"memoire_mio":6144' "$tmp/s"; echo $?)"
remise; FAUX_INFO="16 68719476736" lance places --json
verifie "ci_local : 16 processeurs et 64 Gio : N = 4, borné par les processeurs (16 / 4)" "$(grep -q '"places":4,"processeurs":16' "$tmp/s"; echo $?)"
remise; FAUX_INFO="32 12884901888" lance places --json
verifie "ci_local : 32 processeurs et 12 Gio : N = 1, borné par la mémoire ((12288 - 3072) / 6144)" "$(grep -q '"places":1,"processeurs":32,"memoire_mio":12288' "$tmp/s"; echo $?)"
remise; lance places --json
verifie "ci_local : moteur sans valeurs lisibles : N = 1 et entrées « null »" "$(grep -q '"places":1,"processeurs":null,"memoire_mio":null' "$tmp/s"; echo $?)"
# R-20261103-6 (Q4) : les processeurs d'une place sont calculés depuis le nombre de places (processeurs / N - 1 pour la base), plus écrits en dur
verifie "ci_local (Q4) : sans valeurs lisibles, la graine (3) tient lieu de processeurs du passage" "$(grep -q '"cpus_passage":3,' "$tmp/s"; echo $?)"
verifie "ci_local (Q4) : le nombre de processeurs du passage n'est plus écrit en dur (CPUS=3) : une graine pour compter les places, le reste calculé" "$(! grep -q '^CPUS=3' "$SCRIPT" && grep -qx 'CPUS_GRAINE=3' "$SCRIPT" && grep -q 'cpus_p=\$((cpu / n - CPUS_BASE))' "$SCRIPT"; echo $?)"
verifie "ci_local (Q4) : le commentaire du réglage dit le profil actuel (8 processeurs, 16 Go) et sa règle neuve dit ce qu'elle remplace et son retrait" "$(grep -qF 'Colima du lab est maintenant de 8 processeurs et 16 Go' "$SCRIPT" && grep -qF 'Remplace : « CPUS=3 » écrit en dur' "$SCRIPT" && grep -qF 'Retrait : permanent, tant que le nombre de processeurs d'"'"'une place dépend de celui du moteur.' "$SCRIPT"; echo $?)"
for cas in "8 17179869184:2:3" "16 68719476736:4:3" "4 6442450944:1:3" "32 12884901888:1:31" "2 68719476736:1:1" "12 17179869184:2:5"; do
  info=${cas%%:*}; reste=${cas#*:}; attendu_n=${reste%%:*}; attendu_c=${reste#*:}
  remise; FAUX_INFO="$info" lance places --json
  verifie "ci_local (Q4) : moteur « $info » : $attendu_n place(s), $attendu_c processeur(s) par passage (processeurs / places - 1)" "$(grep -q "\"places\":$attendu_n," "$tmp/s" && grep -q "\"cpus_passage\":$attendu_c," "$tmp/s"; echo $?)"
done
remise; FAUX_INFO="32 12884901888" lance run
ligne_run=$(sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d')
verifie "ci_local (Q4) : run sur un moteur de 32 processeurs et 12 Gio (1 place) : --cpus 31 et CI_PASSAGE_CPUS=31, le calcul des places est celui qui règle le conteneur" "$(printf '%s' "$ligne_run" | grep -q -- '--cpus 31 ' && printf '%s' "$ligne_run" | grep -q -- '--env CI_PASSAGE_CPUS=31'; echo $?)"
mkdir -p "$PMZILLA_LAB_DATA/ci/places/1" "$PMZILLA_LAB_DATA/ci/places/2" "$PMZILLA_LAB_DATA/ci/file"
echo "$$" > "$PMZILLA_LAB_DATA/ci/places/1/pid"
sleep 0 & mort2=$!; wait "$mort2"; echo "$mort2" > "$PMZILLA_LAB_DATA/ci/places/2/pid"
echo "t1" > "$PMZILLA_LAB_DATA/ci/file/t1"
remise; FAUX_INFO="8 17179869184" lance places --json
verifie "ci_local : une place au pid vivant est tenue, celle au pid mort ne l'est pas ; un ticket en file est compté" "$(grep -q '"tenues":1,"file":1}' "$tmp/s"; echo $?)"
verifie "ci_local : places ne modifie ni les places ni la file (lecture seule)" "$([ -d "$PMZILLA_LAB_DATA/ci/places/2" ] && [ -f "$PMZILLA_LAB_DATA/ci/file/t1" ]; echo $?)"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"
remise; FAUX_DOCKER_ARRETE=1 lance places --json
verifie "ci_local : places avec Docker arrêté : code 3, phrase de D2" "$([ $code -eq 3 ] && grep -qxF "ci_local : Docker ne répond pas ; rien n'est lancé (colima status)" "$tmp/s"; echo $?)"
for args in "places --bidon" "places --json x"; do
  remise; lance $args
  verifie "ci_local : usage « $args » refusé (code 2, phrase de D2), aucun appel à Docker" "$([ $code -eq 2 ] && grep -qxF "ci_local : usage : bash tools/ci_local.sh run [<branche>] | build | up" "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
for args in "build" "up" "up main"; do
  remise; CLAUDECODE=1 lance $args
  verifie "ci_local : « $args » en session : code 61, rien de lancé, aucun appel à Docker ni à Colima" "$([ $code -eq 61 ] && grep -q '^ci_local : lancement refusé : session' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
remise; CLAUDECODE=1 lance places --json
verifie "ci_local : places en session n'est pas refusé (lecture seule)" "$([ $code -eq 0 ]; echo $?)"
remise; CLAUDECODE=1 lance run
verifie "ci_local : run en session n'est pas refusé" "$([ $code -ne 61 ] && [ "$(n_appels 'docker run')" -eq 1 ]; echo $?)"
mkdir -p "$tmp/outil/tools"; cp "$racine/tools/ci_local.sh" "$racine/tools/finish_lock.sh" "$racine/tools/lab_paths.sh" "$tmp/outil/tools/"
remise; ( cd "$depot" && bash "$tmp/outil/tools/ci_local.sh" run ) > "$tmp/s" 2>&1; code=$?
verifie "ci_local : ci/passage.sh introuvable : code 4, phrase de D2, aucun conteneur lancé" "$([ $code -eq 4 ] && grep -qxF "ci_local : script intérieur introuvable (ci/passage.sh) ; rien n'est lancé" "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
remise; lance --help
verifie "ci_local : --help nomme places" "$(grep -q 'places \[--json\]' "$tmp/s"; echo $?)"

# --- transport de la version d'atelier dans le conteneur (lot 3, commit B0, design D3) : la version est celle que nomme workshop.version DANS LE COMMIT ÉPROUVÉ ; seul tools/ de la
# version installée voyage ; ci/passage.sh l'extrait dans $HOME/workshop-versions, hors de l'arbre. Le format du transport n'est pas fixé : l'entrée reçue par le faux Docker est rejouée
# dans le vrai ci/passage.sh (faux uname, faux python3), et l'on regarde ce qui est posé. Dépôt d'outil factice : dossier du lab = $tmp, versions installées sous $tmp/workshop-versions.
unset PMZILLA_LAB_WORKSPACE
SCRIPT_DU_DEPOT="$SCRIPT"
V_A=$(printf 'a%.0s' $(seq 40)); V_B=$(printf 'b%.0s' $(seq 40)); V_ABSENTE=$(printf 'c%.0s' $(seq 40))
for v in "$V_A" "$V_B"; do
  mkdir -p "$tmp/workshop-versions/$v/tools" "$tmp/workshop-versions/$v/tests" "$tmp/workshop-versions/$v/docs"
  echo "moteur $v" > "$tmp/workshop-versions/$v/tools/suite_engine.sh"
  echo "essai" > "$tmp/workshop-versions/$v/tests/test_interne.py"
  echo "spec" > "$tmp/workshop-versions/$v/docs/spec.md"
done
nouveau_depot
mkdir -p "$depot/tools" "$depot/ci"
cp -R "$racine/tools/." "$depot/tools/"; cp "$PASSAGE" "$depot/ci/passage.sh"
find "$depot/tools" -name __pycache__ -type d -prune -exec rm -rf {} +
echo "$V_A" > "$depot/workshop.version"
commit_depot "version d'atelier A"
( cd "$depot" && git branch sans-version && git branch autre-version && git branch version-absente \
  && git checkout -q sans-version && git rm -q workshop.version && git commit -q -m "sans version" \
  && git checkout -q autre-version && echo "$V_B" > workshop.version && git commit -q -am "version B" \
  && git checkout -q version-absente && echo "$V_ABSENTE" > workshop.version && git commit -q -am "version absente" \
  && git checkout -q main )
SCRIPT="$depot/tools/ci_local.sh"
construire_toutes_images() { local b; for b in main sans-version autre-version version-absente; do ( cd "$depot" && git checkout -q "$b" && bash "$SCRIPT" build ) > "$tmp/b" 2>&1; done; ( cd "$depot" && git checkout -q main ); }
construire_toutes_images
rejoue_entree() { # rejoue dans ci/passage.sh l'entrée reçue par le faux Docker ; HOME neuf ($tmp/hv)
  rm -rf "$tmp/hv"; mkdir -p "$tmp/hv"
  [ -f "$FX/archive.tar" ] || return 1
  ( cd "$tmp" && HOME="$tmp/hv" PATH="$fp:$PATH" bash "$depot/ci/passage.sh" --rejeu alpha < "$FX/archive.tar" ) > "$tmp/sv" 2>&1
  return 0
}
pose_seule() { # <version> : seul tools/ de cette version est posé, sous $HOME/workshop-versions, et l'arbre commité ne porte rien de plus que le commit <ref>
  [ "$(cat "$tmp/hv/workshop-versions/$1/tools/suite_engine.sh" 2>/dev/null)" = "moteur $1" ] \
    && [ "$(ls "$tmp/hv/workshop-versions" 2>/dev/null)" = "$1" ] && [ "$(ls "$tmp/hv/workshop-versions/$1" 2>/dev/null)" = tools ]
}
arbre_intact() { # <ref du dépôt> : l'arbre recommité dans le conteneur est exactement celui du commit éprouvé
  [ "$(git -C "$tmp/hv/depot" rev-parse 'HEAD^{tree}' 2>/dev/null)" = "$(git -C "$depot" rev-parse "$1^{tree}")" ]
}
remise; FAUX_PASSAGE=vert lance run; rejoue_entree
verifie "ci_local B0 : version nommée et installée, run complet : tools/ de la version, et lui seul, posé sous \$HOME/workshop-versions" "$(pose_seule "$V_A"; echo $?)"
verifie "ci_local B0 : la version est extraite avant git init, hors de l'arbre : l'arbre éprouvé ne change pas" "$(pose_seule "$V_A" && arbre_intact main; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --rejeu portable alpha; rejoue_entree
verifie "ci_local B0 : --rejeu reçoit la version" "$(pose_seule "$V_A"; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha; rejoue_entree
verifie "ci_local B0 : --index reçoit la version" "$(pose_seule "$V_A"; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --travail alpha; rejoue_entree
verifie "ci_local B0 : --travail reçoit la version" "$(pose_seule "$V_A"; echo $?)"
remise; FAUX_PASSAGE=vert lance run autre-version; rejoue_entree
verifie "ci_local B0 : la version est lue dans le commit éprouvé, pas dans le dossier courant (branche nommant B, dossier courant nommant A)" "$(pose_seule "$V_B" && arbre_intact autre-version; echo $?)"
remise; FAUX_PASSAGE=vert lance run version-absente
verifie "ci_local B0 : version nommée et non installée : rien ne démarre (code non nul, aucun conteneur, la version est nommée)" "$([ $code -ne 0 ] && [ "$(n_appels '^docker run')" -eq 0 ] && [ "$(n_appels '^docker create')" -eq 0 ] && grep -q "$V_ABSENTE\|${V_ABSENTE:0:12}" "$tmp/s"; echo $?)"
remise; FAUX_PASSAGE=vert lance run sans-version
attendu=$(git -C "$depot" archive --format=tar sans-version | tar -tf - | sort)
recu=$(tar -tf "$FX/archive.tar" 2>/dev/null | sort)
verifie "ci_local B0 : sans workshop.version, comme aujourd'hui : l'entrée est la seule archive du commit (témoin, vert avant le code)" "$([ "$attendu" = "$recu" ]; echo $?)"
remise; lance mesure-masquage main
attendu=$(git -C "$depot" archive --format=tar main | tar -tf - | sort)
recu=$(tar -tf "$FX/archive.tar" 2>/dev/null | sort)
verifie "ci_local B0 : mesure-masquage ne reçoit pas la version (un conteneur lancé, l'entrée est la seule archive du commit ; témoin, vert avant le code)" "$([ "$(n_appels '^docker run')" -eq 1 ] && [ "$attendu" = "$recu" ]; echo $?)"

# --- dossier de données depuis la copie figée (hors de tout dépôt Git) : la même résolution que la version d'atelier, sinon ni rapport, ni médianes, ni preuve.
FIGEE="$tmp/figee"; mkdir -p "$FIGEE/ci" "$tmp/donnees-figee"
cp -R "$racine/tools" "$FIGEE/tools"; cp "$PASSAGE" "$FIGEE/ci/passage.sh"
find "$FIGEE/tools" -name __pycache__ -type d -prune -exec rm -rf {} +
SCRIPT="$FIGEE/tools/ci_local.sh"
construire_image
remise; PMZILLA_LAB_DATA="$tmp/donnees-figee" FAUX_PASSAGE=vert lance run
verifie "ci_local copie figée hors dépôt Git : le dossier de données est trouvé (rapport écrit, aucune ligne « introuvable »)" "$([ $code -eq 0 ] && ls "$tmp/donnees-figee/ci"/rapport-* >/dev/null 2>&1 && ! grep -q 'dossier de données introuvable' "$tmp/s"; echo $?)"
SCRIPT="$SCRIPT_DU_DEPOT"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
