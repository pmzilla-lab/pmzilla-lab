"""
Lecture statique des deux migrations de la correction de D2 et de la portée de la garde (change masking-sums, groupe 25, tâche 25.4 ; conception D19 :
« SQL: one function, one copy in the quality schema », « Who executes the two functions », « Reserved name », « Marker », « Refusals kept », condition 1 (b)).

    bash tests/run_all.sh flow_views

N'importe aucun module de base : lit seulement le texte de db/migrations/*masquage_d2_a1n*.sql (la migration du schéma flow de la tâche 27.1 et celle du schéma
quality de la tâche 27.2) et de tools/flow_views.py. Les tests avec base (cas de 25.1 contre les vues, contraintes, droits sous SET ROLE, parité exhaustive) sont
dans tests/db/test_masquage_d2_a1n_vues.py, lancé par le dbtest de l'auteur. Rouge tant que les deux migrations n'existent pas (tâches 27.1 et 27.2).

Remplace : rien. Retrait : la garde et son empreinte tombent avec la dernière vue levée (D19, condition 1 (b)) ; le reste est permanent tant que la fonction existe.
"""
import hashlib
import re
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

DOSSIER = RACINE / "db" / "migrations"
MOTIF = "masquage_d2_a1n"
LECTEURS_FLOW = {"pmzilla_flow_views"}
LECTEURS_QUALITE = {"pmzilla_quality", "pmzilla_quality_ro", "pmzilla_quality_views"}
# v_teams n'appelle pas flow.d2_a1n : elle ne porte que A1e, une arithmétique sur le compte (D19, « SQL » : la fonction remplace les CTE paliers et arret de la vue des identifiants) ;
# elle reste gardée par le lecteur (VUES_GARDE_D2). Précision de forme du test de la tâche 25.4, signalée à l'auteur (rapport de la tâche 27.1).
VUES_DE_LA_CORRECTION = {"flow": ("v_team_fix_version_lag", "v_team_jira_ids"),      # les deux vues de comptes du cycle en sont retirées avec la page (R-20261116-09, R-20261205-02)
                         "quality": ("quality_by_team", "quality_by_product")}


def numero(chemin: Path) -> int:
    return int(chemin.name.split("_", 1)[0])


def migrations() -> list[Path]:
    return sorted(DOSSIER.glob("*.sql"), key=numero)


def migration_d2(schema: str) -> Path:
    candidats = [m for m in migrations() if MOTIF in m.name and f"_{schema}_" in m.name]
    assert len(candidats) == 1, f"une migration *_{schema}_*{MOTIF}* est attendue (tâche {'27.1' if schema == 'flow' else '27.2'})"
    return candidats[0]


def brut(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8")


def code(chemin: Path) -> str:
    return re.sub(r"--[^\n]*", "", brut(chemin))


def definition(texte: str, nom: str):
    """(arguments, caractéristiques, étiquette, corps) de `CREATE [OR REPLACE] FUNCTION <nom>(...) ... AS $x$ corps $x$`, ou None."""
    trouve = re.search(rf"(?is)CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+{re.escape(nom)}\s*\((.*?)\)\s*(.*?)\bAS\s+(\$\w*\$)(.*?)\3", texte)
    return None if trouve is None else (trouve.group(1), trouve.group(2), trouve.group(3), trouve.group(4))


def corps(schema: str) -> str:
    d = definition(code(migration_d2(schema)), f"{schema}.d2_a1n")
    assert d is not None, f"{schema}.d2_a1n est définie dans la migration {schema}"
    return d[3]


def normaliser(texte: str, schema: str) -> str:
    return re.sub(r"\s+", "", texte.replace(f"{schema}.", ""))


def lectures_de_table(texte: str) -> list[str]:
    """Vraies lectures de table : `FROM` ou `JOIN` suivi d'un nom qui n'est pas un appel de fonction."""
    texte = re.sub(r"(?i)\bIS\s+(?:NOT\s+)?DISTINCT\s+FROM\b", "", texte)
    identifiant = r'(?:"[^"]+"|[A-Za-z_][\w$]*)'
    return re.findall(rf"(?i)\b(?:FROM|JOIN)\s+({identifiant}(?:\.{identifiant})?)(?!\s*\()(?=\s|$|;|\))", texte)


def accords(texte: str, verbe: str, objet: str) -> list[set]:
    """Destinataires de chaque `GRANT <verbe> ON <objet> TO a, b ;` ou, pour REVOKE, `FROM a, b ;`."""
    mot = "TO" if verbe == "GRANT" else "FROM"
    sorties = []
    for m in re.finditer(rf"(?is)\b{verbe}\s+(?:ALL|EXECUTE|SELECT)\b[^;]*?\bON\s+(?:FUNCTION\s+)?{objet}[^;]*?\b{mot}\s+([^;]*);", texte):
        sorties.append({x.strip() for x in m.group(1).split(",")})
    return sorties


class UneFonctionPureParSchema(unittest.TestCase):
    """`flow.d2_a1n` et `quality.d2_a1n` : plpgsql pur, IMMUTABLE PARALLEL SAFE, chemin de recherche fixé, aucune lecture de table, une boucle bornée."""

    def verifier(self, schema):
        d = definition(code(migration_d2(schema)), f"{schema}.d2_a1n")
        self.assertIsNotNone(d, schema)
        caracteristiques = re.sub(r"\s+", " ", d[1]).upper()
        self.assertIn("LANGUAGE PLPGSQL", caracteristiques)
        self.assertIn("IMMUTABLE", caracteristiques)
        self.assertIn("PARALLEL SAFE", caracteristiques)
        self.assertRegex(re.sub(r"\s+", " ", d[1]), r"(?i)SET search_path = pg_catalog, pg_temp")
        self.assertNotIn("SECURITY DEFINER", caracteristiques)
        self.assertEqual(lectures_de_table(d[3]), [], f"{schema}.d2_a1n ne lit aucune table")
        self.assertNotRegex(d[3], r"(?i)\bWHILE\b")
        boucles = re.findall(r"(?is)\bFOR\b[^;]*?\bLOOP\b", d[3])
        self.assertGreaterEqual(len(boucles), 1, "une boucle bornée par le nombre de termes")
        for boucle in boucles:
            self.assertRegex(boucle, r"(?is)\bFOR\s+\w+\s+IN\s+(?:REVERSE\s+)?\d+\s*\.\.", "boucle FOR sur un intervalle borné")
        nus = len(re.findall(r"(?i)(?<!END\s)\bLOOP\b", d[3])) - len(boucles)
        self.assertEqual(nus, 0, "aucune boucle sans borne")

    def test_flow(self):
        self.verifier("flow")

    def test_quality(self):
        self.verifier("quality")

    def test_les_deux_corps_sont_egaux_une_fois_le_nom_du_schema_et_les_blancs_normalises(self):
        """Parité statique de la copie avec sa source (D19, « A parity test holds the copy to its source »)."""
        flow, quality = definition(code(migration_d2("flow")), "flow.d2_a1n"), definition(code(migration_d2("quality")), "quality.d2_a1n")
        self.assertEqual(normaliser(flow[3], "flow"), normaliser(quality[3], "quality"))
        self.assertEqual(normaliser(flow[0], "flow"), normaliser(quality[0], "quality"), "mêmes arguments")

    def test_une_ligne_remplace_retrait_au_dessus_de_la_copie(self):
        texte = brut(migration_d2("quality"))
        creation = re.search(r"(?i)CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+quality\.d2_a1n", texte)
        self.assertIsNotNone(creation)
        commentaires = "\n".join(l for l in texte[:creation.start()].splitlines()[-15:] if l.lstrip().startswith("--"))
        self.assertRegex(commentaires, r"Replaces\s*:")
        self.assertRegex(commentaires, r"Removal\s*:")


class DroitsDesDeuxFonctions(unittest.TestCase):
    """EXECUTE retiré à PUBLIC et donné exactement aux lecteurs actuels des vues qui appellent la fonction (D19, « Who executes the two functions »)."""

    def verifier(self, schema, lecteurs):
        texte = code(migration_d2(schema))
        objet = rf"{schema}\.d2_a1n\s*\([^)]*\)"
        retraits = accords(texte, "REVOKE", objet)
        self.assertTrue(any("PUBLIC" in r for r in retraits), f"{schema}.d2_a1n : EXECUTE retiré à PUBLIC")
        donnes = set()
        for a in accords(texte, "GRANT", objet):
            donnes |= a
        self.assertEqual(donnes, lecteurs, f"{schema}.d2_a1n : EXECUTE exactement aux lecteurs des vues qui l'appellent")

    def test_flow(self):
        self.verifier("flow", LECTEURS_FLOW)

    def test_quality(self):
        self.verifier("quality", LECTEURS_QUALITE)

    def test_aucun_droit_entre_flow_et_quality(self):
        flow, quality = code(migration_d2("flow")), code(migration_d2("quality"))
        for m in re.finditer(r"(?is)\bGRANT\b[^;]*;", flow):
            self.assertNotRegex(m.group(0), r"(?i)\bquality\b|pmzilla_quality", m.group(0))
        for m in re.finditer(r"(?is)\bGRANT\b[^;]*;", quality):
            self.assertNotRegex(m.group(0), r"(?i)\bflow\b|pmzilla_flow|pmzilla_mothra", m.group(0))
        self.assertNotRegex(flow, r"(?i)GRANT\s+USAGE\s+ON\s+SCHEMA")
        self.assertNotRegex(quality, r"(?i)GRANT\s+USAGE\s+ON\s+SCHEMA")

    def test_les_droits_select_des_vues_recreees_ne_changent_pas(self):
        flow, quality = code(migration_d2("flow")), code(migration_d2("quality"))
        for m in re.finditer(r"(?is)\bGRANT\s+SELECT\b[^;]*?\bTO\s+([^;]*);", flow):
            self.assertLessEqual({x.strip() for x in m.group(1).split(",")}, LECTEURS_FLOW, "vues du schéma flow : le rôle des vues seul")
        for m in re.finditer(r"(?is)\bGRANT\s+SELECT\b[^;]*?\bTO\s+([^;]*);", quality):
            self.assertLessEqual({x.strip() for x in m.group(1).split(",")}, LECTEURS_QUALITE | {"pmzilla_quality"}, "vues de qualité : les trois rôles")
        for vue in VUES_DE_LA_CORRECTION["flow"] + VUES_DE_LA_CORRECTION["quality"]:
            texte = flow if vue in VUES_DE_LA_CORRECTION["flow"] else quality
            if re.search(rf"(?i)DROP\s+VIEW\s+(?:IF\s+EXISTS\s+)?\w+\.{vue}\b", texte):
                self.assertRegex(texte, rf"(?is)GRANT\s+SELECT\s+ON[^;]*\b{vue}\b[^;]*TO", f"{vue} supprimée puis recréée : ses droits SELECT sont redonnés")

    def test_flow_retard_d2_n_est_pas_modifiee(self):
        for schema in ("flow", "quality"):
            texte = code(migration_d2(schema))
            self.assertNotRegex(texte, r"(?i)(?:CREATE(?:\s+OR\s+REPLACE)?|DROP|ALTER)\s+FUNCTION\s+(?:IF\s+EXISTS\s+)?flow\.retard_d2\b")
            self.assertNotRegex(texte, r"(?i)(?:GRANT|REVOKE)\b[^;]*\bflow\.retard_d2\b")


class ContraintesDuNomReserve(unittest.TestCase):
    """R-20261122-16 : le nom '(produit)' est interdit par un CHECK sur la colonne team de flow.version_photo_rows et sur la colonne name de flow.teams."""

    def test_check_sur_les_lignes_de_la_photo(self):
        self.assertRegex(code(migration_d2("flow")), r"(?is)ALTER\s+TABLE\s+flow\.version_photo_rows\s+ADD\s+CONSTRAINT\s+\w+\s+CHECK\s*\([^;]*\bteam\b[^;]*'\(produit\)'[^;]*\)\s*;")

    def test_check_sur_les_noms_d_equipe_des_vues_du_retard(self):
        self.assertRegex(code(migration_d2("flow")), r"(?is)ALTER\s+TABLE\s+flow\.teams\s+ADD\s+CONSTRAINT\s+\w+\s+CHECK\s*\([^;]*\bname\b[^;]*'\(produit\)'[^;]*\)\s*;")


class MarqueurDeLaCorrection(unittest.TestCase):
    def test_le_marqueur_vaut_trois_dans_la_migration_flow(self):
        self.assertRegex(code(migration_d2("flow")),
                         r"(?is)CREATE\s+OR\s+REPLACE\s+FUNCTION\s+flow\.masking_version\(\)\s+RETURNS\s+integer\s+LANGUAGE\s+sql\s+IMMUTABLE\s+PARALLEL\s+SAFE\s+AS\s+\$\$\s*SELECT\s+3\s*\$\$;")

    def test_la_version_attendue_par_adopt_n_est_quatre(self):
        """D19, « Marker » : VERSION_MASQUAGE_ATTENDUE devient 4 dans la même branche : adopt-n refuse le marqueur 3 jusqu'à 7.0b (rend 4)."""
        source = (RACINE / "tools" / "version_photo.py").read_text(encoding="utf-8")
        self.assertEqual(int(re.search(r"(?m)^VERSION_MASQUAGE_ATTENDUE\s*=\s*(\d+)", source).group(1)), 4)


# ---------------------------------------------------------------------------------------------------------------------------------------
# Portée de la garde : dernière définition de chaque vue de la liste fermée, empreintes du lecteur
# ---------------------------------------------------------------------------------------------------------------------------------------

def derniere_definition_de_vue(schema: str, vue: str):
    """(migration, texte de la définition) de la migration de plus haut numéro qui crée ou remplace `<schema>.<vue>`."""
    derniere = None
    for m in migrations():
        trouve = re.search(rf"(?is)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+{schema}\.{vue}\s+(?:\([^)]*\)\s+)?AS(.*?);\s*(?:\n|$)", code(m))
        if trouve:
            derniere = (m, trouve.group(1))
    return derniere


def derniere_definition_de_fonction(nom: str):
    derniere = None
    for m in migrations():
        d = definition(code(m), nom)
        if d is not None:
            derniere = (m, d)
    return derniere


def atteint_d2(texte: str, schema: str, vus=frozenset()) -> bool:
    """Le texte appelle `<schema>.d2_a1n(`, directement ou par une fonction du schéma dont la dernière définition l'appelle (récursivement)."""
    if re.search(rf"(?i)\b{schema}\.d2_a1n\s*\(", texte):
        return True
    for nom in set(re.findall(rf"(?i)\b({schema}\.\w+)\s*\(", texte)) - set(vus):
        derniere = derniere_definition_de_fonction(nom)
        if derniere is not None and atteint_d2(derniere[1][3], schema, vus | {nom}):
            return True
    return False


class PorteeDeLaGarde(unittest.TestCase):
    """Conception D19, condition 1 (b), « Static test » : ce que la lecture du catalogue ne voit pas."""

    def test_la_derniere_definition_de_chaque_vue_de_la_liste_atteint_d2_a1n_de_son_schema(self):
        for schema, vues in VUES_DE_LA_CORRECTION.items():
            for vue in vues:
                derniere = derniere_definition_de_vue(schema, vue)
                self.assertIsNotNone(derniere, f"{schema}.{vue} : définition introuvable")
                self.assertTrue(atteint_d2(derniere[1], schema),
                                f"{schema}.{vue} : la dernière définition ({derniere[0].name}) n'atteint pas {schema}.d2_a1n ; une migration ultérieure qui la recrée sur un ancien modèle ouvre la vue")

    def test_une_redefinition_ulterieure_de_flow_d2_a1n_releve_le_marqueur(self):
        numero_correction = numero(migration_d2("flow"))
        valeurs: list = []
        for m in migrations():
            d = definition(code(m), "flow.masking_version")
            valeur = None
            if d is not None:
                trouve = re.search(r"(?is)SELECT\s+(\d+)", d[3])
                valeur = int(trouve.group(1)) if trouve else None
            plus_haute_avant = max([v for _, v in valeurs] or [0])
            if numero(m) > numero_correction and definition(code(m), "flow.d2_a1n") is not None:
                self.assertIsNotNone(valeur, f"{m.name} redéfinit flow.d2_a1n sans redéfinir flow.masking_version()")
                self.assertGreater(valeur, plus_haute_avant, f"{m.name} : le marqueur doit dépasser {plus_haute_avant}")
            if valeur is not None:
                valeurs.append((numero(m), valeur))

    def test_les_empreintes_du_lecteur_sont_le_md5_des_derniers_corps(self):
        for schema in ("flow", "quality"):
            derniere = derniere_definition_de_fonction(f"{schema}.d2_a1n")
            self.assertIsNotNone(derniere, schema)
            attendue = hashlib.md5(derniere[1][3].encode("utf-8")).hexdigest()     # prosrc : le texte entre les guillemets dollar, tel quel
            self.assertEqual(fv.EMPREINTES_D2_A1N[schema], attendue, f"empreinte du schéma {schema} (corps de {derniere[0].name})")

    def test_la_copie_de_qualite_suit_le_dernier_corps_de_flow(self):
        flow = derniere_definition_de_fonction("flow.d2_a1n")
        quality = derniere_definition_de_fonction("quality.d2_a1n")
        self.assertIsNotNone(flow, "flow.d2_a1n est définie")
        self.assertIsNotNone(quality, "quality.d2_a1n est définie")
        self.assertEqual(normaliser(flow[1][3], "flow"), normaliser(quality[1][3], "quality"))


if __name__ == "__main__":
    unittest.main()
