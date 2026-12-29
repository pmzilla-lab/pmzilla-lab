"""Garde de session : `git checkout -B` et `git switch -C` (R-20261109-09, 4 a), refus retiré par guard-radical-removal (D1, R-20261221-20, clé A6-recree).

Les cas de refus de A6-recree sont des cas admis de test_cles_retirees.py (BrancheRecreeeEtRestes) ; restent ici les formes voisines qui passent, `--force-create`
sous A6-force et les formes refusées sous leur propre clé.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_lot7 import Base  # noqa: E402
import garde_session as g  # noqa: E402  (le chemin de tools/ est posé par aide)


class CheckoutBEtSwitchC(Base):
    def test_switch_force_create_refuse_sous_la_cle_de_la_regle_force(self):
        # `--force` figure dans le mot : la règle reprise du fragment 26 (A6-force) passe avant, la forme est refusée quand même.
        self.refuse("A6-force", ("git switch --force-create x", "git switch --force-c x"), cwd=self.a.wt)

    def test_les_formes_voisines_passent(self):
        self.passe(("git checkout -b x", "git checkout -b x main", "git checkout -bBar", "git checkout -qb x", "git switch -c x", "git switch -c x main",
                    "git switch -cCar", "git checkout main", "git switch x", "git checkout -- f", "git checkout main -- f"),
                   cwd=self.a.wt)
        self.passe(("git checkout -b x", "git switch -c x", "git checkout main"), cwd=self.a.espace)

    def test_les_formes_deja_refusees_gardent_leur_cle(self):
        self.refuse("A6-destructif", ("git checkout -fB x", "git switch -f x"), cwd=self.a.wt)
        self.refuse("A6-force", ("git checkout --force", "git switch --force x"), cwd=self.a.wt)


if __name__ == "__main__":
    unittest.main()
