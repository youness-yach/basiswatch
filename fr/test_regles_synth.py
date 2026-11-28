# test_regles_synth.py : les règles en code doivent retrouver les 10 étiquettes fabriquées. Aucun appel API.
import csv

from regles import regles_seules

with open("data/etiquettes_synth.csv", encoding="utf-8", newline="") as f:
    cas = list(csv.DictReader(f))

ok = 0
for c in cas:
    r = regles_seules(c["snapshot_id"])
    bon = r["etiquette"] == c["etiquette"]
    ok += bon  # True compte pour 1
    print(
        c["snapshot_id"],
        "| attendu :",
        c["etiquette"],
        "| règles :",
        r["etiquette"],
        "| OK" if bon else "| ÉCART",
    )
print(f"{ok}/{len(cas)}")
