import agent

vrai_valider = agent.valider
appels = {"n": 0}


def valider_qui_echoue_une_fois(texte, sid):
    appels["n"] += 1
    if appels["n"] == 1:  # le premier appel échoue exprès
        return None, "etiquette: faute injectée pour le test"
    return vrai_valider(texte, sid)  # les suivants sont réels


agent.valider = (
    valider_qui_echoue_une_fois  # lancer_agent utilise le nom global `valider`
)
r = agent.lancer_agent("20261122T162912Z_AAPL")  # week-end : exécution courte

assert r["valide_du_premier_coup"] is False and r["valide"] is True
assert r["reponse_initiale"] is not None
assert r["trace"][-1]["iteration"] == "reparation"
print("intégration réparation : OK", r["cout_usd"])
