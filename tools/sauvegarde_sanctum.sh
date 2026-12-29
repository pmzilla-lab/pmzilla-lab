#!/bin/bash
# PMZilla Lab : sauvegarde du sanctum des postures (_bmad/memory/), qui n'est plus dans Git.
#
#     bash tools/sauvegarde_sanctum.sh
#
# Copie le sanctum du dépôt de développement (_bmad/memory/, trouvé par tools/lab_paths.sh, quel que soit le dossier de code) dans
# ~/.pmzilla-lab/sauvegardes/bmad-memory-AAAA-MM-JJ (dossier daté). Lancé aussi par le passage planifié de tools/db_backup.sh.
# Jamais d'écrasement : si le dossier du jour existe, le script le dit et se termine en succès. La copie se fait sous un nom temporaire
# (.partiel-bmad-memory-<date>.<pid>), vérifiée par le nombre de fichiers, puis renommée. Garde ensuite les 14 sauvegardes les plus
# récentes, comme la base, et supprime les plus anciennes en affichant ce qu'il supprime ; la sauvegarde du 2026-10-07 n'est jamais supprimée.
# Il n'affiche que des chemins et des nombres de fichiers, jamais le contenu du sanctum.
#
# Codes : 0 sauvegarde faite (ou déjà présente), 2 argument, sanctum ou copie invalide, 78 dossiers du lab introuvables.
#
# Variables (pour les tests) : SANCTUM_SOURCE (défaut : _bmad/memory du dépôt de développement), SANCTUM_SAUVEGARDES (défaut : le dossier
# des sauvegardes de tools/lab_paths.sh), SANCTUM_DATE (défaut : date du jour, AAAA-MM-JJ ; AAAA-MM-JJ-étiquette en minuscules et chiffres
# pour une deuxième sauvegarde le même jour, jamais supprimée par la rotation), SANCTUM_GARDER (défaut : 14, entier au moins égal à 1).
set -u
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
. "$RACINE/tools/lab_paths.sh"
lab_paths_init || exit $?
SOURCE="${SANCTUM_SOURCE:-$LAB_CONTENT_ROOT/_bmad/memory}"
DEST="${SANCTUM_SAUVEGARDES:-$LAB_BACKUPS_FOLDER}"
DATE="${SANCTUM_DATE:-$(date +%Y-%m-%d)}"
GARDER="${SANCTUM_GARDER:-14}"
PROTEGEE="bmad-memory-2026-10-07"

compter() { find "$1" -type f 2>/dev/null | wc -l | tr -d ' '; }   # erreurs tues : elles nommeraient des fichiers du sanctum

if ! printf '%s' "$DATE" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}(-[a-z0-9]+)?$'; then
  echo "Date invalide : $DATE (attendu AAAA-MM-JJ, ou AAAA-MM-JJ-étiquette pour une deuxième sauvegarde le même jour)"; exit 2
fi
if ! printf '%s' "$GARDER" | grep -Eq '^[1-9][0-9]*$'; then
  echo "SANCTUM_GARDER invalide : $GARDER (entier au moins égal à 1)"; exit 2
fi
if [ ! -d "$SOURCE" ] || [ "$(compter "$SOURCE")" -eq 0 ]; then
  echo "Sanctum introuvable ou vide : $SOURCE"; exit 2
fi
CIBLE="$DEST/bmad-memory-$DATE"
deja_presente() {
  echo "La sauvegarde du jour existe déjà : $CIBLE (rien n'a été copié ni supprimé)"; exit 0
}
[ ! -e "$CIBLE" ] || deja_presente

mkdir -p "$DEST" || { echo "Impossible de créer $DEST"; exit 2; }
# Dossiers temporaires d'un passage interrompu (processus disparu) : retirés avant une nouvelle copie.
for reste in "$DEST"/.partiel-bmad-memory-*; do
  [ -d "$reste" ] || continue
  pid="${reste##*.}"
  kill -0 "$pid" 2>/dev/null || rm -rf "$reste"
done
PARTIEL="$DEST/.partiel-bmad-memory-$DATE.$$"
abandonner() { rm -rf "$PARTIEL"; echo "$1"; exit 2; }
cp -R "$SOURCE" "$PARTIEL" 2>/dev/null || abandonner "Copie échouée vers $CIBLE"
ATTENDUS=$(compter "$SOURCE"); COPIES=$(compter "$PARTIEL")
[ "$ATTENDUS" -eq "$COPIES" ] || abandonner "Copie incomplète : $COPIES fichiers sur $ATTENDUS (aucune rotation faite)"
# Le nom daté doit être encore libre : mv sur un dossier existant y imbriquerait la copie.
[ ! -e "$CIBLE" ] || { rm -rf "$PARTIEL"; deja_presente; }
mv "$PARTIEL" "$CIBLE" || abandonner "Copie échouée vers $CIBLE"
echo "Sauvegarde créée : $CIBLE ($COPIES fichiers)"

# Rotation : on garde les $GARDER plus récentes (par date dans le nom) ; la sauvegarde protégée n'est jamais supprimée.
n=0
for dossier in $(ls -1 "$DEST" | grep -E '^bmad-memory-[0-9]{4}-[0-9]{2}-[0-9]{2}$' | sort -r); do
  n=$((n + 1))
  [ "$n" -le "$GARDER" ] && continue
  if [ "$dossier" = "$PROTEGEE" ]; then
    echo "Conservée (protégée) : $DEST/$dossier ($(compter "$DEST/$dossier") fichiers)"; continue
  fi
  echo "Supprimée : $DEST/$dossier ($(compter "$DEST/$dossier") fichiers)"
  rm -rf "${DEST:?}/$dossier"
done
echo "Sauvegardes présentes : $(ls -1 "$DEST" | grep -Ec '^bmad-memory-[0-9]{4}-[0-9]{2}-[0-9]{2}$')"
