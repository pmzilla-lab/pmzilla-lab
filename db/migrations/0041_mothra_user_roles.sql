-- Schéma touché : mothra (une table créée, une colonne retirée de users, une colonne ajoutée à threshold_history, un déclencheur) ; rôle du cluster pmzilla_mothra (droits).
-- #714, tâche 3.1 (décision L2 ; R-20261112-42, R-20261116-23) : les rôles d'un utilisateur de Mothra quittent la colonne users.role (un seul rôle,
-- author ou reviewer) pour une table de rôles cumulables. Les cinq codes sont ceux de la liste fermée du contrat : agile_lead, management,
-- author, reviewer, admin. Un utilisateur sans aucun rôle est un compte valide et suspendu.
--
-- Contenu :
--   mothra.user_roles (user_id, role)  clé primaire sur la paire ; user_id renvoie à mothra.users, la suppression d'un utilisateur emporte ses rôles ;
--                                      role est vérifié contre les cinq codes. Un index unique partiel sur role où role = 'admin' : au plus un
--                                      utilisateur détient admin.
--   Reprise : chaque utilisateur existant reçoit exactement son ancien rôle, une ligne, rien de plus (aucun agile_lead donné par la migration : un
--   élargissement de droits ne se fait jamais par une migration) ; puis la colonne users.role est retirée, pour qu'une seule source de rôles reste.
--   Déclencheur avant suppression sur mothra.users : refuse de supprimer l'utilisateur qui détient admin, avec le message ADMIN_PROTECTED, quel que soit
--   l'appelant (le serveur, l'outil de purge de D26, une instruction manuelle sous le rôle de stockage).
--   mothra.threshold_history gagne set_by_role, non nul, vérifié dans (author, not_recorded) ; les lignes existantes reçoivent not_recorded (le rôle
--   sous lequel elles ont été posées n'a jamais été enregistré et n'est jamais deviné) ; le défaut est ensuite retiré : une insertion sans rôle échoue.
--   Jusqu'à la garde des rôles du serveur (groupe 5 de #714), le stockage écrit not_recorded quand la route ne donne pas de rôle (R-20261116-23, Q1 (a)).
--
-- Droits : pmzilla_mothra reçoit SELECT, INSERT et DELETE sur mothra.user_roles, jamais UPDATE (un changement de rôle est une suppression puis une
-- insertion) ; aucun autre rôle n'y reçoit de droit ; les droits sur les autres tables sont inchangés.
-- Aucun rôle, aucun mot de passe, aucune connexion dans cette migration.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.user_roles (
    user_id     text NOT NULL REFERENCES mothra.users (id) ON DELETE CASCADE,
    role        text NOT NULL CHECK (role IN ('agile_lead', 'management', 'author', 'reviewer', 'admin')),
    PRIMARY KEY (user_id, role)
);

CREATE UNIQUE INDEX user_roles_un_seul_admin ON mothra.user_roles (role) WHERE role = 'admin';

INSERT INTO mothra.user_roles (user_id, role) SELECT id, role FROM mothra.users;

ALTER TABLE mothra.users DROP COLUMN role;

CREATE FUNCTION mothra.refuser_suppression_admin() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM mothra.user_roles WHERE user_id = OLD.id AND role = 'admin') THEN
        RAISE EXCEPTION 'ADMIN_PROTECTED';
    END IF;
    RETURN OLD;
END
$$;

CREATE TRIGGER users_admin_protege BEFORE DELETE ON mothra.users
    FOR EACH ROW EXECUTE FUNCTION mothra.refuser_suppression_admin();

ALTER TABLE mothra.threshold_history ADD COLUMN set_by_role text NOT NULL DEFAULT 'not_recorded' CHECK (set_by_role IN ('author', 'not_recorded'));
ALTER TABLE mothra.threshold_history ALTER COLUMN set_by_role DROP DEFAULT;

RESET ROLE;

GRANT SELECT, INSERT, DELETE ON mothra.user_roles TO pmzilla_mothra;
-- La fonction du déclencheur n'a pas à être appelable : PUBLIC perd EXECUTE (le déclencheur s'exécute sans ce droit) ; aucun rôle ne le reçoit.
REVOKE EXECUTE ON FUNCTION mothra.refuser_suppression_admin() FROM PUBLIC;
