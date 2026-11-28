# test_rag.py : le bon passage est-il retrouvé ? (B5.2 / B5.4 en miniature)
# Lancer depuis basiswatch/ :  python test_rag.py
from rag import rechercher, N

# (question en anglais, fichier attendu, mot qui doit figurer dans le bon passage)
CAS = [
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
SEUIL = 5  # fixé avant de lancer : au moins 5 questions sur 6 avec le bon passage dans le top 3

print(f"{N} passages indexés\n")
hit1 = hit3 = 0
for question, source, mot in CAS:
    res = rechercher(question, k=3)
    # rang (0 = premier) du premier passage qui vient du bon fichier ET contient le mot attendu
    rang = next(
        (
            i
            for i, r in enumerate(res)
            if r["source"] == source and mot.lower() in r["texte"].lower()
        ),
        None,
    )
    hit1 += rang == 0
    hit3 += rang is not None
    tokens = int(
        sum(len(r["texte"].split()) for r in res) * 1.3
    )  # estimation grossière : 1,3 token par mot
    print(
        f"Q: {question}\n   attendu : {source} / '{mot}' -> rang {rang}   (~{tokens} tokens pour les 3 passages)"
    )
    for r in res:
        print(f"   {r['score']:>6}  {r['id']:<34} {r['texte'][:90]}...")
    print()

print(
    f"top-1 : {hit1}/{len(CAS)} | top-3 : {hit3}/{len(CAS)} (seuil {SEUIL}) -> {'OK' if hit3 >= SEUIL else 'SOUS LE SEUIL'}"
)
