# diag_reparation.py : pourquoi la réparation renvoie-t-elle un tour 'thinking' sans texte ?
# Lancer : python diag_reparation.py   (6 appels, environ 0,003 $ au total)
import agent  # charge la clé API ; adapte le nom `client` plus bas si besoin
from config import MODELE, MAX_TOKENS_REPONSE
from prompt import SYSTEM_PROMPT
from tools_def import TOOLS
from schema import valider

SID = "20261123T193513Z_MSFT"
fixture = open("data/fixture_reponse_msft.json", encoding="utf-8").read()
casse = fixture.replace("PAS_D_ECART", "RIEN")  # faute injectée dans le TEXTE du modèle
_, err = valider(casse, SID)  # le vrai message de validation

# Historique minimal : demande, réponse cassée, message d'erreur (comme dans reparer)
base = [
    {"role": "user", "content": f"Classe le snapshot {SID}."},
    {"role": "assistant", "content": casse},
    {
        "role": "user",
        "content": f"Ta réponse est invalide : {err}. Renvoie le JSON corrigé.",
    },
]
# Variante C : même chose, avec une consigne explicite en plus
consigne = base[:-1] + [
    {
        "role": "user",
        "content": base[-1]["content"]
        + " Réponds uniquement par le JSON, sans appeler d'outil.",
    }
]

VARIANTES = {
    "A actuel (outils + tool_choice none)": dict(
        messages=base, tools=TOOLS, tool_choice={"type": "none"}
    ),
    "B sans outils": dict(messages=base),
    "C consigne explicite": dict(
        messages=consigne, tools=TOOLS, tool_choice={"type": "none"}
    ),
}

for nom, kwargs in VARIANTES.items():
    for essai in (1, 2):
        r = agent.client.messages.create(  # `client` : le nom utilisé dans ton agent.py
            model=MODELE, max_tokens=MAX_TOKENS_REPONSE, system=SYSTEM_PROMPT, **kwargs
        )
        types = [b.type for b in r.content]
        print(
            nom,
            "| essai",
            essai,
            "|",
            r.stop_reason,
            types,
            "| sortie :",
            r.usage.output_tokens,
        )
