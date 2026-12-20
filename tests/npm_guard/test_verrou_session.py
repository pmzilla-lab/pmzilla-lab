"""Verrou npm modifié : résolution, contrôle et audit par la session (R-20261118-17 point 2, R-20261118-36). Aucun test ne lance npm, node ni le
réseau : l'exécuteur de npm est un faux qui note ses appels ; les seules commandes réelles sont des commandes Git sur des dossiers temporaires.

Décision testée : un verrou modifié est contrôlé puis audité par la session (`npm audit --package-lock-only`, après une résolution facultative par
`npm install --package-lock-only --ignore-scripts`) quand (1) le worktree est un worktree lié propre, sans fin en cours, (2) les dépendances directes
et leurs bornes sont celles d'origin/main, (3) chaque dépendance directe est installée dans sa borne déclarée, (4) aucun paquet ne change de version
majeure, (5) toute entrée nouvelle ou modifiée vient de https://registry.npmjs.org/ avec son intégrité, sans alias, sans lien nouveau, (6) l'audit
ne signale aucune vulnérabilité haute ni critique. Les contrôles précèdent tout npm ; la session n'installe rien sur le Mac (aucun `npm ci`, aucun
`npm install` sans `--package-lock-only`) ; une lecture impossible refuse (fermé par défaut).

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/npm_guard -q -f
"""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_npm_ci import AvecDepot, RACINE, git  # noqa: E402
import npm_ci_conditions  # noqa: E402
import npm_verrou_session as nvs  # noqa: E402

DEPENDANCES = {"typescript": "7.0.2", "left": "^1.2.0"}
PAQUET_DEP = json.dumps({"name": "mothra", "private": True, "devDependencies": DEPENDANCES}, indent=2) + "\n"
VERROU_BASE = {
    "name": "mothra", "lockfileVersion": 3, "packages": {
        "": {"name": "mothra", "devDependencies": dict(DEPENDANCES)},
        "node_modules/typescript": {"version": "7.0.2"},
        "node_modules/left": {"version": "1.2.3"},
        "node_modules/trans": {"version": "2.0.0"},
    },
}
AUDIT_PROPRE = json.dumps({"metadata": {"vulnerabilities": {"info": 0, "low": 1, "moderate": 2, "high": 0, "critical": 0, "total": 3}}})
REGISTRE = "https://registry.npmjs.org/"


def reg(nom, version, **autres):
    """Le contenu d'une entrée de verrou telle que npm l'écrit : version, source du registre et intégrité."""
    court = nom.rsplit("/", 1)[-1]   # un paquet à portée @a/b a pour archive @a/b/-/b-<version>.tgz
    entree = {"version": version, "resolved": f"{REGISTRE}{nom}/-/{court}-{version}.tgz", "integrity": "sha512-" + nom + version}
    entree.update(autres)
    return entree


def audit_avec(haut=0, critique=0):
    return json.dumps({"metadata": {"vulnerabilities": {"high": haut, "critical": critique, "total": haut + critique}}})


class FauxNpm:
    """Exécuteur de npm de remplacement : note (arguments, dossier) de chaque appel et rend les réponses données."""

    def __init__(self, audit=(0, AUDIT_PROPRE), resolution=(0, "")):
        self.appels, self.audit, self.resolution = [], audit, resolution

    def __call__(self, arguments, dossier, delai):
        self.appels.append((list(arguments), str(dossier)))
        return self.audit if arguments[1] == "audit" else self.resolution

    def sous_commandes(self):
        return [a[0][1] for a in self.appels]


class AvecVerrou(AvecDepot):
    def setUp(self):
        super().setUp()
        self.depot.ecrire(self.depot.repo, "mothra/package.json", PAQUET_DEP)
        self.depot.ecrire(self.depot.repo, "mothra/package-lock.json", json.dumps(VERROU_BASE, indent=2) + "\n")
        self.depot.valider(self.depot.repo, "dépendances")
        git(self.depot.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.wt = self.depot.nouveau_worktree("wt-feat-verrou", "feat/verrou")
        self.mothra = self.wt / "mothra"

    def verrou_modifie(self, modification):
        verrou = copy.deepcopy(VERROU_BASE)
        modification(verrou["packages"])
        self.depot.ecrire(self.wt, "mothra/package-lock.json", json.dumps(verrou, indent=2) + "\n")
        self.depot.valider(self.wt, "verrou")

    def installer(self, faux=None, dossier=None, env=None, resoudre=False):
        faux = faux or FauxNpm()
        code, texte = nvs.installer(dossier or self.mothra, worktrees=self.depot.worktrees, executeur=faux, env={} if env is None else env,
                                    resoudre=resoudre)
        return code, texte, faux

    def refuse(self, faux, texte, code, *morceaux):
        self.assertEqual(code, 2, texte)
        self.assertEqual(faux.appels, [], "un refus des contrôles ne lance aucun npm")
        for morceau in morceaux:
            self.assertIn(morceau, texte)
        self.assertTrue(texte.startswith("npm verrou : refusé : "), texte)
        self.assertTrue(texte.endswith("remonte à l'auteur."), texte)
        self.assertEqual(texte.count("\n"), 0)


class Permis(AvecVerrou):
    def test_verrou_modifie_dans_les_bornes_et_audit_propre(self):
        def modifier(p):
            p["node_modules/left"] = reg("left", "1.4.0")   # dans ^1.2.0, même majeure
            p["node_modules/trans"] = reg("trans", "2.3.1")
            p["node_modules/nouveau"] = reg("nouveau", "0.1.0")   # nouveau paquet transitif du registre : permis
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.assertEqual((code, texte), (0, "npm verrou : verrou contrôlé et audité, aucune vulnérabilité haute ou critique."))
        self.assertEqual(faux.appels, [(["npm", "audit", "--json", "--package-lock-only"], str(self.mothra))])

    def test_aucune_installation_sur_le_mac(self):
        """Aucun `npm ci`, aucun `npm install` sans --package-lock-only, aucun forçage, aucun script : seuls `audit` et `install --package-lock-only`
        sont lancés, tous deux sans écrire de node_modules."""
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))
        for resoudre in (False, True):
            with self.subTest(resoudre=resoudre):
                _, _, faux = self.installer(resoudre=resoudre)
                self.assertTrue(faux.appels)
                for arguments, _dossier in faux.appels:
                    self.assertIn("--package-lock-only", arguments)
                    self.assertNotEqual(arguments[1], "ci")
                    self.assertIn(arguments[1], ("audit", "install"))
                    self.assertNotIn("--force", arguments)
                    self.assertNotIn("-f", arguments)
                    if arguments[1] == "install":
                        self.assertIn("--ignore-scripts", arguments)

    def test_la_resolution_est_facultative_et_vient_avant_l_audit(self):
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))
        _, _, faux = self.installer()
        self.assertEqual(faux.sous_commandes(), ["audit"])
        _, _, faux = self.installer(resoudre=True)
        self.assertEqual(faux.sous_commandes(), ["install", "audit"])
        self.assertEqual(faux.appels[0][0], ["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"])

    def test_verrou_identique_est_aussi_audite(self):
        code, _, faux = self.installer()
        self.assertEqual(code, 0)
        self.assertEqual(faux.sous_commandes(), ["audit"])

    def test_audit_avec_vulnerabilites_basses_et_moderees_est_permis(self):
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))
        code, _, _ = self.installer(FauxNpm(audit=(1, AUDIT_PROPRE)))   # npm audit rend 1 quand il trouve des vulnérabilités
        self.assertEqual(code, 0)

    def test_resolution_en_echec(self):
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))
        code, texte, faux = self.installer(FauxNpm(resolution=(1, "")), resoudre=True)
        self.assertEqual(code, 2)
        self.assertEqual(faux.sous_commandes(), ["install"], "l'audit n'est pas lancé après une résolution en échec")
        self.assertIn("npm install --package-lock-only en échec (code 1)", texte)

    def test_la_resolution_est_controlee_apres_coup(self):
        """Le verrou que la résolution a écrit est contrôlé comme les autres : ici elle ajoute une source hors du registre."""
        verrou = os.path.join(str(self.wt), "mothra", "package-lock.json")

        def resoudre(arguments, dossier, delai):
            if arguments[1] == "install":
                contenu = copy.deepcopy(VERROU_BASE)
                contenu["packages"]["node_modules/trans"] = reg("trans", "2.0.0", resolved="https://evil.example/trans.tgz")
                Path(verrou).write_text(json.dumps(contenu, indent=2) + "\n", encoding="utf-8")
            return 0, AUDIT_PROPRE
        appels = []

        def executeur(arguments, dossier, delai):
            appels.append(arguments[1])
            return resoudre(arguments, dossier, delai)
        code, texte = nvs.installer(self.mothra, worktrees=self.depot.worktrees, executeur=executeur, env={}, resoudre=True)
        self.assertEqual(code, 2, texte)
        self.assertEqual(appels, ["install"], "refusé avant l'audit")
        self.assertIn("source ou intégrité hors du registre npm : node_modules/trans", texte)


class RefusDesBornes(AvecVerrou):
    def test_nouvelle_dependance_directe_dans_le_verrou(self):
        def modifier(p):
            p[""]["devDependencies"]["nouvelle"] = "1.0.0"
            p["node_modules/nouvelle"] = reg("nouvelle", "1.0.0")
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "nouvelle dépendance directe ou borne déclarée modifiée : nouvelle")

    def test_nouvelle_dependance_directe_avec_son_package_json(self):
        self.depot.ecrire(self.wt, "mothra/package.json", PAQUET_DEP.replace('"left"', '"nouvelle": "1.0.0",\n    "left"'))
        def modifier(p):
            p[""]["devDependencies"]["nouvelle"] = "1.0.0"
            p["node_modules/nouvelle"] = reg("nouvelle", "1.0.0")
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "package.json différent de origin/main : mothra/package.json")

    def test_nouvelle_dependance_directe_d_un_espace_de_travail(self):
        verrou = copy.deepcopy(VERROU_BASE)
        verrou["packages"]["serveur"] = {"name": "serveur", "dependencies": {"express": "4.0.0"}}
        verrou["packages"]["node_modules/express"] = reg("express", "4.0.0")
        self.depot.ecrire(self.wt, "mothra/package-lock.json", json.dumps(verrou) + "\n")
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "nouvelle dépendance directe ou borne déclarée modifiée : express")

    def test_borne_declaree_elargie_est_une_borne_modifiee(self):
        self.verrou_modifie(lambda p: p[""]["devDependencies"].update(left="^1.0.0"))
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "borne déclarée modifiée : left")

    def test_dependance_directe_retiree(self):
        def modifier(p):
            del p[""]["devDependencies"]["left"]
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "nouvelle dépendance directe ou borne déclarée modifiée : left")

    def test_montee_de_version_majeure_d_un_paquet_transitif(self):
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "3.0.0")))
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "montée de version majeure : node_modules/trans (2 vers 3)")

    def test_montee_de_version_majeure_d_une_dependance_directe_hors_borne(self):
        self.verrou_modifie(lambda p: p["node_modules/left"].update(reg("left", "2.0.0")))   # la borne ^1.2.0 la refuse aussi
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "montée de version majeure : node_modules/left (1 vers 2)", "version hors de la borne déclarée : left")

    def test_dependance_directe_hors_borne_sans_changement_de_majeure(self):
        self.verrou_modifie(lambda p: p["node_modules/left"].update(reg("left", "1.1.9")))   # sous ^1.2.0
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "version hors de la borne déclarée : left")

    def test_dependance_directe_absente_du_verrou(self):
        def modifier(p):
            del p["node_modules/left"]
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "dépendance directe absente du verrou : left")

    def test_optional_dependency_presente_hors_borne_refusee(self):
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"][""]["optionalDependencies"] = {"opt": "^1.0.0"}
        origine["packages"]["node_modules/opt"] = reg("opt", "1.0.1")
        modifie = copy.deepcopy(origine)
        modifie["packages"]["node_modules/opt"] = reg("opt", "1.0.0-rc.1")   # une préversion sort de ^1.0.0
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [("borne", "opt")])

    def test_borne_illisible_refuse(self):
        """La borne est celle d'origin/main : si elle y est illisible, le verrou modifié reste refusé (fermé par défaut)."""
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"][""]["devDependencies"]["left"] = "latest"
        modifie = copy.deepcopy(origine)
        modifie["packages"]["node_modules/trans"] = reg("trans", "2.1.0")
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [("borne-illisible", "left")])

    def test_entree_sans_version_est_une_version_illisible(self):
        origine = copy.deepcopy(VERROU_BASE)
        modifie = copy.deepcopy(origine)
        del modifie["packages"]["node_modules/left"]["version"]
        self.assertIn(("version-illisible", "left"), nvs.refus_du_verrou(modifie["packages"], origine["packages"]))

    def test_section_de_dependances_qui_n_est_pas_un_objet(self):
        origine = copy.deepcopy(VERROU_BASE)
        modifie = copy.deepcopy(origine)
        modifie["packages"][""]["devDependencies"] = ["left"]
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [("verrou-illisible", "")])

    def test_les_controles_precedent_tout_npm(self):
        self.verrou_modifie(lambda p: p["node_modules/left"].update(reg("left", "1.1.0")))
        _, _, faux = self.installer()
        self.assertEqual(faux.appels, [])


class MajeuresParNom(unittest.TestCase):
    def refus(self, modifier):
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"]["node_modules/a"] = reg("a", "1.2.0")
        origine["packages"]["node_modules/b"] = reg("b", "1.0.0")
        modifie = copy.deepcopy(origine)
        modifier(modifie["packages"])
        return nvs.refus_du_verrou(modifie["packages"], origine["packages"])

    def test_paquet_deplace_en_majeure_suivante(self):
        def modifier(p):
            del p["node_modules/a"]
            p["node_modules/b/node_modules/a"] = reg("a", "2.0.0")   # l'ancien chemin disparaît, le nouveau est « nouveau » par chemin
        self.assertEqual([c for c, _ in self.refus(modifier)], ["majeure"])

    def test_paquet_deplace_dans_la_meme_majeure_est_permis(self):
        def modifier(p):
            del p["node_modules/a"]
            p["node_modules/b/node_modules/a"] = reg("a", "1.3.0")
        self.assertEqual(self.refus(modifier), [])

    def test_nouvelle_copie_d_une_autre_majeure(self):
        def modifier(p):
            p["node_modules/b/node_modules/a"] = reg("a", "3.0.0")
        self.assertEqual([c for c, _ in self.refus(modifier)], ["majeure"])

    def test_zero_y_est_une_majeure_sur_y(self):
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"]["node_modules/z"] = reg("z", "0.2.3")
        modifie = copy.deepcopy(origine)
        modifie["packages"]["node_modules/z"] = reg("z", "0.3.0")
        resultat = nvs.refus_du_verrou(modifie["packages"], origine["packages"])
        self.assertEqual(resultat, [("majeure", "node_modules/z (0.2 vers 0.3)")])
        modifie["packages"]["node_modules/z"] = reg("z", "0.2.9")   # même 0.2 : permis
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [])

    def test_nom_nouveau_n_est_pas_une_montee(self):
        def modifier(p):
            p["node_modules/inconnu"] = reg("inconnu", "5.0.0")
        self.assertEqual(self.refus(modifier), [])


class RefusDeLaSource(AvecVerrou):
    """B1 : la source et le contenu d'un paquet sont comparés, pas seulement sa version."""

    def refus_de(self, modifier, *morceaux):
        self.verrou_modifie(modifier)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, *morceaux)

    def test_resolved_hors_du_registre_a_version_egale(self):
        self.refus_de(lambda p: p["node_modules/trans"].update(resolved="https://evil.example/trans-2.0.0.tgz", integrity="sha512-x"),
                      "source ou intégrité hors du registre npm : node_modules/trans")

    def test_resolved_http_refuse(self):
        self.refus_de(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0", resolved="http://registry.npmjs.org/trans/-/trans-2.1.0.tgz")),
                      "source ou intégrité hors du registre npm : node_modules/trans")

    def test_resolved_git_refuse(self):
        self.refus_de(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0", resolved="git+ssh://git@example.invalid/trans.git#abc")),
                      "source ou intégrité hors du registre npm : node_modules/trans")

    def test_resolved_d_un_autre_hote_dont_le_nom_commence_pareil(self):
        self.refus_de(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0", resolved="https://registry.npmjs.org.evil.example/trans.tgz")),
                      "source ou intégrité hors du registre npm : node_modules/trans")

    def test_integrite_absente_d_une_entree_modifiee(self):
        def modifier(p):
            p["node_modules/trans"] = {"version": "2.1.0", "resolved": REGISTRE + "trans/-/trans-2.1.0.tgz"}
        self.refus_de(modifier, "source ou intégrité hors du registre npm : node_modules/trans")

    def test_integrite_changee_pour_une_meme_version(self):
        def modifier(p):
            p["node_modules/trans"] = reg("trans", "2.0.0")   # l'origine n'a ni source ni intégrité : tout ajout à version égale est un écart
            p["node_modules/left"] = reg("left", "1.2.3")
        self.refus_de(modifier, "contenu modifié à version égale : node_modules/left", "node_modules/trans")

    def test_integrite_changee_quand_l_origine_en_a_une(self):
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"]["node_modules/trans"] = reg("trans", "2.0.0")
        modifie = copy.deepcopy(origine)
        modifie["packages"]["node_modules/trans"]["integrity"] = "sha512-autre"
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [("contenu", "node_modules/trans")])

    def test_transitif_nouveau_hors_du_registre(self):
        self.refus_de(lambda p: p.update({"node_modules/nouveau": reg("nouveau", "1.0.0", resolved="https://evil.example/n.tgz")}),
                      "source ou intégrité hors du registre npm : node_modules/nouveau")

    def test_transitif_nouveau_sans_source(self):
        self.refus_de(lambda p: p.update({"node_modules/nouveau": {"version": "1.0.0"}}),
                      "source ou intégrité hors du registre npm : node_modules/nouveau")

    def test_alias_npm(self):
        self.refus_de(lambda p: p["node_modules/trans"].update(reg("trans", "2.0.0", name="autre")), "alias de paquet : node_modules/trans")

    def test_alias_d_un_paquet_a_portee(self):
        self.refus_de(lambda p: p.update({"node_modules/@s/x": reg("@s/x", "1.0.0", name="@s/y")}), "alias de paquet : node_modules/@s/x")

    def test_nom_egal_a_la_cle_n_est_pas_un_alias(self):
        def modifier(p):
            p["node_modules/@s/x"] = reg("@s/x", "1.0.0", name="@s/x")
        self.verrou_modifie(modifier)
        code, _, _ = self.installer()
        self.assertEqual(code, 0)

    def test_nouveau_lien(self):
        self.refus_de(lambda p: p.update({"node_modules/ext": {"resolved": "../../ailleurs", "link": True}}),
                      "lien d'espace de travail nouveau ou modifié : node_modules/ext")

    def test_lien_dont_la_cible_change(self):
        origine = copy.deepcopy(VERROU_BASE)
        origine["packages"]["node_modules/front"] = {"resolved": "front", "link": True}
        modifie = copy.deepcopy(origine)
        modifie["packages"]["node_modules/front"]["resolved"] = "../autre"
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [("lien", "node_modules/front")])
        modifie["packages"]["node_modules/front"]["resolved"] = "front"   # inchangé : permis
        self.assertEqual(nvs.refus_du_verrou(modifie["packages"], origine["packages"]), [])

    def test_entree_inchangee_n_est_pas_reexaminee(self):
        """Les entrées d'origin/main restent la référence : seule une entrée nouvelle ou modifiée est contrôlée."""
        self.verrou_modifie(lambda p: p["node_modules/left"].update(reg("left", "1.4.0")))
        code, _, _ = self.installer()
        self.assertEqual(code, 0)


class RefusDeLArchive(AvecVerrou):
    """C1 : l'archive d'une entrée nouvelle ou modifiée est exactement celle du paquet et de la version que le verrou annonce (nom lu de `name`,
    sinon de la clé), pas n'importe quelle archive du registre. R8 : la version d'une entrée nouvelle est lue. R9 : une clé nouvelle hors de
    node_modules est refusée."""

    def refus(self, modifier):
        origine = copy.deepcopy(VERROU_BASE)
        modifie = copy.deepcopy(origine)
        modifier(modifie["packages"])
        return nvs.refus_du_verrou(modifie["packages"], origine["packages"])

    def test_archive_d_un_autre_paquet_du_registre(self):
        """Le cas de la revue : la clé dit `left` en 1.4.0, l'archive et son intégrité sont celles d'un autre paquet."""
        def modifier(p):
            p["node_modules/left"] = reg("left", "1.4.0", resolved=REGISTRE + "autre/-/autre-9.9.9.tgz", integrity="sha512-autre")
        self.assertEqual(self.refus(modifier), [("archive", "node_modules/left")])

    def test_archive_d_un_autre_paquet_pour_un_transitif_nouveau(self):
        self.assertEqual(self.refus(lambda p: p.update({"node_modules/neuf": reg("neuf", "1.0.0", resolved=REGISTRE + "autre/-/autre-1.0.0.tgz")})),
                         [("archive", "node_modules/neuf")])

    def test_archive_d_une_autre_version_que_celle_du_verrou(self):
        def modifier(p):
            p["node_modules/left"] = reg("left", "1.4.0", resolved=REGISTRE + "left/-/left-1.3.0.tgz")
        self.assertEqual(self.refus(modifier), [("archive", "node_modules/left")])

    def test_archive_d_un_paquet_a_portee(self):
        self.assertEqual(self.refus(lambda p: p.update({"node_modules/@s/x": reg("@s/x", "1.0.0")})), [])   # @s/x/-/x-1.0.0.tgz
        mauvaises = ("@s/x/-/@s/x-1.0.0.tgz", "x/-/x-1.0.0.tgz", "@s/y/-/y-1.0.0.tgz", "@s/x/-/x-1.0.1.tgz")
        for chemin in mauvaises:
            with self.subTest(chemin=chemin):
                refus = self.refus(lambda p: p.update({"node_modules/@s/x": reg("@s/x", "1.0.0", resolved=REGISTRE + chemin)}))
                self.assertEqual(refus, [("archive", "node_modules/@s/x")])

    def test_archive_avec_des_points_ou_un_pourcentage_dans_le_chemin(self):
        for chemin in ("../left/-/left-1.4.0.tgz", "left/../left/-/left-1.4.0.tgz", "%2e%2e/left/-/left-1.4.0.tgz",
                       "left/-/%6ceft-1.4.0.tgz", "left/-/left-1.4.0.tgz/../left-1.4.0.tgz"):
            with self.subTest(chemin=chemin):
                refus = self.refus(lambda p: p.update({"node_modules/left": reg("left", "1.4.0", resolved=REGISTRE + chemin)}))
                self.assertEqual(refus, [("archive", "node_modules/left")])

    def test_archive_avec_requete_fragment_ou_suite(self):
        base = REGISTRE + "left/-/left-1.4.0.tgz"
        for resolue in (base + "?x=1", base + "#frag", base + "/", base + " ", " " + base, base.replace("https://", "https://u@")):
            with self.subTest(resolue=resolue):
                refus = self.refus(lambda p: p.update({"node_modules/left": reg("left", "1.4.0", resolved=resolue)}))
                self.assertEqual([c for c, _ in refus], ["source" if not resolue.startswith(REGISTRE) else "archive"])

    def test_nom_de_paquet_qui_n_est_pas_un_nom_est_refuse(self):
        for cle in ("node_modules/%2e%2e", "node_modules/a b", "node_modules/@s", "node_modules/@s/x/y", "node_modules/.."):
            with self.subTest(cle=cle):
                refus = self.refus(lambda p: p.update({cle: {"version": "1.0.0", "resolved": REGISTRE + "x/-/x-1.0.0.tgz", "integrity": "sha512-x"}}))
                self.assertTrue(refus, cle)

    def test_cle_qui_n_est_pas_un_nom_avec_l_archive_que_son_nom_produirait(self):
        """C1bis : la clé fait remonter l'URL attendue hors du paquet (« x/../autre ») ; seule la règle du nom (_NOM) la refuse."""
        for cle in ("node_modules/x/../autre", "node_modules/x/%2e%2e/autre", "node_modules/%2e%2e", "node_modules/a b", "node_modules/@s",
                    "node_modules/@s/x/y", "node_modules/.."):
            with self.subTest(cle=cle):
                nom = cle[len("node_modules/"):]
                archive = REGISTRE + nom + "/-/" + nom.rsplit("/", 1)[-1] + "-1.0.0.tgz"
                refus = self.refus(lambda p: p.update({cle: {"version": "1.0.0", "resolved": archive, "integrity": "sha512-x"}}))
                self.assertEqual(refus, [("archive", cle)])

    def test_cle_d_origin_dont_la_valeur_n_est_plus_un_objet_est_refusee(self):
        for chemin in ("node_modules/trans", "node_modules/left"):
            for valeur in ("texte", None, 3, ["x"]):
                with self.subTest(chemin=chemin, valeur=valeur):
                    # une dépendance directe à None est aussi « absente » : le refus de la clé s'y ajoute
                    self.assertIn(("cle", chemin), self.refus(lambda p: p.update({chemin: valeur})))

    def test_archive_exacte_d_une_entree_nouvelle_ou_modifiee_est_permise(self):
        def modifier(p):
            p["node_modules/left"] = reg("left", "1.4.0")
            p["node_modules/neuf"] = reg("neuf", "0.1.0-rc.1+build.5")
            p["node_modules/@s/x"] = reg("@s/x", "1.0.0")
        self.assertEqual(self.refus(modifier), [])

    def test_version_illisible_d_un_transitif_nouveau(self):
        """R8 : `_refus_des_majeures` saute un nom inconnu d'origin avant de lire sa version : elle est lue quand même."""
        for version in ("latest", "1.0", "", None, 3):
            with self.subTest(version=version):
                def modifier(p):
                    p["node_modules/neuf"] = {"resolved": REGISTRE + "neuf/-/neuf-1.0.0.tgz", "integrity": "sha512-n"}
                    if version is not None:
                        p["node_modules/neuf"]["version"] = version
                self.assertEqual(self.refus(modifier), [("version-illisible", "node_modules/neuf")])

    def test_cle_nouvelle_hors_de_node_modules_refusee(self):
        for cle, entree in (("serveur", {"name": "serveur"}), ("vendor/x", reg("x", "1.0.0")), ("autre", "texte"), ("x", None)):
            with self.subTest(cle=cle):
                self.assertEqual(self.refus(lambda p: p.update({cle: entree})), [("cle", cle)])

    def test_cle_nouvelle_sous_un_node_modules_imbrique_est_permise(self):
        self.assertEqual(self.refus(lambda p: p.update({"serveur/node_modules/x": reg("x", "1.0.0")})), [])

    def test_de_bout_en_bout_sans_aucun_npm(self):
        self.verrou_modifie(lambda p: p.update({"node_modules/left": reg("left", "1.4.0", resolved=REGISTRE + "autre/-/autre-9.9.9.tgz")}))
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "archive différente de celle du paquet et de la version annoncés : node_modules/left")

    def test_phrases_des_codes_nouveaux(self):
        self.assertEqual(nvs.message([("archive", "node_modules/left")]),
                         "npm verrou : refusé : archive différente de celle du paquet et de la version annoncés : node_modules/left; remonte à l'auteur.")
        self.assertEqual(nvs.message([("cle", "vendor/x")]), "npm verrou : refusé : entrée nouvelle hors de node_modules : vendor/x; remonte à l'auteur.")


class RefusFermeParDefaut(AvecVerrou):
    def test_verrou_modifie_illisible(self):
        self.depot.ecrire(self.wt, "mothra/package-lock.json", "{ pas du json")
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "verrou illisible : mothra/package-lock.json")

    def test_verrou_sans_table_packages(self):
        self.depot.ecrire(self.wt, "mothra/package-lock.json", '{"lockfileVersion": 3}\n')
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "verrou illisible : mothra/package-lock.json")

    def test_verrou_retire_du_worktree(self):
        git(self.wt, "rm", "-q", "mothra/package-lock.json")
        git(self.wt, "commit", "-q", "-m", "retrait")
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "verrou illisible : mothra/package-lock.json")

    def test_verrou_present_dans_le_worktree_et_absent_d_origin(self):
        git(self.depot.repo, "rm", "-q", "mothra/package-lock.json")
        git(self.depot.repo, "commit", "-q", "-m", "retrait du verrou")
        git(self.depot.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.depot.ecrire(self.wt, "mothra/package-lock.json", json.dumps(VERROU_BASE) + "\n")
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "verrou illisible : mothra/package-lock.json")

    def test_verrou_d_origin_illisible(self):
        self.depot.ecrire(self.depot.repo, "mothra/package-lock.json", "{ pas du json")
        self.depot.valider(self.depot.repo, "verrou cassé")
        git(self.depot.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "verrou illisible : mothra/package-lock.json")

    def test_version_de_paquet_illisible(self):
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "pas-une-version")))
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "version illisible : node_modules/trans")

    def test_environnement_npm_configure(self):
        for nom in ("npm_config_registry", "NPM_CONFIG_SCRIPT_SHELL", "NODE_OPTIONS"):
            with self.subTest(nom=nom):
                code, texte, faux = self.installer(env={nom: "x"})
                self.refuse(faux, texte, code, "environnement npm configuré")

    def test_exception_de_la_lecture(self):
        with mock.patch.object(nvs.npm_ci_conditions, "verifier", side_effect=RuntimeError("boum")):
            code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "vérification impossible")
        self.assertNotIn("Traceback", texte)

    def test_les_noms_prives_du_module_des_conditions_existent_toujours(self):
        """L'outil appelle `_Git`, `_propre` et `DELAI_TOTAL` du module des conditions : un renommage doit casser ce test, pas refuser en silence."""
        for nom in ("_Git", "_propre", "DELAI_TOTAL", "verifier", "phrase"):
            with self.subTest(nom=nom):
                self.assertTrue(hasattr(npm_ci_conditions, nom), nom)


class RefusDuLieu(AvecVerrou):
    def test_espace_de_travail_refuse(self):
        code, texte, faux = self.installer(dossier=self.depot.repo / "mothra")
        self.refuse(faux, texte, code, "pas dans le dossier mothra d'un worktree")

    def test_dossier_qui_n_est_pas_mothra_refuse(self):
        code, texte, faux = self.installer(dossier=self.wt)
        self.refuse(faux, texte, code, "pas dans le dossier mothra d'un worktree")

    def test_fin_en_cours_refuse(self):
        self.depot.verrou_de_fin()
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "fin en cours (verrou de fin présent)")

    def test_modification_non_commitee_refusee(self):
        self.depot.ecrire(self.wt, "README.md", "modifié\n")
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "modification non commitée dans le worktree")

    def test_package_json_modifie_refuse(self):
        self.depot.ecrire(self.wt, "mothra/package.json", '{"name": "autre"}\n')
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "package.json différent de origin/main : mothra/package.json")

    def test_npmrc_ajoute_refuse(self):
        self.depot.ecrire(self.wt, "mothra/.npmrc", "ignore-scripts=false\n")
        self.depot.valider(self.wt)
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, ".npmrc absent de origin/main ou différent : mothra/.npmrc")

    def test_origin_main_introuvable_refuse(self):
        git(self.depot.repo, "update-ref", "-d", "refs/remotes/origin/main")
        code, texte, faux = self.installer()
        self.refuse(faux, texte, code, "état Git illisible ou origin/main introuvable")


class RefusDeL_Audit(AvecVerrou):
    def setUp(self):
        super().setUp()
        self.verrou_modifie(lambda p: p["node_modules/trans"].update(reg("trans", "2.1.0")))

    def apres_controles(self, audit):
        code, texte, faux = self.installer(FauxNpm(audit=audit))
        self.assertEqual(code, 2, texte)
        self.assertEqual(faux.sous_commandes(), ["audit"], "l'audit est le seul npm lancé : aucune installation")
        self.assertTrue(texte.startswith("npm verrou : refusé : "), texte)
        self.assertTrue(texte.endswith("remonte à l'auteur."), texte)
        return texte

    def test_vulnerabilite_haute(self):
        self.assertIn("audit : 2 vulnérabilité(s) haute(s) ou critique(s)", self.apres_controles((1, audit_avec(haut=2))))

    def test_vulnerabilite_critique(self):
        self.assertIn("audit : 1 vulnérabilité(s) haute(s) ou critique(s)", self.apres_controles((1, audit_avec(critique=1))))

    def test_haute_et_critique_s_additionnent(self):
        self.assertIn("audit : 3 vulnérabilité(s)", self.apres_controles((1, audit_avec(haut=1, critique=2))))

    def test_audit_illisible_ou_absent(self):
        for sortie in ("", "pas du json", "[]", "null", '{"metadata": {}}', '{"metadata": {"vulnerabilities": []}}',
                       '{"metadata": {"vulnerabilities": {"high": 0}}}', '{"metadata": {"vulnerabilities": {"high": "0", "critical": 0}}}',
                       '{"metadata": {"vulnerabilities": {"high": true, "critical": false}}}',
                       '{"metadata": {"vulnerabilities": {"high": -1, "critical": 0}}}',
                       '{"error": {"code": "ENOTFOUND"}, "metadata": {"vulnerabilities": {"high": 0, "critical": 0}}}'):
            with self.subTest(sortie=sortie):
                self.assertIn("audit : résultat illisible ou absent", self.apres_controles((1, sortie)))

    def test_audit_en_echec_de_npm(self):
        for code in (2, 127, -9):
            with self.subTest(code=code):
                self.assertIn("audit : résultat illisible ou absent", self.apres_controles((code, AUDIT_PROPRE)))

    def test_exception_pendant_l_audit(self):
        def executeur(arguments, dossier, delai):
            raise subprocess.TimeoutExpired("npm", 1)
        code, texte = nvs.installer(self.mothra, worktrees=self.depot.worktrees, executeur=executeur, env={})
        self.assertEqual(code, 2)
        self.assertIn("audit : résultat illisible ou absent", texte)
        self.assertNotIn("Traceback", texte)

    def test_aucun_node_modules_n_est_cree(self):
        self.installer(FauxNpm(audit=(1, audit_avec(haut=1))))
        self.assertFalse((self.mothra / "node_modules").exists())

    def test_message_d_audit_ne_reprend_rien_de_la_sortie_de_npm(self):
        texte = self.apres_controles((1, audit_avec(haut=1).replace("{", '{"secret": "SECRET_12345", ', 1)))
        self.assertNotIn("SECRET", texte)


class Semver(unittest.TestCase):
    def test_bornes_qui_acceptent(self):
        for version, borne in (("7.0.2", "7.0.2"), ("7.0.2", "=7.0.2"), ("1.4.0", "^1.2.0"), ("1.2.0", "^1.2.0"), ("0.2.5", "^0.2.3"),
                               ("0.0.3", "^0.0.3"), ("1.2.9", "~1.2.3"), ("1.2.3", "1.2.x"), ("1.9.9", "1"), ("5.0.0", "*"), ("5.0.0", ""),
                               ("2.0.0", ">=1.2.0"), ("1.9.0", "<2.0.0"), ("1.5.0", ">=1.2.0 <2.0.0"), ("3.0.0", "^1.0.0 || ^3.0.0"),
                               ("1.5.0", "1.2.0 - 2.0.0"), ("1.3.0", ">1.2"), ("1.2.9", "<=1.2"), ("1.0.0-rc.1", "1.0.0-rc.1"),
                               ("1.0.0-rc.2", "^1.0.0-rc.1"), ("1.2.3", "^1.2")):
            with self.subTest(version=version, borne=borne):
                self.assertTrue(nvs.satisfait(version, borne))

    def test_bornes_qui_refusent(self):
        for version, borne in (("7.0.3", "7.0.2"), ("2.0.0", "^1.2.0"), ("1.1.9", "^1.2.0"), ("0.3.0", "^0.2.3"), ("0.0.4", "^0.0.3"),
                               ("1.3.0", "~1.2.3"), ("1.3.0", "1.2.x"), ("2.0.0", "1"), ("1.1.0", ">=1.2.0"), ("2.0.0", "<2.0.0"),
                               ("2.0.1", ">=1.2.0 <2.0.0"), ("2.5.0", "^1.0.0 || ^3.0.0"), ("2.0.1", "1.2.0 - 2.0.0"), ("1.2.5", ">1.2"),
                               ("1.3.0", "<=1.2"), ("1.5.0-rc.1", "^1.2.0"), ("1.0.0-rc.1", "1.0.0")):
            with self.subTest(version=version, borne=borne):
                self.assertFalse(nvs.satisfait(version, borne))

    def test_bornes_illisibles_levent_une_erreur(self):
        for borne in ("latest", "next", "git+https://example.invalid/x.git", "npm:autre@1.0.0", "file:../x", "workspace:*", "^", "1.2.3.4",
                      "http://example.invalid/x.tgz", "github:a/b", "a/b", "^1.x.3", ">=", "||||x",
                      "<*", ">*", "<x", ">X", "1.0.0-rc..1", "^1.0.0-", "1.0.0-.rc", "1.0.0-rc.", "1.0.0 - 2.0.0-rc..1"):
            with self.subTest(borne=borne):
                with self.assertRaises(nvs.BorneIllisible):
                    nvs.satisfait("1.2.3", borne)

    def test_version_illisible_leve_une_erreur(self):
        for version in ("", "1.2", "x", "1.2.3.4", "latest", "1.0.0-rc..1", "1.0.0-"):
            with self.subTest(version=version):
                with self.assertRaises(nvs.BorneIllisible):
                    nvs.satisfait(version, "^1.0.0")


class EnLigneDeCommande(unittest.TestCase):
    OUTIL = RACINE / "tools" / "npm_verrou_session.py"

    def lancer(self, *arguments):
        return subprocess.run([sys.executable, "-I", "-B", str(self.OUTIL), *arguments], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)

    def test_usage_incorrect_rend_deux(self):
        for arguments in ((), ("installer",), ("autre", "x"), ("installer", "a", "b"), ("installer", "--resoudre"), ("installer", "x", "--resoudre")):
            with self.subTest(arguments=arguments):
                r = self.lancer(*arguments)
                self.assertEqual(r.returncode, 2)
                self.assertIn("usage", r.stderr + r.stdout)

    def test_dossier_hors_worktree_rend_deux_sans_lancer_npm(self):
        r = self.lancer("installer", str(RACINE))   # l'espace de travail ou un worktree sans dossier mothra de ce nom : jamais admis
        self.assertEqual(r.returncode, 2)
        self.assertTrue((r.stdout + r.stderr).strip().endswith("remonte à l'auteur."))

    def test_la_copie_d_un_worktree_est_refusee(self):
        """B3 : lancé depuis la copie d'un worktree (que la branche écrit), l'outil refuse avant tout : seule la copie de l'espace de travail décide."""
        if (RACINE / ".git").is_dir():
            self.skipTest("ce dépôt est l'espace de travail ou un clone : la copie d'un worktree lié est seule refusée")
        r = self.lancer("installer", str(RACINE / "mothra"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("lancé hors de la copie de l'espace de travail", r.stdout + r.stderr)

    def test_la_module_ne_lance_npm_que_par_l_executeur(self):
        source = self.OUTIL.read_text(encoding="utf-8")
        self.assertNotIn("--force", source)
        self.assertNotIn("shell=True", source)
        self.assertNotIn('"ci"', source)


class CopieDeLEspaceDeTravail(unittest.TestCase):
    def test_refus_de_copie(self):
        espace = "/lab/workspace"
        self.assertFalse(nvs.refus_de_copie("/lab/workspace/tools/npm_verrou_session.py", espace))
        self.assertTrue(nvs.refus_de_copie("/lab/worktrees/wt-x/tools/npm_verrou_session.py", espace))
        self.assertTrue(nvs.refus_de_copie("/lab/run/tools/npm_verrou_session.py", espace))
        self.assertTrue(nvs.refus_de_copie("/lab/workspace/autre/tools/npm_verrou_session.py", espace))
        self.assertTrue(nvs.refus_de_copie("/lab/workspace/tools/npm_verrou_session.py", None))

    def test_main_refuse_hors_de_la_copie_sans_lancer_npm(self):
        faux = FauxNpm()
        for script, espace in (("/lab/worktrees/wt-x/tools/npm_verrou_session.py", "/lab/workspace"), ("/lab/workspace/tools/npm_verrou_session.py", None)):
            with self.subTest(script=script):
                with mock.patch("sys.stderr"):
                    code = nvs.main(["installer", "/lab/worktrees/wt-x/mothra"], executeur=faux, script=script, espace=espace)
                self.assertEqual(code, 2)
        self.assertEqual(faux.appels, [])

    def test_main_message_de_refus_de_copie(self):
        code, ligne = nvs.decision_de_copie("/lab/worktrees/wt-x/tools/npm_verrou_session.py", "/lab/workspace")
        self.assertEqual(code, 2)
        self.assertEqual(ligne, "npm verrou : refusé : lancé hors de la copie de l'espace de travail; remonte à l'auteur.")


class UsageDeMain(AvecVerrou):
    def test_main_depuis_la_copie_de_l_espace_de_travail_poursuit(self):
        faux = FauxNpm()
        script = "/lab/workspace/tools/npm_verrou_session.py"
        with mock.patch("sys.stdout"):
            code = nvs.main(["installer", str(self.mothra)], worktrees=self.depot.worktrees, executeur=faux, env={}, script=script, espace="/lab/workspace")
        self.assertEqual(code, 0)
        self.assertEqual(faux.sous_commandes(), ["audit"])

    def test_main_avec_resoudre(self):
        faux = FauxNpm()
        script = "/lab/workspace/tools/npm_verrou_session.py"
        with mock.patch("sys.stdout"):
            code = nvs.main(["installer", "--resoudre", str(self.mothra)], worktrees=self.depot.worktrees, executeur=faux, env={}, script=script,
                            espace="/lab/workspace")
        self.assertEqual(code, 0)
        self.assertEqual(faux.sous_commandes(), ["install", "audit"])


if __name__ == "__main__":
    unittest.main()
