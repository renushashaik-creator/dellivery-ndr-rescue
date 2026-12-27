"""Evaluate first actionable customer turns against the supplied pilot JSONL."""
import argparse
import collections
import json
from agent import interpret


def evaluate(path):
    counts = collections.Counter()
    correct = collections.Counter()
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        state = {"lang": row["language"], "reason": row["reason_code"]}
        predicted = "no_reply"
        for turn in row["customer_turns"]:
            predicted, _, _ = interpret(turn, state)
            if predicted not in ("incomplete", "redirect"):
                break
        gold = row["gold"]["action"]
        counts[gold] += 1
        correct[gold] += predicted == gold
    total = sum(counts.values())
    return {"total": total, "accuracy": sum(correct.values()) / total if total else 0,
            "by_action": {k: {"correct": correct[k], "total": v} for k, v in counts.items()}}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("jsonl")
    print(json.dumps(evaluate(p.parse_args().jsonl), indent=2))
