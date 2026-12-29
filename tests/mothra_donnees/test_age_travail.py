"""Le jeu synthétique de la conviction C (tâche 5.2 de mothra-conviction-wip-age ; conception D3, D5) : tests sans base.

    bash tests/run_all.sh mothra_donnees

Ce qui est tenu :
  - le jeu est une fonction pure de l'instant du chargement, sur le référentiel synthétique : mêmes statuts, mêmes résolutions, même type de défaut, jamais une seconde correspondance ;
  - les attendus de ATTENDUS se recomptent depuis les tickets par la définition de D3 écrite ici à part (démarré : première entrée au point d'engagement ; fini : résolu après un
    démarrage avec une résolution hors de la liste « non faite » ; abandonné : résolu « non fait » après un démarrage ; un ticket fermé « non fait » sans engagement n'est rien) ;
  - les cas du plan de test : fermés avant tout démarrage, démarrés puis finis trois semaines après, abandonnés par semaine de 1 à 4 puis exactement 5, défauts à part, semaine sans mouvement ;
  - aucun ticket existant ne bouge (le supplément ajoute à la suite des panneaux), aucune équipe ni clé en double, aucune donnée réelle.
Remplace : rien. Retrait : avec la vue hebdomadaire.
"""
import sys
import unittest
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import age_travail as a  # noqa: E402
import jeu_synthetique as base  # noqa: E402
import panneaux_r150 as pan  # noqa: E402
import referentiel_synthetique as referentiel  # noqa: E402

MAINTENANT = datetime(2026, 11, 18, 10, 30, tzinfo=timezone.utc)           # un mercredi : la semaine en cours n'est pas complète
AUTRE_INSTANT = datetime(2026, 11, 23, 0, 5, tzinfo=timezone.utc)          # le lundi suivant : la semaine en cours change, les semaines w se décalent d'une


def semaine(instant, maintenant) -> int:
    """Le w de la semaine ISO complète qui contient `instant` (1 : la dernière complète)."""
    return (a.lundi_courant(maintenant) - a.lundi_courant(instant)).days // 7


def recompter(tickets, maintenant):
    comptes = Counter()
    for t in tickets:
        engage = [instant for instant, _, vers in t["transitions"] if vers == a.STATUT_ENGAGEMENT]
        defaut = t["type"] == a.TYPE_DEFAUT
        prefixe = "defects_" if defaut else ""
        if engage:
            comptes[(semaine(min(engage), maintenant), prefixe + "started_n")] += 1
        if t["resolu"] is not None:
            non_fait = t["resolution"] == a.RESOLUTION_NON_FAITE
            if engage and min(engage) <= t["resolu"]:      # aucune sortie sans démarrage, fini comme abandonné (R-20261222-115)
                comptes[(semaine(t["resolu"], maintenant), prefixe + ("abandoned_n" if non_fait else "finished_n"))] += 1
    return comptes


class LeJeuSurLeReferentielSynthetique(unittest.TestCase):
    tickets = a.construire_age(MAINTENANT)

    def test_les_noms_sont_ceux_du_referentiel_et_du_jeu_jamais_une_seconde_correspondance(self):
        r = referentiel.construire(MAINTENANT.date())
        self.assertIn(a.RESOLUTION_NON_FAITE, [x.resolution for x in r.resolutions_non_faites])
        self.assertNotIn(a.RESOLUTION_FAITE, [x.resolution for x in r.resolutions_non_faites])
        noms_du_jeu = {"statuts": {statut: categorie for _, _, categorie, statut, _ in base.GROUPES}, "type_defaut": base.TYPE_DEFAUT, "statut_pret": referentiel.STATUT_PRET}
        statuts, types_defaut, _ = referentiel.definitions(noms_du_jeu)
        par_nom = {s.statut: s for s in statuts}
        self.assertTrue(par_nom[a.STATUT_ENGAGEMENT].engage, "le statut d'engagement est celui que le référentiel marque engagé")
        self.assertFalse(par_nom[a.STATUT_DEFINITION].engage)
        self.assertEqual(par_nom[a.STATUT_TERMINE].segment, "done")
        self.assertEqual([t.type for t in types_defaut], [a.TYPE_DEFAUT])
        for t in self.tickets:
            for _, de, vers in t["transitions"]:
                self.assertIn(de, par_nom)
                self.assertIn(vers, par_nom)

    def test_an_item_finished_without_ever_being_started_is_not_recounted(self):
        """R-20261222-115: the recount that judges ATTENDUS follows the view, so a never-started item is neither a start nor an exit, defects included."""
        done = a.lundi_de(MAINTENANT, 3) + a.JEUDI
        tickets = [{"type": type_, "transitions": [(done, a.STATUT_DEFINITION, a.STATUT_TERMINE)], "resolu": done, "resolution": a.RESOLUTION_FAITE}
                   for type_ in (a.TYPE_HISTOIRE, a.TYPE_DEFAUT)]
        self.assertEqual(dict(recompter(tickets, MAINTENANT)), {})

    def test_les_attendus_se_recomptent_depuis_les_tickets_par_la_definition_de_d3(self):
        self.assertEqual(dict(recompter(self.tickets, MAINTENANT)), a.ATTENDUS)

    def test_un_autre_instant_de_chargement_garde_les_memes_comptes_aux_memes_rangs_de_semaine(self):
        self.assertEqual(dict(recompter(a.construire_age(AUTRE_INSTANT), AUTRE_INSTANT)), a.ATTENDUS)

    def test_le_jeu_est_deterministe(self):
        self.assertEqual(a.construire_age(MAINTENANT), self.tickets)


class LesCasDuPlanDeTest(unittest.TestCase):
    tickets = a.construire_age(MAINTENANT)

    def test_des_tickets_fermes_non_fait_sans_jamais_atteindre_l_engagement_ne_sont_rien(self):
        fermes = [t for t in self.tickets if t["resolution"] == a.RESOLUTION_NON_FAITE and not any(v == a.STATUT_ENGAGEMENT for _, _, v in t["transitions"])]
        self.assertGreaterEqual(len(fermes), 5)
        for t in fermes:
            self.assertEqual(t["type"], a.TYPE_HISTOIRE)
            self.assertLessEqual(t["cree"], t["resolu"])
        comptes = recompter(self.tickets, MAINTENANT)
        self.assertNotIn((12, "started_n"), comptes)
        self.assertNotIn((12, "abandoned_n"), comptes)

    def test_un_ticket_demarre_une_semaine_et_fini_trois_semaines_apres_compte_une_fois_dans_chacune(self):
        comptes = recompter(self.tickets, MAINTENANT)
        self.assertEqual((comptes[(11, "started_n")], comptes[(8, "finished_n")]), (6, 6))
        self.assertEqual(comptes[(8, "started_n")], 0)

    def test_des_semaines_de_un_a_quatre_abandonnes_puis_exactement_cinq_puis_plus(self):
        comptes = recompter(self.tickets, MAINTENANT)
        par_semaine = {w: comptes[(w, "abandoned_n")] for w in a.ABANDONNES_PAR_SEMAINE}
        self.assertEqual(par_semaine, a.ABANDONNES_PAR_SEMAINE)
        self.assertEqual([n for n in par_semaine.values() if n < 5], [1, 2, 3, 4])
        self.assertIn(5, par_semaine.values())
        self.assertTrue(any(n > 5 for n in par_semaine.values()))

    def test_les_defauts_sont_a_part_et_une_semaine_est_sous_cinq(self):
        comptes = recompter(self.tickets, MAINTENANT)
        self.assertEqual((comptes[(10, "defects_started_n")], comptes[(9, "defects_started_n")]), (6, 2))
        for t in self.tickets:
            if t["type"] == a.TYPE_DEFAUT:
                self.assertEqual(t["type"], base.TYPE_DEFAUT)
        self.assertEqual(sum(v for (w, c), v in comptes.items() if c == "started_n" and w in (10, 9)), 0, "aucun défaut dans les démarrés des histoires")

    def test_une_semaine_sans_aucun_mouvement(self):
        semaines = {w for (w, _) in recompter(self.tickets, MAINTENANT)}
        self.assertNotIn(a.SEMAINE_SANS_MOUVEMENT, semaines)

    def test_aucun_mouvement_pres_d_un_bord_de_semaine_ni_dans_la_semaine_en_cours(self):
        for t in self.tickets:
            for instant in [t["cree"], t["resolu"], *[i for i, _, _ in t["transitions"]]]:
                if instant is None:
                    continue
                self.assertGreaterEqual(semaine(instant, MAINTENANT), 1, "jamais la semaine en cours")
                self.assertGreaterEqual(instant.weekday(), 0)
                self.assertTrue(instant.weekday() in (0, 1, 3), f"jour {instant.weekday()} trop près d'un bord")
                self.assertLessEqual(semaine(instant, MAINTENANT), 20)


class LaComposition(unittest.TestCase):
    def test_aucune_cle_ni_equipe_en_double_aucune_donnee_reelle(self):
        tickets, equipes = a.supplement(MAINTENANT)
        cles = [t["cle"] for t in tickets]
        self.assertEqual(len(cles), len(set(cles)))
        self.assertTrue(all(c.startswith(base.PREFIXE_CLE) for c in cles))
        self.assertEqual(len(equipes), len(set(equipes)))
        self.assertIn(a.EQUIPE_AGE, equipes)
        self.assertFalse(set(a.EQUIPES_AGE) & set(pan.EQUIPES_PANNEAUX))
        self.assertFalse(set(a.EQUIPES_AGE) & base.EQUIPES_GENERIQUES)

    def test_le_supplement_ajoute_a_la_suite_des_panneaux_sans_rien_changer(self):
        avant, equipes_avant = pan.supplement(MAINTENANT)
        apres, equipes_apres = a.supplement(MAINTENANT)
        self.assertEqual(apres[:len(avant)], avant)
        self.assertEqual(apres[len(avant):], a.construire_age(MAINTENANT))
        self.assertEqual(tuple(equipes_apres[:len(equipes_avant)]), tuple(equipes_avant))

    def test_les_tickets_portent_les_champs_du_chargeur_et_une_sentinelle_dans_les_colonnes_que_aucune_vue_n_expose(self):
        champs = {"cle", "projet", "type", "statut", "categorie", "cree", "resolu", "resolution", "debut", "points", "maj", "equipe", "parent", "transitions", "liens"}
        for t in a.construire_age(MAINTENANT):
            self.assertEqual(set(t), champs)
            self.assertEqual(t["projet"], base.SENTINELLES[0])
            self.assertEqual(t["equipe"], a.EQUIPE_AGE)

    def test_le_chargeur_d_origine_accepte_l_equipe_du_jeu(self):
        class Connexion:
            autocommit = False
            info = None

            def __init__(self):
                self.ecritures = []

            def transaction(self):
                import contextlib
                return contextlib.nullcontext()

            def execute(self, sql, params=None):
                self.ecritures.append(sql)

                class R:
                    def fetchone(_):
                        return (base.ROLE_IMPORT if "current_user" in sql else 0,)

                    def fetchall(_):
                        return []
                return R()

        conn = Connexion()
        nombre = base.charger(conn, MAINTENANT, a.supplement(MAINTENANT))
        self.assertEqual(nombre, len(base.construire(MAINTENANT)) + len(a.supplement(MAINTENANT)[0]))


if __name__ == "__main__":
    unittest.main()
