# junit-shift

Find new failures in a noisy CI run. Compare two JUnit XML files or two
directories of shards. A previously failing test that disappears from a
run gets its own category, so a dropped shard cannot look like a fix.

Python 3.10+ · Standard library only · MIT

## Quickstart: a green build lost a test

Clone the repository or choose **Code → Download ZIP** and extract it.
Open a terminal in the folder containing `junit_shift.py`. If `python`
is unavailable, try `py` on Windows or `python3` on Linux and macOS.

**The first command should exit with code 1.** The example deliberately
drops a test. No pytest or CI account is required.

```sh
python junit_shift.py examples/lost-id/base.xml examples/lost-id/head.xml --require-complete
```

Both reports contain only passing results. But yesterday's run had
`pay` and `refund`; today's has only `pay`.
The key lines are:

```text
new: 0
missing: 0
absent: 1
  ["checkout", "Card", "refund"]
```

`missing` tracks only previously **failing** tests. `absent` also catches
a previously **passing** test that disappeared. To simulate recovery,
compare the complete report with itself (exit 0, `absent: 0`):

```sh
python junit_shift.py examples/lost-id/base.xml examples/lost-id/base.xml --require-complete
```

In CI, restore the missing test and rerun the suite rather than copying
the baseline into the current results. Check for intentional renames or
removals before updating the baseline.

## Compare failures and fixes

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

## Use in CI

Keep the two runs in separate directories containing only trusted JUnit
reports. For example, after downloading the baseline and current artifacts,
run the following step in GitHub Actions with Python already available.

```yaml
- name: Check for new failures
  run: python junit_shift.py reports/base reports/head --fail-on-new
```

Exit codes are 0 for a completed comparison, 1 when either enabled check
triggers, and 2 for input errors, including a run with no cases.
`--fail-on-new` checks new failures. Add `--require-complete` to check for
missing IDs too. Both flags work independently with text or JSON output.

## GitHub Action

After downloading both trusted reports, run this step with Python 3.10+
available as `python`. Replace `COMMIT_SHA` with the full commit hash of
the action version you reviewed.

```yaml
- name: Check for regressions and missing tests
  uses: bogdanovartem1999-stack/junit-shift@COMMIT_SHA
  with:
    before: reports/base
    after: reports/head
    require-complete: 'true'
```

New failures always fail the step. With the optional completeness check
enabled, dropping the passing `refund` test in the quickstart also fails
the step (`new: 0`, `absent: 1`). Remove the last line to allow missing IDs.
The action runs the bundled script without a pip install.

## Reading the diff

| JSON key | Meaning |
| --- | --- |
| new | Fails now and had no baseline failure, including newly added tests |
| persistent | Failed in both runs |
| fixed | Failed before and now passes with no failures |
| skipped | Failed before and now has only skipped results |
| missing | Failed before and has no result now |
| absent | Any baseline ID with no current result, including missing failures. Only emitted with `--require-complete` |
| mixed | Both passed and failed in the current run, also counted in new or persistent |

The reader scans `*.xml` recursively and matches the immediate suite name,
classname and testcase name exactly. Missing suite and class names default
to empty strings. Keep identifiers stable across runs. Renames appear as
different tests. Repeated IDs are grouped across files, so compare each
platform separately if their outcomes should stay independent.

A direct `failure` or `error` child marks a failure, then `skipped` marks a
skip. A test with `status="notrun"` (such as a disabled GoogleTest case)
also counts as skipped unless it has a failure or error. Other cases count
as passes. Producer-specific retry tags are ignored.
Mixed outcomes can indicate retries or collisions between identical IDs.

## Contributing

Run `python -m unittest -v`. [Report a parsing bug](https://github.com/bogdanovartem1999-stack/junit-shift/issues/new) with a small sanitized
XML example, the reporter name and expected grouping. Please include a
regression test with fixes. Avoid sharing full CI logs or private test data.
