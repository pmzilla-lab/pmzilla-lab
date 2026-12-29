#!/usr/bin/env python3
"""Découpe de CLAUDE.md et de mothra/CLAUDE.md par fichier (change guard-claude-md-split, design D1 à D3 et D5).

    python3 -I tools/decoupe_consignes.py decouper <dépôt> --sortie <dossier>
    python3 -I tools/decoupe_consignes.py verifier <avant> <après>
    python3 -I tools/decoupe_consignes.py assembler <fichier> [--racine <dossier>]

Exemple, le texte des consignes de la racine, imports développés :

    python3 -I tools/decoupe_consignes.py assembler CLAUDE.md

decouper lit CLAUDE.md et mothra/CLAUDE.md du dépôt, coupe aux ancres du design D2 et écrit cinq fichiers sous le dossier de sortie, sans toucher au dépôt.
verifier compare chaque ancien fichier à ses nouveaux fichiers, ligne à ligne, par multiensemble (une ligne répétée est comptée, jamais fusionnée).
assembler (et la fonction texte_assemble, seule lectrice du texte des consignes pour les tests et les outils) développe les lignes d'import « @chemin »,
sans jamais ouvrir le contexte local de l'utilisateur. Bibliothèque standard seulement. Codes : 0 ; 1 non conforme ; 2 usage ; 3 ancre ; 4 import refusé."""
import os
import re
import sys
from collections import Counter
from pathlib import Path

PRECEDENCE = "On any conflict, this file prevails over the files it imports."
IMPORT_ROUTAGE = "@docs/pmzilla/postures/routage.md"
IMPORT_CONTEXTE = "@.pmzilla/contexte.md"
IMPORT_PROCESSUS = "@docs/pmzilla/processus.md"
IMPORT_MOTHRA = "@docs/session.md"
LEAD = "**GitHub (work queue).**"
PHRASE_JOURNAL = " The journal contains only roles, never names."
AMORCE_JOURNAL = ("Kept from the coaching journal rule in `docs/pmzilla/postures/routage.md` "
                  "(DN-1, the journal holds roles only):")
AMORCE = ("Kept from step 4 of the routing protocol in `docs/pmzilla/postures/routage.md` "
          "(a saved deliverable keeps Critic's full answer in its file):")

RACINE_CLAUDE = "CLAUDE.md"
MOTHRA_CLAUDE = "mothra/CLAUDE.md"
ROUTAGE = "docs/pmzilla/postures/routage.md"
PROCESSUS = "docs/pmzilla/processus.md"
MOTHRA_SESSION = "mothra/docs/session.md"
SORTIES = (RACINE_CLAUDE, ROUTAGE, PROCESSUS, MOTHRA_CLAUDE, MOTHRA_SESSION)

USAGE = "usage : decoupe_consignes.py decouper|verifier|assembler ..."
EXCLUS = (".pmzilla/contexte.md",)   # liste fermée (D3, F2) : le contexte local de l'utilisateur n'est jamais ouvert
NIVEAUX_MAX = 5
IMPORT = re.compile(r"^@(\S+)$")
FENCE = re.compile(r"^\s*(```|~~~)")
NUMERO = re.compile(r"^(\d+)\. ")
INVARIANTS_RACINE = (1, 2, 3, 4, 5, 7, 10, 13)
INVARIANTS_SESSION = (6, 8, 9, 11, 12, 14)


class Arret(Exception):
    """Une sortie avec son code et sa ligne."""
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


class ImportRefuse(Arret):
    def __init__(self, chemin: str, cause: str):
        super().__init__(4, f"import refusé : {chemin} : {cause}")
        self.chemin, self.cause = chemin, cause


# --- Lecture et ancres -------------------------------------------------------------------------------------------------------------------

def lire_lignes(chemin: Path) -> list:
    try:
        return chemin.read_bytes().decode("utf-8").split("\n")
    except OSError:
        raise Arret(3, f"découpe impossible : ancre {chemin} : fichier introuvable")


def vide(ligne: str) -> bool:
    return not ligne.strip()


def ancre(lignes: list, debut: str) -> int:
    """L'indice de l'unique ligne qui commence par debut ; absente ou répétée, la découpe s'arrête (code 3)."""
    trouvees = [i for i, l in enumerate(lignes) if l.startswith(debut)]
    if len(trouvees) != 1:
        raise Arret(3, f"découpe impossible : ancre {debut}")
    return trouvees[0]


def coupe(ligne: str, avant: str, debut_ancre: str) -> int:
    """L'indice de coupe (la ligne coupée au premier caractère de debut_ancre, espace de coupe compris dans avant) : l'ancre est unique dans la ligne."""
    if ligne.count(debut_ancre) != 1:
        raise Arret(3, f"découpe impossible : ancre {debut_ancre.strip()}")
    return ligne.index(debut_ancre)


def bloc(lignes: list, debut: int, fin: int, retirer=()) -> list:
    """Les lignes [debut, fin) sans les indices de retirer ; une ligne vide qui suivrait une ligne vide du fait d'un retrait est omise."""
    sortie = []
    saute = False
    for i in range(debut, fin):
        if i in retirer:
            saute = not sortie or vide(sortie[-1])
            continue
        if saute and vide(lignes[i]):
            continue
        saute = False
        sortie.append(lignes[i])
    return sortie


def rogner(lignes: list) -> list:
    lignes = list(lignes)
    while lignes and vide(lignes[-1]):
        lignes.pop()
    while lignes and vide(lignes[0]):
        lignes.pop(0)
    return lignes


def assembler_blocs(*blocs) -> str:
    """Les blocs non vides, séparés par une ligne vide, avec un saut de ligne final."""
    return "\n\n".join("\n".join(b) for b in blocs if b) + "\n"


# --- decouper ----------------------------------------------------------------------------------------------------------------------------

def decouper_racine(lignes: list) -> dict:
    i_identite = ancre(lignes, "## Identity")
    i_process = ancre(lignes, "## Sessions and agents on the repository")
    i_confid = ancre(lignes, "## Confidentiality")
    i_dossiers = ancre(lignes, "- **Content folders.**")
    journaux = [i for i, l in enumerate(lignes) if l.startswith("- **Coaching journal.**")]
    if len(journaux) > 1:
        raise Arret(3, "découpe impossible : ancre - **Coaching journal.**")
    i_journal = journaux[0] if journaux else None   # absente : rien à garder (le dépôt réel la porte, test_depot_reel)
    i_etape4 = ancre(lignes, "4. **Call Critic on a deliverable")
    i_cas8 = ancre(lignes, "8. In files written under `_bmad-output/`")
    i_garder = ancre(lignes, "When the user asks to keep a deliverable")
    i_avant_push = ancre(lignes, "- Before a push, Janus alone runs locally")
    i_baisse = ancre(lignes, "- Whatever touches real data;")
    i_github = ancre(lignes, "**GitHub (work queue).** GitHub holds the code only")
    i_contexte = [i for i, l in enumerate(lignes) if l == IMPORT_CONTEXTE]
    if len(i_contexte) != 1:
        raise Arret(3, f"découpe impossible : ancre {IMPORT_CONTEXTE}")
    i_contexte = i_contexte[0]
    if not (0 < i_identite < i_process < i_confid):
        raise Arret(3, "découpe impossible : ancre ordre des titres")
    for i, (bas, haut) in ((i_etape4, (i_identite, i_process)), (i_cas8, (i_identite, i_process)), (i_dossiers, (i_identite, i_process)), (i_garder, (i_identite, i_process)),
                           (i_contexte, (i_identite, i_process)), (i_avant_push, (i_process, i_confid)), (i_baisse, (i_process, i_confid)), (i_github, (i_confid, len(lignes)))):
        if not bas <= i < haut:
            raise Arret(3, f"découpe impossible : ancre {lignes[i][:40]}")
    l52, l102, l198 = lignes[i_etape4], lignes[i_garder], lignes[i_github]
    journal = []
    if i_journal is not None:
        if not i_identite < i_journal < i_process:
            raise Arret(3, "découpe impossible : ancre - **Coaching journal.**")
        l97 = lignes[i_journal]
        c97 = coupe(l97, "", PHRASE_JOURNAL)
        if l97[c97 + len(PHRASE_JOURNAL):].strip():
            raise Arret(3, "découpe impossible : ancre " + PHRASE_JOURNAL.strip())
        piece97a, piece97b = l97[:c97], l97[c97 + 1:]
        journal = [AMORCE_JOURNAL, piece97b]
    c52 = coupe(l52, "", " Exception: the kept audit of a pasted story or epic")
    c102 = coupe(l102, "", " A deliverable that contains internal data")
    lead = LEAD
    c198a = len(lead)
    c198b = coupe(l198, "", " No name of a person")
    if c198a >= c198b or l198[c198a] != " ":
        raise Arret(3, "découpe impossible : ancre " + lead)
    piece52a, piece52b = l52[:c52], l52[c52 + 1:]
    piece102a, piece102b = l102[:c102], l102[c102 + 1:]
    piece198a, piece198b, piece198c = lead, l198[c198a + 1:c198b], l198[c198b + 1:]
    en_tete = rogner(lignes[:i_identite])
    texte_postures = lignes[:]
    texte_postures[i_etape4], texte_postures[i_garder] = piece52a, piece102a
    if i_journal is not None:
        texte_postures[i_journal] = piece97a
    routage = rogner(bloc(texte_postures, i_identite, i_process, retirer={i_contexte, i_cas8, i_dossiers}))
    processus = rogner(bloc(lignes, i_process, i_confid, retirer={i_avant_push, i_baisse})) + ["", piece198b]
    confidentialite = list(lignes[i_confid:])
    confidentialite[i_github - i_confid] = piece198a + " " + piece198c
    racine = assembler_blocs(
        en_tete, [PRECEDENCE], [IMPORT_ROUTAGE], [IMPORT_CONTEXTE], [IMPORT_PROCESSUS],
        [AMORCE, piece52b], [lignes[i_cas8]], [lignes[i_dossiers]], journal, [piece102b], [lignes[i_avant_push]], [lignes[i_baisse]],
        rogner(confidentialite))
    return {RACINE_CLAUDE: racine, ROUTAGE: assembler_blocs(routage), PROCESSUS: assembler_blocs(processus)}


def decouper_mothra(lignes: list) -> dict:
    i_quoi = ancre(lignes, "## What Mothra is")
    i_interdits = ancre(lignes, "## What a session never does")
    i_invariants = ancre(lignes, "## Invariants")
    if not (0 < i_quoi < i_interdits < i_invariants):
        raise Arret(3, "découpe impossible : ancre ordre des titres de Mothra")
    items = {}
    for i in range(i_invariants + 1, len(lignes)):
        l = lignes[i]
        if vide(l):
            continue
        m = NUMERO.match(l)
        if not m or int(m.group(1)) in items:
            raise Arret(3, f"découpe impossible : ancre {l[:40]}")
        items[int(m.group(1))] = l
    for n in INVARIANTS_RACINE + INVARIANTS_SESSION:
        if n not in items:
            raise Arret(3, f"découpe impossible : ancre {n}. ")
    if set(items) != set(INVARIANTS_RACINE + INVARIANTS_SESSION):
        raise Arret(3, "découpe impossible : ancre invariants")
    titre = lignes[i_invariants]
    racine = assembler_blocs(rogner(lignes[:i_quoi]), [PRECEDENCE], [IMPORT_MOTHRA], rogner(lignes[i_interdits:i_invariants]), [titre], [items[n] for n in INVARIANTS_RACINE])
    session = assembler_blocs(rogner(lignes[i_quoi:i_interdits]), [titre], [items[n] for n in INVARIANTS_SESSION])
    return {MOTHRA_CLAUDE: racine, MOTHRA_SESSION: session}


def decouper(depot: Path, sortie: Path) -> int:
    if sortie.exists() and (not sortie.is_dir() or any(sortie.iterdir())):
        raise Arret(2, f"dossier de sortie non vide : {sortie}")
    textes = decouper_racine(lire_lignes(depot / RACINE_CLAUDE))
    textes.update(decouper_mothra(lire_lignes(depot / MOTHRA_CLAUDE)))
    for relatif in SORTIES:
        chemin = sortie / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(textes[relatif].encode("utf-8"))
    print(f"découpe écrite : {len(SORTIES)} fichiers")
    return 0


# --- verifier ----------------------------------------------------------------------------------------------------------------------------

def morceaux(relatif: str, lignes: list) -> list:
    """Les lignes non vides de l'ancien fichier, les trois lignes coupées du design D2 rendues en leurs morceaux : [(numéro de ligne, texte)]."""
    sortie = []
    for n, l in enumerate(lignes, 1):
        if vide(l):
            continue
        if relatif == RACINE_CLAUDE and l.startswith(LEAD + " GitHub holds the code only") and l.count(" No name of a person") == 1:
            k = l.index(" No name of a person")
            sortie += [(n, LEAD), (n, l[len(LEAD) + 1:k]), (n, l[k + 1:])]
            continue
        coupe_ici = None
        if relatif == RACINE_CLAUDE and l.startswith("4. **Call Critic on a deliverable"):
            coupe_ici = " Exception: the kept audit of a pasted story or epic"
        elif relatif == RACINE_CLAUDE and l.startswith("When the user asks to keep a deliverable"):
            coupe_ici = " A deliverable that contains internal data"
        elif relatif == RACINE_CLAUDE and l.startswith("- **Coaching journal.**"):
            coupe_ici = PHRASE_JOURNAL
        if coupe_ici and l.count(coupe_ici) == 1:
            k = l.index(coupe_ici)
            sortie += [(n, l[:k]), (n, l[k + 1:])]
        else:
            sortie.append((n, l))
    return sortie


def morceaux_nouveau(relatif: str, lignes: list) -> list:
    """Les lignes non vides d'un nouveau fichier ; la ligne GitHub de la racine est coupée après son amorce (A et C relus de l'unique ligne)."""
    sortie = []
    for n, l in enumerate(lignes, 1):
        if vide(l):
            continue
        if relatif == RACINE_CLAUDE and l.startswith(LEAD + " "):
            sortie += [(n, LEAD), (n, l[len(LEAD) + 1:])]
        else:
            sortie.append((n, l))
    return sortie


IMPORTES = (ROUTAGE, PROCESSUS, MOTHRA_SESSION)
EXTRAS = {
    RACINE_CLAUDE: {PRECEDENCE: 1, IMPORT_ROUTAGE: 1, IMPORT_PROCESSUS: 1, AMORCE: 1, AMORCE_JOURNAL: 1},
    MOTHRA_CLAUDE: {PRECEDENCE: 1, IMPORT_MOTHRA: 1},
}


def verifier(avant: Path, apres: Path) -> list:
    """Les lignes de différence « fichier:ligne : cause », dans l'ordre des couples ; vide si la découpe est conforme."""
    ecarts = []
    couples = ((RACINE_CLAUDE, (RACINE_CLAUDE, ROUTAGE, PROCESSUS)), (MOTHRA_CLAUDE, (MOTHRA_CLAUDE, MOTHRA_SESSION)))
    for ancien, nouveaux in couples:
        for relatif in (ancien,):
            if not (avant / relatif).is_file():
                raise Arret(2, f"fichier introuvable : {avant / relatif}")
        for relatif in nouveaux:
            if not (apres / relatif).is_file():
                raise Arret(2, f"fichier introuvable : {apres / relatif}")
        anciennes = morceaux(ancien, lire_lignes(avant / ancien))
        compte = Counter(t for _, t in anciennes)
        index = {}
        for k, (_, t) in enumerate(anciennes):
            index.setdefault(t, []).append(k)
        vus = Counter()
        for relatif in nouveaux:
            lignes = lire_lignes(apres / relatif)
            courants = morceaux_nouveau(relatif, lignes)
            extras = Counter(EXTRAS.get(relatif, {}))
            if relatif == MOTHRA_SESSION:
                extras = Counter({l: 1 for _, l in courants if l.startswith("## Invariants")})
            dernier = -1
            for n, t in courants:
                if relatif in IMPORTES and IMPORT.match(t):
                    ecarts.append(f"{relatif}:{n} : import dans un fichier importé")
                    continue
                if extras[t] > 0:
                    extras[t] -= 1
                    continue
                vus[t] += 1
                if t not in compte:
                    ecarts.append(f"{relatif}:{n} : ligne ajoutée")
                    continue
                if vus[t] > compte[t]:
                    ecarts.append(f"{relatif}:{n} : ligne en double")
                    continue
                suite = [k for k in index[t] if k > dernier]
                if not suite:
                    ecarts.append(f"{relatif}:{n} : ordre changé")
                    continue
                dernier = suite[0]
        for t, c in compte.items():
            if vus[t] < c:
                ligne = next(n for n, x in anciennes if x == t)
                ecarts.append(f"{ancien}:{ligne} : ligne absente")
    return ecarts


# --- assembler ---------------------------------------------------------------------------------------------------------------------------

def dans(racine: str, chemin: str) -> bool:
    return chemin == racine or chemin.startswith(racine.rstrip(os.sep) + os.sep)


def variante_exclue(cible: str, exclus: list) -> bool:
    """Vrai si cible désigne le contexte local autrement qu'écrit : autre casse, lien symbolique ou lien dur (comparaison périphérique + inode, F2)."""
    for e in exclus:
        if cible.casefold() == e.casefold() or os.path.realpath(cible).casefold() == os.path.realpath(e).casefold():
            return True
        try:
            a, b = os.stat(cible), os.stat(e)
        except OSError:
            continue
        if (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino):
            return True
    return False


def developper(chemin: Path, racine: str, niveau: int) -> list:
    """Les lignes du fichier, ses imports développés ; niveau : profondeur du fichier lu (0 pour le fichier donné)."""
    lignes = chemin.read_bytes().decode("utf-8").split("\n")
    sortie = []
    cloture = None
    exclus = [os.path.normpath(os.path.join(racine, e)) for e in EXCLUS]
    for ligne in lignes:
        f = FENCE.match(ligne)
        if f:
            cloture = None if cloture == f.group(1) else (cloture or f.group(1))
            sortie.append(ligne)
            continue
        m = IMPORT.match(ligne) if cloture is None else None
        if not m:
            sortie.append(ligne)
            continue
        ecrit = m.group(1)
        if ecrit.startswith("/") or ecrit.startswith("~"):
            raise ImportRefuse(ecrit, "hors du dépôt")
        cible = os.path.normpath(os.path.join(os.path.dirname(str(chemin)), ecrit))
        if cible in exclus:
            sortie.append(ligne)   # le contexte local n'est jamais ouvert : la ligne reste telle qu'écrite
            continue
        if variante_exclue(cible, exclus):
            raise ImportRefuse(ecrit, "contexte local")
        reel = os.path.realpath(cible)
        if not dans(racine, reel):
            raise ImportRefuse(ecrit, "hors du dépôt")
        if niveau + 1 > NIVEAUX_MAX:
            raise ImportRefuse(ecrit, "plus de cinq niveaux")
        if not os.path.isfile(reel):
            raise ImportRefuse(ecrit, "introuvable")
        interne = developper(Path(cible), racine, niveau + 1)
        if interne and interne[-1] == "":
            interne.pop()
        sortie.extend(interne)
    return sortie


def texte_assemble(chemin, racine=None) -> str:
    """Le texte du fichier de consignes, ses imports développés (D3) ; lève ImportRefuse (code 4) sur un import refusé. Le seul lecteur du texte des consignes."""
    chemin = Path(chemin)
    base = os.path.realpath(str(racine) if racine is not None else str(chemin.resolve().parent))
    return "\n".join(developper(Path(os.path.abspath(str(chemin))), base, 0))


# --- ligne de commande -------------------------------------------------------------------------------------------------------------------

def principal(argv: list) -> int:
    if not argv:
        raise Arret(2, USAGE)
    forme, args = argv[0], argv[1:]
    if forme == "decouper" and len(args) == 3 and args[1] == "--sortie":
        return decouper(Path(args[0]), Path(args[2]))
    if forme == "verifier" and len(args) == 2:
        ecarts = verifier(Path(args[0]), Path(args[1]))
        if ecarts:
            print("\n".join("découpe non conforme : " + e for e in ecarts))
            return 1
        print("découpe conforme")
        return 0
    if forme == "assembler" and len(args) in (1, 3) and (len(args) == 1 or args[1] == "--racine"):
        texte = texte_assemble(args[0], args[2] if len(args) == 3 else None)
        sys.stdout.buffer.write(texte.encode("utf-8"))
        sys.stdout.buffer.flush()
        return 0
    raise Arret(2, USAGE)


def main() -> int:
    try:
        return principal(sys.argv[1:])
    except Arret as e:
        print(e.message, file=sys.stderr)
        return e.code
    except UnicodeDecodeError as e:
        print(f"fichier illisible : {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
