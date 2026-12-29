"""
Change migrer-enveloppe, corrections du tour 2 d'Argus, point N5 (arbitrage d'Ulysse, recommandation d'Argus). Ecrits AVANT le code.

La revue du role de lecture <donnees>/migrer/revue-role/<nom>.md est ecrite par le CONVERTISSEUR que lance Janus (comme la revue de poussee), a partir d'une revue d'Argus de forme complete.

Contrat pose (tools/revue_vers_json.py), mode role de lecture :

    python3 -I tools/revue_vers_json.py <revue> <arbre> --role-lecture <nom> --migration <fichier> --relations <a,b> --sortie <donnees>/migrer/revue-role/<nom>.md [--repo D]

  - memes controles que le mode poussee sur la revue (forme complete, modele opus, sommet dont l'arbre est <arbre>, verdict) ; seul un `passe` sans constat produit le fichier (code 0) ;
    a-corriger ou tout autre refus : code 6, ni fichier ni dossier ; <nom> hors [a-z_][a-z0-9_]{0,62}, <migration> absente ou ordinaire manquant : code 2 (usage) ;
  - le fichier (dossier cree au proprietaire seul si absent, fichier 0600) : ligne 1 `revue : forme=role-lecture ; modele=opus ; sommet=<SHA-256 hexa du fichier de migration> ; verdict=passe ; bloquants=0`,
    ligne 2 `relations : <relations triees, separees par ", ">`, rien d'autre ; le sommet est calcule par le convertisseur, jamais copie de la revue.

    uv run --with pyyaml python tests/revue_vers_json/test_mode_role_lecture.py
Remplace : l'ecriture a la main de la revue du role. Retrait : avec l'enveloppe migrer.sh.
"""
import hashlib
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import CONSTAT_1, AvecDepot  # noqa: E402

LIGNE_1 = "revue : forme=role-lecture ; modele=opus ; sommet={} ; verdict=passe ; bloquants=0"


class ModeRoleLecture(AvecDepot):
    def setUp(self):
        super().setUp()
        self.migration = self.tmp / "0058_role.sql"
        self.migration.write_text("CREATE ROLE pmzilla_releve_ro;\n", encoding="utf-8")
        self.sha = hashlib.sha256(self.migration.read_bytes()).hexdigest()
        self.dossier = self.tmp / "donnees" / "migrer" / "revue-role"   # n'existe pas
        self.cible = self.dossier / "0058_role.md"   # contrat N13 : nom de la migration sans .sql, celui que lit migrer.sh

    def role(self, revue, arbre=None, relations="public.schema_migrations", nom="pmzilla_releve_ro", migration=None, sortie=None):
        return self.lancer(revue, arbre=arbre, sortie=sortie or self.cible,
                           extra=("--role-lecture", nom, "--migration", str(migration or self.migration), "--relations", relations))

    def test_revue_verte_ecrit_la_revue_du_role(self):
        r = self.role(self.verte())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.cible.read_text(encoding="utf-8").split("\n"), [LIGNE_1.format(self.sha), "relations : public.schema_migrations", ""])
        self.assertEqual(stat.S_IMODE(self.dossier.stat().st_mode) & 0o077, 0, "dossier du propriétaire seul")
        self.assertEqual(stat.S_IMODE(self.cible.stat().st_mode) & 0o077, 0, "fichier du propriétaire seul")
        self.assertEqual([p.name for p in self.dossier.iterdir()], [self.cible.name], "aucun résidu")

    def test_relations_triees_et_separees_par_virgule_espace(self):
        r = self.role(self.verte(), relations="public.b,public.a")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.cible.read_text(encoding="utf-8").split("\n")[1], "relations : public.a, public.b")

    def test_le_sommet_suit_le_fichier_de_migration(self):
        autre = self.tmp / "0059_autre.sql"
        autre.write_text("SELECT 1;\n", encoding="utf-8")
        cible = self.dossier / "0059_autre.md"
        r = self.role(self.verte(), migration=autre, sortie=cible)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(hashlib.sha256(autre.read_bytes()).hexdigest(), cible.read_text(encoding="utf-8").split("\n")[0])

    def test_revue_a_corriger_refusee_sans_rien_ecrire(self):
        r = self.role(self.rouge([CONSTAT_1]))
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(self.dossier.exists())

    def test_revue_d_une_autre_forme_ou_modele_refusee(self):
        for champs in ({"forme": "ordinaire"}, {"modele": "haiku"}):
            with self.subTest(champs=champs):
                r = self.role(self.verte(**champs))
                self.assertEqual(r.returncode, 6, r.stderr)
                self.assertFalse(self.dossier.exists())

    def test_arbre_qui_n_est_pas_celui_de_la_revue_refuse(self):
        r = self.role(self.verte(), arbre=self.arbre2)
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(self.dossier.exists())

    def test_usage_nom_hors_modele_ou_migration_absente(self):
        for nom, migration, sortie in (("Bad;Role", None, self.cible), ("../x", None, self.cible),
                                       ("pmzilla_releve_ro", self.tmp / "absente.sql", self.dossier / "absente.md")):
            with self.subTest(nom=nom, migration=migration):
                r = self.role(self.verte(), nom=nom, migration=migration, sortie=sortie)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse(self.dossier.exists())

    def test_usage_sortie_d_un_autre_nom_que_la_migration(self):
        for autre in ("pmzilla_releve_ro.md", "x.md", "0058_role.sql", "0058_role"):
            with self.subTest(sortie=autre):
                r = self.role(self.verte(), sortie=self.dossier / autre)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse(self.dossier.exists())

    def test_le_mode_poussee_reste_inchange(self):
        r = self.lancer(self.verte())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.contenu()["verdict"], "vert")


if __name__ == "__main__":
    unittest.main()
