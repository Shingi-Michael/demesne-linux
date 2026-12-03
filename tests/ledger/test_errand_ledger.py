#!/usr/bin/python3
"""The Ledger shows errands and what Demesne did in apps, not only files.

Runs `demesne-ledger` against the stand-in engine from test_engine_ledger and
a stand-in journal holding errand runs (demesne-errand) and app use
(demesne-computer).

    python3 tests/ledger/test_errand_ledger.py
"""
import calendar
import json
import pathlib
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_engine_ledger import Engine, LedgerFromEngine  # noqa: E402

T = calendar.timegm(time.strptime("2026-12-02T10:00:00", "%Y-%m-%dT%H:%M:%S"))   # every stand-in turn starts here

JOURNALCTL = """#!/bin/sh
# Stand-in journal: one file of JSON lines per SYSLOG_IDENTIFIER.
case " $* " in *" --user "*) exit 0 ;; esac
for a in "$@"; do
    case "$a" in SYSLOG_IDENTIFIER=*) cat "$JOURNAL_FIXTURE/${a#SYSLOG_IDENTIFIER=}.jsonl" 2>/dev/null ;; esac
done
"""


def line(at, message, **fields):
    return json.dumps({"__REALTIME_TIMESTAMP": str((T + at) * 1_000_000), "MESSAGE": message,
                       **{f"DEMESNE_{k.upper()}": v for k, v in fields.items()}})


def errand(run, name, session, at, event, message, **fields):
    return line(at, message, run=run, errand=name.lower().split()[0], errand_name=name, session=session,
                event=event, **fields)


class LedgerWithErrands(unittest.TestCase):
    # The stand-in engine and its set-up, without the other file's tests.
    tearDownClass = classmethod(LedgerFromEngine.tearDownClass.__func__)
    setUp = LedgerFromEngine.setUp
    ledger = LedgerFromEngine.ledger

    @classmethod
    def setUpClass(cls):
        LedgerFromEngine.setUpClass.__func__(cls)
        t = pathlib.Path(cls.tmp.name)
        fixture = t / "journal"
        fixture.mkdir()
        (t / "nojournal" / "journalctl").write_text(JOURNALCTL)
        cls.env["JOURNAL_FIXTURE"] = str(fixture)
        (fixture / "demesne-computer.jsonl").write_text("\n".join([
            line(9, "Errand screen started", run="composer", event="start"),
            line(10, "Opened Text Editor", run="composer", event="open", target="Text Editor"),
            line(12, "Typed 11 characters", run="composer", event="type", text="hello world"),
            line(500, "Clicked Save", run="composer", event="click"),          # after every turn ended
            line(30, "Clicked Send", run="errand-r1", event="click", errand="weekly"),
        ]) + "\n")
        (fixture / "demesne-errand.jsonl").write_text("\n".join([
            errand("r1", "Weekly report", "s3", -1, "start", "Errand Weekly report started",
                   task="Write the weekly report and send it to the team"),
            errand("r1", "Weekly report", "s3", 5, "step", "write_file completed", tool="write_file",
                   args=json.dumps({"path": "report.md", "content": "x"})),
            errand("r1", "Weekly report", "s3", 6, "step", "run_command completed", tool="run_command",
                   args=json.dumps({"argv": ["demesne-computer", "click", "3", "--session", "errand-r1"]})),
            errand("r1", "Weekly report", "s3", 7, "step", "read_file completed", tool="read_file",
                   args=json.dumps({"path": "report.md"})),
            errand("r1", "Weekly report", "s3", 8, "step", "run_command completed", tool="run_command",
                   args=json.dumps(json.dumps({"argv": ["ls", "-la"]}))),     # encoded twice, as older errands wrote it
            errand("r1", "Weekly report", "s3", 9, "step", "update_plan completed", tool="update_plan"),
            errand("r1", "Weekly report", "s3", 20, "waiting", "Waiting for you: send the report", tool="click"),
            errand("r1", "Weekly report", "s3", 41, "done", "Errand Weekly report done", summary="Sent it."),
            errand("r2", "Tidy downloads", "s9", 100, "start", "Errand Tidy downloads started"),
            errand("r2", "Tidy downloads", "s9", 104, "step", "run_command failed", tool="run_command",
                   args='{"argv": ["rm", "-r", "old'),                          # cut off by the journal
            errand("r2", "Tidy downloads", "s9", 105, "step", "delete_path denied", tool="delete_path",
                   args=json.dumps({"path": "old.zip"})),
            errand("r2", "Tidy downloads", "s9", 110, "failed", "Errand Tidy downloads failed", summary="No."),
            errand("r3", "Nightly", "", 200, "skipped", "Errand Nightly skipped: Pause all is on"),
            errand("r4", "Never began", "", 210, "failed", "Errand Never began couldn't start: no engine"),
            errand("r5", "Died quietly", "s9", 220, "start", "Errand Died quietly started", task="Count things"),
            errand("r5", "Died quietly", "s9", 230, "step", "run_command completed", tool="run_command",
                   args=json.dumps({"argv": ["wc", "-l", "x"]})),
        ]) + "\n")

    def rows(self):
        return {r["session"]: r for r in json.loads(self.ledger("--json").stdout)}

    def test_app_use_goes_with_its_turn(self):
        rows = self.rows()
        self.assertIn("engine.s1.t2", rows)     # changed no file, but used an app
        r = rows["engine.s1.t2"]
        self.assertEqual(r["files"], [])
        self.assertEqual([s["what"] for s in r["steps"]], ["Opened Text Editor", "Typed 11 characters"])
        self.assertEqual([s["what"] for s in rows["engine.s1.t1"]["steps"]],
                         ["Opened Text Editor", "Typed 11 characters"])

    def test_errand_steps_join_the_turn_that_changed_files(self):
        r = self.rows()["engine.s3.t3"]
        self.assertEqual(r["errand"], "Weekly report")
        self.assertEqual(r["status"], "done")
        self.assertEqual([s["what"] for s in r["steps"]], [
            "Changed report.md", "Ran ls -la", "Opened Text Editor", "Typed 11 characters",
            "Waiting for you: send the report", "Clicked Send"])
        self.assertEqual(r["files"], [str(self.work / "report.md")])

    def test_errand_that_changed_nothing_has_its_own_entry(self):
        rows = self.rows()
        r = rows["errand.tidy.r2"]
        self.assertEqual((r["agent"], r["title"], r["exit"], r["files"]), ("demesne", "Errand: Tidy downloads", "1", []))
        self.assertIs(r["undoable"], False)
        self.assertEqual([s["what"] for s in r["steps"]], ["Ran a command (failed)", "Deleted old.zip (not allowed)"])
        self.assertEqual(r["end"] - r["start"], 10)
        self.assertFalse([k for k in rows if k.startswith("errand.nightly")])   # skipped runs are not entries
        self.assertFalse([k for k in rows if k.startswith("errand.never")])     # nor is one that never began
        self.assertEqual(list(rows)[:2], ["errand.died.r5", "errand.tidy.r2"])  # newest first

    def test_a_run_whose_runner_died_is_not_running_forever(self):
        r = self.rows()["errand.died.r5"]
        self.assertEqual((r["status"], r["end"] - r["start"]), ("stopped", 10))
        self.assertEqual(r["title"], "Errand: Count things")
        self.assertEqual([s["what"] for s in r["steps"]], ["Ran wc -l x"])

    def test_one_entry_in_words(self):
        out = self.ledger("--session", "errand.tidy.r2").stdout
        self.assertIn("Asked: Errand: Tidy downloads", out)
        self.assertIn("No files changed.", out)
        self.assertIn("What it did:", out)
        self.assertIn("Deleted old.zip (not allowed)", out)
        self.assertIn("  2 steps", self.ledger().stdout)

    def test_files_still_gets_only_files(self):
        lines = self.ledger("--tsv").stdout.splitlines()
        self.assertEqual(len(lines), 5)
        self.assertTrue(all(l.split("\t")[2].startswith("engine.") for l in lines))

    def test_undo_still_works_on_an_errand_turn(self):
        self.ledger("--engine-undo", "engine.s1.t1")
        self.assertEqual(Engine.undone, [{"turnId": "t1"}])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "LedgerWithErrands"], verbosity=2)
