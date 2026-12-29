"""
Source unique de la liste des vues refusées (tâche 15.4a du refus des vues fermées ; conception V1 et V4 ; R-20261123-29 G1 à G5).

    bash tests/run_all.sh flow_views

La liste vit dans un seul fichier, `contrats/vues-refusees.json`, lu par le lecteur (`tools/flow_views.py`, qui remplit les quatre noms existants depuis lui) et par Mothra.
Ce test garde le côté du lecteur : il ouvre le fichier de `contrats/` à la racine du dépôt, aussi quand il est lancé depuis un autre dossier courant ; les quatre noms égalent le
fichier ; aucune affectation littérale des quatre noms ne reste dans `tools/flow_views.py` ; aucun littéral de tableau de deux vues refusées ou plus sous `mothra/contract/src` et
`mothra/server/src`, sauf le tableau `VUES_PORTEES` de masquage.ts (R-20261126-138, étendu à cinq vues par R-20261223-56). Le côté de Mothra : le chemin par défaut du serveur (`CHEMIN_VUES_REFUSEES_PAR_DEFAUT` de `mothra/server/src/demarrage.ts`) résout vers le même fichier, ce que ce test lit dans le source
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


class LeServeurNeLitPlusLaListe(unittest.TestCase):
    """masking-optional D4 : le refus par la liste des vues fermées a quitté l'application ; la liste ne protège plus que ce que lisent les sessions."""

    def test_aucun_source_du_serveur_ne_nomme_le_fichier_des_refus(self):
        sources = sorted((RACINE / "mothra" / "server" / "src").rglob("*.ts"))
        self.assertTrue(sources)
        self.assertEqual([str(p.relative_to(RACINE)) for p in sources if FICHIER.name in p.read_text(encoding="utf-8")], [])


class AucuneCopieDansMothra(unittest.TestCase):
    # Aucune exception : le tableau VUES_PORTEES de mothra/contract/src/masquage.ts, seule exception (R-20261126-138), part avec ce fichier (masking-optional, tâche 4.1).

    @classmethod
    def fautes(cls, refusees: list, textes: dict) -> list:
        """Les fautes de la règle pour la liste des refus `refusees` et les sources `textes` (chemin relatif -> texte) ; pure, pour la mutation ci-dessous."""
        vues = {entree["view"] for entree in refusees}
        fautes = []
        for relatif, texte in sorted(textes.items()):
            for tableau in re.findall(r"\[([^\[\]]*)\]", texte):
                presentes = {v for v in vues if re.search(rf"[\"'`]{re.escape(v)}[\"'`]", tableau)}
                if len(presentes) >= 2:
                    fautes.append(f"{relatif} : {len(presentes)} vues dans un tableau")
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

    def test_un_tableau_de_deux_vues_refusees_est_vu(self):
        refusees = contenu()["refused"]
        deux = ", ".join(f'"{e["view"]}"' for e in refusees[:2])
        self.assertEqual(len(self.fautes(refusees, {"x.ts": f"const a = [{deux}];"})), 1)


if __name__ == "__main__":
    unittest.main()
