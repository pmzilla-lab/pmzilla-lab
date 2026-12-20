"""
Garde statique de la ligne « pooled_year » de v_team_lead_time_throughput (correction de la fuite L8, décision R-20261126-111 ; conception D3).

    bash tests/run_all.sh flow_views     (aucune base)

Règle : la dernière migration qui crée ou recrée la vue ne décide plus les comptes de l'année (débit, items_lt, items_ct, items_without_commitment) par
`flow.fuite_serie` : sa CTE `fuites` y met `bool_or(NOT d_x)`, un trimestre masqué masquant l'année de sa série, comme le lecteur. `f_t3`, `f_o` et `q_o` restent permis
(redondants avec la règle, ou appui d'items_old). Le test échoue sur une fixture recopiée de 0040, la définition d'avant, qu'une migration future copierait par oubli.
Remplace : rien. Retrait : avec la règle de D1, quand la vue ne publie plus de ligne « pooled_year ».
"""
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "db" / "migrations"
SUFFIXE_0040 = "_flow_trois_trimestres_clos.sql"
VUE = "v_team_lead_time_throughput"
SERIES = ("n", "m", "c", "g")


def sans_commentaires(texte: str) -> str:
    return re.sub(r"--[^\n]*", "", texte)


def derniere_definition() -> Path:
    """La migration de plus haut numéro dont le code crée ou recrée la vue."""
    creent = [p for p in sorted(DOSSIER.glob("*.sql"))
              if re.search(rf"(?i)\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+flow\.{VUE}\b", sans_commentaires(p.read_text(encoding="utf-8")))]
    return creent[-1]


def cte_fuites(texte: str) -> str:
    """Le corps de la CTE `fuites` de la dernière définition de la vue dans `texte` (sans commentaire)."""
    code = sans_commentaires(texte)
    debut = [m for m in re.finditer(rf"(?is)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+flow\.{VUE}\s+AS", code)][-1].end()
    trouve = re.search(r"(?is)\bfuites\s+AS\s*\((.*?)\)\s*,\s*annee\s+AS\s*\(", code[debut:])
    assert trouve, "la CTE fuites est introuvable"
    return trouve.group(1)


def appels_fuite_serie(texte: str) -> list:
    """Les séries (n, m, c, g) que la CTE `fuites` décide encore par flow.fuite_serie."""
    return re.findall(r"(?is)flow\.fuite_serie\s*\(\s*array_agg\s*\(\s*(\w+)\s*\)", cte_fuites(texte))


class GardeDeLAnnee(unittest.TestCase):
    def test_la_derniere_definition_ne_decide_aucune_serie_par_fuite_serie(self):
        chemin = derniere_definition()
        self.assertEqual([s for s in appels_fuite_serie(chemin.read_text(encoding="utf-8")) if s in SERIES], [], chemin.name)

    def test_la_derniere_definition_masque_l_annee_d_une_serie_des_qu_un_trimestre_l_est(self):
        corps = cte_fuites(derniere_definition().read_text(encoding="utf-8"))
        for serie in SERIES:
            self.assertRegex(corps, rf"(?i)bool_or\s*\(\s*NOT\s+d_{serie}\s*\)\s+AS\s+f_{serie}\b", serie)

    def test_les_termes_redondants_de_0040_sont_permis(self):
        corps = cte_fuites(derniere_definition().read_text(encoding="utf-8"))
        for terme in ("f_t3", "f_o", "q_o"):
            self.assertRegex(corps, rf"\b{terme}\b")                 # gardés mot pour mot de 0040 : la copie reste vérifiable contre lui

    def test_la_garde_echoue_sur_une_fixture_recopiee_de_0040(self):
        """Rouge sur la définition d'avant : 0040 décide encore les quatre séries par fuite_serie."""
        fixture = next(p for p in sorted(DOSSIER.glob("*.sql")) if p.name.endswith(SUFFIXE_0040)).read_text(encoding="utf-8")
        self.assertEqual([s for s in appels_fuite_serie(fixture) if s in SERIES], list(SERIES))


if __name__ == "__main__":
    unittest.main()
