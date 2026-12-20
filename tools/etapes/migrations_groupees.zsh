#!/bin/zsh
# modele-geste v1
# Geste groupé des migrations de la vraie base (change test-strategy-pinned-copy, D4). Outil suivi dans tools/etapes/, au modèle du gabarit des fichiers d'étape de l'auteur (change reduire-gestes-auteur-session, D6 ; R-20261205-45 G6) ;
# Janus en remet une copie dans le dossier des étapes du lab (hors Git), avec ETAPE_NOM et ETAPE_VERSION posés, et la fait passer par
# `python3 -I tools/simulation_geste.py <fichier>` (D7) avant de la remettre à l'auteur, qui n'écrit au plus que « fait » : la session lit le journal.
# Durée : quelques minutes (sauvegarde, test de restauration, répétition, puis application).
# Résultat attendu : « appliquées : <n> » et code 0 (ou « migrations en attente : 0 »). Codes : 0 ok, 1 étape avant application en échec, 2 usage, 3 session Claude Code, 4 hors copie épinglée, copie en retard ou verrou de la copie déjà posé (code 11 de verrouiller, rien ne tourne, le verrou d'autrui reste), 5 refusé, 6 migration en échec ou état final non conforme.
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
  [ "${verrou_pris:-0}" -eq 1 ] && rendre_verrou   # PIPE (141) et toute fin sans sortir : le verrou pris par ce geste est rendu ici, une seule fois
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
# Lancé depuis la copie épinglée seulement (design D4) ; aucune commande n'imprime de mot de passe ni d'adresse de connexion.
etape() {   # étape de contrôle avant l'application : nom lisible, puis la commande
  local nom="$1"
  local sortie retour   # F12 : la sortie de l'outil est jetée (jamais une ligne de la base ni une adresse) ; seuls la commande, le nom et le code passent
  sortie="$(faire "${@:2}" 2>&1)"
  retour=$?
  if [ "$A_BLANC" = "1" ]; then print -r -- "$sortie"; else print -r -- "+ ${*:2}"; fi
  [ "$retour" -eq 0 ] || { print -r -- "étape en échec : $nom"; return 1; }
}

[ -z "${CLAUDECODE:-}" ] || { print -r -- "refusé dans une session Claude Code"; sortir 3; }
[ "$#" -eq 0 ] || { print -r -- "usage : migrations_groupees.zsh (sans argument) ; codes : 0 ok, 1 étape en échec, 2 usage, 3 session Claude Code, 4 hors copie épinglée, copie en retard ou verrou de la copie déjà posé, 5 refusé, 6 migration en échec ou état final non conforme"; sortir 2; }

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
