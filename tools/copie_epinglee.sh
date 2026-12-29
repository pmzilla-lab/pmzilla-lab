#!/bin/bash
# La copie épinglée (change test-strategy-pinned-copy, design D1) : un worktree Git détaché du dépôt de développement, au dernier commit vert de main
# (tools/copie_epinglee.py, design D2), dans le dossier de LAB_PINNED_TREE (variable PMZILLA_LAB_PINNED pour les tests ; défaut : copie-epinglee du dossier du lab).
#
#     bash tools/copie_epinglee.sh status [--json]   lecture seule : la copie, le dernier vert, en retard ou non (--json : seulement ici)
#     bash tools/copie_epinglee.sh create         crée la copie au dernier vert (geste unique de l'auteur), puis prépare les dépendances
#     bash tools/copie_epinglee.sh update         avance la copie au dernier vert, avance rapide seulement, puis prépare les dépendances
#     bash tools/copie_epinglee.sh verrouiller    pose le verrou de geste groupé (la mise à jour de nuit le respecte) ; deverrouiller le retire
#     bash tools/copie_epinglee.sh --help         affiche ce texte et les codes
#
# Codes : 0 créée, avancée, à jour ; 1 commande git en échec ; 2 usage ; 3 refusé dans une session Claude Code (create, update, verrouiller, deverrouiller) ;
#         4 copie absente (update, status) ou dossier occupé (create) ; 5 modifications locales dans la copie ; 6 copie sur une branche ou hors de l'historique
#         de main ; 8 status seulement : en retard sur le dernier vert ; 9 dépendances du nouveau code non préparées, après le mouvement ou, pour status, préparation échouée ou interrompue (marque dans le dossier Git de la copie : la mise à jour suivante la refait, même sans mouvement) ; 10 aucun commit vert
#         (ou source de preuve illisible) : rien ne bouge ; 11 verrou de geste groupé posé : rien ne bouge.
# La preuve est <dossier du lab>/portables-mac/preuve-lourde.tsv ; le verrou est le dossier <dossier du lab>/portables-mac/copie-epinglee.verrou.
# Jamais en arrière, jamais vers un commit sans ligne verte. Interdit au script : toute remise à zéro, tout nettoyage, tout changement de branche, tout retrait
# de la copie. Seuls l'auteur et la tâche de nuit déplacent la copie.
# Dépendances : uv sync --locked --script pour chaque script de tools/ qui a un bloc de dépendances et un fichier .lock, puis npm ci --ignore-scripts dans mothra/.
set -u

CMD=""
JSON=0
TETE=""
VERT=""
VERROU_PRIS=0
msg() { printf '%s\n' "$1"; }
jchaine() { if [ -n "$1" ]; then printf '"%s"' "$1"; else printf 'null'; fi; }
# status --json imprime toujours l'objet de D1, aussi quand status ne peut pas conclure (codes 1, 4, 5, 6, 10)
refus() {
  printf '%s\n' "$2" >&2
  if [ "$CMD" = status ] && [ "$JSON" -eq 1 ]; then
    case "$1" in
      1|4|5|6|9|10) printf '{"format": 1, "epingle": %s, "dernier_vert": %s, "en_retard": false, "raison": "%s"}\n' "$(jchaine "$TETE")" "$(jchaine "$VERT")" "$(printf '%s' "$2" | sed 's/[\\"]/\\&/g')" ;;
    esac
  fi
  exit "$1"
}

aide() {
  sed -n '2,18p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --help|-h) aide; exit 0 ;;
    --json) JSON=1 ;;
    create|update|status|verrouiller|deverrouiller) [ -z "$CMD" ] || refus 2 "copie épinglée : usage : create, update, status, verrouiller ou deverrouiller"; CMD=$1 ;;
    *) refus 2 "copie épinglée : usage : create, update, status, verrouiller ou deverrouiller" ;;
  esac
  shift
done
[ -n "$CMD" ] || refus 2 "copie épinglée : usage : create, update, status, verrouiller ou deverrouiller"
[ "$JSON" -eq 0 ] || [ "$CMD" = status ] || refus 2 "copie épinglée : --json n'existe que pour status"

# Une session Claude Code ne déplace jamais la copie : refus avant toute commande git (status est permis partout).
if [ "$CMD" != status ] && [ -n "${CLAUDECODE+x}" ]; then refus 3 "copie épinglée : refusé dans une session Claude Code"; fi

chemin_script="${BASH_SOURCE[0]}"
DEV=$(cd "$(dirname "$chemin_script")/.." 2>/dev/null && git rev-parse --show-toplevel 2>/dev/null)
# Lancée depuis la copie figée de l'enveloppe gestes.sh (change guard-delegation-colima-pinned-shape, D5), le dossier du script n'est pas un dépôt : le dépôt de développement est alors
# l'espace de travail que l'enveloppe pose dans PMZILLA_LAB_WORKSPACE. Remplace : rien. Retrait : avec la sous-commande copie-epinglee.
[ -n "$DEV" ] || DEV=$(cd "${PMZILLA_LAB_WORKSPACE:-/nonexistent}" 2>/dev/null && git rev-parse --show-toplevel 2>/dev/null)
[ -n "$DEV" ] && DEV=$(cd "$DEV" && pwd -P)
[ -n "$DEV" ] || refus 1 "copie épinglée : dépôt de développement introuvable"
. "$(dirname "$chemin_script")/lab_paths.sh"
lab_paths_init || refus 1 "copie épinglée : dossier du lab introuvable"
PINNED=$LAB_PINNED_TREE
PREUVE="$LAB_FOLDER/portables-mac/preuve-lourde.tsv"
VERROU="$LAB_FOLDER/portables-mac/copie-epinglee.verrou"
COMMANDE_LEVEE="bash tools/copie_epinglee.sh deverrouiller"

# Verrou de geste groupé (F8) : un dossier ; create et update refusent (11) quand un autre le tient, update le tient lui-même et le rend à sa sortie.
# Le détenteur update ou create écrit son pid dans le verrou (F17) : status distingue une mise à jour en cours d'un verrou resté ; le verrou posé par verrouiller n'a pas de pid.
verrou_poser() { mkdir -p "$(dirname "$VERROU")" 2>/dev/null && mkdir "$VERROU" 2>/dev/null; }
verrou_rendre() { if [ "$VERROU_PRIS" -eq 1 ]; then rm -f "$VERROU/pid" 2>/dev/null; rmdir "$VERROU" 2>/dev/null; fi; VERROU_PRIS=0; }
verrou_tenir() {
  verrou_poser || refus 11 "copie épinglée : un geste groupé tient le verrou de la copie ; pour le lever : $COMMANDE_LEVEE"
  VERROU_PRIS=1
  trap verrou_rendre EXIT
  printf '%s\n' "$$" > "$VERROU/pid" 2>/dev/null || true
}
# Le pid du détenteur s'il vit encore (kill -0), sinon rien
verrou_detenteur_vivant() {
  local pid
  pid=$(cat "$VERROU/pid" 2>/dev/null) || return 1
  case "$pid" in ''|*[!0-9]*) return 1 ;; esac
  kill -0 "$pid" 2>/dev/null && printf '%s' "$pid"
}

court() { git -C "$DEV" rev-parse --short "$1" 2>/dev/null || printf '%s' "$1"; }

# Le dernier commit vert : la fonction de service ; rien de plus ne s'invente ici. Sort avec 10 sans rien déplacer.
dernier_vert() {
  VERT=$(python3 -I "$DEV/tools/copie_epinglee.py" dernier-vert --repo "$DEV" --preuve-lourde "$PREUVE" 2>/dev/null) || VERT=""
  [ -n "$VERT" ] || refus 10 "copie épinglée : aucun commit vert"
}

# 0 si la copie est un worktree du dépôt de développement
copie_valide() {
  local haut commun_c commun_d
  [ -d "$PINNED" ] || return 1
  haut=$(git -C "$PINNED" rev-parse --show-toplevel 2>/dev/null) || return 1
  [ "$(cd "$haut" && pwd -P)" = "$(cd "$PINNED" && pwd -P)" ] || return 1
  commun_c=$(cd "$PINNED" && cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P) || return 1
  commun_d=$(cd "$DEV" && cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P) || return 1
  [ -n "$commun_c" ] && [ "$commun_c" = "$commun_d" ]
}

# Pose TETE ; sort avec 4, 6, 5 si la copie ne convient pas
etat_copie() {
  [ -e "$PINNED" ] || refus 4 "copie épinglée : copie absente"
  copie_valide || refus 4 "copie épinglée : le dossier existe et n'est pas la copie"
  if git -C "$PINNED" symbolic-ref -q HEAD >/dev/null 2>&1; then refus 6 "copie épinglée : la copie est sur une branche"; fi
  TETE=$(git -C "$PINNED" rev-parse --verify -q HEAD 2>/dev/null) || refus 1 "copie épinglée : commande git en échec"
  git -C "$DEV" merge-base --is-ancestor "$TETE" refs/heads/main 2>/dev/null || refus 6 "copie épinglée : la copie n'est pas sur un ancêtre de main"
  [ -z "$(git -C "$PINNED" status --porcelain 2>/dev/null)" ] || refus 5 "copie épinglée : modifications locales dans la copie"
}

# Marque d'échec de préparation (F11) : un fichier dans le dossier Git de la copie, hors de l'arbre suivi ; posée avant chaque préparation, retirée à la réussite.
# Un échec (9) ou un arrêt forcé (124) la laisse : la mise à jour suivante prépare de nouveau, même sans mouvement, et status ne rend pas 0.
marque_echec() { local g; g=$(git -C "$PINNED" rev-parse --absolute-git-dir 2>/dev/null) && printf '%s/pm-preparation-echouee' "$g"; }
marque_posee() { local m; m=$(marque_echec) && [ -e "$m" ]; }
# Pose la marque (F16) avant tout mouvement de la copie ; sans elle, un arrêt après le mouvement laisserait une copie « à jour » non préparée : la pose en échec est un refus (9).
marque_poser() { local m; m=$(marque_echec) && : > "$m" 2>/dev/null; }
marque_poser_ou_refuser() { marque_poser || refus 9 "copie épinglée : marque d'échec de préparation impossible à poser, rien ne bouge"; }

preparer() {
  local lock script marque
  marque_poser_ou_refuser
  marque=$(marque_echec)
  for lock in "$PINNED"/tools/*.py.lock; do
    [ -f "$lock" ] || continue
    script=${lock%.lock}
    [ -f "$script" ] && grep -q '^# /// script' "$script" || continue
    if ! ( cd "$PINNED" && uv sync --locked --script "tools/$(basename "$script")" >/dev/null 2>&1 ); then
      echo "copie épinglée : dépendances non préparées ($(basename "$script"))" >&2
      exit 9
    fi
  done
  if [ -f "$PINNED/mothra/package.json" ]; then
    ( cd "$PINNED/mothra" && npm ci --ignore-scripts >/dev/null 2>&1 ) || { echo "copie épinglée : dépendances non préparées (mothra)" >&2; exit 9; }
  fi
  rm -f "$marque"
  msg "copie épinglée : dépendances préparées"
}

cmd_create() {
  verrou_tenir
  [ ! -e "$PINNED" ] || refus 4 "copie épinglée : le dossier existe déjà"
  dernier_vert
  git -C "$DEV" worktree add -q --detach "$PINNED" "$VERT" >/dev/null 2>&1 || refus 1 "copie épinglée : commande git en échec"
  marque_poser_ou_refuser
  msg "copie épinglée : créée sur $(court "$VERT")"
  preparer
  exit 0
}

cmd_update() {
  verrou_tenir
  etat_copie
  dernier_vert
  if [ "$TETE" = "$VERT" ]; then
    msg "copie épinglée : à jour sur $(court "$VERT")"
    ! marque_posee || preparer
  elif git -C "$DEV" merge-base --is-ancestor "$VERT" "$TETE" 2>/dev/null; then
    msg "copie épinglée : en avance sur le dernier vert $(court "$VERT"), inchangée"
    ! marque_posee || preparer
  elif git -C "$DEV" merge-base --is-ancestor "$TETE" "$VERT" 2>/dev/null; then
    marque_poser_ou_refuser
    git -C "$PINNED" checkout -q --detach "$VERT" >/dev/null 2>&1 || refus 1 "copie épinglée : commande git en échec"
    msg "copie épinglée : avancée de $(court "$TETE") à $(court "$VERT")"
    preparer
  else
    refus 6 "copie épinglée : la copie n'est pas sur la ligne du dernier vert"
  fi
  exit 0
}

cmd_status() {
  local etat
  # Un verrou resté (arrêt forcé, coupure) est dit, jamais levé ici ; en --json le texte va sur la sortie d'erreur pour garder l'objet seul sur la sortie standard.
  if [ -d "$VERROU" ]; then
    local pid phrase
    if pid=$(verrou_detenteur_vivant); then phrase="copie épinglée : le verrou de geste groupé est tenu par une mise à jour en cours (processus $pid) ; ne pas le lever"
    else phrase="copie épinglée : le verrou de geste groupé est posé ; à lever seulement si aucune mise à jour n'est en cours : $COMMANDE_LEVEE"; fi
    if [ "$JSON" -eq 1 ]; then printf '%s\n' "$phrase" >&2; else msg "$phrase"; fi
  fi
  etat_copie
  dernier_vert
  if marque_posee; then refus 9 "copie épinglée : dépendances non préparées (la dernière préparation a échoué ou a été interrompue)"; fi
  if [ "$TETE" = "$VERT" ]; then etat=a_jour; msg_humain="copie épinglée : à jour sur $(court "$VERT")"
  elif git -C "$DEV" merge-base --is-ancestor "$VERT" "$TETE" 2>/dev/null; then etat=en_avance; msg_humain="copie épinglée : en avance sur le dernier vert $(court "$VERT")"
  else etat=en_retard; msg_humain="copie épinglée : en retard sur le dernier vert $(court "$VERT")"; fi
  if [ "$JSON" -eq 1 ]; then
    printf '{"format": 1, "epingle": "%s", "dernier_vert": "%s", "en_retard": %s, "raison": null}\n' "$TETE" "$VERT" "$([ "$etat" = en_retard ] && echo true || echo false)"
  else
    msg "$msg_humain"
  fi
  [ "$etat" != en_retard ] || exit 8
  exit 0
}

cmd_verrouiller() {
  verrou_poser || refus 11 "copie épinglée : le verrou de geste groupé est déjà posé ; pour le lever : $COMMANDE_LEVEE"
  msg "copie épinglée : verrou posé"
  exit 0
}

cmd_deverrouiller() {
  verrou_detenteur_vivant >/dev/null && refus 11 "copie épinglée : une mise à jour est en cours, le verrou n'est pas levé"
  rm -f "$VERROU/pid" 2>/dev/null
  rmdir "$VERROU" 2>/dev/null
  msg "copie épinglée : verrou retiré"
  exit 0
}

case "$CMD" in
  create) cmd_create ;;
  update) cmd_update ;;
  status) cmd_status ;;
  verrouiller) cmd_verrouiller ;;
  deverrouiller) cmd_deverrouiller ;;
esac
