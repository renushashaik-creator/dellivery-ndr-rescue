"""Run focused pilot checks without invoking billed providers."""
import argparse
import os
import sys
import unittest


def tests_in(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from tests_in(item)
        else:
            yield item


def group(test_id):
    module = test_id.split(".", 1)[0]
    if module == "test_brand_policies" or test_id.endswith("test_brand_restricts_actions"):
        return "brand"
    if module in {"test_tms_client", "test_sync", "test_outcomes", "test_live_tms"}:
        return "integration"
    if test_id.startswith("test_pilot.WriteTests.") or (
        module == "test_eval_hooks" and test_id.endswith(("test_read_retry_and_pagination",
                                                        "test_lost_response_retries_same_key"))):
        return "integration"
    if module in {"test_eval_hooks", "test_pilot", "test_live_hooks", "test_live_bonus"}:
        return "conversation"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", choices=("all", "brand", "integration", "conversation"), default="all")
    parser.add_argument("--live-tms", action="store_true", help="Use fresh TMS sandbox tenants")
    parser.add_argument("--hosted-url", help="Also check native scripts and pincodes on the hosted pilot")
    parser.add_argument("--list", action="store_true", help="List selected tests without running them")
    args = parser.parse_args()
    if args.live_tms:
        os.environ["RUN_LIVE_TMS"] = "1"
    if args.hosted_url:
        os.environ["RUN_LIVE_BONUS"] = "1"
        os.environ["LIVE_PILOT_URL"] = args.hosted_url
    suite = unittest.defaultTestLoader.discover("tests")
    selected = {"brand": [], "integration": [], "conversation": []}
    for test in tests_in(suite):
        name = test.id()
        module = name.split(".", 1)[0]
        if module in {"test_live_tms", "test_live_hooks"} and not args.live_tms:
            continue
        if module == "test_live_bonus" and not args.hosted_url:
            continue
        category = group(name)
        if category and args.module in ("all", category):
            selected[category].append(test)
    success = True
    for category, cases in selected.items():
        if not cases:
            continue
        print(f"\n{category.upper()} ({len(cases)} tests)", flush=True)
        if args.list:
            for case in cases:
                print(case.id())
            continue
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(cases))
        success = result.wasSuccessful() and success
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
