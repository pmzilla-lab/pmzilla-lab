"""
Tests des idées ignorées par le lecteur (D7) et de `release-notes` (D5), sur le faux `gh` : aucun réseau, aucune écriture.
Liste de noms sensibles fictive (fixture) ; aucune vraie liste n'est lue.

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/roadmap -q -f
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_roadmap_github import Base, feature, sous_issue  # noqa: E402
import roadmap  # noqa: E402
import roadmap_model as rm  # noqa: E402

NOM = "Zorglubian"      # nom fictif de la liste de noms sensibles


def idee(number, titre="Une idée", *, state="OPEN", milestone=None, labels=None, corps=None):
    return {
        "number": number, "title": titre, "state": state,
        "body": corps if corps is not None else rm.idea_marker(rm.idea_slug(titre)) + "\n\nRésumé.",
        "labels": {"nodes": [{"name": x} for x in (labels if labels is not None else [rm.LABEL_IDEA])]},
        "milestone": {"title": milestone, "state": "OPEN"} if milestone else None,
        "parent": None, "blockedBy": {"nodes": []}, "projectItems": {"nodes": []},
    }


def faite(n, titre="Travail", *, jour="2026-10-01", theme="outillage", milestone="Hydra", raison="COMPLETED", **kw):
    """Feature fermée du jalon, avec sa raison de fermeture."""
    noeud = feature(n, titre, state="CLOSED", status="Delivered", milestone=milestone, theme=theme, bloc={"done_on": jour}, **kw)
    noeud["stateReason"] = raison
    return noeud


class TestIdees(Base):
    def base(self):
        return [feature(1), feature(2, blocked_by=[101], status="To do")]

    def test_check_ignore_les_idees(self):
        self.depot(*self.base(), idee(900), idee(901, "Autre idée", state="CLOSED"), idee(902, "Avec jalon", milestone="Hydra"))
        code, sortie, _ = self.lance("check")
        self.assertEqual((code, sortie), (0, "roadmap : file valide\n"))

    def test_idee_dans_un_jalon_ferme_n_est_pas_signalee(self):
        self.depot(*self.base(), idee(900, milestone="Griffon"))
        n = self.lance("check")[0]
        self.assertEqual(n, 0)

    def test_idee_avec_sous_issue_parent_n_est_pas_une_sous_issue(self):
        i = idee(900)
        self.depot(*self.base(), i)
        self.assertEqual(self.lance("check")[0], 0)

    def test_next_ne_propose_pas_les_idees(self):
        self.depot(*self.base(), idee(900, "Prête en apparence", labels=[rm.LABEL_IDEA, rm.LABEL_FEATURE]))
        code, sortie, _ = self.lance("next", "--budget", "8h", "--today", "2026-10-12")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("Prête en apparence", sortie)
        self.assertNotIn("#900", sortie)
        self.assertIn("R-1 |", sortie)

    def test_status_ne_compte_pas_les_idees(self):
        self.depot(*self.base())
        _, attendu, _ = self.lance("status")
        self.depot(*self.base(), idee(900), idee(901, "Fermée", state="CLOSED"))
        code, sortie, _ = self.lance("status")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(sortie, attendu)

    def test_une_idee_sans_label_idee_reste_signalee(self):
        self.depot(*self.base(), idee(900, labels=["autre"]))
        code, sortie, _ = self.lance("check")
        self.assertEqual(code, 1)
        self.assertIn("#900", sortie)


def abandonnee(n, titre="Remplacée", **kw):
    """Feature fermée « not planned » (close-feature --reason) : ni Status Done ni done_on."""
    noeud = feature(n, titre, state="CLOSED", status=kw.pop("status", "Code"), **kw)
    noeud["stateReason"] = "NOT_PLANNED"
    return noeud


class TestFermeeNotPlanned(Base):
    """Une feature fermée not planned ne compte pas comme faite, ne lève aucun blocage, et ne rend pas la file invalide."""

    def base(self):
        return [abandonnee(1), feature(2, blocked_by=[101])]

    def test_la_file_reste_valide_sans_status_done(self):
        self.depot(abandonnee(1), feature(3))
        self.assertEqual(self.lance("check")[0:2], (0, "roadmap : file valide\n"))

    def test_une_fermee_completed_sans_done_reste_signalee(self):
        faux = abandonnee(1)
        faux["stateReason"] = "COMPLETED"
        self.depot(faux)
        code, sortie, _ = self.lance("check")
        self.assertEqual(code, 1)
        self.assertIn("Delivered attendu", sortie)

    def test_check_signale_la_dependante_ready_ou_en_cours(self):
        # decision of 22/12: no status problem any more; the dependent stays blocked and is never proposed
        self.depot(*self.base())
        code, sortie, _ = self.lance("check")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("R-2 |", self.lance("next", "--budget", "8h", "--today", "2026-10-12")[1])

    def test_next_ne_propose_pas_la_dependante(self):
        self.depot(abandonnee(1), feature(2, status="To do", blocked_by=[101]), feature(3))
        code, sortie, _ = self.lance("next", "--budget", "8h", "--today", "2026-10-12")
        self.assertEqual(code, 0, sortie)
        self.assertIn("R-3 |", sortie)
        self.assertNotIn("R-2 |", sortie)

    def test_status_ne_compte_pas_comme_faite_et_garde_le_blocage(self):
        self.depot(abandonnee(1), feature(2, status="Backlog", blocked_by=[101]))
        code, sortie, _ = self.lance("status")
        self.assertEqual(code, 0, sortie)
        self.assertIn("done 0", sortie)
        self.assertIn("dropped 1", sortie)
        self.assertIn("R-2 | Travail | attend R-1", sortie)
        self.assertNotIn("dépendances faites", sortie)

    def test_status_sans_abandonnee_inchange(self):
        self.depot(feature(1))
        self.assertNotIn("dropped", self.lance("status")[1])

    def test_show_dit_not_planned(self):
        self.depot(abandonnee(1), feature(2, status="To do", blocked_by=[101]))
        self.assertIn("R-1 (fermée not planned)", self.lance("show", "R-2")[1])


class TestNotesBase(Base):
    def setUp(self):
        super().setUp()
        self.noms = self.dir / "noms.txt"
        self.noms.write_text(NOM + "\n", encoding="utf-8")
        p = mock.patch.dict(os.environ, {"PMZILLA_LAB_SENSITIVE_NAMES": str(self.noms)})
        p.start()
        self.addCleanup(p.stop)

    def notes(self, jalon="Hydra"):
        return self.lance("release-notes", "--milestone", jalon)

    def assertAucuneEcriture(self):
        for appel in self.appels():
            self.assertEqual(appel[:2], ["api", "graphql"], appel)
            self.assertFalse(any("mutation" in a.lower() for a in appel), appel)
            self.assertFalse(any(a in ("POST", "PATCH", "PUT", "DELETE") for a in appel), appel)


class TestNotesSelection(TestNotesBase):
    def test_themes_ordre_et_prefixe(self):
        self.depot(
            faite(1, "Zèbre", jour="2026-10-03", theme="protection"),
            faite(2, "Alpha", jour="2026-10-01", theme="base"),
            faite(3, "Bravo", jour="2026-10-01", theme="base"),
            faite(4, "Premier du thème", jour="2026-09-20", theme="base"),
            faite(5, "Outil", jour="2026-10-02", theme="outillage"))
        code, sortie, erreur = self.notes()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## base\n\n- Premier du thème\n- Alpha\n- Bravo\n\n## outillage\n\n- Outil\n\n## protection\n\n- Zèbre\n")
        self.assertEqual(erreur, "")
        self.assertNotIn("R-", sortie)

    def test_meme_jour_ordre_numerique_de_l_identifiant(self):
        self.depot(faite(10, "Dix"), faite(9, "Neuf"), faite(100, "Cent"))
        _, sortie, _ = self.notes()
        self.assertEqual(sortie.splitlines()[2:], ["- Neuf", "- Dix", "- Cent"])

    def test_date_inconnue_en_dernier(self):
        a, b = faite(1, "Sans date"), faite(2, "Datée", jour="2026-10-05")
        a["body"] = a["body"].replace("done_on: '2026-10-01'", "done_on: unknown").replace("done_on: 2026-10-01", "done_on: unknown")
        self.depot(a, b)
        _, sortie, _ = self.notes()
        self.assertEqual(sortie.splitlines()[2:], ["- Datée", "- Sans date"])

    def test_laisse_de_cote_ouvertes_sous_issues_idees_et_autres_jalons(self):
        self.depot(
            faite(1, "Livrée"),
            feature(2, "Encore ouverte"), feature(3, "Ouverte aussi"),
            faite(4, "Autre jalon", milestone="Griffon"),
            faite(5, "Abandonnée", raison="NOT_PLANNED"),
            sous_issue(1, 1, 101, state="CLOSED", number=601),
            idee(900, "Idée du jalon", state="CLOSED", milestone="Hydra"))
        code, sortie, erreur = self.notes()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Livrée\n")
        self.assertEqual(erreur, "roadmap : not listed: 2 open feature(s)\n")

    def test_issues_sans_label_de_type_par_numero_seulement(self):
        autre = idee(777, "Titre secret de l'issue", milestone="Hydra", labels=["bug"])
        autre2 = idee(555, "Autre titre", milestone="Hydra", labels=[], state="CLOSED")
        self.depot(faite(1), autre, autre2, idee(800, "Hors jalon", labels=[]))
        code, sortie, erreur = self.notes()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(erreur, "roadmap : not listed: issues without a type label: #555, #777\n")
        self.assertNotIn("secret", erreur + sortie)

    def test_aucune_feature_fermee(self):
        self.depot(feature(1))
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (0, ""))
        self.assertIn("roadmap : not listed: 1 open feature(s)\n", erreur)
        self.assertIn("roadmap : no closed feature in Hydra\n", erreur)

    def test_jalon_connu_sans_issue(self):
        self.depot(faite(1))
        os.environ["FAKE_GH_MILESTONES"] = json.dumps([{"title": "Vide", "state": "OPEN"}])
        code, sortie, erreur = self.notes("Vide")
        self.assertEqual((code, sortie, erreur), (0, "", "roadmap : no closed feature in Vide\n"))

    def test_jalon_inconnu(self):
        self.depot(faite(1))
        code, sortie, erreur = self.notes("Inconnu")
        self.assertEqual((code, sortie), (2, ""))
        self.assertEqual(erreur, "usage: unknown milestone Inconnu\n")

    def test_jalon_obligatoire(self):
        self.depot(faite(1))
        self.assertEqual(self.lance("release-notes")[0], 2)

    def test_aucune_ecriture_ni_fichier(self):
        self.depot(faite(1), feature(2))
        avant = set(Path(self.dir).rglob("*"))
        self.notes()
        self.assertTrue(self.appels())
        self.assertAucuneEcriture()
        nouveaux = {p.name for p in set(Path(self.dir).rglob("*")) - avant}
        self.assertLessEqual(nouveaux, {"data", "roadmap-cache.json", "appels.log"})


class TestNotesGarde(TestNotesBase):
    def test_nom_sensible_refuse(self):
        self.depot(faite(1, "Propre", theme="base"), faite(2, f"Avec {NOM} dedans", theme="protection"))
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (3, ""))
        self.assertIn("refused: sensitive name in notes, line 7; nothing was printed", erreur)
        self.assertNotIn(NOM, erreur)
        self.assertNotIn("dedans", erreur)

    def test_cle_de_ticket_refusee(self):
        self.depot(faite(1, "Corrige ABC-1234 enfin"))
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (3, ""))
        self.assertIn("refused: ticket key in notes, line 3; nothing was printed", erreur)
        self.assertNotIn("ABC-1234", erreur)

    def test_identifiant_personnel_refuse(self):
        secret = "identifiant-fictif-xyz"
        with mock.patch("identifiants_personnels.identifiants", lambda racine: [secret]):
            self.depot(faite(1, f"Chez {secret} ici"))
            code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (3, ""))
        self.assertIn("refused: personal identifier in notes, line 3; nothing was printed", erreur)
        self.assertNotIn(secret, erreur)

    def test_liste_absente_code_4(self):
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(self.dir / "absente.txt")
        self.depot(faite(1))
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (4, ""))
        self.assertIn("guard could not run: sensitive-names list absent", erreur)

    def test_liste_vide_code_4(self):
        self.noms.write_text("# rien\n", encoding="utf-8")
        self.depot(faite(1))
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (4, ""))
        self.assertIn("guard could not run:", erreur)

    def test_refus_sans_ecriture(self):
        self.depot(faite(1, f"{NOM} encore"))
        self.notes()
        self.assertAucuneEcriture()

    def test_les_titres_des_features_ouvertes_ne_passent_pas_le_garde(self):
        self.depot(faite(1), feature(2, f"Ouverte avec {NOM}"))
        code, sortie, _ = self.notes()
        self.assertEqual(code, 0)
        self.assertEqual(sortie, "## outillage\n\n- Travail\n")


class TestNotesHorsLigne(TestNotesBase):
    def test_banniere_sur_stderr_et_notes_sur_stdout(self):
        self.depot(faite(1, "Livrée"))
        self.lance("check")
        os.environ["FAKE_GH_MODE"] = "offline"
        code, sortie, erreur = self.notes()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Livrée\n")
        self.assertEqual(erreur, "roadmap : GitHub unreachable; read from the cache of 2026-10-11\n")

    def test_sans_cache_code_5(self):
        self.depot(faite(1))
        os.environ["FAKE_GH_MODE"] = "offline"
        code, sortie, erreur = self.notes()
        self.assertEqual((code, sortie), (5, ""))
        self.assertIn("GitHub unreachable and no cache", erreur)

    def test_la_raison_de_fermeture_survit_au_cache(self):
        self.depot(faite(1, "Livrée"), faite(2, "Abandonnée", raison="NOT_PLANNED"))
        self.lance("check")
        os.environ["FAKE_GH_MODE"] = "offline"
        _, sortie, _ = self.notes()
        self.assertEqual(sortie, "## outillage\n\n- Livrée\n")

    def test_jalon_inconnu_hors_ligne(self):
        self.depot(faite(1))
        self.lance("check")
        os.environ["FAKE_GH_MODE"] = "offline"
        code, _, erreur = self.notes("Nul")
        self.assertEqual(code, 2)
        self.assertIn("usage: unknown milestone Nul", erreur)


class TestNotesPubliques(TestNotesBase):
    """`release-notes --public` (edition-publish-tooling, D20) : seules les features étiquetées edition:public, titres inchangés."""
    ETIQUETTE = "edition:public"

    def trois_features(self):
        base = [rm.LABEL_FEATURE, rm.label_theme("outillage")]
        self.depot(faite(1, "Première livraison", labels=base), faite(2, "Livraison publique", labels=base + [self.ETIQUETTE]),
                   faite(3, "Troisième livraison", labels=base))

    def test_public_ne_garde_que_la_feature_etiquetee(self):
        self.trois_features()
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Livraison publique\n")      # titre inchangé, en français
        self.assertEqual(erreur, "roadmap : not listed: closed feature(s) without edition:public: #101, #103\n")
        self.assertNotIn("Première", sortie + erreur)
        self.assertAucuneEcriture()

    def test_public_aucune_feature_etiquetee(self):
        base = [rm.LABEL_FEATURE, rm.label_theme("outillage")]
        self.depot(faite(1, "Privée", labels=base))
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public")
        self.assertEqual((code, sortie), (0, ""))
        self.assertIn("not listed: closed feature(s) without edition:public: #101", erreur)

    def test_public_numeros_croissants_sans_titre(self):
        base = [rm.LABEL_FEATURE, rm.label_theme("outillage")]
        self.depot(faite(9, "Neuvième secrète", labels=base), faite(2, "Deuxième secrète", labels=base),
                   faite(30, "Trentième", labels=base + [self.ETIQUETTE]))
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Trentième\n")
        self.assertEqual(erreur, "roadmap : not listed: closed feature(s) without edition:public: #102, #109\n")
        self.assertNotIn("secrète", erreur)

    def test_public_pas_de_ligne_quand_tout_est_etiquete(self):
        base = [rm.LABEL_FEATURE, rm.label_theme("outillage"), self.ETIQUETTE]
        self.depot(faite(1, "Publique", labels=base))
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public")
        self.assertEqual((code, sortie, erreur), (0, "## outillage\n\n- Publique\n", ""))

    def test_sans_public_les_trois_sont_listees(self):
        self.trois_features()
        code, sortie, erreur = self.notes()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Première livraison\n- Livraison publique\n- Troisième livraison\n")
        self.assertEqual(erreur, "")


class TestNotesStrictes(TestNotesBase):
    """`release-notes --public --strict [--not-public N,…]` (change release-notes-public-strict, D2 à D4) : une décision par feature fermée."""
    ETIQUETTE = "edition:public"
    BASE = [rm.LABEL_FEATURE, rm.label_theme("outillage")]

    def strict(self, *extra, jalon="Hydra"):
        return self.lance("release-notes", "--milestone", jalon, "--public", "--strict", *extra)

    def deux_decidees_une_non(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]), faite(2, "Écartée", labels=self.BASE),
                   faite(3, "Indécise", labels=self.BASE))

    def test_indecise_code_6_sans_notes(self):
        self.deux_decidees_une_non()
        code, sortie, erreur = self.strict("--not-public", "102")
        self.assertEqual((code, sortie), (6, ""))
        self.assertEqual(erreur.splitlines(), [
            "undecided: #103 closed without edition:public; label it or list it in --not-public",
            "refused: 1 closed feature(s) without a public-edition decision; no notes printed"])
        self.assertNotIn("Indécise", erreur)

    def test_une_ligne_par_indecise_numeros_croissants(self):
        self.depot(faite(5, labels=self.BASE), faite(1, labels=self.BASE))
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie), (6, ""))
        lignes = erreur.splitlines()
        self.assertEqual([l.split(" closed")[0] for l in lignes[:2]], ["undecided: #101", "undecided: #105"])
        self.assertEqual(lignes[2], "refused: 2 closed feature(s) without a public-edition decision; no notes printed")

    def test_tout_decide_code_0_notes_et_ligne_des_exclues(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]), faite(2, "Écartée", labels=self.BASE),
                   faite(3, "Autre écartée", labels=self.BASE))
        code, sortie, erreur = self.strict("--not-public", "#103,102")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Publique\n")
        self.assertEqual(erreur, "roadmap : not listed: closed feature(s) excluded by --not-public: #102, #103\n")
        self.assertNotIn("without edition:public", erreur)
        self.assertAucuneEcriture()

    def test_tout_etiquete_sans_exclusion_pas_de_ligne(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]))
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie, erreur), (0, "## outillage\n\n- Publique\n", ""))

    def test_ouvertes_ne_bloquent_pas_et_restent_signalees(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]), feature(2, "Ouverte"))
        code, sortie, erreur = self.strict()
        self.assertEqual(code, 0, erreur)
        self.assertEqual(erreur, "roadmap : not listed: 1 open feature(s)\n")

    def test_decision_publique_repartit(self):
        feats = [faite(1, labels=self.BASE + [self.ETIQUETTE]), faite(2, labels=self.BASE), faite(3, labels=self.BASE)]
        issues = [roadmap.normalise(n) for n in feats]
        r = roadmap.decision_publique(issues, [102], issues=issues, jalon="Hydra")
        self.assertEqual(([i["number"] for i in r.etiquetees], [i["number"] for i in r.exclues],
                          [i["number"] for i in r.indecises], r.perimees), ([101], [102], [103], []))

    def test_decision_publique_causes_perimees(self):
        etiquetee = faite(1, labels=self.BASE + [self.ETIQUETTE])
        ok = faite(2, labels=self.BASE)
        tache = faite(3, labels=[rm.LABEL_TASK])
        ailleurs = faite(4, labels=self.BASE, milestone="Griffon")
        ouverte = feature(5, "Ouverte")
        abandon = faite(6, labels=self.BASE, raison="NOT_PLANNED")
        issues = [roadmap.normalise(n) for n in (etiquetee, ok, tache, ailleurs, ouverte, abandon)]
        faites = [i for i in issues if i["number"] in (101, 102)]
        r = roadmap.decision_publique(faites, [999, 103, 104, 105, 106, 101, 102, 102], issues=issues, jalon="Hydra")
        self.assertEqual(r.perimees, [
            (999, "unknown issue"), (103, "not a feature"), (104, "not in milestone Hydra"), (105, "open"),
            (106, "closed as not planned"), (101, "already labelled edition:public"), (102, "listed twice")])

    def test_exclusion_perimee_code_2_une_ligne_par_numero(self):
        self.depot(faite(1, labels=self.BASE + [self.ETIQUETTE]), faite(2, labels=self.BASE), feature(3, "Ouverte"),
                   faite(4, labels=self.BASE, raison="NOT_PLANNED"), faite(5, labels=self.BASE, milestone="Griffon"),
                   idee(900, "Une idée", state="CLOSED", milestone="Hydra"), faite(6, labels=self.BASE))
        code, sortie, erreur = self.strict("--not-public", "101,103,104,105,900,999,106,106,102")
        self.assertEqual((code, sortie), (2, ""))
        self.assertEqual(erreur.splitlines(), [
            "usage: --not-public #101: already labelled edition:public",
            "usage: --not-public #103: open",
            "usage: --not-public #104: closed as not planned",
            "usage: --not-public #105: not in milestone Hydra",
            "usage: --not-public #900: not a feature",
            "usage: --not-public #999: unknown issue",
            "usage: --not-public #106: listed twice"])

    def test_exclusion_perimee_passe_avant_les_indecises(self):
        self.deux_decidees_une_non()
        code, sortie, erreur = self.strict("--not-public", "999")
        self.assertEqual((code, sortie), (2, ""))
        self.assertIn("usage: --not-public #999: unknown issue", erreur)
        self.assertNotIn("undecided", erreur)

    def test_usage_strict_sans_public(self):
        self.depot(faite(1))
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--strict")
        self.assertEqual((code, sortie), (2, ""))
        self.assertIn("usage: --strict needs --public", erreur)

    def test_usage_not_public_sans_strict(self):
        self.depot(faite(1))
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public", "--not-public", "101")
        self.assertEqual((code, sortie), (2, ""))
        self.assertIn("usage: --not-public needs --strict", erreur)

    def test_usage_liste_mal_formee(self):
        self.depot(faite(1, labels=self.BASE))
        for liste in ("abc", "101,,102", "", "R-1", "101;102"):
            code, sortie, erreur = self.strict("--not-public", liste)
            self.assertEqual((code, sortie), (2, ""), liste)
            self.assertIn("usage: --not-public takes issue numbers separated by commas", erreur, liste)

    def test_jalon_inconnu_code_2(self):
        self.depot(faite(1))
        code, sortie, erreur = self.strict(jalon="Inconnu")
        self.assertEqual((code, sortie), (2, ""))
        self.assertIn("usage: unknown milestone Inconnu", erreur)

    def test_sans_lecture_en_direct_code_5_instantane_non_lu(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]))
        self.lance("check")
        self.assertTrue(self.cache().exists())
        os.environ["FAKE_GH_MODE"] = "offline"
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie), (5, ""))
        self.assertIn("GitHub unreachable; a strict check needs a live read", erreur)
        self.assertNotIn("cache", erreur)

    def test_sans_instantane_code_5(self):
        self.depot(faite(1))
        os.environ["FAKE_GH_MODE"] = "offline"
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie), (5, ""))
        self.assertIn("GitHub unreachable; a strict check needs a live read", erreur)

    def test_issues_json_accepte_sans_gh(self):
        fichier = self.dir / "issues-lues.json"
        issues = [roadmap.normalise(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]))]
        fichier.write_text(json.dumps({"date": "2026-10-11", "issues": issues, "milestones": {"Hydra": "open"}}), encoding="utf-8")
        os.environ["FAKE_GH_MODE"] = "offline"
        code, sortie, erreur = self.strict("--issues-json", str(fichier))
        self.assertEqual((code, sortie, erreur), (0, "## outillage\n\n- Publique\n", ""))
        self.assertEqual(self.appels(), [])

    def test_lecture_directe_reecrit_l_instantane(self):
        self.depot(faite(1, "Publique", labels=self.BASE + [self.ETIQUETTE]))
        self.assertFalse(self.cache().exists())
        self.assertEqual(self.strict()[0], 0)
        self.assertTrue(self.cache().exists())

    def test_garde_des_noms_en_mode_strict(self):
        self.depot(faite(1, f"Avec {NOM} dedans", labels=self.BASE + [self.ETIQUETTE]))
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie), (3, ""))
        self.assertIn("refused: sensitive name in notes", erreur)
        self.assertNotIn(NOM, erreur)

    def test_garde_liste_absente_code_4_en_mode_strict(self):
        os.environ["PMZILLA_LAB_SENSITIVE_NAMES"] = str(self.dir / "absente.txt")
        self.depot(faite(1, labels=self.BASE + [self.ETIQUETTE]))
        code, sortie, erreur = self.strict()
        self.assertEqual((code, sortie), (4, ""))
        self.assertIn("guard could not run: sensitive-names list absent", erreur)

    def test_le_garde_ne_passe_pas_quand_une_indecise_refuse(self):
        self.depot(faite(1, f"Avec {NOM}", labels=self.BASE + [self.ETIQUETTE]), faite(2, labels=self.BASE))
        code, _, erreur = self.strict()
        self.assertEqual(code, 6)
        self.assertNotIn("sensitive", erreur)

    def test_sans_strict_aucune_decision(self):
        """Sans --strict, la sortie de --public ne change ni de code ni de flux (D1 seule)."""
        self.deux_decidees_une_non()
        code, sortie, erreur = self.lance("release-notes", "--milestone", "Hydra", "--public")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(sortie, "## outillage\n\n- Publique\n")


if __name__ == "__main__":
    unittest.main()
