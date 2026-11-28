# count_tokens.py: how many tokens before paying for an answer? (A3: the cost of one iteration)
import anthropic
from dotenv import load_dotenv
from tools_def import TOOLS

load_dotenv(override=True)  # the project's .env always wins
client = (
    anthropic.Anthropic()
)  # reads ANTHROPIC_API_KEY from the environment; we never print it
MODEL = "claude-haiku-5-5"

messages = [{"role": "user", "content": "Classify snapshot 20261122T162912Z_AAPL."}]

no_tool = client.messages.count_tokens(model=MODEL, messages=messages).input_tokens


previous = no_tool
for n in range(1, len(TOOLS) + 1):
    total = client.messages.count_tokens(
        model=MODEL, messages=messages, tools=TOOLS[:n]
    ).input_tokens
    print(f"{n} tool(s): {total} tokens  (+{total - previous})")
    previous = total
