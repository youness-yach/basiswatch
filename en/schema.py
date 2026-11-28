# schema.py: the EXACT shape of the expected answer. An output that cannot be checked is worthless (A3, A6).
from typing import Literal
from pydantic import BaseModel, ValidationError, field_validator, model_validator

Label = Literal[
    "UNCLASSIFIABLE",
    "MARKET_CLOSED",
    "STALE_DATA",
    "CORPORATE_EVENT",
    "LIQUIDITY",
    "NO_GAP",
    "FEES",
    "CANDIDATE",
    "CROSS_ISSUER",
    "CREATION_ACCESS",
]


class CitedFigure(BaseModel):
    name: str
    value: (
        float | bool | str
    )  # a number, a boolean (us_market_open) or a text (session)


class Response(BaseModel):
    snapshot_id: str
    ticker: str
    label: Label  # any value outside the list is rejected
    justification: str
    cited_figures: list[CitedFigure]
    escalate: bool
    issuer_context: str | None = None
    doc_sources: list[str] = []

    # Example (to read): the justification must not exceed 50 words
    @field_validator("justification")
    @classmethod
    def justification_short(cls, v):
        if len(v.split()) > 50:
            raise ValueError(
                f"justification too long ({len(v.split())} words, maximum 50)"
            )
        return v

    @field_validator("cited_figures")
    @classmethod
    def figures_not_empty(cls, v):
        if len(v) == 0:  # [] is NOT None: we test the length
            raise ValueError(
                "cited_figures is empty: cite at least one figure returned by a tool"
            )
        return v

    @model_validator(mode="after")
    def escalate_consistent(self):  # self = the complete Response object, already built
        if self.label in ("CANDIDATE", "UNCLASSIFIABLE") and not self.escalate:
            raise ValueError(
                f"escalate must be true for label {self.label}"
            )
        return self

    @model_validator(mode="after")
    def sources_consistent(self):
        # no context without a source, nor a source without context
        if self.issuer_context and not self.doc_sources:
            raise ValueError(
                "issuer_context without doc_sources: cite the passage ids"
            )
        if self.doc_sources and not self.issuer_context:
            raise ValueError("doc_sources filled in but issuer_context empty")
        return self


def strip_fences(text):
    """Removes a markdown ```json ... ``` fence around the JSON: the content is fine, only the form is at fault."""
    t = text.strip()
    if t.startswith("```"):
        t = (
            t.split("\n", 1)[1] if "\n" in t else ""
        )  # we drop the first line (```json)
        t = t.rsplit("```", 1)[0]  # and the closing fence
    return t.strip()


def validate(text, snapshot_id, seen_ids=None):
    """Returns (object, None) if valid, otherwise (None, SHORT message)."""
    try:
        obj = Response.model_validate_json(strip_fences(text))
    except ValidationError as e:
        # str(e) repeats the whole input and links: we would pay for it in tokens at repair time.
        # e.errors() gives a list of dicts; we turn it into one line per error.
        resume = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'root'}: {err['msg']}"
            for err in e.errors()
        )
        return None, resume
    if obj.snapshot_id != snapshot_id:
        return (
            None,
            f"inconsistent snapshot_id: {obj.snapshot_id} instead of {snapshot_id}",
        )
    # seen_ids: the passages actually returned by the tool during THIS run; without them, the check is skipped
    if seen_ids is not None:
        unseen = [s for s in obj.doc_sources if s not in seen_ids]
        if unseen:
            return None, f"doc_sources never returned by the tool: {unseen}"
    return obj, None
