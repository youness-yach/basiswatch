# read_cost.py: reads the LAST line of data/traces.jsonl and breaks down tokens and cost per iteration
import json
from config import PRICE_INPUT, PRICE_OUTPUT  # in $ per million tokens

lines = open("data/traces.jsonl", encoding="utf-8").read().splitlines()
run = json.loads(lines[-1])  # the last line = the last run

tot_in = tot_out = 0
for it in run["trace"]:
    print(it["iteration"], "input:", it["input_tokens"], "output:", it["output_tokens"])
    tot_in += it["input_tokens"]  # running total of input tokens
    tot_out += it["output_tokens"]  # running total of output tokens

# YOUR TURN: compute cost_in and cost_out in $ (tokens × price / 1,000,000),
cost_in = tot_in * PRICE_INPUT / 1000000
cost_out = tot_out * PRICE_OUTPUT / 1000000
print("input cost: ", cost_in, ", output cost: ", cost_out)
# print each one's share of the total cost (in %), and check that the sum equals run["cost_usd"].
total_cost = cost_in + cost_out
pct_in = (cost_in / total_cost) * 100
pct_out = (cost_out / total_cost) * 100
print("pct of total: input: ", pct_in, ", output: ", pct_out)
