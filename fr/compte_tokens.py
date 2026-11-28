# compte_tokens.py : combien de tokens avant de payer une réponse ? (A3 : le coût d'une itération)
import anthropic
from dotenv import load_dotenv
from tools_def import TOOLS

load_dotenv(override=True)  # le .env du projet gagne toujours
client = (
    anthropic.Anthropic()
)  # lit ANTHROPIC_API_KEY dans l'environnement ; on ne l'affiche jamais
MODELE = "claude-haiku-5-5"

messages = [{"role": "user", "content": "Classe le snapshot 20261122T162912Z_AAPL."}]

sans_outil = client.messages.count_tokens(model=MODELE, messages=messages).input_tokens


precedent = sans_outil
for n in range(1, len(TOOLS) + 1):
    total = client.messages.count_tokens(
        model=MODELE, messages=messages, tools=TOOLS[:n]
    ).input_tokens
    print(f"{n} outil(s) : {total} tokens  (+{total - precedent})")
    precedent = total
