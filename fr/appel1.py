# appel1.py : UN appel, aucun outil exécuté. On regarde ce que le modèle demande et ce que ça coûte.
import anthropic
from dotenv import load_dotenv
from tools_def import TOOLS

load_dotenv(override=True)
client = anthropic.Anthropic()
MODELE = "claude-haiku-5-5"

# Prix en $ par million de tokens. Source : page officielle de tarification, consultée le 2026-11-23.
PRIX_ENTREE = 0.10
PRIX_SORTIE = 0.50

reponse = client.messages.create(
    model=MODELE,
    max_tokens=500,  # plafond de la RÉPONSE ; la facture sortie ne peut pas dépasser ça
    system=(
        "Tu classes des écarts de prix entre un token d'action et son action sous-jacente. "
        "Utilise les outils pour obtenir les faits. N'invente aucun chiffre."
    ),
    tools=TOOLS,
    messages=[{"role": "user", "content": "Classe le snapshot 20261122T162912Z_AAPL."}],
)

print("stop_reason :", reponse.stop_reason)
for bloc in reponse.content:
    if bloc.type == "tool_use":
        print("outil demandé :", bloc.name, bloc.input)
    elif bloc.type == "text":
        print("texte :", bloc.text)

u = reponse.usage
cout = (u.input_tokens * PRIX_ENTREE + u.output_tokens * PRIX_SORTIE) / 1_000_000
print(
    f"entrée : {u.input_tokens} tokens, sortie : {u.output_tokens} tokens, coût : {cout:.6f} $"
)
