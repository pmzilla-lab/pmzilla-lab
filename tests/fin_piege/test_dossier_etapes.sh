#!/bin/bash
# Dossier des étapes inutilisable (tools/etapes/modele-geste.zsh et modele-piege-fin.sh) : sans journal possible, le fichier d'étape
# ne doit ni lancer son corps ni finir en « code 0 (OK) » (vert à tort : la session ne lit que le journal).
# Cas, pour chaque gabarit : dossier absent, dossier non inscriptible, fichier à la place du dossier. Témoin : dossier normal, code 0.
# Aucun réseau, aucune notification (osascript remplacé), rien hors d'un dossier temporaire.
# Lancement à la main : bash tests/fin_piege/test_dossier_etapes.sh
set -u
racine="$(cd "$(dirname "$0")/../.." && pwd)"
tmp=$(mktemp -d) || exit 1
trap 'chmod -R u+w "$tmp" 2>/dev/null; rm -rf "$tmp"' EXIT
export HOME="$tmp/home" TMPDIR="$tmp/tmpdir"; mkdir -p "$HOME" "$TMPDIR" "$tmp/bin" "$tmp/normal" "$tmp/fermé"
printf '#!/bin/sh\nexit 0\n' > "$tmp/bin/osascript"; chmod +x "$tmp/bin/osascript"
export PATH="$tmp/bin:$PATH"
chmod 500 "$tmp/fermé"
: > "$tmp/fichier"
ok=0; ko=0
verifie() { if [ "$2" -eq 0 ]; then echo "ok : $1"; ok=$((ok+1)); else echo "ECHEC : $1"; ko=$((ko+1)); fi; }

# Fichiers factices : le gabarit jusqu'au marqueur du corps, puis un corps qui laisse un témoin s'il est lancé.
construire() { # gabarit sortie corps
  awk -v corps="$3" '/^STEP_PASSWORD_PREFIX=\(\); STEP_PASSWORD_NAMES=\(\)$/ { print "STEP_PASSWORD_PREFIX=(DEMO_); STEP_PASSWORD_NAMES=(DEMO_PASSWORD)"; next }
    { print } /^# ===== CORPS DU FICHIER =====$/ { print corps; exit }' "$1" > "$2"
}
construire "$racine/tools/etapes/modele-geste.zsh" "$tmp/geste.zsh" 'faire touch "$TEMOIN"; sortir $?'
construire "$racine/tools/etapes/modele-piege-fin.sh" "$tmp/fin.sh" ': > "$TEMOIN"; sortir 0'
command -v zsh >/dev/null; verifie "zsh est disponible" $?
[ ! -w "$tmp/fermé" ]; verifie "le dossier « non inscriptible » l'est vraiment (test lancé sans les droits root)" $?

n=0
cas() { # libelle shell fichier dossier attendu(vert|refus)
  local lib=$1 sh=$2 f=$3 dossier=$4 attendu=$5 rc temoin
  n=$((n+1)); temoin="$tmp/temoin-$n"
  ETAPE_DIR="$dossier" ETAPE_A_BLANC=0 TEMOIN="$temoin" "$sh" "$f" > "$tmp/ecran-$n" 2>&1 < /dev/null; rc=$?
  if [ "$attendu" = vert ]; then
    [ "$rc" -eq 0 ]; verifie "$lib : code 0 (obtenu $rc)" $?
    [ -e "$temoin" ]; verifie "$lib : le corps est lancé" $?
    grep -qF "code 0 (OK)" "$dossier"/*.log; verifie "$lib : le journal porte « code 0 (OK) »" $?
  else
    [ "$rc" -ne 0 ]; verifie "$lib : code de sortie non nul (obtenu $rc)" $?
    [ "$rc" -eq 78 ]; verifie "$lib : code 78 exactement (obtenu $rc)" $?
    grep -qxF "pas encore prêt : dossier des étapes absent ou non inscriptible : $dossier" "$tmp/ecran-$n"; verifie "$lib : le refus est dit à l'écran" $?
    ! grep -qF "(OK)" "$tmp/ecran-$n"; verifie "$lib : aucun « (OK) » à l'écran" $?
    [ ! -e "$temoin" ]; verifie "$lib : le corps n'est pas lancé" $?
  fi
}

for paire in "geste zsh geste.zsh" "piege-fin bash fin.sh"; do
  set -- $paire
  rm -rf "$tmp/normal"; mkdir -p "$tmp/normal"
  cas "$1, témoin dossier normal" "$2" "$tmp/$3" "$tmp/normal" vert
  cas "$1, dossier absent" "$2" "$tmp/$3" "$tmp/absent" refus
  cas "$1, dossier non inscriptible" "$2" "$tmp/$3" "$tmp/fermé" refus
  cas "$1, fichier à la place du dossier" "$2" "$tmp/$3" "$tmp/fichier" refus
done

# Dossier perdu en cours de geste : le contrôle du départ est passé, puis le journal ne peut plus être écrit (dossier retiré, ou ajout au
# journal refusé comme sur un disque plein, simulé par le journal passé en lecture seule). Le geste ne doit pas finir en « code 0 (OK) ».
# Dossier rendu non inscriptible en cours de geste : pas de cas, le journal déjà ouvert reste écrit en entier.
construire "$racine/tools/etapes/modele-geste.zsh" "$tmp/geste-retire.zsh" ': > "$TEMOIN"; faire rm -rf "$ETAPE_DIR"; sortir 0'
construire "$racine/tools/etapes/modele-geste.zsh" "$tmp/geste-plein.zsh" ': > "$TEMOIN"; faire chmod 400 "$JOURNAL"; sortir 0'
construire "$racine/tools/etapes/modele-piege-fin.sh" "$tmp/fin-retire.sh" ': > "$TEMOIN"; rm -rf "$ETAPE_DIR"; sortir 0'
construire "$racine/tools/etapes/modele-piege-fin.sh" "$tmp/fin-plein.sh" ': > "$TEMOIN"; chmod 400 "$JOURNAL"; sortir 0'

perdu() { # libelle shell fichier
  local lib=$1 rc temoin d
  n=$((n+1)); temoin="$tmp/temoin-$n"; d="$tmp/perdu-$n"; mkdir "$d"
  ETAPE_DIR="$d" ETAPE_A_BLANC=0 TEMOIN="$temoin" "$2" "$3" > "$tmp/ecran-$n" 2>&1 < /dev/null; rc=$?
  [ -e "$temoin" ]; verifie "$lib : le corps est lancé" $?
  ! cat "$d"/*.log 2>/dev/null | grep -qF "===== TERMINÉ"; verifie "$lib : le journal est bien perdu ou incomplet" $?
  [ "$rc" -ne 0 ]; verifie "$lib : code de sortie non nul (obtenu $rc)" $?
  [ "$rc" -eq 9 ]; verifie "$lib : code 9 exactement, le corps avait réussi (obtenu $rc)" $?
  grep -qxF "journal perdu ou incomplet : la fin du geste n'est pas prouvée ; des actions ont pu être faites, vérifier l'état avant tout rejeu" "$tmp/ecran-$n"; verifie "$lib : la perte du journal est dite à l'écran" $?
  ! grep -qF "code 0 (OK)" "$tmp/ecran-$n"; verifie "$lib : pas de « code 0 (OK) » à l'écran" $?
}
perdu "geste, dossier retiré en cours" zsh "$tmp/geste-retire.zsh"
perdu "geste, écriture refusée en cours" zsh "$tmp/geste-plein.zsh"
perdu "piege-fin, dossier retiré en cours" bash "$tmp/fin-retire.sh"
perdu "piege-fin, écriture refusée en cours" bash "$tmp/fin-plein.sh"

# Journal impossible à créer alors que le dossier est normal (date factice : le nom du journal tombe dans un sous-dossier absent) :
# refus au départ, le corps ne part pas sans journal.
mkdir "$tmp/bin-date"
printf '#!/bin/sh\n[ "$1" = "+%%Y%%m%%d-%%H%%M%%S" ] && { echo absent/journal; exit 0; }\nexec /bin/date "$@"\n' > "$tmp/bin-date/date"; chmod +x "$tmp/bin-date/date"
sans_journal() { # libelle shell fichier
  local lib=$1 rc temoin d
  n=$((n+1)); temoin="$tmp/temoin-$n"; d="$tmp/sans-journal-$n"; mkdir "$d"
  PATH="$tmp/bin-date:$PATH" ETAPE_DIR="$d" ETAPE_A_BLANC=0 TEMOIN="$temoin" "$2" "$3" > "$tmp/ecran-$n" 2>&1 < /dev/null; rc=$?
  [ "$rc" -eq 78 ]; verifie "$lib : code 78 exactement (obtenu $rc)" $?
  [ ! -e "$temoin" ]; verifie "$lib : le corps n'est pas lancé" $?
  grep -qxF "pas encore prêt : dossier des étapes absent ou non inscriptible : $d" "$tmp/ecran-$n"; verifie "$lib : le refus est dit à l'écran" $?
}
sans_journal "geste, journal impossible à créer" zsh "$tmp/geste.zsh"
sans_journal "piege-fin, journal impossible à créer" bash "$tmp/fin.sh"

# Sans FIFO (faux mkfifo en échec), le bloc écrit au journal directement : même refus si le journal est impossible à créer, et le repli
# reste vert quand le journal s'écrit.
mkdir "$tmp/bin-fifo"
printf '#!/bin/sh\nexit 1\n' > "$tmp/bin-fifo/mkfifo"; chmod +x "$tmp/bin-fifo/mkfifo"
chemin=$PATH
for paire in "geste zsh geste.zsh" "piege-fin bash fin.sh"; do
  set -- $paire
  rm -rf "$tmp/normal"; mkdir -p "$tmp/normal"
  export PATH="$tmp/bin-fifo:$chemin"
  cas "$1, sans FIFO, journal normal" "$2" "$tmp/$3" "$tmp/normal" vert
  sans_journal "$1, sans FIFO, journal impossible à créer" "$2" "$tmp/$3"
  export PATH="$chemin"
done

echo "$ok réussis, $ko échec(s)"
[ "$ko" -eq 0 ]
