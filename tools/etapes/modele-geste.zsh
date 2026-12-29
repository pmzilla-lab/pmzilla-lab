#!/bin/zsh
# modele-geste v1
# Gabarit de tout fichier d'étape de l'auteur. Les fichiers d'étape vivent hors Git (le dossier des étapes) :
# la session recopie ce gabarit, change ETAPE_NOM et ETAPE_VERSION, remplit les deux lignes d'en-tête et la ligne des mots de passe (STEP_PASSWORD_*, depuis workshop.json,
# section simulation_geste) et écrit le corps sous « CORPS DU FICHIER ». Elle le fait passer par
# `python3 -I tools/simulation_geste.py <fichier>` avant de le remettre à l'auteur, qui n'écrit au plus que « fait » : la session lit le journal.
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
ETAPE_DIR="${ETAPE_DIR:?dossier etapes}"
A_BLANC="${ETAPE_A_BLANC:-0}"
STEP_PASSWORD_PREFIX=(); STEP_PASSWORD_NAMES=()

# ===== DEBUT DU BLOC ===== (marqueur : BLOC-GESTE v2)
case "$ETAPE_DIR" in /*) ;; *) ETAPE_DIR="$PWD/$ETAPE_DIR" ;; esac   # chemin absolu : le corps peut changer de dossier
JOURNAL="$ETAPE_DIR/$ETAPE_NOM-$(date +%Y%m%d-%H%M%S).log"
# Dossier des étapes absent, fichier ou non inscriptible : refus avant toute action, rien de modifié, code 78. La preuve est la création du journal.
{ [ -d "$ETAPE_DIR" ] && [ -w "$ETAPE_DIR" ] && [ -x "$ETAPE_DIR" ] && { : >> "$JOURNAL"; } 2>/dev/null; } || { printf 'pas encore prêt : dossier des étapes absent ou non inscriptible : %s\n' "$ETAPE_DIR" >&2; exit 78; }
JOURNAL_ID="$(ls -di "$JOURNAL")"; journal_ok=1
ln -sfn "$(basename "$JOURNAL")" "$ETAPE_DIR/$ETAPE_NOM.log"
TEE_PID=""
FIFO=$(mktemp -u "${TMPDIR:-/tmp}/geste-tee.XXXXXX")
if [ -n "$FIFO" ] && mkfifo "$FIFO" 2>/dev/null; then
  ( trap '' INT TERM HUP; exec tee -a "$JOURNAL" ) < "$FIFO" &
  TEE_PID=$!
  exec 3>&1 4>&2 >"$FIFO" 2>&1
  rm -f "$FIFO"
else
  { true >>"$JOURNAL"; } 2>/dev/null || { printf '%s\n' "journal impossible à écrire : rien n'est lancé" >&2; exit 78; }   # ni FIFO ni journal : refus dit avant la redirection
  exec 3>&1 4>&2 >>"$JOURNAL" 2>&1   # repli sans tee : tout au journal seulement
fi
ecrire() {   # une ligne au journal, directement (jamais à travers le tee), puis à l'écran d'origine s'il est encore là
  { printf '%s\n' "$*" >> "$JOURNAL"; } 2>/dev/null || { journal_ok=0; kill -USR2 $$ 2>/dev/null; }   # le signal : un sous-shell ou un tube ne change pas la variable du geste
  { printf '%s\n' "$*" >&3; } 2>/dev/null
  return 0
}
trap 'journal_ok=0' USR2   # posé avant le premier ecrire, et laissé actif pendant fin()
journal_intact() {   # le journal est là, inscriptible et porte encore sa première ligne
  [ -f "$JOURNAL" ] && [ -w "$JOURNAL" ] && grep -qxF -- "$ENTETE" "$JOURNAL" 2>/dev/null
}
ENTETE="$ETAPE_NOM $ETAPE_VERSION, $(date +%H:%M)$([ "$A_BLANC" = "1" ] && echo ', ESSAI À BLANC')"
ecrire "$ENTETE"; [ "$journal_ok" -eq 1 ] || { printf '%s\n' "journal impossible à écrire : rien n'est lancé" >&4; exit 78; }   # sans cette ligne au journal, rien ne part

code=1
fin() {
  trap '' INT TERM HUP PIPE USR1
  en_fin=1
  exec 1>&3 2>&4
  [ "${+functions[avant_fin]}" -eq 0 ] || avant_fin   # crochet du corps du geste, avant la fin du journal
  if [ -n "$TEE_PID" ]; then
    local i=0
    while kill -0 "$TEE_PID" 2>/dev/null && [ "$i" -lt 20 ]; do sleep 0.1; i=$((i+1)); done
    kill -KILL "$TEE_PID" 2>/dev/null   # EOF perdu sur le FIFO : tee a tout lu, il ne finirait jamais
  fi
  # Avant toute écriture : toujours le fichier créé au départ, et encore inscriptible ; sinon code 9, jamais 0 ni 78
  { [ "$(ls -di "$JOURNAL" 2>/dev/null)" = "$JOURNAL_ID" ] && { : >> "$JOURNAL"; } 2>/dev/null; } || journal_ok=0
  journal_intact || journal_ok=0   # vidé ou tronqué de sa première ligne : perdu aussi
  [ "$journal_ok" -eq 1 ] || [ "$code" -ne 0 ] || code=9
  case "$code" in 129|130|141|143) ecrire "interrompu (code $code) : voir le journal ci-dessus" ;; esac
  local etat="ÉCHEC"; [ "$code" -eq 0 ] && etat="OK"
  local bloc
  bloc="$(printf '%s\n' "===== TERMINÉ : $ETAPE_NOM $ETAPE_VERSION =====" "code $code ($etat)" "Tu peux dire « fait » au chef d'orchestre.")"
  if [ "$journal_ok" -eq 1 ]; then   # le bandeau n'est montré qu'une fois relu dans le journal
    { printf '\n%s\n' "$bloc" >> "$JOURNAL"; } 2>/dev/null
    [[ "$(tail -n 20 "$JOURNAL" 2>/dev/null)" == *"$bloc"* ]] || journal_ok=0
  fi
  if [ "$journal_ok" -eq 1 ]; then
    { printf '\n%s\n' "$bloc" >&3; } 2>/dev/null
  else
    [ "$code" -ne 0 ] || code=9
    etat="ÉCHEC"
    local suite="${MESSAGE_PERDU:-}"
    [ -n "$suite" ] || suite="des actions ont pu être faites, vérifier l'état avant tout rejeu"
    ecrire "journal perdu ou incomplet : la fin du geste n'est pas prouvée ; $suite"
    ecrire ""
    ecrire "===== TERMINÉ : $ETAPE_NOM $ETAPE_VERSION ====="
    ecrire "code $code ($etat)"
    ecrire "Tu peux dire « fait » au chef d'orchestre."
  fi
  [ "$A_BLANC" = "1" ] || osascript -e "display notification \"$ETAPE_NOM : code $code ($etat)\" with title \"étapes\" sound name \"Glass\"" >/dev/null 2>&1
  exit "$code"
}
trap fin EXIT
trap 'code=130; exit 130' INT
trap 'code=143; exit 143' TERM
trap 'code=129; exit 129' HUP
trap 'code=141; exit 141' PIPE
trap 'code=7; exit 7' USR1
sortir() { code="$1"; exit "$1"; }
step_names_ok() {   # deux tableaux (une variable d'environnement est un texte : refusée), un seul préfixe, des noms de cette forme qui commencent par lui
  [[ "${parameters[STEP_PASSWORD_PREFIX]:-}" == array* && "${parameters[STEP_PASSWORD_NAMES]:-}" == array* ]] || return 1
  (( ${#STEP_PASSWORD_PREFIX} == 1 && ${#STEP_PASSWORD_NAMES} >= 1 )) || return 1
  local form='^[A-Za-z_][A-Za-z0-9_]*$' prefix="${STEP_PASSWORD_PREFIX[1]}" n
  [[ "$prefix" =~ "$form" ]] || return 1
  for n in "${STEP_PASSWORD_NAMES[@]}"; do
    [[ "$n" =~ "$form" && "$n" == "$prefix"* ]] || return 1
  done
}
step_names_ok || { ecrire "réglage des mots de passe absent ou illisible : rien n'est lancé"; sortir 2; }
typeset -r STEP_PASSWORD_PREFIX STEP_PASSWORD_NAMES
SECRETS=()
typeset -aU SECRETS
NOM_SECRET="(${STEP_PASSWORD_PREFIX[1]}[A-Za-z0-9_]*|PGPASSWORD|POSTGRES_PASSWORD)="
connues() {   # valeurs entières des mots de passe de l'environnement (les *_FILE sont des chemins)
  local n v
  for n in ${(k)parameters[(I)${STEP_PASSWORD_PREFIX[1]}*]} PGPASSWORD POSTGRES_PASSWORD; do
    [[ "$n" != *_FILE ]] || continue
    v="${(P)n:-}"
    [ -z "$v" ] || SECRETS+=("$v")
  done
}
masquer() {   # ligne masquée dans REPLY : sur la ligne d'origine, l'union de l'adresse de connexion (du « : » au dernier @), de tout ce qui suit un NOM=, et de chaque occurrence d'une valeur retenue
  local a n v vu reste nom s avant ligne
  local -i i debut zone fin_zone pos decalage
  local MATCH MBEGIN MEND
  local -a match mbegin mend couvert
  # Calcul du BLOC-GESTE v1, gardé tel quel : SECRETS = ce qu'il retenait, plus tout ce que la suite ajoute (non-recul).
  for n in "${STEP_PASSWORD_NAMES[@]}"; do
    v="${(P)n:-}"
    [ -n "$v" ] && SECRETS+=("$v")
    for a in "$@"; do
      case "$a" in
        *"$n="*) v="${a#*"$n="}"; v="${v%%[[:space:];\'\"]*}"; [ -n "$v" ] && SECRETS+=("$v") ;;
      esac
    done
  done
  couvert=(); debut=0
  for a in "$@"; do
    zone=0; fin_zone=0
    if [[ "$a" == *://*:*@* ]]; then
      vu="${a#*://}"; vu="${vu#*:}"
      if [[ "$vu" == *@* && -n "${vu%@*}" ]]; then
        SECRETS+=("${vu%@*}")
        zone=$(( ${#a} - ${#vu} )); fin_zone=$(( zone + ${#${vu%@*}} ))
        for ((i = zone + 1; i <= fin_zone; i++)); do couvert[debut+i]=1; done
      fi
    fi
    reste="$a"; pos=0
    while [[ "$reste" =~ "$NOM_SECRET" ]]; do   # pour chaque NOM= : tout ce qui suit et la valeur jusqu'au premier espace, guillemet ou point-virgule sont retenus
      nom="${match[1]}"
      reste="${reste[MEND+1,-1]}"
      [[ "$nom" != *_FILE && -n "$reste" ]] || continue
      SECRETS+=("$reste")
      s="${reste%%[[:space:];\'\"]*}"
      [ -z "$s" ] || SECRETS+=("$s")
      vu="$reste"
      while [[ "$vu" == [\'\"\\]* ]]; do vu="${vu[2,-1]}"; done   # valeur entre guillemets (sh -c "…") : son contenu est retenu aussi
      if [[ "$vu" != "$reste" ]]; then
        s="${vu%%[[:space:];\'\"]*}"; s="${s%\\}"
        [ -z "$s" ] || SECRETS+=("$s")
        s="${vu%%"${reste[${#reste}-${#vu}]}"*}"; s="${s%\\}"   # jusqu'au guillemet fermant, espaces compris
        [ -z "$s" ] || SECRETS+=("$s")
      fi
      if (( ! pos )); then   # tout ce qui suit le premier NOM=, dans l'adresse aussi
        pos=1
        for ((i = ${#a} - ${#reste} + 1; i <= ${#a}; i++)); do couvert[debut+i]=1; done
      fi
    done
    debut=$(( debut + ${#a} + 1 ))
  done
  ligne="$*"
  for s in "${SECRETS[@]}"; do
    avant="$ligne"; decalage=0
    while [[ "$avant" == *"$s"* ]]; do   # toutes les occurrences, chevauchements compris
      pos=$(( ${#${avant%%"$s"*}} + 1 ))
      for ((i = 0; i < ${#s}; i++)); do couvert[decalage+pos+i]=1; done
      decalage=$(( decalage + pos ))
      avant="${avant[pos+1,-1]}"
    done
  done
  REPLY=""
  for ((i = 1; i <= ${#ligne}; i++)); do
    if [[ -z "${couvert[i]:-}" ]]; then REPLY+="${ligne[i]}"
    elif (( i == 1 )) || [[ -z "${couvert[i-1]:-}" ]]; then REPLY+="***"
    fi
  done
}
arreter() {   # masquage impossible : rien n'est imprimé ni lancé, tout le geste s'arrête, sous-shell compris
  REPLY=""
  ecrire "masquage impossible : commande non lancée"
  [ "${en_fin:-0}" -eq 0 ] || return 7
  code=7
  kill -USR1 $$
  exit 7
}
masquer_ou_arreter() {   # masquer, puis contrôle qu'aucune valeur connue ne reste dans REPLY
  local s
  connues
  REPLY=""
  masquer "$@" || { arreter; return 7; }
  for s in "${SECRETS[@]}"; do
    [[ "$REPLY" != *"$s"* ]] || { arreter; return 7; }
  done
  return 0
}
faire() {   # la seule porte des commandes qui agissent : à blanc, elle imprime la commande développée, mots de passe masqués, et rend 0
  local REPLY
  masquer_ou_arreter "$@" || return 7
  if [ "$A_BLANC" = "1" ]; then
    print -r -- "à blanc : $REPLY"
    return 0
  fi
  print -r -- "+ $REPLY"
  "$@"
}
# ===== FIN DU BLOC =====

# ===== CORPS DU FICHIER =====
sortir 0
