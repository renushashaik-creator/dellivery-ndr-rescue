"""Evaluate first actionable customer turns against the supplied pilot JSONL."""
import argparse
import collections
import json
import re
import datetime as dt
from agent import interpret, today


def normalized(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def payload_matches(action, payload, gold):
    if action != gold["action"]:
        return False
    if action == "reattempt":
        expected = (today() + dt.timedelta(days=gold["day_offset"])).isoformat()
        return payload.get("date") == expected and payload.get("slot") == gold["slot"]
    if action == "address_update":
        return all(normalized(payload.get(k)) == normalized(gold.get(k))
                   for k in ("line1", "landmark", "pincode"))
    return True


def evaluate(path):
    counts = collections.Counter()
    correct = collections.Counter()
    structured_correct = 0
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        state = {"lang": row["language"], "reason": row["reason_code"]}
        predicted, payload = "no_reply", {}
        for turn in row["customer_turns"]:
            predicted, payload, _ = interpret(turn, state)
            if predicted not in ("incomplete", "redirect"):
                break
        gold = row["gold"]["action"]
        counts[gold] += 1
        correct[gold] += predicted == gold
        structured_correct += payload_matches(predicted, payload, row["gold"])
    total = sum(counts.values())
    return {"total": total, "accuracy": sum(correct.values()) / total if total else 0,
            "structured_accuracy": structured_correct / total if total else 0,
            "by_action": {k: {"correct": correct[k], "total": v} for k, v in counts.items()}}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("jsonl")
    print(json.dumps(evaluate(p.parse_args().jsonl), indent=2))
