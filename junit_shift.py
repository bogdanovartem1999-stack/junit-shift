"""Compare JUnit XML runs without treating disappeared tests as fixes."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def tag(node):
    return node.tag.split("}")[-1]


def load_run(path):
    """Return the original mapping of test IDs to their observed outcomes."""
    return _read_run(path)[0]


def _read_run(path):
    directory = path.is_dir()
    files = sorted(path.rglob("*.xml")) if directory else [path]
    if not files:
        raise ValueError(f"{path}: no XML reports")
    results = {}
    populated_shards = set()
    for file in files:
        has_cases = False
        try:
            if file.is_dir():
                continue
            root = ET.parse(file).getroot()
        except (ET.ParseError, LookupError, ValueError) as exc:
            raise ValueError(f"{file}: {exc}") from exc
        if tag(root) not in {"testsuites", "testsuite"}:
            raise ValueError(f"{file}: expected testsuites or testsuite")
        for suite in root.iter():
            if tag(suite) != "testsuite":
                continue
            for case in suite:
                if tag(case) != "testcase":
                    continue
                name = case.get("name")
                if not name:
                    raise ValueError(f"{file}: testcase without a name")
                key = (suite.get("name", ""), case.get("classname", ""), name)
                markers = {tag(child) for child in case}
                if markers & {"failure", "error"}:
                    status = "failed"
                elif "skipped" in markers or case.get("status") == "notrun":
                    status = "skipped"
                else:
                    status = "passed"
                results.setdefault(key, set()).add(status)
                has_cases = True
        # A shard may contain only IDs already seen in another file.
        if directory and has_cases:
            populated_shards.add(file.relative_to(path).as_posix())
    if not results:
        raise ValueError(f"{path}: no test cases")
    return results, populated_shards


def compare(before, after):
    groups = {label: [] for label in
              ("new", "persistent", "fixed", "skipped", "missing", "mixed")}
    for key in sorted(before.keys() | after.keys()):
        old = before.get(key, set())
        new = after.get(key, set())
        if "failed" in new and "passed" in new:
            groups["mixed"].append(key)
        if "failed" in new:
            label = "persistent" if "failed" in old else "new"
        elif "failed" not in old:
            continue
        elif "passed" in new:
            label = "fixed"
        elif "skipped" in new:
            label = "skipped"
        else:
            label = "missing"
        groups[label].append(key)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="baseline XML file or directory")
    parser.add_argument("after", type=Path, help="current XML file or directory")
    parser.add_argument("--json", action="store_true", help="emit machine-readable groups")
    parser.add_argument("--fail-on-new", action="store_true", help="exit 1 on new failures")
    parser.add_argument(
        "--require-complete", action="store_true",
        help="exit 1 if any baseline test ID is absent from the current run",
    )
    parser.add_argument(
        "--require-shards", action="store_true",
        help="exit 1 if a non-empty baseline XML shard disappears or becomes empty "
             "(two directories with stable relative paths required)",
    )
    parser.add_argument(
        "--no-new-skips", action="store_true",
        help="exit 1 when a previously passing or failing test ID now has only skips",
    )
    args = parser.parse_args()
    if args.require_shards and not (args.before.is_dir() and args.after.is_dir()):
        parser.error("--require-shards requires two report directories")
    try:
        before, before_shards = _read_run(args.before)
        after, after_shards = _read_run(args.after)
        groups = compare(before, after)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.require_complete:
        groups["absent"] = sorted(before.keys() - after.keys())
    if args.require_shards:
        groups["absent_shards"] = sorted(before_shards - after_shards)
    if args.no_new_skips:
        groups["newly_skipped"] = sorted(
            key for key, outcomes in after.items()
            if outcomes == {"skipped"} and before.get(key, set()) & {"passed", "failed"}
        )
    if args.json:
        print(json.dumps(groups, indent=2))
    else:
        for label, cases in groups.items():
            print(f"{label}: {len(cases)}")
            for case in cases:
                print("  " + json.dumps(case))
    if (groups.get("absent") or groups.get("absent_shards") or groups.get("newly_skipped")
            or (args.fail_on_new and groups["new"])):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
