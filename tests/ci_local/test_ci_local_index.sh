#!/bin/bash
# Test de tools/ci_local.sh, suite ci_local_index : passages d'index et d'arbre de travail, places typées, place libre, élagage des images, médianes du Mac, cle (en dernier : elle change ci/Dockerfile) (change workflow-pruning, design E-D9, R-20261204-16 : découpage de l'ancien test_ci_local.sh à ses trois séparateurs de bande ; aucune assertion changée).
# Fixtures partagées : tests/ci_local/aide_ci_local.sh (faux Docker, faux Colima, dépôts temporaires). Aucune vraie image, aucun conteneur, aucun réseau.
# Lancement à la main : bash tests/ci_local/test_ci_local_index.sh
set -u
. "$(dirname "$0")/aide_ci_local.sh"

# =================================================================================================================================
# tooling-proof-in-container, T2 (D1, D4, D5 ; tâches 6.1, 6.2, 6.6) : run --index et run --travail, ligne de preuve d'index (verte seulement),
# places typées. Faux Docker, faux dossier de données, CI_LOCAL_PREUVES_INDEX : le vrai fichier n'est jamais touché.
# =================================================================================================================================
nouveau_depot
: > "$FX/images"; construire_image
export CI_LOCAL_VERDICTS="$tmp/verdicts-t2"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-t2"; : > "$CI_LOCAL_PREUVES"
export CI_LOCAL_PREUVES_INDEX="$tmp/preuves-index-t2"; : > "$CI_LOCAL_PREUVES_INDEX"
unset FAUX_INFO FAUX_PASSAGE
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"
etat_depot() { ( cd "$depot" && { git for-each-ref; git ls-files -s; git rev-parse HEAD; } | cksum ); }
cible_run() { sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | head -1; }   # la première ligne : les options de docker run
cible_bloc() { sed -n '/^docker run/,/^docker rm/p' "$FAUX_LOG" | sed '$d'; }   # toute la commande (le script intérieur tient sur plusieurs lignes)
nb_valeurs() { printf '%s' "$1" | awk -F, '{ print NF }'; }   # nombre de valeurs d'une liste « a,b,c »
# --- 6.1 : arbre calculé par l'outil, index et arbre de travail
echo "indexé" > "$depot/i.txt"; ( cd "$depot" && git add i.txt )
echo "travail" > "$depot/a.txt"
ARBRE_INDEX=$(git -C "$depot" write-tree)
avant=$(etat_depot)
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha beta
verifie "ci_local --index : code 0 ; l'archive envoyée est l'arbre de l'index (fichier indexé présent, modification non indexée absente), le conteneur lance ci_passage --rejeu alpha beta" "$([ $code -eq 0 ] && tar -tf "$FX/archive.tar" | grep -qx 'i.txt' && [ "$(tar -xOf "$FX/archive.tar" a.txt)" = a ] && cible_bloc | grep -q -- 'ci_passage --rejeu alpha beta'; echo $?)"
verifie "ci_local --index : aucune référence ni index réel changé, pas de base ni de phase e2e (aucun create), un seul réseau none" "$([ "$(etat_depot)" = "$avant" ] && [ "$(n_appels 'docker create')" -eq 0 ] && [ "$(cible_run | grep -o -- '--network [^ ]*' | wc -l | tr -d ' ')" -eq 1 ] && cible_run | grep -q -- '--network none'; echo $?)"
echo "non suivi" > "$depot/n.txt"
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha
verifie "ci_local --index : un fichier non suivi non ignoré n'est pas dans l'archive" "$(! tar -tf "$FX/archive.tar" | grep -qx 'n.txt'; echo $?)"
echo "ignoré" > "$depot/local.txt"
avant=$(etat_depot)
remise; FAUX_PASSAGE=rejeu_vert lance run --travail alpha
verifie "ci_local --travail : code 0 ; l'archive tient le fichier non suivi non ignoré, le fichier indexé et la version de travail, pas le fichier ignoré" "$([ $code -eq 0 ] && tar -tf "$FX/archive.tar" | grep -qx 'n.txt' && tar -tf "$FX/archive.tar" | grep -qx 'i.txt' && [ "$(tar -xOf "$FX/archive.tar" a.txt)" = travail ] && ! tar -tf "$FX/archive.tar" | grep -q 'local.txt'; echo $?)"
verifie "ci_local --travail : ni référence, ni index réel, ni fichier changé (git status identique), aucune base" "$([ "$(etat_depot)" = "$avant" ] && [ -n "$(git -C "$depot" status --porcelain | grep -F 'n.txt')" ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
# R-20261116-14 (Q4 a) : « a-b » (tiret interne) sort de cette liste de refus, il est accepté et rejoué (tests plus bas) ; un tiret en tête reste refusé
for forme in "feat/x alpha" "a;b" "é" "--travail alpha" "--index" "alpha complet" "-a" "a -b"; do
  for mode in --index --travail; do
    remise; lance run "$mode" $forme
    verifie "ci_local : usage « run $mode $forme » refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
  done
done
for mode in --index --travail; do
  remise; FAUX_PASSAGE=rejeu_vert lance run "$mode" lock-hooks a-b
  verifie "ci_local $mode : des noms à tiret interne sont acceptés (R-20261116-14) : code 0, le conteneur reçoit les deux noms comme arguments séparés après ci_passage --rejeu" "$([ $code -eq 0 ] && cible_bloc | grep -q -- 'ci_passage --rejeu lock-hooks a-b'; echo $?)"
done
remise; lance run --index 'a b'
verifie "ci_local : un nom de suite avec un espace (un seul argument) refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance run --index 'a*'
verifie "ci_local : un nom de suite avec « * » (un seul argument) refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance run --index 'a;b'
verifie "ci_local : un nom de suite avec « ; » (un seul argument) refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; FAUX_PASSAGE=phases_e2e lance run --travail
verifie "ci_local --travail sans suite : passage complet (une base, trois phases), code 0" "$([ $code -eq 0 ] && [ "$(n_appels 'docker create')" -eq 1 ] && cible_bloc | grep -q 'ci_passage' ; echo $?)"
# --- reduire-gestes-auteur-session, D2 (R-20261205-35 (4)) : « run --delai-suite <n> » porte le délai par suite jusqu'au conteneur des suites
for mode in --index --travail; do
  remise; FAUX_PASSAGE=rejeu_vert lance run --delai-suite 1200 "$mode" alpha
  verifie "ci_local --delai-suite 1200 $mode : code 0, le conteneur des suites reçoit RUN_ALL_SUITE_TIMEOUT=1200 (un seul --env), la sortie dit « délai par suite 1200 s »" "$([ $code -eq 0 ] && [ "$(cible_run | grep -o -- 'RUN_ALL_SUITE_TIMEOUT=1200' | wc -l | tr -d ' ')" -eq 1 ] && grep -q 'délai par suite 1200 s' "$tmp/s"; echo $?)"
done
remise; FAUX_PASSAGE=rejeu_vert lance run --delai-suite 1800 --travail alpha
verifie "ci_local --delai-suite 1800 (sous la borne) : admis" "$([ $code -eq 0 ] && cible_run | grep -q 'RUN_ALL_SUITE_TIMEOUT=1800'; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --delai-suite 2400 --travail alpha
verifie "ci_local --delai-suite 2400 (le double du défaut du lanceur) : admis" "$([ $code -eq 0 ] && cible_run | grep -q 'RUN_ALL_SUITE_TIMEOUT=2400'; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --travail alpha
verifie "ci_local sans l'option : aucun RUN_ALL_SUITE_TIMEOUT dans les arguments, aucune ligne « délai par suite »" "$([ $code -eq 0 ] && ! grep -q 'RUN_ALL_SUITE_TIMEOUT' "$FAUX_LOG" && ! grep -q 'délai par suite' "$tmp/s"; echo $?)"
remise; RUN_ALL_SUITE_TIMEOUT=77 FAUX_PASSAGE=rejeu_vert lance run --travail alpha
verifie "ci_local : la variable RUN_ALL_SUITE_TIMEOUT de l'appelant ne passe pas sans l'option" "$([ $code -eq 0 ] && ! grep -q 'RUN_ALL_SUITE_TIMEOUT' "$FAUX_LOG"; echo $?)"
remise; FAUX_PASSAGE=phases_e2e lance run --delai-suite 600 --travail
verifie "ci_local --delai-suite sans suite (passage complet) : le conteneur des suites reçoit la valeur, la base non" "$([ $code -eq 0 ] && [ "$(grep -c 'RUN_ALL_SUITE_TIMEOUT=600' "$FAUX_LOG")" -eq 1 ] && ! grep '^docker create' "$FAUX_LOG" | grep -q 'RUN_ALL_SUITE_TIMEOUT'; echo $?)"
for forme in "0" "abc" "-5" "2401" "01" "1.5" "" "9999999999999999999"; do
  remise; lance run --delai-suite "$forme" --travail alpha
  verifie "ci_local : « --delai-suite '$forme' » refusé (code 2, usage de l'option), aucun appel à Docker" "$([ $code -eq 2 ] && grep -q -- '--delai-suite' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
remise; lance run --delai-suite
verifie "ci_local : « --delai-suite » sans valeur refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; lance run --delai-suite 600 --rejeu portable alpha
verifie "ci_local : « --delai-suite » avec --rejeu refusé (code 2, même phrase), aucun appel à Docker : le rejeu du train garde son réglage" "$([ $code -eq 2 ] && grep -q -- '--delai-suite' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
# --- 6.2 : ligne de preuve d'index, verte seulement, sans champ de verdict
: > "$CI_LOCAL_PREUVES_INDEX"
n_rapports_avant=$(ls "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | wc -l | tr -d ' ')
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha beta
verifie "ci_local preuve d'index : --index vert : une ligne <arbre><TAB><clé d'image><TAB>alpha,beta, sans champ de verdict ; la phrase la dit" "$([ $code -eq 0 ] && [ "$(wc -l < "$CI_LOCAL_PREUVES_INDEX" | tr -d ' ')" -eq 1 ] && grep -Eq "^${ARBRE_INDEX}${TAB}[0-9a-f]{64}${TAB}alpha,beta\$" "$CI_LOCAL_PREUVES_INDEX" && ! grep -Eq 'vert|rouge' "$CI_LOCAL_PREUVES_INDEX" && grep -qF "ci_local : preuve d'index enregistrée pour l'arbre ${ARBRE_INDEX:0:12}" "$tmp/s" && [ "$(droits "$CI_LOCAL_PREUVES_INDEX")" = 600 ]; echo $?)"
verifie "ci_local preuve d'index : ni verdict, ni preuve de commit, ni rapport écrits par un --index de suites" "$([ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ] && [ "$(ls "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | wc -l | tr -d ' ')" = "$n_rapports_avant" ]; echo $?)"
cp "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant"
remise; FAUX_PASSAGE=rejeu_rouge lance run --index alpha
verifie "ci_local preuve d'index : --index rouge : code 1, le verdict rouge est dit, le fichier des preuves d'index est inchangé" "$([ $code -eq 1 ] && grep -q 'verdict rouge' "$tmp/s" && cmp -s "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant"; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --travail alpha
verifie "ci_local preuve d'index : --travail vert : ni preuve d'index, ni verdict, ni preuve, ni rapport" "$([ $code -eq 0 ] && cmp -s "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant" && [ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ] && [ "$(ls "$PMZILLA_LAB_DATA/ci"/rapport-* 2>/dev/null | wc -l | tr -d ' ')" = "$n_rapports_avant" ] && ! grep -q "preuve d'index" "$tmp/s"; echo $?)"
remise; FAUX_PASSAGE=interrompre lance_relais run --index alpha
verifie "ci_local preuve d'index : interruption (code 130) : le fichier des preuves d'index est inchangé" "$([ $code -eq 130 ] && cmp -s "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant"; echo $?)"
remise; FAUX_PASSAGE=phases_e2e lance run --index
verifie "ci_local preuve d'index : --index sans suite (mode complet) vert : une ligne « complet » pour l'arbre, ni verdict ni preuve de commit" "$([ $code -eq 0 ] && grep -Eq "^${ARBRE_INDEX}${TAB}[0-9a-f]{64}${TAB}complet\$" "$CI_LOCAL_PREUVES_INDEX" && [ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ]; echo $?)"
cp "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant"
remise; FAUX_PASSAGE=phases_base lance run --index
verifie "ci_local preuve d'index : --index sans suite vert sur deux phases seulement (portable,base) : aucune ligne, jamais une preuve sans e2e" "$([ $code -eq 0 ] && cmp -s "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant" && ! grep -q "preuve d'index" "$tmp/s"; echo $?)"
remise; FAUX_PASSAGE=phases_e2e lance run --travail
verifie "ci_local preuve d'index : --travail sans suite vert sur trois phases : ni ligne d'index, ni verdict, ni preuve de commit" "$([ $code -eq 0 ] && cmp -s "$CI_LOCAL_PREUVES_INDEX" "$tmp/pi-avant" && [ ! -s "$CI_LOCAL_VERDICTS" ] && [ ! -s "$CI_LOCAL_PREUVES" ]; echo $?)"
unset CI_LOCAL_PREUVES_INDEX
rm -f "$PMZILLA_LAB_DATA/ci/preuves-index"
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha
verifie "ci_local preuve d'index : faux Docker sans CI_LOCAL_PREUVES_INDEX : rien n'est lu ni écrit dans le dossier de données, aucune phrase" "$([ $code -eq 0 ] && [ ! -e "$PMZILLA_LAB_DATA/ci/preuves-index" ] && ! grep -q "preuve d'index" "$tmp/s"; echo $?)"
export CI_LOCAL_PREUVES_INDEX="$tmp/dossier-absent-pi/preuves-index"
remise; FAUX_PASSAGE=rejeu_vert lance run --index alpha
verifie "ci_local preuve d'index : écriture impossible : « preuve d'index non enregistrée (écriture impossible) », code inchangé (0)" "$([ $code -eq 0 ] && grep -qxF "ci_local : preuve d'index non enregistrée (écriture impossible)" "$tmp/s" && [ ! -e "$tmp/dossier-absent-pi" ]; echo $?)"
export CI_LOCAL_PREUVES_INDEX="$tmp/preuves-index-t2"
rm -f "$depot/i.txt" "$depot/n.txt" "$depot/local.txt"; ( cd "$depot" && git reset -q && git checkout -q -- a.txt )
# --- 6.6 : places typées, jeux de processeurs disjoints, jeton du train en tête
lacher_places
tenir_type() { # <k> <type> <cpuset> : place k tenue par un processus vivant, avec son type et son jeu de processeurs
  tenir_place "$1"; printf '%s' "$2" > "$PMZILLA_LAB_DATA/ci/places/$1/type"; printf '%s' "$3" > "$PMZILLA_LAB_DATA/ci/places/$1/cpuset"
}
cpuset_de() { printf '%s' "$1" | sed -n 's/.*--cpuset-cpus \([0-9,]*\).*/\1/p' | head -1; }
disjoints() { # deux listes « a,b,c » : aucune valeur commune
  local x y; for x in ${1//,/ }; do for y in ${2//,/ }; do [ "$x" != "$y" ] && continue; return 1; done; done; return 0
}
export FAUX_INFO="8 17179869184"
remise; lance places --json
verifie "ci_local places typées : places --json donne le budget de chaque type (preuve 4 processeurs et 6144 Mio, ciblée 2 et 3072 Mio) et la liste des places tenues" "$(grep -q '"preuve":{"processeurs":4,"memoire_mio":6144},"ciblee":{"processeurs":2,"memoire_mio":3072},"detenues":\[\],' "$tmp/s"; echo $?)"
tenir_type 1 preuve "0,1,2,3"; tenir_type 2 preuve "4,5,6,7"
remise; lance places --json
verifie "ci_local places typées : deux preuves tenues : type, processeurs, mémoire et jeu de chacune, jeux disjoints, aucune place ciblée libre" "$(grep -q '{"type":"preuve","processeurs":4,"memoire_mio":6144,"cpuset":"0,1,2,3"}' "$tmp/s" && grep -q '{"type":"preuve","processeurs":4,"memoire_mio":6144,"cpuset":"4,5,6,7"}' "$tmp/s" && grep -q '"libres_ciblees":0' "$tmp/s"; echo $?)"
remise
( cd "$depot" && exec env FAUX_PASSAGE=rejeu_vert bash "$SCRIPT" run --travail alpha ) > "$tmp/sq" 2>&1 &
q=$!
attendre_ligne "$tmp/sq" 'ci_local : en file (position 1, 2 passage(s) en cours sur 2 places)' 100; vu=$?
avant_liberation=$(n_appels 'docker run')
set -- $HOLDERS; kill "$1" 2>/dev/null; wait "$1" 2>/dev/null
attendre_fin "$q" 150
verifie "ci_local places typées : deux preuves tiennent tout le budget : une exécution ciblée attend en file, puis prend la place libérée" "$([ "$vu" -eq 0 ] && [ "$avant_liberation" -eq 0 ] && [ $code -eq 0 ] && grep -Eq '^ci_local : place [0-9]+ prise, départ$' "$tmp/sq"; echo $?)"
lacher_places
tenir_type 1 preuve "0,1,2,3"
remise; FAUX_PASSAGE=rejeu_vert lance_borne run --travail alpha
run1=$(cible_run); jeu1=$(cpuset_de "$run1")
verifie "ci_local places typées : une preuve tenue (0-3) : une exécution ciblée a une place de 2 processeurs (--cpus 2, --memory 3072m, jeu de 2) disjointe de celui de la preuve" "$([ $code -eq 0 ] && printf '%s' "$run1" | grep -q -- '--cpus 2 ' && printf '%s' "$run1" | grep -q -- '--memory 3072m' && [ "$(nb_valeurs "$jeu1")" -eq 2 ] && disjoints "$jeu1" "0,1,2,3"; echo $?)"
tenir_type 2 ciblee "4,5"
remise; FAUX_PASSAGE=rejeu_vert lance_borne run --index alpha
run2=$(cible_run); jeu2=$(cpuset_de "$run2")
verifie "ci_local places typées : une preuve et une ciblée tenues : une seconde ciblée a un jeu disjoint de la preuve (0-3) et de la première ciblée (4,5)" "$([ $code -eq 0 ] && [ -n "$jeu2" ] && disjoints "$jeu2" "0,1,2,3" && disjoints "$jeu2" "4,5"; echo $?)"
lacher_places
remise; FAUX_PASSAGE=phases_e2e lance_borne run
cree=$(grep '^docker create' "$FAUX_LOG"); run3=$(cible_run)
verifie "ci_local places typées : une preuve seule sur 8 processeurs : 4 processeurs disjoints, un pour la base et trois pour les suites" "$(jb=$(cpuset_de "$cree"); js=$(cpuset_de "$run3"); [ $code -eq 0 ] && [ -n "$jb" ] && [ -n "$js" ] && disjoints "$jb" "$js" && [ "$(nb_valeurs "$jb,$js")" -eq 4 ]; echo $?)"
tenir_type 1 preuve "0,1,2,3"
remise; FAUX_PASSAGE=phases_e2e lance_borne run
cree=$(grep '^docker create' "$FAUX_LOG"); run4=$(cible_run)
verifie "ci_local places typées : une seconde preuve avec une preuve tenue (0-3) : ses 4 processeurs sont pris hors de 0-3" "$(jb=$(cpuset_de "$cree"); js=$(cpuset_de "$run4"); [ $code -eq 0 ] && disjoints "$jb" "0,1,2,3" && disjoints "$js" "0,1,2,3"; echo $?)"
lacher_places
# le jeton du verrou de fin passe devant dans la file, jamais dans une place tenue (comme pour les preuves)
tenir_type 1 preuve "0,1,2,3"; tenir_type 2 preuve "4,5,6,7"
remise
( cd "$depot" && exec env FAUX_PASSAGE=rejeu_vert bash "$SCRIPT" run --travail alpha ) > "$tmp/sqa" 2>&1 &
qa=$!
attendre_ligne "$tmp/sqa" 'ci_local : en file (position 1, 2 passage(s) en cours sur 2 places)' 100; vu_a=$?
commun=$(git -C "$depot" rev-parse --path-format=absolute --git-common-dir)
verrou="$commun/pmzilla-fin-en-cours"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/train-t2" > "$verrou/branche"; echo "jeton-train-t2" > "$verrou/jeton"
( cd "$depot" && exec env FINISH_LOCK_TOKEN=jeton-train-t2 FAUX_PASSAGE=rejeu_vert bash "$SCRIPT" run --travail alpha ) > "$tmp/sqb" 2>&1 &
qb=$!
attendre_ligne "$tmp/sqb" 'ci_local : en file (position 1, 2 passage(s) en cours sur 2 places)' 100; vu_b=$?
attendre_ligne "$tmp/sqa" 'ci_local : en file (position 2, 2 passage(s) en cours sur 2 places)' 100; vu_a2=$?
verifie "ci_local places typées : le jeton du train passe en tête de file (position 1), l'autre recule (position 2), aucune place tenue n'est prise" "$([ "$vu_a" -eq 0 ] && [ "$vu_b" -eq 0 ] && [ "$vu_a2" -eq 0 ] && [ "$(n_appels 'docker run')" -eq 0 ]; echo $?)"
for h in $HOLDERS; do kill "$h" 2>/dev/null; wait "$h" 2>/dev/null; done; HOLDERS=""
attendre_fin "$qb" 150; code_b=$code
attendre_fin "$qa" 150; code_a=$code
verifie "ci_local places typées : les deux exécutions vont au bout une fois les places libres" "$([ "$code_a" -eq 0 ] && [ "$code_b" -eq 0 ]; echo $?)"
rm -rf "$verrou"
lacher_places
unset FAUX_INFO CI_LOCAL_PREUVES_INDEX CI_LOCAL_PREUVES
export CI_LOCAL_VERDICTS="$tmp/verdicts"

# --- place libre de la machine Colima (ci-local-image-prune, D4 à D7) : code 8, avant la file et tout conteneur, après les refus 2, 7, 4 et 3
depot_avant=$depot; arbre_avant=$ARBRE_MAIN
nouveau_depot
phrase8() { printf "ci_local : place libre insuffisante dans la machine Colima (%s Gio libres, minimum 15 Gio) ; rien n'est lancé (nettoyage : docker image ls pmzilla-ci, puis docker image rm pmzilla-ci:<clé> pour chaque clé sans branche ouverte)" "$1"; }
rien_lance() { [ "$(n_appels '^docker create')" -eq 0 ] && [ "$(n_appels '^docker run')" -eq 0 ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/file" 2>/dev/null)" ] && [ -z "$(ls "$PMZILLA_LAB_DATA/ci/places" 2>/dev/null)" ]; }
: > "$FX/images"
remise; FAUX_DF_KIO=1 lance run
verifie "ci_local place libre : sans image et sous le seuil, le code 8 passe avant le code 5 (ordre : 3, 8, 5)" "$([ $code -eq 8 ] && grep -qxF "$(phrase8 0)" "$tmp/s" && rien_lance; echo $?)"
construire_image
refus_place() { # <forme> <arguments du script...> : sous le seuil (15 Gio moins 1 Kio), le code 8 et sa phrase sur la sortie d'erreur, rien de lancé
  local forme=$1; shift
  remise; FAUX_DF_KIO=15728639 lance "$@"
  verifie "ci_local place libre : $forme sous le seuil : code 8, phrase de D7 (14 Gio), aucun create ni run, aucune entrée de file ni place" "$([ $code -eq 8 ] && grep -qxF "$(phrase8 14)" "$tmp/s" && rien_lance; echo $?)"
}
refus_place "run" run
refus_place "run --rejeu" run --rejeu portable alpha
refus_place "run --index (complet)" run --index
refus_place "run --index <suite>" run --index alpha
refus_place "run --travail" run --travail
refus_place "run --travail <suite>" run --travail alpha
refus_place "up" up
remise; FAUX_DF_KIO=15728639 lance run >/dev/null; sortie_err=$( cd "$depot" && FAUX_DF_KIO=15728639 bash "$SCRIPT" run 2>&1 >/dev/null )
verifie "ci_local place libre : la phrase du code 8 est sur la sortie d'erreur" "$([ "$sortie_err" = "$(phrase8 14)" ]; echo $?)"
remise; FAUX_DF_KIO=15728640 lance run
verifie "ci_local place libre : exactement au seuil (15 Gio) : le passage a lieu, code 0, aucune ligne de mesure manquée" "$([ $code -eq 0 ] && [ "$(n_appels '^docker run')" -eq 1 ] && grep -qxF 'colima ssh -- df -Pk /var/lib/docker' "$FAUX_LOG" && ! grep -q 'non mesurée' "$tmp/s"; echo $?)"
remise; lance run
verifie "ci_local place libre : mesure par défaut au-dessus du seuil : le passage a lieu, aucune ligne de mesure manquée" "$([ $code -eq 0 ] && ! grep -q 'non mesurée' "$tmp/s"; echo $?)"
for panne in "FAUX_DF_ECHEC=1" "FAUX_DF_KIO=abc" "FAUX_DF_KIO="; do
  remise; env "$panne" bash -c 'cd "$1" && bash "$2" run' _ "$depot" "$SCRIPT" > "$tmp/s" 2>&1; code=$?
  verifie "ci_local place libre : mesure impossible ($panne) : ligne d'avertissement, le passage a lieu (code 0)" "$([ $code -eq 0 ] && grep -qxF 'ci_local : place libre de la machine Colima non mesurée ; passage sans ce contrôle' "$tmp/s" && [ "$(n_appels '^docker run')" -eq 1 ]; echo $?)"
done
remise; FAUX_DOCKER_ARRETE=1 FAUX_DF_KIO=1 lance run
verifie "ci_local place libre : Docker qui ne répond pas donne 3 avant toute mesure (aucun colima ssh)" "$([ $code -eq 3 ] && [ "$(n_appels '^colima ssh')" -eq 0 ]; echo $?)"
remise; FAUX_DF_KIO=1 lance run inconnue
verifie "ci_local place libre : branche inconnue (4) avant la mesure (aucun colima ssh)" "$([ $code -eq 4 ] && [ "$(n_appels '^colima ssh')" -eq 0 ]; echo $?)"

# --- nettoyage des images après une construction de up (ci-local-image-prune, D1 à D3, D7)
STALE=$(printf 'c%.0s' $(seq 64))
commit_branche() { # <branche> : une branche locale avec un Dockerfile propre (donc sa propre clé), HEAD revient sur main
  ( cd "$depot" && git checkout -q -b "$1" && echo "RUN true # $1" >> ci/Dockerfile && git add -A && git commit -q -m "$1" && git checkout -q main )
}
image_de() { # <branche> : construit l'image de la clé de cette branche par build (sans nettoyage) ; la clé est dans cle_img
  ( cd "$depot" && git checkout -q "$1" ) && construire_image; ( cd "$depot" && git checkout -q main )
  cle_img=$(tail -n 1 "$FX/images" | cut -d' ' -f1)
}
: > "$FX/images"
construire_image; K_m0=$(tail -n 1 "$FX/images" | cut -d' ' -f1)
for b in feat/ferme feat/ouverte feat/wt feat/det feat/nouvelle; do commit_branche "$b"; done
image_de feat/ferme; K_f=$cle_img
image_de feat/ouverte; K_o=$cle_img
image_de feat/wt; K_w=$cle_img
image_de feat/det; K_d=$cle_img
( cd "$depot" && git worktree add -q "$tmp/wt-w" feat/wt && git worktree add -q --detach "$tmp/wt-d" feat/det && git branch -q -D feat/ferme && git branch -q -D feat/det )
remise; FAUX_TAGS_EXTRA="<none> latest MAJUSCULES" lance up feat/nouvelle
K_n=$(tail -n 1 "$FX/images" | cut -d' ' -f1)
verifie "ci_local nettoyage : up qui construit retire l'image de la branche fermée, dite par sa clé courte, code 0" "$([ $code -eq 0 ] && [ "$(grep -cxF "ci_local : image supprimée (clé ${K_f:0:12})" "$tmp/s")" -eq 1 ] && [ "$(n_appels '^docker image rm')" -eq 1 ] && grep -qxF "docker image rm pmzilla-ci:$K_f" "$FAUX_LOG" && ! grep -q "^$K_f " "$FX/images"; echo $?)"
verifie "ci_local nettoyage : les images de main, d'une branche, d'un worktree, d'un worktree détaché et de la clé construite sont gardées" "$(for k in "$K_m0" "$K_o" "$K_w" "$K_d" "$K_n"; do grep -q "^$k " "$FX/images" || exit 1; done; [ "$K_n" != "$K_m0" ] && ! grep -Eq "image rm pmzilla-ci:($K_m0|$K_o|$K_w|$K_d|$K_n)" "$FAUX_LOG"; echo $?)"
verifie "ci_local nettoyage : étiquettes mal formées et <none> gardées sans commande ni message, ligne de bilan « 1 supprimée(s), 8 gardée(s) »" "$(grep -qxF 'ci_local : nettoyage des images : 1 supprimée(s), 8 gardée(s)' "$tmp/s" && ! grep -Eq 'none|latest|MAJUSCULES' "$tmp/s" && ! grep -Eq 'image rm pmzilla-ci:(<none>|latest|MAJUSCULES)' "$FAUX_LOG"; echo $?)"
verifie "ci_local nettoyage : après la construction et avant le passage (journal : build, image rm, run ; sortie : bilan avant le verdict)" "$(b=$(grep -n '^docker build' "$FAUX_LOG" | head -1 | cut -d: -f1); r=$(grep -n '^docker image rm' "$FAUX_LOG" | head -1 | cut -d: -f1); u=$(grep -n '^docker run' "$FAUX_LOG" | head -1 | cut -d: -f1); [ "$b" -lt "$r" ] && [ "$r" -lt "$u" ] && [ "$(grep -n 'nettoyage des images' "$tmp/s" | cut -d: -f1)" -lt "$(grep -n 'verdict vert' "$tmp/s" | cut -d: -f1)" ]; echo $?)"
verifie "ci_local nettoyage : seulement « docker image rm pmzilla-ci:<clé> » (jamais --force, prune, volume, conteneur, autre dépôt ni image de la base)" "$(! grep '^docker image rm' "$FAUX_LOG" | grep -vq '^docker image rm pmzilla-ci:[0-9a-f]\{64\}$' && ! grep -Eq '^docker (system|volume|network|builder|rmi|container)|image prune|container prune|--force' "$FAUX_LOG" && ! grep -E '^docker images' "$FAUX_LOG" | grep -vEq 'reference=pmzilla-ci|label=pmzilla\.ci\.base'; echo $?)"
# image refusée par Docker : gardée et dite
grep -v "^$K_n " "$FX/images" > "$FX/i2"; mv "$FX/i2" "$FX/images"; echo "$STALE x" >> "$FX/images"
remise; FAUX_IMAGES_UTILISEES="$STALE" lance up feat/nouvelle
verifie "ci_local nettoyage : image refusée par Docker : gardée, dite avec sa clé courte, bilan « 0 supprimée(s), 6 gardée(s) », code de up inchangé" "$([ $code -eq 0 ] && grep -qxF "ci_local : image gardée (clé ${STALE:0:12}) : suppression refusée par Docker" "$tmp/s" && grep -qxF 'ci_local : nettoyage des images : 0 supprimée(s), 6 gardée(s)' "$tmp/s" && grep -q "^$STALE " "$FX/images"; echo $?)"
# image à jour : rien n'est nettoyé ; build ne nettoie jamais
remise; lance up feat/nouvelle
verifie "ci_local nettoyage : image à jour : ni liste, ni suppression, ni bilan, ni abstention" "$([ $code -eq 0 ] && grep -q "image à jour" "$tmp/s" && [ "$(n_appels 'reference=pmzilla-ci')" -eq 0 ] && [ "$(n_appels '^docker image rm')" -eq 0 ] && ! grep -Eq 'nettoyage des images|non nettoyées|image supprimée' "$tmp/s" && grep -q "^$STALE " "$FX/images"; echo $?)"
remise; lance build
verifie "ci_local nettoyage : build ne nettoie jamais (une image sans branche reste, aucune liste, aucune suppression)" "$([ $code -eq 0 ] && [ "$(n_appels 'reference=pmzilla-ci')" -eq 0 ] && [ "$(n_appels '^docker image rm')" -eq 0 ] && grep -q "^$STALE " "$FX/images"; echo $?)"

# abstentions : une seule image périmée, main sans image (up construit), le nettoyage s'abstient et up va au bout
abstention() { # <raison> <description> : à lire après « lance up » (ou équivalent) dans $tmp/s
  local res
  res=$([ $code -eq 0 ] && grep -qxF "ci_local : images non nettoyées ($1)" "$tmp/s" && [ "$(n_appels '^docker image rm')" -eq 0 ] && grep -q "^$STALE " "$FX/images" && [ "$(n_appels '^docker run')" -eq 1 ] && ! grep -q 'nettoyage des images' "$tmp/s"; echo $?)
  verifie "ci_local nettoyage : abstention ($2) : « images non nettoyées ($1) », rien n'est retiré, up va au bout (code 0, un conteneur)" "$res"
  if [ "$res" -ne 0 ]; then # diagnostic à l'échec seulement : laquelle des cinq conditions manque
    echo "diagnostic abstention ($2) : code=$code (attendu 0)"
    echo "diagnostic abstention : sortie de up ($tmp/s) :"; cat "$tmp/s"
    echo "diagnostic abstention : journal du faux Docker ($FAUX_LOG) :"; cat "$FAUX_LOG"
    echo "diagnostic abstention : \$PMZILLA_LAB_DATA/ci/places :"; ls -la "$PMZILLA_LAB_DATA/ci/places" 2>&1
    echo "diagnostic abstention : \$PMZILLA_LAB_DATA/ci/file :"; ls -la "$PMZILLA_LAB_DATA/ci/file" 2>&1
    echo "diagnostic abstention : \$PMZILLA_LAB_DATA/ci :"; ls -la "$PMZILLA_LAB_DATA/ci" 2>&1
  fi
}
une_image_perimee() { printf '%s x\n' "$STALE" > "$FX/images"; }
commun=$(git -C "$depot" rev-parse --path-format=absolute --git-common-dir)
verrou="$commun/pmzilla-fin-en-cours"
mkdir -p "$verrou"; echo $$ > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre" > "$verrou/branche"; echo "jeton-nettoyage-x" > "$verrou/jeton"
une_image_perimee; remise; FINISH_LOCK_TOKEN=jeton-nettoyage-x lance up
abstention "verrou de fin tenu" "verrou de fin tenu, avec le jeton de ce verrou"
une_image_perimee; remise; lance up
verifie "ci_local nettoyage : verrou de fin tenu sans le jeton : up refusé (code 7) avant tout, aucune suppression" "$([ $code -eq 7 ] && [ "$(n_appels '^docker image rm')" -eq 0 ] && grep -q "^$STALE " "$FX/images" && [ ! -s "$FAUX_LOG" ]; echo $?)"
rm -rf "$verrou"
mkdir -p "$PMZILLA_LAB_DATA/ci/places/1"; echo $$ > "$PMZILLA_LAB_DATA/ci/places/1/pid"
une_image_perimee; remise; FAUX_INFO="8 17179869184" lance up
abstention "preuve en cours" "place tenue"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file" "$PMZILLA_LAB_DATA/ci/verrou-places"
mkdir -p "$PMZILLA_LAB_DATA/ci/file"; echo $$ > "$PMZILLA_LAB_DATA/ci/file/1-999999999999-x"
une_image_perimee; remise; FAUX_INFO="8 17179869184" lance up
abstention "preuve en cours" "ticket de la file d'un processus vivant"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file" "$PMZILLA_LAB_DATA/ci/verrou-places" "$PMZILLA_LAB_DATA/ci/compteur"
une_image_perimee; remise; PMZILLA_LAB_DATA= lance up
abstention "dossier de données introuvable" "pas de dossier de données"
git -C "$depot" config gc.auto 0; git -C "$depot" config maintenance.auto false; git -C "$depot" config core.commitGraph false
( cd "$depot" && git checkout -q -b feat/cassee && echo "cassee" > cassee.txt && git add -A && git commit -q -m cassee && git checkout -q main )
arbre_casse=$(git -C "$depot" rev-parse 'feat/cassee^{tree}')
rm -f "$depot/.git/objects/${arbre_casse:0:2}/${arbre_casse:2}"
verifie "ci_local nettoyage : arbre illisible, contrôle préalable : le fichier de l'objet arbre n'existe plus (pas d'objet empaqueté)" "$([ ! -e "$depot/.git/objects/${arbre_casse:0:2}/${arbre_casse:2}" ]; echo $?)"
verifie "ci_local nettoyage : arbre illisible, contrôle préalable : git cat-file -e de l'arbre échoue (l'arbre est bien illisible)" "$(! git -C "$depot" cat-file -e "$arbre_casse" 2>/dev/null; echo $?)"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file" "$PMZILLA_LAB_DATA/ci/verrou-places" "$PMZILLA_LAB_DATA/ci/compteur"
une_image_perimee; remise; lance up
abstention "clé d'une branche non calculée" "arbre d'une branche illisible"
git -C "$depot" branch -q -D feat/cassee
une_image_perimee; remise; FAUX_IMAGES_ECHEC=1 lance up
abstention "liste des images illisible" "liste de Docker en échec"
# revue Opus 3.1, constat 7 : un faux git (devant le vrai dans PATH) dont for-each-ref échoue ou ne rend rien, ou dont worktree list échoue
vrai_git=$(command -v git); mkdir -p "$tmp/gitbin"
cat > "$tmp/gitbin/git" <<SCRIPT
#!/bin/bash
case "\${1:-}:\${FAUX_GIT:-}" in
  for-each-ref:echec|worktree:wt) exit 1 ;;
  for-each-ref:vide) exit 0 ;;
esac
exec "$vrai_git" "\$@"
SCRIPT
chmod +x "$tmp/gitbin/git"
for mode in echec vide wt; do
  une_image_perimee; remise; PATH="$tmp/gitbin:$PATH" FAUX_GIT=$mode lance up
  abstention "clé d'une branche non calculée" "liste des branches ou des worktrees illisible ou vide (faux git : $mode)"
done
# revue Opus 3.1, constat 7 : verrou des places tenu par un autre (récent) : « places indisponibles » ; retiré en tâche de fond dès que la ligne d'abstention
# paraît (attente bornée à 60 s, sans délai fixe) pour que le passage de up ne l'attende pas
mkdir -p "$PMZILLA_LAB_DATA/ci/verrou-places"
une_image_perimee; remise
( for _ in $(seq 600); do grep -qF 'images non nettoyées (places indisponibles)' "$tmp/s" 2>/dev/null && break; sleep 0.1; done; rmdir "$PMZILLA_LAB_DATA/ci/verrou-places" 2>/dev/null ) & attente_verrou=$!
lance up
wait "$attente_verrou"
abstention "places indisponibles" "verrou des places tenu par un autre"
# revue Opus 3.1, constat 7 : un verrou de fin périmé (processus mort) est dit et ignoré par up, et ne retient pas le nettoyage
mkdir -p "$verrou"; sleep 0 & mort_v=$!; wait "$mort_v"
echo "$mort_v" > "$verrou/pid"; date +%s > "$verrou/debut"; echo "feat/autre" > "$verrou/branche"; echo "jeton-perime-x" > "$verrou/jeton"
une_image_perimee; remise; lance up
verifie "ci_local nettoyage : verrou de fin périmé : dit et ignoré, l'image sans branche est retirée, bilan « 1 supprimée(s), 1 gardée(s) », up au bout (code 0)" "$([ $code -eq 0 ] && grep -qxF 'ci_local : verrou de fin périmé, ignoré' "$tmp/s" && grep -qxF "ci_local : image supprimée (clé ${STALE:0:12})" "$tmp/s" && grep -qxF 'ci_local : nettoyage des images : 1 supprimée(s), 1 gardée(s)' "$tmp/s" && ! grep -q "^$STALE " "$FX/images" && [ "$(n_appels '^docker run')" -eq 1 ]; echo $?)"
rm -rf "$verrou"
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file" "$PMZILLA_LAB_DATA/ci/verrou-places"
depot=$depot_avant; ARBRE_MAIN=$arbre_avant

# --- médianes du Mac passées au conteneur (change slow-suites-split, S1 ; R-20261119-05, R-20261119-06)
depot_s1=$depot; arbre_s1=$ARBRE_MAIN
nouveau_depot
: > "$FX/images"; construire_image
lacher_places
rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file"
export CI_LOCAL_VERDICTS="$tmp/verdicts-s1"; : > "$CI_LOCAL_VERDICTS"
export CI_LOCAL_PREUVES="$tmp/preuves-s1"; : > "$CI_LOCAL_PREUVES"
export CI_LOCAL_PREUVES_INDEX="$tmp/preuves-index-s1"; : > "$CI_LOCAL_PREUVES_INDEX"
ligne_duree() { printf 'd\tid\tcomplet\tespace\t%s\t%s\t%s\t1\tok\t-\n' "$1" "$2" "$3"; }
{ ligne_duree alpha python 30.0; ligne_duree alpha python 50.0; ligne_duree alpha python 40.0; ligne_duree beta shell 12.0; } > "$tmp/durees-s1.tsv"
cksum_durees=$(cksum < "$tmp/durees-s1.tsv")
etat_s1=$(etat_depot)
rm -f "$FX/interieur" "$FX/medianes"
remise; CI_LOCAL_DUREES="$tmp/durees-s1.tsv" FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local médianes : passage complet avec des durées lisibles : code 0, la ligne dit « médianes du Mac transmises au conteneur (2 suites) »" "$([ $code -eq 0 ] && grep -qxF 'ci_local : médianes du Mac transmises au conteneur (2 suites)' "$tmp/s"; echo $?)"
verifie "ci_local médianes : les médianes du Mac (suite_order.py : médiane 40.0 de alpha, 12.0 de beta) arrivent au conteneur par --env CI_MEDIANES, une ligne par suite" "$([ "$(cat "$FX/medianes" 2>/dev/null)" = "alpha:python${TAB}40.0
beta:shell${TAB}12.0" ]; echo $?)"
verifie "ci_local médianes : le fichier des durées du Mac n'est pas modifié, aucun fichier suivi ni référence changés, rien d'ajouté à l'extraction" "$([ "$(cksum < "$tmp/durees-s1.tsv")" = "$cksum_durees" ] && [ "$(etat_depot)" = "$etat_s1" ] && [ -z "$(git -C "$depot" status --porcelain)" ]; echo $?)"
rm -f "$tmp/durees-conteneur.tsv"
verifie "ci_local médianes : le texte intérieur commence par une ligne qui écrit le fichier des durées du conteneur ; jouée, elle donne à suite_order.py les mêmes médianes que sur le Mac" "$(prefixe=$(head -1 "$FX/interieur"); CI_MEDIANES=$(cat "$FX/medianes") RUN_ALL_DURATIONS="$tmp/durees-conteneur.tsv" bash -c "$prefixe" && [ "$(python3 -I -B "$racine/tools/suite_order.py" --durations "$tmp/durees-conteneur.tsv")" = "$(python3 -I -B "$racine/tools/suite_order.py" --durations "$tmp/durees-s1.tsv")" ]; echo $?)"
remise; rm -f "$FX/interieur" "$FX/medianes"; CI_LOCAL_DUREES="$tmp/durees-s1.tsv" FAUX_PASSAGE=rejeu_vert lance run --index alpha
verifie "ci_local médianes : « run --index <suite> » les transmet aussi (même ligne, même variable)" "$([ $code -eq 0 ] && grep -qxF 'ci_local : médianes du Mac transmises au conteneur (2 suites)' "$tmp/s" && [ "$(cat "$FX/medianes" 2>/dev/null)" = "alpha:python${TAB}40.0
beta:shell${TAB}12.0" ] && head -1 "$FX/interieur" | grep -qF 'RUN_ALL_DURATIONS'; echo $?)"
remise; rm -f "$FX/interieur" "$FX/medianes"; CI_LOCAL_DUREES="$tmp/absent-s1.tsv" FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local médianes : fichier des durées absent : code 0, une ligne « médianes du Mac non transmises », ni variable ni préfixe dans le conteneur (ordre déclaré)" "$([ $code -eq 0 ] && grep -Eq '^ci_local : médianes du Mac non transmises \(fichier des durées absent\)' "$tmp/s" && [ ! -e "$FX/medianes" ] && ! grep -q 'CI_MEDIANES' "$FAUX_LOG"; echo $?)"
printf 'ceci\nn est pas\tun fichier de durees\n' > "$tmp/durees-illisible.tsv"
remise; rm -f "$FX/interieur" "$FX/medianes"; CI_LOCAL_DUREES="$tmp/durees-illisible.tsv" FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local médianes : fichier illisible (aucune ligne utile) : code 0 sans échec, une ligne « médianes du Mac non transmises », ni variable ni préfixe dans le conteneur" "$([ $code -eq 0 ] && grep -Eq '^ci_local : médianes du Mac non transmises \(durées illisibles ou sans mesure\)' "$tmp/s" && [ ! -e "$FX/medianes" ] && ! grep -q 'CI_MEDIANES' "$FAUX_LOG"; echo $?)"
: > "$tmp/durees-vide.tsv"
remise; rm -f "$FX/interieur" "$FX/medianes"; CI_LOCAL_DUREES="$tmp/durees-vide.tsv" FAUX_PASSAGE=rejeu_vert lance run --index alpha
verifie "ci_local médianes : fichier vide, run --index : code 0, même ligne de repli, rien dans le conteneur" "$([ $code -eq 0 ] && grep -Eq '^ci_local : médianes du Mac non transmises' "$tmp/s" && [ ! -e "$FX/medianes" ] && ! grep -q 'CI_MEDIANES' "$FAUX_LOG"; echo $?)"
mkdir -p "$PMZILLA_LAB_DATA/mesures"; cp "$tmp/durees-s1.tsv" "$PMZILLA_LAB_DATA/mesures/run_all-durees.tsv"
remise; rm -f "$FX/interieur" "$FX/medianes"; FAUX_PASSAGE=phases_e2e lance run
verifie "ci_local médianes : faux Docker sans CI_LOCAL_DUREES : le dossier de données n'est pas lu, repli sur l'ordre déclaré, code 0" "$([ $code -eq 0 ] && grep -Eq '^ci_local : médianes du Mac non transmises \(aucun fichier des durées désigné\)' "$tmp/s" && [ ! -e "$FX/medianes" ]; echo $?)"
rm -rf "$PMZILLA_LAB_DATA/mesures"
verifie "ci_local médianes : l'en-tête décrit CI_MEDIANES, CI_LOCAL_DUREES, « Remplace » et « Retrait »" "$(grep -qF 'CI_MEDIANES' "$SCRIPT" && grep -qF 'CI_LOCAL_DUREES' "$SCRIPT" && grep -qF 'Remplace : le fichier des durées vide du conteneur' "$SCRIPT" && grep -qF 'Retrait : permanent, tant que le conteneur ne reçoit pas ses durées autrement' "$SCRIPT"; echo $?)"
unset CI_LOCAL_PREUVES CI_LOCAL_PREUVES_INDEX
depot=$depot_s1; ARBRE_MAIN=$arbre_s1

# --- cle (R-20261103-6, Q9) : lecture seule, lue par le contrôle ci-container de tools/doctor.py ; en dernier, car le test change ci/Dockerfile (donc la clé)
echo "RUN true # cle" >> "$depot/ci/Dockerfile"; commit_depot "cle"
remise; lance cle
verifie "ci_local cle : aucune image de la clé : code 5, phrase avec la clé courte et la commande de construction, aucun conteneur ni construction" "$([ $code -eq 5 ] && grep -Eq '^ci_local : image de la clé [0-9a-f]{12} absente \(lancer : .*bash tools/ci_local.sh up\)$' "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
construire_image
remise; lance cle
verifie "ci_local cle : image de la clé présente : code 0, « image de la clé <clé courte> présente », aucun conteneur ni construction" "$([ $code -eq 0 ] && grep -Eq '^ci_local : image de la clé [0-9a-f]{12} présente$' "$tmp/s" && [ "$(n_appels 'docker run')" -eq 0 ] && [ "$(n_appels 'docker build')" -eq 0 ] && [ "$(n_appels 'docker create')" -eq 0 ]; echo $?)"
remise; FAUX_DOCKER_ARRETE=1 lance cle
verifie "ci_local cle : Docker ne répond pas : code 3, phrase de D2" "$([ $code -eq 3 ] && grep -qxF "ci_local : Docker ne répond pas ; rien n'est lancé (colima status)" "$tmp/s"; echo $?)"
remise; lance cle x
verifie "ci_local cle : un argument en trop est un usage refusé (code 2), aucun appel à Docker" "$([ $code -eq 2 ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; CLAUDECODE=1 lance cle
verifie "ci_local cle : permis en session (lecture seule), comme places" "$([ $code -eq 0 ]; echo $?)"

# --- cle --commit <commit> (change train-proof-time-type-matrix, C6, design I8, tâche 4.3) : la clé d'image d'un commit nommé, lecture seule, sans Docker ni image ; une ligne « clé <64 hex> » ;
# codes 0, 4 (arbre introuvable), 2 (usage). Rouge avant le code : `cle` n'accepte qu'un argument (usage, code 2).
hex64='^clé [0-9a-f]{64}$'
cle_de() { ( cd "$depot" && git rev-parse HEAD ); }
base_cle=$(cle_de)
avant=$(etat_depot)
remise; FAUX_DOCKER_ARRETE=1 lance cle --commit HEAD
verifie "ci_local cle --commit : une ligne « clé <64 hex> » seule, code 0, même Docker arrêté, aucun appel à Docker, rien d'écrit dans le dépôt" "$([ $code -eq 0 ] && [ "$(wc -l < "$tmp/s" | tr -d ' ')" -eq 1 ] && grep -Eq "$hex64" "$tmp/s" && [ ! -s "$FAUX_LOG" ] && [ "$(etat_depot)" = "$avant" ]; echo $?)"
cle_head=$(sed -n 's/^clé //p' "$tmp/s")
remise; lance cle --commit "$base_cle"
verifie "ci_local cle --commit : un sha complet donne la même clé que HEAD, aucun appel à Docker" "$([ $code -eq 0 ] && [ "$(sed -n 's/^clé //p' "$tmp/s")" = "$cle_head" ] && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; construire_image
cle_run=$(tail -n 1 "$FX/images" | cut -d' ' -f1)
verifie "ci_local cle --commit : la clé imprimée est celle que build (donc run) calcule pour le même commit" "$([ -n "$cle_run" ] && [ "$cle_run" = "$cle_head" ]; echo $?)"
mkdir -p "$depot/tools"; printf '# /// script\n# dependencies = ["a"]\n# ///\nx = 1\n' > "$depot/tools/x.py"; commit_depot "bloc a"
bloc_a=$(cle_de)
printf '# /// script\n# dependencies = ["a", "b"]\n# ///\nx = 1\n' > "$depot/tools/x.py"; commit_depot "bloc b"
bloc_b=$(cle_de)
printf '# /// script\n# dependencies = ["a", "b"]\n# ///\nx = 2\n' > "$depot/tools/x.py"; commit_depot "corps"
corps=$(cle_de)
remise; lance cle --commit "$bloc_a"; k_a=$(sed -n 's/^clé //p' "$tmp/s")
remise; lance cle --commit "$bloc_b"; k_b=$(sed -n 's/^clé //p' "$tmp/s")
remise; lance cle --commit "$corps"; k_c=$(sed -n 's/^clé //p' "$tmp/s")
verifie "ci_local cle --commit : un bloc « # /// script » modifié dans tools/x.py change la clé, que nulle règle de chemin ne voit" "$([ -n "$k_a" ] && [ -n "$k_b" ] && [ "$k_a" != "$k_b" ] && [ "$k_a" != "$cle_head" ]; echo $?)"
verifie "ci_local cle --commit : un corps modifié sous le même bloc ne change pas la clé" "$([ -n "$k_c" ] && [ "$k_c" = "$k_b" ]; echo $?)"
remise; lance cle --commit "$bloc_a~1"
verifie "ci_local cle --commit : un commit autre que HEAD est lu (la clé du parent du commit « bloc a » est celle de HEAD avant lui)" "$([ $code -eq 0 ] && [ "$(sed -n 's/^clé //p' "$tmp/s")" = "$cle_head" ]; echo $?)"
for inconnu in 0000000000000000000000000000000000000000 branche-qui-n-existe-pas; do
  remise; lance cle --commit "$inconnu"
  verifie "ci_local cle --commit $inconnu : arbre introuvable, code 4, aucune clé imprimée, aucun appel à Docker" "$([ $code -eq 4 ] && grep -q 'arbre introuvable' "$tmp/s" && ! grep -q '^clé ' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
for forme in "--commit" "--commit HEAD HEAD" "--autre HEAD" "HEAD --commit" "--commit -x"; do
  remise; lance cle $forme
  verifie "ci_local cle $forme : usage refusé (code 2), aucune clé imprimée, aucun appel à Docker" "$([ $code -eq 2 ] && ! grep -q '^clé ' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
done
remise; CLAUDECODE=1 lance cle --commit HEAD
verifie "ci_local cle --commit : permis en session (lecture seule), comme cle" "$([ $code -eq 0 ] && grep -Eq "$hex64" "$tmp/s"; echo $?)"
remise; lance cle
verifie "ci_local cle sans --commit : inchangé (HEAD, Docker interrogé, phrase « image de la clé … »)" "$( { [ $code -eq 0 ] || [ $code -eq 5 ]; } && grep -Eq 'image de la clé [0-9a-f]{12} (présente|absente)' "$tmp/s" && [ "$(n_appels 'docker info')" -ge 1 ]; echo $?)"

# --- fix/outils-figes-delai (revue d'Argus sur d0ae98ac2) : la borne de --delai-suite se lit dans tests/run_all.sh du dépôt (DELAI_DEFAUT), pas par le repli de 1200
# Le faux lanceur porte DELAI_DEFAUT=1000 : la borne est 2000 ; 2001 refusé, 2000 admis (rouge tant que borne_delai_suite est appelée avant que RACINE_DEPOT soit posée)
nouveau_depot
printf '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml}"\nDELAI_DEFAUT=1000   # faux défaut du test\n' > "$depot/tests/run_all.sh"
( cd "$depot" && git add -A && git commit -q -m "faux lanceur à défaut 1000" )
remise; FAUX_PASSAGE=rejeu_vert lance run --delai-suite 2001 --travail alpha
verifie "ci_local --delai-suite 2001 avec DELAI_DEFAUT=1000 dans le lanceur du dépôt : refusé (code 2, usage de l'option), aucun appel à Docker" "$([ $code -eq 2 ] && grep -q -- '--delai-suite' "$tmp/s" && [ ! -s "$FAUX_LOG" ]; echo $?)"
remise; FAUX_PASSAGE=rejeu_vert lance run --delai-suite 2000 --travail alpha
verifie "ci_local --delai-suite 2000 avec DELAI_DEFAUT=1000 (le double du défaut lu) : admis, le conteneur reçoit RUN_ALL_SUITE_TIMEOUT=2000" "$([ $code -eq 0 ] && cible_run | grep -q 'RUN_ALL_SUITE_TIMEOUT=2000'; echo $?)"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
