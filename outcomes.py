"""Cohort measures derived from observed channel and TMS events."""
import statistics

DELIVERED = {"DELIVERED", "DELIVERY_SUCCESS", "REATTEMPT_DELIVERED"}
RTO = {"RTO", "RTO_CONFIRMED", "RETURNED", "RETURNED_TO_ORIGIN", "RTO_DELIVERED"}


def terminal(status):
    status = str(status or "").upper()
    if status in DELIVERED:
        return "delivered"
    if status in RTO:
        return "rto"
    return None


def ratio(a, b):
    return round(100 * a / b, 1) if b else None


def summarize(sessions, observations):
    contacted = [s for s in sessions if s.get("contacted_at")]
    resolved = [s for s in sessions if s.get("resolved") and s.get("outcome") != "opt_out"]
    candidates = [s for s in resolved if s.get("outcome") in ("reattempt", "address_update", "prepaid")]
    terminal_rows = [s for s in sessions if terminal(observations.get(s["id"], {}).get("status"))]
    delivered = [s for s in terminal_rows if terminal(observations[s["id"]]["status"]) == "delivered"]
    returned = len(terminal_rows) - len(delivered)
    attempts = [s for s in terminal_rows if s.get("outcome") == "reattempt"]
    attempt_success = sum(terminal(observations[s["id"]]["status"]) == "delivered" for s in attempts)
    times = [(s["resolved"] - s["contacted_at"]) / 60 for s in resolved
             if s.get("contacted_at") and s["resolved"] >= s["contacted_at"]]
    realized = sum(s.get("outcome") in ("reattempt", "address_update", "prepaid") for s in delivered)
    cost = sum(float(s.get("policy", {}).get("cost_per_contact_inr", .5)) for s in contacted)
    latency = [(s["contacted_at"] - s["attempted_at"]) / 60 for s in contacted
               if s.get("attempted_at") and s["contacted_at"] >= s["attempted_at"]]
    return {
        "shipments": len(sessions), "contacted": len(contacted), "resolved": len(resolved),
        "rescue_candidates": len(candidates), "candidate_rate_pct": ratio(len(candidates), len(sessions)),
        "realized_rescues": realized, "rescued_pct": ratio(realized, len(sessions)),
        "terminal_observed": len(terminal_rows), "rto_count": returned,
        "rto_rate_pct": ratio(returned, len(terminal_rows)),
        "reattempt_terminal": len(attempts), "reattempt_success_pct": ratio(attempt_success, len(attempts)),
        "median_resolve_min": round(statistics.median(times), 1) if times else None,
        "median_contact_latency_min": round(statistics.median(latency), 1) if latency else None,
        "estimated_cost_per_realized_rescue_inr": round(cost / realized, 2) if realized else None,
        "estimated_cost_per_candidate_inr": round(cost / len(candidates), 2) if candidates else None,
    }
