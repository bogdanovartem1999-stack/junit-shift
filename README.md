# junit-shift

Find new failures in a noisy CI run. Compare two JUnit XML files or two
directories of shards. A previously failing test that disappears from a
run gets its own category, so a dropped shard cannot look like a fix.

Python 3.10+ · Standard library only · MIT

## Install from source

From the extracted repository, with a virtual environment active, run:

```sh
python -m pip install .
junit-shift before.xml after.xml --json
```

You can now run `junit-shift` from any directory with paths to your own
reports. The examples below also work without installation.

## Quickstart: a green build lost a test

**Two-minute volunteer test · Python 3.10+**  
Can you spot which test disappeared even though both reports show zero
failures? Use only the sample files. No coding, package installation or
CI account is needed.

1. [Download the ZIP](https://github.com/bogdanovartem1999-stack/junit-shift/archive/refs/heads/main.zip)
   and extract it. Open the folder containing `junit_shift.py`.
2. Open a terminal there. On Windows, type `cmd` in the folder's address
   bar and press Enter. On macOS or Linux, open Terminal, type `cd `
   followed by the folder path and press Enter.
3. Run each command separately. If `python` is unavailable, replace it
   with `py` on Windows or `python3` on macOS or Linux.

**First run** — Look for `absent` and note the test name below it.
Exit code 1 is expected.

```sh
python junit_shift.py examples/lost-id/base.xml examples/lost-id/head.xml --require-complete
```

**Second run** — Compare the complete report with itself. What changed?

```sh
python junit_shift.py examples/lost-id/base.xml examples/lost-id/base.xml --require-complete
```

<details>
<summary>Check your result</summary>

| Run | New failures | Absent tests | Exit code |
| --- | --- | --- | --- |
| First | 0 | 1 (`refund`) | 1 |
| Second | 0 | 0 | 0 |

The first report has both `pay` and `refund`. Only `pay` appears in the
second file. The CLI shows `missing: 0` because that group tracks
previously failing tests. The `absent` group includes previously passing
tests too.

</details>

**[Share your result or the first step that blocked you](https://github.com/bogdanovartem1999-stack/junit-shift/issues/new?template=quickstart.yml)**  
One sentence is enough. GitHub requires sign-in to post. Issues are
public. Please leave out private XML, logs, screenshots and local paths.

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
