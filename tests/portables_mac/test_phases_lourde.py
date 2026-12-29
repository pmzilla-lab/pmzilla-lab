"""test-strategy-heavy-proof-phases (tâche 1.1 à 1.4, 1.5 pour portables_mac) : la colonne `phases` (la douzième) de preuve-lourde.tsv, les durées de chaque étape de la preuve lourde.
Le vrai script, les doublures déjà posées par la suite (conteneur, Mac, preuve mécanique, Colima) avec des durées connues (`dormir`), un dépôt jetable, aucune donnée réelle.
Chaque paire chronométrée est bornée par sa propre durée connue (au moins la durée, au plus la durée plus une seconde par appel) : la somme seule ne suffit pas, `autre` la ferme par construction.
Les trois phases du conteneur (portable, base, e2e) sont lues dans sortie-conteneur.txt seule et ne s'ajoutent jamais à la somme qui donne `autre` (design D3, D4).

    python3 -m unittest test_phases_lourde   (dans tests/portables_mac)
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ENTETE_LOURDE, Laboratoire  # noqa: E402
from test_lourde import MAC_VERT, VERT, AvecLourde, vieille_ligne  # noqa: E402

ORDRE = ("interrompue", "attente", "preparation", "colima", "conteneur", "portable", "base", "e2e", "mac", "mecanique", "rejeu", "autre")
SOMME = ("interrompue", "attente", "preparation", "colima", "conteneur", "rejeu", "mac", "mecanique")   # design D4 : sans portable, base, e2e
ENTETE_ONZE = "debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes\tsuites_vertes"
ENTETE_DIX = ENTETE_ONZE.rsplit("\t", 1)[0]
MAC_ROUGE_A = "TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : a · durée totale 3,0 s"
CONTENEUR_VERT = ["ci_passage : phase portable : verte · 1053 s", "ci_passage : phase base : verte · 528 s", "ci_passage : phase e2e : verte · 143 tests · 138 s"]


class AvecPhases(AvecLourde):
    def ligne(self):
        return self.lab.lignes_lourde()[-1]

    def phases(self, noms=None, bornes=None):
        """La colonne phases de la dernière ligne : {nom : secondes}, après les contrôles de forme (design D1, D4)."""
        ligne = self.ligne()
        self.assertEqual(len(ligne), 12, "la ligne n'a pas douze champs : " + repr(ligne))
        colonne = ligne[11]
        paires = []
        for morceau in colonne.split(","):
            self.assertRegex(morceau, r"^[a-z0-9]+=-?[0-9]+$", "autre chose que des paires nom=secondes : " + repr(colonne))
            nom, valeur = morceau.split("=")
            paires.append((nom, int(valeur)))
        vus = [nom for nom, _ in paires]
        self.assertEqual(vus, [n for n in ORDRE if n in vus], "ordre ou doublon : " + colonne)
        self.assertNotIn("/", colonne)
        d = dict(paires)
        self.assertIn("autre", d, colonne)
        self.assertGreaterEqual(d["autre"], 0, colonne)
        for nom, valeur in paires:
            if nom != "autre":
                self.assertGreaterEqual(valeur, 0, colonne)
        self.assertEqual(sum(d.get(n, 0) for n in SOMME) + d["autre"], int(ligne[2]), "la somme des paires et de autre n'est pas secondes : " + colonne)
        if noms is not None:
            self.assertEqual(vus, list(noms), colonne)
        for nom, (bas, haut) in (bornes or {}).items():
            self.assertGreaterEqual(d[nom], bas, f"{nom} sous sa borne : {colonne}")
            self.assertLessEqual(d[nom], haut, f"{nom} au-dessus de sa borne : {colonne}")
        return d

    def lourde_complete(self, **doublures):
        """A heavy proof whose range touches the runner."""
        self.lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tests/run_all.sh", "#!/bin/bash\n")


class DureesParEtape(AvecPhases):
    def test_scenario_preuve_verte_toutes_les_etapes_dans_l_ordre(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.ligne()[5], "vert")
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "portable", "base", "e2e", "mac", "mecanique", "autre"))

    def test_scenario_known_durations_the_witnesses_have_their_own_pair(self):
        lab = self.lab
        self.lourde_complete()
        lab.doublure("conteneur", [{"code": 0, "lignes": VERT, "dormir": 2}])
        lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT, "dormir": 1}])
        lab.doublure("mecanique", [{"code": 0, "dormir": 1}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.ligne()[5], "vert")
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "portable", "base", "e2e", "mac", "mecanique", "autre"),
                    bornes={"conteneur": (2, 3), "mac": (1, 2), "mecanique": (1, 2)})

    def test_scenario_mac_rouge_et_rejoue_rien_que_des_paires_dans_la_colonne(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": [MAC_ROUGE_A], "dormir": 1}, {"code": 0, "lignes": MAC_VERT, "dormir": 1}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        d = self.phases(noms=("attente", "preparation", "colima", "conteneur", "portable", "base", "e2e", "mac", "mecanique", "rejeu", "autre"),
                        bornes={"mac": (1, 2), "rejeu": (1, 2)})
        colonne = self.ligne()[11]
        self.assertNotIn("TOTAL", colonne)
        cles = [morceau.split("=")[0] for morceau in colonne.split(",")]
        self.assertNotIn("a", cles, colonne)
        self.assertTrue(all(cle in ORDRE for cle in cles), colonne)
        self.assertEqual(d["conteneur"] <= 1, True, "le rejeu du Mac est compté dans conteneur")

    def test_scenario_conteneur_rouge_et_rejoue(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : a"]},
                                   {"code": 0, "lignes": ["ci_passage : phase portable : verte · 7 s"], "dormir": 1}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.ligne()[5], "rouge")
        self.assertEqual(lab.appels("mac"), 1)
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "portable", "mac", "mecanique", "rejeu", "autre"), bornes={"rejeu": (1, 2), "conteneur": (0, 1)})

    def both_steps_red_and_replayed(self, container_sleep, mac_sleep, bounds):
        lab = self.lab
        red = ["ci_passage : phase portable : rouge · 12 s : a"]
        mac_red = ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : b · durée totale 3,0 s"]
        lab.doublure("conteneur", [{"code": 1, "lignes": red}, {"code": 1, "lignes": red, "dormir": container_sleep}])
        lab.doublure("mac", [{"code": 1, "lignes": mac_red}, {"code": 1, "lignes": mac_red, "dormir": mac_sleep}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "portable", "mac", "mecanique", "rejeu", "autre"), bornes={"rejeu": bounds})

    def test_scenario_both_steps_red_and_replayed(self):
        self.both_steps_red_and_replayed(1, 1, (2, 4))

    def test_scenario_both_replays_are_summed(self):
        self.both_steps_red_and_replayed(3, 1, (4, 6))   # the last replay alone would be 1 or 2 s

    def test_scenario_etape_non_lancee_absente_jamais_a_zero(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 2}])
        self.lancer()
        self.assertEqual((self.ligne()[5], self.ligne()[6]), ("impossible", "conteneur"))
        self.assertEqual(lab.appels("mac"), 0)
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "mecanique", "autre"))
        self.assertNotIn("mac=", self.ligne()[11])

    def test_scenario_red_base_phase_then_mac_has_its_pair(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase base : rouge · 9 s : flow_store"]}])
        self.lancer()
        self.assertEqual(lab.appels("mac"), 1)
        self.phases(noms=("attente", "preparation", "colima", "conteneur", "base", "mac", "mecanique", "autre"))

    def test_scenario_impossible_a_l_attente(self):
        lab = self.lab
        lab.lecteur([4])
        code, sortie, _ = self.lancer(PORTABLES_MAC_PLAFOND="3")
        self.assertEqual(code, 0, sortie)
        ligne = self.ligne()
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "attente"))
        self.phases(noms=("attente", "autre"), bornes={"attente": (3, 8)})

    def test_scenario_impossible_a_la_preparation(self):
        self.lab.npm(1)
        self.lancer()
        ligne = self.ligne()
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "npm"))
        self.phases(noms=("attente", "preparation", "mecanique", "autre"))
        self.assertEqual(self.lab.appels("conteneur"), 0)

    def test_scenario_impossible_a_colima(self):
        lab = self.lab
        lab.doublure("colima", [{"code": 1}, {"code": 1}])
        self.lancer()
        ligne = self.ligne()
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "colima"))
        self.phases(noms=("attente", "preparation", "colima", "mecanique", "autre"))


class PhasesDuConteneur(AvecPhases):
    def test_scenario_trois_lignes_de_phase_lues(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": CONTENEUR_VERT}])
        self.lancer()
        d = self.phases()
        self.assertEqual((d["portable"], d["base"], d["e2e"]), (1053, 528, 138), "e2e est lu sur ses secondes, jamais sur le nombre de tests")
        self.assertLess(d["conteneur"], 60, "les trois phases ne sont pas la durée de l'étape")

    def test_scenario_ligne_portable_rouge_avec_ses_suites(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 1059 s : a b"]}])
        self.lancer()
        d = self.phases()
        self.assertEqual(d["portable"], 1059)
        self.assertEqual(re.sub(r"[a-z0-9]+=-?[0-9]+", "", self.ligne()[11]).replace(",", ""), "")

    def test_scenario_la_sortie_du_rejeu_n_est_jamais_lue(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 1059 s : a"]},
                                        {"code": 0, "lignes": ["ci_passage : phase portable : verte · 7 s"]}])
        self.lancer()
        d = self.phases()
        self.assertEqual(d["portable"], 1059)
        self.assertNotIn("portable=7", self.ligne()[11])
        self.assertIn("rejeu", d)

    def test_scenario_phase_sautee_apres_une_base_rouge(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : verte · 100 s", "ci_passage : phase base : rouge · 583 s : flow_store",
                                                               "ci_passage : phase e2e : sautée (phase précédente rouge)"]}])
        self.lancer()
        d = self.phases()
        self.assertEqual((d["portable"], d["base"]), (100, 583))
        self.assertNotIn("e2e", d)

    def test_scenario_ligne_de_phase_sans_secondes(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : aucune suite demandée",
                                                               "ci_passage : phase e2e : verte · 3 tests · 5 s"]}])
        self.lancer()
        d = self.phases()
        self.assertNotIn("base", d)
        self.assertEqual((d["portable"], d["e2e"]), (5, 5))
        self.assertEqual(self.ligne()[5], "impossible", "le verdict habituel reste celui d'avant")


class ColonneVideOuTemoinsSeuls(AvecPhases):
    def test_scenario_sommet_inchange(self):
        lab = self.lab
        lab.ecrire_lourde([vieille_ligne(lab.sommet())])
        self.lancer()
        ligne = self.ligne()
        self.assertEqual(ligne[5], "inchangé")
        self.phases(noms=("mecanique", "autre"))   # the witnesses run on an unchanged main too

    def test_scenario_sommet_illisible(self):
        lab = self.lab
        lab.git("branch", "-m", "main", "ailleurs")
        self.lancer()
        ligne = self.ligne()
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "archive"))
        self.assertEqual((len(ligne), ligne[11] if len(ligne) > 11 else None), (12, ""))


class Train(AvecPhases):
    def poser(self, appels_arretes):
        """Un faux lecteur qui annonce un train (code 4) une fois que le conteneur l'a demandé, et un faux conteneur qui le demande à ses `appels_arretes` premiers appels."""
        lab = self.lab
        lab._ecrire_script("lecteur", 'd="$(dirname "$0")"\nif [ -f "$d/train.on" ]; then rm -f "$d/train.on"; exit 4; fi\nexit 0\n')
        lines = "".join(f"printf '%s\\n' '{ligne}'\n" for ligne in VERT)
        lab._ecrire_script("conteneur", f'''d="$(dirname "$0")"
n=$(cat "$d/c.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/c.n"
if [ "$n" -le {appels_arretes} ]; then
  : > "$d/train.on"
  trap 'kill $(jobs -p) 2>/dev/null; exit 143' TERM
  sleep 30 &
  wait
fi
{lines}exit 0
''')

    def test_scenario_train_pendant_la_premiere_passe(self):
        self.poser(1)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.ligne()[5], "vert")
        d = self.phases(bornes={"interrompue": (1, 20), "conteneur": (0, 1)})
        self.assertEqual(list(d)[0], "interrompue", self.ligne()[11])
        self.assertIn("attente", d)

    def test_scenario_train_sur_les_deux_passes(self):
        self.poser(2)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = self.ligne()
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "train"))
        self.phases(noms=("interrompue", "autre"), bornes={"interrompue": (2, 40)})


class EnTete(AvecPhases):
    def ecrire(self, entete, lignes):
        self.lab.job.mkdir(parents=True, exist_ok=True)
        (self.lab.job / "preuve-lourde.tsv").write_text("\n".join([entete, *("\t".join(ligne) for ligne in lignes)]) + "\n", encoding="utf-8")

    def test_scenario_en_tete_de_onze_noms_reecrit(self):
        ancienne = vieille_ligne("0" * 40) + [""]
        self.ecrire(ENTETE_ONZE, [ancienne])
        self.lancer()
        lignes = (self.lab.job / "preuve-lourde.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lignes[0], ENTETE_ONZE + "\tphases")
        self.assertEqual(lignes[0], ENTETE_LOURDE)
        self.assertEqual(lignes[1], "\t".join(ancienne))
        self.assertEqual(len(lignes[2].split("\t")), 12)
        self.assertFalse((self.lab.job / "preuve-lourde.tsv.tmp").exists())

    def test_scenario_en_tete_de_dix_noms_reecrit(self):
        ancienne = vieille_ligne("0" * 40)
        self.ecrire(ENTETE_DIX, [ancienne])
        self.lancer()
        lignes = (self.lab.job / "preuve-lourde.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lignes[0], ENTETE_LOURDE)
        self.assertEqual(len(lignes[0].split("\t")), 12)
        self.assertEqual(lignes[1], "\t".join(ancienne))
        self.assertEqual(len(lignes[2].split("\t")), 12)

    def test_scenario_lecteur_par_position_sur_une_ligne_de_douze_champs(self):
        lab = self.lab
        self.ecrire(ENTETE_LOURDE, [vieille_ligne(lab.sommet()) + ["", "attente=1,autre=0"]])
        self.lancer()
        self.assertEqual(lab.appels("conteneur"), 0)
        ligne = self.ligne()
        self.assertEqual(ligne[5], "inchangé")
        self.assertEqual(len(ligne), 12)


if __name__ == "__main__":
    unittest.main()
