# test_regles.py : compare les règles en code aux étiquettes déjà obtenues avec l'agent. Aucun appel API.
from regles import regles_seules

ATTENDU = {
    "20261122T162912Z_AAPL": "MARCHE_FERME",  # week-end
    "20261123T193513Z_MSFT": "PAS_D_ECART",  # séance régulière
    "20261123T193513Z_AAPL": "PAS_D_ECART",
    "20261123T193513Z_NVDA": "PAS_D_ECART",
    "20261123T193513Z_TSLA": "PAS_D_ECART",
}

for sid, attendu in ATTENDU.items():
    r = regles_seules(sid)
    print(sid, r, "OK" if r["etiquette"] == attendu else f"ÉCART (attendu {attendu})")
