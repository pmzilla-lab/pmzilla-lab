#!/bin/bash
# Test de tools/db_up.sh, tools/db_backup.sh et (fichiers voisins) tools/db_restore_test.sh, tools/db_rehearsal.sh et leurs fonctions communes tools/db_container_common.sh : faux security, faux docker et faux colima en tête du PATH.
# Aucun appel au vrai Trousseau, à Docker ni au réseau. Lancement à la main : bash tests/db_scripts/test_db_scripts.sh
set -u
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
bin="$tmp/bin"; mkdir -p "$bin"
VRAI_DOCKER="$(command -v docker 2>/dev/null || true)"   # avant le PATH factice : pour docker compose config
HOME_REEL="$HOME"                                         # le plugin compose se trouve via le vrai HOME
MDP="sentinelle-factice-9f3a"
ok=0; ko=0
verifie() { # description  code (0 = vrai)
  if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi
}

# Faux security : imprime un mot de passe factice si FAUX_ENTREE=1, sinon échoue comme le Trousseau sans entrée.
cat > "$bin/security" <<SCRIPT
#!/bin/bash
echo "security \$*" >> "\$FAUX_LOG"
[ "\${FAUX_ENTREE:-0}" = "1" ] && { echo "$MDP"; exit 0; }
echo "security: SecKeychainSearchCopyNext: The specified item could not be found in the keychain." >&2; exit 44
SCRIPT
cat > "$bin/colima" <<'SCRIPT'
#!/bin/bash
[ "${FAUX_COLIMA:-1}" = "1" ]
SCRIPT
# Faux docker : journalise les arguments et la valeur de POSTGRES_PASSWORD vue par la commande.
cat > "$bin/docker" <<'SCRIPT'
#!/bin/bash
echo "docker $* | PW=${POSTGRES_PASSWORD:-}" >> "$FAUX_LOG"
{ echo "=== docker $*"; env; } >> "$FAUX_ENV_LOG"
if [ "${1:-}" = "volume" ]; then [ "${FAUX_VOLUME:-0}" = "1" ]; exit; fi
[ "${1:-}" = "info" ] && exit "${FAUX_DOCKER_INFO:-0}"
# Faux docker, E1b (R-20261207-139) : journaux du conteneur (docker logs ou docker compose logs), selon FAUX_JOURNAL : complet (défaut : initialisation puis démarrage final),
# progressif (1er appel : seul le serveur temporaire est prêt ; 2e : init terminée sans démarrage final ; dès le 3e : complet), pret-temporaire, init-sans-final, vide.
if [ "${1:-}" = "logs" ] || [[ " $* " == *" logs "* ]]; then
  n=$(( $(cat "$FAUX_COMPTE_LOGS" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FAUX_COMPTE_LOGS"
  mode="${FAUX_JOURNAL:-complet}"
  if [ "$mode" = progressif ]; then case $n in 1) mode=pret-temporaire ;; 2) mode=init-sans-final ;; *) mode=complet ;; esac; fi
  case "$mode" in
    pret-temporaire) echo "LOG: database system is ready to accept connections" ;;
    init-sans-final) echo "LOG: database system is ready to accept connections"; echo "PostgreSQL init process complete; ready for start up." ;;
    complet) echo "LOG: database system is ready to accept connections"; echo "PostgreSQL init process complete; ready for start up."; echo "LOG: database system is ready to accept connections" ;;
  esac
  exit 0
fi
# Faux docker, E1c : docker run --rm (conteneur jetable de l'image postgres, volume monté en lecture seule) : code 0 si PG_VERSION est présent (FAUX_PGVERSION=1, défaut), 1 sinon.
if [ "${1:-}" = "run" ]; then [ -n "${FAUX_RUN_CODE:-}" ] && exit "${FAUX_RUN_CODE}"; [ "${FAUX_PGVERSION:-1}" = "1" ]; exit; fi
[ "${1:-}" = "compose" ] || exit 0
args="$*"
# Faux docker, mécanisme E1 (option a) : tout appel journalise son environnement ; docker volume inspect répond selon FAUX_VOLUME (1 = volume présent, 0 = absent) ;
# chaque compose up numéroté relève ce que docker voit du fichier de mot de passe (chemin de PMZILLA_LAB_DB_PW_FILE, modes, contenu comparé sans jamais l'écrire)
# et ce qui existe sous $HOME/.pmzilla-lab ; FAUX_UP_ECHEC=n fait échouer le n-ième up.
if [[ "$args" == *" up "* ]]; then
  n=$(( $(cat "$FAUX_COMPTE" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FAUX_COMPTE"
  existants=$(find "$HOME/.pmzilla-lab" -mindepth 1 2>/dev/null | wc -l | tr -d ' ')
  pf="${PMZILLA_LAB_DB_PW_FILE:-}"
  if [ -n "$pf" ] && [ -f "$pf" ]; then
    conforme=non; [ "$(cat "$pf")" = "$(cat "$FAUX_MDP_ATTENDU")" ] && conforme=oui
    echo "UP|$n|VAR=1|chemin=$pf|mode=$(stat -f %Lp "$pf")|dossier=$(dirname "$pf")|modedossier=$(stat -f %Lp "$(dirname "$pf")")|contenu=$conforme|existants=$existants" >> "$FAUX_PWFILE_LOG"
  elif [ -n "$pf" ]; then
    echo "UP|$n|VAR=1|chemin=$pf|fichier-absent|existants=$existants" >> "$FAUX_PWFILE_LOG"
  else
    echo "UP|$n|VAR=0|existants=$existants" >> "$FAUX_PWFILE_LOG"
  fi
  [ "${FAUX_UP_ECHEC:-0}" = "$n" ] && { echo "faux échec de compose up" >&2; exit 1; }
fi
# Interpolation du vrai docker-compose.yml : une variable déclarée obligatoire (${VAR:?…}) et absente fait échouer
# toute commande compose, comme le vrai docker compose (« required variable … is missing a value »).
if [ -z "${POSTGRES_PASSWORD:-}" ] && grep -q '\${POSTGRES_PASSWORD:?' "$FAUX_COMPOSE"; then
  echo "required variable POSTGRES_PASSWORD is missing a value" >&2; exit 1
fi
case "$args" in
  *"ps -q"*) [ "${FAUX_CONTENEUR:-1}" = "1" ] && echo "abc123def456"; exit 0 ;;
  *pg_isready*) exit "${FAUX_PRET:-0}" ;;
  *psql*)
    # masking-optional (B4) : la migration de flow_app est inscrite (défaut) ou non
    case "$args" in *schema_migrations*)
      if [ "${FAUX_MIGRATION_FLOW_APP:-1}" = 1 ]; then echo 1; else case "$args" in *"count("*) echo 0 ;; esac; fi; exit 0 ;;
    esac
    for s in $FAUX_ABSENTS; do case "$args" in *"nspname = '$s'"*) exit 0 ;; esac; done
    echo 1; exit 0 ;;
  *pg_dump*)
    echo "MARQ $(cat "${PMZILLA_LAB_DATA:-/inexistant}/sauvegarde.encours/pid" 2>/dev/null) PPID=$PPID" >> "$FAUX_LOG"
    # Fausse base de quality ($FAUX_DB, un fichier par table, avec des sentinelles) : le faux pg_dump ne rend que ce qu'on lui demande.
    if [[ "$args" == *" -t "* ]]; then
      echo "DUMP quality-sans-texte"
      for t in $(printf '%s\n' "$args" | grep -o -- '-t quality\.[a-z_]*' | sed 's/^-t quality\.//'); do cat "$FAUX_DB/$t" 2>/dev/null; done
    elif [[ "$args" == *"-n quality"* ]]; then
      echo "DUMP quality"; cat "$FAUX_DB"/* 2>/dev/null
    else
      schema="${args##*-n }"; schema="${schema%% *}"
      echo "DUMP $schema"
    fi
    exit 0 ;;
esac
exit 0
SCRIPT
# Faux osascript : journalise la notification (jamais de vraie notification macOS).
cat > "$bin/osascript" <<'SCRIPT'
#!/bin/bash
echo "osascript $*" >> "$OSA_LOG"
SCRIPT
chmod +x "$bin/security" "$bin/colima" "$bin/docker" "$bin/osascript"
export OSA_LOG="$tmp/osa"; : > "$OSA_LOG"
unset DB_BACKUP_NOTIFIER DB_BACKUP_GARDER
# Change guard-sanctum-backup (D6) : un passage planifié sauvegarde le sanctum ; sans cette ligne, ce serait le VRAI sanctum du dépôt. Posée avant tout appel de db_backup.sh.
sanctum="$tmp/sanctum-fictif"; mkdir -p "$sanctum/a"; for f in un deux trois; do echo "fictif" > "$sanctum/a/$f.md"; done
export SANCTUM_SOURCE="$sanctum"
unset SANCTUM_SAUVEGARDES SANCTUM_DATE SANCTUM_GARDER
# R-20261102-5 (Q278) : le contrôle du gel d'un passage planifié (DB_BACKUP_NOTIFIER=1) lirait sinon le vrai verrou de fin du Mac ; remplacé ici par « true »
# (code 0 : le passage a lieu), sauf dans les cas dédiés du contrôle du gel plus bas
export DB_BACKUP_FREEZE_CHECK=true
export FAUX_LOG="$tmp/log"; : > "$FAUX_LOG"
export FAUX_ENV_LOG="$tmp/env-docker" FAUX_PWFILE_LOG="$tmp/pwfile-docker" FAUX_MDP_ATTENDU="$tmp/mdp-attendu" FAUX_COMPTE="$tmp/compte-up"
printf '%s\n' "$MDP" > "$FAUX_MDP_ATTENDU"
export FAUX_COMPTE_LOGS="$tmp/compte-logs"
export FAUX_COMPOSE="$racine/docker-compose.yml"
export FAUX_ABSENTS=""
export FAUX_DB="$tmp/fauxdb"; mkdir -p "$FAUX_DB"
printf 'ZZ-CLE-SENTINELLE-1\n' > "$FAUX_DB/items"; printf 'zz texte de story sentinelle\n' > "$FAUX_DB/contents"
printf 'zz retour de coaching sentinelle\n' > "$FAUX_DB/coaching_feedback"; printf 'ZZ-CLE-SENTINELLE-1|equipe-x\n' > "$FAUX_DB/item_teams"
printf 'zz verdict sentinelle\n' > "$FAUX_DB/assessments"
printf 'equipe-a|t\n' > "$FAUX_DB/team_attributes"; printf '1|equipe-a|5\n' > "$FAUX_DB/team_reviews"; printf 'ov|1|empreinte\n' > "$FAUX_DB/overlay_versions"
SENTINELLES='ZZ-CLE-SENTINELLE|zz texte de story|zz retour de coaching|zz verdict'
export PATH="$bin:$PATH"
export HOME="$tmp/home"; mkdir -p "$HOME"
unset PMZILLA_LAB_DB_PASSWORD POSTGRES_PASSWORD

# --- db_up.sh
mkdir -p "$tmp/tmpdir-s"
ligne_up() { grep "^UP|$1|" "$FAUX_PWFILE_LOG" | head -1; }
champ() { printf '%s\n' "$1" | tr '|' '\n' | sed -n "s/^$2=//p"; }
nb_up() { grep -c '^UP|' "$FAUX_PWFILE_LOG"; }
nb_restes() { find "$HOME/.pmzilla-lab" "$tmp/tmpdir-s" -mindepth 1 2>/dev/null | wc -l | tr -d ' '; }
no_ligne() { grep -n "$1" "$FAUX_LOG" | head -1 | cut -d: -f1; }
reinit() { : > "$FAUX_LOG"; : > "$FAUX_PWFILE_LOG"; : > "$FAUX_ENV_LOG"; rm -f "$FAUX_COMPTE" "$FAUX_COMPTE_LOGS"; rm -rf "$HOME/.pmzilla-lab" "$tmp/tmpdir-s"; mkdir -p "$tmp/tmpdir-s"; }
lance() { TMPDIR="$tmp/tmpdir-s" bash "$racine/tools/db_up.sh" "$@" > "$tmp/s" 2>&1; }
# Aucun secret (mot de passe factice, variable POSTGRES_PASSWORD) dans les arguments de docker, son environnement, la sortie du script, quel que soit le scénario.
sans_secret() { ! sed 's/ | PW=.*//' "$FAUX_LOG" | grep -q "$MDP" && ! grep -q "$MDP" "$FAUX_ENV_LOG" && ! grep -q '^POSTGRES_PASSWORD=' "$FAUX_ENV_LOG" && ! grep -q "$MDP" "$tmp/s"; }

# Mécanisme E1, option a (R-20261207-130, validée par l'auteur le 7/12) : volume neuf = fichier 600 sous un dossier 700 de $HOME/.pmzilla-lab (jamais TMPDIR), premier up avec le fichier,
# second up sans la variable (conteneur recréé sur /dev/null), suppression du fichier ; volume existant = aucun mot de passe, aucun appel à security, un seul up.
# Remplacements d'assertions (motif écrit à côté de chacun) : toutes les assertions de l'ancienne version « mot de passe par l'environnement » ou « fichier sous TMPDIR, un seul up » sont remplacées par au moins aussi strictes.

# Scénario 0 : volume absent, ni Trousseau ni repli : code 3, rien d'appelé, rien créé.
reinit
FAUX_VOLUME=0 FAUX_ENTREE=0 lance; code=$?
verifie "db_up : sans entrée du Trousseau (volume neuf), code 3 (code dédié lu par le script d'installation)" "$([ $code -eq 3 ]; echo $?)"
verifie "db_up : sans entrée, le message donne la commande de création" "$(grep -q 'security add-generic-password -s pmzilla-lab-db' "$tmp/s"; echo $?)"
verifie "db_up : sans entrée, docker compose up n'est pas lancé" "$(grep -q 'compose up' "$FAUX_LOG"; [ $? -ne 0 ]; echo $?)"
verifie "db_up : le message ne crée pas l'entrée (aucun add-generic-password exécuté)" "$(grep -q '^security add' "$FAUX_LOG"; [ $? -ne 0 ]; echo $?)"
verifie "db_up E1 : code 3, aucun fichier ni dossier de mot de passe créé (ni sous $HOME/.pmzilla-lab ni sous TMPDIR)" "$([ "$(nb_restes)" = 0 ] && [ "$(nb_up)" = 0 ]; echo $?)"

# Scénario 1 : volume neuf, Trousseau renseigné.
reinit
FAUX_VOLUME=0 FAUX_ENTREE=1 lance; code=$?
up1="$(ligne_up 1)"; up2="$(ligne_up 2)"
verifie "db_up : avec l'entrée, code 0" "$code"
verifie "db_up : lit le service pmzilla-lab-db" "$(grep -q 'security find-generic-password -s pmzilla-lab-db -w' "$FAUX_LOG"; echo $?)"
verifie "db_up : docker compose up -d --wait lancé" "$(grep -q 'docker compose up -d --wait' "$FAUX_LOG"; echo $?)"
# Remplace « le mot de passe arrive à docker par l'environnement » (ligne compose up avec PW=$MDP) : docker reçoit le bon mot de passe par un fichier, constaté pendant le up (contenu comparé), ce qui est au moins aussi strict.
verifie "db_up E1 : le premier up reçoit le mot de passe par un fichier (PMZILLA_LAB_DB_PW_FILE) dont le contenu est le bon, pendant le up" "$([ "$(champ "$up1" VAR)" = 1 ] && [ "$(champ "$up1" contenu)" = oui ]; echo $?)"
verifie "db_up E1 : le fichier de mot de passe est en 600 et son dossier privé en 700" "$([ "$(champ "$up1" mode)" = 600 ] && [ "$(champ "$up1" modedossier)" = 700 ]; echo $?)"
# Remplace « fichier hors du dépôt » : plus strict, le chemin est sous $HOME/.pmzilla-lab (partagé avec la VM de Colima), directement dans un dossier privé, jamais sous TMPDIR ni dans le dépôt.
chemin="$(champ "$up1" chemin)"; dossier="$(champ "$up1" dossier)"
verifie "db_up E1 : le fichier est sous $HOME/.pmzilla-lab, dans un dossier privé enfant direct de ce dossier" "$([ -n "$chemin" ] && [[ "$chemin" == "$HOME/.pmzilla-lab/"* ]] && [ "$(dirname "$dossier")" = "$HOME/.pmzilla-lab" ]; echo $?)"
verifie "db_up E1 : le fichier n'est jamais sous TMPDIR ni dans le dépôt" "$([ -n "$chemin" ] && [[ "$chemin" != "$tmp/tmpdir-s/"* ]] && [[ "$chemin" != "$racine"/* ]]; echo $?)"
verifie "db_up E1 : ordre : volume inspect, puis lecture du Trousseau, puis premier up, puis second up" "$(v="$(no_ligne 'docker volume inspect pmzilla-lab_pgdata')"; s="$(no_ligne 'security find-generic-password')"; u1="$(no_ligne 'docker compose up -d --wait')"; u2="$(grep -n 'docker compose up -d' "$FAUX_LOG" | sed -n 2p | cut -d: -f1)"; [ -n "$v" ] && [ -n "$s" ] && [ -n "$u1" ] && [ -n "$u2" ] && [ "$v" -lt "$s" ] && [ "$s" -lt "$u1" ] && [ "$u1" -lt "$u2" ]; echo $?)"
verifie "db_up E1 : exactement deux docker compose up (création : un avec le fichier, un sans)" "$([ "$(nb_up)" = 2 ] && [ "$(grep -c 'docker compose up -d' "$FAUX_LOG")" = 2 ]; echo $?)"
verifie "db_up E1 : le second up est lancé sans PMZILLA_LAB_DB_PW_FILE (conteneur recréé sur /dev/null)" "$([ "$(champ "$up2" VAR)" = 0 ]; echo $?)"
verifie "db_up E1 : le fichier et son dossier n'existent plus après le second up (rien sous $HOME/.pmzilla-lab ni TMPDIR)" "$([ -n "$chemin" ] && [ ! -e "$chemin" ] && [ ! -e "$dossier" ] && [ "$(nb_restes)" = 0 ]; echo $?)"
verifie "db_up E1 : docker ne voit ni POSTGRES_PASSWORD ni le mot de passe, dans aucun appel (environnement), ni dans les arguments, ni dans la sortie" "$(sans_secret; echo $?)"
verifie "db_up E1 : le volume n'est lu que par docker volume inspect (jamais exec, run, cp ni -f/--format sur son contenu)" "$(! grep -Eq 'docker (exec|run|cp)|volume inspect.*(-f|--format)' "$FAUX_LOG"; echo $?)"
# Remplace « le mot de passe n'est dans aucun argument » et « jamais affiché » (conservées plus bas) : ici sur le scénario de création, qui lit réellement le mot de passe.
verifie "db_up : le mot de passe n'est dans aucun argument" "$(sed 's/ | PW=.*//' "$FAUX_LOG" | grep -q "$MDP"; [ $? -ne 0 ]; echo $?)"
verifie "db_up : le mot de passe n'est jamais affiché" "$(grep -q "$MDP" "$tmp/s"; [ $? -ne 0 ]; echo $?)"

# Scénario 2 : volume existant : aucun mot de passe, aucun appel à security, un seul up, montage /dev/null (variable absente) ; même avec le repli et le Trousseau disponibles.
reinit
FAUX_VOLUME=1 FAUX_ENTREE=1 PMZILLA_LAB_DB_PASSWORD="$MDP" lance; code=$?
up1="$(ligne_up 1)"
verifie "db_up E1 : volume existant, code 0" "$code"
verifie "db_up E1 : volume existant, aucun appel à security (le Trousseau n'est pas lu)" "$(grep -q '^security' "$FAUX_LOG"; [ $? -ne 0 ]; echo $?)"
verifie "db_up E1 : volume existant, un seul up (-d --wait), sans PMZILLA_LAB_DB_PW_FILE" "$([ "$(nb_up)" = 1 ] && [ "$(champ "$up1" VAR)" = 0 ] && grep -q 'docker compose up -d --wait' "$FAUX_LOG"; echo $?)"
verifie "db_up E1 : volume existant, aucun fichier ni dossier créé à aucun moment (existants=0 pendant le up, rien après)" "$([ "$(champ "$up1" existants)" = 0 ] && [ "$(nb_restes)" = 0 ]; echo $?)"
verifie "db_up E1 : volume existant, le repli PMZILLA_LAB_DB_PASSWORD ne suit ni dans l'environnement de docker ni dans les arguments ni dans la sortie" "$(sans_secret; echo $?)"
reinit
FAUX_VOLUME=1 FAUX_ENTREE=0 lance; code=$?
verifie "db_up E1 : volume existant sans Trousseau ni repli : code 0 (le code 3 n'est qu'à la création)" "$([ $code -eq 0 ] && [ "$(nb_up)" = 1 ]; echo $?)"

# Scénario 3 : repli PMZILLA_LAB_DB_PASSWORD sans Trousseau, volume neuf.
reinit
FAUX_VOLUME=0 FAUX_ENTREE=0 PMZILLA_LAB_DB_PASSWORD="$MDP" lance; code=$?
up1="$(ligne_up 1)"; up2="$(ligne_up 2)"
# Remplace « repli PMZILLA_LAB_DB_PASSWORD sans Trousseau » (PW=$MDP dans l'environnement du up) : même livraison par fichier au bon contenu en 600, deux up dans l'ordre, aucun secret dans l'environnement.
verifie "db_up : repli PMZILLA_LAB_DB_PASSWORD sans Trousseau (volume neuf : fichier au bon contenu en 600, second up sans fichier, aucun secret dans l'environnement)" "$([ $code -eq 0 ] && [ "$(champ "$up1" contenu)" = oui ] && [ "$(champ "$up1" mode)" = 600 ] && [ "$(champ "$up2" VAR)" = 0 ] && [ "$(nb_up)" = 2 ] && [ "$(nb_restes)" = 0 ] && sans_secret; echo $?)"

# Scénario 4 : échec du premier up : code 1, pas de second up, fichier et dossier supprimés, aucun secret.
reinit
FAUX_VOLUME=0 FAUX_ENTREE=1 FAUX_UP_ECHEC=1 lance; code=$?
up1="$(ligne_up 1)"; chemin="$(champ "$up1" chemin)"; dossier="$(champ "$up1" dossier)"
verifie "db_up E1 : premier up en échec : code 1 et aucun second up" "$([ $code -eq 1 ] && [ "$(nb_up)" = 1 ]; echo $?)"
verifie "db_up E1 : premier up en échec : le fichier de mot de passe et son dossier sont supprimés" "$([ -n "$chemin" ] && [ -n "$dossier" ] && [ ! -e "$chemin" ] && [ ! -e "$dossier" ] && [ "$(nb_restes)" = 0 ]; echo $?)"
verifie "db_up E1 : premier up en échec : le mot de passe n'est ni dans la sortie ni dans les arguments ni dans l'environnement de docker" "$(sans_secret; echo $?)"

# Scénario 5 : échec du second up : code 1, fichier et dossier supprimés, aucun secret.
reinit
FAUX_VOLUME=0 FAUX_ENTREE=1 FAUX_UP_ECHEC=2 lance; code=$?
up1="$(ligne_up 1)"; chemin="$(champ "$up1" chemin)"
verifie "db_up E1 : second up en échec : code 1, les deux up ont eu lieu" "$([ $code -eq 1 ] && [ "$(nb_up)" = 2 ]; echo $?)"
verifie "db_up E1 : second up en échec : fichier et dossier supprimés, aucun secret dans la sortie, les arguments ni l'environnement" "$([ -n "$chemin" ] && [ ! -e "$chemin" ] && [ "$(nb_restes)" = 0 ] && sans_secret; echo $?)"

# P1 (Argus) : échec du second up : le message dit de relancer db_up.sh (le premier up a déjà initialisé le volume).
verifie "db_up P1 : second up en échec : le message dit de relancer bash tools/db_up.sh" "$(grep -q 'relancer' "$tmp/s" && grep -q 'db_up.sh' "$tmp/s"; echo $?)"

# E1b (R-20261207-139) : le second up n'est lancé qu'après « init process complete » PUIS « ready to accept connections » dans les journaux (le « ready » du serveur temporaire, avant la fin de l'initialisation, ne compte pas).
reinit
FAUX_VOLUME=0 FAUX_ENTREE=1 FAUX_JOURNAL=progressif PMZILLA_LAB_DB_INIT_DELAI=30 PMZILLA_LAB_DB_INIT_PAUSE=0 lance; code=$?
u1="$(grep -n 'docker compose up -d' "$FAUX_LOG" | sed -n 1p | cut -d: -f1)"; u2="$(grep -n 'docker compose up -d' "$FAUX_LOG" | sed -n 2p | cut -d: -f1)"
avant=0; [ -n "$u2" ] && avant="$(grep -nE 'docker .*logs' "$FAUX_LOG" | cut -d: -f1 | awk -v a="$u1" -v b="$u2" '$1>a && $1<b' | wc -l | tr -d ' ')"
verifie "db_up E1b : journaux (init puis ready) lus entre les deux up ; code 0, deux up" "$([ $code -eq 0 ] && [ "$(nb_up)" = 2 ] && [ "$avant" -ge 1 ]; echo $?)"
verifie "db_up E1b : tant que seul le serveur temporaire est prêt, puis que l'init est finie sans démarrage final, le second up attend (au moins 3 lectures des journaux avant lui)" "$([ "$avant" -ge 3 ]; echo $?)"
for mode in vide pret-temporaire init-sans-final; do
  reinit
  FAUX_VOLUME=0 FAUX_ENTREE=1 FAUX_JOURNAL=$mode PMZILLA_LAB_DB_INIT_DELAI=1 PMZILLA_LAB_DB_INIT_PAUSE=0 lance; code=$?
  up1="$(ligne_up 1)"; chemin="$(champ "$up1" chemin)"
  verifie "db_up E1b ($mode) : délai maximum dépassé : code non nul, aucun second up (un seul up)" "$([ $code -ne 0 ] && [ "$(nb_up)" = 1 ]; echo $?)"
  verifie "db_up E1b ($mode) : délai dépassé : le message donne la marche à suivre (relancer bash tools/db_up.sh)" "$(grep -q 'relancer' "$tmp/s" && grep -q 'db_up.sh' "$tmp/s"; echo $?)"
  verifie "db_up E1b ($mode) : délai dépassé : fichier et dossier de mot de passe supprimés, aucun secret" "$([ -n "$chemin" ] && [ ! -e "$chemin" ] && [ "$(nb_restes)" = 0 ] && sans_secret; echo $?)"
done

# E1c (R-20261207-139) : volume présent sans PG_VERSION (créé à vide), détecté par un conteneur jetable de la même image postgres (--rm, volume en lecture seule) : code dédié 4, aucun Trousseau, aucun up.
image="$(grep -E '^[[:space:]]+image:' "$racine/docker-compose.yml" | head -1 | sed -E 's/^[[:space:]]+image:[[:space:]]*//; s/["'"'"']//g')"
reinit
FAUX_VOLUME=1 FAUX_PGVERSION=0 FAUX_ENTREE=1 PMZILLA_LAB_DB_PASSWORD="$MDP" lance; code=$?
verifie "db_up E1c : volume présent sans PG_VERSION : code dédié 4 (distinct de 0, 1, 2, 3)" "$([ $code -eq 4 ]; echo $?)"
verifie "db_up E1c : détection par docker run --rm, avec l'image du compose et le volume pmzilla-lab_pgdata monté en lecture seule (:ro)" "$([ -n "$image" ] && grep -E '^docker run ' "$FAUX_LOG" | grep -q -- '--rm' && grep -E '^docker run ' "$FAUX_LOG" | grep -qF "$image" && grep -E '^docker run ' "$FAUX_LOG" | grep -Eq 'pmzilla-lab_pgdata:[^ ]*:ro'; echo $?)"
verifie "db_up E1c : aucun Trousseau lu, aucun up, aucun fichier de mot de passe créé" "$(! grep -q '^security' "$FAUX_LOG" && [ "$(nb_up)" = 0 ] && ! grep -q 'compose up' "$FAUX_LOG" && [ "$(nb_restes)" = 0 ]; echo $?)"
verifie "db_up E1c : le message nomme le volume pmzilla-lab_pgdata et ne contient aucun secret" "$(grep -q 'pmzilla-lab_pgdata' "$tmp/s" && sans_secret; echo $?)"
reinit
FAUX_VOLUME=1 FAUX_PGVERSION=1 FAUX_ENTREE=0 lance; code=$?
verifie "db_up E1c : volume présent avec PG_VERSION : code 0, un seul up (pas de régression)" "$([ $code -eq 0 ] && [ "$(nb_up)" = 1 ]; echo $?)"

# E1c, échec du conteneur jetable autre que « PG_VERSION absent » (décision d'Ulysse, point B2 d'Argus) : seul le code 1 du conteneur donne le code 4 ;
# tout autre code (125 démon ou tirage, 126, 127) = vérification impossible : code 1, aucun up, aucun Trousseau, aucune consigne de suppression du volume.
for rc in 125 126 127 2; do
  reinit
  FAUX_VOLUME=1 FAUX_RUN_CODE=$rc FAUX_ENTREE=1 PMZILLA_LAB_DB_PASSWORD="$MDP" lance; code=$?
  verifie "db_up E1c ($rc) : docker run en échec (code $rc, pas 1) : code 1, pas 4" "$([ $code -eq 1 ]; echo $?)"
  verifie "db_up E1c ($rc) : aucun up, aucun Trousseau, aucun reste" "$(! grep -q '^security' "$FAUX_LOG" && [ "$(nb_up)" = 0 ] && ! grep -q 'compose up' "$FAUX_LOG" && [ "$(nb_restes)" = 0 ]; echo $?)"
  verifie "db_up E1c ($rc) : le message dit que la vérification n'a pas pu se faire" "$(grep -qi 'vérification' "$tmp/s" && grep -qiE 'pas pu|impossible' "$tmp/s"; echo $?)"
  verifie "db_up E1c ($rc) : aucune consigne de suppression du volume (ni docker volume rm, ni « supprimer »), aucun secret" "$(! grep -qiE 'volume rm|supprimer|supprime' "$tmp/s" && sans_secret; echo $?)"
done
# Le message du code 4 reste le seul à parler de suppression du volume.
reinit
FAUX_VOLUME=1 FAUX_PGVERSION=0 lance; code=$?
verifie "db_up E1c : le message du code 4 garde la consigne de suppression (docker volume rm pmzilla-lab_pgdata)" "$([ $code -eq 4 ] && grep -q 'docker volume rm pmzilla-lab_pgdata' "$tmp/s"; echo $?)"
verifie "db_up E1c : db_up.sh ne contient qu'un seul « docker volume rm » (celui du code 4)" "$([ "$(grep -c 'docker volume rm' "$racine/tools/db_up.sh")" = 1 ]; echo $?)"

# Contrôles statiques de db_up.sh et du compose.
verifie "db_up : le script ne contient pas de set -x ni d'export persistant" "$(grep -Eq '^[^#]*(set -[a-z]*x|export )' "$racine/tools/db_up.sh"; [ $? -ne 0 ]; echo $?)"
verifie "db_up E1 : db_up.sh ne met pas le mot de passe dans une variable POSTGRES_PASSWORD de l'environnement de docker compose" "$(grep -Eq '^[^#]*POSTGRES_PASSWORD=("|\$)' "$racine/tools/db_up.sh"; [ $? -ne 0 ]; echo $?)"
verifie "db_up E1 : db_up.sh ne mentionne jamais TMPDIR hors commentaire (le fichier n'est pas partagé avec la VM de Colima sous TMPDIR)" "$(grep -Eq '^[^#]*TMPDIR' "$racine/tools/db_up.sh"; [ $? -ne 0 ]; echo $?)"
verifie "db_up E1 : db_up.sh place le fichier sous .pmzilla-lab et lit l'existence du volume par docker volume inspect" "$(grep -Eq '^[^#]*\.pmzilla-lab' "$racine/tools/db_up.sh" && grep -Eq '^[^#]*docker volume inspect' "$racine/tools/db_up.sh"; echo $?)"
verifie "db_up E1 : docker-compose.yml déclare POSTGRES_PASSWORD_FILE" "$(grep -Eq '^[^#]*POSTGRES_PASSWORD_FILE' "$racine/docker-compose.yml"; echo $?)"
verifie "db_up E1 : docker-compose.yml monte le fichier de mot de passe en lecture seule (:ro)" "$(grep -E '^[^#]*PMZILLA_LAB_DB_PW_FILE' "$racine/docker-compose.yml" | grep -q ':ro'; echo $?)"
verifie "db_up E1 : docker-compose.yml : le seul repli de PMZILLA_LAB_DB_PW_FILE est /dev/null" "$([ "$(grep -E '^[^#]*PMZILLA_LAB_DB_PW_FILE' "$racine/docker-compose.yml" | grep -oE 'PMZILLA_LAB_DB_PW_FILE[^}]*' | sort -u)" = 'PMZILLA_LAB_DB_PW_FILE:-/dev/null' ]; echo $?)"
verifie "db_up E1 : docker-compose.yml n'interpole pas POSTGRES_PASSWORD et n'en déclare aucune variable nue hors commentaire (seul POSTGRES_PASSWORD_FILE)" "$(grep -E '^[^#]*POSTGRES_PASSWORD([^_A-Za-z]|$)' "$racine/docker-compose.yml" | grep -q .; [ $? -ne 0 ]; echo $?)"
if [ -n "$VRAI_DOCKER" ] && HOME="$HOME_REEL" "$VRAI_DOCKER" compose version >/dev/null 2>&1; then
  POSTGRES_PASSWORD="$MDP" HOME="$HOME_REEL" "$VRAI_DOCKER" compose -f "$racine/docker-compose.yml" config > "$tmp/cfg" 2>&1; code=$?
  verifie "db_up E1 : docker compose config (mot de passe factice en environnement) ne contient pas le mot de passe" "$([ $code -eq 0 ] && ! grep -q "$MDP" "$tmp/cfg"; echo $?)"
else
  echo "saut : docker compose absent, configuration du conteneur non vérifiée par docker compose config (les contrôles statiques ci-dessus restent)"
fi

: > "$FAUX_LOG"
FAUX_COLIMA=1 FAUX_ENTREE=1 bash "$racine/tools/db_up.sh" down > "$tmp/s" 2>&1; code=$?
verifie "db_up down : arrête sans supprimer le volume (pas de -v)" "$([ $code -eq 0 ] && grep -q 'compose down$' <(sed 's/ | PW=.*//' "$FAUX_LOG") && ! grep -Eq 'down.* -v|--volumes' "$FAUX_LOG"; echo $?)"
verifie "db_up down : ne lit pas le Trousseau" "$(grep -q '^security' "$FAUX_LOG"; [ $? -ne 0 ]; echo $?)"

FAUX_COLIMA=1 FAUX_ENTREE=1 bash "$racine/tools/db_up.sh" bidon > "$tmp/s" 2>&1; code=$?
verifie "db_up : option inconnue refusée (code 2)" "$([ $code -eq 2 ]; echo $?)"

FAUX_COLIMA=0 FAUX_ENTREE=1 bash "$racine/tools/db_up.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_up : Colima arrêté, message clair et code non nul" "$([ $code -ne 0 ] && grep -q 'Colima ne tourne pas' "$tmp/s"; echo $?)"

FAUX_DOCKER_INFO=1 FAUX_ENTREE=1 bash "$racine/tools/db_up.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_up : Docker muet, message clair et code non nul" "$([ $code -ne 0 ] && grep -q 'Docker ne répond pas' "$tmp/s"; echo $?)"

# --- db_backup.sh
sauv="$tmp/sauvegardes"
export DB_BACKUP_SAUVEGARDES="$sauv" DB_BACKUP_DATE="2026-10-08"
bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : code 0" "$code"
verifie "db_backup : dossier db-2026-10-08 créé" "$([ -d "$sauv/db-2026-10-08" ]; echo $?)"
verifie "db_backup : un fichier par schéma (dont mothra, R-20261118-28 (8)), plus le dump partiel quality-sans-texte" "$([ -s "$sauv/db-2026-10-08/knowledge.dump" ] && [ -s "$sauv/db-2026-10-08/cases.dump" ] && [ -s "$sauv/db-2026-10-08/flow.dump" ] && [ -s "$sauv/db-2026-10-08/flow_app.dump" ] && [ ! -e "$sauv/db-2026-10-08/flow_app.absent" ] && [ -s "$sauv/db-2026-10-08/mothra.dump" ] && [ -s "$sauv/db-2026-10-08/quality-sans-texte.dump" ] && [ "$(ls "$sauv/db-2026-10-08" | wc -l | tr -d ' ')" = 6 ]; echo $?)"
verifie "db_backup : le dump de mothra est celui de son schéma (pg_dump -n mothra)" "$([ "$(cat "$sauv/db-2026-10-08/mothra.dump")" = "DUMP mothra" ]; echo $?)"
verifie "db_backup : chaque fichier contient le dump de son schéma" "$([ "$(cat "$sauv/db-2026-10-08/cases.dump")" = "DUMP cases" ]; echo $?)"
verifie "db_backup : aucun mot de passe demandé ni lu (pas de security, PW vide)" "$(! grep -q '^security' "$FAUX_LOG" && ! grep 'pg_dump' "$FAUX_LOG" | grep -q 'PW=.'; echo $?)"
verifie "db_backup : la sortie ne contient que chemins et tailles" "$(grep -q "$MDP" "$tmp/s"; [ $? -ne 0 ]; echo $?)"
# Schéma quality (R-78, design D10) : le contenu des stories ne vit que dans la base, jamais dans une sauvegarde.
verifie "db_backup : six pg_dump (knowledge, cases, flow, flow_app, mothra et le dump partiel ; compte aligné par masking-optional, liste fermée R-20261116-09), aucun ne vise le schéma quality entier" "$([ "$(grep -c 'pg_dump' "$FAUX_LOG")" = 6 ] && ! grep 'pg_dump' "$FAUX_LOG" | grep -Eq -- '-n quality|-n \"?quality'; echo $?)"
verifie "db_backup : une seule commande vise des tables, les trois de quality nommées une à une, données seulement, dans un seul fichier" "$([ "$(grep 'pg_dump' "$FAUX_LOG" | grep -c -- ' -t ')" = 1 ] && l="$(grep 'pg_dump' "$FAUX_LOG" | grep -- ' -t ')" && [ "$(printf '%s' "$l" | grep -o -- '-t [a-z_.]*' | tr '\n' ' ')" = '-t quality.team_attributes -t quality.team_reviews -t quality.overlay_versions ' ] && printf '%s' "$l" | grep -q -- '--data-only'; echo $?)"
verifie "db_backup : aucune commande ne vise items, contenus, verdicts, retours de coaching ni éléments d'équipe" "$(grep 'pg_dump' "$FAUX_LOG" | grep -Eq 'quality\.(items|item_teams|contents|assessments|coaching_feedback)'; [ $? -ne 0 ]; echo $?)"
verifie "db_backup : seul le fichier quality-sans-texte.dump porte le nom quality" "$([ "$(ls "$sauv/db-2026-10-08" | grep -c quality)" = 1 ] && [ -s "$sauv/db-2026-10-08/quality-sans-texte.dump" ]; echo $?)"
verifie "db_backup : le dump partiel porte les trois tables (attributs, relectures, versions)" "$(grep -q 'equipe-a|t' "$sauv/db-2026-10-08/quality-sans-texte.dump" && grep -q '1|equipe-a|5' "$sauv/db-2026-10-08/quality-sans-texte.dump" && grep -q 'ov|1|empreinte' "$sauv/db-2026-10-08/quality-sans-texte.dump"; echo $?)"
verifie "db_backup : aucune sentinelle (clé, texte, retour de coaching, verdict) dans aucun fichier du dossier daté ni dans la sortie" "$(grep -rEq "$SENTINELLES" "$sauv/db-2026-10-08" "$tmp/s"; [ $? -ne 0 ]; echo $?)"
verifie "db_backup : le dump partiel est en 600" "$([ "$(stat -f %Lp "$sauv/db-2026-10-08/quality-sans-texte.dump")" = 600 ]; echo $?)"
verifie "db_backup : la liste par défaut des schémas du script ne cite pas quality" "$(grep -E '^SCHEMAS=' "$racine/tools/db_backup.sh" | grep -q quality; [ $? -ne 0 ]; echo $?)"
verifie "db_backup : la liste par défaut des schémas du script de restauration ne cite pas quality" "$(grep -E '^SCHEMAS=' "$racine/tools/db_restore_test.sh" | grep -q quality; [ $? -ne 0 ]; echo $?)"
# R-20261118-28 (8) : mothra entre dans les schémas sauvegardés par défaut, aucun schéma retiré ; sauvegarde et restauration gardent la même liste.
verifie "db_backup : la liste par défaut des schémas du script est exactement knowledge cases flow flow_app mothra" "$(grep -qxF 'SCHEMAS="${DB_BACKUP_SCHEMAS:-knowledge cases flow flow_app mothra}"' "$racine/tools/db_backup.sh"; echo $?)"
verifie "db_backup : la liste par défaut des schémas du script de restauration est la même, mothra compris" "$(grep -qxF 'SCHEMAS="${DB_RESTORE_SCHEMAS:-knowledge cases flow flow_app mothra}"' "$racine/tools/db_restore_test.sh"; echo $?)"

bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : le dossier du jour n'est jamais écrasé, second passage en succès (code 0)" "$([ $code -eq 0 ] && grep -q 'existe déjà' "$tmp/s" && [ "$(cat "$sauv/db-2026-10-08/cases.dump")" = "DUMP cases" ]; echo $?)"

# Second passage de launchd : succès sans toucher à Docker (même Colima arrêté), sans notification.
: > "$FAUX_LOG"; : > "$OSA_LOG"
FAUX_DOCKER_INFO=1 DB_BACKUP_NOTIFIER=1 bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : sauvegarde du jour présente et Docker muet, code 0, aucun appel docker, aucune notification" "$([ $code -eq 0 ] && grep -q 'existe déjà' "$tmp/s" && [ ! -s "$FAUX_LOG" ] && [ ! -s "$OSA_LOG" ]; echo $?)"

# Permissions : dossiers en 700, dumps en 600 (même avec un umask large).
verifie "db_backup : dossiers en 700 et dumps en 600" "$([ "$(stat -f %Lp "$sauv")" = 700 ] && [ "$(stat -f %Lp "$sauv/db-2026-10-08")" = 700 ] && [ "$(stat -f %Lp "$sauv/db-2026-10-08/flow.dump")" = 600 ] && [ "$(stat -f %Lp "$sauv/db-2026-10-08/knowledge.dump")" = 600 ]; echo $?)"
(umask 000; DB_BACKUP_SAUVEGARDES="$tmp/large" DB_BACKUP_DATE="2026-10-08" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1)
verifie "db_backup : umask 000 du lanceur, dossiers toujours en 700 et dumps en 600" "$([ "$(stat -f %Lp "$tmp/large")" = 700 ] && [ "$(stat -f %Lp "$tmp/large/db-2026-10-08")" = 700 ] && [ "$(stat -f %Lp "$tmp/large/db-2026-10-08/cases.dump")" = 600 ]; echo $?)"

# Dossier des sauvegardes : celui du module partagé (lab_paths), pas un défaut fixe sous le HOME.
deplace="$tmp/deplace"
env -u DB_BACKUP_SAUVEGARDES PMZILLA_LAB_DATA="$deplace" DB_BACKUP_DATE="2026-10-08" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : sans DB_BACKUP_SAUVEGARDES, la sauvegarde va sous le dossier de données du labo (PMZILLA_LAB_DATA/sauvegardes), pas sous HOME" "$([ $code -eq 0 ] && [ -s "$deplace/sauvegardes/db-2026-10-08/cases.dump" ] && [ ! -e "$HOME/.pmzilla-lab/sauvegardes" ]; echo $?)"
explicite="$tmp/explicite"
DB_BACKUP_SAUVEGARDES="$explicite" PMZILLA_LAB_DATA="$deplace" DB_BACKUP_DATE="2026-10-09" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : DB_BACKUP_SAUVEGARDES l'emporte sur le dossier de données du labo" "$([ $code -eq 0 ] && [ -s "$explicite/db-2026-10-09/cases.dump" ] && [ ! -e "$deplace/sauvegardes/db-2026-10-09" ]; echo $?)"

# Rotation par défaut : 14 dossiers gardés ; réglage invalide refusé sans rien supprimer.
export DB_BACKUP_GARDER=6
for j in 01 02 03 04 05 06 07; do DB_BACKUP_DATE="2026-09-$j" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; done
verifie "db_backup : rotation, 6 dossiers db-* gardés" "$([ "$(ls "$sauv" | grep -Ec '^db-')" = 6 ]; echo $?)"
verifie "db_backup : le plus récent est gardé, le plus ancien supprimé" "$([ -d "$sauv/db-2026-10-08" ] && [ ! -d "$sauv/db-2026-09-01" ]; echo $?)"
verifie "db_backup : la rotation affiche ce qu'elle supprime" "$(grep -q 'Supprimée : .*db-2026-09-0' "$tmp/s"; echo $?)"
mkdir -p "$sauv/db-2026-01-01-matin"; echo x > "$sauv/db-2026-01-01-matin/flow.dump"
DB_BACKUP_DATE="2026-10-07" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1
verifie "db_backup : un dossier avec étiquette (db-AAAA-MM-JJ-matin) n'est ni compté ni supprimé par la rotation" "$([ -d "$sauv/db-2026-01-01-matin" ] && ! grep -q 'matin' "$tmp/s" && [ "$(ls "$sauv" | grep -Ec '^db-[0-9]{4}-[0-9]{2}-[0-9]{2}$')" = 6 ]; echo $?)"

FAUX_ABSENTS="flow" DB_BACKUP_DATE="2026-10-09" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : schéma absent signalé, code non nul, les autres sauvegardés" "$([ $code -ne 0 ] && grep -q 'Schéma absent, non sauvegardé : flow' "$tmp/s" && [ -s "$sauv/db-2026-10-09/knowledge.dump" ] && [ ! -e "$sauv/db-2026-10-09/flow.dump" ]; echo $?)"

# masking-optional (B4) : flow_app absent avant sa migration n'est pas un échec ; après elle, c'en est un.
FAUX_ABSENTS="flow_app" FAUX_MIGRATION_FLOW_APP=0 DB_BACKUP_DATE="2026-10-09-avant" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : flow_app absent avant sa migration : code 0, une ligne, fichier flow_app.absent vide, les autres dumps faits" "$([ $code -eq 0 ] && [ "$(grep -c 'flow_app' "$tmp/s")" = 1 ] && [ -f "$sauv/db-2026-10-09-avant/flow_app.absent" ] && [ ! -s "$sauv/db-2026-10-09-avant/flow_app.absent" ] && [ ! -e "$sauv/db-2026-10-09-avant/flow_app.dump" ] && [ -s "$sauv/db-2026-10-09-avant/flow.dump" ] && [ -s "$sauv/db-2026-10-09-avant/mothra.dump" ]; echo $?)"
FAUX_ABSENTS="flow_app" DB_BACKUP_DATE="2026-10-09-apres" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : flow_app absent après sa migration : code 1, schéma signalé, aucun fichier flow_app.absent" "$([ $code -eq 1 ] && grep -q 'Schéma absent, non sauvegardé : flow_app' "$tmp/s" && [ ! -e "$sauv/db-2026-10-09-apres/flow_app.absent" ]; echo $?)"
FAUX_ABSENTS="flow" FAUX_MIGRATION_FLOW_APP=0 DB_BACKUP_DATE="2026-10-09-autre" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : la tolérance ne vaut que pour flow_app : flow absent reste un échec" "$([ $code -eq 1 ] && [ ! -e "$sauv/db-2026-10-09-autre/flow.absent" ]; echo $?)"

FAUX_ABSENTS="mothra" DB_BACKUP_DATE="2026-10-09-sansm" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : schéma mothra absent signalé, code 1, les autres dumps (dont le dump partiel de quality) sauvegardés" "$([ $code -eq 1 ] && grep -q 'Schéma absent, non sauvegardé : mothra' "$tmp/s" && [ -s "$sauv/db-2026-10-09-sansm/flow.dump" ] && [ -s "$sauv/db-2026-10-09-sansm/quality-sans-texte.dump" ] && [ ! -e "$sauv/db-2026-10-09-sansm/mothra.dump" ]; echo $?)"

FAUX_ABSENTS="quality" DB_BACKUP_DATE="2026-10-09-sansq" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : schéma quality absent, dump partiel non fait, code 1, les trois autres dumps sauvegardés" "$([ $code -eq 1 ] && grep -q 'Schéma absent, non sauvegardé : quality' "$tmp/s" && [ -s "$sauv/db-2026-10-09-sansq/flow.dump" ] && [ ! -e "$sauv/db-2026-10-09-sansq/quality-sans-texte.dump" ]; echo $?)"

FAUX_CONTENEUR=0 DB_BACKUP_DATE="2026-10-10" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : conteneur arrêté, message dédié, aucun dossier créé" "$([ $code -ne 0 ] && grep -q 'conteneur de la base est arrêté' "$tmp/s" && grep -q 'db_up.sh' "$tmp/s" && [ ! -e "$sauv/db-2026-10-10" ]; echo $?)"

FAUX_PRET=1 DB_BACKUP_DATE="2026-10-10" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : conteneur sain mais PostgreSQL muet, message distinct de « arrêté »" "$([ $code -ne 0 ] && grep -q 'tourne mais PostgreSQL ne répond pas' "$tmp/s" && ! grep -q 'est arrêté' "$tmp/s" && [ ! -e "$sauv/db-2026-10-10" ]; echo $?)"

FAUX_DOCKER_INFO=1 DB_BACKUP_DATE="2026-10-10" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : Docker muet, message dédié" "$([ $code -ne 0 ] && grep -q 'Docker ne répond pas' "$tmp/s"; echo $?)"

unset DB_BACKUP_GARDER
# Rotation par défaut (14) sur un dossier neuf : 16 jours de sauvegardes, les 14 plus récents restent.
rot="$tmp/rotation"
for j in 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16; do
  DB_BACKUP_SAUVEGARDES="$rot" DB_BACKUP_DATE="2026-08-$j" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1
done
verifie "db_backup : rotation par défaut, 14 dossiers gardés sur 16" "$([ "$(ls "$rot" | grep -Ec '^db-')" = 14 ] && [ -d "$rot/db-2026-08-16" ] && [ -d "$rot/db-2026-08-03" ] && [ ! -d "$rot/db-2026-08-02" ] && [ ! -d "$rot/db-2026-08-01" ]; echo $?)"
verifie "db_backup : la rotation annonce le nombre gardé" "$(grep -q 'Sauvegardes présentes : 14 (garde les 14 plus récentes)' "$tmp/s"; echo $?)"
DB_BACKUP_GARDER=3 DB_BACKUP_SAUVEGARDES="$rot" DB_BACKUP_DATE="2026-08-17" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1
verifie "db_backup : DB_BACKUP_GARDER=3 règle la rotation" "$([ "$(ls "$rot" | grep -Ec '^db-')" = 3 ] && [ -d "$rot/db-2026-08-17" ]; echo $?)"
for invalide in 0 -1 abc; do
  DB_BACKUP_GARDER="$invalide" DB_BACKUP_SAUVEGARDES="$rot" DB_BACKUP_DATE="2026-08-18" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
  verifie "db_backup : DB_BACKUP_GARDER='$invalide' refusé (code 2), rien créé ni supprimé" "$([ $code -eq 2 ] && [ ! -e "$rot/db-2026-08-18" ] && [ "$(ls "$rot" | grep -Ec '^db-')" = 3 ]; echo $?)"
done

# Notification macOS (faux osascript) : seulement avec DB_BACKUP_NOTIFIER=1, et le message dit la cause.
notif="$tmp/notif"
: > "$OSA_LOG"
FAUX_CONTENEUR=0 DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$notif" DB_BACKUP_DATE="2026-10-11" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : conteneur arrêté sous launchd, code 2, message clair et notification qui dit pourquoi" "$([ $code -eq 2 ] && grep -q 'conteneur de la base est arrêté' "$tmp/s" && [ "$(wc -l < "$OSA_LOG" | tr -d ' ')" = 1 ] && grep -q 'display notification' "$OSA_LOG" && grep -q 'conteneur de la base est arrêté' "$OSA_LOG" && grep -q 'code 2' "$OSA_LOG"; echo $?)"
verifie "db_backup : conteneur arrêté, aucun dossier de sauvegarde créé" "$([ ! -e "$notif/db-2026-10-11" ]; echo $?)"
: > "$OSA_LOG"
FAUX_DOCKER_INFO=1 DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$notif" DB_BACKUP_DATE="2026-10-11" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : Colima arrêté sous launchd, code 2, notification qui nomme Colima" "$([ $code -eq 2 ] && grep -q 'Colima' "$OSA_LOG"; echo $?)"
: > "$OSA_LOG"
FAUX_CONTENEUR=0 DB_BACKUP_SAUVEGARDES="$notif" DB_BACKUP_DATE="2026-10-11" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : lancé à la main (sans DB_BACKUP_NOTIFIER), échec sans notification" "$([ $code -eq 2 ] && [ ! -s "$OSA_LOG" ]; echo $?)"
: > "$OSA_LOG"
DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$notif" DB_BACKUP_DATE="2026-10-11" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : sauvegarde réussie sous launchd, code 0, aucune notification" "$([ $code -eq 0 ] && [ ! -s "$OSA_LOG" ]; echo $?)"
: > "$OSA_LOG"
FAUX_ABSENTS="flow" DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$notif" DB_BACKUP_DATE="2026-10-12" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : schéma absent sous launchd, code 1 et notification" "$([ $code -eq 1 ] && grep -q 'code 1' "$OSA_LOG"; echo $?)"
verifie "db_backup : aucune notification ne contient de mot de passe, de chemin de dump ni de contenu" "$(grep -Eq "$MDP|DUMP |\.dump" "$OSA_LOG"; [ $? -ne 0 ]; echo $?)"

# --- contrôle du gel d'un passage planifié (morning-guard-light D8, R-20261102-5, Q278) : DB_BACKUP_FREEZE_CHECK remplace « uv run tools/pilot.py freeze --check »
gel="$tmp/gel"; : > "$OSA_LOG"; : > "$FAUX_LOG"
gel_donnees="$tmp/gel-donnees"; mkdir -p "$gel_donnees"
DB_BACKUP_FREEZE_CHECK='exit 4' DB_BACKUP_NOTIFIER=1 PMZILLA_LAB_DATA="$gel_donnees" DB_BACKUP_SAUVEGARDES="$gel" DB_BACKUP_DATE="2026-10-13" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : passage planifié pendant une fin de branche (gel 4) : sauté, code 0, ligne de saut" "$([ $code -eq 0 ] && grep -qF 'sauvegarde planifiée sautée : une fin de branche est en cours ; nouvel essai au passage horaire' "$tmp/s"; echo $?)"
verifie "db_backup : gel 4 : aucun dossier, aucun repère, aucun appel à Docker, aucune notification" "$([ ! -e "$gel/db-2026-10-13" ] && [ ! -e "$gel_donnees/sauvegarde.encours" ] && ! grep -q '^docker' "$FAUX_LOG" && ! grep -q '^MARQ' "$FAUX_LOG" && [ ! -s "$OSA_LOG" ]; echo $?)"
# l'absence finale du repère ne prouve rien (il est retiré à la sortie) : l'ordre est vérifié sur le texte (contrôle du dossier du jour, puis gel, puis poser_repere)
ordre=$(grep -n -E '^if \[ -e "\$CIBLE" \]; then$|^if \[ "\$\{DB_BACKUP_NOTIFIER:-\}" = "1" \]; then$|^poser_repere sauvegarde\.encours$' "$racine/tools/db_backup.sh" | cut -d: -f1 | tr '\n' ' ')
read -r l_sanctum l_jour l_gel l_repere reste <<< "$ordre"
verifie "statique : db_backup.sh sauvegarde le sanctum, puis contrôle le dossier du jour, puis le gel, puis pose le repère (quatre lignes, dans cet ordre)" "$([ -n "$l_repere" ] && [ -z "$reste" ] && [ "$l_sanctum" -lt "$l_jour" ] && [ "$l_jour" -lt "$l_gel" ] && [ "$l_gel" -lt "$l_repere" ]; echo $?)"
l_appel=$(grep -n -E '^[^#]*tools/sauvegarde_sanctum\.sh' "$racine/tools/db_backup.sh" | head -1 | cut -d: -f1)
verifie "statique : l'appel de sauvegarde_sanctum.sh est entre sa condition et le contrôle du dossier du jour" "$([ -n "$l_appel" ] && [ -n "$l_repere" ] && [ "$l_sanctum" -lt "$l_appel" ] && [ "$l_appel" -lt "$l_jour" ]; echo $?)"
: > "$FAUX_LOG"
DB_BACKUP_FREEZE_CHECK='exit 0' DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$gel" DB_BACKUP_DATE="2026-10-13" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : passage planifié suivant, gel 0 : la sauvegarde a lieu et écrit le dossier du jour" "$([ $code -eq 0 ] && [ -d "$gel/db-2026-10-13" ] && grep -q '^docker' "$FAUX_LOG" && ! grep -q 'sautée' "$tmp/s"; echo $?)"
rm -rf "$gel/db-2026-10-14"
DB_BACKUP_FREEZE_CHECK='exit 2' DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$gel" DB_BACKUP_DATE="2026-10-14" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : contrôle du gel impossible (code 2) : ligne du verrou illisible, la sauvegarde a lieu" "$([ $code -eq 0 ] && grep -qF 'verrou de fin illisible (code 2) : passage lancé' "$tmp/s" && [ -d "$gel/db-2026-10-14" ]; echo $?)"
rm -f "$tmp/gel-appele"
DB_BACKUP_FREEZE_CHECK="touch $tmp/gel-appele; exit 4" DB_BACKUP_SAUVEGARDES="$gel" DB_BACKUP_DATE="2026-10-15" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : passage manuel (sans DB_BACKUP_NOTIFIER) : le contrôle du gel n'est jamais appelé, la sauvegarde a lieu" "$([ $code -eq 0 ] && [ ! -e "$tmp/gel-appele" ] && [ -d "$gel/db-2026-10-15" ]; echo $?)"
: > "$FAUX_LOG"
DB_BACKUP_FREEZE_CHECK="touch $tmp/gel-appele; exit 4" DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$gel" DB_BACKUP_DATE="2026-10-15" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : dossier du jour déjà là, gel 4 possible : le contrôle n'est pas appelé, 'existe déjà', code 0, aucun appel à Docker" "$([ $code -eq 0 ] && [ ! -e "$tmp/gel-appele" ] && grep -q 'existe déjà' "$tmp/s" && ! grep -q '^docker' "$FAUX_LOG"; echo $?)"
: > "$OSA_LOG"

# --- change guard-sanctum-backup : le passage planifié sauvegarde le sanctum (fictif) d'abord ; un échec ne change jamais la sauvegarde de la base
jour_s="2026-03-10"
l_export=$(grep -n -m1 '^export SANCTUM_SOURCE=' "$0" | cut -d: -f1); l_premier=$(grep -n -m1 'bash "$racine/tools/db_backup\.sh"' "$0" | cut -d: -f1)
verifie "sanctum : le sanctum fictif est posé avant le premier appel de db_backup.sh" "$([ -n "$l_export" ] && [ "$l_export" -lt "$l_premier" ]; echo $?)"
passe() { # dossier-des-sauvegardes : un passage planifié daté du 2026-03-10
  : > "$FAUX_LOG"; : > "$OSA_LOG"
  SANCTUM_DATE="$jour_s" DB_BACKUP_DATE="$jour_s" DB_BACKUP_NOTIFIER=1 DB_BACKUP_SAUVEGARDES="$1" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1
}
copie_sanctum() { [ "$(find "$1/bmad-memory-$jour_s" -type f 2>/dev/null | wc -l | tr -d ' ')" = 3 ]; }

s="$tmp/s-normal"; passe "$s"; code=$?
verifie "sanctum : passage planifié normal : sauvegarde du sanctum et de la base, code 0" "$([ $code -eq 0 ] && copie_sanctum "$s" && [ -s "$s/db-$jour_s/cases.dump" ]; echo $?)"

s="$tmp/s-arrete"; FAUX_CONTENEUR=0 passe "$s"; code=$?
verifie "sanctum : base arrêtée : sanctum sauvegardé, aucun dossier de base, code 2" "$([ $code -eq 2 ] && copie_sanctum "$s" && [ ! -e "$s/db-$jour_s" ]; echo $?)"

s="$tmp/s-deja"; mkdir -p "$s/db-$jour_s"; echo ancien > "$s/db-$jour_s/cases.dump"; passe "$s"; code=$?
verifie "sanctum : base déjà sauvegardée : sanctum créé, base inchangée, aucun appel à Docker, code 0" "$([ $code -eq 0 ] && copie_sanctum "$s" && [ "$(cat "$s/db-$jour_s/cases.dump")" = ancien ] && ! grep -q '^docker' "$FAUX_LOG"; echo $?)"

echo change >> "$sanctum/a/un.md"; passe "$s"; code=$?
verifie "sanctum : les deux déjà faites : inchangées, aucune ligne d'échec, aucune notification, code 0" "$([ $code -eq 0 ] && copie_sanctum "$s" && ! grep -q change "$s/bmad-memory-$jour_s/a/un.md" && ! grep -q 'Sauvegarde du sanctum en échec' "$tmp/s" && grep -q 'La sauvegarde du jour existe déjà : .*bmad-memory-' "$tmp/s" && [ ! -s "$OSA_LOG" ]; echo $?)"

s="$tmp/s-manuel"; SANCTUM_DATE="$jour_s" DB_BACKUP_DATE="$jour_s" DB_BACKUP_SAUVEGARDES="$s" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "sanctum : passage manuel : aucune sauvegarde du sanctum" "$([ $code -eq 0 ] && [ -d "$s/db-$jour_s" ] && [ ! -e "$s/bmad-memory-$jour_s" ]; echo $?)"

s="$tmp/s-absent"; SANCTUM_SOURCE="$tmp/sanctum-absent" passe "$s"; code=$?
verifie "sanctum absent, base sauvegardée : ligne d'échec (code 2), base complète, aucune notification, code 0" "$([ $code -eq 0 ] && grep -qF 'Sauvegarde du sanctum en échec (code 2)' "$tmp/s" && [ -s "$s/db-$jour_s/cases.dump" ] && [ -s "$s/db-$jour_s/quality-sans-texte.dump" ] && [ ! -s "$OSA_LOG" ]; echo $?)"

s="$tmp/s-deux"; SANCTUM_SOURCE="$tmp/sanctum-absent" FAUX_CONTENEUR=0 passe "$s"; code=$?
verifie "sanctum absent et base arrêtée : ligne d'échec, code 2, une seule notification qui nomme le conteneur et pas le sanctum" "$([ $code -eq 2 ] && grep -qF 'Sauvegarde du sanctum en échec (code 2)' "$tmp/s" && [ "$(grep -c '^osascript' "$OSA_LOG")" = 1 ] && grep -q 'conteneur' "$OSA_LOG" && ! grep -qi 'sanctum' "$OSA_LOG"; echo $?)"

s="$tmp/s-gel"; DB_BACKUP_FREEZE_CHECK='exit 4' passe "$s"; code=$?
verifie "sanctum : pendant une fin de branche, le sanctum est sauvegardé et la base sautée, code 0" "$([ $code -eq 0 ] && copie_sanctum "$s" && [ ! -e "$s/db-$jour_s" ] && grep -q 'sautée' "$tmp/s"; echo $?)"
: > "$OSA_LOG"

# --- change run-worktree (D14) : repère de passage sauvegarde.encours, dossier de contenu, âge maximal
donnees="$tmp/donnees-labo"; mkdir -p "$donnees"; export PMZILLA_LAB_DATA="$donnees"
repere="$donnees/sauvegarde.encours"
unset DB_BACKUP_GARDER
: > "$FAUX_LOG"
DB_BACKUP_DATE="2027-01-01" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : pendant la sauvegarde, le dossier existe et porte l'identifiant du processus du script" "$(l=$(grep -m1 '^MARQ' "$FAUX_LOG"); [ -n "$l" ] && [ "$(echo "$l" | sed -E 's/^MARQ ([0-9]*) PPID=.*/\1/')" = "$(echo "$l" | sed -E 's/.*PPID=//')" ] && echo "$l" | grep -Eq '^MARQ [0-9]+ '; echo $?)"
verifie "repère : après la sauvegarde, plus de repère, code 0" "$([ $code -eq 0 ] && [ ! -e "$repere" ]; echo $?)"

DB_BACKUP_DATE="2027-01-01" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : sauvegarde du jour déjà présente (code 0) : aucun repère laissé" "$([ $code -eq 0 ] && grep -q 'existe déjà' "$tmp/s" && [ ! -e "$repere" ]; echo $?)"
DB_BACKUP_DATE="demain" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : refus d'argument (code 2) : aucun repère créé ni laissé" "$([ $code -eq 2 ] && [ ! -e "$repere" ] && ! grep -q 'Repère' "$tmp/s"; echo $?)"

mkdir -p "$donnees/veille.verrou"; echo 4242 > "$donnees/veille.verrou/pid"
FAUX_ABSENTS="flow" DB_BACKUP_DATE="2027-01-02" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : schéma absent (code 1) : plus de repère, et le verrou de la veille est intact" "$([ $code -eq 1 ] && [ ! -e "$repere" ] && [ "$(cat "$donnees/veille.verrou/pid")" = 4242 ]; echo $?)"
rm -rf "$donnees/veille.verrou"

( : ) & mort=$!; wait "$mort" 2>/dev/null
mkdir "$repere"; echo "$mort" > "$repere/pid"; date +%s > "$repere/debut"
DB_BACKUP_DATE="2027-01-03" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : périmé (processus mort) : repris et journalisé, sauvegarde faite, aucun repère laissé" "$([ $code -eq 0 ] && grep -q '^Repère de passage périmé, repris$' "$tmp/s" && [ -s "$sauv/db-2027-01-03/cases.dump" ] && [ ! -e "$repere" ]; echo $?)"

mkdir "$repere"; echo "$$" > "$repere/pid"; date +%s > "$repere/debut"
DB_BACKUP_DATE="2027-01-04" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : tenu par un processus vivant : sauvegarde faite sans repère propre, ligne journalisée, dossier intact" "$([ $code -eq 0 ] && grep -q '^Repère de passage déjà tenu : passage sans repère propre$' "$tmp/s" && [ -s "$sauv/db-2027-01-04/cases.dump" ] && [ "$(cat "$repere/pid")" = "$$" ]; echo $?)"
rm -rf "$repere"

mkdir "$repere"; echo "$$" > "$repere/pid"; echo 1 > "$repere/debut"
PMZILLA_RUN_MARKER_MAX_AGE=100 PMZILLA_RUN_NOW=5000 DB_BACKUP_DATE="2027-01-05" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "repère : processus vivant mais plus vieux que l'âge maximal : périmé, repris" "$([ $code -eq 0 ] && grep -q '^Repère de passage périmé, repris$' "$tmp/s" && [ ! -e "$repere" ]; echo $?)"

if [ "$(id -u)" != 0 ]; then
  ro="$tmp/donnees-ro"; mkdir -p "$ro"; chmod 500 "$ro"
  PMZILLA_LAB_DATA="$ro" DB_BACKUP_DATE="2027-01-06" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
  verifie "repère : dossier de données non inscriptible : ligne journalisée, dumps écrits, code inchangé (0)" "$([ $code -eq 0 ] && grep -q '^Repère de passage impossible à écrire$' "$tmp/s" && [ -s "$sauv/db-2027-01-06/cases.dump" ]; echo $?)"
  FAUX_ABSENTS="flow" PMZILLA_LAB_DATA="$ro" DB_BACKUP_DATE="2027-01-07" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
  verifie "repère : dossier de données non inscriptible et schéma absent : le code reste 1" "$([ $code -eq 1 ]; echo $?)"
  chmod 700 "$ro"
else
  echo "saut : lancé en administrateur, dossier non inscriptible non simulable"
fi

verifie "contenu : le script exporte PMZILLA_LAB_WORKSPACE" "$(grep -Eq '^export PMZILLA_LAB_WORKSPACE' "$racine/tools/db_backup.sh"; echo $?)"

defaut_db="$(grep -E '^[^#]*PMZILLA_RUN_MARKER_MAX_AGE:-[0-9]+' "$racine/tools/db_backup.sh" | head -1 | sed -E 's/.*PMZILLA_RUN_MARKER_MAX_AGE:-([0-9]+).*/\1/')"
defaut_run="$(grep -E '^[^#]*PMZILLA_RUN_MARKER_MAX_AGE:-[0-9]+' "$racine/tools/run_worktree.sh" | head -1 | sed -E 's/.*PMZILLA_RUN_MARKER_MAX_AGE:-([0-9]+).*/\1/')"
verifie "âge maximal du repère : la constante par défaut de db_backup.sh vaut 21600" "$([ "$defaut_db" = 21600 ]; echo $?)"
verifie "âge maximal du repère : la constante de db_backup.sh est celle de run_worktree.sh" "$([ -n "$defaut_db" ] && [ "$defaut_db" = "$defaut_run" ]; echo $?)"
unset PMZILLA_LAB_DATA

# --- docker-compose.yml : le mot de passe n'est pas exigé à l'interpolation (défaut constaté sur la vraie instance)
verifie "compose : POSTGRES_PASSWORD n'est pas déclaré obligatoire (pas de \${POSTGRES_PASSWORD:?)" "$(grep -q '\${POSTGRES_PASSWORD:?' "$racine/docker-compose.yml"; [ $? -ne 0 ]; echo $?)"
verifie "compose : /dev/shm du conteneur porté à 1 Go (la construction parallèle de l'index BM25 de la 0005 y a besoin de plus de 64 Mo)" "$(grep -Eq '^    shm_size: 1gb$' "$racine/docker-compose.yml"; echo $?)"
verifie "compose : aucune valeur de mot de passe écrite dans le fichier" "$(grep -E '^[^#]*POSTGRES_PASSWORD' "$racine/docker-compose.yml" | grep -Eq 'POSTGRES_PASSWORD: *"?[A-Za-z0-9]'; [ $? -ne 0 ]; echo $?)"
if [ -n "$VRAI_DOCKER" ] && HOME="$HOME_REEL" "$VRAI_DOCKER" compose version >/dev/null 2>&1; then
  env -u POSTGRES_PASSWORD HOME="$HOME_REEL" "$VRAI_DOCKER" compose -f "$racine/docker-compose.yml" config > "$tmp/c" 2>&1; code=$?
  verifie "compose : docker compose config réussit sans POSTGRES_PASSWORD (vrai docker)" "$code"
  verifie "compose : ps, port et exec n'ont pas besoin du mot de passe (config sans la variable ne mentionne pas « required »)" "$(grep -qi 'required variable' "$tmp/c"; [ $? -ne 0 ]; echo $?)"
else
  echo "saut : docker compose absent, docker compose config non vérifié"
fi

# Schémas par défaut : seuls knowledge, cases, flow et mothra sont sauvegardés, jamais public (donc pas public.schema_migrations,
# que le test de restauration recrée en appliquant les migrations).
verifie "db_backup : le dossier ne contient aucun dump de public ni de suivi des migrations" "$(ls "$sauv/db-2026-10-08" | grep -Eq 'public|migration'; [ $? -ne 0 ]; echo $?)"
verifie "db_backup : pg_dump n'est lancé que pour knowledge, cases, flow, flow_app et mothra (-n ; liste fermée alignée par R-20261118-28 (8)), jamais pour public" "$([ "$(grep 'pg_dump' "$FAUX_LOG" | grep -- ' -n ' | sed -E 's/.*-n ([a-z_]+).*/\1/' | sort -u | tr '\n' ' ')" = "cases flow flow_app knowledge mothra " ] && ! grep 'pg_dump' "$FAUX_LOG" | grep -Eq -- '-n public|schema_migrations'; echo $?)"

DB_BACKUP_DATE="demain" bash "$racine/tools/db_backup.sh" > "$tmp/s" 2>&1; code=$?
verifie "db_backup : date invalide refusée (code 2)" "$([ $code -eq 2 ]; echo $?)"

# --- db_restore_test.sh : suite voisine, avec son propre faux docker (sauvegarde fabriquée, conteneur jetable simulé)
bash "$racine/tests/db_scripts/test_db_restore_test.sh" > "$tmp/restore" 2>&1; code=$?
grep -v '^[0-9]* réussis' "$tmp/restore"
verifie "db_restore_test : suite voisine tests/db_scripts/test_db_restore_test.sh ($(grep -E '^[0-9]+ réussis' "$tmp/restore" | head -1))" "$code"

# --- db_rehearsal.sh : suite voisine, avec son propre faux docker (copie de répétition simulée)
bash "$racine/tests/db_scripts/test_db_rehearsal.sh" > "$tmp/rehearsal" 2>&1; code=$?
grep -v '^[0-9]* réussis' "$tmp/rehearsal"
verifie "db_rehearsal : suite voisine tests/db_scripts/test_db_rehearsal.sh ($(grep -E '^[0-9]+ réussis' "$tmp/rehearsal" | head -1))" "$code"

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
