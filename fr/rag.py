# rag.py : mini-RAG sur les documents des émetteurs (B5.2)
# Mécanisme : découper les documents en passages, noter chaque passage selon les mots
# de la question (BM25), renvoyer les k meilleurs avec leur source.
# Aucune dépendance à installer ; les documents sont lus dans docs/*.txt (dossier du projet).
import glob
import math
import os
import re
from collections import Counter

DOSSIER_DOCS = "docs"
TAILLE_PASSAGE = 150  # mots par passage (~200 tokens)
PAS = 100  # décalage entre deux passages : chevauchement de 50 mots
K1, B = (
    1.5,
    0.75,
)  # paramètres BM25 usuels : K1 = saturation de la répétition, B = effet de la longueur

# mots sans valeur de recherche (présents partout) : on les ignore pour la question et pour les passages
MOTS_VIDES = {
    "the",
    "and",
    "for",
    "are",
    "not",
    "you",
    "your",
    "that",
    "this",
    "with",
    "from",
    "have",
    "has",
    "was",
    "were",
    "will",
    "can",
    "may",
    "any",
    "all",
    "its",
    "their",
    "they",
    "them",
    "what",
    "which",
    "who",
    "how",
    "does",
    "into",
    "than",
    "then",
    "also",
    "such",
    "been",
    "being",
    "these",
    "those",
    "other",
    "more",
    "most",
    "some",
    "about",
    "would",
    "could",
    "should",
    "our",
    "out",
    "but",
    "when",
    "where",
    "while",
    "each",
    "per",
    "one",
    "two",
}


SUFFIXES = ("ing", "ed", "er", "es", "s", "e")  # du plus long au plus court


def racine(m):
    """Coupe les terminaisons courantes jusqu'à ce qu'il n'y en ait plus : issues, issued, issuer -> issu."""
    change = True
    while change:
        change = False
        for suf in SUFFIXES:
            if (
                m.endswith(suf) and len(m) - len(suf) >= 4
            ):  # on garde au moins 4 lettres de racine
                m = m[: -len(suf)]
                change = True
                break
    return m


def mots(texte):
    """Texte -> liste de mots normalisés : minuscules, sans mots vides, ramenés à leur racine."""
    liste = []
    for m in re.findall(r"[a-z0-9]+", texte.lower()):
        if m in MOTS_VIDES or len(m) < 3:
            continue
        liste.append(racine(m))
    return liste


def charger_passages():
    """Lit docs/*.txt et découpe chaque fichier en passages de TAILLE_PASSAGE mots."""
    passages = []
    for chemin in sorted(glob.glob(os.path.join(DOSSIER_DOCS, "*.txt"))):
        with open(chemin, encoding="utf-8") as f:
            tous_les_mots = (
                f.read().split()
            )  # on perd les retours à la ligne : sans importance ici
        source = os.path.basename(chemin)
        numero = 0
        for debut in range(0, len(tous_les_mots), PAS):
            morceau = tous_les_mots[debut : debut + TAILLE_PASSAGE]
            if debut > 0 and len(morceau) <= TAILLE_PASSAGE - PAS:
                break  # reste déjà contenu dans le passage précédent
            texte = " ".join(morceau)
            passages.append(
                {
                    "source": source,
                    "id": f"{source}#{numero}",
                    "texte": texte,
                    "mots": Counter(
                        mots(texte)
                    ),  # mot -> nombre d'occurrences dans le passage
                }
            )
            numero += 1
    return passages


# Index construit une fois à l'import : le corpus est petit (quelques dizaines de passages)
PASSAGES = charger_passages()
if not PASSAGES:
    raise RuntimeError(
        f"Aucun document trouvé dans {DOSSIER_DOCS}/ : lance le script depuis basiswatch/"
    )
N = len(PASSAGES)
LONGUEUR_MOYENNE = sum(sum(p["mots"].values()) for p in PASSAGES) / N
DF = Counter()  # DF[mot] = nombre de passages qui contiennent ce mot
for p in PASSAGES:
    for m in p["mots"]:
        DF[m] += 1


def rechercher(question, k=3):
    """Renvoie les k passages les mieux notés pour la question (liste de dicts avec source, id, score, texte)."""
    requete = set(mots(question))
    notes = []
    for p in PASSAGES:
        longueur = sum(p["mots"].values())
        note = 0.0
        for m in requete:
            tf = p["mots"].get(m, 0)  # occurrences du mot dans ce passage
            if tf == 0:
                continue
            idf = math.log(
                1 + (N - DF[m] + 0.5) / (DF[m] + 0.5)
            )  # mot rare = poids fort
            note += (
                idf
                * tf
                * (K1 + 1)
                / (tf + K1 * (1 - B + B * longueur / LONGUEUR_MOYENNE))
            )
        notes.append((note, p))
    notes.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "source": p["source"],
            "id": p["id"],
            "score": round(n, 2),
            "texte": p["texte"],
        }
        for n, p in notes[:k]
        if n > 0
    ]
