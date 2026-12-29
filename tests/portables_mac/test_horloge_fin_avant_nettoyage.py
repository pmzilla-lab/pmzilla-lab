"""test-strategy-heavy-proof-phases (revue ea35f1b89, F1 ; design D2) : la fin d'une tentative arrêtée par un train est l'horloge lue au retour de pm_lourde_passe,
avant pm_nettoyer_arbre : le temps de suppression de l'arbre extrait n'est pas compté dans `interrompue`.
Fausse horloge : un `date +%s` décalé par un fichier, et un `rm` qui avance ce décalage de 100 s quand il retire l'arbre extrait (le nettoyage « lent »).

    python3 -m unittest test_horloge_fin_avant_nettoyage   (dans tests/portables_mac)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_phases_lourde import Train  # noqa: E402


class HorlogeFinAvantNettoyage(Train):
    def poser_fausse_horloge(self):
        bin_ = self.lab.bin
        decalage = bin_ / "decalage"
        decalage.write_text("0\n", encoding="utf-8")
        for nom, texte in (
            ("date", f'''#!/bin/bash
if [ "$1" = "+%s" ]; then echo $(( $(/bin/date +%s) + $(cat "{decalage}") )); else exec /bin/date "$@"; fi
'''),
            ("rm", f'''#!/bin/bash
for a in "$@"; do case "$a" in */lab/arbre) echo $(( $(cat "{decalage}") + 100 )) > "{decalage}.tmp" && mv "{decalage}.tmp" "{decalage}" ;; esac; done
exec /bin/rm "$@"
'''),
        ):
            chemin = bin_ / nom
            chemin.write_text(texte, encoding="utf-8")
            chemin.chmod(0o755)

    def test_scenario_le_nettoyage_de_l_arbre_n_est_pas_compte_dans_interrompue(self):
        self.poser_fausse_horloge()
        self.poser(1)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.ligne()[5], "vert")
        d = self.phases(bornes={"interrompue": (1, 20), "autre": (100, 1000)})
        self.assertLess(d["interrompue"], 100, "le temps du nettoyage est compté dans interrompue : " + self.ligne()[11])


if __name__ == "__main__":
    unittest.main()
