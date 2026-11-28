# diag_cle.py : d'où vient la clé et est-elle propre ? N'affiche JAMAIS la clé.
import os
from dotenv import dotenv_values


def resume(nom, cle):
    if not cle:
        print(nom, ": absente")
        return
    bords_sales = cle != cle.strip() or cle[0] in "\"'" or cle[-1] in "\"'"
    print(
        nom,
        ": longueur",
        len(cle),
        "| espaces ou guillemets aux bords :",
        bords_sales,
        "| 4 derniers caractères :",
        cle[-4:],
    )


dans_terminal = os.environ.get(
    "ANTHROPIC_API_KEY"
)  # déjà présente AVANT de lire .env ?
dans_fichier = dotenv_values(".env").get(
    "ANTHROPIC_API_KEY"
)  # ce que contient .env, sans toucher à l'environnement
resume("terminal", dans_terminal)
resume("fichier .env", dans_fichier)
print("identiques :", dans_terminal == dans_fichier)
