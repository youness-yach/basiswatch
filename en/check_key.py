# check_key.py: is the key loaded and valid? No tokens spent.
import os
from dotenv import load_dotenv

load_dotenv(override=True)  # reads .env and adds its lines to the environment
key = os.environ.get("ANTHROPIC_API_KEY")
if not key:
    raise SystemExit("ANTHROPIC_API_KEY missing: check the .env file")
print(
    "key loaded, length",
    len(key),
    "| starts with sk-ant- :",
    key.startswith("sk-ant-"),
)  # never the key itself

from anthropic import Anthropic

client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
page = client.models.list(limit=20)  # lists the models: no generation
for model in page.data:
    print(model.id)
