# schema.py : la forme EXACTE de la réponse attendue. Une sortie qu'on ne peut pas vérifier ne vaut rien (A3, A6).
from typing import Literal
from pydantic import BaseModel, ValidationError, field_validator, model_validator

Etiquette = Literal[
    "NON_CLASSABLE",
    "MARCHE_FERME",
    "DONNEE_PERIMEE",
    "EVENEMENT_TITRE",
    "LIQUIDITE",
    "PAS_D_ECART",
    "FRAIS",
    "CANDIDAT",
    "INTER_EMETTEURS",
    "ACCES_CREATION",
]


class ChiffreCite(BaseModel):
    nom: str
    valeur: (
        float | bool | str
    )  # un nombre, un booléen (marche_us_ouvert) ou un texte (session)


class Reponse(BaseModel):
    snapshot_id: str
    ticker: str
    etiquette: Etiquette  # toute valeur hors de la liste est refusée
    justification: str
    chiffres_cites: list[ChiffreCite]
    escalade: bool
    contexte_emetteur: str | None = None
    sources_docs: list[str] = []

    # Exemple (à lire) : la justification ne doit pas dépasser 50 mots
    @field_validator("justification")
    @classmethod
    def justification_courte(cls, v):
        if len(v.split()) > 50:
            raise ValueError(
                f"justification trop longue ({len(v.split())} mots, maximum 50)"
            )
        return v

    @field_validator("chiffres_cites")
    @classmethod
    def chiffres_non_vides(cls, v):
        if len(v) == 0:  # [] n'est PAS None : on teste la longueur
            raise ValueError(
                "chiffres_cites est vide : cite au moins un chiffre renvoyé par un outil"
            )
        return v

    @model_validator(mode="after")
    def escalade_coherente(self):  # self = l'objet Reponse complet, déjà construit
        if self.etiquette in ("CANDIDAT", "NON_CLASSABLE") and not self.escalade:
            raise ValueError(
                f"escalade doit être true pour l'étiquette {self.etiquette}"
            )
        return self

    @model_validator(mode="after")
    def sources_coherentes(self):
        # pas de contexte sans source, ni de source sans contexte
        if self.contexte_emetteur and not self.sources_docs:
            raise ValueError(
                "contexte_emetteur sans sources_docs : cite les id des passages"
            )
        if self.sources_docs and not self.contexte_emetteur:
            raise ValueError("sources_docs renseigné mais contexte_emetteur vide")
        return self


def retirer_balises(texte):
    """Retire une clôture markdown ```json ... ``` autour du JSON : le contenu est bon, seule la forme est en cause."""
    t = texte.strip()
    if t.startswith("```"):
        t = (
            t.split("\n", 1)[1] if "\n" in t else ""
        )  # on enlève la première ligne (```json)
        t = t.rsplit("```", 1)[0]  # et la clôture finale
    return t.strip()


def valider(texte, snapshot_id, ids_vus=None):
    """Retourne (objet, None) si valide, sinon (None, message COURT)."""
    try:
        obj = Reponse.model_validate_json(retirer_balises(texte))
    except ValidationError as e:
        # str(e) répète toute l'entrée et des liens : on le paierait en tokens à la réparation.
        # e.errors() donne une liste de dicts ; on en fait une ligne par erreur.
        resume = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'racine'}: {err['msg']}"
            for err in e.errors()
        )
        return None, resume
    if obj.snapshot_id != snapshot_id:
        return (
            None,
            f"snapshot_id incohérent : {obj.snapshot_id} au lieu de {snapshot_id}",
        )
    # ids_vus : les passages réellement renvoyés par l'outil pendant CE run ; sans eux, on saute le test
    if ids_vus is not None:
        non_vus = [s for s in obj.sources_docs if s not in ids_vus]
        if non_vus:
            return None, f"sources_docs jamais renvoyées par l'outil : {non_vus}"
    return obj, None
