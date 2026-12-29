#!/bin/bash
# PMZilla Lab : script intérieur de la CI locale (change ci-local-runner, design D2, tranches 0 et 1).
#
# Lu par tools/ci_local.sh (bash -c "$(cat ci/passage.sh)", l'archive de l'arbre sur l'entrée) et lancé DANS le conteneur du passage
# seulement : il refuse sur macOS, par le système (uname), sans variable qui lève ce refus.
# Remplace : la chaîne INTERIEUR de tools/ci_local.sh (lignes 263 à 279 avant ce change), déplacée ici telle quelle pour la phase 1 ;
# la phase 2 (base) est neuve. Retrait : permanent, tant que tools/ci_local.sh lance les suites dans un conteneur.
#
# Phases (D2) : 1 portable (bash tests/run_all.sh --portable, aucune variable de base), 2 base (les suites de la liste par défaut de
# tools/dbtest.sh, une seule source lue dans l'arbre testé, moins les suites propres au Mac de tests/suites_mac.txt, contre la base du
# conteneur voisin, sur la boucle locale partagée), 3 e2e (tranche 2, R-20261101-113 : les étapes de tools/e2e_steps.sh, que tools/ci_local.sh
# concatène DEVANT ce texte, lu dans le dépôt de l'outil et non dans l'arbre testé ; migrations, jeu synthétique, rôles, bundle, serveur, passe
# Playwright dans Chromium de l'image). Chaque phase est lancée même après une phase rouge (décision de l'auteur du 23/12) : le verdict reste rouge et chaque rouge a sa ligne.
# Sans les étapes devant ce texte (lancé seul, comme les tests de tranches 0 et 1), la phase e2e n'est pas lancée et le dit : jamais un vert de
# bout en bout. Mode rejeu (Q220) : « --rejeu <suites> » en arguments, après l'extraction : bash tests/run_all.sh <suites>, sans base ni phase base
# ou e2e (les noms passent en arguments du shell, jamais interpolés dans une commande).
# Entrée : l'archive tar de l'arbre testé, sur l'entrée standard. Variables posées par ci_local pour ce conteneur : CI_PASSAGE_CPUS
# (les processeurs du passage ; RUN_ALL_JOBS en est égal, jamais lu dans le système du conteneur) et le mot de passe de SA base. Port de
# la base et repère des suites avec base : posés ici, jamais reçus de l'appelant.
# Lignes écrites (une chacune, avant le code de sortie) :
#   ci_passage : phase <portable|base> : verte · <durée> s
#   ci_passage : phase e2e : verte · <n> tests · <durée> s   (R-20261103-6 : verte seulement si la passe a lancé au moins un test ; « 1 test » au singulier)
#   ci_passage : phase e2e : sans objet (aucune spécification de bout en bout dans l'arbre)   (jamais « verte » ; code inchangé)
#   ci_passage : phase <portable|base> : rouge · <durée> s : <suites en échec>
#   ci_passage : phase e2e : rouge · <durée> s : <cause : migrations, jeu synthétique, rôle des vues, rôle de stockage, construction du bundle,
#                serveur, passe, aucun test lancé, ou navigateur absent>
#   ci_passage : phase e2e : non lancée (étapes de bout en bout absentes du script intérieur)
#   ci_passage : e2e en échec : <test>   ou   ci_passage : e2e en échec : nom illisible   (passe de bout en bout rouge : une ligne par test de la liste « <n> failed », avant la ligne rouge)
#   ci_passage : navigateur absent de l'image (rebaser sur main ou reconstruire l'image)
#   ci_passage : rejeu : verte · <durée> s   ou   ci_passage : rejeu : rouge · <durée> s : <suites en échec>
#   ci_passage : phase base : rouge · <durée> s : mesure du masquage hors de la prédiction (<vue> : <cause>)   (branche de masquage seulement, tâche 8.3 : alerte, jamais une preuve)
#   ci_passage : base du conteneur injoignable au bout de 120 s
#   ci_passage : suites propres au Mac non lancées en phase base : <n> (<noms>)
#   ci_passage : couverture serveur : lignes <X>, branches <Y>, sautés <N>   (phase base, npm run test:coverage de mothra/server ; R-20261102-74)
#   ci_passage : mémoire au plus : <n> Mio   ou   ci_passage : mémoire au plus : non lue
# Code de sortie : celui de la première phase rouge (1 au moins) ; 0 si toutes sont vertes ; 2 sur macOS.
if [ "$(uname -s)" = Darwin ]; then
  echo "ci_passage : réservé au conteneur de la CI locale, rien n'est lancé" >&2
  exit 2
fi
set -e
mkdir -p "$HOME/depot"; cd "$HOME/depot"
tar -xf -
# Version d'atelier (lot 3, commit B0, design D3) : jointe à l'archive par tools/ci_local.sh sous le nom de la version que nomme le commit éprouvé ; posée hors de l'arbre commité, sous $HOME/workshop-versions, avant git init.
if [ -f workshop.version ]; then
  version=$(cat workshop.version)
  if [[ $version =~ ^[0-9a-f]{40}$ ]] && [ -f "ci-workshop-$version.tar" ]; then
    mkdir -p "$HOME/workshop-versions/$version"; tar -xf "ci-workshop-$version.tar" -C "$HOME/workshop-versions/$version"; rm -f "ci-workshop-$version.tar"
  fi
fi
# Branche de masquage (tâche 8.3, D9) : tools/ci_local.sh joint à l'archive celle d'origin/main (ci-origin-main.tar) ; elle est extraite à part, hors de l'arbre commité.
if [ -f ci-origin-main.tar ]; then
  mkdir -p "$HOME/main-tree"; tar -xf ci-origin-main.tar -C "$HOME/main-tree"; rm -f ci-origin-main.tar
fi
# La branche s'appelle main : les gardes qui lisent main (route_r2, garde npm) doivent le trouver dans ce dépôt d'un seul commit.
git init -q -b main
git add -A -f
git -c user.name=ci-local -c user.email=ci-local@exemple.invalid commit -q -m "ci locale"
for d in /opt/ci/npm/*/; do
  n=$(basename "$d")
  [ -d "$n" ] || continue
  for m in $(cd "$d" && find . -name node_modules -type d -prune -print); do
    mkdir -p "$n/$(dirname "$m")"; cp -a "$d/$m" "$n/$m"
  done
done
set +e

cpus=${CI_PASSAGE_CPUS:-}
case "$cpus" in ""|*[!0-9]*|0) cpus=1 ;; esac

# Port de la base du conteneur voisin et repère des suites avec base : UNE définition, écrite ici, pour la phase base et la phase e2e (R-20261101-113).
# Remplace : la chaîne écrite en ligne dans la commande de la phase base. Retrait : permanent, tant que ces deux phases parlent à la même base.
BASE_ENV=(DBTEST_PORT=55432 PMZILLA_LAB_DB_PORT=55432 PMZILLA_LAB_DB_SECURITY_BIN=/usr/bin/false)

# Rejeu (Q220, R-20261101-113) : les suites nommées en arguments (déjà vérifiées par tools/ci_local.sh), sans base ni phase base ou e2e. Une suite
# rouge en phase portable l'est sans base ; la rejouer ici est le même passage, seulement filtré. Remplace : rien. Retrait : avec ci_local.sh run --rejeu.
# Rejeu avec phases (train-proof-time-base-e2e-phases, D4) : « --rejeu [--base <s1,s2,…|toutes>] [--e2e] [<suite> …] ». Avec --base ou --e2e, la phase portable ne lance que les suites nommées (aucune, si aucune n'est
# nommée), puis les phases base et e2e ci-dessous suivent, même après une phase rouge : la base nommée (ou toute la liste par défaut avec « toutes », ou aucune suite : la ligne le dit),
# la couverture du serveur seulement avec la suite mothra ou « toutes », la phase e2e seulement avec --e2e. Sans l'une ni l'autre option, le rejeu est celui d'avant. Remplace : rien. Retrait : avec les options.
PHASES_DEMANDEES=""; BASE_DEMANDEE=""; E2E_DEMANDE=""; REJEU_DEMANDE=""
if [ "${1:-}" = "--rejeu" ]; then
  REJEU_DEMANDE=1
  shift
  while [ $# -gt 0 ]; do
    case "$1" in
      --base) [ $# -ge 2 ] || { echo "ci_passage : --base sans valeur" >&2; exit 2; }
              PHASES_DEMANDEES=1; BASE_DEMANDEE=$2; shift 2 ;;
      --e2e) PHASES_DEMANDEES=1; E2E_DEMANDE=1; shift ;;
      *) break ;;
    esac
  done
fi
if [ -n "$REJEU_DEMANDE" ]; then
  code=0
  if [ -z "$PHASES_DEMANDEES" ] || [ $# -gt 0 ]; then
  sortie=$(mktemp)
  debut=$(date +%s)
  env -u PMZILLA_LAB_DB_PASSWORD RUN_ALL_JOBS=$cpus bash tests/run_all.sh "$@" | tee "$sortie"
  code=${PIPESTATUS[0]}
  duree=$(( $(date +%s) - debut ))
  if [ "$code" -eq 0 ] && grep -aq '^TOTAL : .*· tous réussis ·' "$sortie"; then
    echo "ci_passage : rejeu : verte · $duree s"
  else
    echecs=$(grep -a '^TOTAL : ' "$sortie" | tail -1 | sed -n 's/^TOTAL : .* suite(s) en échec : \(.*\) · durée totale.*/\1/p')
    if [ -z "$echecs" ]; then
      if grep -aq '^TOTAL : ' "$sortie"; then echecs="code $code"; else echecs="aucune ligne TOTAL du lanceur (code $code)"; fi
    fi
    [ "$code" -ne 0 ] || code=1
    echo "ci_passage : rejeu : rouge · $duree s : $echecs"
  fi
  rm -f "$sortie"
  fi
  [ -n "$PHASES_DEMANDEES" ] || exit "$code"
fi

# Phase 1 : portable. Les suites avec base sautent : le mot de passe de la base est retiré de cet environnement, et le repère des suites
# avec base n'y est pas posé.
if [ -z "$PHASES_DEMANDEES" ]; then
sortie=$(mktemp)
debut=$(date +%s)
env -u PMZILLA_LAB_DB_PASSWORD RUN_ALL_JOBS=$cpus bash tests/run_all.sh --portable | tee "$sortie"
code=${PIPESTATUS[0]}
fin=$(date +%s)
duree=$((fin - debut))
if [ "$code" -eq 0 ] && grep -aq '^TOTAL : .*· tous réussis ·' "$sortie"; then
  echo "ci_passage : phase portable : verte · $duree s"
else
  echecs=$(grep -a '^TOTAL : ' "$sortie" | tail -1 | sed -n 's/^TOTAL : .* suite(s) en échec : \(.*\) · durée totale.*/\1/p')
  if [ -z "$echecs" ]; then
    # Désaccord avec le lanceur de l'arbre testé (option inconnue, ligne TOTAL absente) : rouge et bruyant, jamais un vert.
    if grep -aq '^TOTAL : ' "$sortie"; then echecs="code $code"; else echecs="aucune ligne TOTAL du lanceur (code $code)"; fi
  fi
  [ "$code" -ne 0 ] || code=1
  echo "ci_passage : phase portable : rouge · $duree s : $echecs"
fi
rm -f "$sortie"
fi

# Phase 2 : base. Le port et le repère DBTEST_PORT sont ceux de la base du conteneur voisin (boucle locale partagée) ; le mot de passe est
# celui que ci_local a posé pour elle. Une base qui ne répond pas au bout de 120 s, ou une liste introuvable, est un rouge bruyant.
base_repond() { python3 -I -c 'import socket; socket.create_connection(("127.0.0.1", 55432), 2).close()' >/dev/null 2>&1; }
# Garde de la base en trust (Q269). Remplace : rien. Retrait : permanent tant que la phase base crée sa propre base.
# Une connexion avec un mot de passe construit à l'instant (jamais un littéral, lu par Python dans l'environnement) : réussir signifie que la base
# n'authentifie pas. Trois issues, jamais de faux vert : code 0 = connexion réussie (trust) ; code 10 = refus d'authentification (SQLSTATE 28P01, ou à défaut
# le message serveur « password authentication failed », car psycopg 3 peut rendre un SQLSTATE vide à la connexion) ; tout autre code (uv absent, psycopg absent,
# délai dépassé, port fermé, plantage) = garde inopérante, avec une cause courte sans secret (nom de l'exception et SQLSTATE, jamais un message du serveur).
# CI_CMD_CONNEXION remplace le client pour les tests (mot de passe faux dans CI_MDP_FAUX, mêmes codes, cause sur la première ligne de sa sortie) ;
# aucune n'est posée dans le conteneur de la CI.
CLIENT_PY='import os, sys
try:
    import psycopg
    psycopg.connect(host="127.0.0.1", port=55432, user="postgres", dbname="pmzilla", password=os.environ["CI_MDP_FAUX"], connect_timeout=5).close()
except Exception as e:
    etat = getattr(e, "sqlstate", None)
    if etat == "28P01" or "password authentication failed" in str(e):
        sys.exit(10)
    print(type(e).__name__ + (" " + str(etat) if etat else ""))
    sys.exit(11)'
# Marque de la base jetable (change test-strategy-test-database-mark, D4) : posée après la garde de la base en trust et avant la première suite de la phase base, par le même client
# (superutilisateur, mot de passe de la base lu dans l'environnement). L'instruction SQL est donnée au client dans CI_SQL_MARQUE (jamais le mot de passe). CI_CMD_MARQUE remplace le
# client pour les tests (code non nul = échec) ; aucune n'est posée dans le conteneur de la CI. Remplace : rien. Retrait : permanent tant qu'une garde lit la marque.
MARQUE_PY='import os, psycopg
psycopg.connect(host="127.0.0.1", port=55432, user="postgres", dbname="pmzilla", password=os.environ["PMZILLA_LAB_DB_PASSWORD"], connect_timeout=5, autocommit=True).execute(os.environ["CI_SQL_MARQUE"]).connection.close()'
SQL_MARQUE="ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui'"
poser_marque() {
  if [ -n "${CI_CMD_MARQUE:-}" ]; then CI_SQL_MARQUE="$SQL_MARQUE" "$CI_CMD_MARQUE" >/dev/null 2>&1
  else CI_SQL_MARQUE="$SQL_MARQUE" uv run --no-project --with "psycopg[binary]" python -I -c "$MARQUE_PY" >/dev/null 2>&1; fi
}
GARDE_CAUSE=""
garde_authentification() { # rend 0 : connexion acceptée (trust) ; 1 : refus d'authentification ; 2 : garde inopérante (GARDE_CAUSE)
  local faux rc sortie
  faux="faux$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
  if [ -n "${CI_CMD_CONNEXION:-}" ]; then sortie=$(CI_MDP_FAUX="$faux" "$CI_CMD_CONNEXION" 2>/dev/null); rc=$?
  else sortie=$(CI_MDP_FAUX="$faux" uv run --no-project --with "psycopg[binary]" python -I -c "$CLIENT_PY" 2>/dev/null); rc=$?; fi
  case "$rc" in
    0) return 0 ;;
    10) return 1 ;;
  esac
  GARDE_CAUSE=$(printf '%s\n' "$sortie" | head -1 | tr -cd 'A-Za-z0-9_. -' | cut -c1-60)
  [ -n "$GARDE_CAUSE" ] || GARDE_CAUSE="client terminé avec le code $rc"
  return 2
}
# La phase base tourne quel que soit le résultat de la phase portable ; « code » garde celui de la première phase rouge.
  debut=$(date +%s)
  liste=$(sed -n 's/^SUITES_PAR_DEFAUT=(\(.*\))[[:space:]]*$/\1/p' tools/dbtest.sh 2>/dev/null | head -1)
  mac=$(sed -n 's/^\([A-Za-z0-9_.-][A-Za-z0-9_.-]*\):[a-z][a-z]*.*$/\1/p' tests/suites_mac.txt 2>/dev/null | tr '\n' ' ')
  rouges=""; mac_sautees=""; nmac=0
  # Suites de la phase base : la liste par défaut, ou, avec les phases demandées, la base nommée, toute la liste (« toutes ») ou aucune.
  a_lancer=$liste
  if [ -n "$PHASES_DEMANDEES" ]; then
    case "$BASE_DEMANDEE" in
      "") a_lancer="" ;;
      toutes) ;;
      *) a_lancer=$(printf '%s' "$BASE_DEMANDEE" | tr ',' ' ') ;;
    esac
  fi
  if [ -z "$liste" ]; then
    rouges="liste par défaut introuvable (tools/dbtest.sh)"
  else
    pret=0; i=0
    while [ "$i" -lt 120 ]; do
      if base_repond; then pret=1; break; fi
      i=$((i + 1)); sleep 1
    done
    if [ "$pret" -ne 1 ]; then
      echo "ci_passage : base du conteneur injoignable au bout de 120 s"
      rouges="base injoignable"
    else
      # Garde Q269 (R-20261101-129) : une base qui accepte un mot de passe faux est en « trust » ; les suites de sécurité n'y prouveraient rien.
      garde_authentification; garde=$?
      if [ "$garde" -eq 0 ]; then
        echo "ci_passage : base en trust : l'authentification n'est pas vérifiée"
        rouges="base en trust"
      elif [ "$garde" -eq 2 ]; then
        echo "ci_passage : garde de l'authentification inopérante : $GARDE_CAUSE"
        rouges="garde de l'authentification inopérante : $GARDE_CAUSE"
      fi
      if [ -z "$rouges" ] && ! poser_marque; then
        echo "ci_passage : marque de la base jetable non posée"
        rouges="marque de la base jetable non posée"
      fi
    fi
    if [ "$pret" -eq 1 ] && [ -z "$rouges" ]; then
      for s in $a_lancer; do
        case " $liste " in
          *" $s "*) ;;
          *) rouges="${rouges:+$rouges, }$s (suite de base inconnue)"; continue ;;
        esac
        case " $mac " in
          *" $s "*) nmac=$((nmac + 1)); mac_sautees="${mac_sautees:+$mac_sautees }$s"; continue ;;
        esac
        sortie_s=$(mktemp)
        env -u PMZILLA_LAB_DB_URL RUN_ALL_JOBS=$cpus "${BASE_ENV[@]}" PMZILLA_LAB_FLOW_CONFIG="$PWD/tests/mothra_donnees/reglages_fictifs.yaml" bash tests/run_all.sh "$s" | tee "$sortie_s"   # liste fictive (SUPX) du verrou du projet interdit, comme tools/dbtest.sh
        c=${PIPESTATUS[0]}
        if [ "$c" -ne 0 ] || ! grep -aq '^TOTAL : .*· tous réussis ·' "$sortie_s"; then rouges="${rouges:+$rouges, }$s"; fi
        rm -f "$sortie_s"
      done
      # Couverture du serveur de Mothra (R-20261102-74) : npm run test:coverage dans mothra/server, avec les variables de la base jetable des suites
      # ci-dessus. Remplace : rien. Retrait : permanent, tant que le plancher du serveur existe (mothra/outils/planchers-couverture.json).
      # Codes de couverture.mjs : 0 = tests verts et plancher tenu (ou plancher provisoire, seulement affiché) ; 1 = test en échec ou plancher non atteint ;
      # 2 ou autre (127 : npm absent) = lancement impossible. Rouge dans les deux derniers cas, jamais à cause d'un plancher provisoire.
      # La ligne « all files » est reprise sous une forme lisible (lignes, branches, sautés) pour que la session fixe le plancher après la première
      # mesure ; le plancher ne se fixe que sur une mesure à « sautés 0 ». La décision de lancer se prend sur le plancher, pas sur le dossier : lancée
      # seulement si mothra/outils/planchers-couverture.json existe et déclare « server » ; plancher déclaré sans mothra/server : rouge.
      # Doublon assumé : la couverture relance les tests du serveur déjà lancés par la suite mothra de la boucle (la suite mothra fait foi pour les échecs).
      # Environnement du relais npm de tests/run_all.sh (hors ligne, sans mise à jour ni audit, sans couleur, entrée fermée). Délai : CI_COUVERTURE_DELAI
      # (1200 s) quand timeout existe (image Linux).
      # MOTHRA_PYTHON (R-20261116-01, tâche 16.4) : le serveur de Mothra exige l'interpréteur du producteur des noms jugés ; le lanceur des suites
      # (tests/run_all.sh) le pose pour la suite npm de la boucle seulement, pas pour ce relais. Posé ici sur l'interpréteur de l'image, le même
      # chemin que ce lanceur sur Linux (ci/Dockerfile, « ln -s … /usr/local/bin/python3 »), jamais repris de l'environnement du passage.
      # Source : ci/Dockerfile (ligne « ln -s … /usr/local/bin/python3 »), comme tests/run_all.sh et tools/e2e_steps.sh. Écart détecté : couverture
      # serveur rouge (NAMES_INTERPRETER_MISSING) au premier passage sur une image dont le lien change.
      # Remplace : rien. Retrait : avec la décision qui retire le réglage MOTHRA_PYTHON du serveur, ou quand la couverture cesse d'être lancée ici.
      couverture_demandee=1
      if [ -n "$PHASES_DEMANDEES" ] && [ "$BASE_DEMANDEE" != toutes ]; then
        case " $a_lancer " in *" mothra "*) ;; *) couverture_demandee=0 ;; esac
      fi
      if [ "$couverture_demandee" -eq 0 ]; then
        echo "ci_passage : couverture serveur : non lancée (suite mothra non demandée)"
      elif [ -f mothra/outils/planchers-couverture.json ] && grep -q '"server"' mothra/outils/planchers-couverture.json; then
        if [ ! -d mothra/server ]; then
          echo "ci_passage : couverture serveur : plancher déclaré, mothra/server absent"
          rouges="${rouges:+$rouges, }couverture serveur (plancher déclaré, mothra/server absent)"
        else
          sortie_c=$(mktemp)
          delai=()
          if type -P timeout >/dev/null 2>&1; then delai=(timeout -k 5 "${CI_COUVERTURE_DELAI:-1200}"); fi
          (cd mothra/server && env -u PMZILLA_LAB_DB_URL -u MOTHRA_PYTHON "${BASE_ENV[@]}" MOTHRA_PYTHON=/usr/local/bin/python3 npm_config_offline=true npm_config_update_notifier=false npm_config_audit=false \
             npm_config_fund=false NO_COLOR=1 "${delai[@]}" npm run test:coverage </dev/null) 2>&1 | tee "$sortie_c"
          c=${PIPESTATUS[0]}
          mesure=$(grep -a 'all files *|' "$sortie_c" | tail -1 | sed -n 's/.*all files *| *\([0-9][0-9.]*\) *| *\([0-9][0-9.]*\) *|.*/lignes \1, branches \2/p')
          sautes=$(grep -a '^[^ ]* skipped [0-9][0-9]*$' "$sortie_c" | tail -1 | sed -n 's/.* skipped \([0-9][0-9]*\)$/\1/p')
          if [ -n "$mesure" ]; then echo "ci_passage : couverture serveur : $mesure${sautes:+, sautés $sautes}"; else echo "ci_passage : couverture serveur : ligne « all files » absente de la sortie"; fi
          case "$c" in
            0) ;;
            1) rouges="${rouges:+$rouges, }couverture serveur (tests en échec ou plancher non atteint)" ;;
            124) echo "ci_passage : couverture serveur : délai dépassé"
                 rouges="${rouges:+$rouges, }couverture serveur (délai dépassé)" ;;
            *) echo "ci_passage : couverture serveur : lancement impossible (code $c)"
               rouges="${rouges:+$rouges, }couverture serveur (lancement impossible, code $c)" ;;
          esac
          rm -f "$sortie_c"
        fi
      else
        echo "ci_passage : couverture serveur : non lancée (aucun plancher du serveur dans l'arbre)"
      fi
    fi
  fi
  # Alerte précoce du masquage (tâche 8.3, D9, R-20261128-36) : pour une branche de masquage (CI_MASQUAGE_CHANGE posée par tools/ci_local.sh, qui joint l'arbre d'origin/main), après
  # les suites, la mesure des deux arbres est comparée à la prédiction de leur change (fonctions ms_* du texte intérieur). Un écart rend la phase base rouge ; ce n'est pas une preuve :
  # aucune porte ne lit ce résultat. Remplace : rien. Retrait : avec la porte du masquage.
  if [ -z "$rouges" ] && [ -n "${CI_MASQUAGE_CHANGE:-}" ] && declare -F ms_alerte >/dev/null 2>&1; then
    # Seul un écart hors de la prédiction (ou une mesure impossible) rend la phase rouge (code 1) ; une alerte non lancée ou un compte inconnu s'écrit sur une ligne, sans changer la couleur.
    rc_alerte=0
    alerte=$(ms_alerte) || rc_alerte=$?
    if [ "$rc_alerte" -ne 0 ]; then rouges="$alerte"; elif [ -n "$alerte" ]; then echo "ci_passage : $alerte"; fi
  fi
  fin=$(date +%s)
  duree=$((fin - debut))
  [ "$nmac" -eq 0 ] || echo "ci_passage : suites propres au Mac non lancées en phase base : $nmac ($mac_sautees)"
  if [ -z "$rouges" ] && [ -n "$PHASES_DEMANDEES" ] && [ -z "$BASE_DEMANDEE" ]; then
    echo "ci_passage : phase base : aucune suite demandée"
  elif [ -z "$rouges" ]; then
    echo "ci_passage : phase base : verte · $duree s"
  else
    [ "$code" -ne 0 ] || code=1
    echo "ci_passage : phase base : rouge · $duree s : $rouges"
  fi

# Phase 3 : e2e (tranche 2, D2, R-20261101-113). Les étapes (migrations, jeu synthétique, rôles, bundle, serveur Mothra, passe Playwright) sont celles
# de tools/e2e_steps.sh, concaténées devant ce texte par tools/ci_local.sh. La fonction SQL des rôles passe par psycopg : SQL et secret sur l'entrée
# standard, mot de passe du superutilisateur lu par Python dans l'environnement, jamais développé par le shell ; aucun client psql dans l'image.
# Une image sans Chromium (arbre non rebasé, ancienne clé d'image) : phase rouge, jamais sautée ni verte (Q210). Une seule ligne rouge, avec la cause (Q211).
SQL_PY='import os, sys, psycopg
sql = sys.stdin.read()
with psycopg.connect(host="127.0.0.1", port=int(os.environ["DBTEST_PORT"]), user="postgres", dbname="pmzilla", password=os.environ["PMZILLA_LAB_DB_PASSWORD"], autocommit=True) as c:
    c.execute(sql)'
e2e_sql() {
  env "${BASE_ENV[@]}" uv run --no-project --with "psycopg[binary]" python -I -c "$SQL_PY" >/dev/null 2>&1
}
navigateur_present() { # Chromium de Playwright dans l'image : PLAYWRIGHT_BROWSERS_PATH (posé par ci/Dockerfile) contient un dossier chromium*
  [ -n "${PLAYWRIGHT_BROWSERS_PATH:-}" ] && [ -n "$(find "$PLAYWRIGHT_BROWSERS_PATH" -maxdepth 1 -name 'chromium*' 2>/dev/null | head -1)" ]
}
# Les noms des tests rouges (test-strategy-mac-part, design D4) : la seule liste sous « <n> failed » de la sortie, sans couleur, retour chariot ni traits, chaque test une fois ; la passe empreinte
# écrit dans le même fichier. Remplace : rien (le fichier était supprimé sans être lu). Retrait : avec la phase e2e.
e2e_red_names() { # fichier de sortie de la passe
  local names
  names=$(tr -d '\r' < "$1" 2>/dev/null | LC_ALL=C sed $'s/\033\\[[0-9;]*[A-Za-z]//g' | LC_ALL=C sed -E 's/([[:space:]]|─)+$//' \
    | LC_ALL=C awk '/^[[:space:]]*[0-9]+ failed$/ { listed = 1; next }
        listed && /^[[:space:]]+\[[^]]*\] › / { sub(/^[[:space:]]+/, ""); if (!seen[$0]++) print; next }
        { listed = 0 }')
  printf '%s\n' "${names:-nom illisible}" | while IFS= read -r name; do printf 'ci_passage : e2e en échec : %s\n' "$name"; done
}
if [ -n "$PHASES_DEMANDEES" ] && [ -z "$E2E_DEMANDE" ]; then
  : # phases demandées sans --e2e : aucune ligne de la phase e2e (la preuve garde e2e:non)
elif ! declare -F e2e_enchainer >/dev/null 2>&1; then
  echo "ci_passage : phase e2e : non lancée (étapes de bout en bout absentes du script intérieur)"
elif [ -z "$(find tests/e2e -name '*.spec.ts' -print -quit 2>/dev/null)" ]; then
  # Garde du nombre de tests (R-20261103-6, Q1). Remplace : rien. Retrait : permanent, tant que la phase e2e existe.
  # Aucune spécification de bout en bout dans l'arbre (la configuration Playwright lit tests/e2e/*.spec.ts) : rien à lancer, la phase est sans objet,
  # jamais « verte ».
  echo "ci_passage : phase e2e : sans objet (aucune spécification de bout en bout dans l'arbre)"
else
  debut=$(date +%s)
  cause=""; ntests=0
  if ! navigateur_present; then
    echo "ci_passage : navigateur absent de l'image (rebaser sur main ou reconstruire l'image)"
    cause="navigateur absent"
  else
    E2E_PORT_BASE=${BASE_ENV[0]#DBTEST_PORT=}; E2E_PORT_SERVEUR=3210; E2E_ATTENTE=120; E2E_RACINE=$PWD
    E2E_VARIABLES_BASE=("${BASE_ENV[@]}")
    E2E_SORTIE_PASSE=$(mktemp)
    e2e_retraits
    e2e_enchainer || cause=$E2E_CAUSE
    # Garde du nombre de tests (R-20261103-6, Q1). Remplace : rien. Retrait : permanent, tant que la phase e2e existe.
    # La phase n'est verte que si la passe a lancé au moins un test : le compte est la ligne de fin du rapporteur « line » de Playwright
    # (« N passed (3s) »), lue dans la sortie de la passe sans couleur ni retour chariot. Une passe de code 0 sans cette ligne, ou à « 0 passed »,
    # alors que l'arbre porte des spécifications, est rouge (« aucun test lancé »).
    if [ -z "$cause" ]; then
      ntests=$(tr -d '\r' < "$E2E_SORTIE_PASSE" | sed $'s/\033\\[[0-9;]*[A-Za-z]//g' | grep -aoE '[0-9]+ passed' | tail -1 | grep -aoE '[0-9]+')
      case "$ntests" in ""|*[!0-9]*) ntests=0 ;; esac
      [ "$ntests" -gt 0 ] || cause="aucun test lancé"
    fi
    case "$cause" in passe|"passe empreinte") e2e_red_names "$E2E_SORTIE_PASSE" ;; esac
    rm -f "$E2E_SORTIE_PASSE"; unset E2E_SORTIE_PASSE
  fi
  fin=$(date +%s)
  duree=$((fin - debut))
  if [ -z "$cause" ]; then
    mot=tests; [ "$ntests" -gt 1 ] || mot=test
    echo "ci_passage : phase e2e : verte · $ntests $mot · $duree s"
  else
    [ "$code" -ne 0 ] || code=1
    echo "ci_passage : phase e2e : rouge · $duree s : $cause"
  fi
fi

pic=$(cat /sys/fs/cgroup/memory.peak 2>/dev/null)
case "$pic" in
  ""|*[!0-9]*) echo "ci_passage : mémoire au plus : non lue" ;;
  *) echo "ci_passage : mémoire au plus : $((pic / 1048576)) Mio" ;;
esac
exit "$code"
