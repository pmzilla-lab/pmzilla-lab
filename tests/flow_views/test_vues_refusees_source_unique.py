"""
Source unique de la liste des vues refusées (tâche 15.4a du refus des vues fermées ; conception V1 et V4 ; R-20261123-29 G1 à G5).

    bash tests/run_all.sh flow_views

La liste vit dans un seul fichier, `contrats/vues-refusees.json`, lu par le lecteur (`tools/flow_views.py`, qui remplit les quatre noms existants depuis lui) et par Mothra.
Ce test garde le côté du lecteur : il ouvre le fichier de `contrats/` à la racine du dépôt, aussi quand il est lancé depuis un autre dossier courant ; les quatre noms égalent le
fichier ; aucune affectation littérale des quatre noms ne reste dans `tools/flow_views.py` ; aucun littéral de tableau de deux vues refusées ou plus sous `mothra/contract/src` et
`mothra/server/src`, sauf le tableau `VUES_PORTEES` de masquage.ts (R-20261126-138). Le côté de Mothra : le chemin par défaut du serveur (`CHEMIN_VUES_REFUSEES_PAR_DEFAUT` de `mothra/server/src/demarrage.ts`) résout vers le même fichier, ce que ce test lit dans le source
du serveur ; le test du chargeur de `mothra/contract/test/vues-refusees.test.ts` tient la constante du contrat, une autre constante.
Sans base ; aucune donnée.

Remplace : les quatre constantes littérales de `tools/flow_views.py`. Retrait : avec le fichier, quand les deux listes sont vides (conception V1).
"""
import ast
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

FICHIER = RACINE / "contrats" / "vues-refusees.json"
QUATRE_NOMS = ("VUES_MASQUAGE_NON_GARANTI", "SIGNATURES_REFUSEES", "EXCLUSIONS_SIGNATURE", "VUES_GARDE_D2")
LITTERAUX = (ast.Tuple, ast.List, ast.Dict, ast.Set, ast.Constant)


def contenu() -> dict:
    return json.loads(FICHIER.read_text(encoding="utf-8"))


class LeLecteurLitLeFichier(unittest.TestCase):
    def test_le_fichier_de_contrats_existe_a_la_racine_du_depot(self):
        self.assertTrue(FICHIER.is_file())

    def test_le_chemin_que_le_lecteur_ouvre_est_le_fichier_de_contrats_a_la_racine(self):
        self.assertEqual(Path(fv.FICHIER_VUES_REFUSEES).resolve(), FICHIER.resolve())

    def test_les_quatre_noms_egalent_le_fichier(self):
        c = contenu()
        self.assertEqual(tuple(fv.VUES_MASQUAGE_NON_GARANTI), tuple(e["view"] for e in c["refused"]))
        self.assertEqual({v: tuple(s) for v, s in fv.SIGNATURES_REFUSEES.items()}, {e["view"]: tuple(e["signature"]) for e in c["refused"]})
        self.assertEqual({v: tuple(s) for v, s in fv.EXCLUSIONS_SIGNATURE.items()},
                         {e["view"]: tuple(e["signatureExclusions"]) for e in c["refused"] if "signatureExclusions" in e})
        self.assertEqual(dict(fv.VUES_GARDE_D2), {g["view"]: g["schema"] for g in c["migrationGuard"]})

    def test_le_meme_fichier_est_ouvert_depuis_un_autre_dossier_courant(self):
        avant = {nom: getattr(fv, nom) for nom in QUATRE_NOMS}
        ancien = os.getcwd()
        with tempfile.TemporaryDirectory() as autre:
            os.chdir(autre)
            try:
                fv.appliquer_liste_refusee()
                apres = {nom: getattr(fv, nom) for nom in QUATRE_NOMS}
            finally:
                os.chdir(ancien)
        self.assertEqual(apres, avant)
        self.assertFalse(fv.LISTE_ILLISIBLE)

    def test_aucune_affectation_litterale_des_quatre_noms_dans_le_lecteur(self):
        arbre = ast.parse((RACINE / "tools" / "flow_views.py").read_text(encoding="utf-8"))
        trouvees = []
        for noeud in arbre.body:
            cibles = noeud.targets if isinstance(noeud, ast.Assign) else [noeud.target] if isinstance(noeud, ast.AnnAssign) else []
            valeur = getattr(noeud, "value", None)
            for cible in cibles:
                if isinstance(cible, ast.Name) and cible.id in QUATRE_NOMS and isinstance(valeur, LITTERAUX):
                    trouvees.append(cible.id)
        self.assertEqual(trouvees, [], "une constante est encore écrite en littéral dans tools/flow_views.py")


class LeServeurNommeLeMemeFichier(unittest.TestCase):
    def test_le_chemin_par_defaut_du_serveur_resout_vers_le_fichier_de_contrats(self):
        source = (RACINE / "mothra" / "server" / "src" / "demarrage.ts").read_text(encoding="utf-8")
        trouves = re.findall(r"CHEMIN_VUES_REFUSEES_PAR_DEFAUT\s*=\s*new URL\(\s*[\"']([^\"']+)[\"']\s*,\s*import\.meta\.url\s*\)", source)
        self.assertEqual(len(trouves), 1, "le chemin par défaut du serveur doit être un littéral relatif à import.meta.url")
        self.assertEqual((RACINE / "mothra" / "server" / "src" / trouves[0]).resolve(), FICHIER.resolve())


class AucuneCopieDansMothra(unittest.TestCase):
    # Seule exception (R-20261126-138, décision de l'auteur, assertion rendue plus permissive sur le modèle de R-20261124-66 Q2) : le tableau VUES_PORTEES de
    # mothra/contract/src/masquage.ts liste les vues dont le masquage est porté (refus par défaut des autres), pas une copie de la liste des refus ; il porte les deux vues
    # refusées de la fuite T3 et de la fuite T13, et seulement elles. Une troisième vue refusée dans ce tableau, ou la sortie de l'une des deux de la liste des refus, rend
    # le test rouge et l'exception est revue. Chacune des deux vues garde sa cause (t3, t13). Retrait : tâche du groupe 7, avec la levée des deux vues : leurs entrées sortant
    # du fichier, ce test devient rouge (le tableau porte alors des vues levées, ou plus les deux vues refusées) et l'exception se retire alors, elle ne s'éteint pas seule.
    SITE_PORTEES = "mothra/contract/src/masquage.ts"
    CAUSES_PORTEES_EXCEPTION = {"v_team_lead_time_throughput": "t3", "v_team_flow_inout": "t13"}
    VUES_PORTEES_EXCEPTION = frozenset(CAUSES_PORTEES_EXCEPTION)

    @classmethod
    def fautes(cls, refusees: list, textes: dict) -> list:
        """Les fautes de la règle pour la liste des refus `refusees` et les sources `textes` (chemin relatif -> texte) ; pure, pour les mutations ci-dessous."""
        vues = {entree["view"] for entree in refusees}
        causes = {entree["view"]: entree["cause"] for entree in refusees}
        fautes = []
        for relatif, texte in sorted(textes.items()):
            portees = re.findall(r"\bVUES_PORTEES\b[^=\n]*=\s*\[([^\[\]]*)\]", texte) if relatif == cls.SITE_PORTEES else []
            for tableau in re.findall(r"\[([^\[\]]*)\]", texte):
                presentes = {v for v in vues if re.search(rf"[\"'`]{re.escape(v)}[\"'`]", tableau)}
                if tableau in portees:
                    if presentes != cls.VUES_PORTEES_EXCEPTION or any(causes.get(v) != c for v, c in cls.CAUSES_PORTEES_EXCEPTION.items()):
                        fautes.append(f"{relatif} : {len(presentes)} vues refusées dans VUES_PORTEES, l'exception ne tient que pour les deux vues de R-20261126-138")
                    continue
                if len(presentes) >= 2:
                    fautes.append(f"{relatif} : {len(presentes)} vues dans un tableau")
            if relatif == cls.SITE_PORTEES and not portees:
                fautes.append(f"{relatif} : le tableau VUES_PORTEES de l'exception est introuvable")
        return fautes

    @staticmethod
    def sources() -> dict:
        textes = {}
        for dossier in (RACINE / "mothra" / "contract" / "src", RACINE / "mothra" / "server" / "src"):
            for chemin in sorted(dossier.rglob("*.ts")):
                textes[chemin.relative_to(RACINE).as_posix()] = chemin.read_text(encoding="utf-8")
        return textes

    def test_aucun_tableau_litteral_de_deux_vues_refusees_ou_plus_sous_les_sources_de_mothra(self):
        self.assertEqual(self.fautes(contenu()["refused"], self.sources()), [])

    def test_l_exception_de_vues_portees_tient_pour_les_deux_vues_exactes_et_pas_une_de_plus(self):
        """Mutations sur des copies en mémoire (le fichier du contrat et masquage.ts ne sont jamais touchés) : chaque mutation rend la règle rouge."""
        refusees, textes = contenu()["refused"], self.sources()
        self.assertEqual(self.fautes(refusees, textes), [])
        # Une troisième vue refusée, déjà dans VUES_PORTEES, ajoutée à la liste des refus : rouge.
        troisieme = {"view": "v_team_ready_queue", "cause": "t3", "decisions": ["R-20260101-1"], "signature": ["x"]}
        self.assertNotEqual(self.fautes(refusees + [troisieme], textes), [])
        # Une troisième vue refusée ajoutée dans une copie du tableau VUES_PORTEES : rouge.
        copie = dict(textes)
        copie[self.SITE_PORTEES] = textes[self.SITE_PORTEES].replace('"v_team_status",', '"v_team_status",\n  "v_teams",', 1)
        self.assertNotEqual(copie[self.SITE_PORTEES], textes[self.SITE_PORTEES])
        self.assertNotEqual(self.fautes(refusees, copie), [])
        # L'une des deux vues sortie de la liste des refus : rouge, pour chacune.
        for vue in sorted(self.VUES_PORTEES_EXCEPTION):
            with self.subTest(vue=vue):
                self.assertNotEqual(self.fautes([e for e in refusees if e["view"] != vue], textes), [])
        # La cause de l'une des deux vues changée dans la liste des refus : rouge, pour chacune.
        for vue in sorted(self.VUES_PORTEES_EXCEPTION):
            with self.subTest(cause_de=vue):
                autre = [{**e, "cause": "d2"} if e["view"] == vue else e for e in refusees]
                self.assertNotEqual(self.fautes(autre, textes), [])
        # Le tableau introuvable (renommé, déplacé) : rouge, l'exception ne couvre plus rien.
        sans = dict(textes)
        sans[self.SITE_PORTEES] = textes[self.SITE_PORTEES].replace("VUES_PORTEES", "AUTRES_VUES")
        self.assertNotEqual(self.fautes(refusees, sans), [])


if __name__ == "__main__":
    unittest.main()
