# report_txt.py: writes a readable report (one .txt file per run) to the reports/ folder.
# Difference with data/decisions.jsonl: that log is for the machine (one line per case, append only);
# the report is the document a human reads.
import json
import os
from datetime import datetime

REPORTS_DIR = "reports"


def fmt_num(x, num=4):
    return f"{x:.{num}f}"  # 0.0031 -> "0.0031"


def auto_description(results, mode):
    n = len(results)
    escalations = sum(1 for s in results if (s.get("parsed") or {}).get("escalate"))
    humans = sum(1 for s in results if s.get("origin") == "human")
    disagreements = sum(1 for s in results if s.get("agreement") is False)
    cost = sum(
        (s.get("cost_usd") or 0.0) + (s.get("context_cost_usd") or 0.0)
        for s in results
    )
    return (
        f"{n} snapshot{'s' if n > 1 else ''}, mode {mode}, {escalations} escalation(s), {humans} human decision(s), "
        f"{disagreements} agent/rules disagreement(s), cost {fmt_num(cost)} $."
    )


def write_report(results, mode, note=None):
    """results = list of the graph's final states (one per snapshot). Returns the file path."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    now_dt = datetime.now()
    title = "BasisWatch · report from " + now_dt.strftime("%Y-%m-%d %H:%M:%S")
    filepath = os.path.join(
        REPORTS_DIR, now_dt.strftime("%Y-%m-%d_%H%M%S") + ".txt"
    )
    lines = [
        title,
        "Description: " + (note or auto_description(results, mode)),
        "=" * 70,
    ]
    for s in results:
        o = s.get("parsed") or {}
        lines.append("")
        lines.append(f"[{o.get('ticker', '?')}] {s['snapshot_id']}")
        if not o:
            lines.append(
                f"  No valid label from the agent (stop: {s.get('stop')}); rules: {s.get('rules_label')}"
            )
        else:
            lines.append(
                f"  Agent label: {o.get('label')} | rules: {s.get('rules_label')} | agreement: {'yes' if s.get('agreement') else 'no'}"
            )
            lines.append(
                f"  Escalate: {'yes' if o.get('escalate') else 'no'} | origin: {s.get('origin')} | stop: {s.get('stop')}"
            )
            lines.append(f"  Justification: {o.get('justification')}")
            lines.append(
                f"  Cited figures: {json.dumps(o.get('cited_figures'), ensure_ascii=False)}"
            )
        if s.get("issuer_context"):
            lines.append(
                f"  Issuer context: {s['issuer_context']} (sources: {', '.join(s.get('doc_sources', []))})"
            )
        if s.get("human_decision"):
            lines.append(f"  Human decision: {s['human_decision']}")
        lines.append(
            f"  Cost: {fmt_num(s.get('cost_usd') or 0.0, 5)} $ + context {fmt_num(s.get('context_cost_usd') or 0.0, 5)} $ | duration {s.get('duration_s')} s"
        )
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return filepath
