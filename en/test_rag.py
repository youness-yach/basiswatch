# test_rag.py: is the right passage found? (B5.2 / B5.4 in miniature)
# Run from basiswatch/:  python test_rag.py
from rag import search, N

# (question in English, expected file, word that must appear in the right passage)
CASES = [
    ("who issues xStocks", "kraken_xstocks_legal.txt", "Backed Assets"),
    ("can holders redeem xStocks", "kraken_xstocks_legal.txt", "redeem"),
    ("do holders have voting rights", "kraken_xstocks_legal.txt", "voting rights"),
    (
        "countries where xStocks are not accessible",
        "kraken_xstocks_legal.txt",
        "Canada",
    ),
    (
        "what happens to my balance after a stock split",
        "kraken_corporate_actions.txt",
        "split",
    ),
    ("how are dividends paid on xStocks", "kraken_corporate_actions.txt", "dividend"),
]
THRESHOLD = 5  # set before running: at least 5 questions out of 6 with the right passage in the top 3

print(f"{N} passages indexed\n")
hit1 = hit3 = 0
for question, source, word in CASES:
    res = search(question, k=3)
    # rank (0 = first) of the first passage that comes from the right file AND contains the expected word
    rank = next(
        (
            i
            for i, r in enumerate(res)
            if r["source"] == source and word.lower() in r["text"].lower()
        ),
        None,
    )
    hit1 += rank == 0
    hit3 += rank is not None
    tokens = int(
        sum(len(r["text"].split()) for r in res) * 1.3
    )  # rough estimate: 1.3 tokens per word
    print(
        f"Q: {question}\n   expected: {source} / '{word}' -> rank {rank}   (~{tokens} tokens for the 3 passages)"
    )
    for r in res:
        print(f"   {r['score']:>6}  {r['id']:<34} {r['text'][:90]}...")
    print()

print(
    f"top-1: {hit1}/{len(CASES)} | top-3: {hit3}/{len(CASES)} (threshold {THRESHOLD}) -> {'OK' if hit3 >= THRESHOLD else 'BELOW THRESHOLD'}"
)
