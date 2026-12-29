"""
[16/12, change test-strategy-simple-push, D3 à D6 : tests existants adaptés par Pénélope, voir le fichier brouillons penelope-atelier-simple-1-7-retraits.md, partie B-fait. Le renvoi en 91 d'une plage qui TOUCHE le masquage est retiré par la spec : la plage touche la liste sensible
(le masquage y est), donc le relevé vert de l'arbre exact ET la revue d'Argus verte sont exigés (95) ; le 91 reste, par refus_tronc, pour la plage qui DESSERRE la liste de masquage. Les vrais outils et les vraies listes sont gardés.]
Branche fix/porte-nouvelle (décision de l'auteur du 12/12 12:33, R-20261212-31 ; plan du 12/12, priorité 1, point 5) : UNE PLAGE QUI TOUCHE LE MASQUAGE EST RENVOYÉE EN 91 PAR LES VRAIS OUTILS.

Les tests de test_enveloppe_pousser_main_voie91.py remplacent voie_protegee.py et refus_tronc.py par des doublures qui répondent ce qu'on leur dit. Ici, les deux VRAIS outils (tools/voie_protegee.py, tools/refus_tronc.py) sont posés dans la copie
figée, contre un dépôt jetable qui porte les vraies listes (masquage, outillage protégé, voie neuve, garde Jira dans finish_checks.py) : une plage qui touche un chemin de la liste de masquage, ou qui desserre cette liste, est renvoyée en 91 vers
fusionner_protegee.sh, avant tout verdict, main et origine inchangés ; une plage ordinaire passe (le témoin : le 91 ne vient pas d'un calcul impossible faute de fichier).

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_masquage_reel.py
"""
import shutil
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import aide_porte_nouvelle as aide  # noqa: E402
from test_enveloppe_pousser_main import RACINE  # noqa: E402
from test_enveloppe_pousser_main_allegee import Allege, P_91, P_MANQUANT, P_REVUE, P_ROUGE  # noqa: E402

LISTES_REELLES = ("tools/finish_masking_paths.txt", "tools/finish_protected.txt", "tools/voie_protegee_paths.txt", "tools/finish_checks.py", "tools/finish_db_paths.txt",
                  "tools/finish_e2e_paths.txt", "tests/suites_classe_a.txt")
CHEMINS_DE_MASQUAGE = ("db/migrations/002.sql", "tools/flow_views.py", "contrats/cas-masquage-un.json", "mothra/server/src/cle-acces.ts", "tests/test_masquage_nouveau.py")


class Reel(Allege):
    def setUp(self):
        super().setUp()
        aide.poser_pousser_main(self)
        for nom in LISTES_REELLES:                        # les vraies listes sur main (poussées) : les deux outils les lisent à main, à l'origine et au sommet
            source = RACINE / nom
            if source.is_file():
                self.ecrire(self.workspace / nom, source.read_text(encoding="utf-8"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "listes réelles")
        self.git("push", "-q", "origin", "main")
        self.main_avant = self.main()
        self.mettre_a_jour_vert(self.main_avant)
        copie = self.figes / "copie" / "tools"
        for nom in ("voie_protegee.py", "refus_tronc.py"):
            shutil.copy(RACINE / "tools" / nom, copie / nom)       # les vrais outils, jamais les doublures
        self.releve()

    def sur_branche(self, nom, fichiers):
        self.git("checkout", "-q", "-B", nom, "main")
        for chemin, texte in fichiers.items():
            self.ecrire(self.workspace / chemin, texte)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "plage")
        self.sommet = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "main")
        self.releve_poussee()                          # le relevé vert de l'arbre exact (écrit par la poussée à blanc, jamais ici par la session)
        return nom

    def sans_revue(self, nom):
        """Plage qui touche la liste sensible (le masquage y est), relevé vert, aucune revue d'Argus : 95, rien n'a bougé, une ligne « revue-argus-absente »."""
        (self.donnees / "trunk" / "poussees.tsv").unlink(missing_ok=True)
        r = self.va(nom)
        self.non_pousse(r, 95, P_REVUE)
        self.assertTrue(self.arbre().startswith(__import__("re").search(P_REVUE, self.sortie(r)).group(1)))
        self.une_ligne("revue-argus-absente")
        plages = [a for a in self.appels() if a["outil"] == "clearance_masquage"]
        self.assertTrue(plages and plages[0]["argv"][0] == "masking-range" and plages[0]["isole"], "la plage du masquage est demandée au lecteur de la copie figée, sous python -I")
        self.assertEqual({a["outil"] for a in self.appels()} - {"route_r2", "clearance_masquage"}, set(), "seules les doublures de la route R2 et de la plage du masquage tournent (la seconde enregistre son appel, doublure partagée) : la voie et le 91 sont les vrais outils")

    def desserree(self, nom):
        """Plage qui desserre la liste de masquage : 91 (geste de l'auteur), avant le relevé et la revue, rien n'a bougé."""
        (self.donnees / "trunk" / "poussees.tsv").unlink(missing_ok=True)
        r = self.va(nom)
        self.non_pousse(r, 91, __import__("re").escape(P_91))
        self.une_ligne("protection-donnees-reelles")


class MasquageRenvoye(Reel):
    def test_le_temoin_une_plage_ordinaire_passe_avec_les_vrais_outils(self):
        nom = self.sur_branche("feat/ordinaire", {"outil_ordinaire.txt": "x\n"})
        r = self.va(nom)
        self.pousse(r)

    def test_chaque_chemin_de_masquage_exige_la_revue_d_argus_verte_sinon_95(self):
        for i, chemin in enumerate(CHEMINS_DE_MASQUAGE):
            with self.subTest(chemin=chemin):
                self.sans_revue(self.sur_branche(f"feat/masque-{i}", {chemin: "x\n"}))

    def test_un_chemin_de_masquage_avec_relevé_vert_et_revue_verte_passe(self):
        nom = self.sur_branche("feat/masque-revu", {"db/migrations/005.sql": "-- cinq\n"})
        self.revue()
        self.pousse(self.va(nom))

    def test_un_chemin_de_masquage_sans_releve_ou_avec_releve_rouge_95(self):
        nom = self.sur_branche("feat/masque-rouge", {"db/migrations/006.sql": "-- six\n"})
        self.revue()
        self.releve_poussee(verdict="rouge")
        self.non_pousse(self.va(nom), 95, P_ROUGE)
        (self.donnees / "trunk" / "poussees.tsv").unlink()
        (self.donnees / "ci" / "avant-poussee" / f"{self.arbre()}.json").unlink()
        self.non_pousse(self.va(nom), 95, P_MANQUANT)

    def test_une_plage_qui_desserre_la_liste_de_masquage_est_renvoyee_en_91_sans_geste_de_l_enveloppe(self):
        liste = (self.workspace / "tools" / "finish_masking_paths.txt").read_text(encoding="utf-8")
        retiree = "".join(l for l in liste.splitlines(keepends=True) if l.strip() != "tools/flow_views.py")
        self.assertNotEqual(retiree, liste)
        self.desserree(self.sur_branche("feat/desserre", {"tools/finish_masking_paths.txt": retiree}))

    def test_un_masquage_melange_a_du_code_ordinaire_exige_la_revue_d_argus(self):
        self.sans_revue(self.sur_branche("feat/melange", {"outil_ordinaire.txt": "x\n", "db/migrations/003.sql": "-- trois\n"}))

    def test_le_91_vient_avant_le_releve_et_la_revue(self):
        liste = (self.workspace / "tools" / "finish_masking_paths.txt").read_text(encoding="utf-8")
        retiree = "".join(l for l in liste.splitlines(keepends=True) if l.strip() != "tools/flow_views.py")
        nom = self.sur_branche("feat/sans-verdict", {"tools/finish_masking_paths.txt": retiree})
        shutil.rmtree(self.donnees / "ci" / "avant-poussee")
        self.desserree(nom)


if __name__ == "__main__":
    unittest.main()
