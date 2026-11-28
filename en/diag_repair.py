# diag_repair.py: why does the repair return a 'thinking' turn with no text?
# Run: python diag_repair.py   (6 calls, about $0.003 in total)
import agent  # loads the API key; adapt the name `client` below if needed
from config import MODEL, MAX_TOKENS_RESPONSE
from prompt import SYSTEM_PROMPT
from tools_def import TOOLS
from schema import validate

SID = "20261123T193513Z_MSFT"
fixture = open("data/fixture_response_msft.json", encoding="utf-8").read()
broken = fixture.replace("NO_GAP", "NOTHING")  # fault injected into the model's TEXT
_, err = validate(broken, SID)  # the real validation message

# Minimal history: request, broken answer, error message (as in repair)
base = [
    {"role": "user", "content": f"Classify snapshot {SID}."},
    {"role": "assistant", "content": broken},
    {
        "role": "user",
        "content": f"Your answer is invalid: {err}. Return the corrected JSON.",
    },
]
# Variant C: same thing, plus an explicit instruction
instruction = base[:-1] + [
    {
        "role": "user",
        "content": base[-1]["content"]
        + " Answer only with the JSON, without calling any tool.",
    }
]

VARIANTS = {
    "A current (tools + tool_choice none)": dict(
        messages=base, tools=TOOLS, tool_choice={"type": "none"}
    ),
    "B without tools": dict(messages=base),
    "C explicit instruction": dict(
        messages=instruction, tools=TOOLS, tool_choice={"type": "none"}
    ),
}

for name, kwargs in VARIANTS.items():
    for attempt in (1, 2):
        r = agent.client.messages.create(  # `client`: the name used in your agent.py
            model=MODEL, max_tokens=MAX_TOKENS_RESPONSE, system=SYSTEM_PROMPT, **kwargs
        )
        types = [b.type for b in r.content]
        print(
            name,
            "| attempt",
            attempt,
            "|",
            r.stop_reason,
            types,
            "| output:",
            r.usage.output_tokens,
        )
