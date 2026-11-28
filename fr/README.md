# BasisWatch

Un agent qui surveille les écarts de prix entre des actions américaines tokenisées et leur action sous-jacente, et qui **classe chaque écart** : vraie opportunité à faire valider, ou cas limite qui la rend illusoire. Lecture seule, données publiques, aucune exécution.

État au 24 novembre 2026 : l'agent de base (outils, boucle, validation, traces) est enveloppé dans un graphe LangGraph avec une critique en code et une validation humaine par interruption. L'évaluation chiffrée et la variante multi-agents restent à faire (voir les sections concernées).

## 1. Contexte et objectif

Une action tokenisée (ici les xStocks, sur Kraken) a deux prix : celui du token, négociable 24 h/24 pour certains titres et 5 j/7 pour les autres, et celui de l'action sous-jacente, qui n'est cotée que pendant les séances américaines. Un écart entre les deux n'est pas toujours une opportunité. Il peut venir d'un marché fermé, de frais qui le mangent, d'un carnet trop mince pour une taille réaliste, d'une donnée périmée ou d'un événement sur le titre.

Pour un snapshot (le carnet du token et le prix du sous-jacent à un instant donné), l'agent calcule les écarts, applique des règles ordonnées et rend : une étiquette parmi 10, une justification de 50 mots maximum, les chiffres sur lesquels elle repose, et un indicateur d'escalade vers un humain.

**Ce que l'outil ne fait pas** : aucun compte, aucune clé de trading, aucun ordre. Il ne mesure pas un gain réalisable, seulement un écart constaté sur un snapshot. Ce n'est pas un bot de trading.

## 2. Décomposition : code, LLM ou humain

| Étape | Qui | Pourquoi |
|---|---|---|
| Prix moyen pour une taille, écarts bruts et nets, sessions US, âges des données | Code (outils Python) | Calculs exacts, rejouables, testés |
| Choix des outils, application des règles, justification | LLM (Claude Haiku 5.5) | Jugement sur des règles ordonnées, rédaction |
| Taille de référence, seuils, plafonds | Code (`config.py`) | Le modèle ne les choisit jamais |
| Forme de la réponse | Code (Pydantic) | Le texte du modèle n'est jamais pris tel quel |
| Critique de l'étiquette | Code (`regles.py`) | Recalcule la cascade sans LLM : le contrôle ne dépend pas du modèle |
| Validation des cas `CANDIDAT` et `NON_CLASSABLE`, des désaccords et des échecs de l'agent | Humain (interruption LangGraph) | Le graphe se met en pause et attend sa réponse |

## 3. Sources de données et limites

- **Carnet du token** : carnet d'ordres public (xStocks, Kraken), parcouru sur 25 niveaux maximum.
- **Sous-jacent** : barres d'une minute (yfinance). Une seule valeur de prix par instant (la clôture de la dernière barre).
- **Snapshots** : 35 snapshots sur 7 passes les 22 et 23 novembre 2026, dans `data/snapshots.jsonl`, jamais modifiés. Une seule passe est en séance régulière (23 nov., 19:35 UTC) ; d'autres passes sont prévues.

Ce qui a été mesuré :
- Les écarts s'effondrent à l'ouverture américaine (AAPL : environ +138 bp avant, +1 bp après). Le week-end, l'écart reste stable sur les cinq passes du dimanche.
- Le prix médian (milieu du carnet) surestime l'écart : sur MSFT, +78 bp au milieu contre +11,5 bp au prix exécutable.
- Le bruit d'une minute sur le prix du sous-jacent est de 8 à 22,5 bp en séance régulière.
- Le carnet peut contenir des niveaux périmés : sur MSFT, le meilleur ask date de plus de 27 h.

Limites connues :
- Le demi-spread du sous-jacent n'est pas mesuré (hypothèse : 0).
- Les dividendes et divisions d'actions ne sont pas collectés : l'outil renvoie `non_collecte` et la justification le signale.
- Les frais sont des scénarios (10 et 80 bp), à sourcer et dater.
- Peu de séances régulières dans les données pour l'instant.
- Le premier appel yfinance échoue souvent ; l'échauffement a demandé 2 essais le 24 novembre à 14:35 UTC et 6 essais à 15:30.

## 4. Architecture

**Cinq outils**, en lecture seule, qui prennent tous un `snapshot_id` :

| Outil | Rend |
|---|---|
| `get_market_status` | session US (heure de l'Est), marché ouvert ou non, âge du sous-jacent, statut de la paire |
| `get_underlying_quote` | dernier prix, heure de la dernière barre, âge en minutes |
| `get_token_book` | prix moyens ask et bid pour la taille de référence, spread, âge de la dernière mise à jour, absorption |
| `get_corporate_actions` | `non_collecte` pour l'instant |
| `compute_basis` | écarts bruts dans les deux sens, écarts nets pour 10 et 80 bp de frais |

Les deux écarts sont **directionnels** : « token cher » (vendre le token au prix moyen du bid, acheter l'action) et « token bon marché » (acheter le token au prix moyen de l'ask, vendre l'action). Un écart négatif n'est jamais un profit.

**Boucle** (`agent.py`) : le modèle appelle les outils en deux tours (statut et cote, puis carnet, événements et écarts), puis répond. Le répartiteur (`executer.py`) ne lève jamais d'exception : une erreur d'outil revient au modèle comme donnée. La taille de référence est injectée par le code ; le modèle ne voit que `snapshot_id`.

**Règles du prompt, dans l'ordre :**

| # | Étiquette | Condition |
|---|---|---|
| 1 | `NON_CLASSABLE` | pas de cote pour le sous-jacent (escalade) |
| 2 | `MARCHE_FERME` | nuit, week-end, jour férié |
| 3 | `DONNEE_PERIMEE` | marché ouvert et (barre de plus de 5 min ou carnet de plus de 120 s) |
| 4 | `EVENEMENT_TITRE` | événement sur le titre (non évaluable tant que non collecté) |
| 5 | `LIQUIDITE` | le carnet n'absorbe pas la taille de référence |
| 6 | `PAS_D_ECART` | aucun des deux écarts bruts n'atteint la marge |
| 7 | `FRAIS` | un écart brut atteint la marge, aucun écart net (frais 10 bp) |
| 8 | `CANDIDAT` | un écart net atteint la marge (escalade) |

`INTER_EMETTEURS` et `ACCES_CREATION` existent dans la liste mais ne sont jamais attribuées : l'agent n'a pas la donnée pour les distinguer.

**Paramètres** (`config.py`) : taille de référence 1 000 $, frais 10 et 80 bp, barre 5 min, carnet 120 s, marge 25 bp (provisoire), 6 itérations et 20 000 tokens cumulés au maximum, 1 500 tokens de réponse.

**Graphe** (`graphe.py`, LangGraph) : la boucle de l'agent devient un nœud, entouré de nœuds en code.

classer (agent LLM) → critique (code) → rapport, avec un détour par validation_humaine quand il faut.

- `classer` appelle la boucle de l'agent telle quelle.
- `critique` recalcule l'étiquette avec `regles.py` (la cascade ci-dessus appliquée en code) et la compare à celle du modèle.
- Une arête conditionnelle, écrite en code, envoie vers l'humain si l'agent n'a pas de réponse valide, si la critique est en désaccord, ou si la réponse demande une escalade.
- `validation_humaine` met le graphe en pause avec `interrupt()` ; la reprise se fait avec le même `thread_id`.
- `rapport` ajoute une ligne par run à `data/decisions.jsonl`.

**Point d'entrée et modes.** `python run.py` enchaîne la collecte (`collect.py`, lancé comme programme séparé : je n'ai pas voulu modifier du code déjà testé), le graphe (classer → critique → contexte pour FRAIS, LIQUIDITE et CANDIDAT → validation humaine si escalade ou désaccord → rapport), puis écrit un rapport texte horodaté dans `rapports/`. Options : `--rejouer` (sans collecte : rejoue le dernier lot enregistré), `--snapshot ID [ID...]` (cas précis, réels ou synthétiques), `--mode fixe|boucle` (défaut : enchaînement fixe), `--note` (description du rapport).

**Structure du dépôt.** Pipeline : `collect.py`, `outils.py`, `tools_def.py`, `executer.py`, `agent.py`, `agent_plan.py`, `contexte.py`, `rag.py`, `graphe.py`, `run.py`, `rapport_txt.py`. Mesure : `evaluer.py`, `essai_contexte.py`, `lis_repetitions.py`, `lis_rag.py`. Tests : `test_rag.py`, `test_graphe.py`. Données dans `data/`, rapports dans `rapports/`.

## 5. Garde-fous et auditabilité

**Ce que contient la trace.** Chaque exécution ajoute une ligne à `data/traces.jsonl` : l'identifiant du snapshot, le motif d'arrêt, la réponse finale et l'objet validé, les tokens et le coût, et, pour chaque itération, les outils appelés avec leurs arguments, leurs résultats et leurs erreurs. Les messages complets ne sont pas stockés.

**Ce qu'on peut vérifier.** Les outils sont déterministes et en lecture seule sur des snapshots figés : on peut les rejouer et retrouver les mêmes résultats, puis contrôler à la main que chaque chiffre cité figure dans un résultat d'outil. Le coût se recalcule à partir des tokens. Le texte du modèle, lui, n'est pas reproductible d'une exécution à l'autre. Le contrôle automatique des chiffres cités reste à construire (évaluation).

**Motifs d'arrêt** : `final`, `repetition` (même outil, mêmes arguments), `erreurs_outils` (deux erreurs), `plafond_tokens`, `plafond_iterations`, `sortie_tronquee` (réponse coupée par la limite de tokens), `json_invalide`.

**Validation** : la réponse est validée par un schéma Pydantic (étiquette dans la liste, justification de 50 mots maximum, au moins un chiffre cité, escalade obligatoire pour `CANDIDAT` et `NON_CLASSABLE`). En cas d'échec, une seule réparation est tentée en renvoyant au modèle le message d'erreur ; si elle échoue aussi, l'arrêt est `json_invalide` et rien n'est inventé.

**Critique et validation humaine.** Après l'agent, `regles.py` recalcule l'étiquette sans LLM. Sur les cinq snapshots déjà classés (AAPL du week-end ; MSFT, AAPL, NVDA et TSLA de la séance du 23 novembre), les règles en code et l'agent donnent la même étiquette. Un run complet du graphe sur TSLA se termine sans intervention humaine (accord, 0,001259 $). Les quatre chemins du graphe (accord, désaccord, escalade, agent sans réponse) sont testés avec un faux agent, sans appel API ; le cas où l'agent échoue, comme l'arrêt sur répétition de TSLA, est donc routé vers l'humain, mais je ne l'ai pas encore observé en conditions réelles.

**Limites mesurées** : sur 12 exécutions du 23 novembre, 11 réponses finales valides du premier coup et 1 arrêt sur répétition (TSLA, itération 3, `get_market_status` rappelé). La cause n'est pas établie : le raisonnement du modèle est masqué, et cinq nouveaux essais sur le même snapshot n'ont pas reproduit l'échec. La réparation n'a pas encore été nécessaire en conditions réelles ; elle est testée par injection de faute.
Limites du graphe : la critique compare seulement les étiquettes, pas encore les chiffres cités (prévu en évaluation). Le checkpointer est en mémoire : si le programme est fermé pendant une pause, la reprise est perdue (un checkpointer SQLite règlerait ce point).

**Validation humaine au terminal.** Quand le graphe fait une pause (candidat, cas non classable, désaccord entre l'agent et les règles), `run.py` affiche l'étiquette de l'agent et des règles, la critique, la justification, les chiffres cités et le contexte, puis attend `valider` ou `rejeter`. La décision est écrite dans le rapport.

**Deux traces.** `data/decisions.jsonl` est le journal pour la machine (une ligne par cas, ajout seulement). `rapports/AAAA-MM-JJ_HHMMSS.txt` est le document lisible : titre horodaté, description, une section par ticker.
Limite : le checkpointer est en mémoire, donc la pause ne survit pas à la fin du programme ; une exécution planifiée sans personne demanderait un checkpointer sur fichier. La décision humaine n'a pas de champ de commentaire.

## 6. Évaluation

**Seuils de réussite, fixés le 24 novembre 2026 avant toute mesure, non modifiés ensuite :**

| Mesure | Seuil |
|---|---|
| Exactitude de l'agent contre mes étiquettes | au moins 90 % |
| JSON invalide (`arret = json_invalide`) | au plus 5 % |
| Arrêt sur répétition (`arret = repetition`) | au plus 5 % |
| Coût par snapshot | au plus 0,002 $ |

**Protocole.** Les 40 snapshots ont été étiquetés (`data/etiquettes.csv`) en appliquant la taxonomie à des fiches brutes qui ne montrent ni l'étiquette de l'agent ni celle des règles, avant tout lancement de l'un ou de l'autre ; 26 étiquettes sont de moi, 14 ont été complétées avec l'aide de Claude à partir des mêmes fiches, puis relues par moi. Sept étiquettes sont possibles (`EVENEMENT_TITRE` est exclue faute de données ; `INTER_EMETTEURS` et `ACCES_CREATION` ne sont jamais attribuées). Les cas proches d'un seuil sont marqués « limite » dans la note. Je compare l'agent et les règles en code seules (base de comparaison à coût nul) sur : exactitude globale et par étiquette (avec les effectifs), taux de JSON invalide, taux de répétition, taux d'escalade, coût par snapshot.
Les seuils s'appliquent à chaque jeu séparément (réel, puis synthétique) : un bon score sur l'un ne compense pas un mauvais score sur l'autre.

**Ce que cette mesure dit et ne dit pas.** Mes étiquettes sont mon jugement appliqué aux mêmes chiffres que ceux de l'agent : l'évaluation montre si l'agent et les règles reproduisent mon jugement, pas si la taxonomie est juste. Je m'attends à un échantillon déséquilibré (surtout `MARCHE_FERME` et `PAS_D_ECART`) : les étiquettes rares auront trop peu d'exemples pour une exactitude fiable, et je l'affiche au lieu de l'arrondir.

**Expériences prévues** : niveau d'effort du modèle (bas, moyen, haut), stratégie d'appel des outils (les cinq d'un coup contre cascade), Haiku contre Sonnet.

**Cas limites synthétiques.** Les données réelles n'exercent que trois étiquettes sur sept (`MARCHE_FERME`, `NON_CLASSABLE`, `PAS_D_ECART`). Pour tester les autres règles, `fabrique_cas_limites.py` modifie de vrais snapshots de la séance du 24 novembre (barre ou carnet vieilli, carnet asséché, prix du sous-jacent décalé) : 10 snapshots dont l'étiquette est connue par construction (2 `DONNEE_PERIMEE`, 2 `LIQUIDITE`, 3 `FRAIS`, 3 `CANDIDAT`), stockés à part (`data/snapshots_synth.jsonl`, `data/etiquettes_synth.csv`). Ces cas sont nets : ils vérifient que chaque règle est appliquée, pas que l'agent résiste à des données ambiguës. Les résultats réels et synthétiques sont toujours rapportés séparément.

**Résultats (24 novembre 2026, Haiku 5.5, deux runs identiques `base` et `base2`).**

| Mesure | `base` réel (40) | `base2` réel (40) | `base` synth. (10) | `base2` synth. (10) | Seuil |
|---|---|---|---|---|---|
| Exactitude de l'agent | 95,0 % | 100 % | 90,0 % | 100 % | ≥ 90 % |
| Exactitude des règles en code | 100 % | 100 % | 100 % | 100 % | |
| JSON invalide | 0 % | 0 % | 0 % | 0 % | ≤ 5 % |
| Arrêt sur répétition | 5,0 % | 0 % | 10,0 % | 0 % | ≤ 5 % |
| Coût moyen par snapshot | 0,000978 $ | 0,000987 $ | 0,001249 $ | 0,001274 $ | ≤ 0,002 $ |

Deux runs identiques ont donné des résultats différents : dans `base`, trois snapshots se sont arrêtés sur une répétition d'outil (aucune réponse) ; dans `base2`, ces trois mêmes snapshots ont réussi et aucun arrêt n'a eu lieu. L'échec est donc aléatoire, pas lié au snapshot. Cumul sur les deux runs avant ajout des cinq derniers snapshots : 3 arrêts sur 100 (environ 3 %, intervalle à 95 % d'environ 1 à 8 %). Aucune étiquette fausse : les 97 réponses données sont justes. Un seul run ne suffit donc pas, et une différence de quelques points entre deux configurations est du bruit : chaque comparaison utilise au moins deux runs.

Les règles en code obtiennent 100 % pour 0 $, mais mes étiquettes ont été posées avec la même cascade : ce score ne prouve pas que la cascade soit juste. Sur ce périmètre, l'agent n'améliore donc pas l'exactitude par rapport aux règles ; il apporte une justification lisible, une trace et une réponse structurée, au prix d'environ 0,001 $ par snapshot et de quelques pour cent d'abandons.

**Effet de l'effort et du modèle (24 novembre 2026, 55 snapshots par run : 45 réels et 10 synthétiques).** L'effort règle combien le modèle réfléchit avant de répondre.

| Configuration | Réponses justes | Arrêts sans réponse | Réparations | Coût total | Durée moyenne par snapshot |
|---|---|---|---|---|---|
| Haiku 5.5, `low` (run 1) | 55/55 | 0 | 0 | 0,0576 $ | 3,5 s |
| Haiku 5.5, `low` (run 2) | 54/55 | 1 (répétition) | 1 | 0,0574 $ | 3,6 s |
| Haiku 5.5, `medium` | 53/55 | 2 (répétition) | 1 | 0,0591 $ | 3,8 s |
| Haiku 5.5, `high` | 53/55 | 2 (1 répétition, 1 sortie tronquée) | 0 | 0,0647 $ | 4,5 s |
| Sonnet 5.5, `low` | 55/55 | 0 | 7 | 1,095 $ | 4,4 s |

Toutes les réponses données sont justes, quels que soient l'effort et le modèle : ni l'un ni l'autre ne change la justesse, seulement le nombre de fois où l'agent répond. J'avais prédit que `low` serait le moins exact : c'était faux. Cumulés, les runs `low` ont 1 arrêt sur 110 contre 7 sur 210 pour les autres, mais l'écart n'est pas significatif (environ une chance sur six de l'obtenir par hasard). `high` coûte environ 9 % de plus que `medium` et est plus lent sans rien apporter ; il a produit un arrêt d'un type nouveau (sortie tronquée), cohérent avec le fait que la réflexion compte dans la limite de 1 500 tokens de réponse (hypothèse non vérifiée dans la trace). L'effort pèse peu sur le coût parce que l'essentiel de la facture vient des ~2 260 tokens fixes renvoyés à chaque itération.

Sonnet donne la même justesse pour 19 fois le coût, soit environ 10 fois mon seuil de 0,002 $ par snapshot, et sa latence reste proche (4,4 s). Il n'a eu aucun arrêt, mais 0 sur 55 ne permet pas de conclure sur ce point. Il a nécessité 7 réparations, toutes rattrapées par la validation : c'est le cas où le mécanisme de réparation se montre utile. Je retiens Haiku en `low`. Mon jeu de test ne peut pas montrer qu'un modèle plus puissant fait mieux, puisque les règles en code atteignent déjà 100 % : ce que l'agent apporte ici, c'est la justification, la trace et l'escalade, pas la justesse de l'étiquette.

**Latence.** Environ 3,5 à 4,5 s par snapshot avec Haiku selon l'effort, 4,4 s avec Sonnet (appels séquentiels, deux ou trois itérations).

**Recherche dans les documents des émetteurs (B5, étape 2).** Trois étiquettes ne se décident pas avec des données de marché (ACCES_CREATION, INTER_EMETTEURS, EVENEMENT_TITRE) : la réponse est dans les documents de l'émetteur. J'ai écrit une recherche par mots-clés (BM25, sans dépendance) sur deux documents de Kraken (page juridique xStocks et article sur les opérations sur titres, 19 passages de 150 mots, chevauchement de 50 mots). Test sur 6 questions fixées avant de lancer, seuil de 5 bonnes sur 6 dans le top 3.

Premier essai : 3/6. Deux causes : mon stemming ne réduisait pas « issues » et « issued » à la même racine, et mon second document était la version française alors que mes questions étaient en anglais (la recherche par mots-clés ne fait aucun lien entre langues). Après correction du stemming et passage du document en anglais : 5/6. Ce score est optimiste, car j'ai adapté le code après avoir vu les échecs. La question « who issues xStocks » échoue encore : la phrase qui nomme l'émetteur est battue par des passages qui répètent le mot « Issuer ». Le correctif prévu est que l'agent écrive sa requête avec les mots probables du passage plutôt qu'une question. En production, des embeddings (représentations vectorielles) permettraient de chercher d'une langue à l'autre.

**Passage frais du 24 novembre (19:30 UTC).** J'ai étiqueté les cinq snapshots avec la fiche brute, avant tout run de l'agent, puis lancé l'agent une seule fois (`avant_rag`, Haiku 5.5, effort `low`) : 5 sur 5 corrects, et 50 sur 50 sur l'ensemble du jeu réel (0,001024 $ et 3,4 s par snapshot en moyenne). Sur le jeu synthétique : 9 sur 10, avec un arrêt sur répétition.

Dans tous les passages en séance ouverte, l'écart brut maximal observé est de 6,53 bp : ma marge de 25 bp n'a jamais été approchée dans les données réelles, donc l'étiquette CANDIDAT n'est testée que sur des cas synthétiques.

**Contexte de l'émetteur : trois essais, sur les mêmes 8 cas synthétiques (FRAIS, LIQUIDITE, CANDIDAT) et 2 témoins.**
Essai 1 (consigne « résume les passages ») : 8/8 contextes avec une source valide, mais les 3 CANDIDAT étaient génériques (risques de marché en général, rien sur le rachat). Coût 0,0004 à 0,0005 $ au lieu des 0,0003 $ attendus : la réflexion du modèle domine la sortie.
Essai 2 (requête CANDIDAT changée en « redemption Backed fee ») : 2 contextes tronqués à `max_tokens=800` (sortie jusqu'à 1029 tokens ailleurs) et 0/3 CANDIDAT parlant de rachat. Ma première hypothèse (le stemmer ne relie pas « redeem » à « redemption ») était fausse : le passage de rachat était déjà retrouvé.
Essai 3 (une question par étiquette, abstention autorisée, plafond relevé à 1500, justification de l'agent retirée du message) : 0 troncature, 0 chiffre du snapshot dans un contexte, 0 contexte sur les 2 témoins, CANDIDAT 2/3 avec rachat et `#15` (un cas s'est abstenu sur les mêmes passages que les deux autres : l'abstention n'est pas stable), FRAIS et LIQUIDITE pertinents. Coût de l'étape : 0,00017 à 0,00064 $ (moyenne ≈ 0,00037 $), sans seuil fixé à l'avance pour cet essai.

| Mesure (attente fixée avant) | Résultat `final` | Verdict |
|---|---|---|
| Réparations ≤ 2/60 | 0/60 | OK |
| Répétition réel ≤ 5 % | 0/50 (taux de base ≈ 2 % : un run de 60 ne permet pas de conclure) | OK |
| Coût moyen réel ≤ 0,0011 $ | 0,001020 $ | OK |
| Exactitude réel / synth | 100 % / 100 % | OK |
| Contexte : 8/8 avec source valide, 0/2 sur les témoins | 8/8, 0/2 | OK |
| Coût de l'étape contexte ≤ 0,0003 $ | 0,00039 à 0,00052 $ | **Raté** |

Limites. Les essais 2 et 3 ont été ajustés sur les mêmes 3 cas CANDIDAT : le résultat n'est pas un test indépendant. Le document dit seulement que le rachat auprès de Backed se fait « pour des frais supplémentaires », sans montant (renvoi au prospectus) ; le contexte ne peut donc pas chiffrer le coût du rachat. Le garde-fou vérifie les identifiants de source, pas la fidélité de la phrase. Les contextes FRAIS mentionnent aussi le rachat, ce qui déborde de la question. Le document indique un prix d'achat égal au prix de marché + 1,0 % de spread (sans frais en USD ou USDG) : mon scénario haut de 80 bp est donc inférieur au spread documenté, et je n'ai pas vérifié s'il s'applique aux ordres du carnet (mes écarts viennent du carnet) ou seulement à Instant Buy. Un frais plus élevé réduit l'écart net : moins de CANDIDAT, jamais plus.

Le test suivant retire l'appel du planificateur (le code choisit les 5 outils) : configuration `fixe`. Attentes fixées avant : exactitude 100 %, coût moyen réel inférieur à celui de `plan` (je m'attendais à 0,0003 à 0,0005 $), durée ≤ 3,2 s. Elles sont toutes tenues.

| Configuration | Exactitude réel / synth | Coût moyen réel | Coût moyen synth | Durée (réel) |
|---|---|---|---|---|
| Boucle (`final`) | 100 % / 100 % | 0,001020 $ | 0,001212 $ | 3,5 s |
| Planificateur (`plan`, `plan2`) | 100 % / 100 % | 0,000599 $ et 0,000594 $ | 0,000691 $ et 0,000657 $ | 3,7 s |
| Enchaînement fixe (`fixe`, `fixe2`) | 100 % / 100 % | 0,000439 $ et 0,000454 $ | 0,000472 $ et 0,000530 $ | 2,6 s et 2,7 s |

Lecture : l'enchaînement fixe coûte 56 % de moins que la boucle (59 % sur les cas synthétiques) et environ 25 % de moins que la variante avec planificateur ; l'appel du planificateur coûtait ≈ 0,00015 $ et ≈ 1 s pour un plan identique dans 120 cas sur 120.

## 7. Analyse des erreurs

Incidents rencontrés pendant la construction :

| Symptôme | Cause | Correction |
|---|---|---|
| JSON invalide sur MSFT | Réponse tronquée : le raisonnement du modèle consommait les 800 tokens autorisés | Limite portée à 1 500, motif d'arrêt `sortie_tronquee` |
| Répétition d'outil sur MSFT | Règle 6 ambiguë (« le plus grand écart ») | Règle réécrite, étiquette `PAS_D_ECART` ajoutée |
| Réparation sans texte | Outils bloqués sans consigne : le modèle s'arrêtait après son raisonnement (2 essais sur 3) | Consigne explicite dans le message de réparation |
| Réparation avec chiffres retirés | Test sans résultats d'outils dans l'historique : le modèle a retiré les chiffres qu'il ne pouvait pas sourcer | Test refait avec un historique réaliste (3 essais sur 3 valides) |
| Répétition d'outil sur TSLA | Inconnue (1 sur 12) | À mesurer en évaluation |
| Arrêt sur répétition (8 cas sur 380 exécutions de Haiku, environ 2 %) | Le modèle rappelle un outil déjà appelé avec les mêmes arguments. Les arrêts ne sont pas répartis au hasard : 4 sur 49 exécutions de snapshots sans cotation (8 %), 3 sur 7 exécutions de SYNTH-01_AAPL, et 1 sur 324 pour tous les autres. Hypothèse non vérifiée pour les snapshots sans cotation : deux règles s'appliquent (cotation absente et marché fermé) et le modèle revérifie le statut du marché. Cause inconnue pour SYNTH-01_AAPL | Aucune pour l'instant : le graphe envoie la réponse manquante à la validation humaine. Piste : lever l'ambiguïté entre les règles 1 et 2 dans le prompt |
| Sortie tronquée avec l'effort `high` (1 cas sur 55) | La réponse a atteint la limite de tokens avant la fin du JSON. Hypothèse : la réflexion compte dans la limite de 1 500 tokens de réponse, donc plus d'effort peut l'épuiser. Non vérifiée : la trace donne les tokens totaux du run, pas ceux de l'appel tronqué | Effort `low` retenu ; si on utilisait `high`, il faudrait relever la limite |
| Réponse invalide au premier essai (avec le prompt enrichi : 9 cas sur 50 ; Sonnet : 7 sur 55) | Le modèle enveloppe son JSON dans une balise de code (```json) alors que le prompt l'interdit, et l'analyseur JSON échoue au premier caractère. Établi en relisant `reponse_initiale` pour les 9 cas de Haiku ; pour Sonnet, le message d'erreur est identique mais je n'ai pas relu les réponses. Mon hypothèse précédente (valeur vide) était fausse | Analyseur tolérant : je retire la balise avant de valider (le contenu est bon, seule la forme est en cause). La réparation reste en place pour les vrais JSON invalides |
| Étape contexte : plafond `max_tokens=800` trop juste (sortie jusqu'à 1029 tokens) | La réflexion compte dans la limite ; 2 contextes sur 8 coupés | Plafond à 1500 (facturé seulement s'il est utilisé) ; 0/8 tronqué ensuite |

Le tableau d'erreurs par étape, avec correction ciblée et mesure avant/après, vient avec l'évaluation.

## 8. Coût et latence

| Configuration | Coût moyen par snapshot (réel / synthétique) | Durée moyenne (réel / synthétique) |
|---|---|---|
| Haiku 5.5, `low` (deux runs) | 0,0010 $ / 0,0012 $ | 3,4 à 3,5 s / 4,0 à 4,1 s |
| Haiku 5.5, `medium` | 0,0010 $ / 0,0013 $ | 3,6 s / 4,7 s |
| Haiku 5.5, `high` | 0,0011 $ / 0,0015 $ | 4,2 s / 5,9 s |
| Sonnet 5.5, `low` | 0,0191 $ / 0,0234 $ | 4,2 s / 5,3 s |
| Enchaînement fixe, un snapshot réel | ≈ 0,00045 $ | ≈ 2,6 s (agent seul) |
| Exécution complète rejouée (5 tickers, graphe et rapport) | 0,0028 $ | ≈ 20 s au total, 3 à 6 s par snapshot (la première requête est la plus lente) |
| Étape contexte (cas FRAIS, LIQUIDITE, CANDIDAT) | ≈ 0,00037 $ en moyenne (0,00017 à 0,00064) | variable : la réflexion du modèle domine |

Le coût est dominé par les ~2 260 tokens fixes (instructions et définitions des outils) renvoyés à chaque itération : un snapshot de week-end (2 itérations) coûte environ 0,0007 $, un snapshot en séance (3 itérations) environ 0,0013 $, et une réparation ajoute 0,0007 à 0,0008 $. C'est pourquoi l'effort pèse peu sur la facture. Sonnet coûte 19 fois plus pour la même justesse, soit environ 10 fois mon seuil de 0,002 $.

Ordre de grandeur (calcul, pas mesure) : évaluer 5 symboles chaque minute pendant 6,5 heures donne 1 950 snapshots par jour, soit environ 2 $ par jour avec Haiku et 37 $ avec Sonnet. Un levier non implémenté : ne pas appeler le modèle quand les règles en code suffisent (marché fermé, par exemple).

## 9. Limites et version bancaire

- Mes étiquettes ont été posées avec la même cascade que les règles : le score de 100 % des règles ne prouve pas que la cascade soit juste.
- Le jeu réel ne contient que trois des sept étiquettes évaluables (MARCHE_FERME, NON_CLASSABLE, PAS_D_ECART) ; LIQUIDITE, FRAIS, CANDIDAT et DONNEE_PERIMEE ne sont testés que sur des cas synthétiques que j'ai construits.
- Sur ce périmètre, les règles en code font aussi bien que l'agent pour 0 $ ; l'agent apporte la justification, la trace et l'escalade, pas la justesse.
- Les opérations sur titres ne sont pas collectées (EVENEMENT_TITRE non évaluable), et INTER_EMETTEURS et ACCES_CREATION ne sont jamais attribuées.
- L'état du graphe est en mémoire : il est perdu si le processus s'arrête (un checkpointer SQLite règlerait cela).
- Les seuils (marge de 25 bp, 5 minutes de barre, 120 s de carnet) sont provisoires.
- Version bancaire, à construire : journal d'audit non modifiable, état du graphe persistant, hébergement du modèle sous contrôle, validation humaine avant toute action.

**Variante planificateur / exécuteur / rédacteur (mesurée sur les mêmes 60 snapshots, 2 runs).**
Architecture : un premier appel choisit les outils sans voir les données, le code les exécute (et refuse un nom inventé), un second appel sans outil rédige le JSON avec le même prompt et la même validation. Pas de boucle, pas de réparation. Ce n'est pas un système multi-agent à spécialistes : c'est un enchaînement planifier → exécuter → rédiger.
Seuils et règle de décision fixés avant de coder : adopter la variante seulement si le coût moyen réel est ≤ 0,00077 $ (au moins 25 % de moins que la boucle) avec une exactitude au moins égale et un JSON invalide ≤ 5 %.

| Mesure | Boucle (`final`) | Variante (`plan`, `plan2`) |
|---|---|---|
| Exactitude réel / synth | 100 % / 100 % | 100 % / 100 % (2 runs) |
| JSON invalide | 0 % | 0 % |
| Coût moyen réel | 0,001020 $ | 0,000599 $ et 0,000594 $ (−41 %) |
| Coût moyen synth | 0,001212 $ | 0,000691 $ et 0,000657 $ (−44 %) |
| Durée moyenne (réel) | ≈ 3,5 s | ≈ 3,7 s |
| Plans contenant les 5 outils | sans objet | 120/120 |

Résultat : la règle de décision est satisfaite. Mon pronostic de coût (0,0006 à 0,0013 $, sans économie attendue) était trop prudent : l'économie vient de ce que l'historique n'est plus renvoyé à chaque tour. La variante n'est pas plus rapide (deux appels en séquence).
Lecture : le planificateur a choisi les 5 outils dans 120 cas sur 120. Il se comporte comme une constante : sur cette tâche, le choix des outils pourrait être écrit dans le code. Le gain vient donc de l'absence de boucle, pas de la planification.
Limites : l'exactitude plafonne à 100 % (les règles sont dans le prompt), donc seul le coût discrimine ; « zéro répétition » est vrai par construction et ne démontre rien ; les erreurs d'outil n'ont pas été testées (aucune dans les 120 exécutions) alors que la boucle s'arrête après deux erreurs ; la variante n'a pas de réparation de JSON ; un seul modèle (Haiku, effort low).
Décision : pour une tâche où les cinq outils servent toujours, j'utilise l'enchaînement fixe par défaut (`--mode fixe` dans `run.py`). La boucle d'agent reste disponible (`--mode boucle`) pour les cas où le choix des outils dépendrait des résultats. L'exactitude plafonne à 100 % partout : seul le coût et la durée discriminent.

- **Exécution :** pause de validation en mémoire (pas de reprise après l'arrêt du programme) ; pas de commentaire sur la décision humaine ; la collecte est lancée comme programme séparé : un échec en cours de route laisse un lot partiel.
- **Boucle d'agent :** la répétition d'outil subsiste à ≈ 2 % (8 arrêts sur 380) ; le correctif prévu (rejouer le résultat mémorisé au premier doublon) n'est pas implémenté. L'enchaînement fixe l'évite par construction.
- **Frais :** le document cité donne un spread d'achat de 1,0 % (100 bp), au-dessus de mon scénario haut de 80 bp ; je n'ai pas vérifié s'il s'applique aux ordres du carnet. Plus de frais donne moins de candidats, jamais plus.

## 10. Journal des décisions

| Décision | Alternative écartée | Pourquoi |
|---|---|---|
| Deux écarts directionnels aux prix exécutables | Écart unique au prix du milieu | Le milieu ignore le bid et l'ask séparément et surestime (MSFT : +78 bp contre +11,5 bp) |
| Taille de référence fixée par le code | Laisser le modèle choisir la taille | Le modèle ne pourrait pas faire apparaître un écart en changeant la taille |
| Taille de référence = 1 000 $ | Un prix au milieu sans taille, ou une taille choisie par le modèle | Le prix moyen obtenu en parcourant le carnet dépend de la taille : trop petite, l'écart ne dit rien d'exécutable ; trop grande, le carnet ne l'absorbe plus et tout devient `LIQUIDITE`. J'ai retenu la plus grande taille que le carnet absorbe dans au moins 80 % des snapshots. Sur cinq tailles testées (20 snapshots), trois sont absorbées 16 fois sur 20, une 15 fois et une 5 fois. 1 000 $ est la plus grande à 16/20. Choix fragile : il tombe exactement sur le seuil de 80 % (un snapshot de moins et la taille serait écartée). Limite : 20 snapshots seulement, à recalculer avec plus de séances ouvertes. |
| Marge absolue de 25 bp (provisoire) | Marge relative aux frais (20 %) | Une marge relative ne dit rien du bruit de mesure (8 à 22,5 bp) ; la valeur sera recalibrée avec les séances ouvertes |
| Seuils de fraîcheur : barre 5 min, carnet 120 s | Seuils de l'ordre de la seconde | Mesure : barres d'une minute, carnet jusqu'à 35 s le week-end ; règle : environ 3 à 4 fois la valeur normale maximale observée |
| Étiquette `PAS_D_ECART` | Réutiliser `FRAIS` | `FRAIS` suppose un écart brut qui existe ; l'ambiguïté avait fait boucler l'agent |
| Outils appelés en deux tours imposés par le prompt | Laisser le modèle choisir librement | Moins d'itérations (le week-end n'en lit que deux), traces comparables |
| Erreurs d'outils renvoyées comme données | Exceptions | Le modèle peut réagir, la boucle ne plante pas |
| Validation Pydantic et une seule réparation | Relancer jusqu'à validité | Coût borné (environ 0,0007 $), échecs visibles dans les traces |
| Haiku 5.5 partout | Sonnet partout | Environ 20 fois plus cher ; Sonnet seulement pour la comparaison |
| Graphe LangGraph autour de la boucle | Garder la boucle seule | Le classement n'en a pas besoin ; la validation humaine oui : pause avec état sauvegardé, puis reprise |
| Critique par recalcul en code | Critique par un second LLM | Le contrôle ne dépend pas du modèle, il est gratuit, et la même fonction sert de base de comparaison à l'évaluation |
| `interrupt()` en première instruction du nœud, `thread_id` unique par run | `interrupt()` après du travail dans le nœud ; `thread_id` fixe | À la reprise le nœud repart de son début (vérifié) ; un `thread_id` partagé mélangerait les états de deux runs |
| Checkpointer en mémoire | Checkpointer SQLite | Suffisant pour un prototype lancé dans un seul terminal ; limite documentée |
| Enchaînement fixe par défaut | Boucle d'agent, planificateur | −56 % de coût, −25 % de durée, même exactitude ; le planificateur choisissait les 5 outils dans 120 cas sur 120 |
| `run.py` lance `collect.py` comme programme séparé | Réécrire `collect.py` en fonctions | Ne pas toucher à du code déjà testé ; les lignes ajoutées à `snapshots.jsonl` identifient les snapshots du jour |
| Un rapport texte par exécution, en plus du journal JSONL | Un seul fichier cumulé | Un document lisible et daté par exécution ; le journal reste pour la machine |
| `--rejouer` et `--snapshot` | Collecte obligatoire à chaque démo | Démontrer sans dépendre de l'ouverture du marché |


| Date | Observation | Justification |
|---|---|---|
| 24 nov. 2026 | Règle 1 (NON_CLASSABLE) avant la règle 2 (MARCHE_FERME) ; 7 snapshots de week-end sans cotation relabellisés avant tout run | Une cotation absente est un échec de collecte à escalader, même marché fermé |
| 24 nov. 2026 | Dix cas synthétiques construits à partir du run 143521Z, rapportés séparément | Le réel ne contient ni LIQUIDITE, ni FRAIS, ni CANDIDAT |
| 24 nov. 2026 | Seuils d'évaluation fixés avant les runs | Éviter de les ajuster aux résultats |
| 24 nov. 2026 | Pas de correction du code pour les arrêts sur répétition | Taux cumulé de 3 %, dans le seuil ; le graphe envoie la réponse manquante à la validation humaine |
| 24 nov. 2026 | Haiku 5.5 en effort `low` retenu ; Sonnet et `high` écartés | Même justesse, coût et latence minimaux ; Sonnet coûte 19 fois plus |

## Lancer le projet

Depuis `basiswatch/`, environnement activé (`source .venv/bin/activate`), clé `ANTHROPIC_API_KEY` définie dans le terminal :

```
python run.py                            # collecte, classe, critique, validation au terminal si besoin, rapport dans rapports/
python run.py --rejouer                  # sans collecte : rejoue le dernier lot enregistré (le modèle a besoin du réseau)
python run.py --snapshot SYNTH-09_SPY    # un cas précis ; ici l'écran de validation humaine (valider ou rejeter)
python run.py --mode boucle              # la boucle d'agent au lieu de l'enchaînement fixe
python test_rag.py                       # 5/6 attendu
python test_graphe.py                    # « 4 cas OK » attendu
EFFORT=low python evaluer.py final       # mesure (≈ 0,06 $) ; VARIANTE=fixe devant pour l'enchaînement fixe
python evaluer.py final --rapport        # relit les résultats enregistrés
```
Ne collecte pas hors séance américaine si tu veux des cas ouverts : tu n'obtiendrais que des « marché fermé ».

**Commandes Additionelles:**

python init_etiquettes.py                       # complète data/etiquettes.csv
python fabrique_cas_limites.py                  # génère les cas synthétiques
python evaluer.py <nom>                         # lance l'évaluation (reprend où elle s'est arrêtée)
python evaluer.py <nom> --rapport               # affiche le rapport sans appeler le modèle
EFFORT=medium python evaluer.py medium         # effort : low (défaut), medium ou high
MODELE=claude-sonnet-5-5 python evaluer.py sonnet
python lancer_graphe.py <snapshot_id>          # un snapshot dans le graphe, avec validation humaine
python test_regles.py ; python test_regles_synth.py ; python test_graphe.py ; python test_reparation.py
