# check_tools.py (à jeter après usage)
from tools_def import TOOLS

for t in TOOLS:
    print(t["name"], "->", t["description"], "\n")
