# rag.py: mini-RAG over the issuers' documents (B5.2)
# Mechanism: split the documents into passages, score each passage on the words
# of the question (BM25), return the k best with their source.
# Nothing to install; the documents are read from docs/*.txt (project folder).
import glob
import math
import os
import re
from collections import Counter

DOCS_DIR = "docs"
PASSAGE_SIZE = 150  # words per passage (~200 tokens)
STEP = 100  # offset between two passages: 50-word overlap
K1, B = (
    1.5,
    0.75,
)  # usual BM25 parameters: K1 = repetition saturation, B = length effect

# words with no search value (present everywhere): ignored for the question and for the passages
STOP_WORDS = {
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


SUFFIXES = ("ing", "ed", "er", "es", "s", "e")  # from longest to shortest


def stem(m):
    """Cuts common endings until there are none left: issues, issued, issuer -> issu."""
    changed = True
    while changed:
        changed = False
        for suf in SUFFIXES:
            if (
                m.endswith(suf) and len(m) - len(suf) >= 4
            ):  # we keep at least 4 letters of stem
                m = m[: -len(suf)]
                changed = True
                break
    return m


def words(text):
    """Text -> list of normalised words: lowercase, without stop words, reduced to their stem."""
    items = []
    for m in re.findall(r"[a-z0-9]+", text.lower()):
        if m in STOP_WORDS or len(m) < 3:
            continue
        items.append(stem(m))
    return items


def load_passages():
    """Reads docs/*.txt and splits each file into passages of PASSAGE_SIZE words."""
    passages = []
    for filepath in sorted(glob.glob(os.path.join(DOCS_DIR, "*.txt"))):
        with open(filepath, encoding="utf-8") as f:
            all_words = (
                f.read().split()
            )  # line breaks are lost: irrelevant here
        source = os.path.basename(filepath)
        number = 0
        for begin in range(0, len(all_words), STEP):
            chunk = all_words[begin : begin + PASSAGE_SIZE]
            if begin > 0 and len(chunk) <= PASSAGE_SIZE - STEP:
                break  # remainder already contained in the previous passage
            text = " ".join(chunk)
            passages.append(
                {
                    "source": source,
                    "id": f"{source}#{number}",
                    "text": text,
                    "words": Counter(
                        words(text)
                    ),  # word -> number of occurrences in the passage
                }
            )
            number += 1
    return passages


# Index built once at import: the corpus is small (a few dozen passages)
PASSAGES = load_passages()
if not PASSAGES:
    raise RuntimeError(
        f"No document found in {DOCS_DIR}/: run the script from basiswatch/"
    )
N = len(PASSAGES)
AVG_LENGTH = sum(sum(p["words"].values()) for p in PASSAGES) / N
DF = Counter()  # DF[word] = number of passages that contain this word
for p in PASSAGES:
    for m in p["words"]:
        DF[m] += 1


def search(question, k=3):
    """Returns the k best-scored passages for the question (list of dicts with source, id, score, text)."""
    query = set(words(question))
    scores = []
    for p in PASSAGES:
        length = sum(p["words"].values())
        note = 0.0
        for m in query:
            tf = p["words"].get(m, 0)  # occurrences of the word in this passage
            if tf == 0:
                continue
            idf = math.log(
                1 + (N - DF[m] + 0.5) / (DF[m] + 0.5)
            )  # rare word = high weight
            note += (
                idf
                * tf
                * (K1 + 1)
                / (tf + K1 * (1 - B + B * length / AVG_LENGTH))
            )
        scores.append((note, p))
    scores.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "source": p["source"],
            "id": p["id"],
            "score": round(n, 2),
            "text": p["text"],
        }
        for n, p in scores[:k]
        if n > 0
    ]
