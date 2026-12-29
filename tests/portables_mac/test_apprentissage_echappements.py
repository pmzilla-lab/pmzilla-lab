"""
Change test-strategy-escapes (design D1, D2 ; spec tooling-test-escapes, « An escape is learned after a red night ») : le vrai tools/portables_mac.sh appelle `tools/echappements.py apprendre` juste apres la
mesure de la nuit (pm_nuit_trunk) sur une ligne rouge, avec les memes listes que `nuit_trunk.py mesure` et le fichier preuve-lourde.tsv du dossier de la tache ; son echec ne change aucun code de la nuit.
Niveau suite (portables_mac). Scenario : « Escape learned » (de bout en bout, avec le vrai selecteur dans la racine jetable), plus : nuit verte sans apprentissage, echec sans effet sur le code.
Doublures : la racine du lab est un depot jetable avec les arbres de tests d'un faux projet (alpha nomme le chemin, beta non) ; le vrai selecteur et le vrai classeur y sont copies (le script lance
l'outil du depot du script, le selecteur de la racine) ; poussees.tsv est celui du dossier de donnees jetable. Le vrai dossier de donnees n'est jamais touche.
Hypothese du testeur : le selecteur vit dans la racine (WS/tools/select_suites.py) comme dans le design (« --root le workspace sur main »).

    bash tests/run_all.sh portables_mac
"""
import shutil
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_portables import RACINE  # noqa: E402
from test_nuit_sans_gel import ROUGE_CONTENEUR, AvecNuit  # noqa: E402

CHEMIN = "tools/sous/outil_zeta.py"


class AvecApprentissage(AvecNuit):
    def setUp(self):
        super().setUp()
        e = self.lab.espace
        for nom, texte in (("tests/run_all.sh", "#!/bin/bash\n: lanceur factice\n"), ("tests/suites_shell.txt", "# aucune\n"), ("tests/alpha/test_alpha.py", "import outil_zeta\n"),
                           ("tests/beta/test_beta.py", "pass\n"), ("tests/identifiants_personnels/test_id.py", "pass\n"), ("tests/secret_scan/test_secrets.py", "pass\n"),
                           ("tools/voie_protegee_paths.txt", "# aucune\n"), ("tools/finish_masking_paths.txt", "tools/fixture_masquage_inerte.py\n"), (CHEMIN, "x = 1\n")):
            f = e / nom
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(texte, encoding="utf-8")
        # lot 3, poussée 1 : l'entrée du sélecteur charge le module voisin suite_search.py ; absent avant la poussée
        voisins = ["suite_search.py"] if (RACINE / "tools" / "suite_search.py").exists() else []
        for nom in ["select_suites.py", "voie_protegee.py", *voisins]:
            shutil.copy(RACINE / "tools" / nom, e / "tools" / nom)
        self.commit("tools/sous/preparation.txt")
        self.avant = self.lab.sommet()
        self.commit(CHEMIN, "y = 2\n")
        self.apres = self.lab.sommet()
        self.pousse(self.avant, self.apres)

    def pousse(self, avant, apres, cause="poussee"):
        # 2026-06-01 est entre le debut de la ligne precedente (2026-01-01) et celui de la nuit (maintenant)
        f = self.lab.donnees / "trunk" / "poussees.tsv"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\t".join(["2026-06-01T12:00:00Z", "push", avant, apres, apres[:12], cause, "", "3"]) + "\n", encoding="utf-8")

    def liens(self):
        f = self.lab.donnees / "echappements" / f"{self.jour}.tsv"
        return [tuple(l.split("\t")[:2]) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


class Apprentissage(AvecApprentissage):
    def test_scenario_une_nuit_rouge_apprend_l_echappement(self):
        # alpha et beta sont rouges (ROUGE_CONTENEUR) ; le selecteur, pour la poussee, choisit alpha (elle nomme le chemin) et pas beta : beta est un echappement
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.liens(), [(CHEMIN, "beta")])

    def test_les_suites_connues_de_la_ligne_precedente_ne_sont_pas_apprises(self):
        precedente = ["2026-01-01T03:00:00", "2026-01-01T03:40:00", "2400", self.ancien, "", "rouge", "conteneur", "alpha,beta", "", ""]
        self.lab.ecrire_lourde([precedente])
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.liens(), [], "alpha et beta etaient rouges la nuit d'avant : rouges deja connus, jamais apprises")

    def test_une_nuit_verte_n_apprend_rien(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertFalse((self.lab.donnees / "echappements").exists())

    def test_la_poussee_hors_fenetre_n_apprend_rien(self):
        self.pousse(self.avant, self.apres, cause="pas-d-avance-rapide")
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.liens(), [])

    def test_l_apprentissage_ne_nomme_aucun_commit_dans_la_sortie_de_la_nuit(self):
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        _, sortie, _ = self.lancer()
        self.assertNotIn(self.apres, sortie)
        self.assertNotIn(self.avant, sortie)


class EchecSansEffet(AvecApprentissage):
    def test_un_echec_de_l_apprentissage_ne_change_ni_le_code_ni_la_ligne_de_la_nuit(self):
        (self.lab.donnees / "trunk" / "poussees.tsv").unlink()
        (self.lab.donnees / "trunk" / "poussees.tsv").mkdir()   # journal illisible : apprendre sort en code 4
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[7]), ("rouge", "alpha,beta"))
        (ligne_mesure,) = [m for m in self.mesures() if m[0] == self.jour]
        self.assertEqual(ligne_mesure[2:5], ["2", "0", "0"], "la mesure de la nuit est ecrite comme avant")
        self.assertEqual(self.liens(), [])


if __name__ == "__main__":
    unittest.main()
