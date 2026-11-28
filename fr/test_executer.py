from executer import executer_outil

texte, err = executer_outil(
    "get_market_status", {"snapshot_id": "20261122T162912Z_AAPL"}
)
assert err is False and '"session":"weekend"' in texte

texte, err = executer_outil("outil_inventé", {"snapshot_id": "x"})
assert err is True and "outil inconnu" in texte

texte, err = executer_outil("get_market_status", {})  # argument manquant
assert err is True

# Le modèle essaie de choisir Q : il doit être ignoré et remplacé par Q_REF_USD (1000)
texte, err = executer_outil(
    "get_token_book", {"snapshot_id": "20261122T162912Z_AAPL", "q_usd": 999999}
)
assert err is False and '"q_usd":1000' in texte
print("executer : OK")
