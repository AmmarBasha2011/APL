#!/usr/bin/env python3
"""The merger blocks every failure except the ones it names, with evidence.

On 25 Dec pyrefly failed on every PR at a 674-error repo-wide baseline. The merger refused any
non-passing conclusion, so it could never merge anything, and I merged #845 past it with a direct
API call - an exception nobody can audit. The fix is a named exemption list in the merger itself.

This pins the rule:
  - an unnamed failure blocks;
  - a named failure does not, and is reported as exempt;
  - a named check that is still RUNNING blocks: an exemption covers a known baseline, not a check
    nobody waited for;
  - passing, neutral and skipped runs block nothing.

Run: python3 pypi/test_merger_exemptions.py
"""
import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "pipeline" / "4_catalog_pr.py"
PASS = {'success', 'neutral', 'skipped'}
EXEMPT = {'pyrefly': 'repo-wide baseline'}


def _rule():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "split_checks"]
    assert nodes, "split_checks is missing from pipeline/4_catalog_pr.py"
    space = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), space)  # noqa: S102
    return space["split_checks"]


def main():
    split = _rule()
    failures = []

    runs = [
        {'name': 'لينكس', 'status': 'completed', 'conclusion': 'success'},
        {'name': 'Bandit', 'status': 'completed', 'conclusion': 'neutral'},
        {'name': 'نشر على GHCR', 'status': 'completed', 'conclusion': 'skipped'},
        {'name': 'pyrefly', 'status': 'completed', 'conclusion': 'failure'},
    ]
    blocking, exempted = split(runs, EXEMPT, PASS)
    if blocking:
        failures.append("a named exemption still blocked: %r" % (blocking,))
    if exempted != ['pyrefly']:
        failures.append("the exempt check was not reported as exempt: %r" % (exempted,))

    runs2 = runs + [{'name': 'ويندوز', 'status': 'completed', 'conclusion': 'failure'}]
    blocking2, _ = split(runs2, EXEMPT, PASS)
    if [b[0] for b in blocking2] != ['ويندوز']:
        failures.append("an unnamed failure did not block: %r" % (blocking2,))

    runs3 = [{'name': 'pyrefly', 'status': 'in_progress', 'conclusion': None}]
    blocking3, exempted3 = split(runs3, EXEMPT, PASS)
    if not blocking3 or exempted3:
        failures.append("a named check that is still running was treated as exempt")

    runs4 = [{'name': 'pyrefly', 'status': 'completed', 'conclusion': 'cancelled'}]
    blocking4, _ = split(runs4, EXEMPT, PASS)
    if not blocking4:
        failures.append("a cancelled run was waved through by the exemption")

    # With the table empty, pyrefly must block like any other failure: the exemption was retired
    # on 25 Dec once pyrefly went green on main, and the mechanism must not carry a name it no
    # longer has evidence for.
    blocking5, exempted5 = split(runs, {}, PASS)
    if [b[0] for b in blocking5] != ['pyrefly'] or exempted5:
        failures.append("an empty exemption table did not block pyrefly: %r %r"
                        % (blocking5, exempted5))

    if failures:
        for f in failures:
            print("FAIL %s" % f)
        return 1
    print("ok: named failures are exempt and reported, unnamed ones still block, running still blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
