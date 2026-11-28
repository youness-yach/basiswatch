from agent import reparer
from schema import valider
from executer import executer_outil


def historique_reel(sid):
    """Reconstruit l'historique d'un run réel : la demande, puis 2 tours d'outils avec les VRAIS résultats
    (mêmes fonctions que l'agent : aucun appel API ici, donc coût nul)."""
    messages = [{"role": "user", "content": f"Classe le snapshot {sid}."}]
    tours = [  # un tour = les outils appelés EN PARALLÈLE par le modèle (comme dans la cascade du prompt)
        ["get_market_status", "get_underlying_quote"],
        ["get_token_book", "get_corporate_actions", "compute_basis"],
    ]
    n = 0
    for noms in tours:
        appels, resultats = [], []  # le message assistant, puis le message user
        for nom in noms:
            n += 1
            id_appel = f"toolu_test_{n}"  # id unique ; le tool_result DOIT le reprendre
            texte_json, _ = executer_outil(nom, {"snapshot_id": sid})
            appels.append(
                {
                    "type": "tool_use",
                    "id": id_appel,
                    "name": nom,
                    "input": {"snapshot_id": sid},
                }
            )
            resultats.append(
                {"type": "tool_result", "tool_use_id": id_appel, "content": texte_json}
            )
        messages.append({"role": "assistant", "content": appels})
        messages.append({"role": "user", "content": resultats})
    return messages


SID = "20261123T193513Z_MSFT"
fixture = open("data/fixture_reponse_msft.json", encoding="utf-8").read()

texte_casse = fixture.replace("PAS_D_ECART", "RIEN")  # faute injectée
obj, err = valider(texte_casse, SID)
print(repr(err))  # repr montre '' (vide) ou ' ' (espaces) ou du JSON tronqué
assert obj is None

messages = historique_reel(
    SID
)  # historique avec outils : le modèle peut vérifier ses chiffres
texte_repare, usage = reparer(messages, texte_casse, err)
obj2, err2 = valider(texte_repare, SID)
print(
    "erreur après réparation :",
    err2,
    "| tokens :",
    usage.input_tokens,
    usage.output_tokens,
)
print(repr(err2))  # repr montre '' (vide) ou ' ' (espaces) ou du JSON tronqué
assert err2 is None
print("réparation : OK")
