import json
from schema import valider

SID = "20261123T193513Z_MSFT"
# Une vraie réponse valide : la dernière exécution de MSFT
texte_valide = open("data/fixture_reponse_msft.json", encoding="utf-8").read()

obj, err = valider(texte_valide, SID)
assert err is None and obj.etiquette == "PAS_D_ECART"

# Cas d'échec : à TOI d'écrire un assert pour chacun, en vérifiant que `err` n'est pas None
# a) JSON coupé (comme l'échec de ce soir) :   texte_valide[:300]
obj, err = valider(texte_valide[:300], SID)  # on APPELLE valider sur le texte abîmé
assert obj is None and err is not None
print(err)  # à lire : c'est ce que le modèle recevrait
# b) étiquette inconnue :                        texte_valide.replace("PAS_D_ECART", "RIEN")
obj, err = valider(texte_valide.replace("PAS_D_ECART", "RIEN"), SID)
assert obj is None and err is not None
print(err)
# c) mauvais snapshot :                          valider(texte_valide, "20261123T193513Z_AAPL")
obj, err = valider(texte_valide, "20261123T193513Z_AAPL")
assert obj is None and err is not None
print(err)
# d) CANDIDAT avec escalade fausse : remplace l'étiquette ET vérifie que ton model_validator refuse
obj, err = valider(texte_valide.replace("PAS_D_ECART", "CANDIDAT"), SID)
assert obj is None and err is not None
print(
    err
)  # attendu : racine: Value error, escalade doit être true pour l'étiquette CANDIDAT

print("schema : OK")
