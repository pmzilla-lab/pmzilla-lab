#!/bin/zsh
# modele-geste v1
# Gabarit de tout fichier d'étape de l'auteur (change reduire-gestes-auteur-session, D6 ; R-20261205-45 G6). Les fichiers d'étape vivent hors Git (le dossier des étapes du lab) :
# la session recopie ce gabarit, change ETAPE_NOM et ETAPE_VERSION, remplit les deux lignes d'en-tête et écrit le corps sous « CORPS DU FICHIER ». Elle le fait passer par
# `python3 -I tools/simulation_geste.py <fichier>` (D7) avant de le remettre à l'auteur, qui n'écrit au plus que « fait » : la session lit le journal.
# Durée : <à remplir : minutes attendues>
# Résultat attendu : <à remplir : la ligne finale du journal et le code attendus>
#
# Journal : <etapes>/<nom>-<AAAAMMJJ-HHMMSS>.log (deux lancements du même jour restent distincts) et le lien <etapes>/<nom>.log vers le dernier ; chaque ligne y va, et à l'écran.
# Fin : le bandeau « ===== TERMINÉ : <nom> <version> ===== », la ligne « code <n> (OK|ÉCHEC) » et « Tu peux dire « fait » au chef d'orchestre. ».
# Corps : chaque commande qui agit passe par « faire <commande> » ; avec ETAPE_A_BLANC=1, faire n'imprime que « à blanc : <commande développée> » et rend 0 (l'essai de la session).
# Hors faire, seules les lectures de la liste fermée de tools/simulation_geste.py sont admises. Une fin anticipée : « sortir <code> ».
# Descripteurs : le corps garde 3 et 4 (sortie d'origine) ; une commande longue reçoit « 3>&- 4>&- » pour ne pas tenir l'écran d'origine après la fin.
set -u
ETAPE_NOM="modele-geste"; ETAPE_VERSION="v1"
ETAPE_DIR="${ETAPE_DIR:?dossier etapes du lab}"
A_BLANC="${ETAPE_A_BLANC:-0}"

# ===== DEBUT DU BLOC ===== (marqueur : BLOC-GESTE v1)
JOURNAL="$ETAPE_DIR/$ETAPE_NOM-$(date +%Y%m%d-%H%M%S).log"
ln -sfn "$(basename "$JOURNAL")" "$ETAPE_DIR/$ETAPE_NOM.log"
TEE_PID=""
FIFO=$(mktemp -u "${TMPDIR:-/tmp}/geste-tee.XXXXXX")
if [ -n "$FIFO" ] && mkfifo "$FIFO" 2>/dev/null; then
  ( trap '' INT TERM HUP; exec tee -a "$JOURNAL" ) < "$FIFO" &
  TEE_PID=$!
  exec 3>&1 4>&2 >"$FIFO" 2>&1
  rm -f "$FIFO"
else
  exec 3>&1 4>&2 >>"$JOURNAL" 2>&1   # repli sans tee : tout au journal seulement
fi
echo "$ETAPE_NOM $ETAPE_VERSION, $(date +%H:%M)$([ "$A_BLANC" = "1" ] && echo ', ESSAI À BLANC')"

code=1
ecrire() {   # une ligne au journal, directement (jamais à travers le tee), puis à l'écran d'origine s'il est encore là
  printf '%s\n' "$*" >> "$JOURNAL"
  { printf '%s\n' "$*" >&3; } 2>/dev/null
  return 0
}
fin() {
  trap '' INT TERM HUP PIPE
  exec 1>&3 2>&4
  if [ -n "$TEE_PID" ]; then
    local i=0
    while kill -0 "$TEE_PID" 2>/dev/null && [ "$i" -lt 20 ]; do sleep 0.1; i=$((i+1)); done
  fi
  case "$code" in 129|130|141|143) ecrire "interrompu (code $code) : voir le journal ci-dessus" ;; esac
  local etat="ÉCHEC"; [ "$code" -eq 0 ] && etat="OK"
  ecrire ""
  ecrire "===== TERMINÉ : $ETAPE_NOM $ETAPE_VERSION ====="
  ecrire "code $code ($etat)"
  ecrire "Tu peux dire « fait » au chef d'orchestre."
  [ "$A_BLANC" = "1" ] || osascript -e "display notification \"$ETAPE_NOM : code $code ($etat)\" with title \"PMZilla étapes\" sound name \"Glass\"" >/dev/null 2>&1
  exit "$code"
}
trap fin EXIT
trap 'code=130; exit 130' INT
trap 'code=143; exit 143' TERM
trap 'code=129; exit 129' HUP
trap 'code=141; exit 141' PIPE
sortir() { code="$1"; exit "$1"; }
SECRETS=()
faire() {   # la seule porte des commandes qui agissent : à blanc, elle imprime la commande développée (toute occurrence de la valeur des trois mots de passe masquée, lue dans l'environnement ou dans un NOM=valeur vu) et rend 0
  local a n v s ligne
  for n in PMZILLA_LAB_DB_PASSWORD PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS; do
    v="${(P)n:-}"
    [ -n "$v" ] && SECRETS+=("$v")
    for a in "$@"; do
      case "$a" in
        *"$n="*) v="${a#*"$n="}"; v="${v%%[[:space:];\'\"]*}"; [ -n "$v" ] && SECRETS+=("$v") ;;
      esac
    done
  done
  ligne="$*"
  for s in "${SECRETS[@]}"; do
    ligne="${ligne//"$s"/***}"
  done
  if [ "$A_BLANC" = "1" ]; then
    print -r -- "à blanc : $ligne"
    return 0
  fi
  print -r -- "+ $ligne"
  "$@"
}
# ===== FIN DU BLOC =====

# ===== CORPS DU FICHIER =====
sortir 0
