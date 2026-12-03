#!/usr/bin/env python3
"""Errands: the "when" reader, the rules, and one unattended run against a fake engine.

    python3 tests/automation/test_errands.py
"""
import datetime as dt
import http.server
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AUTO = ROOT / "packaging" / "demesne-automation"
sys.path.insert(0, str(AUTO))

TMP = pathlib.Path(tempfile.mkdtemp(prefix="errands-test-"))
os.environ.update(HOME=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_STATE_HOME=str(TMP / "state"),
                  DEMESNE_DATA_DIR=str(TMP / "demesne"), DEMESNE_ERRAND_NO_SYSTEMD="1", DEMESNE_ERRAND_QUIET="1",
                  DEMESNE_ERRAND_NO_SCREEN="1")
(TMP / "demesne").mkdir()
(TMP / "demesne" / "daemon.token").write_text("t0ken")
import errands  # noqa: E402

NOW = dt.datetime(2026, 12, 1, 17, 42)


class When(unittest.TestCase):
    def check(self, text, label, task, cal=None):
        when, got = errands.parse_when(text, NOW)
        self.assertIsNotNone(when, text)
        self.assertEqual(when["label"], label)
        self.assertEqual(got, task)
        if cal:
            self.assertEqual(when["on_calendar"], cal)

    def test_repeating(self):
        self.check("Every weekday at 7, sort my Downloads into folders", "Weekdays at 7:00",
                   "Sort my Downloads into folders", "Mon..Fri *-*-* 07:00:00")
        self.check("every weekday at 7pm tidy downloads", "Weekdays at 19:00", "Tidy downloads")
        self.check("every monday morning summarise my week", "Every Monday at 8:00", "Summarise my week",
                   "Mon *-*-* 08:00:00")
        self.check("every evening back up my notes", "Every day at 19:00", "Back up my notes")
        self.check("every weekend at 10 empty the trash", "Weekends at 10:00", "Empty the trash")
        self.check("every hour check the build", "Every hour", "Check the build", "hourly")

    def test_once(self):
        self.check("Tonight, summarise my reading list", "Tonight at 22:00", "Summarise my reading list",
                   "2026-12-01 22:00:00")
        self.check("tomorrow morning summarise mail", "Tomorrow at 8:00", "Summarise mail", "2026-12-02 08:00:00")
        self.check("at 6pm close all windows", "Today at 18:00", "Close all windows")
        self.check("at 9am open my calendar", "Tomorrow at 9:00", "Open my calendar")
        self.check("in 20 minutes check the oven timer", "Today at 18:02", "Check the oven timer")

    def test_path(self):
        when, task = errands.parse_when("when a file lands in Downloads, rename it sensibly", NOW)
        self.assertEqual(when, {"kind": "path", "path": "~/Downloads", "label": "When a file lands in Downloads"})
        self.assertEqual(task, "Rename it sensibly")

    def test_no_when(self):
        self.assertEqual(errands.parse_when("fix the bug in auth.py", NOW), (None, "fix the bug in auth.py"))
        self.assertIsNone(errands.preview("sort my downloads", NOW))


class Rules(unittest.TestCase):
    e = {"allow": ["edit", "apps"]}

    def test_groups(self):
        self.assertEqual(errands.decide(self.e, "read_file"), "allow")
        self.assertEqual(errands.decide(self.e, "edit_file"), "allow")
        self.assertEqual(errands.decide(self.e, "run_command"), "wait")
        self.assertEqual(errands.decide({"allow": ["commands"]}, "run_command"), "allow")
        self.assertEqual(errands.decide({"allow": ["edit", "apps", "commands", "delete"]}, "delete_path"), "wait")
        self.assertEqual(errands.decide(self.e, "mystery_tool"), "wait")

    def test_risky_clicks_wait(self):
        self.assertEqual(errands.decide(self.e, "click", {"target": "Bold"}), "allow")
        self.assertEqual(errands.decide(self.e, "click", {"target": "Send"}), "wait")
        self.assertEqual(errands.decide(self.e, "click", {"label": "Buy now"}), "wait")
        self.assertEqual(errands.decide(self.e, "press_keys", {"keys": "ctrl+Return", "label": "Send mail"}), "wait")


class ComputerRules(unittest.TestCase):
    e = {"allow": ["edit", "apps"]}

    @classmethod
    def setUpClass(cls):
        errands.COMPUTER_STATE.mkdir(parents=True, exist_ok=True)
        (errands.COMPUTER_STATE / "s1.json").write_text(json.dumps({"session": "s1", "things": [
            {"n": 3, "name": "Bold", "x": 100, "y": 300}, {"n": 4, "name": "Send", "x": 100, "y": 350}]}))

    def d(self, cmd):
        return errands.decide(self.e, "run_command", {"command": cmd})

    def test_reading_the_screen_never_asks(self):
        self.assertEqual(self.d("demesne-computer look --session s1"), "allow")
        self.assertEqual(errands.decide({"allow": []}, "run_command", {"command": "demesne-computer look"}), "allow")

    def test_using_apps(self):
        self.assertEqual(self.d("demesne-computer open Firefox --session s1"), "allow")
        self.assertEqual(self.d("demesne-computer type 'Hi Sam' --session s1"), "allow")
        self.assertEqual(self.d("demesne-computer click 3 --session s1"), "allow")
        self.assertEqual(errands.decide({"allow": ["edit"]}, "run_command",
                                        {"command": "demesne-computer click 3 --session s1"}), "wait")

    def test_risky_clicks_wait(self):
        self.assertEqual(self.d("demesne-computer click 4 --session s1"), "wait")
        self.assertEqual(self.d("demesne-computer click 105,352 --session s1"), "wait")  # a point on Send
        self.assertEqual(self.d("demesne-computer click 77 --session s1"), "wait")  # not in the last look

    def test_tonight_said_late_is_tomorrow_night(self):
        late = NOW.replace(hour=23, minute=14)
        when = errands.preview("tonight, tidy the desktop", late)["when"]
        self.assertEqual(when["label"], "Tomorrow night at 22:00")
        self.assertEqual(when["at"][:10], (late.date() + dt.timedelta(days=1)).isoformat())

    def test_the_engines_own_shape(self):
        # run_command carries "argv", and a permission's arguments arrive as JSON text.
        look = {"argv": ["demesne-computer", "look", "--session", "s1"]}
        self.assertEqual(errands.decide({"allow": []}, "run_command", look), "allow")
        self.assertEqual(errands.decide(self.e, "run_command", json.dumps(look)), "allow")
        self.assertEqual(errands.decide(self.e, "run_command",
                                        {"argv": ["demesne-computer", "type", "Hi Sam", "--session", "s1"]}), "allow")
        self.assertEqual(errands.decide(self.e, "run_command",
                                        {"argv": ["demesne-computer", "click", "4", "--session", "s1"]}), "wait")
        self.assertEqual(errands.decide(self.e, "run_command", {"argv": ["rm", "-rf", "x"]}), "wait")
        self.assertEqual(errands.decide(self.e, "run_command", "not json"), "wait")

    def test_chained_commands_are_commands(self):
        self.assertEqual(self.d("demesne-computer look && rm -rf ~"), "wait")
        self.assertEqual(self.d("demesne-computer type $(cat ~/.ssh/id_ed25519)"), "wait")


class Units(unittest.TestCase):
    def test_timer_and_path(self):
        e = errands.make(text="every weekday at 7, sort my Downloads", now=NOW)
        u = errands.units(e)
        timer = u[errands.unit_name(e["id"], "timer")]
        self.assertIn("OnCalendar=Mon..Fri *-*-* 07:00:00", timer)
        self.assertIn("Persistent=true", timer)
        self.assertIn(f"ExecStart=/usr/bin/demesne-errand run {e['id']}", u[errands.unit_name(e["id"], "service")])
        p = errands.make(text="when a file lands in Downloads, rename it", now=NOW)
        self.assertIn("PathChanged=%h/Downloads", errands.units(p)[errands.unit_name(p["id"], "path")])

    def test_save_load(self):
        e = errands.make(text="tonight, tidy the desktop", now=NOW)
        errands.save(e)
        self.assertEqual(errands.load(e["id"]), e)


# ---- a fake engine: one session, a scripted turn --------------------------------

class Fake:
    decisions = {}
    events = []
    cond = threading.Condition()

    @classmethod
    def push(cls, type_, **payload):
        with cls.cond:
            cls.events.append({"eventId": len(cls.events) + 1, "type": type_, "sessionId": "s1", "payload": payload,
                               "occurredAt": "2026-12-01T07:00:00Z"})
            cls.cond.notify_all()

    @classmethod
    def script(cls):
        cls.push("turn.created", content="x")
        cls.push("tool.call_requested", toolCallId="c1", name="move_path", arguments={"from": "a.pdf", "to": "Receipts/a.pdf"})
        cls.push("permission.requested", permissionId="p1", name="move_path", summary="move a.pdf",
                 arguments={"from": "a.pdf"})
        cls.wait_decision("p1")
        cls.push("permission.resolved", permissionId="p1")
        cls.push("tool.call_completed", toolCallId="c1")
        cls.push("tool.call_requested", toolCallId="c2", name="delete_path", arguments={"path": "old.dmg"})
        cls.push("permission.requested", permissionId="p2", name="delete_path", summary="delete old.dmg",
                 arguments={"path": "old.dmg"})
        cls.wait_decision("p2")
        cls.push("permission.resolved", permissionId="p2")
        cls.push("tool.call_denied" if cls.decisions["p2"] == "deny" else "tool.call_completed", toolCallId="c2")
        cls.push("message.delta", delta="Sorted 1 file. Left old.dmg for you.")
        cls.push("turn.completed")

    @classmethod
    def wait_decision(cls, pid):
        with cls.cond:
            cls.cond.wait_for(lambda: pid in cls.decisions, timeout=20)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/v1/status"):
            return self.reply({"ok": True})
        if self.path.startswith("/v1/events"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            sent = 0
            while True:
                with Fake.cond:
                    Fake.cond.wait_for(lambda: len(Fake.events) > sent, timeout=1)
                    batch = Fake.events[sent:]
                for ev in batch:
                    self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                    self.wfile.flush()
                    sent += 1
                if batch and batch[-1]["type"] == "turn.completed":
                    time.sleep(0.5)
                    return
        self.send_error(404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/v1/sessions":
            return self.reply({"session": {"id": "s1"}})
        if self.path.endswith("/turns"):
            Handler.prompt = body["content"]
            threading.Thread(target=Fake.script, daemon=True).start()
            return self.reply({"turn": {"id": "t1"}})
        if self.path.startswith("/v1/permissions/"):
            with Fake.cond:
                Fake.decisions[self.path.rsplit("/", 1)[1]] = body["decision"]
                Fake.cond.notify_all()
            return self.reply({})
        self.send_error(404)


class Run(unittest.TestCase):
    def test_unattended_run(self):
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        env = dict(os.environ, DEMESNE_SERVER=f"http://127.0.0.1:{srv.server_port}")
        cli = [sys.executable, str(AUTO / "demesne-errand")]
        out = subprocess.run(cli + ["add", "every weekday at 7, sort my Downloads", "--json"], env=env,
                             capture_output=True, text=True, check=True)
        e = json.loads(out.stdout)
        runner = subprocess.Popen(cli + ["run", e["id"]], env=env, stdout=subprocess.PIPE, text=True)
        # The move is allowed by the rules; the delete waits for us.
        for _ in range(100):
            rs = errands.runs(e["id"])
            if rs and rs[-1]["status"] == "waiting":
                break
            time.sleep(0.1)
        r = rs[-1]
        self.assertEqual(Fake.decisions.get("p1"), "allow_once")
        self.assertEqual(r["status"], "waiting")
        self.assertEqual(r["waiting"][0]["group"], "delete")
        self.assertNotIn("p2", Fake.decisions)
        report = json.loads(subprocess.run(cli + ["report", "--since", "2000-01-01", "--json"], env=env,
                                           capture_output=True, text=True, check=True).stdout)
        self.assertEqual(report["waiting"], 1)
        subprocess.run(cli + ["answer", r["id"], "deny"], env=env, check=True, capture_output=True)
        runner.wait(timeout=20)
        r = errands.runs(e["id"])[-1]
        self.assertEqual(Fake.decisions["p2"], "deny")
        self.assertEqual(r["status"], "done")
        self.assertEqual(r["allowed"], 1)
        self.assertEqual(len(r["changes"]), 1)
        self.assertIn("Left old.dmg", r["summary"])
        self.assertIn("Sort my Downloads", Handler.prompt)
        srv.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
