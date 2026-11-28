import agent

real_validate = agent.validate
calls = {"n": 0}


def validate_failing_once(text, sid):
    calls["n"] += 1
    if calls["n"] == 1:  # the first call fails on purpose
        return None, "label: fault injected for the test"
    return real_validate(text, sid)  # the following ones are real


agent.validate = (
    validate_failing_once  # run_agent uses the global name `validate`
)
r = agent.run_agent("20261122T162912Z_AAPL")  # weekend: short run

assert r["valid_first_try"] is False and r["valid"] is True
assert r["initial_response"] is not None
assert r["trace"][-1]["iteration"] == "repair"
print("repair integration: OK", r["cost_usd"])
