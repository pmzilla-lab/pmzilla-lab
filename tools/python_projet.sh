#!/bin/sh
# Résolveur de l'interpréteur du projet (change guard-single-python, décision R-20261206-16, design D1).
# Affiche une ligne, le chemin absolu résolu de l'interpréteur du projet, et sort 0 ; sinon n'affiche rien sur la sortie standard et sort 1.
# Lancé par les crochets Git et par les gardes de session : chacun lance ensuite cet interpréteur avec -I (-IS pour les crochets Python).
# Il ne lit aucune variable de l'appelant pour choisir ses emplacements, ses utilitaires ou ses racines refusées : tout est dans les lignes littérales ci-dessous,
# et chaque utilitaire externe est appelé par son chemin absolu, jamais par le PATH. Mac : uv, trouvé aux seuls quatre emplacements connus, lancé depuis la racine
# du dépôt qui porte ce fichier. Linux (conteneur de la CI locale) : le lien de l'image fixé par ci/Dockerfile ; uv n'est pas demandé.
# Preuve d'identité : l'interpréteur doit annoncer le major.minor de la première ligne de .python-version, sinon refus.
# Remplace : l'interpréteur des CommandLineTools des crochets (R-20261108-10) et l'interpréteur épinglé des crochets de session (R-20261129-39). Retrait : permanent.
# Limite déclarée (T6) : un uv ou un interpréteur substitué aux emplacements connus, que l'utilisateur peut écrire, n'est plus écarté.
# Les racines du compte sont relatives au dossier du lab, calculé plus bas depuis l'emplacement résolu du fichier (parent du plus proche ancêtre nommé workspace, worktrees, run ou copie-epinglee).
# Les lignes ci-dessous sont seules sur leur ligne, au format NOM='valeurs séparées par des espaces' : le banc de tests les réécrit dans une copie privée.
#
#     bash tools/python_projet.sh
#
# Codes de sortie : 0 interpréteur résolu et affiché ; 1 refus, rien sur la sortie standard.
#
UNAME='/usr/bin/uname'
UV_COMPTE='.local/bin/uv .cargo/bin/uv'
UV_SYSTEME='/opt/homebrew/bin/uv /usr/local/bin/uv'
RACINES_COMPTE='workspace worktrees brouillons etapes'
RACINES_SYSTEME='/tmp /private/tmp /private/var/folders'
IMAGE_PYTHON='/usr/local/bin/python3'
set -f
refuser() { exit 1; }

# Racine du dépôt qui porte ce fichier (liens suivis), jamais le dossier courant.
ici=$(/bin/realpath "$0" 2>/dev/null) || refuser
racine=$(cd "$(/usr/bin/dirname "$ici")/.." 2>/dev/null && /bin/pwd -P) || refuser
[ -n "$racine" ] || refuser

# Dossier du compte, lu dans la base des comptes (jamais dans une variable de l'appelant).
compte=$(/usr/bin/id -un 2>/dev/null) || refuser
case "$compte" in '' | *[!A-Za-z0-9._-]*) refuser ;; esac
eval "maison=~$compte"
case "$maison" in /*) maison=$(/bin/realpath "$maison" 2>/dev/null) || refuser ;; *) refuser ;; esac

# Dossier du lab : parent du plus proche ancêtre de la racine du dépôt (elle comprise) nommé workspace, worktrees, run ou copie-epinglee ; sans tel ancêtre, aucune racine du compte.
lab=''
anc=$racine
while [ "$anc" != / ] && [ -n "$anc" ]; do
  case "${anc##*/}" in workspace | worktrees | run | copie-epinglee) lab=${anc%/*}; break ;; esac
  anc=${anc%/*}
done

systeme=$("$UNAME" 2>/dev/null </dev/null) || refuser

# Un chemin est-il la racine donnée, ou sous elle ? La racine est aussi lue résolue (/tmp est /private/tmp sur le Mac).
sous() {
  case "$1" in "$2" | "$2"/*) return 0 ;; esac
  return 1
}
sous_racine() {
  sous "$1" "$2" && return 0
  resolue=$(/bin/realpath "$2" 2>/dev/null </dev/null) && [ -n "$resolue" ] && sous "$1" "$resolue" && return 0
  return 1
}
refusee() {
  for r in $RACINES_SYSTEME; do sous_racine "$1" "$r" && return 0; done
  if [ -n "$lab" ]; then
    for r in $RACINES_COMPTE; do sous_racine "$1" "$lab/$r" && return 0; done
  fi
  sous_racine "$1" "$racine" && return 0
  return 1
}
# Chemin absolu, résolu (aucun lien ne tient lieu d'interpréteur), fichier régulier exécutable, hors des racines refusées.
valide() {
  case "$1" in /*) ;; *) return 1 ;; esac
  chemin=$(/bin/realpath "$1" 2>/dev/null </dev/null) || return 1
  case "$chemin" in /*) ;; *) return 1 ;; esac
  [ -f "$chemin" ] && [ -x "$chemin" ] || return 1
  refusee "$chemin" && return 1
  return 0
}

case "$systeme" in
  Darwin)
    uv=''
    for rel in $UV_COMPTE; do
      if [ -e "$maison/$rel" ] || [ -L "$maison/$rel" ]; then uv="$maison/$rel"; break; fi
    done
    if [ -z "$uv" ]; then
      for abs in $UV_SYSTEME; do
        if [ -e "$abs" ] || [ -L "$abs" ]; then uv="$abs"; break; fi
      done
    fi
    [ -n "$uv" ] || refuser
    valide "$uv" || refuser
    uv=$chemin
    # uv ne reçoit ni les variables de choix de l'interpréteur ni le dossier personnel de l'appelant : seulement le dossier du compte.
    trouve=$(cd "$racine" && /usr/bin/env -i HOME="$maison" "$uv" python find 2>/dev/null </dev/null) || refuser
    ;;
  Linux)
    trouve=$IMAGE_PYTHON
    ;;
  *) refuser ;;
esac
valide "$trouve" || refuser
interprete=$chemin

# Preuve d'identité : major.minor annoncé égal à celui de la première ligne de .python-version de la racine.
epinglee=''
IFS= read -r epinglee <"$racine/.python-version" || [ -n "$epinglee" ] || refuser
majeur=${epinglee%%.*}
reste=${epinglee#*.}
mineur=${reste%%.*}
[ -n "$majeur" ] && [ -n "$mineur" ] && [ "$reste" != "$epinglee" ] || refuser
annonce=$("$interprete" -I -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null </dev/null) || refuser
[ "$annonce" = "$majeur.$mineur" ] || refuser

printf '%s\n' "$interprete"
exit 0
