#!/bin/bash
# PMZilla Lab : enveloppe figée des gestes que l'auteur donne à la session (change session-gestures-transfer, tâche 1.4, design D4, D5, D7 ; R-20261118-03, R-20261118-05 (1) et (3)).
#
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh colima-start
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh cli <nom>
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh dbtest [--e2e] [--worktree <dossier>]
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh colima-reglages --cpu <n> --memoire <n> --disque <n>
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh copie-epinglee create|update
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh releve-forme <nom>
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh npm-ci --worktree <dossier>
#     (<dossier personnel> : le chemin absolu de la base des comptes, jamais `~` ; R-20261111-48)
#
# Appelée par la session elle-même, seule dans son appel Bash (pas de `cd` avant, ni `&&`, `;` ou tube, jamais depuis un script : une commande exclue du bac à sable ne
# l'est qu'au premier niveau). Elle contrôle le relevé des empreintes (code 97), la sous-commande et ses arguments contre une liste fermée (96), puis lance le programme,
# sous un environnement vidé bâti ici depuis dossiers.conf, hors du bac à sable (le socket Docker, le dossier de Colima, le dossier global de npm et le réseau n'y sont pas).
#  - `colima-start` : aucun argument (sinon 96, « argument refusé : colima-start »). Lit `colima status` ; quand Colima répond, rien n'est lancé (0, « colima déjà démarré : rien n'est lancé ») ;
#    sinon `colima start` NU, sans aucune option (ni processeurs, ni mémoire, ni profil, ni exécution), dont le code est rendu tel quel. Jamais `colima stop`, `colima delete` ni une reconfiguration.
#    Une seule mise en œuvre du démarrage (R-20261118-12) : celle de la copie figée de tools/ci_local.sh (`up --colima-seulement`), la même que celle de `ci_local.sh up` ; elle exige le profil
#    existant (sinon code 9 et sa phrase, rien n'est lancé : recréer le profil est un geste de l'auteur) et lance `colima start` nu. Choix : l'enveloppe figée n'appelle que des chemins figés qu'elle
#    sait résoudre (copie/tools/ci_local.sh, relevée au code 97) ; l'inverse (ci_local.sh appelant gestes.sh) sortirait du dépôt et casserait l'appel depuis le Terminal de l'auteur.
#    La lecture de `colima status` reste ici : elle seule dit « déjà démarré » (le démarrage de la copie figée ne relit pas l'état).
#  - `cli <nom>` : exactement un argument, un nom de la liste fermée tenue ici (aujourd'hui : openspec ; sinon 96, « argument refusé : cli »). Aucun verrou de fin vivant (sinon 95,
#    « installation refusée : fin en cours »). La version est lue dans l'épinglage de ci/Dockerfile du commit de la branche locale main (`git show`), jamais dans l'arbre de travail, jamais
#    dans un argument ; introuvable : 95, « version introuvable dans l'épinglage : rien n'est installé ». L'enveloppe lance `npm install -g <paquet>@<version>` avec le Node par défaut du
#    compte (l'alias par défaut de fnm), puis lit la version de la CLI : différente de l'épinglage : 95, « version installée différente de l'épinglage » ; sinon 0, « CLI réinstallée à la
#    version de l'épinglage ». Un code non nul de npm est rendu tel quel. Aucune ligne n'imprime la valeur d'un argument.
#  - `dbtest [--e2e] [--worktree <dossier>]` (change session-gestures-transfer, tranche C3, tâche 8.2, design D6 ; R-20261118-03, R-20261118-05, R-20261118-32 (5)) : seulement `--e2e` et
#    `--worktree <dossier>`, chacun une fois, dans un ordre quelconque (sinon 96, « argument refusé : dbtest », aussi pour un dossier qui n'est pas un worktree inscrit sous le dossier des
#    worktrees) ; aucun nom de suite, aucun `--port`, aucune variable de la session. Le script lancé est tools/dbtest.sh de l'espace de travail, ou du worktree nommé (fichier ordinaire,
#    jamais un lien ; absent : 95, « dbtest refusé : tools/dbtest.sh introuvable »). Identique à main (R-20261119-03, corrige D6) : tools/dbtest.sh toujours, tools/e2e_steps.sh avec --e2e, doivent
#    être identiques, octet pour octet, au fichier de la branche locale main (`git show`, jamais l'arbre de travail) ; écart, fichier absent de main ou lecture impossible : 95,
#    « dbtest refusé : <fichier> n'est pas identique à main », rien n'est lancé (un seul contrôle, fige_identique_a_main, pour les deux fichiers). Condition de R-20261118-03 (la garde refuse d'elle-même le port de la vraie base) : prouvée par les suites
#    db et db_scripts de main, non sondée ici (une sonde serait une garde neuve, R-20261031-40 (2)) ; aucun `--port` n'est admis ni transmis. Le script
#    est lancé sous l'environnement fermé (celui des enveloppes, plus le Node par défaut de fnm), `--e2e` seul transmis ; son code est rendu tel quel (3 : une fin de branche tient le verrou,
#    refus propre au script). Ne lance jamais la vraie base : le script crée sa base jetable. Limites : l'environnement fermé ne porte aucun marqueur de session, donc le lanceur de suites, appelé
#    par le script, ne voit aucune session et les suites tournent sur le Mac comme chez l'auteur (les refus « en session » des outils qu'elles appellent ne jouent pas) ; ENV_FIGE passe aux
#    suites PMZILLA_LAB_DATA et PMZILLA_LAB_SENSITIVE_NAMES, à confirmer au premier passage réel sous les yeux de l'auteur.
#    Limite de fenêtre (revue de C3, TOCTOU) : bash relit tools/dbtest.sh pendant qu'il tourne et tools/e2e_steps.sh est sourcé plus tard, donc un processus de la session peut réécrire un fichier après le contrôle d'identité ; risque de même nature que celui des suites, code d'arbre (R-20261118-03), accepté.
#    Premier passage réel : par la session sous les yeux de l'auteur (R-20261118-32 (5)). Jamais pendant un train : règle de la session (orchestration §17), non contrôlée ici.
#  - Gestes délégués (change guard-delegation-colima-pinned-shape, tranche 1 ; design D1 à D6 ; règles A3, A5, TD10 ; seul Janus les appelle, limite déclarée de A8 : la garde ne connaît pas l'agent).
#    Contrat commun, sept codes : 0 fait ; 91 geste de l'auteur, rien n'est fait ; 95 borne non remplie, rien n'est fait ; 96 argument refusé ; 97 empreinte ; 98 échec, restauration faite ou rien à restaurer ;
#    99 échec et état précédent non établi (le verrou du geste, quand il en a un, reste posé : la suite est le geste de l'auteur). Aucun code d'un outil sous-jacent ne sort tel quel (table D2b).
#    Registre : chaque appel qui passe le contrôle des arguments ajoute une ligne (heure lue à l'horloge, sous-commande, code, mot de cause ; tabulations) à <données>/gestes-delegues.tsv ; ni chemin, ni valeur, ni nom.
#    Notification macOS (sous-commande et code seulement) : chaque 91, 95, 98 et 99, et chaque 0 d'un geste sur une donnée réelle (copie-epinglee, releve-forme). Le registre n'est écrit que par ce fichier (D8).
#  - `colima-reglages --cpu <n> --memoire <n> --disque <n>` (D4) : trois options dans cet ordre, chacune un entier sans zéro de tête, sinon 96. Aucune borne sur le fond, un seul refus technique : 95 « geste en cours sur la vraie base »
#    quand le verrou des gestes sur la vraie base est tenu par un processus vivant, que le marqueur du 99 ouvert existe, que le verrou de geste groupé de la copie est posé ou que le repère de passage de la sauvegarde est tenu
#    (lus avant toute action ; les deux premiers n'existent qu'avec la tranche 2). Puis `colima stop` et `colima start` avec les trois réglages : 0 ; échec et Colima tourne, 98 `colima-echec` ; échec et Colima arrêté, 99 `colima-arrete`.
#  - `copie-epinglee create|update` (D5) : seulement ces deux mots, sinon 96. Lance la copie FIGÉE de tools/copie_epinglee.sh (relevée, avec tools/copie_epinglee.py, au code 97) sous un environnement fermé, jamais une marque de session,
#    seulement si (a) les empreintes tiennent, (b) le dernier vert calculé par tools/copie_epinglee.py a une ligne de la preuve lourde de nuit dont les colonnes `verdict` = vert et `sommet` = ce commit (lues par nom de colonne ; sinon 95
#    `preuve verte absente pour le commit visé`), (c) aucun verrou de geste groupé n'est posé (sinon 95). Le commit de HEAD de la copie est relu après : égal à la cible, 0 ; sinon, ou sur un code inattendu, `update` remet la copie sur
#    son commit d'avant (98 `copie-remise`) ou, si la remise échoue, pose le verrou de la copie et rend 99 `copie-inconnue` ; `create` n'a rien à restaurer : verrou posé (le dossier existant) et 99. Codes de l'outil : 10 et 11 rendent 95, 3 rend 91.
#    Hypothèses (H-n du compte rendu) : `create` quand la copie existe déjà est refusé en 95 avant tout lancement ; `update` sur une copie dont HEAD ne se lit pas aussi (95).
#  - `releve-forme <nom>` (D6) : un mot de lettres minuscules, chiffres et tirets, présent dans tools/releves_forme.txt de la COPIE ÉPINGLÉE (jamais d'une branche), sinon 96. Lance tools/releve_forme.py de la copie épinglée par `uv run --script`,
#    sous l'environnement fermé : liste illisible 95, liste des projets interdits illisible (code 20 du module) 95, table sans filtre (21) 95, tout autre code non nul 98 `releve-echec` ; une lecture n'a rien à restaurer (jamais 99). Rien du
#    module n'est imprimé quand son code n'est pas 0. Le module et la liste ne sont pas dans la copie figée : ils changent avec main, sous la revue d'Argus (voie sensible).
# Codes : ceux de enveloppe.sh (95, 96, 97) ; sinon ceux de colima, de npm ou de tools/dbtest.sh (0 à 4), et le code 9 de la copie figée de tools/ci_local.sh (aucun profil Colima) ; 91, 98 et 99 des gestes délégués.
# Remplace : le geste de l'auteur (démarrer Colima quand il est arrêté ; réinstaller une CLI globale à la version épinglée, après la fusion qui change l'épinglage ; lancer tools/dbtest.sh). Retrait : avec le bac à sable,
# ou quand un incident rend le geste à l'auteur (design D8, orchestration §17).
# R-20261111-13, -15 : première instruction, avant tout nom de commande (une fonction exportée ou BASH_ENV ne doit rien exécuter ici). Relance sous `env -i`
# (rien de la session ne passe) par /bin/bash --noprofile --norc ; le marqueur est le PID, conservé par exec. Limite réelle (R-20261111-19 à -22, -23, -38) :
# l'appel se fait dans la forme /bin/bash --noprofile --norc -p (la garde refuse l'ancien ordre `/bin/bash -p --noprofile --norc`). Sur le /bin/bash 3.2.57 du Mac,
# -p ferme BASH_ENV, ENV, les fonctions importées et SHELLOPTS (suite forme_p_mac, M1) ; CDPATH y reste suivi (constat M2) : il est tenu par la relance sous
# `env -i` ci-dessus, qui n'est précédée d'aucune commande nommée ni d'aucun `cd` (test statique), et par la garde de session. Restent à la garde : PATH, IFS,
# LANG, LC_*, et le marqueur, qui se forge par un exec qui garde le PID ; une fonction exportée `exec` ou `unset` détourne la relance.
# Remplace : rien. Retrait : permanent tant que les enveloppes sont exclues du bac à sable. Bash 3.2 (macOS) : `[[ ]]` et `$$` seulement.
if [[ ${FIGE_RELANCE-} != "$$" ]]; then
  exec /usr/bin/env -i "FIGE_RELANCE=$$" /bin/bash --noprofile --norc "$0" "$@"
fi
unset FIGE_RELANCE
case "$0" in */*) ICI=${0%/*} ;; *) ICI=. ;; esac
ICI=$(cd -P -- "$ICI" 2>/dev/null && pwd -P) || exit 97
FIGES=$ICI
if [ ! -r "$FIGES/enveloppe.sh" ]; then
  printf "outil figé : empreinte différente de son relevé, rien n'est lancé : enveloppe.sh\n" >&2
  exit 97
fi
. "$FIGES/enveloppe.sh"

sous=${1-}
fige_verifier gestes.sh enveloppe.sh dossiers.conf copie/tools/ci_local.sh copie/tools/copie_epinglee.sh copie/tools/copie_epinglee.py
fige_conf_controle

dbtest_e2e=0
dbtest_wt=""
dbtest_a_wt=0
npm_wt=""
case "$sous" in
  colima-start) [ $# -eq 1 ] || fige_arg_refuse colima-start ;;
  # colima-reglages : la forme des trois options est jugée dans colima_reglages (code 96 avant tout registre)
  colima-reglages) ;;
  copie-epinglee)
    [ $# -eq 2 ] || fige_arg_refuse copie-epinglee
    case "$2" in create|update) ;; *) fige_arg_refuse copie-epinglee ;; esac ;;
  releve-forme)
    [ $# -eq 2 ] || fige_arg_refuse releve-forme
    case "$2" in ""|-*|*[!a-z0-9-]*) fige_arg_refuse releve-forme ;; esac
    [ ${#2} -le 64 ] || fige_arg_refuse releve-forme ;;
  cli) [ $# -eq 2 ] || fige_arg_refuse cli ;;
  npm-ci)
    # Exactement `--worktree <dossier>` : un chemin absolu littéral, sans « .. », « . » ni « // », un worktree inscrit sous le dossier des worktrees (sinon 96, avant tout registre).
    [ $# -eq 3 ] && [ "$2" = --worktree ] || fige_arg_refuse npm-ci
    shift 2
    npm_wt=$1
    case "$npm_wt" in /*) ;; *) fige_arg_refuse npm-ci ;; esac
    case "$npm_wt" in *[[:cntrl:]]*) fige_arg_refuse npm-ci ;; esac
    case "$npm_wt/" in */../*|*/./*|*//*) fige_arg_refuse npm-ci ;; esac
    fige_worktree_valide "$npm_wt" || fige_arg_refuse npm-ci ;;
  dbtest)
    # Arguments : seulement `--e2e` et `--worktree <dossier>`, chacun une fois, dans un ordre quelconque (sinon 96) ; le dossier est un worktree inscrit (fige_worktree_valide, comme ci_local.sh).
    shift
    while [ $# -gt 0 ]; do
      case "$1" in
        --e2e)
          [ "$dbtest_e2e" = 0 ] || fige_arg_refuse dbtest
          dbtest_e2e=1; shift ;;
        --worktree)
          [ $# -ge 2 ] || fige_arg_refuse dbtest
          [ "$dbtest_a_wt" = 0 ] || fige_arg_refuse dbtest
          dbtest_wt=$2; dbtest_a_wt=1; shift 2 ;;
        *) fige_arg_refuse dbtest ;;
      esac
    done
    if [ "$dbtest_a_wt" = 1 ]; then fige_worktree_valide "$dbtest_wt" || fige_arg_refuse dbtest; fi ;;
  *) fige_sous_refusee "$sous" ;;
esac

maison=$(fige_conf_exige maison) || exit 97
workspace=$(fige_conf_exige workspace) || exit 97
crochets=$(fige_conf_exige crochets) || exit 97
donnees=$(fige_conf_exige donnees) || exit 97
fige_git_cfg "$crochets"
fige_git() { /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "GIT_TERMINAL_PROMPT=0" "LC_ALL=C" "GIT_NO_REPLACE_OBJECTS=1" "${GIT_CFG[@]}" git "$@"; }

# fige_identique_a_main <racine> <chemin relatif> : 0 seulement quand le fichier <racine>/<chemin> est identique, octet pour octet, à celui de la branche locale main
# (lecture git de refs/heads/main, jamais l'arbre de travail) ; fichier absent de main, illisible ou différent : 1. Le contrôle unique de dbtest.sh et de e2e_steps.sh (R-20261119-03).
fige_identique_a_main() {
  local attendu reel
  attendu=$(fige_git -C "$workspace" show "refs/heads/main:$2" 2>/dev/null && printf x) || return 1
  reel=$(cat "$1/$2" 2>/dev/null && printf x) || return 1
  [ "$attendu" = "$reel" ]
}

# --- Gestes délégués (change guard-delegation-colima-pinned-shape, tranche 1) : registre, notification, fin commune ---------------------------------------------------------
lab=$(dirname -- "$workspace")
deleg_registre="$donnees/gestes-delegues.tsv"
deleg_verrou_copie="$lab/portables-mac/copie-epinglee.verrou"

# deleg_ligne <sous-commande> <code> <mot> : une ligne au registre (heure, sous-commande, code, mot ; tabulations) ; jamais un chemin, une valeur ou un nom. Un registre qui est un lien n'est pas écrit.
deleg_ligne() {
  local s=$1 code=$2
  shift 2
  if [ ! -L "$deleg_registre" ]; then
    { printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$s" "$code" "$1" >> "$deleg_registre"; } 2>/dev/null || true
  fi
  return 0
}

# deleg_notifie <sous-commande> <code> : une notification macOS, la sous-commande et le code seulement ; osascript est cherché d'abord dans le dossier .local/bin du compte. Un échec de la notification ne change rien.
deleg_notifie() {
  /usr/bin/env -i "PATH=$maison/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LANG=en_US.UTF-8" osascript -e "display notification \"$1 : $2\" with title \"PMZilla gestes\"" >/dev/null 2>&1 || true
  return 0
}

# deleg_fin <sous-commande> <code> <mot> : registre, notification (91, 95, 98, 99 ; et 0 d'un geste sur une donnée réelle), la ligne du code (D2), puis la sortie avec ce code.
deleg_fin() {
  local s=$1 code=$2 mot
  shift 2
  mot=$1
  deleg_ligne "$s" "$code" "$mot"
  case "$code" in
    0) case "$s" in copie-epinglee|releve-forme) deleg_notifie "$s" "$code" ;; esac ;;
    *) deleg_notifie "$s" "$code" ;;
  esac
  case "$code" in
    0) fige_dire "$s : fait" ;;
    91) fige_dire "geste de l'auteur : $mot" ;;
    95) fige_dire "borne non remplie : $mot" ;;
    98) fige_dire "échec, restauration faite : $s" ;;
    99) fige_dire "échec, restauration en échec : geste de l'auteur" ;;
  esac
  exit "$code"
}

# deleg_vivant <dossier> : 0 quand le dossier existe et que son pid est celui d'un processus vivant, ou ne se lit pas (échec fermé) ; 1 sinon (aucun dossier, processus mort : périmé).
deleg_vivant() {
  local pid=""
  [ -d "$1" ] || return 1
  { IFS= read -r pid < "$1/pid"; } 2>/dev/null || true
  case "$pid" in ''|*[!0-9]*) return 0 ;; esac
  kill -0 "$pid" 2>/dev/null
}

# colima_reglages <options> : arrêt puis démarrage de Colima avec les réglages donnés (design D4). Seule sous-commande de ce fichier qui porte l'arrêt, le démarrage avec options et les trois options de taille.
colima_reglages() {
  local cpu memoire disque v
  [ $# -eq 6 ] || fige_arg_refuse colima-reglages
  [ "$1" = --cpu ] || fige_arg_refuse colima-reglages
  cpu=$2; shift 2
  [ "$1" = --memoire ] || fige_arg_refuse colima-reglages
  memoire=$2; shift 2
  [ "$1" = --disque ] || fige_arg_refuse colima-reglages
  disque=$2
  for v in "$cpu" "$memoire" "$disque"; do
    case "$v" in ""|0*|*[!0-9]*) fige_arg_refuse colima-reglages ;; esac
    [ ${#v} -le 6 ] || fige_arg_refuse colima-reglages
  done
  if deleg_vivant "$donnees/gestes-base-reelle.verrou" || [ -e "$donnees/gestes-base-reelle.99" ] || [ -d "$deleg_verrou_copie" ] || deleg_vivant "$donnees/sauvegarde.encours"; then
    deleg_fin colima-reglages 95 "geste en cours sur la vraie base"
  fi
  ENV_COLIMA=("PATH=$maison/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LANG=en_US.UTF-8")
  /usr/bin/env -i "${ENV_COLIMA[@]}" colima stop >/dev/null 2>&1 || true
  if /usr/bin/env -i "${ENV_COLIMA[@]}" colima start --cpu "$cpu" --memory "$memoire" --disk "$disque" >/dev/null 2>&1; then
    deleg_fin colima-reglages 0 ""
  elif /usr/bin/env -i "${ENV_COLIMA[@]}" colima status >/dev/null 2>&1; then
    deleg_fin colima-reglages 98 colima-echec
  else
    deleg_fin colima-reglages 99 colima-arrete
  fi
}

# deleg_preuve_verte <fichier> <commit> : 0 quand une ligne du relevé de preuve porte verdict = vert et sommet = commit, colonnes lues par leur nom dans l'en-tête ; sinon 1 (relevé absent, illisible ou sans ces colonnes compris).
deleg_preuve_verte() {
  /usr/bin/awk -F '\t' -v c="$2" 'NR == 1 { for (i = 1; i <= NF; i++) { if ($i == "sommet") s = i; if ($i == "verdict") v = i } next } s && v && $s == c && $v == "vert" { ok = 1 } END { exit ok ? 0 : 1 }' "$1" 2>/dev/null
}

# copie_epinglee <create|update> : design D5. Les bornes, l'outil figé sous environnement fermé, la relecture de HEAD, la remise en arrière et le verrou.
copie_epinglee() {
  local action=$1 pinned="$lab/copie-epinglee" preuve="$lab/portables-mac/preuve-lourde.tsv" interp cible prev apres rc sortie
  interp=$(fige_conf_exige python) || exit 97
  fige_env
  cible=$(/usr/bin/env -i "${ENV_FIGE[@]}" "$interp" -I "$FIGES/copie/tools/copie_epinglee.py" dernier-vert --repo "$workspace" --preuve-lourde "$preuve" 2>/dev/null) || cible=""
  [[ $cible =~ ^[0-9a-f]{40}$ ]] && deleg_preuve_verte "$preuve" "$cible" || deleg_fin copie-epinglee 95 "preuve verte absente pour le commit visé"
  [ ! -d "$deleg_verrou_copie" ] || deleg_fin copie-epinglee 95 "verrou de geste groupé posé"
  prev=""
  if [ "$action" = create ]; then
    [ ! -e "$pinned" ] || deleg_fin copie-epinglee 95 "copie déjà créée"
  else
    prev=$(fige_git -C "$pinned" rev-parse --verify -q HEAD 2>/dev/null) || prev=""
    [ -n "$prev" ] || deleg_fin copie-epinglee 95 "copie épinglée absente ou illisible"
  fi
  # Environnement fermé de l'outil : jamais une variable ni une marque de session ; le Node par défaut du compte pour la préparation des dépendances.
  sortie=$(/usr/bin/env -i "${ENV_FIGE[@]}" "PATH=$maison/.local/bin:$maison/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" /bin/bash "$FIGES/copie/tools/copie_epinglee.sh" "$action" 2>&1)
  rc=$?
  [ -z "$sortie" ] || printf '%s\n' "$sortie"
  case "$rc" in
    10) deleg_fin copie-epinglee 95 "preuve verte absente pour le commit visé" ;;
    11) deleg_fin copie-epinglee 95 "verrou de geste groupé posé" ;;
    3) deleg_fin copie-epinglee 91 "refus de session de l'outil" ;;
  esac
  apres=$(fige_git -C "$pinned" rev-parse --verify -q HEAD 2>/dev/null) || apres=""
  if [ "$rc" = 0 ] && [ "$apres" = "$cible" ]; then deleg_fin copie-epinglee 0 ""; fi
  if [ "$action" = update ]; then
    # La remise en arrière : une restauration dans ce seul appel, vers le commit que la copie tenait au début de cet appel ; sans option de force.
    if [ "$apres" != "$prev" ]; then
      fige_git -C "$pinned" checkout -q --detach "$prev" >/dev/null 2>&1 || true
      apres=$(fige_git -C "$pinned" rev-parse --verify -q HEAD 2>/dev/null) || apres=""
    fi
    [ "$apres" != "$prev" ] || deleg_fin copie-epinglee 98 copie-remise
  fi
  # Remise impossible, ou rien à restaurer (create) : la copie reste verrouillée jusqu'au geste de l'auteur.
  if [ -d "$pinned" ]; then mkdir -p -- "$lab/portables-mac" 2>/dev/null && mkdir -- "$deleg_verrou_copie" 2>/dev/null; fi
  deleg_fin copie-epinglee 99 copie-inconnue
}

# releve_forme <nom> : design D6. La liste et le module sont lus dans la COPIE ÉPINGLÉE (jamais dans une branche) ; une lecture n'a rien à restaurer (jamais 99). Le verrou des gestes sur la vraie base
# (tranche 2) n'existe pas encore : il sera pris ici une fois la tranche 2 sur main.
releve_forme() {
  local nom=$1 pinned="$lab/copie-epinglee" liste ligne trouve=0 sortie rc etat tete cache pa env_uv
  liste="$pinned/tools/releves_forme.txt"
  { [ -f "$liste" ] && [ ! -L "$liste" ] && [ -r "$liste" ]; } || deleg_fin releve-forme 95 "liste des relevés illisible depuis la copie épinglée"
  # F4 (revue b7d57ded8, Q-F4a) : avant toute lecture du contenu de la copie (la liste ci-dessus n'est que testée, non lue), la copie épinglée n'a ni fichier suivi modifié ni fichier non suivi, et sa tête est main ou un ancêtre de main.
  etat=$(fige_git -C "$pinned" status --porcelain --untracked-files=all 2>/dev/null) || deleg_fin releve-forme 95 "copie épinglée non propre"
  [ -z "$etat" ] || deleg_fin releve-forme 95 "copie épinglée non propre"
  tete=$(fige_git -C "$pinned" rev-parse --verify -q HEAD 2>/dev/null) || tete=""
  [[ $tete =~ ^[0-9a-f]{40}$ ]] || deleg_fin releve-forme 95 "copie épinglée hors de main"
  fige_git -C "$workspace" merge-base --is-ancestor "$tete" main >/dev/null 2>&1 || deleg_fin releve-forme 95 "copie épinglée hors de main"
  fige_env
  # F5 (revue 70dd0b2b8, D6 c) : le code lancé est l'arbre du commit vérifié (git archive de la tête lue ci-dessus), extrait dans un dossier temporaire neuf, retiré à la fin ; jamais la copie, ni un .pyc, ni un fichier réécrit après le contrôle.
  cache=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/releve-forme.XXXXXX" 2>/dev/null) && [ -d "$cache" ] || deleg_fin releve-forme 95 "extraction du commit vérifié impossible"
  fige_git -C "$pinned" archive --format=tar "$tete" 2>/dev/null | /usr/bin/tar -x -f - -C "$cache" 2>/dev/null
  pa=("${PIPESTATUS[@]}")
  if [ "${pa[0]}" != 0 ] || [ "${pa[1]}" != 0 ] || [ ! -f "$cache/tools/releve_forme.py" ] || [ -L "$cache/tools/releve_forme.py" ] || [ ! -f "$cache/tools/releve_forme.py.lock" ] || [ -L "$cache/tools/releve_forme.py.lock" ]; then
    /bin/rm -rf -- "$cache" 2>/dev/null
    deleg_fin releve-forme 95 "extraction du commit vérifié impossible"
  fi
  # N8 (revue 43de158b3) : le nom est cherché dans la liste de l'archive extraite, jamais dans celle du disque de la copie ; absent : 96, uv non appelé.
  liste="$cache/tools/releves_forme.txt"
  if [ -f "$liste" ] && [ ! -L "$liste" ]; then
    while IFS= read -r ligne || [ -n "$ligne" ]; do
      case "$ligne" in "$nom"$'\t'*) trouve=1; break ;; esac
    done < "$liste"
  fi
  if [ "$trouve" != 1 ]; then
    /bin/rm -rf -- "$cache" 2>/dev/null
    fige_arg_refuse releve-forme
  fi
  # F6 (revue 43de158b3) : --no-cache sous UV_OFFLINE=1 ne peut rien obtenir ; l'environnement de ce seul appel de uv n'a pas UV_OFFLINE (ENV_FIGE et les autres enveloppes inchangés).
  env_uv=()
  for ligne in "${ENV_FIGE[@]}"; do
    case "$ligne" in UV_OFFLINE=*) ;; *) env_uv+=("$ligne") ;; esac
  done
  sortie=$(/usr/bin/env -i "${env_uv[@]}" "PYTHONDONTWRITEBYTECODE=1" uv run --no-cache --script "$cache/tools/releve_forme.py" "$nom" 2>/dev/null)
  rc=$?
  /bin/rm -rf -- "$cache" 2>/dev/null
  [ ! -e "$cache" ] || deleg_fin releve-forme 95 "dossier temporaire non retiré"
  case "$rc" in
    0) printf '%s\n' "$sortie"; deleg_fin releve-forme 0 "" ;;
    2) deleg_fin releve-forme 95 "module non lancé ou usage refusé" ;;
    20) deleg_fin releve-forme 95 "liste des projets interdits illisible" ;;
    21) deleg_fin releve-forme 95 "table sans filtre du projet interdit" ;;
    *) deleg_fin releve-forme 98 releve-echec ;;
  esac
}

# npm_ci : design D9. `npm ci` dans le dossier mothra d'un worktree inscrit, seulement quand le verrou existe, que les fichiers de paquet sont identiques à ceux de main (module figé,
# sous python3 -I) et que la version majeure de Node est celle du fichier .node-version du dossier de paquets ; ni option de sécurité retirée, ni autre forme. Bornes dans cet ordre : verrou, fichiers, node.
# Un échec de npm : les fichiers sont relus ; identiques à main, 98 ; sinon ou illisibles, 99 (aucun verrou : la suite est le geste de l'auteur).
npm_ci() {
  local phys interp lu voulu rc
  fige_verifier gestes.sh enveloppe.sh dossiers.conf copie/tools/npm_ci_conditions.py copie/tools/lab_paths.py
  phys=$(fige_physique "$npm_wt") || fige_arg_refuse npm-ci
  interp=$(fige_conf_exige python) || exit 97
  { [ -d "$phys/mothra" ] && [ ! -L "$phys/mothra" ]; } || fige_arg_refuse npm-ci
  { [ -f "$phys/mothra/package-lock.json" ] && [ ! -L "$phys/mothra/package-lock.json" ]; } || deleg_fin npm-ci 95 "package-lock.json absent du worktree"
  /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LC_ALL=C" "$interp" -I "$FIGES/copie/tools/npm_ci_conditions.py" --comparer-main "$phys" >/dev/null 2>&1 \
    || deleg_fin npm-ci 95 "fichiers de paquet différents de main"
  fige_env
  ENV_NPMCI=("${ENV_FIGE[@]}" "PATH=$maison/.local/bin:$maison/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin")
  lu=$(/usr/bin/env -i "${ENV_NPMCI[@]}" node --version 2>/dev/null) || lu=""
  voulu=""
  { [ -f "$phys/mothra/.node-version" ] && [ ! -L "$phys/mothra/.node-version" ] && IFS= read -r voulu < "$phys/mothra/.node-version"; } 2>/dev/null || voulu=""
  lu=${lu#v}; lu=${lu%%.*}; voulu=${voulu#v}; voulu=${voulu%%.*}
  case "$lu" in ""|*[!0-9]*) deleg_fin npm-ci 95 "node différent de mothra/.node-version" ;; esac
  [ "$lu" = "$voulu" ] || deleg_fin npm-ci 95 "node différent de mothra/.node-version"
  cd -P -- "$phys/mothra" 2>/dev/null || fige_arg_refuse npm-ci
  rc=0
  /usr/bin/env -i "${ENV_NPMCI[@]}" npm ci --no-audit --no-fund >/dev/null 2>&1 || rc=$?
  [ "$rc" != 0 ] || deleg_fin npm-ci 0 ""
  if /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LC_ALL=C" "$interp" -I "$FIGES/copie/tools/npm_ci_conditions.py" --comparer-main "$phys" >/dev/null 2>&1; then
    deleg_fin npm-ci 98 npm-ci-echec
  fi
  deleg_fin npm-ci 99 npm-ci-fichiers
}

case "$sous" in
  npm-ci) npm_ci ;;
  colima-reglages) shift; colima_reglages "$@" ;;
  copie-epinglee) copie_epinglee "$2" ;;
  releve-forme) releve_forme "$2" ;;
esac

if [ "$sous" = colima-start ]; then
  ENV_COLIMA=("PATH=$maison/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LANG=en_US.UTF-8")
  if /usr/bin/env -i "${ENV_COLIMA[@]}" colima status >/dev/null 2>&1; then
    fige_dire "colima déjà démarré : rien n'est lancé"
    exit 0
  fi
  exec /usr/bin/env -i "${ENV_COLIMA[@]}" /bin/bash "$FIGES/copie/tools/ci_local.sh" up --colima-seulement
fi

if [ "$sous" = dbtest ]; then
  # Le script : celui de l'espace de travail, ou celui du worktree nommé (liens résolus) ; un fichier ordinaire, jamais un lien.
  racine=$workspace
  if [ "$dbtest_a_wt" = 1 ]; then racine=$(fige_physique "$dbtest_wt") || fige_arg_refuse dbtest; fi
  script=$racine/tools/dbtest.sh
  { [ -f "$script" ] && [ ! -L "$script" ]; } || fige_etat_refuse "dbtest refusé : tools/dbtest.sh introuvable"
  # Identique à main (R-20261119-03) : tools/dbtest.sh toujours, tools/e2e_steps.sh avec --e2e ; sinon 95, rien n'est lancé.
  fige_identique_a_main "$racine" tools/dbtest.sh || fige_etat_refuse "dbtest refusé : tools/dbtest.sh n'est pas identique à main"
  if [ "$dbtest_e2e" = 1 ]; then
    fige_identique_a_main "$racine" tools/e2e_steps.sh || fige_etat_refuse "dbtest refusé : tools/e2e_steps.sh n'est pas identique à main"
  fi
  fige_env
  ENV_DBTEST=("${ENV_FIGE[@]}" "PATH=$maison/.local/bin:$maison/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin")
  # Aucune variable ni aucun argument de la session n'entre : seul l'environnement fermé ci-dessus (la garde du port est celle du script, prouvée par les suites de main).
  dbtest_args=()
  if [ "$dbtest_e2e" = 1 ]; then dbtest_args=(--e2e); fi
  exec /usr/bin/env -i "${ENV_DBTEST[@]}" /bin/bash "$script" ${dbtest_args[@]+"${dbtest_args[@]}"}
fi

# cli <nom> : la liste fermée des CLI épinglées dans ci/Dockerfile (nom de la CLI, paquet npm).
nom=$2
case "$nom" in
  openspec) paquet="@fission-ai/openspec" ;;
  *) fige_arg_refuse cli ;;
esac
! fige_verrou_vivant "$workspace/.git" || fige_etat_refuse "installation refusée : fin en cours"

# La version : l'épinglage de ci/Dockerfile au commit de la branche locale main, jamais l'arbre de travail ni un argument.
dockerfile=$(fige_git -C "$workspace" show "refs/heads/main:ci/Dockerfile" 2>/dev/null) || dockerfile=""
motif="^RUN[[:space:]]+npm[[:space:]]+install[[:space:]]+-g[[:space:]]+${paquet}@([0-9]+\.[0-9]+\.[0-9]+)([[:space:]]|\$)"
version=""
while IFS= read -r ligne; do
  if [[ $ligne =~ $motif ]]; then version=${BASH_REMATCH[1]}; break; fi
done <<< "$dockerfile"
[ -n "$version" ] || fige_etat_refuse "version introuvable dans l'épinglage : rien n'est installé"

# Le Node par défaut du compte : l'alias par défaut de fnm de la maison (jamais FNM_DIR ni une variable de la session).
ENV_NPM=("PATH=$maison/.local/bin:$maison/.local/share/fnm/aliases/default/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "LANG=en_US.UTF-8")
/usr/bin/env -i "${ENV_NPM[@]}" npm install -g "$paquet@$version" || exit $?
lue=$(/usr/bin/env -i "${ENV_NPM[@]}" "$nom" --version 2>/dev/null) || lue=""
lue=${lue%%[[:space:]]*}
[ "$lue" = "$version" ] || fige_etat_refuse "version installée différente de l'épinglage"
fige_dire "CLI réinstallée à la version de l'épinglage"
exit 0
