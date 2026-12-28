"""The one command of Track 1, and the numbers its README repeats."""
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path.insert(0, str(D))
import evaluate as V  # noqa: E402


def result(name):
    return V.row(V.run(next(j for j in V.JOBS if j[0].startswith(name))))


def test_the_submitted_workflow_on_new_layouts_is_what_the_readme_says():
    (a, n), (g, p), (s, c) = result("`workflow6.json`, API: `layouts2`")
    line = next(x for x in (D / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("| **`workflow6.json`, the twelve looks"))
    assert [int(x) for x in re.findall(r"(\d+) of (\d+)", line) for x in x] == [a, n, g, p, s, c]


def test_the_playground_rows_add_up_to_the_readme():
    rows = [result(f"`workflow4.json`, Playground: `{s}`") for s in ("seven", "gaps", "pack")]
    total = [sum(r[i][k] for r in rows) for i in range(3) for k in range(2)]
    line = next(x for x in (D / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("| `workflow4.json`, an older version: 75"))
    assert [int(x) for x in re.findall(r"(\d+) of (\d+)", line) for x in x] == total


def test_the_playground_run_of_the_submitted_workflow_is_what_the_readme_says():
    (a, n), (g, p), (s, c) = result("`workflow6.json`, Playground: `layouts2`")
    line = next(x for x in (D / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("| The same in the Playground itself"))
    assert [int(x) for x in re.findall(r"(\d+) of (\d+)", line) for x in x] == [a, n, g, p, s, c]


def test_the_trucks_with_a_fourth_page_are_what_the_readme_says():
    (a, n), (g, p), (s, c) = result("`workflow7.json`, Playground: `runs2`")
    line = next(x for x in (D / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("| **`workflow7.json`, the one we submit"))
    assert [int(x) for x in re.findall(r"(\d+) of (\d+)", line) for x in x] == [a, n, g, p, s, c]


def test_a_playground_table_that_is_not_there_is_named_and_not_counted():
    r = V.run(("x", V.PLAY, "--set nothing"))
    assert r["missing"] and V.row(r) is None and "not run" in V.table([r])


def test_the_limits_of_the_true_share():
    assert round(V.at_most(0, 18), 3) == 0.153 and round(V.at_most(0, 78), 3) == 0.038


def test_the_links_of_both_readmes_exist():
    for name in ("README.md", "HISTORY.md"):
        for link in re.findall(r"\]\(([^)#]+)(#[^)]*)?\)", (D / name).read_text(encoding="utf-8")):
            assert link[0].startswith("http") or (D / link[0]).exists(), (name, link)
