#!/bin/zsh
# modele-geste v1
# Geste groupé des migrations de la vraie base (change test-strategy-pinned-copy, D4). Outil suivi dans tools/etapes/, au modèle du gabarit des fichiers d'étape de l'auteur (change reduire-gestes-auteur-session, D6 ; R-20261205-45 G6) ;
# Janus en remet une copie dans le dossier des étapes du lab (hors Git), avec ETAPE_NOM et ETAPE_VERSION posés, et la fait passer par
# `python3 -I tools/simulation_geste.py <fichier>` (D7) avant de la remettre à l'auteur, qui n'écrit au plus que « fait » : la session lit le journal.
# Durée : quelques minutes (sauvegarde, test de restauration, répétition, puis application).
# Résultat attendu : « appliquées : <n> » et code 0 (ou « migrations en attente : 0 »). Codes : 0 ok, 1 étape avant application en échec, 2 usage, 3 session Claude Code, 4 hors copie épinglée, copie en retard ou verrou de la copie déjà posé (code 11 de verrouiller, rien ne tourne, le verrou d'autrui reste), 5 refusé, 6 migration en échec ou état final non conforme, 7 masquage impossible (commande non lancée), 9 journal perdu ou incomplet (des actions ont pu être faites), 78 pas encore prêt (dossier des étapes absent ou non inscriptible).
#
# Journal : <etapes>/<nom>-<AAAAMMJJ-HHMMSS>.log (deux lancements du même jour restent distincts) et le lien <etapes>/<nom>.log vers le dernier ; chaque ligne y va, et à l'écran.
# Fin : le bandeau « ===== TERMINÉ : <nom> <version> ===== », la ligne « code <n> (OK|ÉCHEC) » et « Tu peux dire « fait » au chef d'orchestre. ».
# Corps : chaque commande qui agit passe par « faire <commande> » ; avec ETAPE_A_BLANC=1, faire n'imprime que « à blanc : <commande développée> » et rend 0 (l'essai de la session).
# Hors faire, seules les lectures de la liste fermée de tools/simulation_geste.py sont admises. Une fin anticipée : « sortir <code> ».
# Verrou : le geste prend le verrou de la copie (copie_epinglee.sh verrouiller) avant status et le rend en dernier à toute sortie (0, 1, 4, 5, 6, 143), jamais celui d'autrui (R-20261210-113 (1)).
# Descripteurs : le corps garde 3 et 4 (sortie d'origine) ; une commande longue reçoit « 3>&- 4>&- » pour ne pas tenir l'écran d'origine après la fin.
set -u
ETAPE_NOM="migrations_groupees"; ETAPE_VERSION="v1"
ETAPE_DIR="${ETAPE_DIR:?dossier etapes du lab}"
A_BLANC="${ETAPE_A_BLANC:-0}"
STEP_PASSWORD_PREFIX=(PMZILLA_LAB_DB_PASSWORD); STEP_PASSWORD_NAMES=(PMZILLA_LAB_DB_PASSWORD PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS)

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
# Lancé depuis la copie épinglée seulement (design D4) ; aucune commande n'imprime de mot de passe ni d'adresse de connexion.
keep_rehearsal_messages() {   # répétition en échec : ses seules lignes de message sont gardées (décision de l'auteur, 23/12) ; jamais une adresse
  local line
  for line in "${(@f)1}"; do
    [[ "$line" =~ '^((ÉCHEC|Refus|ATTENTION) : |variable absente : )' && "$line" != *://* ]] && print -r -- "$line"
  done
  return 0
}
etape() {   # étape de contrôle avant l'application : nom lisible, puis la commande
  local nom="$1"
  local REPLY montre
  masquer_ou_arreter "${@:2}" || return 1
  montre="$REPLY"
  local sortie retour   # F12 : la sortie de l'outil est jetée (jamais une ligne de la base ni une adresse) ; seuls la commande, le nom et le code passent
  sortie="$(faire "${@:2}" 2>&1)"
  retour=$?
  if [ "$A_BLANC" = "1" ]; then print -r -- "$sortie"; else print -r -- "+ $montre"; fi
  if [ "$retour" -ne 0 ] && [ "$nom" = "db_rehearsal.sh" ] && [ "$A_BLANC" != "1" ]; then keep_rehearsal_messages "$sortie"; fi
  [ "$retour" -eq 0 ] || { print -r -- "étape en échec : $nom"; return 1; }
}

[ -z "${CLAUDECODE:-}" ] || { print -r -- "refusé dans une session Claude Code"; sortir 3; }
[ "$#" -eq 0 ] || { print -r -- "usage : migrations_groupees.zsh (sans argument) ; codes : 0 ok, 1 étape en échec, 2 usage, 3 session Claude Code, 4 hors copie épinglée, copie en retard ou verrou de la copie déjà posé, 5 refusé, 6 migration en échec ou état final non conforme, 7 masquage impossible, 9 journal perdu ou incomplet, 78 dossier des étapes inutilisable"; sortir 2; }

racine="${0:A:h:h:h}"
copie="${PMZILLA_LAB_PINNED:-}"
[ -n "$copie" ] || [ -z "${PMZILLA_LAB_WORKSPACE:-}" ] || copie="${PMZILLA_LAB_WORKSPACE:A:h}/copie-epinglee"
if [ "$A_BLANC" != "1" ]; then
  { [ -n "$copie" ] && [ "${copie:A}" = "$racine" ]; } || { print -r -- "refusé : à lancer depuis la copie épinglée seulement"; sortir 4; }
fi
cd "$racine" || sortir 4

filtrer() {   # F1 : seules les lignes de forme connue passent, le reste est remplacé par un marqueur (jamais de DETAIL, de valeur ni d'adresse au journal)
  local ligne
  for ligne in "$@"; do
    if [ -z "$ligne" ]; then :
    elif [[ "$ligne" =~ '^En attente : ' ]]; then :   # les migrations en attente sont montrées une à une plus bas
    elif [[ "$ligne" =~ '^(Appliquée|En attente) *: [A-Za-z0-9_.-]+\.sql$' ]]; then print -r -- "$ligne"
    elif [[ "$ligne" =~ '^La migration [A-Za-z0-9_.-]+ a échoué' ]]; then print -r -- "${ligne%% a échoué*} a échoué"
    elif [[ "$ligne" =~ '^État : [^=():/@]*$' ]]; then print -r -- "$ligne"
    else print -r -- "(ligne filtrée)"
    fi
  done
}

MIGRATION_ROLE_RELEVE="0057_releve_ro_role.sql"
seul_role_releve_absent() {   # code 3 admis dans ce seul cas : 0057 en attente, et le rôle qu'elle crée, absent, est l'unique problème ; le code 3 n'est jamais ignoré en bloc
  local ligne
  local -a problemes
  [[ "|${(j:|:)en_attente}|" == *"|$MIGRATION_ROLE_RELEVE|"* ]] || return 1
  for ligne in "${(@f)1}"; do
    [[ "$ligne" != *problème* ]] || problemes+=("$ligne")
  done
  [ "${(j:|:)problemes}" = "Rôle pmzilla_releve_ro : problème : absent de la base|État : 1 problème(s)." ]
}

lire_etat() {   # db.py status : sortie brute gardée en variable (F13 : jamais de fichier), lignes filtrées imprimées, en_attente remplie ; rend le code de db.py
  local brut ligne retour
  brut="$(faire uv run tools/db.py status 2>&1)"
  retour=$?
  en_attente=()
  for ligne in "${(@f)brut}"; do
    [[ "$ligne" =~ '^En attente : [A-Za-z0-9_.-]+\.sql$' ]] && en_attente+=("${ligne#En attente : }")
  done
  [ "$A_BLANC" != "1" ] || en_attente=("0000_a_blanc.sql")   # à blanc, faire n'imprime rien : un exemplaire garde les étapes suivantes dans l'essai
  filtrer "${(@f)brut}"
  if [ "$retour" -eq 3 ] && seul_role_releve_absent "$brut"; then
    print -r -- "admis : rôle pmzilla_releve_ro absent, créé par $MIGRATION_ROLE_RELEVE en attente"
    return 0
  fi
  return $retour
}

verrou_pris=0
rendre_verrou() {   # rendu en dernier, seulement si ce geste l'a pris
  [ "$verrou_pris" -eq 1 ] || return 0
  verrou_pris=0
  print -r -- "+ bash tools/copie_epinglee.sh deverrouiller"
  faire bash tools/copie_epinglee.sh deverrouiller > /dev/null 2>&1
  return 0
}
sortir() { rendre_verrou; code="$1"; exit "$1"; }   # toute sortie du corps rend le verrou en dernier (le bloc ne bouge pas)
avant_fin() { [ "${verrou_pris:-0}" -ne 1 ] || rendre_verrou; }   # PIPE (141), arrêt du masquage et toute fin sans sortir : le verrou pris par ce geste est rendu, une seule fois
for sig in INT:130 TERM:143 HUP:129; do   # une interruption le rend aussi (trap posé par faire : le corps n'a pas de trap nu)
  faire trap "rendre_verrou; code=${sig#*:}; exit ${sig#*:}" "${sig%%:*}" > /dev/null
done
print -r -- "+ bash tools/copie_epinglee.sh verrouiller"
faire bash tools/copie_epinglee.sh verrouiller > /dev/null 2>&1 || { print -r -- "refusé : verrou de la copie déjà posé ou posé impossible, rien ne tourne"; sortir 4; }
verrou_pris=1
faire bash tools/copie_epinglee.sh status > /dev/null 2>&1 || { print -r -- "refusé : copie épinglée absente ou en retard sur le dernier vert"; sortir 4; }

lire_etat || { print -r -- "étape en échec : db.py status"; sortir 1; }
montrees=("${en_attente[@]}")
n="${#montrees[@]}"
print -r -- "migrations en attente : $n"
[ "$n" -gt 0 ] || [ "$A_BLANC" = "1" ] || sortir 0

for fichier in "${montrees[@]}"; do
  schema="(inconnu)"
  contenu=""
  if [ "$A_BLANC" != "1" ]; then
    lu="$racine/db/migrations/$fichier"
    [ -r "$lu" ] || { print -r -- "étape en échec : contenu de $fichier illisible"; sortir 1; }
    contenu="$(<$lu)"
    for ligne in "${(@f)contenu}"; do
      [[ "$ligne" == "-- Schéma touché : "* && "$schema" == "(inconnu)" ]] && schema="${ligne#-- Schéma touché : }"
    done
  fi
  print -r -- ""
  print -r -- "== En attente : $fichier"
  print -r -- "schéma : $schema"
  print -r -- "$contenu"
done

etape db_backup.sh bash tools/db_backup.sh || sortir 1
etape db_restore_test.sh bash tools/db_restore_test.sh --migrations-attente "${(j: :)montrees}" || sortir 1   # la liste exacte de db.py status, passée en argument par ce geste seul (jamais lue de l'environnement)
print -r -- "sauvegarde vérifiée"

repetition=0
etape db_rehearsal.sh bash tools/db_rehearsal.sh up --migrations-attente "${(j: :)montrees}" || repetition=1   # même liste que pour db_restore_test.sh : la vraie base n'a pas encore ces migrations (jamais lue de l'environnement)
etape db_rehearsal.sh bash tools/db_rehearsal.sh down || repetition=1
[ "$repetition" -eq 0 ] || sortir 1
print -r -- "répétition verte"

print -r -- "migrations : ${(j:, :)montrees}"
print -r -- "appliquer ces $n migrations sur la vraie base ? (o/n)"
reponse="o"
[ "$A_BLANC" = "1" ] || faire read -r reponse || reponse=""
[ "$reponse" = "o" ] || { print -r -- "refusé : rien n'est appliqué"; sortir 5; }

# F2 : relecture juste avant l'application ; la liste doit être celle qui a été montrée et répétée
lire_etat || { print -r -- "étape en échec : db.py status avant application"; sortir 1; }
[ "${(j:|:)en_attente}" = "${(j:|:)montrees}" ] || { print -r -- "refusé : la liste des migrations en attente a changé, rien n'est appliqué"; sortir 1; }

MESSAGE_PERDU="les migrations ont pu être appliquées sur la vraie base : vérifier l'état avant tout rejeu"   # message de fin si le journal est perdu
sortie_migrate="$(faire uv run tools/db.py migrate 2>&1)"   # F13 : en variable, jamais de fichier brut
retour=$?
filtrer "${(@f)sortie_migrate}"
if [ "$retour" -ne 0 ]; then
  echec="(voir ci-dessus)"
  for ligne in "${(@f)sortie_migrate}"; do
    [[ "$ligne" =~ '^La migration [A-Za-z0-9_.-]+ a échoué' && "$echec" == "(voir ci-dessus)" ]] && echec="${${ligne#La migration }%% *}"
  done
  print -r -- "migration en échec : $echec"
  print -r -- "dossier des sauvegardes : ${DB_BACKUP_SAUVEGARDES:-$HOME/.pmzilla-lab/sauvegardes}"
  sortir 6
fi

# F4 : l'état final décide du résultat
retour_final=0
lire_etat || retour_final=1
if [ "$A_BLANC" != "1" ]; then
  { [ "$retour_final" -eq 0 ] && [ "${#en_attente[@]}" -eq 0 ]; } || { print -r -- "état final non conforme : migrations encore en attente ou état illisible"; sortir 6; }
fi
print -r -- "appliquées : $n"
sortir 0
