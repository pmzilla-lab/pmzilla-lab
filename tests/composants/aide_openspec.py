"""Alignement de la CLI OpenSpec entre ci/Dockerfile et la section 2 de docs/pmzilla/installation.md (change workflow-openspec-cli-2-4-1, D6).

Lecture de deux fichiers, sans processus ni réseau ; les messages nomment les fichiers et la ligne attendue, jamais une version.
"""
import re
from pathlib import Path

DOCKERFILE = "ci/Dockerfile"
GUIDE = "docs/pmzilla/installation.md"
EXACTE = r"\d+\.\d+\.\d+"
INSTALLATION = re.compile(r"npm install -g @fission-ai/openspec@(\S+)")


def section_2(texte: str) -> str:
    debut = re.search(r"(?m)^## 2\. Install the tools\s*$", texte)
    if not debut:
        return ""
    fin = re.search(r"(?m)^## 3\. ", texte[debut.end():])
    return texte[debut.start(): debut.end() + (fin.start() if fin else len(texte))]


def verifier(racine: Path) -> list:
    """Liste des écarts ; vide quand les trois lignes du guide nomment l'épingle de l'image, qui en porte exactement une."""
    ecarts = []
    dockerfile = (racine / DOCKERFILE).read_text(encoding="utf-8")
    epingles = [m.group(1) for l in dockerfile.splitlines() if re.match(r"\s*RUN\b", l) for m in [INSTALLATION.search(l)] if m]
    exactes = [v for v in epingles if re.fullmatch(EXACTE, v)]
    if len(epingles) != 1 or len(exactes) != 1:
        ecarts.append(f"{DOCKERFILE} : une seule ligne 'RUN npm install -g @fission-ai/openspec@<version exacte>' attendue")
        return ecarts
    epingle = exactes[0]
    section = section_2((racine / GUIDE).read_text(encoding="utf-8"))
    attendues = (
        ("la ligne 'npm install -g @fission-ai/openspec@<version>'", r"npm install -g @fission-ai/openspec@(" + EXACTE + ")"),
        ("la phrase 'version <x.y.z>, the version of the local CI image'", r"version (" + EXACTE + r"), the version of the local CI image"),
        ("la ligne de contrôle '`openspec --version` (<x.y.z>)'", r"`openspec --version` \((" + EXACTE + r")\)"),
    )
    for nom, motif in attendues:
        trouvees = re.findall(motif, section)
        if not trouvees:
            ecarts.append(f"{GUIDE}, section 2 : {nom} absente")
        elif any(v != epingle for v in trouvees):
            ecarts.append(f"{GUIDE}, section 2 : {nom} diffère de l'épingle de {DOCKERFILE}")
    return ecarts
