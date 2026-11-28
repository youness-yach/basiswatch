import json
from schema import validate

SID = "20261123T193513Z_MSFT"
# A real valid answer: the last MSFT run
valid_text = open("data/fixture_response_msft.json", encoding="utf-8").read()

obj, err = validate(valid_text, SID)
assert err is None and obj.label == "NO_GAP"

# Failure cases: YOUR TURN to write an assert for each, checking that `err` is not None
# a) truncated JSON (like tonight's failure):   valid_text[:300]
obj, err = validate(valid_text[:300], SID)  # we CALL validate on the damaged text
assert obj is None and err is not None
print(err)  # to read: this is what the model would receive
# b) unknown label:                             valid_text.replace("NO_GAP", "NOTHING")
obj, err = validate(valid_text.replace("NO_GAP", "NOTHING"), SID)
assert obj is None and err is not None
print(err)
# c) wrong snapshot:                            validate(valid_text, "20261123T193513Z_AAPL")
obj, err = validate(valid_text, "20261123T193513Z_AAPL")
assert obj is None and err is not None
print(err)
# d) CANDIDATE with escalate false: replace the label AND check that your model_validator rejects it
obj, err = validate(valid_text.replace("NO_GAP", "CANDIDATE"), SID)
assert obj is None and err is not None
print(
    err
)  # expected: root: Value error, escalate must be true for label CANDIDATE

print("schema: OK")
