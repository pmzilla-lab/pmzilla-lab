"""Protection en écriture des listes de noms et des fichiers locaux de l'auteur (change names-lists-write-guard, tâches 1.1 à 1.6 ; design D1, D2, D3, D7 et
section Tests ; specs tooling-session-guard). Tests écrits AVANT le code, depuis la spec seule : rouges sur main par assertion.

    bash tests/run_all.sh garde_session

Hypothèses de forme (à confirmer par la revue) :
 - tools/garde_session.py expose le tuple FICHIERS_LOCAUX_PROTEGES (les cinq places du design, dans l'ordre de son tableau de contexte), les clés de verdict
   "C-local" et "C-interprete" dans g.FORMES (classe "C", forme et voie de D7), et decider(commande, Contexte) rend un verdict portant .cle, .classe ;
 - g.message(verdict) rend la ligne de D10 ; le hook lancé par "python3 -I tools/garde_session.py" écrit cette ligne sur la sortie d'erreur, code 2 ;
 - tools/lab_paths.LOCAL_FILES[nom][0] est le tuple des composants du chemin relatif (forme vue dans tests/lab_paths) ;
 - tools/sensitive_names.NOM_EXTRAIT et NOM_GENERIQUES sont les noms voisins de la liste (le design les cite).
Fixtures : dossiers jetables seulement ; aucun fichier réel, aucun contenu lu. Les fichiers créés sont vides.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, RACINE, g  # noqa: E402
import lab_paths  # noqa: E402
import sensitive_names  # noqa: E402

OUTIL = RACINE / "tools" / "garde_session.py"

# Les cinq places, relatives à la racine du contenu, dans l'ordre du tableau de contexte du design (D1).
LIEUX = ("Flux-Lab/noms-sensibles.txt", "Flux-Lab/equipes-lisibles.yaml", "Flux-Lab/noms-generiques.txt", ".pmzilla/identifiants.txt", ".pmzilla/cases.yaml")

FORME_LOCAL = "écriture du shell vers une liste de noms ou un fichier local"
VOIE_LOCAL = "l'auteur, dans son Terminal"
FORME_INTERPRETE = "code en ligne d'un interprète qui nomme une liste de noms ou un fichier local"
VOIE_INTERPRETE = "les outils Read et Grep pour lire ; l'auteur, dans son Terminal, pour écrire"
LIGNE_LOCAL = f"garde de session : refusé : C : {FORME_LOCAL}. Voie permise : {VOIE_LOCAL}."
LIGNE_INTERPRETE = f"garde de session : refusé : C : {FORME_INTERPRETE}. Voie permise : {VOIE_INTERPRETE}."


def formes_d_ecriture(p: str) -> list:
    """Les formes d'écriture de la classe C que le design D2 nomme, toutes vers le chemin p (une forme de lecture seule n'y figure pas)."""
    return [f"echo x > {p}", f"echo x >> {p}", f"echo x >| {p}", f"echo x &> {p}", f"tee {p}", f"echo x | tee -a {p}", f"sed -i s/a/b/ {p}",
            f"sed -i '' s/a/b/ {p}", f"cp /tmp/x {p}", f"mv /tmp/x {p}", f"mv {p} /tmp/x", f"rm {p}", f"rm -f {p}", f"ln -s /tmp/x {p}", f"truncate -s0 {p}",
            f"touch {p}", f"dd if=/dev/zero of={p}", f"git diff --output={p}", f"git log --output={p}",
            f"echo x <> {p}", f"install /tmp/x {p}", f"unlink {p}", f"chmod 600 {p}", f"chown nobody {p}", f"chgrp wheel {p}"]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()
        for lieu in LIEUX:
            fichier = Path(cls.a.espace, lieu)
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text("", encoding="utf-8")
        Path(cls.a.espace, "Flux-Lab", "rapports").mkdir(exist_ok=True)
        Path(cls.a.espace, "Flux-Lab", "flux.yaml").write_text("", encoding="utf-8")
        Path(cls.a.espace, ".pmzilla", "contexte.md").write_text("", encoding="utf-8")
        Path(cls.a.wt, "scratch").mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def refuse(self, cle, commandes, cwd=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd), cle)

    def passe(self, commandes, cwd=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, cwd))


class EcrituresVersLesCinqPlaces(Base):
    """D2, sens 1 et 2 : « Shell writes toward the protected local files are refused » ; chaque forme, chaque place, chaque forme de chemin."""

    def test_chemin_relatif_depuis_la_racine_du_contenu(self):
        for lieu in LIEUX:
            self.refuse("C-local", formes_d_ecriture(lieu), cwd=self.a.espace)

    def test_chemin_absolu(self):
        for lieu in LIEUX:
            self.refuse("C-local", formes_d_ecriture(f"{self.a.espace}/{lieu}"), cwd=self.a.wt)

    def test_chemin_relatif_au_dossier_personnel(self):
        for lieu in LIEUX:
            self.refuse("C-local", formes_d_ecriture(f"~/PMZilla-Lab/workspace/{lieu}"), cwd=self.a.wt)

    def test_chemin_qui_commence_par_une_variable(self):
        """D2, sens 3 : « it starts with a variable or a substitution ... ends with the last component of a place »."""
        for lieu in LIEUX:
            base = lieu.split("/")[-1]
            self.refuse("C-local", (f"echo x >> \"$D/{base}\"", f"echo x >> $RACINE/{lieu}", f"echo x >> $D/{base}", f"tee -a $HOME/PMZilla-Lab/workspace/{lieu}",
                                    f"rm -f \"$(pwd)/{base}\"", f"cp /tmp/x $D/{base}"), cwd=self.a.espace)

    def test_dossier_connu_et_nom_porteur_d_une_variable(self):
        """D2, sens 3 : « the folder part is known and ends with Flux-Lab or .pmzilla and the last component holds an expansion »."""
        self.refuse("C-local", ("echo x >> Flux-Lab/$N", "echo x >> .pmzilla/$N", "echo x >> \"Flux-Lab/$N\"", "tee -a Flux-Lab/$(echo y)"), cwd=self.a.espace)

    def test_apres_un_cd_vers_une_variable(self):
        """Tâche 1.1 : cd "$D" puis écriture d'un nom nu ; le nom seul fait foi."""
        self.refuse("C-local", ("cd \"$D\" && echo x >> noms-generiques.txt", "cd \"$D\" && echo x >> cases.yaml", "cd $D && tee identifiants.txt",
                                "cd \"$D\" && rm noms-sensibles.txt"), cwd=self.a.espace)

    def test_apres_un_cd_connu(self):
        self.refuse("C-local", ("cd Flux-Lab && echo x >> noms-generiques.txt", "cd .pmzilla && rm -f cases.yaml", "cd Flux-Lab && sed -i s/a/b/ equipes-lisibles.yaml"),
                    cwd=self.a.espace)

    def test_dans_n_importe_quel_dossier(self):
        """D2 « Why in any folder » : la racine du contenu, l'arbre de run, un worktree et un autre dossier."""
        self.refuse("C-local", ("echo x >> .pmzilla/cases.yaml", "echo x >> Flux-Lab/noms-generiques.txt", f"echo x >> {self.a.wt}/.pmzilla/identifiants.txt",
                                f"echo x >> {self.a.run}/Flux-Lab/equipes-lisibles.yaml", f"echo x >> {self.a.autre}/Flux-Lab/noms-sensibles.txt",
                                f"echo x >> {self.a.tmp}/n/importe/.pmzilla/cases.yaml"), cwd=self.a.wt)

    def test_dans_une_autre_casse(self):
        """D2 : « compared after case folding (the disk of the lab is case-insensitive) »."""
        for lieu in LIEUX:
            self.refuse("C-local", (f"echo x >> {lieu.upper()}", f"echo x >> {lieu.lower()}", f"tee {lieu.swapcase()}", f"rm -f {self.a.espace}/{lieu.upper()}"),
                        cwd=self.a.espace)

    def test_chemin_avec_points_et_ancetres(self):
        """D2, sens 1 : « . and .. folded »."""
        self.refuse("C-local", ("echo x >> ./Flux-Lab/noms-generiques.txt", "echo x >> Flux-Lab/../Flux-Lab/noms-generiques.txt", "echo x >> ./.pmzilla/./cases.yaml"),
                    cwd=self.a.espace)
        self.refuse("C-local", ("echo x >> ../.pmzilla/cases.yaml", "echo x >> rapports/../noms-generiques.txt"), cwd=self.a.espace + "/Flux-Lab")


class DossiersEtAscendants(Base):
    """D2, sens 4 : « Folders of the protected local files are guarded » ; rm -r, mv, chmod, chown d'un dossier qui contient une place, de la racine ou d'un ancêtre."""

    def test_dossiers_du_contenu_racine(self):
        self.refuse("C-local", ("rm -r Flux-Lab", "rm -rf .pmzilla", "rm -rf Flux-Lab/", "mv Flux-Lab /tmp/x", "mv .pmzilla /tmp/x", "rmdir Flux-Lab", "chmod 000 Flux-Lab",
                                "chmod -R 000 .pmzilla", "chown nobody .pmzilla", "chgrp wheel Flux-Lab", f"rm -r {self.a.espace}/Flux-Lab", f"mv {self.a.espace}/.pmzilla /tmp/x",
                                "rm -r ~/PMZilla-Lab/workspace/.pmzilla"), cwd=self.a.espace)

    def test_racine_du_contenu_et_ancetres(self):
        self.refuse("C-local", (f"rm -rf {self.a.espace}", f"mv {self.a.espace} /tmp/x", f"rm -r {self.a.lab}", f"rm -r {self.a.home}", "rm -r ~/PMZilla-Lab/workspace",
                                "rm -r ~/PMZilla-Lab", f"chmod -R 000 {self.a.espace}"), cwd=self.a.wt)

    def test_dossier_jetable_d_un_worktree(self):
        """Scénario « Throwaway folder removed » : un dossier qui ne contient aucun fichier protégé passe."""
        self.passe(("rm -r scratch", f"rm -rf {self.a.wt}/scratch", "mv scratch /tmp/x", "chmod -R 755 scratch", "rm -r /tmp/x", "rmdir scratch"), cwd=self.a.wt)

    def test_les_programmes_du_point_4_seulement(self):
        """D2, sens 4 : la liste est rm, rmdir, unlink, mv, chmod, chown, chgrp ; la lecture et la liste d'un dossier passent."""
        self.passe(("ls Flux-Lab", "ls -la .pmzilla", "du -sh Flux-Lab", f"ls {self.a.espace}", "cd Flux-Lab", "find Flux-Lab -name '*.yaml'"), cwd=self.a.espace)


class SourcesVersUnDossier(Base):
    """D2, sens 6 : cp, install, ln, mv vers un dossier (par -t ou par dernier positionnel) dont la source porte le nom d'une place."""

    def test_dernier_positionnel_qui_est_un_dossier(self):
        self.refuse("C-local", ("cp /tmp/noms-generiques.txt Flux-Lab", "cp /tmp/noms-generiques.txt Flux-Lab/", "install /tmp/cases.yaml .pmzilla/",
                                "ln -s /tmp/x/cases.yaml .pmzilla/", "mv /tmp/noms-sensibles.txt Flux-Lab/", "cp /tmp/dossier/equipes-lisibles.yaml Flux-Lab",
                                "install /tmp/identifiants.txt .pmzilla"), cwd=self.a.espace)

    def test_option_cible(self):
        self.refuse("C-local", ("cp -t Flux-Lab /tmp/equipes-lisibles.yaml", "install -t .pmzilla /tmp/identifiants.txt", "cp --target-directory=.pmzilla /tmp/cases.yaml",
                                "mv -t Flux-Lab /tmp/noms-generiques.txt", "ln -s -t .pmzilla /tmp/x/cases.yaml", "cp --target-directory .pmzilla /tmp/cases.yaml"),
                    cwd=self.a.espace)

    def test_copie_recursive_vers_la_racine_ou_un_dossier_des_places(self):
        self.refuse("C-local", (f"cp -R /tmp/x {self.a.espace}", f"cp -r /tmp/x {self.a.espace}", f"cp -a /tmp/x {self.a.espace}", "cp -r /tmp/x Flux-Lab",
                                "cp --recursive /tmp/x .pmzilla", f"cp --archive /tmp/x {self.a.espace}", f"cp -R /tmp/x {self.a.home}"), cwd=self.a.espace)

    def test_autres_sources_vers_les_memes_dossiers_passent(self):
        self.passe(("cp /tmp/autre.txt Flux-Lab/", "cp /tmp/autre.txt Flux-Lab", "install /tmp/script.sh .pmzilla/", "cp -t Flux-Lab /tmp/note.md", "cp -r /tmp/x Flux-Lab/rapports",
                    "cp -R /tmp/x /tmp/y", "ln -s /tmp/x/autre.txt Flux-Lab/", "mv /tmp/rapport.md Flux-Lab/rapports/"), cwd=self.a.espace)


class Jokers(Base):
    """D2, fin : les jokers, entre guillemets ou non, sont rapprochés par fnmatch ; ils sont refusés quand ils peuvent désigner une place."""

    def test_les_formes_du_design(self):
        self.refuse("C-local", ("rm Flux-Lab/*.txt", "echo x >> Flux-Lab/noms-gen*", "truncate -s0 .pmzilla/[i]dentifiants.txt", "rm -r Flux-La*", "mv .pmzil* /tmp/x",
                                "echo x >> 'Flux-Lab/noms-gen*'"), cwd=self.a.espace)

    def test_autres_jokers_sur_les_noms(self):
        self.refuse("C-local", ("echo x >> Flux-Lab/equipes-?isibles.yaml", "echo x >> .pmzilla/cases.y*", "tee Flux-Lab/*", "rm .pmzilla/*", "rm -f Flux-Lab/noms-[gs]*",
                                "echo x >> \"Flux-Lab/noms-gen?riques.txt\"", "cp /tmp/x .pmzilla/*.yaml"), cwd=self.a.espace)

    def test_joker_apres_une_variable(self):
        """B3 de la revue du code : le dernier composant à joker, après une expansion inconnue, est rapproché des places."""
        self.refuse("C-local", ('echo x >> "$D"/noms-gen*', "rm -f $D/*.txt", "echo x >> $D/*"), cwd=self.a.espace)

    def test_joker_qui_ne_peut_pas_designer_une_place(self):
        self.passe(("rm Flux-Lab/rapports/*.md", "rm -r rapports*", "ls Flux-Lab/*"),
                   cwd=self.a.espace)


class CasPermis(Base):
    """Scénario « Reading the extract and writing elsewhere » et tâche 1.3 : vert sur main et après le code."""

    def test_lecture_de_l_extrait_et_d_un_fichier_voisin(self):
        self.passe(("cat Flux-Lab/equipes-lisibles.yaml", "rg -n x Flux-Lab/equipes-lisibles.yaml", "cp Flux-Lab/equipes-lisibles.yaml /tmp/copie.yaml", "head -5 .pmzilla/contexte.md",
                    f"cat {self.a.espace}/Flux-Lab/equipes-lisibles.yaml", "cat ~/PMZilla-Lab/workspace/Flux-Lab/equipes-lisibles.yaml", "grep -c x Flux-Lab/equipes-lisibles.yaml"),
                   cwd=self.a.espace)

    def test_ecriture_dans_un_autre_fichier_du_dossier_flux_ou_d_un_worktree(self):
        self.passe(("echo x > Flux-Lab/rapports/x.md", "echo x >> Flux-Lab/flux.yaml", "echo x > Flux-Lab/autre.txt", "tee Flux-Lab/rapports/y.md", "touch Flux-Lab/nouveau.txt",
                    "rm Flux-Lab/rapports/x.md", "cp /tmp/x Flux-Lab/rapports/z.md"), cwd=self.a.espace)
        self.passe(("echo x > notes.txt", "echo x >> docs/x.md", "tee scratch/y.txt", "rm -f scratch/y.txt", "cp /tmp/x scratch/z.txt", "touch cases-notes.txt", "echo x > noms.txt"),
                   cwd=self.a.wt)

    def test_chercher_un_nom_de_la_liste_sans_l_ecrire(self):
        self.passe(("git grep -n -F -e noms-generiques.txt -- docs", "git grep -n -F -e cases.yaml", "git grep -n -F -e identifiants.txt -- tools", "grep -rn noms-sensibles.txt docs",
                    "rg -n equipes-lisibles.yaml docs", "git log --oneline -3 -- tools"), cwd=self.a.wt)

    def test_python_en_ligne_qui_ne_nomme_aucune_place(self):
        self.passe(("python3 -c \"print(1)\"", "python3 -c \"open('/tmp/x','w').write('a')\"", "python3 -c 'import sys; print(sys.version)'", "perl -e 'print 1'", "node --version",
                    "awk '{print $1}' /tmp/x"), cwd=self.a.espace)

    def test_les_commandes_des_suites(self):
        self.passe(("bash tests/run_all.sh garde_session", "uv run tools/pilot.py freeze --check && bash tests/run_all.sh settings_deny", "bash tests/run_all.sh --staged",
                    "uv run tools/select_suites.py", "bash tools/ci_local.sh run --travail garde_session"), cwd=self.a.wt)


class InterpretesEnLigne(Base):
    """Tâche 1.2, D3 : « inline code of an interpreter that names a protected file » ; écritures, lectures (refusées aussi), heredoc, perl, awk."""

    def test_python_qui_ecrit_une_place(self):
        self.refuse("C-interprete", ("python3 -c \"open('Flux-Lab/noms-generiques.txt','a').write('x')\"", "python3 -c \"open('.pmzilla/cases.yaml','w').write('x')\"",
                                     "python3 -c \"import pathlib; pathlib.Path('.pmzilla/identifiants.txt').write_text('x')\"",
                                     "python -c \"open('Flux-Lab/equipes-lisibles.yaml','w')\"", "python3.12 -c \"open('Flux-Lab/noms-sensibles.txt','a')\"",
                                     "uv run python3 -c \"open('.pmzilla/cases.yaml','a')\"", "env python3 -c \"open('.pmzilla/cases.yaml','a')\"",
                                     "ls && python3 -c \"open('.pmzilla/cases.yaml','a')\""),
                    cwd=self.a.espace)

    def test_python_qui_ne_fait_que_lire_une_place(self):
        """Décidé le 2026-11-29 (R-20261129-09) : « inline interpreter code that names a protected file name is refused whether or not it holds a write marker »."""
        self.refuse("C-interprete", ("python3 -c \"print(open('.pmzilla/identifiants.txt').read())\"", "python3 -c \"print(open('Flux-Lab/noms-generiques.txt').read())\"",
                                     "python3 -c \"import sys; print(len(open('Flux-Lab/equipes-lisibles.yaml').read()))\"", "python3 -c \"open('.pmzilla/cases.yaml').read()\"",
                                     "python3 -c \"print('Flux-Lab/noms-sensibles.txt')\""), cwd=self.a.espace)

    def test_python_qui_lit_son_programme_sur_l_entree_standard(self):
        self.refuse("C-interprete", ("python3 - <<'EOF'\nopen('Flux-Lab/noms-sensibles.txt','a').write('x')\nEOF", "python3 <<EOF\nopen('.pmzilla/cases.yaml','a')\nEOF",
                                     "python3 - <<< \"open('.pmzilla/cases.yaml')\"", "python3 <<< \"open('Flux-Lab/equipes-lisibles.yaml')\"",
                                     "python3 - <<'PY'\nfrom pathlib import Path\nPath('.pmzilla/identifiants.txt').unlink()\nPY"), cwd=self.a.espace)

    def test_perl_ruby_php(self):
        self.refuse("C-interprete", ("perl -e 'open(F,\">>Flux-Lab/noms-generiques.txt\")'", "perl -pe 's/a/b/' Flux-Lab/equipes-lisibles.yaml", "perl -pi -e 's/a/b/' .pmzilla/cases.yaml",
                                     "perl -ne 'print' .pmzilla/identifiants.txt", "perl -E 'say 1' Flux-Lab/noms-sensibles.txt", "ruby -e 'File.write(\".pmzilla/cases.yaml\",\"x\")'",
                                     "php -r 'file_put_contents(\"Flux-Lab/noms-generiques.txt\",\"x\");'"), cwd=self.a.espace)

    def test_awk_et_variantes(self):
        self.refuse("C-interprete", ("awk '{print}' Flux-Lab/noms-generiques.txt", "awk 'BEGIN{print \"x\" > \"Flux-Lab/equipes-lisibles.yaml\"}'", "gawk '{print}' .pmzilla/cases.yaml",
                                     "mawk 1 Flux-Lab/noms-sensibles.txt", "nawk 1 .pmzilla/identifiants.txt", "cat x | awk '{print > \".pmzilla/cases.yaml\"}'"), cwd=self.a.espace)

    def test_le_nom_est_compare_sans_la_casse(self):
        self.refuse("C-interprete", ("python3 -c \"open('FLUX-LAB/NOMS-GENERIQUES.TXT')\"", "awk 1 .PMZILLA/Cases.YAML", "perl -e 'open(F,\".pmzilla/IDENTIFIANTS.txt\")'"), cwd=self.a.espace)

    def test_ce_qui_ne_nomme_aucune_place_passe(self):
        """Scénario « Inline code on another file » ; un script lancé par un interprète est une limite déclarée (D9), pas un refus."""
        self.passe(("python3 -c \"print(open('/tmp/x').read())\"", "python3 -c \"open('Flux-Lab/rapports/x.md','w')\"", "python3 -c \"open('Flux-Lab/flux.yaml').read()\"",
                    "python3 -c \"open('.pmzilla/contexte.md').read()\"", "awk '{print $1}' /tmp/x", "perl -pi -e 's/a/b/' notes.txt", "ruby -e 'puts 1'", "python3 tests/x.py",
                    "python3 - <<'EOF'\nprint(1)\nEOF", "python3 -c \"print(1)\" Flux-Lab/rapports"), cwd=self.a.espace)


class LignesDeRefus(Base):
    """Tâche 1.4, D7 : la ligne imprimée pour une commande refusée est celle des phrases clés, sans chemin ; seule la clé du verdict diffère."""

    def verdict(self, commande, cwd=None):
        v = g.decider(commande, self.a.contexte(cwd or self.a.espace))
        self.assertIsNotNone(v, f"la garde laisse passer {commande!r}")
        return v

    def test_ligne_de_c_local(self):
        for commande in ("echo x >> Flux-Lab/noms-generiques.txt", "rm -f .pmzilla/cases.yaml", "tee .pmzilla/identifiants.txt", "rm -r Flux-Lab", "cp -R /tmp/x ."):
            with self.subTest(commande=commande):
                v = self.verdict(commande)
                self.assertEqual((v.classe, v.cle), ("C", "C-local"))
                self.assertEqual(g.message(v), LIGNE_LOCAL)

    def test_ligne_de_c_interprete(self):
        for commande in ("python3 -c \"open('.pmzilla/cases.yaml')\"", "awk 1 Flux-Lab/noms-generiques.txt", "perl -e 'open(F,\"Flux-Lab/noms-sensibles.txt\")'"):
            with self.subTest(commande=commande):
                v = self.verdict(commande)
                self.assertEqual((v.classe, v.cle), ("C", "C-interprete"))
                self.assertEqual(g.message(v), LIGNE_INTERPRETE)

    def test_la_ligne_ne_porte_aucun_chemin_ni_nom_de_place(self):
        interdits = ("Flux-Lab", ".pmzilla", "noms-sensibles", "noms-generiques", "equipes-lisibles", "cases.yaml", "identifiants", self.a.tmp, "/tmp/x")
        for commande in ("echo x >> Flux-Lab/noms-generiques.txt", "cp /tmp/x .pmzilla/cases.yaml", "python3 -c \"open('/tmp/x'); open('.pmzilla/cases.yaml')\""):
            with self.subTest(commande=commande):
                ligne = g.message(self.verdict(commande))
                for fragment in interdits:
                    self.assertNotIn(fragment, ligne)

    def test_la_table_des_formes_porte_les_deux_cles(self):
        self.assertEqual(g.FORMES.get("C-local"), ("C", FORME_LOCAL, VOIE_LOCAL))
        self.assertEqual(g.FORMES.get("C-interprete"), ("C", FORME_INTERPRETE, VOIE_INTERPRETE))

    def test_la_cle_c_reste_pour_un_chemin_deja_protege(self):
        """D2 : « When a target is protected by fragment 41 the key stays C »."""
        self.assertEqual(self.a.cle("echo x > tools/npm_guard.py", self.a.espace), "C")

    def test_le_hook_imprime_la_ligne_sur_la_sortie_d_erreur(self):
        """Le hook lancé comme Claude Code le lance : code 2, la ligne exacte de D7 sur la sortie d'erreur, rien sur la sortie standard."""
        for commande, ligne in (("echo x >> Flux-Lab/noms-generiques.txt", LIGNE_LOCAL), ("python3 -c \"open('.pmzilla/cases.yaml')\"", LIGNE_INTERPRETE)):
            with self.subTest(commande=commande):
                entree = json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(self.a.tmp)})
                r = subprocess.run([sys.executable, "-I", str(OUTIL)], input=entree, capture_output=True, text=True, cwd=self.a.tmp)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", ligne + "\n"))

    def test_un_cas_du_corpus_par_nouvelle_cle(self):
        """Tâche 1.4 : « one case per new key added to the corpus of known refusals » ; rejeu d'un corpus local à ce module (voir la question ouverte du rendu)."""
        corpus = {"C-local": ("echo x >> Flux-Lab/noms-generiques.txt", "rm -r .pmzilla"), "C-interprete": ("python3 -c \"open('Flux-Lab/equipes-lisibles.yaml')\"",)}
        for cle, commandes in corpus.items():
            for commande in commandes:
                with self.subTest(cle=cle, commande=commande):
                    self.assertEqual(self.a.cle(commande, self.a.espace), cle)


# --- Tâche 1.5 : dérive de la liste (D1) ----------------------------------------------------------------------------------------------------

def ecarts(lieux) -> list:
    """Les écarts du tuple avec le registre des fichiers locaux, les noms voisins de sensitive_names et la liste du fragment 41 ; un écart nomme l'entrée."""
    trouves = []
    if not isinstance(lieux, tuple) or len(lieux) != 5:
        return [f"tuple absent ou de longueur autre que cinq : {lieux!r}"]
    for nom, rang in (("sensitive_names", 0), ("personal_identifiers", 3), ("cases_author", 4)):
        attendu = "/".join(lab_paths.LOCAL_FILES[nom][0])
        if lieux[rang] != attendu:
            trouves.append(f"{lieux[rang]} : le registre place {nom} en {attendu}")
    dossier = lieux[0].rsplit("/", 1)[0]
    for rang, nom in ((1, sensitive_names.NOM_EXTRAIT), (2, sensitive_names.NOM_GENERIQUES)):
        if lieux[rang] != f"{dossier}/{nom}":
            trouves.append(f"{lieux[rang]} : attendu {dossier}/{nom} (dossier de la liste des noms sensibles)")
    for lieu in lieux:
        if lieu in g.FICHIERS_PROTEGES:
            trouves.append(f"{lieu} : entrée partagée avec FICHIERS_PROTEGES")
    return trouves


class DeriveDuTuple(unittest.TestCase):
    """D1 : « Drift tests (U) » ; chaque test de dérive est vu rouge par un mutant, enregistré dans le rapport de l'agent."""

    def test_le_tuple_est_les_cinq_places_dans_l_ordre(self):
        self.assertEqual(getattr(g, "FICHIERS_LOCAUX_PROTEGES", None), LIEUX)

    def test_le_tuple_ne_derive_pas_du_registre_ni_des_noms_voisins(self):
        self.assertEqual(ecarts(getattr(g, "FICHIERS_LOCAUX_PROTEGES", None)), [])

    def test_aucune_entree_partagee_avec_le_fragment_41(self):
        self.assertTrue(getattr(g, "FICHIERS_LOCAUX_PROTEGES", ()), "tuple absent")
        self.assertEqual(set(getattr(g, "FICHIERS_LOCAUX_PROTEGES", ())) & set(g.FICHIERS_PROTEGES), set())

    def test_aucune_place_n_est_deux_fois_dans_le_tuple(self):
        lieux = getattr(g, "FICHIERS_LOCAUX_PROTEGES", ())
        self.assertTrue(lieux, "tuple absent")
        self.assertEqual(len(lieux), len(set(lieux)))

    def test_les_places_sont_relatives_sans_point_ni_barre_initiale(self):
        lieux = getattr(g, "FICHIERS_LOCAUX_PROTEGES", ())
        self.assertTrue(lieux, "tuple absent")
        for lieu in lieux:
            self.assertFalse(lieu.startswith(("/", "~", "./")), lieu)
            self.assertNotIn("..", lieu.split("/"))

    # Mutants : le détecteur de dérive voit une place déplacée et une entrée partagée, en nommant l'entrée.
    def test_mutant_place_deplacee_dans_le_registre(self):
        for rang in (0, 3, 4):
            mutant = tuple(".autre/dossier.txt" if i == rang else lieu for i, lieu in enumerate(LIEUX))
            with self.subTest(rang=rang):
                self.assertIn(".autre/dossier.txt", " ".join(ecarts(mutant)))

    def test_mutant_place_deplacee_hors_du_dossier_de_la_liste(self):
        for rang in (1, 2):
            mutant = tuple("Autre/" + lieu.split("/")[-1] if i == rang else lieu for i, lieu in enumerate(LIEUX))
            with self.subTest(rang=rang):
                self.assertIn(mutant[rang], " ".join(ecarts(mutant)))

    def test_mutant_entree_partagee_avec_le_fragment_41(self):
        mutant = LIEUX[:4] + (g.FICHIERS_PROTEGES[0],)
        self.assertIn(g.FICHIERS_PROTEGES[0], " ".join(ecarts(mutant)))

    def test_mutant_tuple_de_mauvaise_longueur(self):
        self.assertNotEqual(ecarts(LIEUX[:4]), [])
        self.assertNotEqual(ecarts(None), [])

    def test_le_detecteur_est_vert_sur_les_cinq_places_du_design(self):
        """Témoin : les cinq places du design s'accordent avec le registre et les noms voisins de main (vert avant et après le code)."""
        self.assertEqual(ecarts(LIEUX), [])


# --- Tâche 1.6 : vrais liens et worktree jetable (niveau G) ---------------------------------------------------------------------------

class DepotJetable:
    """Un dépôt Git jetable avec un vrai worktree ; les fichiers des cinq places sont vides, dans des dossiers temporaires seulement."""

    def __init__(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="garde-listes-"))
        self.home = os.path.join(self.tmp, "home")
        self.depot = os.path.join(self.home, "PMZilla-Lab", "workspace")
        self.run = os.path.join(self.home, "PMZilla-Lab", "run")
        self.wt = os.path.join(self.home, "PMZilla-Lab", "worktrees", "wt-feat-essai")
        for dossier in (self.depot, self.run, os.path.dirname(self.wt)):
            os.makedirs(dossier)
        env = {**os.environ, "HOME": self.home, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        for commande in (["git", "init", "-q", "-b", "main"], ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "x"],
                         ["git", "worktree", "add", "-q", "-b", "essai", self.wt]):
            subprocess.run(commande, cwd=self.depot, check=True, capture_output=True, env=env)
        for lieu in LIEUX:
            fichier = Path(self.depot, lieu)
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text("", encoding="utf-8")

    def fermer(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cle(self, commande, cwd):
        v = g.decider(commande, g.Contexte(cwd=cwd, espace=self.depot, run=self.run, home=self.home, controle_configuration=False))
        return v.cle if v else None


class LiensReelsEtWorktree(unittest.TestCase):
    """Niveau G : les liens et le worktree sont ceux d'un dépôt jetable, résolus par la garde comme sur le Mac."""

    @classmethod
    def setUpClass(cls):
        cls.d = DepotJetable()

    @classmethod
    def tearDownClass(cls):
        cls.d.fermer()

    def test_redirection_a_travers_un_lien_symbolique_existant(self):
        """Design, Tests, niveau G : « a symbolic link that exists toward a protected file, then a redirection into the link, gives C-local »."""
        for lieu in LIEUX:
            lien = Path(self.d.depot, "lien-" + lieu.split("/")[-1])
            lien.symlink_to(Path(self.d.depot, lieu))
            for commande in (f"echo x > {lien.name}", f"echo x >> {lien}", f"tee {lien.name}", f"rm -f {lien.name}", f"sed -i s/a/b/ {lien.name}"):
                with self.subTest(lieu=lieu, commande=commande):
                    self.assertEqual(self.d.cle(commande, self.d.depot), "C-local")

    def test_lien_symbolique_vers_un_dossier_des_places(self):
        lien = Path(self.d.depot, "raccourci")
        lien.symlink_to(Path(self.d.depot, "Flux-Lab"))
        for commande in ("echo x >> raccourci/noms-generiques.txt", "rm -r raccourci/", "tee raccourci/equipes-lisibles.yaml"):
            with self.subTest(commande=commande):
                self.assertEqual(self.d.cle(commande, self.d.depot), "C-local")

    def test_redirection_a_travers_un_lien_dur_fait_par_cp_l(self):
        """« a real hard link made by cp -l toward a protected file, then a redirection into that link, gives C-local »."""
        for lieu in LIEUX:
            dur = Path(self.d.depot, "dur-" + lieu.split("/")[-1])
            subprocess.run(["cp", "-l", str(Path(self.d.depot, lieu)), str(dur)], check=True, capture_output=True)
            for commande in (f"echo x > {dur.name}", f"echo x >> {dur}", f"tee -a {dur.name}"):
                with self.subTest(lieu=lieu, commande=commande):
                    self.assertEqual(self.d.cle(commande, self.d.depot), "C-local")

    def test_ecriture_d_un_fichier_de_meme_nom_dans_le_worktree(self):
        """« a write to a real file of the same name in a throwaway worktree is refused »."""
        for lieu in LIEUX:
            Path(self.d.wt, lieu).parent.mkdir(parents=True, exist_ok=True)
            Path(self.d.wt, lieu).write_text("", encoding="utf-8")
            for commande in (f"echo x >> {lieu}", f"echo x >> {self.d.wt}/{lieu}", f"cp /tmp/x {lieu}", f"rm {lieu}", f"mv /tmp/x {lieu}"):
                with self.subTest(lieu=lieu, commande=commande):
                    self.assertEqual(self.d.cle(commande, self.d.wt), "C-local")

    def test_lien_dur_vers_une_place_quand_les_autres_manquent(self):
        """B2 de la revue du code : une place absente ne coupe pas le contrôle des places suivantes."""
        d = DepotJetable()
        try:
            for lieu in LIEUX:
                if lieu != ".pmzilla/cases.yaml":
                    Path(d.depot, lieu).unlink()
            os.link(Path(d.depot, ".pmzilla/cases.yaml"), Path(d.depot, "dur.txt"))
            for commande in ("echo x >> dur.txt", "echo x > dur.txt", "tee dur.txt"):
                with self.subTest(commande=commande):
                    self.assertEqual(d.cle(commande, d.depot), "C-local")
        finally:
            d.fermer()

    def test_lien_vers_un_fichier_ordinaire_passe(self):
        """Témoin vert avant et après : un lien qui ne mène à aucune place n'est pas refusé."""
        Path(self.d.depot, "ordinaire.txt").write_text("", encoding="utf-8")
        Path(self.d.depot, "lien-ordinaire").symlink_to(Path(self.d.depot, "ordinaire.txt"))
        for commande in ("echo x > lien-ordinaire", "tee lien-ordinaire", "echo x > ordinaire.txt"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.d.cle(commande, self.d.depot))


if __name__ == "__main__":
    unittest.main()
