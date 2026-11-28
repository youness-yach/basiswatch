# BasisWatch

An agent that monitors the price gaps between tokenised US stocks and their underlying stock, and **classifies each gap**: a real opportunity to be validated, or an edge case that makes it illusory. Read only, public data, no execution.

Status as of 24 November 2026: the base agent (tools, loop, validation, traces) is wrapped in a LangGraph graph with a critique in code and human validation through an interrupt. The quantified evaluation and the multi-agent variant remain to be done (see the relevant sections).

> This is the English translation of the project, which was originally built in French (see `../fr/`). Code, prompts, labels and data field names are translated; sentences written by the model in past runs (justifications, issuer contexts) are kept in French as they were produced.

## 1. Context and objective

A tokenised stock (here xStocks, on Kraken) has two prices: the token's, tradable 24/7 for some securities and 5 days a week for others, and the underlying stock's, which is only quoted during US sessions. A gap between the two is not always an opportunity. It can come from a closed market, from fees that eat it up, from a book too thin for a realistic size, from stale data or from a corporate event.

For a snapshot (the token's book and the underlying's price at a given instant), the agent computes the gaps, applies ordered rules and returns: one label out of 10, a justification of at most 50 words, the figures it relies on, and an escalation flag to a human.

**What the tool does not do**: no account, no trading key, no order. It does not measure an achievable gain, only a gap observed on a snapshot. It is not a trading bot.

## 2. Breakdown: code, LLM or human

| Step | Who | Why |
|---|---|---|
| Average price for a size, gross and net gaps, US sessions, data ages | Code (Python tools) | Exact, replayable, tested calculations |
| Choice of tools, application of the rules, justification | LLM (Claude Haiku 5.5) | Judgement on ordered rules, writing |
| Reference size, thresholds, caps | Code (`config.py`) | The model never chooses them |
| Shape of the answer | Code (Pydantic) | The model's text is never taken as is |
| Critique of the label | Code (`rules.py`) | Recomputes the cascade without LLM: the check does not depend on the model |
| Validation of `CANDIDATE` and `UNCLASSIFIABLE` cases, of disagreements and of agent failures | Human (LangGraph interrupt) | The graph pauses and waits for their answer |

## 3. Data sources and limits

- **Token book**: public order book (xStocks, Kraken), walked over at most 25 levels.
- **Underlying**: one-minute bars (yfinance). A single price value per instant (the close of the last bar).
- **Snapshots**: 35 snapshots over 7 passes on 22 and 23 November 2026, in `data/snapshots.jsonl`, never modified. Only one pass is in regular session (23 Nov., 19:35 UTC); other passes are planned.

What was measured:
- The gaps collapse at the US open (AAPL: about +138 bp before, +1 bp after). At the weekend, the gap stays stable over the five Sunday passes.
- The mid price (middle of the book) overstates the gap: on MSFT, +78 bp at the mid against +11.5 bp at the executable price.
- One-minute noise on the underlying's price is 8 to 22.5 bp in regular session.
- The book can contain stale levels: on MSFT, the best ask is more than 27 h old.

Known limits:
- The underlying's half-spread is not measured (assumption: 0).
- Dividends and stock splits are not collected: the tool returns `not_collected` and the justification flags it.
- Fees are scenarios (10 and 80 bp), to be sourced and dated.
- Few regular sessions in the data for now.
- The first yfinance call often fails; the warm-up needed 2 attempts on 24 November at 14:35 UTC and 6 attempts at 15:30.

## 4. Architecture

**Five tools**, read only, all taking a `snapshot_id`:

| Tool | Returns |
|---|---|
| `get_market_status` | US session (Eastern time), market open or not, age of the underlying, pair status |
| `get_underlying_quote` | last price, time of the last bar, age in minutes |
| `get_token_book` | average ask and bid prices for the reference size, spread, age of the last update, absorption |
| `get_corporate_actions` | `not_collected` for now |
| `compute_basis` | gross gaps in both directions, net gaps for 10 and 80 bp of fees |

Both gaps are **directional**: "token rich" (sell the token at the average bid price, buy the stock) and "token cheap" (buy the token at the average ask price, sell the stock). A negative gap is never a profit.

**Loop** (`agent.py`): the model calls the tools in two turns (status and quote, then book, events and gaps), then answers. The dispatcher (`executor.py`) never raises an exception: a tool error goes back to the model as data. The reference size is injected by the code; the model only sees `snapshot_id`.

**Prompt rules, in order:**

| # | Label | Condition |
|---|---|---|
| 1 | `UNCLASSIFIABLE` | no quote for the underlying (escalate) |
| 2 | `MARKET_CLOSED` | overnight, weekend, holiday |
| 3 | `STALE_DATA` | market open and (bar older than 5 min or book older than 120 s) |
| 4 | `CORPORATE_EVENT` | corporate event (cannot be evaluated while not collected) |
| 5 | `LIQUIDITY` | the book does not absorb the reference size |
| 6 | `NO_GAP` | neither of the two gross gaps reaches the margin |
| 7 | `FEES` | a gross gap reaches the margin, no net gap does (10 bp fees) |
| 8 | `CANDIDATE` | a net gap reaches the margin (escalate) |

`CROSS_ISSUER` and `CREATION_ACCESS` exist in the list but are never assigned: the agent does not have the data to tell them apart.

**Parameters** (`config.py`): reference size $1,000, fees 10 and 80 bp, bar 5 min, book 120 s, margin 25 bp (provisional), at most 6 iterations and 20,000 cumulative tokens, 1,500 response tokens.

**Graph** (`graph.py`, LangGraph): the agent loop becomes a node, surrounded by nodes in code.

classify (LLM agent) → critique (code) → report, with a detour through human_validation when needed.

- `classify` calls the agent loop as is.
- `critique` recomputes the label with `rules.py` (the cascade above applied in code) and compares it with the model's.
- A conditional edge, written in code, routes to the human if the agent has no valid answer, if the critique disagrees, or if the answer asks for an escalation.
- `human_validation` pauses the graph with `interrupt()`; it resumes with the same `thread_id`.
- `report` appends one line per run to `data/decisions.jsonl`.

**Entry point and modes.** `python run.py` chains the collection (`collect.py`, run as a separate program: I did not want to modify already tested code), the graph (classify → critique → context for FEES, LIQUIDITY and CANDIDATE → human validation if escalation or disagreement → report), then writes a timestamped text report to `reports/`. Options: `--replay` (no collection: replays the last recorded batch), `--snapshot ID [ID...]` (specific cases, real or synthetic), `--mode fixed|loop` (default: fixed sequence), `--note` (report description).

**Repository structure.** Pipeline: `collect.py`, `market_tools.py`, `tools_def.py`, `executor.py`, `agent.py`, `agent_plan.py`, `context.py`, `rag.py`, `graph.py`, `run.py`, `report_txt.py`. Measurement: `evaluate.py`, `try_context.py`, `read_repetitions.py`, `read_rag.py`. Tests: `test_rag.py`, `test_graph.py`. Data in `data/`, reports in `reports/`.

## 5. Guardrails and auditability

**What the trace contains.** Each run appends a line to `data/traces.jsonl`: the snapshot identifier, the stop reason, the final answer and the validated object, the tokens and the cost, and, for each iteration, the tools called with their arguments, their results and their errors. The full messages are not stored.

**What can be checked.** The tools are deterministic and read only on frozen snapshots: they can be replayed to get the same results, then one can check by hand that every cited figure appears in a tool result. The cost can be recomputed from the tokens. The model's text, however, is not reproducible from one run to the next. The automatic check of the cited figures remains to be built (evaluation).

**Stop reasons**: `final`, `repetition` (same tool, same arguments), `tool_errors` (two errors), `token_cap`, `iteration_cap`, `truncated_output` (answer cut off by the token limit), `invalid_json`.

**Validation**: the answer is validated by a Pydantic schema (label in the list, justification of at most 50 words, at least one cited figure, escalation required for `CANDIDATE` and `UNCLASSIFIABLE`). On failure, a single repair is attempted by sending the error message back to the model; if it fails too, the stop is `invalid_json` and nothing is invented.

**Critique and human validation.** After the agent, `rules.py` recomputes the label without LLM. On the five snapshots already classified (weekend AAPL; MSFT, AAPL, NVDA and TSLA from the 23 November session), the rules in code and the agent give the same label. A full graph run on TSLA ends without human intervention (agreement, $0.001259). The four paths of the graph (agreement, disagreement, escalation, agent without an answer) are tested with a fake agent, without any API call; the case where the agent fails, like the repetition stop on TSLA, is therefore routed to the human, but I have not yet observed it in real conditions.

**Measured limits**: over 12 runs on 23 November, 11 final answers valid on the first try and 1 repetition stop (TSLA, iteration 3, `get_market_status` called again). The cause is not established: the model's reasoning is hidden, and five new attempts on the same snapshot did not reproduce the failure. The repair has not yet been needed in real conditions; it is tested by fault injection.
Graph limits: the critique only compares the labels, not yet the cited figures (planned in evaluation). The checkpointer is in memory: if the program is closed during a pause, the resume is lost (a SQLite checkpointer would solve this).

**Human validation in the terminal.** When the graph pauses (candidate, unclassifiable case, disagreement between the agent and the rules), `run.py` prints the agent's and the rules' labels, the critique, the justification, the cited figures and the context, then waits for `approve` or `reject`. The decision is written to the report.

**Two traces.** `data/decisions.jsonl` is the log for the machine (one line per case, append only). `reports/YYYY-MM-DD_HHMMSS.txt` is the readable document: timestamped title, description, one section per ticker.
Limit: the checkpointer is in memory, so the pause does not survive the end of the program; an unattended scheduled run would need a file-based checkpointer. The human decision has no comment field.

## 6. Evaluation

**Success thresholds, set on 24 November 2026 before any measurement, not changed afterwards:**

| Metric | Threshold |
|---|---|
| Agent accuracy against my labels | at least 90 % |
| Invalid JSON (`stop = invalid_json`) | at most 5 % |
| Repetition stop (`stop = repetition`) | at most 5 % |
| Cost per snapshot | at most $0.002 |

**Protocol.** The 40 snapshots were labelled (`data/labels.csv`) by applying the taxonomy to raw factsheets that show neither the agent's label nor the rules' label, before running either of them; 26 labels are mine, 14 were completed with Claude's help from the same factsheets, then reviewed by me. Seven labels are possible (`CORPORATE_EVENT` is excluded for lack of data; `CROSS_ISSUER` and `CREATION_ACCESS` are never assigned). Cases close to a threshold are marked "borderline" in the note. I compare the agent and the rules in code alone (zero-cost comparison baseline) on: overall and per-label accuracy (with the counts), invalid JSON rate, repetition rate, escalation rate, cost per snapshot.
The thresholds apply to each dataset separately (real, then synthetic): a good score on one does not make up for a bad score on the other.

**What this measurement says and does not say.** My labels are my judgement applied to the same figures as the agent's: the evaluation shows whether the agent and the rules reproduce my judgement, not whether the taxonomy is right. I expect an unbalanced sample (mostly `MARKET_CLOSED` and `NO_GAP`): the rare labels will have too few examples for a reliable accuracy, and I show this instead of rounding it off.

**Planned experiments**: the model's effort level (low, medium, high), tool-calling strategy (all five at once against cascade), Haiku against Sonnet.

**Synthetic edge cases.** The real data only exercise three labels out of seven (`MARKET_CLOSED`, `UNCLASSIFIABLE`, `NO_GAP`). To test the other rules, `make_edge_cases.py` modifies real snapshots from the 24 November session (aged bar or book, drained book, shifted underlying price): 10 snapshots whose label is known by construction (2 `STALE_DATA`, 2 `LIQUIDITY`, 3 `FEES`, 3 `CANDIDATE`), stored separately (`data/snapshots_synth.jsonl`, `data/labels_synth.csv`). These cases are clear-cut: they check that each rule is applied, not that the agent withstands ambiguous data. Real and synthetic results are always reported separately.

**Results (24 November 2026, Haiku 5.5, two identical runs `base` and `base2`).**

| Metric | `base` real (40) | `base2` real (40) | `base` synth. (10) | `base2` synth. (10) | Threshold |
|---|---|---|---|---|---|
| Agent accuracy | 95.0 % | 100 % | 90.0 % | 100 % | ≥ 90 % |
| Rules-in-code accuracy | 100 % | 100 % | 100 % | 100 % | |
| Invalid JSON | 0 % | 0 % | 0 % | 0 % | ≤ 5 % |
| Repetition stop | 5.0 % | 0 % | 10.0 % | 0 % | ≤ 5 % |
| Average cost per snapshot | $0.000978 | $0.000987 | $0.001249 | $0.001274 | ≤ $0.002 |

Two identical runs gave different results: in `base`, three snapshots stopped on a tool repetition (no answer); in `base2`, those same three snapshots succeeded and no stop occurred. The failure is therefore random, not tied to the snapshot. Total over the two runs before the last five snapshots were added: 3 stops out of 100 (about 3 %, 95 % interval of about 1 to 8 %). No wrong label: the 97 answers given are correct. A single run is therefore not enough, and a difference of a few points between two configurations is noise: each comparison uses at least two runs.

The rules in code score 100 % for $0, but my labels were set with the same cascade: this score does not prove that the cascade is right. Within this scope, the agent therefore does not improve accuracy over the rules; it brings a readable justification, a trace and a structured answer, at a cost of about $0.001 per snapshot and a few percent of drop-outs.

**Effect of effort and model (24 November 2026, 55 snapshots per run: 45 real and 10 synthetic).** Effort sets how much the model thinks before answering.

| Configuration | Correct answers | Stops without an answer | Repairs | Total cost | Average duration per snapshot |
|---|---|---|---|---|---|
| Haiku 5.5, `low` (run 1) | 55/55 | 0 | 0 | $0.0576 | 3.5 s |
| Haiku 5.5, `low` (run 2) | 54/55 | 1 (repetition) | 1 | $0.0574 | 3.6 s |
| Haiku 5.5, `medium` | 53/55 | 2 (repetition) | 1 | $0.0591 | 3.8 s |
| Haiku 5.5, `high` | 53/55 | 2 (1 repetition, 1 truncated output) | 0 | $0.0647 | 4.5 s |
| Sonnet 5.5, `low` | 55/55 | 0 | 7 | $1.095 | 4.4 s |

All the answers given are correct, whatever the effort and the model: neither changes correctness, only the number of times the agent answers. I had predicted that `low` would be the least accurate: that was wrong. Combined, the `low` runs have 1 stop out of 110 against 7 out of 210 for the others, but the gap is not significant (about a one-in-six chance of getting it by chance). `high` costs about 9 % more than `medium` and is slower without adding anything; it produced a new type of stop (truncated output), consistent with thinking counting towards the 1,500 response-token limit (assumption not verified in the trace). Effort weighs little on cost because most of the bill comes from the ~2,260 fixed tokens sent at each iteration.

Sonnet gives the same correctness for 19 times the cost, i.e. about 10 times my $0.002-per-snapshot threshold, and its latency stays close (4.4 s). It had no stop, but 0 out of 55 does not allow a conclusion on this point. It needed 7 repairs, all caught by the validation: this is where the repair mechanism proves useful. I keep Haiku at `low`. My test set cannot show that a more powerful model does better, since the rules in code already reach 100 %: what the agent brings here is the justification, the trace and the escalation, not the correctness of the label.

**Latency.** About 3.5 to 4.5 s per snapshot with Haiku depending on effort, 4.4 s with Sonnet (sequential calls, two or three iterations).

**Search in the issuers' documents (B5, step 2).** Three labels cannot be decided with market data (CREATION_ACCESS, CROSS_ISSUER, CORPORATE_EVENT): the answer is in the issuer's documents. I wrote a keyword search (BM25, no dependency) over two Kraken documents (the xStocks legal page and the article on corporate actions, 19 passages of 150 words, 50-word overlap). Test on 6 questions set before running, threshold of 5 correct out of 6 in the top 3.

First attempt: 3/6. Two causes: my stemming did not reduce "issues" and "issued" to the same stem, and my second document was the French version while my questions were in English (keyword search makes no link between languages). After fixing the stemming and switching the document to English: 5/6. This score is optimistic, since I adapted the code after seeing the failures. The question "who issues xStocks" still fails: the sentence that names the issuer is beaten by passages that repeat the word "Issuer". The planned fix is for the agent to write its query with the probable words of the passage rather than a question. In production, embeddings (vector representations) would allow searching across languages.

**Fresh pass of 24 November (19:30 UTC).** I labelled the five snapshots with the raw factsheet, before any agent run, then ran the agent once (`before_rag`, Haiku 5.5, effort `low`): 5 out of 5 correct, and 50 out of 50 on the whole real dataset ($0.001024 and 3.4 s per snapshot on average). On the synthetic dataset: 9 out of 10, with one repetition stop.

In all open-session passes, the largest gross gap observed is 6.53 bp: my 25 bp margin was never approached in the real data, so the CANDIDATE label is only tested on synthetic cases.

**Issuer context: three attempts, on the same 8 synthetic cases (FEES, LIQUIDITY, CANDIDATE) and 2 controls.**
Attempt 1 (instruction "summarise the passages"): 8/8 contexts with a valid source, but the 3 CANDIDATE ones were generic (market risks in general, nothing on redemption). Cost $0.0004 to $0.0005 instead of the expected $0.0003: the model's thinking dominates the output.
Attempt 2 (CANDIDATE query changed to "redemption Backed fee"): 2 contexts truncated at `max_tokens=800` (output up to 1029 tokens elsewhere) and 0/3 CANDIDATE talking about redemption. My first hypothesis (the stemmer does not link "redeem" to "redemption") was wrong: the redemption passage was already being found.
Attempt 3 (one question per label, abstention allowed, cap raised to 1500, the agent's justification removed from the message): 0 truncation, 0 snapshot figure in a context, 0 context on the 2 controls, CANDIDATE 2/3 with redemption and `#15` (one case abstained on the same passages as the other two: abstention is not stable), FEES and LIQUIDITY relevant. Cost of the step: $0.00017 to $0.00064 (average ≈ $0.00037), with no threshold set in advance for this attempt.

| Metric (expectation set beforehand) | `final` result | Verdict |
|---|---|---|
| Repairs ≤ 2/60 | 0/60 | OK |
| Real repetition ≤ 5 % | 0/50 (base rate ≈ 2 %: a run of 60 does not allow a conclusion) | OK |
| Average real cost ≤ $0.0011 | $0.001020 | OK |
| Real / synth accuracy | 100 % / 100 % | OK |
| Context: 8/8 with a valid source, 0/2 on the controls | 8/8, 0/2 | OK |
| Cost of the context step ≤ $0.0003 | $0.00039 to $0.00052 | **Missed** |

Limits. Attempts 2 and 3 were tuned on the same 3 CANDIDATE cases: the result is not an independent test. The document only says that redemption with Backed is done "for additional fees", with no amount (it refers to the prospectus); the context therefore cannot put a figure on the cost of redemption. The guardrail checks the source identifiers, not the faithfulness of the sentence. The FEES contexts also mention redemption, which goes beyond the question. The document states a purchase price equal to the market price + 1.0 % spread (no fees in USD or USDG): my high scenario of 80 bp is therefore below the documented spread, and I have not checked whether it applies to book orders (my gaps come from the book) or only to Instant Buy. A higher fee reduces the net gap: fewer CANDIDATES, never more.

The next test removes the planner call (the code chooses the 5 tools): the `fixed` configuration. Expectations set beforehand: 100 % accuracy, average real cost lower than `plan`'s (I expected $0.0003 to $0.0005), duration ≤ 3.2 s. They are all met.

| Configuration | Real / synth accuracy | Average real cost | Average synth cost | Duration (real) |
|---|---|---|---|---|
| Loop (`final`) | 100 % / 100 % | $0.001020 | $0.001212 | 3.5 s |
| Planner (`plan`, `plan2`) | 100 % / 100 % | $0.000599 and $0.000594 | $0.000691 and $0.000657 | 3.7 s |
| Fixed sequence (`fixed`, `fixed2`) | 100 % / 100 % | $0.000439 and $0.000454 | $0.000472 and $0.000530 | 2.6 s and 2.7 s |

Reading: the fixed sequence costs 56 % less than the loop (59 % on the synthetic cases) and about 25 % less than the planner variant; the planner call cost ≈ $0.00015 and ≈ 1 s for an identical plan in 120 cases out of 120.

## 7. Error analysis

Incidents met during the build:

| Symptom | Cause | Fix |
|---|---|---|
| Invalid JSON on MSFT | Truncated answer: the model's reasoning used up the 800 allowed tokens | Limit raised to 1,500, stop reason `truncated_output` |
| Tool repetition on MSFT | Ambiguous rule 6 ("the largest gap") | Rule rewritten, `NO_GAP` label added |
| Repair without text | Tools blocked without an instruction: the model stopped after its reasoning (2 attempts out of 3) | Explicit instruction in the repair message |
| Repair with figures removed | Test without tool results in the history: the model removed the figures it could not source | Test redone with a realistic history (3 attempts out of 3 valid) |
| Tool repetition on TSLA | Unknown (1 out of 12) | To be measured in evaluation |
| Repetition stop (8 cases out of 380 Haiku runs, about 2 %) | The model calls again a tool already called with the same arguments. The stops are not randomly distributed: 4 out of 49 runs on snapshots without a quote (8 %), 3 out of 7 runs on SYNTH-01_AAPL, and 1 out of 324 for all the others. Unverified hypothesis for the snapshots without a quote: two rules apply (missing quote and market closed) and the model rechecks the market status. Unknown cause for SYNTH-01_AAPL | None for now: the graph sends the missing answer to human validation. Lead: remove the ambiguity between rules 1 and 2 in the prompt |
| Truncated output with `high` effort (1 case out of 55) | The answer hit the token limit before the end of the JSON. Hypothesis: thinking counts towards the 1,500 response-token limit, so more effort can exhaust it. Not verified: the trace gives the run's total tokens, not those of the truncated call | `low` effort kept; if `high` were used, the limit would need raising |
| Invalid answer on the first try (with the enriched prompt: 9 cases out of 50; Sonnet: 7 out of 55) | The model wraps its JSON in a code fence (```json) although the prompt forbids it, and the JSON parser fails on the first character. Established by rereading `initial_response` for the 9 Haiku cases; for Sonnet, the error message is identical but I did not reread the answers. My previous hypothesis (empty value) was wrong | Tolerant parser: I strip the fence before validating (the content is fine, only the form is at fault). The repair stays in place for genuinely invalid JSON |
| Context step: `max_tokens=800` cap too tight (output up to 1029 tokens) | Thinking counts towards the limit; 2 contexts out of 8 cut off | Cap at 1500 (billed only if used); 0/8 truncated afterwards |

The error table per step, with targeted fix and before/after measurement, comes with the evaluation.

## 8. Cost and latency

| Configuration | Average cost per snapshot (real / synthetic) | Average duration (real / synthetic) |
|---|---|---|
| Haiku 5.5, `low` (two runs) | $0.0010 / $0.0012 | 3.4 to 3.5 s / 4.0 to 4.1 s |
| Haiku 5.5, `medium` | $0.0010 / $0.0013 | 3.6 s / 4.7 s |
| Haiku 5.5, `high` | $0.0011 / $0.0015 | 4.2 s / 5.9 s |
| Sonnet 5.5, `low` | $0.0191 / $0.0234 | 4.2 s / 5.3 s |
| Fixed sequence, one real snapshot | ≈ $0.00045 | ≈ 2.6 s (agent only) |
| Full replayed run (5 tickers, graph and report) | $0.0028 | ≈ 20 s in total, 3 to 6 s per snapshot (the first request is the slowest) |
| Context step (FEES, LIQUIDITY, CANDIDATE cases) | ≈ $0.00037 on average (0.00017 to 0.00064) | variable: the model's thinking dominates |

The cost is dominated by the ~2,260 fixed tokens (instructions and tool definitions) sent at each iteration: a weekend snapshot (2 iterations) costs about $0.0007, an in-session snapshot (3 iterations) about $0.0013, and a repair adds $0.0007 to $0.0008. That is why effort weighs little on the bill. Sonnet costs 19 times more for the same correctness, i.e. about 10 times my $0.002 threshold.

Order of magnitude (calculation, not measurement): evaluating 5 symbols every minute for 6.5 hours gives 1,950 snapshots per day, i.e. about $2 per day with Haiku and $37 with Sonnet. A lever not implemented: do not call the model when the rules in code are enough (market closed, for example).

## 9. Limits and banking version

- My labels were set with the same cascade as the rules: the rules' 100 % score does not prove that the cascade is right.
- The real dataset only contains three of the seven evaluable labels (MARKET_CLOSED, UNCLASSIFIABLE, NO_GAP); LIQUIDITY, FEES, CANDIDATE and STALE_DATA are only tested on synthetic cases that I built.
- Within this scope, the rules in code do as well as the agent for $0; the agent brings the justification, the trace and the escalation, not the correctness.
- Corporate actions are not collected (CORPORATE_EVENT cannot be evaluated), and CROSS_ISSUER and CREATION_ACCESS are never assigned.
- The graph's state is in memory: it is lost if the process stops (a SQLite checkpointer would solve this).
- The thresholds (25 bp margin, 5 minutes for the bar, 120 s for the book) are provisional.
- Banking version, to be built: immutable audit log, persistent graph state, model hosting under control, human validation before any action.

**Planner / executor / writer variant (measured on the same 60 snapshots, 2 runs).**
Architecture: a first call chooses the tools without seeing the data, the code runs them (and rejects an invented name), a second call without tools writes the JSON with the same prompt and the same validation. No loop, no repair. This is not a multi-agent system of specialists: it is a plan → execute → write sequence.
Thresholds and decision rule set before coding: adopt the variant only if the average real cost is ≤ $0.00077 (at least 25 % less than the loop) with at least equal accuracy and invalid JSON ≤ 5 %.

| Metric | Loop (`final`) | Variant (`plan`, `plan2`) |
|---|---|---|
| Real / synth accuracy | 100 % / 100 % | 100 % / 100 % (2 runs) |
| Invalid JSON | 0 % | 0 % |
| Average real cost | $0.001020 | $0.000599 and $0.000594 (−41 %) |
| Average synth cost | $0.001212 | $0.000691 and $0.000657 (−44 %) |
| Average duration (real) | ≈ 3.5 s | ≈ 3.7 s |
| Plans containing all 5 tools | not applicable | 120/120 |

Result: the decision rule is met. My cost forecast ($0.0006 to $0.0013, with no expected saving) was too cautious: the saving comes from the history no longer being sent at each turn. The variant is not faster (two calls in sequence).
Reading: the planner chose the 5 tools in 120 cases out of 120. It behaves like a constant: on this task, the choice of tools could be written in the code. The gain therefore comes from the absence of a loop, not from the planning.
Limits: accuracy caps at 100 % (the rules are in the prompt), so only cost discriminates; "zero repetition" is true by construction and proves nothing; tool errors were not tested (none in the 120 runs) whereas the loop stops after two errors; the variant has no JSON repair; a single model (Haiku, effort low).
Decision: for a task where the five tools are always used, I use the fixed sequence by default (`--mode fixed` in `run.py`). The agent loop remains available (`--mode loop`) for cases where the choice of tools would depend on the results. Accuracy caps at 100 % everywhere: only cost and duration discriminate.

- **Execution:** validation pause in memory (no resume after the program stops); no comment on the human decision; the collection is run as a separate program: a failure midway leaves a partial batch.
- **Agent loop:** tool repetition remains at ≈ 2 % (8 stops out of 380); the planned fix (replay the stored result at the first duplicate) is not implemented. The fixed sequence avoids it by construction.
- **Fees:** the cited document gives a purchase spread of 1.0 % (100 bp), above my high scenario of 80 bp; I have not checked whether it applies to book orders. Higher fees give fewer candidates, never more.

## 10. Decision log

| Decision | Alternative rejected | Why |
|---|---|---|
| Two directional gaps at executable prices | A single gap at the mid price | The mid ignores the bid and the ask separately and overstates (MSFT: +78 bp against +11.5 bp) |
| Reference size set by the code | Let the model choose the size | The model could not make a gap appear by changing the size |
| Reference size = $1,000 | A mid price without a size, or a size chosen by the model | The average price obtained by walking the book depends on the size: too small, the gap says nothing executable; too large, the book no longer absorbs it and everything becomes `LIQUIDITY`. I kept the largest size the book absorbs in at least 80 % of the snapshots. Of five sizes tested (20 snapshots), three are absorbed 16 times out of 20, one 15 times and one 5 times. $1,000 is the largest at 16/20. A fragile choice: it lands exactly on the 80 % threshold (one snapshot fewer and the size would be dropped). Limit: only 20 snapshots, to be recomputed with more open sessions. |
| Absolute margin of 25 bp (provisional) | Margin relative to fees (20 %) | A relative margin says nothing about measurement noise (8 to 22.5 bp); the value will be recalibrated with open sessions |
| Freshness thresholds: bar 5 min, book 120 s | Thresholds of the order of a second | Measurement: one-minute bars, book up to 35 s at the weekend; rule: about 3 to 4 times the maximum normal value observed |
| `NO_GAP` label | Reuse `FEES` | `FEES` assumes a gross gap exists; the ambiguity had made the agent loop |
| Tools called in two turns imposed by the prompt | Let the model choose freely | Fewer iterations (the weekend only reads two), comparable traces |
| Tool errors returned as data | Exceptions | The model can react, the loop does not crash |
| Pydantic validation and a single repair | Retry until valid | Bounded cost (about $0.0007), failures visible in the traces |
| Haiku 5.5 everywhere | Sonnet everywhere | About 20 times more expensive; Sonnet only for the comparison |
| LangGraph graph around the loop | Keep the loop alone | The classification does not need it; the human validation does: pause with saved state, then resume |
| Critique by recomputation in code | Critique by a second LLM | The check does not depend on the model, it is free, and the same function serves as the evaluation's comparison baseline |
| `interrupt()` as the node's first instruction, unique `thread_id` per run | `interrupt()` after some work in the node; fixed `thread_id` | On resume the node restarts from its beginning (verified); a shared `thread_id` would mix the states of two runs |
| In-memory checkpointer | SQLite checkpointer | Enough for a prototype run in a single terminal; limit documented |
| Fixed sequence by default | Agent loop, planner | −56 % cost, −25 % duration, same accuracy; the planner chose the 5 tools in 120 cases out of 120 |
| `run.py` runs `collect.py` as a separate program | Rewrite `collect.py` as functions | Do not touch already tested code; the lines appended to `snapshots.jsonl` identify today's snapshots |
| One text report per run, on top of the JSONL log | A single cumulative file | A readable, dated document per run; the log remains for the machine |
| `--replay` and `--snapshot` | Mandatory collection at each demo | Demonstrate without depending on the market being open |


| Date | Observation | Rationale |
|---|---|---|
| 24 Nov. 2026 | Rule 1 (UNCLASSIFIABLE) before rule 2 (MARKET_CLOSED); 7 weekend snapshots without a quote relabelled before any run | A missing quote is a collection failure to escalate, even with the market closed |
| 24 Nov. 2026 | Ten synthetic cases built from run 143521Z, reported separately | The real data contain neither LIQUIDITY, nor FEES, nor CANDIDATE |
| 24 Nov. 2026 | Evaluation thresholds set before the runs | Avoid tuning them to the results |
| 24 Nov. 2026 | No code fix for the repetition stops | Cumulative rate of 3 %, within the threshold; the graph sends the missing answer to human validation |
| 24 Nov. 2026 | Haiku 5.5 at `low` effort kept; Sonnet and `high` rejected | Same correctness, minimal cost and latency; Sonnet costs 19 times more |

## Running the project

From `en/`, with the environment activated (`source .venv/bin/activate`) and the `ANTHROPIC_API_KEY` key set in the terminal:

```
python run.py                            # collects, classifies, critiques, terminal validation if needed, report in reports/
python run.py --replay                   # no collection: replays the last recorded batch (the model needs the network)
python run.py --snapshot SYNTH-09_SPY    # a specific case; here the human validation screen (approve or reject)
python run.py --mode loop                # the agent loop instead of the fixed sequence
python test_rag.py                       # 5/6 expected
python test_graph.py                     # "4 cases OK" expected
EFFORT=low python evaluate.py final      # measurement (≈ $0.06); put VARIANT=fixed in front for the fixed sequence
python evaluate.py final --report        # rereads the recorded results
```
Do not collect outside US market hours if you want open-market cases: you would only get "market closed".

**Additional commands:**

```
python init_labels.py                           # completes data/labels.csv
python make_edge_cases.py                       # generates the synthetic cases
python evaluate.py <name>                       # runs the evaluation (resumes where it stopped)
python evaluate.py <name> --report              # prints the report without calling the model
EFFORT=medium python evaluate.py medium         # effort: low (default), medium or high
MODEL=claude-sonnet-5-5 python evaluate.py sonnet
python run_graph.py <snapshot_id>               # one snapshot through the graph, with human validation
python test_rules.py ; python test_rules_synth.py ; python test_graph.py ; python test_repair.py
```
