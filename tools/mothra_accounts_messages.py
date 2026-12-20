"""PMZilla Lab : phrases de tools/mothra_accounts.py par langue (comptes locaux de Mothra, tranche 1, tâche 10.3, décisions L9 et K3).

Les textes sont ceux du tableau « Codes and messages » de la conception, mot pour mot : le français est la langue de référence (les phrases que
les tests de l'outil et `docs/pmzilla/installation.md` citent), l'anglais est imprimé avec `--language en`. L'option change les phrases
seulement, jamais un code de sortie ni ce qui est écrit. Aucune phrase ne porte l'identifiant, un nom, une liste ni un secret.
"""

CATALOGS = {
    "fr": {
        "bootstrapped": "mothra_accounts : administrateur amorcé",
        "reminder": "régler MOTHRA_ADMIN_USER au lancement de Mothra",
        "database_unavailable": "mothra_accounts : base indisponible",
        "identifier_refused": "mothra_accounts : identifiant refusé",
        "administrator_exists": "mothra_accounts : un administrateur existe déjà",
        "session_without_throwaway_database": "mothra_accounts : session sans base jetable",
        "role_refused_in_hydra": "mothra_accounts : Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction.",
    },
    "en": {
        "bootstrapped": "mothra_accounts: administrator bootstrapped",
        "reminder": "set MOTHRA_ADMIN_USER when launching Mothra",
        "database_unavailable": "mothra_accounts: database unavailable",
        "identifier_refused": "mothra_accounts: identifier refused",
        "administrator_exists": "mothra_accounts: an administrator already exists",
        "session_without_throwaway_database": "mothra_accounts: session without throwaway database",
        "role_refused_in_hydra": "mothra_accounts: The Management role cannot be granted yet: it will come with the management screens.",
    },
}
