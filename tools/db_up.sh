#!/bin/bash
# PMZilla Lab : démarre (ou arrête) la base de données PostgreSQL du conteneur, voir docs/pmzilla/application.md.
#
#     bash tools/db_up.sh          démarre la base (docker compose up -d --wait) et attend qu'elle soit saine
#     bash tools/db_up.sh down     arrête la base ; le volume pgdata est conservé (aucune donnée supprimée)
#
# Mot de passe (E1, option a, R-20261207-139) : il ne sert qu'à la création du volume pgdata, jamais à un redémarrage. Le script lit d'abord l'existence
# du volume (docker volume inspect) :
#   - volume présent : aucune lecture du Trousseau ni du repli, un seul up, monté sur /dev/null (PostgreSQL ne lit rien d'utile, la base existe) ;
#     son contenu n'est jamais lu, hors la recherche de PG_VERSION par le conteneur jetable en lecture seule (ci-dessous) ;
#   - volume absent : mot de passe lu dans le Trousseau macOS (service pmzilla-lab-db), à défaut dans PMZILLA_LAB_DB_PASSWORD (repli, hors Git) ;
#     remis à PostgreSQL par un fichier (POSTGRES_PASSWORD_FILE) en 600 dans un dossier privé en 700 sous ~/.pmzilla-lab/ (partagé avec la VM de Colima ;
#     jamais le dossier temporaire du Mac, qu'elle ne voit pas), premier up avec le fichier, second up sans lui (conteneur recréé sur /dev/null,
#     donc aucun mot de passe dans la configuration ni à un redémarrage), fichier et dossier supprimés par le trap, même en échec.
# Seul le chemin passe à docker compose (PMZILLA_LAB_DB_PW_FILE), jamais le mot de passe.
# Volume présent mais jamais initialisé (créé à vide, sans PG_VERSION) : détecté par un conteneur jetable (docker run --rm) de la même image que le compose,
# volume monté en lecture seule ; code 4, sans Trousseau ni up (R-20261207-140), seulement si ce conteneur sort exactement 1 ; tout autre code de docker run
# (image absente, démon, entrypoint) : code 1, « Vérification du volume impossible », sans consigne de suppression, sans Trousseau ni up. Réparation à la main : supprimer le volume vide puis relancer.
# Création : après le premier up, le script attend dans les journaux « init process complete » puis un « ready to accept connections » postérieur
# (le « ready » du serveur temporaire ne compte pas), avant le second up ; délai maximum PMZILLA_LAB_DB_INIT_DELAI (secondes, 180 par défaut),
# pause PMZILLA_LAB_DB_INIT_PAUSE (secondes, 2 par défaut) ; délai dépassé ou second up en échec : arrêt en erreur (code 1) avec le message de relance.
# Ce script ne supprime jamais de données : ni `down -v`, ni `colima delete`.
# Codes de sortie : 0 base prête ; 1 Docker ou Colima absent ou muet, échec de docker compose, vérification du volume impossible ou initialisation non terminée dans le délai ; 2 option inconnue ;
# 3 mot de passe introuvable (ni entrée du Trousseau ni variable de repli) : le script d'installation lit ce code, jamais le message ;
# 4 volume pgdata présent mais sans PG_VERSION constaté par le conteneur jetable (sortie 1) : le script d'installation lit ce code, jamais le message.
set -euo pipefail

RACINE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RACINE"
SERVICE_TROUSSEAU="pmzilla-lab-db"
ACTION="${1:-up}"
# Le repli hors Trousseau est gardé dans une variable locale et retiré de l'environnement dès l'entrée : aucun appel (docker, security) ne le voit.
repli_mdp="${PMZILLA_LAB_DB_PASSWORD:-}"
unset PMZILLA_LAB_DB_PASSWORD

case "$ACTION" in
  up|down) ;;
  *) echo "Usage : bash tools/db_up.sh [down]"; exit 2 ;;
esac

command -v docker >/dev/null 2>&1 || { echo "Docker est introuvable. Installer : brew install colima docker docker-compose"; exit 1; }
if command -v colima >/dev/null 2>&1; then
  colima status >/dev/null 2>&1 || { echo "Colima ne tourne pas. Le démarrer : colima start --cpu 8 --memory 16 (ou brew services start colima)"; exit 1; }
fi
docker info >/dev/null 2>&1 || { echo "Docker ne répond pas. Vérifier Colima : colima status (puis colima start --cpu 8 --memory 16)"; exit 1; }

if [ "$ACTION" = "down" ]; then
  # Le mot de passe n'est pas nécessaire pour arrêter (docker-compose.yml ne l'exige pas à l'interpolation).
  docker compose down
  echo "Base arrêtée. Le volume pgdata est conservé (relancer : bash tools/db_up.sh)."
  exit 0
fi

# Volume déjà créé : aucun mot de passe (docker lit /dev/null à la place du fichier), un seul up, le Trousseau n'est pas lu.
if docker volume inspect pmzilla-lab_pgdata >/dev/null 2>&1; then
  image="$(grep -E '^[[:space:]]+image:' docker-compose.yml | head -1 | sed -E 's/^[[:space:]]+image:[[:space:]]*//; s/["'"'"']//g')"
  # Le conteneur jetable sort 0 (PG_VERSION présent) ou 1 (absent) ; tout autre code vient de docker (image absente, démon, entrypoint) : rien n'est conclu sur le volume.
  rc_pgversion=0
  docker run --rm -v pmzilla-lab_pgdata:/v:ro --entrypoint sh "$image" -c 'for f in /v/*/PG_VERSION /v/*/*/PG_VERSION; do [ -f "$f" ] && exit 0; done; exit 1' >/dev/null 2>&1 || rc_pgversion=$?
  if [ "$rc_pgversion" -ne 0 ] && [ "$rc_pgversion" -ne 1 ]; then
    echo "Vérification du volume impossible (docker run en échec, code $rc_pgversion) : aucune action sur le volume. Corriger Docker (docker info, image disponible), puis relancer : bash tools/db_up.sh"
    exit 1
  fi
  if [ "$rc_pgversion" -eq 1 ]; then
    cat <<MSG
Le volume pmzilla-lab_pgdata existe mais ne contient aucune base initialisée (PG_VERSION absent : volume créé à vide).
Le supprimer à la main (docker volume rm pmzilla-lab_pgdata, après avoir vérifié qu'il est vide), puis relancer : bash tools/db_up.sh
MSG
    exit 4
  fi
  docker compose up -d --wait
  echo "Base prête : 127.0.0.1:${PMZILLA_LAB_DB_PORT:-5432}, base pmzilla (docker compose ps pour l'état)."
  exit 0
fi

mdp=""
if command -v security >/dev/null 2>&1; then
  mdp="$(security find-generic-password -s "$SERVICE_TROUSSEAU" -w 2>/dev/null || true)"
fi
if [ -z "$mdp" ] && [ -n "$repli_mdp" ]; then
  mdp="$repli_mdp"
fi
if [ -z "$mdp" ]; then
  cat <<MSG
Mot de passe de la base introuvable : aucune entrée « $SERVICE_TROUSSEAU » dans le Trousseau macOS.
Créer l'entrée une fois, dans un Terminal ordinaire (le mot de passe est saisi à l'invite, jamais en argument) :

    security add-generic-password -s $SERVICE_TROUSSEAU -a "\$USER" -w

Puis relancer : bash tools/db_up.sh
(Repli hors Trousseau : définir PMZILLA_LAB_DB_PASSWORD dans l'environnement, sans l'écrire dans un fichier suivi par Git.)
MSG
  exit 3
fi

# Fichier du mot de passe : dossier privé (700) sous ~/.pmzilla-lab (vu par la VM de Colima), fichier en 600, supprimés par le trap quelle que soit l'issue.
umask 077
mkdir -p "$HOME/.pmzilla-lab"
dossier_mdp="$(mktemp -d "$HOME/.pmzilla-lab/mdp-db.XXXXXX")"
chmod 700 "$dossier_mdp"
trap 'rm -f "$dossier_mdp/mdp"; rmdir "$dossier_mdp" 2>/dev/null || true' EXIT
printf '%s' "$mdp" > "$dossier_mdp/mdp"
chmod 600 "$dossier_mdp/mdp"
mdp=""; repli_mdp=""
# Premier up : PostgreSQL initialise le volume avec le fichier. Le fichier est supprimé aussitôt après.
PMZILLA_LAB_DB_PW_FILE="$dossier_mdp/mdp" docker compose up -d --wait
rm -f "$dossier_mdp/mdp"
# Second up sans la variable : le conteneur est recréé sur /dev/null, la configuration ne garde aucun chemin de secret et un redémarrage ne cherche aucun fichier.
# E1b : attendre la fin réelle de l'initialisation (« init process complete » puis « ready to accept connections » postérieur) avant le second up.
delai="${PMZILLA_LAB_DB_INIT_DELAI:-180}"; pause="${PMZILLA_LAB_DB_INIT_PAUSE:-2}"
debut=$SECONDS
until docker compose logs --no-color 2>/dev/null | awk '/init process complete/ {vu=1; next} vu && /ready to accept connections/ {ok=1} END {exit !ok}'; do
  if [ $((SECONDS - debut)) -ge "$delai" ]; then
    cat <<MSG
L'initialisation de la base n'est pas terminée après ${delai} s (journaux : docker compose logs).
Attendre la fin de l'initialisation (docker compose logs), puis relancer : bash tools/db_up.sh
MSG
    exit 1
  fi
  sleep "$pause"
done
if ! docker compose up -d --wait; then
  echo "Le second docker compose up a échoué : le volume est déjà initialisé. Corriger la cause (docker compose logs), puis relancer : bash tools/db_up.sh"
  exit 1
fi
echo "Base prête : 127.0.0.1:${PMZILLA_LAB_DB_PORT:-5432}, base pmzilla (docker compose ps pour l'état)."
