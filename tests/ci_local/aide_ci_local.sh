# Aide commune des quatre suites shell découpées de tests/ci_local/test_ci_local.sh (change workflow-pruning, design E-D9, R-20261204-16) : à sourcer, jamais lancée seule.
# Elle porte les fixtures partagées : faux Docker et faux Colima qui journalisent leurs arguments, faux dossier de données, dépôts Git temporaires (nouveau_depot, lance, construire_image),
# faux client de la garde « base en trust », faux arbres de ci/passage.sh, aides de places et d'attente. Aucune vraie image, aucun conteneur, aucun réseau.
# Chaque suite qui la source définit ses propres compteurs de fin (ok, ko). Remplace : le bloc de tête de l'ancien test_ci_local.sh. Retrait : avec le découpage.
set -u
racine="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$racine/tools/ci_local.sh"
tmp=$(mktemp -d) || exit 1
trap 'chmod -R u+w "$tmp" 2>/dev/null; rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin" "$tmp/t"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi
}

export FX="$tmp/fx"; mkdir -p "$FX"
export FAUX_LOG="$tmp/log"; : > "$FAUX_LOG"
TAB=$(printf '\t')

# Faux Docker : une ligne de journal par appel ; images connues dans $FX/images (« <clé> <clé de base> ») ; « run » garde l'archive reçue
# sur l'entrée, puis imprime une fausse sortie du lanceur selon FAUX_PASSAGE (vert, rouge, sans_verdict, interrompre, long : run de 6 s
# que le faux « rm » arrête) ; FAUX_CREATE_LONG=1 : « create » attend 6 s après avoir lu le fichier d'environnement (R-20261105-12).
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
echo "docker $*" >> "$FAUX_LOG"
case "${1:-}" in
  info) [ "${FAUX_DOCKER_ARRETE:-0}" = "1" ] && exit 1; [ -n "${FAUX_INFO:-}" ] && echo "$FAUX_INFO"; exit 0 ;;
  image)
    # « image rm pmzilla-ci:<clé> » (ci-local-image-prune, D2) : journalisé ; retire la clé de $FX/images ; refusé pour une clé de FAUX_IMAGES_UTILISEES
    if [ "${2:-}" = rm ]; then
      cle=${3#pmzilla-ci:}
      case " ${FAUX_IMAGES_UTILISEES:-} " in *" $cle "*) echo "Error: image is being used by a container" >&2; exit 1 ;; esac
      grep -v "^$cle " "$FX/images" > "$FX/images.tmp"; mv "$FX/images.tmp" "$FX/images"; exit 0
    fi
    [ "${2:-}" = inspect ] || exit 0
    case "${3:-}" in
      pmzilla-ci:*) ;;
      # image de la base (change ci-local-runner, D11) : connue sauf FAUX_BASE_ABSENTE=1 ; FAUX_BASE_CONNUE=<image> : seule celle-ci est connue
      # (change ci-local-base-image-from-tree, D2 : prouve l'absence de repli vers l'image du dépôt de l'outil)
      *) [ "${FAUX_BASE_ABSENTE:-0}" = "1" ] && exit 1
         [ -n "${FAUX_BASE_CONNUE:-}" ] && { [ "${3:-}" = "$FAUX_BASE_CONNUE" ]; exit $?; }
         exit 0 ;;
    esac
    cle=${3#pmzilla-ci:}
    grep -q "^$cle " "$FX/images" 2>/dev/null; exit $? ;;
  create)   # base du passage (change ci-local-runner, D1) : garde le fichier d'environnement tel qu'il est AU MOMENT de la création
    envf=""; prec=""
    for a in "$@"; do [ "$prec" = --env-file ] && envf=$a; prec=$a; done
    if [ -n "$envf" ]; then
      cp "$envf" "$FX/envfile"; echo "$envf" > "$FX/envfile.chemin"
      { stat -f %Lp "$envf" 2>/dev/null || stat -c %a "$envf"; } > "$FX/envfile.mode"
    fi
    # Création longue (écart 2 de la revue 4.1) : le test interrompt le script PENDANT « docker create » (le faux client est arrêté avec lui, comme un Ctrl-C).
    if [ "${FAUX_CREATE_LONG:-0}" = "1" ]; then echo $$ > "$FX/create.pid"; touch "$FX/create-en-cours"; sleep 6; fi
    [ "${FAUX_CREATE_ECHEC:-0}" = "1" ] && exit 1
    exit 0 ;;
  start) exit 0 ;;
  images)
    # « images --filter reference=pmzilla-ci --format {{.Tag}} » (ci-local-image-prune, D2) : une étiquette par ligne, les clés de $FX/images puis
    # les étiquettes de FAUX_TAGS_EXTRA ; FAUX_IMAGES_ECHEC=1 : la liste échoue
    if printf '%s ' "$@" | grep -q 'reference=pmzilla-ci '; then
      [ "${FAUX_IMAGES_ECHEC:-0}" = "1" ] && exit 1
      [ -f "$FX/images" ] && cut -d' ' -f1 "$FX/images"
      for t in ${FAUX_TAGS_EXTRA:-}; do echo "$t"; done
      exit 0
    fi
    base=""; for a in "$@"; do case "$a" in label=pmzilla.ci.base=*) base=${a#label=pmzilla.ci.base=} ;; esac; done
    grep -q " $base\$" "$FX/images" 2>/dev/null && echo "id-image"; exit 0 ;;
  build)
    cat > "$FX/contexte.tar"
    [ "${FAUX_BUILD_ECHEC:-0}" = "1" ] && { echo "échec de construction" >&2; exit 1; }
    cle=""; base=""; prec=""
    for a in "$@"; do
      case "$prec" in --tag) cle=${a#pmzilla-ci:} ;; --label) case "$a" in pmzilla.ci.base=*) base=${a#pmzilla.ci.base=} ;; esac ;; esac
      prec=$a
    done
    echo "$cle $base" >> "$FX/images"; exit 0 ;;
  run)
    cat > "$FX/archive.tar"
    printf '%s' "${PMZILLA_LAB_DB_PASSWORD:-}" > "$FX/mdp-suites"   # ce que le processus docker reçoit dans SON environnement
    # S1 (R-20261119-05) : le texte intérieur (argument de bash -c) et les médianes passées par --env CI_MEDIANES=…, gardés tels quels
    prec=""
    for a in "$@"; do
      [ "$prec" = -c ] && printf '%s' "$a" > "$FX/interieur"
      [ "$prec" = --env ] && case "$a" in CI_MEDIANES=*) printf '%s' "${a#CI_MEDIANES=}" > "$FX/medianes" ;; esac
      prec=$a
    done
    case "${FAUX_PASSAGE:-vert}" in
      vert)
        echo "run_all : suites propres au Mac non lancées : 2 (finish_branch:shell hooks:shell)"
        echo "alpha                      3 tests · OK · 0,1 s"
        echo "beta                       2 tests · OK · 0,1 s"
        echo "Tests sautés : 0 (suites Python 0, branches shell 0)"
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        exit 0 ;;
      rouge)
        echo "run_all : suites propres au Mac non lancées : 2 (finish_branch:shell hooks:shell)"
        echo "alpha                      3 tests · OK · 0,1 s"
        echo "beta                       2 tests · ÉCHEC (code 1) : /home/node/arbre/tests/beta trace · 0,1 s"
        echo "TOTAL : 5 tests dans 2 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"
        exit 1 ;;
      phases)
        echo "run_all : suites propres au Mac non lancées : 2 (finish_branch:shell hooks:shell)"
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "ci_passage : mémoire au plus : ${FAUX_MEM:-812 Mio}"
        exit 0 ;;
      phases_rouge)
        echo "TOTAL : 5 tests dans 2 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"
        echo "ci_passage : phase portable : rouge · 4 s : beta"
        exit 1 ;;
      phases_base)   # tranche 1 : phases portable et base vertes (la ligne TOTAL de la phase portable vient la première)
        echo "run_all : suites propres au Mac non lancées : 2 (finish_branch:shell hooks:shell)"
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "TOTAL : 1 tests dans 1 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : suites propres au Mac non lancées en phase base : 1 (posture_evals)"
        echo "ci_passage : phase base : verte · 9 s"
        echo "ci_passage : mémoire au plus : 900 Mio"
        exit 0 ;;
      phases_base_rouge)
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "TOTAL : 1 tests dans 1 suites · 1 suite(s) en échec : flow_store · durée totale 1,0 s"
        echo "ci_passage : phase base : rouge · 9 s : flow_store"
        exit 1 ;;
      phases_e2e)   # tranche 2 : les trois phases vertes (ajout de cas, aucun cas existant changé)
        echo "run_all : suites propres au Mac non lancées : 2 (finish_branch:shell hooks:shell)"
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "ci_passage : phase base : verte · 9 s"
        echo "ci_passage : phase e2e : verte · 20 s"
        echo "ci_passage : mémoire au plus : 900 Mio"
        exit 0 ;;
      phases_e2e_rouge)
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "ci_passage : phase base : verte · 9 s"
        echo "ci_passage : phase e2e : rouge · 20 s : passe"
        exit 1 ;;
      phases_e2e_non_lancee)
        echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
        echo "ci_passage : phase portable : verte · 4 s"
        echo "ci_passage : phase base : verte · 9 s"
        echo "ci_passage : phase e2e : non lancée (étapes de bout en bout absentes du script intérieur)"
        exit 0 ;;
      rejeu_vert) echo "TOTAL : 1 tests dans 1 suites · tous réussis · durée totale 1,0 s"; echo "ci_passage : rejeu : verte · 3 s"; exit 0 ;;
      rejeu_rouge)
        echo "TOTAL : 1 tests dans 1 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"
        echo "ci_passage : rejeu : rouge · 3 s : beta"
        exit 1 ;;
      sans_verdict) echo "erreur avant le lanceur" >&2; exit 125 ;;
      # Le tube du script tourne dans un sous-shell d'arrière-plan (écart 1 de la revue 4.1) : le signal va à chaque ancêtre proche qui est ci_local.sh
      # (le sous-shell ignore INT, le script a son trap) ; jamais au shell du test.
      interrompre) p=$PPID
        for _ in 1 2; do
          ps -o command= -p "$p" 2>/dev/null | grep -q 'tools/ci_local\.sh' && kill -INT "$p" 2>/dev/null
          p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' '); [ -n "$p" ] || break
        done
        sleep 1; exit 130 ;;
      # Passage long (écart 1) : tant que « docker rm » ne l'a pas arrêté, il va à sa fin naturelle (marque run-fini) au bout de 6 s.
      long) echo $$ > "$FX/run.pid"; touch "$FX/run-en-cours"; sleep 6; echo fini > "$FX/run-fini"; exit 0 ;;
    esac ;;
  rm) if [ -f "$FX/run.pid" ]; then kill "$(cat "$FX/run.pid")" 2>/dev/null; rm -f "$FX/run.pid"; fi; exit 0 ;;
esac
exit 0
SCRIPT
# Faux Colima : « status » réussit sauf avec FAUX_COLIMA_ARRETE=1 ; « start » est journalisé.
cat > "$bin/colima" <<'SCRIPT'
#!/bin/bash
echo "colima $*" >> "$FAUX_LOG"
[ "${1:-}" = status ] && [ "${FAUX_COLIMA_ARRETE:-0}" = "1" ] && exit 1
# « ssh -- df -Pk <dossier> » (ci-local-image-prune, D4) : une sortie de df dont les Kio libres (champ 4) viennent de FAUX_DF_KIO, par défaut au-dessus
# du seuil de 15 Gio (aucun cas existant ne change) ; FAUX_DF_ECHEC=1 : la mesure échoue.
if [ "${1:-}" = ssh ]; then
  [ "${FAUX_DF_ECHEC:-0}" = "1" ] && exit 1
  echo "Filesystem     1024-blocks      Used Available Capacity Mounted on"
  echo "/dev/vda1        100000000  50000000 ${FAUX_DF_KIO-50000000}      50% ${5:-/var/lib/docker}"
fi
exit 0
SCRIPT
chmod +x "$bin/docker" "$bin/colima"
export PATH="$bin:$PATH"
export CI_LOCAL_DOCKER="$bin/docker" CI_LOCAL_COLIMA="$bin/colima"
export PMZILLA_LAB_DATA="$tmp/donnees"; mkdir -p "$PMZILLA_LAB_DATA"
export TMPDIR="$tmp/t"
export GIT_CONFIG_GLOBAL="$tmp/gitconfig" GIT_CONFIG_NOSYSTEM=1
: > "$GIT_CONFIG_GLOBAL"
export GIT_AUTHOR_NAME=essai GIT_AUTHOR_EMAIL=essai@exemple.invalid GIT_COMMITTER_NAME=essai GIT_COMMITTER_EMAIL=essai@exemple.invalid
unset CI_LOCAL_VERDICTS FINISH_LOCK_TOKEN FAUX_PASSAGE FAUX_DOCKER_ARRETE FAUX_BUILD_ECHEC FAUX_COLIMA_ARRETE DBTEST_PORT FAUX_INFO FAUX_MEM FAUX_PEAK FAUX_UNAME CLAUDECODE FAUX_DF_KIO FAUX_DF_ECHEC FAUX_IMAGES_UTILISEES FAUX_TAGS_EXTRA FAUX_IMAGES_ECHEC
# R-20261118-12 : `up` ne démarre Colima que si le profil du lab existe (le fichier colima.yaml du profil « default », écrit par `colima start` à la création et retiré par
# `colima delete`) ; lire un fichier ne lance pas Colima, ce que la commande `colima list` ferait. CI_LOCAL_COLIMA_PROFIL le désigne dans ces tests (les cas de la détection par
# défaut le vident et posent HOME) ; les cas existants le trouvent, donc aucun ne change de chemin.
export CI_LOCAL_COLIMA_PROFIL="$tmp/profil-colima.yaml"; : > "$CI_LOCAL_COLIMA_PROFIL"

# Image de la base du dépôt de l'outil (change ci-local-base-image-from-tree) : valeur par défaut du docker-compose.yml des dépôts de test.
image_outil=$(grep -E '^[[:space:]]+image:' "$racine/docker-compose.yml" | head -1 | sed -E 's/^[[:space:]]+image:[[:space:]]*//; s/["[:space:]]//g')

# Dépôt temporaire : les entrées de la clé d'image (ci/Dockerfile, entrées CI de l'inventaire, .python-version, DEPS du lanceur).
n_depot=0
nouveau_depot() {
  n_depot=$((n_depot+1)); depot="$tmp/depot$n_depot"; mkdir -p "$depot"
  ( cd "$depot" && git init -q && git checkout -q -b main
    mkdir -p ci docs/pmzilla tests
    printf 'FROM node:26-slim@sha256:%s\n' "$(printf 'b%.0s' $(seq 64))" > ci/Dockerfile
    printf 'components:\n  - {name: library/node, kind: docker-image, pinned_in: CI Dockerfile, upstream: Docker Hub tags, procedure: Update the CI image}\n' > docs/pmzilla/composants.yaml
    echo "3.14" > .python-version
    printf '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml}"\n' > tests/run_all.sh
    printf 'local.txt\n' > .gitignore
    echo "a" > a.txt
    # change ci-local-base-image-from-tree : l'image de la base est lue dans l'arbre prouvé, qui doit donc porter son docker-compose.yml
    printf 'services:\n  db:\n    image: %s\n' "$image_outil" > docker-compose.yml   # même image que le dépôt de l'outil par défaut : les cas existants restent inchangés
    git add -A && git commit -q -m "départ" )
  ARBRE_MAIN=$(git -C "$depot" rev-parse 'main^{tree}')
}
commit_depot() { # message : commit de tout ce qui a changé
  ( cd "$depot" && git add -A && git commit -q -m "$1" )
}
remise() { : > "$FAUX_LOG"; rm -f "$FX/archive.tar" "$FX/contexte.tar"; }
lance() { # lance le script dans le dépôt courant ; sortie et erreurs dans $tmp/s, code dans $code
  ( cd "$depot" && bash "$SCRIPT" "$@" ) > "$tmp/s" 2>&1; code=$?
}
# Relais qui rétablit SIGINT par défaut avant bash (même raison que tests/db_scripts/test_dbtest.sh, #242).
lance_relais() {
  ( cd "$depot" && python3 -I -B -c 'import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); os.execvp("bash", ["bash"] + sys.argv[1:])' "$SCRIPT" "$@" ) > "$tmp/s" 2>&1; code=$?
}
construire_image() { # image du sommet de main, par le script lui-même (faux Docker)
  ( cd "$depot" && bash "$SCRIPT" build ) > "$tmp/b" 2>&1
}
n_appels() { grep -c -- "$1" "$FAUX_LOG"; }
derniere() { tail -1 "$tmp/s"; }
droits() { stat -f %Lp "$1" 2>/dev/null || stat -c %a "$1" 2>/dev/null; }

# --- aide et usage (D1, D2 code 2)
faux_mdp="mdp-"'appelant-x'   # fabriqué à l'exécution : aucun littéral pour la garde des secrets
DOCKERFILE="$racine/ci/Dockerfile"
PASSAGE="$racine/ci/passage.sh"   # le script intérieur a quitté ci_local.sh pour ci/passage.sh (D2, R-20261101-59) : ces assertions le lisent là
fp="$tmp/fauxp"; mkdir -p "$fp" "$tmp/arbre-p/tests"
cat > "$fp/uname" <<'SCRIPT'
#!/bin/bash
echo "${FAUX_UNAME:-Linux}"
SCRIPT
cat > "$fp/cat" <<'SCRIPT'
#!/bin/bash
if [ "${1:-}" = /sys/fs/cgroup/memory.peak ]; then [ -n "${FAUX_PEAK:-}" ] && { echo "$FAUX_PEAK"; exit 0; }; exit 1; fi
exec /bin/cat "$@"
SCRIPT
cat > "$tmp/arbre-p/tests/run_all.sh" <<'SCRIPT'
#!/bin/bash
echo "RUN_ALL_JOBS=${RUN_ALL_JOBS:-}"
echo "ARGS=$*"
echo "suite $*" >> "${FAUX_ORDRE:-/dev/null}"
if [ "${FAUX_ROUGE:-0}" = 2 ]; then echo "run_all : option inconnue : $1" >&2; exit 2; fi
if [ "${FAUX_ROUGE:-0}" = 3 ]; then echo "alpha 3 tests · OK"; exit 0; fi
if [ "${FAUX_ROUGE:-0}" = 1 ]; then echo "TOTAL : 5 tests dans 2 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"; exit 1; fi
echo "TOTAL : 5 tests dans 2 suites · tous réussis · durée totale 1,0 s"
SCRIPT
# Amendement R-20261101-109 (Q206) : arbre-p reçoit tools/dbtest.sh, tests/suites_mac.txt et les faux python3 et sleep (aucune sonde du vrai port 55432 du Mac), pour que les cas de code 0 restent verts avec la phase base.
mkdir -p "$tmp/arbre-p/tools"; cp "$racine/tools/dbtest.sh" "$tmp/arbre-p/tools/dbtest.sh"; cp "$racine/tests/suites_mac.txt" "$tmp/arbre-p/tests/suites_mac.txt"
printf '#!/bin/bash\nexit 0\n' > "$fp/python3"; printf '#!/bin/bash\nexit 0\n' > "$fp/sleep"
chmod +x "$fp/uname" "$fp/cat" "$fp/python3" "$fp/sleep"
tar -cf "$tmp/arbre-p.tar" -C "$tmp/arbre-p" tests tools
# Q269 (R-20261101-129) : faux client de la garde « base en trust » de ci/passage.sh. Par défaut il REFUSE (la base authentifie) et note le mot de passe
# faux reçu ; FAUX_TRUST=1 le fait ACCEPTER (base en trust). Posé pour tous les passages de ce fichier : aucun ne tente un vrai client.
mkdir -p "$tmp/faux-client"
cat > "$tmp/faux-client/connexion" <<'SCRIPT'
#!/bin/bash
echo "${#CI_MDP_FAUX} ${CI_MDP_FAUX}" >> "${FAUX_CONNEXIONS:-/dev/null}"
echo garde >> "${FAUX_ORDRE:-/dev/null}"
[ "${FAUX_TRUST:-0}" = 1 ] && exit 0
[ -n "${FAUX_CAUSE:-}" ] && { echo "$FAUX_CAUSE"; exit 11; }
exit 10   # refus d'authentification (28P01)
SCRIPT
chmod +x "$tmp/faux-client/connexion"
export CI_CMD_CONNEXION="$tmp/faux-client/connexion"
# Change test-strategy-test-database-mark (design D4) : faux client de la pose de la marque de ci/passage.sh (phase base, après la garde de la base en trust). Il reçoit l'instruction
# SQL dans CI_SQL_MARQUE (jamais le mot de passe dans la sortie), la note dans FAUX_POSES, note « pose » dans FAUX_ORDRE et sort avec FAUX_MARQUE_CODE (0 par défaut). Seam de test :
# CI_CMD_MARQUE remplace le client réel (comme CI_CMD_CONNEXION pour la garde) ; aucune n'est posée dans le conteneur de la CI. Posé pour tous les passages de ce fichier.
cat > "$tmp/faux-client/marque" <<'SCRIPT'
#!/bin/bash
echo "$CI_SQL_MARQUE" >> "${FAUX_POSES:-/dev/null}"
echo pose >> "${FAUX_ORDRE:-/dev/null}"
exit "${FAUX_MARQUE_CODE:-0}"
SCRIPT
chmod +x "$tmp/faux-client/marque"
export CI_CMD_MARQUE="$tmp/faux-client/marque"
HOLDERS=""
tenir_place() { # <k> : la place k est tenue par un processus vivant
  local h
  mkdir -p "$PMZILLA_LAB_DATA/ci/places/$1"
  sleep 120 >/dev/null 2>&1 &
  h=$!
  echo "$h" > "$PMZILLA_LAB_DATA/ci/places/$1/pid"; HOLDERS="$HOLDERS $h"
}
lacher_places() { # tue les tenants et vide places et file
  local h
  for h in $HOLDERS; do kill "$h" 2>/dev/null; wait "$h" 2>/dev/null; done
  HOLDERS=""; rm -rf "$PMZILLA_LAB_DATA/ci/places" "$PMZILLA_LAB_DATA/ci/file" "$PMZILLA_LAB_DATA/ci/verrou-places"
}
attendre_ligne() { # <fichier> <texte fixe> <dixièmes de seconde au plus> : 0 dès que la ligne est là
  local i=0
  while [ "$i" -lt "$3" ]; do
    grep -qF -- "$2" "$1" 2>/dev/null && return 0
    sleep 0.1; i=$((i + 1))
  done
  return 1
}
attendre_fin() { # <pid> <dixièmes de seconde au plus> : le code dans $code (124 si le passage est abandonné et arrêté)
  local i=0
  while kill -0 "$1" 2>/dev/null && [ "$i" -lt "$2" ]; do sleep 0.1; i=$((i + 1)); done
  if kill -0 "$1" 2>/dev/null; then kill -TERM "$1" 2>/dev/null; wait "$1" 2>/dev/null; code=124; else wait "$1"; code=$?; fi
}
lance_borne() { # comme lance, mais abandonné au bout de 10 s (code 124) : un passage qui attend à tort ne bloque pas le test
  ( cd "$depot" && exec bash "$SCRIPT" "$@" ) > "$tmp/s" 2>&1 &
  attendre_fin "$!" 100
}
fq="$tmp/fauxq"; mkdir -p "$fq" "$tmp/arbre-q/tests" "$tmp/arbre-q/tools"
cat > "$fq/python3" <<'SCRIPT'
#!/bin/bash
echo sonde >> "${FAUX_SONDES:-/dev/null}"
[ "${FAUX_BASE_INJOIGNABLE:-0}" = 1 ] && exit 1
exit 0
SCRIPT
cat > "$fq/sleep" <<'SCRIPT'
#!/bin/bash
exit 0
SCRIPT
cat > "$tmp/arbre-q/tests/run_all.sh" <<'SCRIPT'
#!/bin/bash
echo "suite $*" >> "${FAUX_ORDRE:-/dev/null}"
echo "ARGS=$*"
echo "RUN_ALL_JOBS=${RUN_ALL_JOBS:-}"
echo "DBPORT=${DBTEST_PORT:-}/${PMZILLA_LAB_DB_PORT:-}"
echo "MDP=${PMZILLA_LAB_DB_PASSWORD:-absent}"
if [ "$1" = --portable ] && [ "${FAUX_PORTABLE_ROUGE:-0}" = 1 ]; then
  echo "TOTAL : 5 tests dans 2 suites · 1 suite(s) en échec : beta · durée totale 1,0 s"; exit 1
fi
case " ${FAUX_SUITES_ROUGES:-} " in
  *" $1 "*) echo "TOTAL : 1 tests dans 1 suites · 1 suite(s) en échec : $1 · durée totale 1,0 s"; exit 1 ;;
esac
echo "TOTAL : 1 tests dans 1 suites · tous réussis · durée totale 1,0 s"
SCRIPT
chmod +x "$fq/python3" "$fq/sleep"
cp "$racine/tools/dbtest.sh" "$tmp/arbre-q/tools/dbtest.sh"; cp "$racine/tests/suites_mac.txt" "$tmp/arbre-q/tests/suites_mac.txt"
mkdir -p "$tmp/arbre-q/tests/mothra_donnees"; cp "$racine/tests/mothra_donnees/reglages_fictifs.yaml" "$tmp/arbre-q/tests/mothra_donnees/reglages_fictifs.yaml"   # liste fictive du verrou du projet interdit : ms_arbre refuse un arbre qui ne l'a pas
tar -cf "$tmp/arbre-q.tar" -C "$tmp/arbre-q" tests tools
mkdir -p "$tmp/arbre-q0/tests"; cp "$tmp/arbre-q/tests/run_all.sh" "$tmp/arbre-q0/tests/run_all.sh"   # arbre sans tools/dbtest.sh
tar -cf "$tmp/arbre-q0.tar" -C "$tmp/arbre-q0" tests
lance_passage_q() { # <archive> ; variables en préfixe ; sortie dans $tmp/spq, sondes de la base dans $tmp/sondes, code dans $code
  rm -rf "$tmp/hp"; mkdir -p "$tmp/hp"; : > "$tmp/sondes"
  ( cd "$tmp" && HOME="$tmp/hp" FAUX_SONDES="$tmp/sondes" PATH="${PATH_AVANT:+$PATH_AVANT:}$fq:$fp:$PATH" bash "$PASSAGE" < "$1" ) > "$tmp/spq" 2>&1; code=$?
}
pw_q="pw-faux-q"   # valeur témoin du mot de passe de la base, posée par référence (le scanner de secrets ne lit pas une affectation par variable)
