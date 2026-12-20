"""Inventaire des composants : format, résolution des versions sans réseau, reconstruction depuis les sources (design.md D1, D2, D9, D15).

    uv run --with pyyaml python -m unittest discover -s tests/composants -v
"""
import re
import socket
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_composants import (BMOD_CORE_CHEMIN, BMOD_METHOD_CHEMIN, DIGEST_BASE_CI, DIGEST_UV_CI, MODULE_BMB_CHEMIN,  # noqa: E402
                             RACINE, RENDER_BMAD, AvecDepot, ConnexionInterdite, SansReseau,
                             composants, entete, entree, lancer, verrou)


class Garde(SansReseau):
    def test_une_connexion_hors_boucle_locale_echoue_sans_nommer_l_adresse(self):
        with self.assertRaises(ConnexionInterdite) as ctx:
            socket.create_connection(("192.0.2.10", 443), timeout=1)
        self.assertNotIn("192.0.2.10", str(ctx.exception))
        self.assertIn("create_connection", str(ctx.exception))

    def test_une_requete_http_hors_boucle_locale_echoue(self):
        with self.assertRaises(Exception) as ctx:
            urllib.request.urlopen("http://exemple.invalid/", timeout=1)
        self.assertIn("connexion réseau interdite", repr(ctx.exception))
        self.assertNotIn("exemple.invalid", str(ctx.exception).replace("http://exemple.invalid/", ""))


class Format(AvecDepot):
    def test_inventaire_coherent(self):
        code, sortie, _ = self.inventaire("--verify")
        self.assertEqual(code, 0, sortie)
        self.assertIn("Inventaire à jour : 21 composant(s)", sortie)

    def test_champ_manquant(self):
        self.depot.modifier_inventaire(lambda e: e[0].pop("upstream"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ manquant : numpy, upstream", sortie)

    def test_procedure_manquante(self):
        self.depot.modifier_inventaire(lambda e: e[0].pop("procedure"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ manquant : numpy, procedure", sortie)

    def test_procedure_absente_du_guide(self):
        self.depot.modifier_inventaire(lambda e: e[1].update(procedure="Titre inventé"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Procédure introuvable dans le guide d'installation : psycopg", sortie)

    def test_champ_inconnu(self):
        self.depot.modifier_inventaire(lambda e: e[2].update(url="x"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ inconnu : pyyaml, url", sortie)

    def test_version_recopiee_refusee_comme_champ_inconnu(self):
        self.depot.modifier_inventaire(lambda e: e[2].update(version="6.0.3"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ inconnu : pyyaml, version", sortie)

    def test_pin_exact_accepte_seulement_pour_la_borne_d_en_tete_de_bmad(self):
        """R-20261127-53 : jinja2 n'a pas de verrou ; sa version exacte est écrite dans l'inventaire (champ pin), seul écart à « jamais recopiée »."""
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 0, sortie)
        self.depot.modifier_inventaire(lambda e: e[0].update(pin="==2.1.0"))              # numpy : verrou, pas de pin
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ inconnu : numpy, pin", sortie)

    def test_pin_non_exact_refuse(self):
        for pin in (">=3.1", "==3.1", "3.1.6", "==3.1.*", "~=3.1.6", ""):
            with self.subTest(pin=pin):
                def changer(e):
                    next(x for x in e if x["name"] == "jinja2")["pin"] = pin
                self.depot.modifier_inventaire(changer)
                code, sortie, _ = self.inventaire()
                self.assertEqual(code, 1, sortie)
                self.assertIn("Valeur inconnue : jinja2, pin", sortie)

    def test_genre_inconnu(self):
        self.depot.modifier_inventaire(lambda e: e[0].update(kind="gadget"))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Genre inconnu : numpy, gadget", sortie)

    def test_nom_en_double(self):
        self.depot.modifier_inventaire(lambda e: e.append(dict(e[0])))
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Composant en double : numpy", sortie)

    def test_canal_obligatoire_pour_un_outil_non_epingle_et_interdit_sinon(self):
        def changer(e):
            e[-1].pop("channel")
            e[0]["channel"] = "npm registry"
        self.depot.modifier_inventaire(changer)
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Champ manquant : openspec, channel", sortie)
        self.assertIn("Champ inconnu : numpy, channel", sortie)

    def test_valeurs_hors_listes(self):
        def changer(e):
            e[0]["pinned_in"] = "ailleurs"
            e[1]["upstream"] = "un site"
            e[2]["flags"] = ["inconnu"]
        self.depot.modifier_inventaire(changer)
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 1)
        self.assertIn("Valeur inconnue : numpy, pinned_in", sortie)
        self.assertIn("Valeur inconnue : psycopg, upstream", sortie)
        self.assertIn("Valeur inconnue : pyyaml, flags", sortie)

    def test_inventaire_absent(self):
        (self.depot.racine / "docs/pmzilla/composants.yaml").unlink()
        code, _, erreurs = self.inventaire()
        self.assertEqual(code, 2)
        self.assertIn("Inventaire illisible", erreurs)

    def test_inventaire_illisible(self):
        self.depot.ecrire("docs/pmzilla/composants.yaml", "components: [\n")
        code, _, erreurs = self.inventaire()
        self.assertEqual(code, 2)
        self.assertIn("Inventaire illisible", erreurs)

    def test_usage(self):
        code, _, _ = lancer(["inconnue"])
        self.assertEqual(code, 2)


class Resolution(AvecDepot):
    def lignes(self) -> dict[str, str]:
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 0, sortie)
        return {l.split(" · ")[0]: l for l in sortie.splitlines() if " · " in l}

    def test_versions_lues_la_ou_elles_sont_fixees(self):
        lignes = self.lignes()
        self.assertIn("numpy · python-package · 2.1.0 · lock files", lignes["numpy"])
        self.assertIn("python · python-runtime · 3.14 · .python-version", lignes["python"])
        self.assertIn("exemple/base · docker-image · 1.2.0-pg18 · docker-compose.yml", lignes["exemple/base"])
        self.assertIn("core-tools · bmad-module · 6.1.0-next · bmod.toml", lignes["core-tools"])
        self.assertIn("method · bmad-module · 6.1.0-next · bmod.toml", lignes["method"])
        self.assertIn("bmb · bmad-module · 2.0.0 · module.yaml", lignes["bmb"])
        self.assertIn("jinja2 · python-package · ==3.1.6 · BMAD script header", lignes["jinja2"])
        self.assertNotIn("bmad-method", lignes)
        self.assertIn("modele-a · ollama-model · latest · library tool constant", lignes["modele-a"])
        self.assertIn("modele-b · ollama-model · 7b · sorting configuration", lignes["modele-b"])
        self.assertIn("uv · tool · non épinglé · not pinned (Homebrew formula)", lignes["uv"])
        self.assertIn("git · tool · non épinglé · not pinned (Xcode Command Line Tools)", lignes["git"])
        self.assertIn("node · tool · non épinglé · not pinned (fnm)", lignes["node"])

    def test_le_pin_exact_prime_sur_la_borne_de_l_en_tete(self):
        self.depot.ecrire(RENDER_BMAD, entete(["jinja2>=3.2,<4"]) + "print('x')\n")
        self.assertIn("jinja2 · python-package · ==3.1.6 · BMAD script header", self.lignes()["jinja2"])

    def test_sans_pin_la_borne_de_l_en_tete_est_lue(self):
        def sans_pin(e):
            next(x for x in e if x["name"] == "jinja2").pop("pin")
        self.depot.modifier_inventaire(sans_pin)
        self.depot.ecrire(RENDER_BMAD, entete(["jinja2>=3.2,<4"]) + "print('x')\n")
        self.assertIn("jinja2 · python-package · >=3.2,<4 · BMAD script header", self.lignes()["jinja2"])

    def test_verrous_en_desaccord(self):
        self.assertIn("6.0.2 (b), 6.0.3 (a, watch_triage)", self.lignes()["pyyaml"])

    def test_aucun_fichier_ecrit(self):
        self.lignes()
        self.inventaire("--verify")
        self.assertEqual(self.depot.inchange(), [])

    def test_sans_reseau_le_code_reussit(self):
        # la garde de SansReseau est active : une tentative de connexion ferait échouer le test
        code, _, _ = self.inventaire("--verify")
        self.assertEqual(code, 0)


class Reconstruction(AvecDepot):
    def verifier(self) -> tuple[int, str]:
        code, sortie, _ = self.inventaire("--verify")
        return code, sortie

    def test_nouvelle_dependance_dans_un_en_tete(self):
        self.depot.ecrire("tools/c.py", entete(["requests"]) + "print('c')\n")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn("Composant à ajouter à l'inventaire : requests (déclaré dans tools/c.py)", sortie)

    def test_module_de_bibliotheque_avec_en_tete_sans_verrou(self):
        self.depot.ecrire("tools/module.py", entete(["httpx"]) + "X = 1\n")
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : httpx (déclaré dans tools/module.py)", sortie)

    def test_paquet_d_un_verrou_seulement_n_est_pas_un_composant(self):
        # psycopg-binary est une dépendance transitive (verrou seulement) : ni demandée ni signalée
        code, sortie = self.verifier()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("psycopg-binary", sortie)

    def test_composant_plus_utilise(self):
        self.depot.modifier_inventaire(lambda e: e.insert(0, {**e[0], "name": "vieux-paquet"}))
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn("Composant à retirer de l'inventaire : vieux-paquet", sortie)

    def test_outil_prive_present_compte(self):
        self.depot.ecrire("tools/build_edition.py", entete(["paquet-prive"]) + "print('p')\n")
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : paquet-prive (déclaré dans tools/build_edition.py)", sortie)

    def test_outil_prive_absent_ni_demande_ni_signale(self):
        (self.depot.racine / "tools/build_edition.py").unlink()
        self.depot.modifier_inventaire(lambda e: e.insert(0, {**e[0], "name": "paquet-prive"}))
        code, sortie = self.verifier()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("inventaire : paquet-prive", sortie)

    def test_image_du_fichier_compose(self):
        self.depot.ecrire("docker-compose.yml", (self.depot.racine / "docker-compose.yml").read_text()
                          + "  autre:\n    image: exemple/cache:7.0\n")
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : exemple/cache (déclaré dans docker-compose.yml)", sortie)

    def test_modele_de_la_bibliotheque_et_du_tri(self):
        self.depot.ecrire("tools/pmzilla_lab_library.py",
                          entete(["numpy"]) + 'import os\nEMBED_MODEL = os.environ.get("PMZILLA_LAB_MODEL", "modele-c")\n')
        texte = (self.depot.racine / "tools/watch_triage.py").read_text().replace("modele-b:7b", "modele-d:1b")
        self.depot.ecrire("tools/watch_triage.py", texte)
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : modele-c (déclaré dans tools/pmzilla_lab_library.py)", sortie)
        self.assertIn("Composant à ajouter à l'inventaire : modele-d (déclaré dans tools/watch_triage.py)", sortie)
        self.assertIn("Composant à retirer de l'inventaire : modele-a", sortie)
        self.assertIn("Composant à retirer de l'inventaire : modele-b", sortie)

    def test_prerequis_des_deux_fichiers_d_installation(self):
        self.depot.ecrire("tools/install_lab.sh", "for outil in git uv jq; do\n  :\ndone\n")
        texte = (self.depot.racine / "tools/install_lab_prereqs.py").read_text().replace('"docker-compose"]', '"docker-compose", "pv"]')
        self.depot.ecrire("tools/install_lab_prereqs.py", texte)
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : jq (déclaré dans tools/install_lab.sh)", sortie)
        self.assertIn("Composant à ajouter à l'inventaire : pv (déclaré dans tools/install_lab_prereqs.py)", sortie)

    def test_claude_vient_de_l_installateur_officiel(self):
        texte = (self.depot.racine / "tools/install_lab_prereqs.py").read_text().replace("INSTALLATEUR_CLAUDE", "AUTRE")
        self.depot.ecrire("tools/install_lab_prereqs.py", texte)
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : claude", sortie)

    def test_modules_bmad_lus_dans_leur_bmod_toml(self):
        self.depot.ecrire(".claude/skills/bmod-neuf/bmod.toml", '[bmod]\ncode = "neuf"\nversion = "1.0.0"\nskills = []\n')
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : neuf (déclaré dans .claude/skills/bmod-neuf/bmod.toml)", sortie)

    def test_module_bmad_dont_le_bmod_toml_a_disparu_est_a_retirer(self):
        (self.depot.racine / BMOD_METHOD_CHEMIN).unlink()
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : method", sortie)

    def test_bmod_toml_illisible_ou_sans_version_ne_declare_rien(self):
        self.depot.ecrire(BMOD_CORE_CHEMIN, "[bmod\ncode = ")
        self.depot.ecrire(BMOD_METHOD_CHEMIN, '[bmod]\ncode = "method"\n')
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : core-tools", sortie)
        self.assertIn("Composant à retirer de l'inventaire : method", sortie)

    def test_module_externe_bmb_lu_dans_son_module_yaml(self):
        (self.depot.racine / MODULE_BMB_CHEMIN).unlink()
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : bmb", sortie)

    def test_dependances_des_scripts_de_bmad_jinja2_et_pyyaml(self):
        self.depot.ecrire(RENDER_BMAD, entete(["jinja2>=3.1", "markupsafe"]) + "print('x')\n")
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : markupsafe (déclaré dans _bmad/scripts/render_skill.py)", sortie)
        self.assertNotIn("Composant à ajouter à l'inventaire : jinja2", sortie)   # déjà déclaré
        self.assertNotIn("Composant à ajouter à l'inventaire : pyyaml", sortie)   # déclaré, lu aussi dans tools/
        self.assertNotIn("Composant à retirer de l'inventaire", sortie)

    def test_jinja2_sans_script_de_bmad_est_a_retirer(self):
        (self.depot.racine / RENDER_BMAD).unlink()
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : jinja2", sortie)

    def test_configuration_openspec(self):
        (self.depot.racine / "openspec/config.yaml").unlink()
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : openspec", sortie)

    # test_fichier_de_version_du_dossier_vendor retiré (R-146) : le genre « vendored » et la lecture de tools/vendor/*.version sont supprimés.

    def test_le_genre_vendored_n_existe_plus(self):
        """Remplace le test du dossier vendor : un fichier tools/vendor/*.version n'est plus une source de composant, et le genre
        « vendored » n'est plus accepté dans l'inventaire."""
        self.depot.ecrire("tools/vendor/autre.version", "1.0.0\n")
        code, sortie = self.verifier()
        self.assertNotIn("autre", sortie)
        self.assertNotIn("vendored", composants.GENRES)
        self.assertNotIn("vendor version file", composants.LIEUX)

    def test_une_entree_de_genre_vendored_est_refusee_avec_le_genre_nomme(self):
        self.depot.modifier_inventaire(lambda entrees: entrees.append(
            entree("graphes", "vendored", "tools/vendor", "GitHub releases", "Update a Python package of the scripts")))
        code, sortie, erreurs = self.inventaire("--verify")
        self.assertEqual(code, 1, sortie + erreurs)
        self.assertIn("vendored", sortie + erreurs)

    def test_dependances_du_lanceur_de_tests(self):
        self.depot.ecrire("tests/run_all.sh", '#!/bin/bash\nDEPS="${RUN_ALL_DEPS---with numpy --with pyyaml --with "psycopg[binary]" --with lxml}"\n')
        code, sortie = self.verifier()
        self.assertIn("Composant à ajouter à l'inventaire : lxml (déclaré dans tests/run_all.sh)", sortie)

    def test_python_version(self):
        (self.depot.racine / ".python-version").unlink()
        code, sortie = self.verifier()
        self.assertIn("Composant à retirer de l'inventaire : python", sortie)

    def test_lecture_de_structure_seulement(self):
        # une valeur de configuration voisine (mot de passe de compose, mode du tri) n'apparaît jamais dans la sortie
        texte = (self.depot.racine / "docker-compose.yml").read_text() + "    environment:\n      POSTGRES_PASSWORD: secret-invente\n"
        self.depot.ecrire("docker-compose.yml", texte)
        self.depot.ecrire("tools/c.py", entete(["requests"]))
        code, sortie, erreurs = self.inventaire("--verify")
        self.assertNotIn("secret-invente", sortie + erreurs)
        self.assertNotIn("observation", sortie + erreurs)


class Image(AvecDepot):
    PHRASE = "Empreinte de l'image à mettre à jour avec l'étiquette"

    def compose(self, ancien: str, nouveau: str):
        self.depot.ecrire("docker-compose.yml", (self.depot.racine / "docker-compose.yml").read_text().replace(ancien, nouveau))

    def test_etiquette_changee_seule(self):
        self.compose("image: exemple/base:1.2.0-pg18", "image: exemple/base:1.3.0-pg18")
        code, sortie, _ = self.inventaire("--verify")
        self.assertEqual(code, 1)
        self.assertIn(f"{self.PHRASE} : exemple/base", sortie)

    def test_etiquette_latest_ou_absente(self):
        for image in ("exemple/base:latest", "exemple/base"):
            with self.subTest(image=image):
                self.depot.ecrire("docker-compose.yml", self.depot.fichiers_initiaux[self.depot.racine / "docker-compose.yml"].decode())
                self.compose("image: exemple/base:1.2.0-pg18", f"image: {image}")
                code, sortie, _ = self.inventaire("--verify")
                self.assertEqual(code, 1)
                self.assertIn(self.PHRASE, sortie)

    def test_empreinte_absente(self):
        self.compose("# Digest de l'index multi-architecture tiré : sha256:" + "a" * 64, "# Pas d'empreinte")
        code, sortie, _ = self.inventaire("--verify")
        self.assertEqual(code, 1)
        self.assertIn(self.PHRASE, sortie)


class ImageCI(AvecDepot):
    """Image de la CI locale (local-ci-container D4, spec tooling-components) : chaque élément épinglé de ci/Dockerfile a son
    entrée ; la version reste dans ci/Dockerfile (jamais recopiée dans l'inventaire), épinglée par empreinte ou version exacte."""

    A_REMPLIR = "Valeur à remplir par l'auteur dans ci/Dockerfile"
    NON_EPINGLEE = "Épinglage manquant dans ci/Dockerfile"

    def setUp(self):
        super().setUp()
        self.depot.ajouter_ci()

    def verifier(self) -> tuple[int, str]:
        code, sortie, erreurs = self.inventaire("--verify")
        return code, sortie + erreurs

    def test_entrees_coherentes(self):
        code, sortie = self.verifier()
        self.assertEqual(code, 0, sortie)
        self.assertIn("Inventaire à jour : 24 composant(s)", sortie)

    def test_versions_lues_dans_le_dockerfile(self):
        code, sortie, _ = self.inventaire()
        self.assertEqual(code, 0, sortie)
        self.assertIn("library/node · docker-image · 26-slim · CI Dockerfile", sortie)
        self.assertIn("ghcr.io/astral-sh/uv · docker-image · 0.13.0 · CI Dockerfile", sortie)
        self.assertIn("@fission-ai/openspec · tool · 1.0.0 · CI Dockerfile", sortie)

    def test_entree_manquante(self):
        self.depot.modifier_inventaire(lambda e: e.pop())
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn("Composant à ajouter à l'inventaire : @fission-ai/openspec (déclaré dans ci/Dockerfile)", sortie)

    def test_dockerfile_absent(self):
        (self.depot.racine / "ci/Dockerfile").unlink()
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        for nom in ("library/node", "ghcr.io/astral-sh/uv", "@fission-ai/openspec"):
            self.assertIn(f"Composant à retirer de l'inventaire : {nom}", sortie)

    def test_base_par_etiquette_sans_empreinte(self):
        self.depot.changer_dockerfile(f"node:26-slim@{DIGEST_BASE_CI}", "node:26-slim")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn(f"{self.NON_EPINGLEE} : library/node (empreinte sha256 absente)", sortie)

    def test_empreinte_mal_formee(self):
        self.depot.changer_dockerfile(DIGEST_UV_CI, "sha256:abc")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn(f"{self.NON_EPINGLEE} : ghcr.io/astral-sh/uv (empreinte sha256 absente)", sortie)

    def test_etiquette_latest_ou_absente(self):
        for nouveau in (f"node:latest@{DIGEST_BASE_CI}", f"node@{DIGEST_BASE_CI}"):
            with self.subTest(nouveau=nouveau):
                self.depot.ajouter_ci()
                self.depot.changer_dockerfile(f"node:26-slim@{DIGEST_BASE_CI}", nouveau)
                code, sortie = self.verifier()
                self.assertEqual(code, 1)
                self.assertIn(f"{self.NON_EPINGLEE} : library/node (étiquette absente ou latest)", sortie)

    def test_valeurs_a_remplir_signalees(self):
        self.depot.changer_dockerfile(DIGEST_BASE_CI, "sha256:A_REMPLIR_PAR_L_AUTEUR")
        self.depot.changer_dockerfile(DIGEST_UV_CI, "sha256:A_REMPLIR_PAR_L_AUTEUR")
        self.depot.changer_dockerfile("openspec@1.0.0", "openspec@A_REMPLIR_PAR_L_AUTEUR")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn(f"{self.A_REMPLIR} : library/node (empreinte)", sortie)
        self.assertIn(f"{self.A_REMPLIR} : ghcr.io/astral-sh/uv (empreinte)", sortie)
        self.assertIn(f"{self.A_REMPLIR} : @fission-ai/openspec (version)", sortie)

    def test_cli_openspec_sans_version_exacte(self):
        for nouveau in ("openspec", "openspec@latest", "openspec@^1.0.0", "openspec@1"):
            with self.subTest(nouveau=nouveau):
                self.depot.ajouter_ci()
                self.depot.changer_dockerfile("openspec@1.0.0", nouveau)
                code, sortie = self.verifier()
                self.assertEqual(code, 1)
                self.assertIn(f"{self.NON_EPINGLEE} : @fission-ai/openspec (version exacte absente)", sortie)

    def test_python_autre_que_python_version(self):
        self.depot.changer_dockerfile("RUN uv python install\n", "RUN uv python install 3.13\n")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn("Python de ci/Dockerfile différent de .python-version", sortie)

    def test_python_version_non_copiee(self):
        self.depot.changer_dockerfile("COPY .python-version ./\n", "")
        code, sortie = self.verifier()
        self.assertEqual(code, 1)
        self.assertIn("Python de ci/Dockerfile différent de .python-version", sortie)

    def test_etape_nommee_n_est_pas_une_image(self):
        self.depot.changer_dockerfile(f"FROM node:26-slim@{DIGEST_BASE_CI}\n",
                                      f"FROM node:26-slim@{DIGEST_BASE_CI} AS base\nFROM base\n")
        code, sortie = self.verifier()
        self.assertEqual(code, 0, sortie)

    def test_aucune_empreinte_dans_l_inventaire(self):
        texte = (self.depot.racine / "docs/pmzilla/composants.yaml").read_text(encoding="utf-8")
        self.assertNotIn("sha256", texte)


class DepotReel(SansReseau):
    """Le dépôt lui-même : l'inventaire suivi est cohérent avec ses sources, sans réseau (spec « Real repository »)."""

    def test_inventaire_du_depot_a_jour(self):
        code, sortie, erreurs = lancer(["inventory", "--verify", "--root", str(RACINE)])
        self.assertEqual(code, 0, sortie + erreurs)
        self.assertIn("Inventaire à jour", sortie)

    def test_echarts_inventorie_avec_la_version_du_verrou(self):
        # Tâche 19.1 : ECharts (Apache-2.0), version lue dans le verrou, jamais écrite dans l'inventaire.
        code, sortie, erreurs = lancer(["inventory", "--verify", "--root", str(RACINE)])
        self.assertEqual(code, 0, sortie + erreurs)
        self.assertRegex(sortie, r"(?m)^echarts · npm-package · \d+\.\d+\.\d+ · mothra/package-lock\.json$")
        texte = (RACINE / "docs/pmzilla/composants.yaml").read_text(encoding="utf-8")
        self.assertRegex(texte, r"name: echarts,")
        self.assertNotRegex(texte, r"echarts[^\n]*\d+\.\d+\.\d+")

    def test_l_etude_laya_est_retiree(self):
        self.assertFalse((RACINE / "tools/etude_laya.py").exists())
        self.assertFalse((RACINE / "tools/etude_laya.py.lock").exists())

    def test_aucune_adresse_dans_l_inventaire(self):
        texte = (RACINE / "docs/pmzilla/composants.yaml").read_text(encoding="utf-8")
        self.assertNotRegex(texte, r"https?://|www\.")

    def test_image_ci_inventoriee(self):
        """local-ci-container D4 : base Node 26 slim, uv et CLI OpenSpec épinglés dans ci/Dockerfile, chacun avec son entrée."""
        self.assertTrue((RACINE / "ci/Dockerfile").is_file())
        code, sortie, _ = lancer(["inventory", "--root", str(RACINE)])
        lignes = {l.split(" · ")[0]: l for l in sortie.splitlines() if " · " in l}
        for nom in ("library/node", "ghcr.io/astral-sh/uv", "@fission-ai/openspec"):
            self.assertIn(nom, lignes)
            self.assertTrue(lignes[nom].endswith(" · CI Dockerfile"), lignes[nom])
        self.assertIn("library/node · docker-image · 26.13.1-slim", lignes["library/node"])   # version exacte, égale à celle de mothra/.node-version (mothra-node-lts D4) ; 26.12.1 → 26.13.0 par R-20261104-64 ; 26.13.0 → 26.13.1 par R-20261116-54

    def test_image_de_la_base_fixee_par_son_empreinte(self):
        """#751 (R-198, audit A-87) : la ligne image du compose porte @sha256: et 64 caractères hexadécimaux ; l'étiquette lisible est en
        commentaire juste au-dessus."""
        lignes = (RACINE / "docker-compose.yml").read_text(encoding="utf-8").splitlines()
        positions = [i for i, l in enumerate(lignes) if re.match(r"^\s+image:", l)]
        self.assertEqual(len(positions), 1, "une seule ligne image attendue dans le compose")
        i = positions[0]
        self.assertRegex(lignes[i], r"@sha256:[0-9a-f]{64}\s*$")
        self.assertGreater(i, 0)
        self.assertRegex(lignes[i - 1], r"^\s*#.*\b[\w./-]+:\d+(\.\d+)+-pg\d+\b")

    def test_dockerfile_ci_sans_secret_ni_telechargement(self):
        """local-ci-container D4 : aucun secret, aucun ARG qui en porte un, aucun ADD depuis une adresse."""
        texte = (RACINE / "ci/Dockerfile").read_text(encoding="utf-8")
        self.assertNotRegex(texte, r"(?im)^\s*ADD\s+[^\n]*https?://")
        self.assertNotRegex(texte, r"(?im)^\s*(ARG|ENV)\s+\S*(TOKEN|SECRET|PASSWORD|PASSWD|KEY)\b")
        self.assertNotRegex(texte, r"(?im)^\s*(ARG|ENV)\s+PMZILLA_LAB_DB_")


class Fonctions(unittest.TestCase):
    def test_noms_normalises(self):
        self.assertEqual(composants.normaliser("PyYAML"), "pyyaml")
        self.assertEqual(composants.normaliser("psycopg[binary]"), "psycopg")
        self.assertEqual(composants.normaliser("mcp>=2,<3"), "mcp")
        self.assertEqual(composants.normaliser("Foo_Bar.baz"), "foo-bar-baz")

    def test_en_tete_sur_plusieurs_lignes(self):
        texte = '# /// script\n# dependencies = [\n#   "pyyaml",\n#   "psycopg[binary]",\n# ]\n# ///\n'
        self.assertEqual(composants.dependances_en_tete(texte), ["pyyaml", "psycopg"])

    def test_paquets_d_un_verrou(self):
        self.assertEqual(composants.paquets_du_verrou(verrou({"PyYAML": "6.0", "numpy": "2.0"})), {"pyyaml": "6.0", "numpy": "2.0"})


if __name__ == "__main__":
    unittest.main()
