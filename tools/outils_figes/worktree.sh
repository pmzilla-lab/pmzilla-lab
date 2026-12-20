#!/bin/bash
# PMZilla Lab : enveloppe figée de la création d'un worktree (niveau 2 du bac à sable, design D4, D9, D12 ; tâches 7.5 et 7.7 ; R-20261109-12, réponse 2).
#
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/worktree.sh add <branche> <base>
#     /bin/bash --noprofile --norc -p <dossier personnel>/.pmzilla-lab/outils-figes/worktree.sh remove <branche>
#
# Sous le bac à sable, `git worktree add` écrit des chemins refusés (commondir, gitdir, le fichier .git du worktree) : une session ne peut plus
# créer le worktree où commence une branche de travail. Cette enveloppe le crée hors du bac à sable, et ne fait rien d'autre :
#  - sous-commandes `add`, avec exactement deux arguments (sinon 96), et `remove` (plus bas) seulement ;
#  - nom de branche vide, commençant par `main`, commençant par un tiret ou invalide pour git : 96, ligne « argument refusé : branche » ;
#  - base qui n'est pas une branche locale : 96, ligne « argument refusé : base » ;
#  - la branche <branche> est créée depuis <base> et son worktree sous le dossier des worktrees, en `wt-<nom>`, <nom> étant le nom de branche
#    dont chaque `/` devient `-` (spec/exemple-n2 donne wt-spec-exemple-n2) ; dépôt : le workspace de dossiers.conf ;
#  - une branche locale qui existe déjà (R-20261110-18 Q2, -22 Q10) est reprise : le worktree est créé sur elle, sans -b, sans la recréer ni la
#    ramener sur <base> ; ouverte dans un autre worktree, git refuse et son code est rendu tel quel (aucun code ajouté) ;
#  - le réglage local du chemin de la liste des noms sensibles (`noms` de dossiers.conf, jamais ouverte : test d'existence, code 3 si absente avant
#    toute création) est posé dans .claude/settings.local.json du worktree, comme tools/worktree.sh, quand git l'ignore ; jamais à travers un lien ;
#    si le réglage n'est pas ignoré par Git, l'enveloppe crée quand même le worktree, avertit et rend 0 (l'outil du dépôt, lui, refuse en 5) ;
#  - aucun autre programme que git (et mkdir, pour ce dossier) : jamais `npm ci`, ni un script d'installation, ni un crochet écrit ici (les crochets
#    de git sont ceux du dépôt, que la session ne peut pas écrire). La session lance l'installation des dépendances par l'enveloppe figée npm_ci.sh (R-20261110-24), jamais `npm ci` elle-même sous le bac.
# Le code de git est rendu tel quel ; le relevé des empreintes est contrôlé d'abord (97).
# Ne remplace pas tools/worktree.sh, que la session ne peut plus lancer sous le bac à sable pour créer un worktree (il écrit les mêmes chemins).
# Remplace : `git worktree add` lancé par la session. Retrait : avec le bac à sable.
#
# `remove <branche>` (change session-gestures-transfer, tâche 1.3, design D3 ; R-20261118-03 (3), R-20261118-05 (1) et (4)) : exactement un argument (sinon 96, « argument refusé : branche »).
# Dans cet ordre, au premier échec l'arrêt : (1) nom de branche comme pour `add`, et branche locale (96, « argument refusé : branche ») ; (2) aucun verrou de fin vivant (95, « retrait refusé : fin
# en cours » ; un verrou dont le pid est mort est périmé, un verrou sans pid lisible est vivant) ; (3) le worktree de la branche, quand elle en a un, est un worktree valide sous le dossier des
# worktrees et propre, fichiers non suivis compris (95, « worktree non propre ») ; (4) aucun processus n'a son dossier courant dans ce worktree ni sous lui (`lsof -a -d cwd`, la vérification de la
# porte (8) du train ; 95, « processus actif dans le worktree ») ; (5) un sommet qui n'est pas dans main est écrit en patch binaire (de la base commune avec main au sommet) dans le dossier de
# la clé `patchs` de dossiers.conf, relu, et son identifiant (`git patch-id --stable`) comparé à celui de la branche ; fichier vide ou différent : fichier retiré, 95, « patch non vérifié » ; clé
# absente ou dossier absent : 97 sur dossiers.conf ; un sommet déjà dans main n'a pas besoin de patch ; (6) l'étiquette locale archive/<branche> est posée sur le sommet exact ; une étiquette
# sur un autre sommet : 95, « étiquette archive sur un autre sommet » ; une étiquette impossible à poser : 95, « étiquette archive absente » ; (7) `git worktree remove` sans --force : un code
# non nul de git est rendu tel quel et rien d'autre ne tourne ; (8) `git branch -D` seulement après relecture de l'étiquette sur le sommet lu à l'étape 6 (sinon 95, « étiquette archive absente »).
# Succès : 0, « retrait fait (étiquette archive posée, patch vérifié) » ou « (étiquette archive posée, branche déjà dans main) ». Rien n'est poussé (ni branche, ni étiquette, ni suppression distante),
# jamais --force, aucune ligne n'imprime le nom de la branche. Un worktree sale reste à l'auteur (R-20261118-05 (4)).
# Remplace : le fichier d'étape de l'auteur pour chaque retrait de worktree et de branche locale (orchestration §13). Retrait : avec le bac à sable, ou quand un incident rend le geste à l'auteur (D8).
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

fige_verifier worktree.sh enveloppe.sh dossiers.conf
fige_conf_controle

sous=${1-}
case "$sous" in
  add) [ $# -le 3 ] || fige_arg_refuse base ;;
  remove) [ $# -eq 2 ] || fige_arg_refuse branche ;;
  *) fige_sous_refusee "$sous" ;;
esac
branche=${2-}
base=${3-}

maison=$(fige_conf_exige maison) || exit 97
workspace=$(fige_conf_exige workspace) || exit 97
worktrees=$(fige_conf_exige worktrees) || exit 97
crochets=$(fige_conf_exige crochets) || exit 97
fige_git_cfg "$crochets"

# Toute commande git tourne sous `env -i` : les variables GIT_* de la session (dossier Git, index, configuration) ne passent jamais ; la configuration de git
# est celle de fige_git_cfg (les crochets du dépôt, pas de moniteur de système de fichiers).
fige_git() { /usr/bin/env -i "PATH=/usr/bin:/bin:/usr/sbin:/sbin" "HOME=$maison" "GIT_TERMINAL_PROMPT=0" "LC_ALL=C" "${GIT_CFG[@]}" git "$@"; }

# Un nom que git développerait (`HEAD`, `@{-1}`, `main@{1}`...) n'est jamais une branche ni une base.
case "$branche" in ""|main*|-*|HEAD|*"@{"*) fige_arg_refuse branche ;; esac
fige_git check-ref-format --branch "$branche" >/dev/null 2>&1 || fige_arg_refuse branche

if [ "$sous" = remove ]; then
  # (1) la branche est locale
  fige_git -C "$workspace" show-ref --verify --quiet "refs/heads/$branche" || fige_arg_refuse branche
  # (2) aucun verrou de fin vivant
  ! fige_verrou_vivant "$workspace/.git" || fige_etat_refuse "retrait refusé : fin en cours"
  # (3) le worktree de la branche, quand elle en a un : valide, sous le dossier des worktrees, propre (fichiers non suivis compris)
  liste=$(fige_git -C "$workspace" worktree list --porcelain 2>/dev/null) || liste=""
  courant=""
  dossier_wt=""
  while IFS= read -r ligne; do
    case "$ligne" in
      "worktree "*) courant=${ligne#worktree } ;;
      "branch refs/heads/$branche") dossier_wt=$courant ;;
    esac
  done <<< "$liste"
  phys_wt=""
  if [ -n "$dossier_wt" ]; then
    fige_worktree_valide "$dossier_wt" || fige_etat_refuse "retrait refusé : worktree non propre"
    phys_wt=$(fige_physique "$dossier_wt")
    etat=$(fige_git -C "$phys_wt" status --porcelain --untracked-files=all 2>/dev/null) || fige_etat_refuse "retrait refusé : worktree non propre"
    [ -z "$etat" ] || fige_etat_refuse "retrait refusé : worktree non propre"
    # (4) aucun processus n'a son dossier courant dans ce worktree ni sous lui (échec fermé quand lsof manque)
    command -v lsof >/dev/null 2>&1 || fige_etat_refuse "retrait refusé : processus actif dans le worktree"
    procs=$(lsof -a -d cwd -Fn 2>/dev/null) || true
    while IFS= read -r ligne; do
      case "$ligne" in
        "n$phys_wt"|"n$phys_wt"/*) fige_etat_refuse "retrait refusé : processus actif dans le worktree" ;;
      esac
    done <<< "$procs"
  fi
  # (5) le patch, quand le sommet n'est pas dans main : écrit, relu, identifiant comparé à celui de la branche
  sommet=$(fige_git -C "$workspace" rev-parse --verify -q "refs/heads/$branche^{commit}") || fige_arg_refuse branche
  hors=$(fige_git -C "$workspace" rev-list --count "refs/heads/main..$sommet" 2>/dev/null) || hors=""
  case "$hors" in ""|*[!0-9]*) fige_etat_refuse "retrait refusé : patch non vérifié" ;; esac
  if [ "$hors" -gt 0 ]; then
    patchs=$(fige_conf_exige patchs) || exit 97
    [ -d "$patchs" ] || fige_97 dossiers.conf
    # Revue Opus de C1, B2 : le dossier des patchs reste hors de toute écriture de la session (la session écrit le diff de la branche, que l'enveloppe copie ici hors du bac à sable).
    # Une clé `patchs` qui tombe sous ou sur un dossier où la session écrit est refusée : etapes, worktrees, workspace, le dossier du scratchpad et brouillons (voisin de etapes).
    phys_patchs=$(fige_physique "$patchs") || fige_97 dossiers.conf
    etapes_conf=$(fige_conf_exige etapes) || exit 97
    scratch_conf=$(fige_conf_exige scratchpad) || exit 97
    # Seconde revue de C1, R9 : le cache de uv (clé cache_uv) est aussi un dossier où le bac à sable laisse la session écrire (l'autre cache du dossier personnel est laissé : décision de la session).
    cache_conf=$(fige_conf_exige cache_uv) || exit 97
    for interdit in "$etapes_conf" "$worktrees" "$workspace" "$scratch_conf" "${etapes_conf%/*}/brouillons" "$cache_conf"; do
      phys_interdit=$(fige_physique "$interdit") || continue
      case "$phys_patchs/" in "$phys_interdit"/*) fige_refuse 97 "dossiers.conf : la clé patchs est sous un dossier où la session écrit ; aucun patch n'est écrit" ;; esac
    done
    fichier="$patchs/${branche//\//-}-${sommet:0:12}.patch"
    # Ni lien ni fichier déjà là : un nom prévisible posé d'avance par la session ne reçoit jamais le diff (95) ; l'écriture se fait sous set -C (O_EXCL), jamais à travers un lien.
    if [ -e "$fichier" ] || [ -L "$fichier" ]; then fige_etat_refuse "retrait refusé : patch non vérifié"; fi
    if ! ( set -C; fige_git -C "$workspace" diff --binary "refs/heads/main...$sommet" 2>/dev/null > "$fichier" ); then
      [ -L "$fichier" ] || rm -f -- "$fichier"
      fige_etat_refuse "retrait refusé : patch non vérifié"
    fi
    attendu=$(fige_git -C "$workspace" diff --binary "refs/heads/main...$sommet" 2>/dev/null | fige_git -C "$workspace" patch-id --stable | cut -d' ' -f1)
    lu=$(fige_git -C "$workspace" patch-id --stable < "$fichier" | cut -d' ' -f1)
    if [ ! -s "$fichier" ] || [ -z "$attendu" ] || [ "$attendu" != "$lu" ]; then
      rm -f -- "$fichier"
      fige_etat_refuse "retrait refusé : patch non vérifié"
    fi
  fi
  # (6) l'étiquette locale archive/<branche> sur le sommet exact
  etiquette="archive/$branche"
  if pose=$(fige_git -C "$workspace" rev-parse --verify -q "refs/tags/$etiquette^{commit}" 2>/dev/null); then
    [ "$pose" = "$sommet" ] || fige_etat_refuse "retrait refusé : étiquette archive sur un autre sommet"
  else
    fige_git -C "$workspace" tag "$etiquette" "$sommet" >/dev/null 2>&1 || fige_etat_refuse "retrait refusé : étiquette archive absente"
  fi
  # (7) le worktree, sans --force : le code de git est rendu tel quel et rien d'autre ne tourne
  if [ -n "$dossier_wt" ]; then
    fige_git -C "$workspace" worktree remove -- "$phys_wt"
    code=$?
    [ "$code" -eq 0 ] || exit "$code"
  fi
  # (8) la branche, après relecture de l'étiquette sur le sommet lu à l'étape 6
  relu=$(fige_git -C "$workspace" rev-parse --verify -q "refs/tags/$etiquette^{commit}" 2>/dev/null) || relu=""
  [ "$relu" = "$sommet" ] || fige_etat_refuse "retrait refusé : étiquette archive absente"
  fige_git -C "$workspace" branch -D -- "$branche" >/dev/null || exit $?
  if [ "$hors" -gt 0 ]; then fige_dire "retrait fait (étiquette archive posée, patch vérifié)"
  else fige_dire "retrait fait (étiquette archive posée, branche déjà dans main)"; fi
  exit 0
fi

case "$base" in ""|-*|HEAD|*"@{"*) fige_arg_refuse base ;; esac
fige_git -C "$workspace" show-ref --verify --quiet "refs/heads/$base" || fige_arg_refuse base

noms=$(fige_conf_exige noms) || exit 97
[ -f "$noms" ] || fige_refuse 3 "liste des noms sensibles absente ; rien n'est créé"       # existence seulement : la liste n'est jamais ouverte

nom=${branche//\//-}
dossier="$worktrees/wt-$nom"
if fige_git -C "$workspace" show-ref --verify --quiet "refs/heads/$branche"; then
  # Branche locale existante : le worktree est créé sur elle, sans -b, et la branche n'est ni recréée ni ramenée sur la base. Si elle est déjà ouverte
  # dans un autre worktree, git refuse et son code est rendu tel quel.
  fige_git -C "$workspace" worktree add -- "$dossier" "$branche"
else
  fige_git -C "$workspace" worktree add -b "$branche" -- "$dossier" "refs/heads/$base"
fi
code=$?
[ "$code" -eq 0 ] || exit "$code"

# Réglage local du chemin de la liste des noms sensibles, comme tools/worktree.sh (qui refuse en 5 quand le réglage n'est pas ignoré ; ici le worktree
# existe déjà, on avertit et on rend 0) : posé seulement quand git l'ignore dans le worktree créé, jamais à
# travers un lien (ce que la branche porte dans .claude est écrit par la session) ; sinon rien n'est écrit, un avertissement, et le code reste 0.
reglage=".claude/settings.local.json"
if fige_git -C "$dossier" check-ignore -q -- "$reglage" 2>/dev/null; then
  mkdir -p -- "$dossier/.claude" 2>/dev/null
  if [ -d "$dossier/.claude" ] && [ ! -L "$dossier/.claude" ] && [ ! -L "$dossier/$reglage" ] && fige_sous "$dossier/$reglage" "$dossier"; then
    echappe=${noms//\\/\\\\}; echappe=${echappe//\"/\\\"}
    printf '{\n  "env": {\n    "PMZILLA_LAB_SENSITIVE_NAMES": "%s",\n    "PMZILLA_NOMS": "%s"\n  }\n}\n' "$echappe" "$echappe" > "$dossier/$reglage" \
      || fige_dire "réglage local non écrit"
  else
    fige_dire "réglage local non écrit : .claude n'est pas un dossier du worktree"
  fi
else
  fige_dire "réglage local non posé : $reglage n'est pas ignoré par Git"
fi
exit 0
