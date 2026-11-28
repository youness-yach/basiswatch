# diag_key.py: where does the key come from and is it clean? NEVER prints the key.
import os
from dotenv import dotenv_values


def resume(name, key):
    if not key:
        print(name, ": missing")
        return
    dirty_edges = key != key.strip() or key[0] in "\"'" or key[-1] in "\"'"
    print(
        name,
        ": length",
        len(key),
        "| spaces or quotes at the edges:",
        dirty_edges,
        "| last 4 characters:",
        key[-4:],
    )


in_terminal = os.environ.get(
    "ANTHROPIC_API_KEY"
)  # already present BEFORE reading .env?
in_file = dotenv_values(".env").get(
    "ANTHROPIC_API_KEY"
)  # what .env contains, without touching the environment
resume("terminal", in_terminal)
resume(".env file", in_file)
print("identical:", in_terminal == in_file)
