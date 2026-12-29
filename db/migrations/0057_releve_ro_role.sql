-- Schéma touché : droits seulement (rôle du cluster pmzilla_releve_ro ; aucune table, aucune vue, aucune fonction créée ni modifiée). Change guard-delegation-colima-pinned-shape,
-- tâche 2.6, design D6 (H-3, H-10, H-20) : le rôle de lecture du relevé de forme (tools/releve_forme.py, lancé par `gestes.sh releve-forme <nom>`).
--
-- Numéro : 0057, après 0056 (la migration de la ligne 10, pas encore sur main au moment de l'écriture) ; `db.lister_migrations` refuse un trou dans la suite : le dossier ne se lit
-- qu'une fois 0056 fusionnée. Écrite dans la branche, JAMAIS appliquée par une session : l'auteur l'applique avec 0055 et 0056 (geste groupé, pièce 0 : son mot de passe).
--
-- Rôle : NOLOGIN ici (aucun mot de passe dans une migration, jamais) ; l'auteur le pose avec le geste groupé (Trousseau, service pmzilla-lab-db-pmzilla_releve_ro), ce qui l'autorise à
-- se connecter. Aucun superutilisateur, aucune création de base ou de rôle, aucune réplication ; aucun droit d'écriture (ni INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES ou TRIGGER),
-- aucun droit sur une séquence, aucun droit de création dans un schéma, aucun droit sur le schéma quality ni sur les listes de projets interdits (flow.forbidden_projects,
-- quality.forbidden_projects : le relevé reçoit les projets interdits des réglages de flux, jamais de la base).
--
-- Droits : SELECT sur les relations de la liste tools/releves_forme.txt, et sur elles seules. La liste est vide à l'écriture de cette migration : aucun relevé n'est encore nommé, donc
-- aucune table de flow n'est accordée (H-15 : le seul SELECT d'ici est public.schema_migrations, numéros, noms et empreintes des migrations, sans donnée ni clé de ticket ; il donne au
-- rôle une relation lisible pour sa connexion d'essai). Chaque relevé ajouté à la liste apporte sa propre migration de droits : SELECT sur ses tables et vues, jamais plus ; une relation
-- qui porte une colonne de projet ou de clé de ticket n'est accordée que par une vue qui lit la table privée des lignes d'un projet interdit (flow.forbidden_projects, comme les vues de 0055),
-- jamais la table brute.
--
-- Remplace : rien (rôle neuf). Retrait : avec le relevé de forme (tools/releve_forme.py). Retour arrière : annuler le commit de cette migration laisse le rôle créé et NOLOGIN tant que le
-- geste groupé n'a pas posé son mot de passe : il ne peut alors se connecter à rien.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro') THEN
        CREATE ROLE pmzilla_releve_ro NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO pmzilla_releve_ro', current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO pmzilla_releve_ro;
GRANT SELECT ON public.schema_migrations TO pmzilla_releve_ro;
