# junit-shift

Find new failures in a noisy CI run. Compare two JUnit XML files or two
directories of shards. A previously failing test that disappears from a
run gets its own category, so a dropped shard cannot look like a fix.

Python 3.10+ · Standard library only · MIT

## Try the sample

Download the [source ZIP](https://github.com/bogdanovartem1999-stack/junit-shift/archive/refs/heads/main.zip),
extract it and run these commands from its root.

```sh
python junit_shift.py before.xml after.xml
python junit_shift.py before.xml after.xml --json
```

The checkout example has one new failure (discount), one persistent error
(refund) and one fix (receipt). The tax test was skipped and the delivery
test disappeared. Each output row contains the suite, class and test name.
Failure messages and captured logs stay out of the output.

## Check a pytest run for lost tests

With pytest installed, save a baseline. After changing the code or CI
configuration, run the same suite again and compare the two reports.

```sh
python -m pytest --junitxml=base.xml
# Make your changes here.
python -m pytest --junitxml=head.xml
python junit_shift.py base.xml head.xml --require-complete --fail-on-new
```

Suppose two parallel jobs each ran 50 passing tests yesterday. Today
only one job uploads a report. With stable, unique test IDs, the comparison
prints `new: 0` and `absent: 50` and exits with code 1. The absent list
also includes deliberately removed or renamed tests. Skipped cases are
still present. Duplicate IDs across jobs can hide missing reports.

## Catch a lost report even when every test ID is present

The bundled example runs the same test on Linux and Windows. Only the
Linux report arrived in the second run. Test IDs alone cannot tell the
difference. Run both checks from the repository root:

```sh
python junit_shift.py examples/shards/base examples/shards/head --require-complete
# Exit 0: absent: 0
python junit_shift.py examples/shards/base examples/shards/head --require-shards
# Exit 1 (expected): absent_shards: 1
#   "windows/results.xml"
```

Use `--require-shards` with **two directories** and stable report paths.
It checks each previously populated XML file for at least one test case at
the same relative path, not whether its contents or test count match.
Empty baseline files and additional reports are fine. A renamed file
counts as missing. If a run has no cases at all, input error 2 takes
precedence. Relative paths appear in the output; use generic names if
sharing it. Combine with `--require-complete` for lost IDs, and compare
platforms separately to find individual tests missing on only one platform.

## Catch tests that silently stopped running

A test marked skipped still has an ID and a report. In this example
`refund` passed before, but a missing fixture makes it skip now.
`receipt` was already skipped. Compare the two runs:

```sh
python junit_shift.py examples/skips/base examples/skips/head --fail-on-new --require-complete --require-shards
# Exit 0: no new failures, missing IDs or missing reports
python junit_shift.py examples/skips/base examples/skips/head --no-new-skips
# Exit 1 (expected): newly_skipped: 1
#   ["checkout", "Card", "refund"]
```

`--no-new-skips` checks previously passing or failing IDs with only skips
now. A failed-to-skipped ID appears in both `skipped` and `newly_skipped`.
Already skipped, brand-new and missing IDs do not trigger this check.
Like the other ID checks, it groups retries and shards: any current pass
or failure for the same ID means that test still ran somewhere.

## Use in CI

Keep the two runs in separate directories containing only trusted JUnit
reports. For example, after downloading the baseline and current artifacts,
run the following step in GitHub Actions with Python already available.

```yaml
- name: Check for new failures
  run: python junit_shift.py reports/base reports/head --fail-on-new
```

Exit codes are 0 for a completed comparison, 1 when any enabled check
triggers, and 2 for input errors, including a run with no cases.
`--fail-on-new` checks new failures. Add `--require-complete` to check for
missing IDs, `--require-shards` to check report coverage, or `--no-new-skips`
to catch executed tests becoming skip-only. These checks work independently
with text or JSON output.

## Reading the diff

| JSON key | Meaning |
| --- | --- |
| new | Fails now and had no baseline failure, including newly added tests |
| persistent | Failed in both runs |
| fixed | Failed before and now passes with no failures |
| skipped | Failed before and now has only skipped results |
| missing | Failed before and has no result now |
| absent | Any baseline ID with no current result, including missing failures. Only emitted with `--require-complete` |
| absent_shards | Sorted relative paths (strings, using `/`) of missing or newly empty reports. Only emitted with `--require-shards` |
| newly_skipped | Previously passed or failed, now only skipped. Only emitted with `--no-new-skips` |
| mixed | Both passed and failed in the current run, also counted in new or persistent |

The reader scans `*.xml` recursively and matches the immediate suite name,
classname and testcase name exactly. Missing suite and class names default
to empty strings. Keep identifiers stable across runs. Renames appear as
different tests. Repeated IDs are grouped across files, so compare each
platform separately if their outcomes should stay independent.

A direct `failure` or `error` child marks a failure, then `skipped` marks a
skip. Other cases count as passes. Producer-specific retry tags are ignored.
Mixed outcomes can indicate retries or collisions between identical IDs.

## Contributing

Run `python -m unittest -v`. The [test workflow](.github/workflows/test.yml)
runs this suite on Linux and Windows with Python 3.10 and 3.13.

[Report a parsing bug](https://github.com/bogdanovartem1999-stack/junit-shift/issues/new) with a small sanitized
XML example, the reporter name and expected grouping. Please include a
regression test with fixes. Avoid sharing full CI logs or private test data.
