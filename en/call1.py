# call1.py: ONE call, no tool executed. We look at what the model asks for and what it costs.
import anthropic
from dotenv import load_dotenv
from tools_def import TOOLS

load_dotenv(override=True)
client = anthropic.Anthropic()
MODEL = "claude-haiku-5-5"

# Prices in $ per million tokens. Source: official pricing page, checked on 2026-11-23.
PRICE_INPUT = 0.10
PRICE_OUTPUT = 0.50

response = client.messages.create(
    model=MODEL,
    max_tokens=500,  # cap on the ANSWER; the output bill cannot exceed this
    system=(
        "You classify price gaps between a stock token and its underlying stock. "
        "Use the tools to get the facts. Do not invent any figure."
    ),
    tools=TOOLS,
    messages=[{"role": "user", "content": "Classify snapshot 20261122T162912Z_AAPL."}],
)

print("stop_reason:", response.stop_reason)
for block in response.content:
    if block.type == "tool_use":
        print("tool requested:", block.name, block.input)
    elif block.type == "text":
        print("text:", block.text)

u = response.usage
cost = (u.input_tokens * PRICE_INPUT + u.output_tokens * PRICE_OUTPUT) / 1_000_000
print(
    f"input: {u.input_tokens} tokens, output: {u.output_tokens} tokens, cost: {cost:.6f} $"
)
