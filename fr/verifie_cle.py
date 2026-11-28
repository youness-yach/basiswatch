# verifie_cle.py : la clé est-elle chargée et valide ? Aucun token dépensé.
import os
from dotenv import load_dotenv

load_dotenv(override=True)  # lit .env et ajoute ses lignes à l'environnement
cle = os.environ.get("ANTHROPIC_API_KEY")
if not cle:
    raise SystemExit("ANTHROPIC_API_KEY absente : vérifie le fichier .env")
print(
    "clé chargée, longueur",
    len(cle),
    "| commence par sk-ant- :",
    cle.startswith("sk-ant-"),
)  # jamais la clé elle-même

from anthropic import Anthropic

client = Anthropic()  # lit ANTHROPIC_API_KEY dans l'environnement
page = client.models.list(limit=20)  # liste les modèles : aucune génération
for modele in page.data:
    print(modele.id)
