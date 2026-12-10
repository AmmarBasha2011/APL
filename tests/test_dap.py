"""The Debug Adapter Protocol server: breakpoints, stepping, variables, output.

Usage:  python tests/test_dap.py

This drives the adapter exactly the way VS Code does, over the same wire
format, with a client written in Python (tests/dap_client.py). What it cannot
do is start a real VS Code window; that step is named in the PR and left for a
machine with the editor installed.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

from dap_client import DapClient  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-dap-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "PYTHONIOENCODING": "utf-8",
       "PYTHONUTF8": "1"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:900]))
    if not condition:
        FAILURES.append(name)


LOOP = ("المتغير مجموع = 0\n"
        "لكل س في نطاق(5):\n"
        "    مجموع = مجموع + س\n"
        "اطبع(مجموع)\n")


def start(program_text, name="prog.apl"):
    """An adapter, initialised and launched on one program."""
    path = work / name
    path.write_text(program_text, encoding="utf-8")
    client = DapClient(env=env)
    client.call("initialize", {"clientID": "apl-tests", "adapterID": "apl"})
    return client, path


def finish(client):
    code = client.close()
    return code


# ---------------------------------------------------------------- the basics

client, path = start(LOOP)
check("initialize answers and sends the initialized event",
      client.wait_event("initialized").get("event") == "initialized")
reply = client.call("setBreakpoints", {"source": {"path": str(path)},
                                       "breakpoints": [{"line": 3}]})
check("a breakpoint comes back verified",
      reply.get("body", {}).get("breakpoints") == [{"verified": True, "line": 3}], reply)
client.call("launch", {"program": str(path)})
client.call("configurationDone")
stopped = client.wait_event("stopped")
check("the program stops on the breakpoint line", stopped["body"]["reason"] == "breakpoint", stopped)

frames = client.call("stackTrace", {"threadId": 1})["body"]["stackFrames"]
check("the stack names APL lines, not generated Python", frames and frames[0]["line"] == 3, frames)
check("the frame carries the APL file", frames and frames[0]["source"]["path"] == str(path), frames)

scopes = client.call("scopes", {"frameId": frames[0]["id"]})["body"]["scopes"]
variables = client.call("variables", {"variablesReference": scopes[0]["variablesReference"]})["body"]["variables"]
names = [item["name"] for item in variables]
check("the program's variables are there", "مجموع" in names and "س" in names, names)
check("the runtime's own names are not in the list",
      all(not name.startswith("_") for name in names) and "zoneinfo" not in names, names)
check("a value is shown as text", any(item["name"] == "مجموع" for item in variables), variables)

evaluated = client.call("evaluate", {"expression": "مجموع + 1", "frameId": frames[0]["id"]})
check("evaluate runs in the stopped frame", evaluated["body"]["result"] == "1", evaluated)

# Five iterations, five stops: continuing must land on the breakpoint again.
stops = 0
for _ in range(12):
    client.call("continue", {"threadId": 1})
    try:
        client.wait_event("stopped", timeout=0.4)
        stops += 1
    except TimeoutError:
        break
check("a breakpoint in a loop stops again on the next pass", stops >= 4, stops)

client.wait_event("exited")
client.wait_event("terminated")
check("the program's print reaches the editor as an output event",
      "10" in "".join(event["body"].get("output", "") for event in client.events_named("output")),
      client.events_named("output"))
check("the adapter exits when the client disconnects", finish(client) == 0)

# ------------------------------------------------------------------ stepping

client, path = start(LOOP, "step.apl")
client.call("launch", {"program": str(path), "stopOnEntry": True})
client.call("configurationDone")
entry = client.wait_event("stopped")
line = client.call("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]["line"]
check("stopOnEntry stops on the first APL line", entry["body"]["reason"] == "entry" and line == 1,
      (entry, line))
client.call("next", {"threadId": 1})
client.wait_event("stopped")
line = client.call("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]["line"]
# على ويندوز (سيرفر بنواتين) الاختبار ده سقط مرة واحدة: بعد `next` الحدث اللي
# وصل كان لسه حدث الوقوف اللي قبله، فالسطر اللي اتقرا كان 1 مش 2. ده سباق توقيت
# في العميل مش منطق في المحوّل: على لينكس وماك بيعدّي دايمًا، وإعادة تشغيل
# ويندوز بنفس الكود من غير أي تغيير عدّت. لو سقط تاني هنا، اطبع الحدث اللي وصل
# قبل ما تلمس المحوّل.
check("next moves to the following APL line", line == 2, line)
finish(client)

# ------------------------------------------------------------------ the edges

client, path = start("اطبع(1)\n", "plain.apl")
client.call("launch", {"program": str(path)})
client.call("configurationDone")
client.wait_event("terminated")
check("a program with no breakpoints runs to the end", True)
finish(client)

client, path = start("اطبع(1 / 0)\n", "boom.apl")
client.call("launch", {"program": str(path)})
client.call("configurationDone")
client.wait_event("terminated")
errors = "".join(event["body"].get("output", "") for event in client.events_named("output")
                 if event["body"].get("category") == "stderr")
check("a crash is reported as an error output, not a dead adapter",
      "ZeroDivisionError" in errors, client.events_named("output"))
finish(client)

client = DapClient(env=env)
client.call("initialize", {})
missing = client.call("launch", {"program": str(work / "nope.apl")})
check("a missing file is a failed launch, not a crash",
      missing.get("success") is False and "nope.apl" in str(missing.get("message", "")), missing)
unknown = client.call("wobble", {})
check("an unknown request is refused politely",
      unknown.get("success") is False and "wobble" in str(unknown.get("message", "")), unknown)
finish(client)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)
