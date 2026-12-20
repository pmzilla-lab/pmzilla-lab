"""
Voie 1 (change test-strategy-night-without-freeze, design D1 ; spec tooling-autonomous-trains, « The light gate knows only the session mark ») : le lecteur de suspension de la porte légère ne
connaît plus que la marque de la session (`ci/porte-legere-suspendue`). La marque de nuit `ci/preuve-nuit-rouge`, le plafond de fusions sans nuit verte et la lecture de la preuve lourde
n'existent plus : une marque de nuit restée, un nombre quelconque de fusions depuis la dernière ligne verte et une preuve lourde rouge ou illisible ne suspendent rien. Remplace
test_suspension_nuit.py (retiré avec la marque, liste donnée à Argus).
Interface : `raison_suspension(repo, base, suspension=None)` -> "porte légère suspendue" ou None ; les mots-clés nuit_rouge, preuve_lourde et plafond sont retirés.

    bash tests/run_all.sh preuve_arbre
"""
import inspect
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_famille_courte import AvecFamille, ligne_lourde  # noqa: E402

import preuve_arbre  # noqa: E402

SESSION = "porte légère suspendue"


class LecteurDeLaSession(AvecFamille):
    def poser(self, chemin, texte="2026-12-06 rouge abc\n"):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")

    def lire(self, session=True):
        return preuve_arbre.raison_suspension(self.depot, self.base, suspension=self.marque if session is True else session)

    def test_la_signature_ne_porte_que_la_marque_de_la_session(self):
        parametres = list(inspect.signature(preuve_arbre.raison_suspension).parameters)
        self.assertEqual(parametres, ["repo", "base", "suspension"])

    def test_rien_ne_suspend_sans_la_marque_de_la_session(self):
        self.assertIsNone(self.lire())

    def test_la_marque_de_la_session_suspend_quel_que_soit_son_contenu(self):
        self.poser(self.marque, "")
        self.assertEqual(self.lire(), SESSION)

    def test_une_marque_de_nuit_restee_ne_suspend_rien(self):
        self.poser(self.nuit)
        self.assertIsNone(self.lire())
        self.poser(self.nuit, "")
        self.assertIsNone(self.lire())

    def test_une_marque_de_nuit_et_celle_de_la_session_donnent_la_raison_de_la_session_seule(self):
        self.poser(self.marque, "")
        self.poser(self.nuit)
        self.assertEqual(self.lire(), SESSION)

    def test_scenario_plus_de_fusions_que_l_ancien_plafond_depuis_la_derniere_ligne_verte_ne_suspend_rien(self):
        self.avancer_main(12)
        self.assertIsNone(self.lire())

    def test_une_preuve_lourde_rouge_illisible_ou_absente_ne_suspend_rien(self):
        self.ecrire_lourde([ligne_lourde(self.base, verdict="rouge")])
        self.assertIsNone(self.lire())
        self.poser(self.lourde, "\xff\x00 pas un tableau\n")
        self.assertIsNone(self.lire())
        self.lourde.unlink()
        self.assertIsNone(self.lire())

    def test_le_texte_de_l_outil_ne_connait_plus_ni_la_marque_de_nuit_ni_le_plafond(self):
        texte = (Path(preuve_arbre.__file__)).read_text(encoding="utf-8")
        for mot in ("preuve-nuit-rouge", "NUIT_ROUGE_NOM", "PLAFOND_SANS_NUIT_VERTE", "RAISON_NUIT", "RAISON_PLAFOND", "nuit_rouge_path", "plafond sans nuit verte"):
            self.assertNotIn(mot, texte, mot)

    def test_documentaire_ne_suspend_que_par_la_marque_de_la_session(self):
        self.poser(self.nuit)
        self.avancer_main(12)
        self.ecrire("openspec/x.md", "x\n")
        self.valider("doc")
        _, raison = preuve_arbre.documentaire(self.depot, self.base, self.git("rev-parse", "HEAD"), suspension=self.marque)
        self.assertNotIn("nuit", raison or "")
        self.assertNotIn("plafond", raison or "")


if __name__ == "__main__":
    unittest.main()
