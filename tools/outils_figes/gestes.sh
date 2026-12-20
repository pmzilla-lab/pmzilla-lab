#!/bin/bash
# PMZilla Lab : enveloppe figée des gestes que l'auteur donne à la session (change session-gestures-transfer, tâche 1.4, design D4, D5, D7 ; R-20261118-03, R-20261118-05 (1) et (3)).
#
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh colima-start
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh cli <nom>
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/gestes.sh dbtest [--e2e] [--worktree <dossier>]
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
# Codes : ceux de enveloppe.sh (95, 96, 97) ; sinon ceux de colima, de npm ou de tools/dbtest.sh (0 à 4), et le code 9 de la copie figée de tools/ci_local.sh (aucun profil Colima).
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

fige_verifier gestes.sh enveloppe.sh dossiers.conf copie/tools/ci_local.sh
fige_conf_controle

sous=${1-}
dbtest_e2e=0
dbtest_wt=""
dbtest_a_wt=0
case "$sous" in
  colima-start) [ $# -eq 1 ] || fige_arg_refuse colima-start ;;
  cli) [ $# -eq 2 ] || fige_arg_refuse cli ;;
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
