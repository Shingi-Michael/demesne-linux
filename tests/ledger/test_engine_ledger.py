#!/usr/bin/python3
"""The Ledger reads Demesne's own work from the engine.

A small stand-in engine (two chats, three turns) answers on a local port;
`demesne-ledger` is run against it as the apps run it. Checks the list, the
lines Files reads (--tsv), Undo of a turn and of one file, and the diff the
Text Editor marks lines from.

    python3 tests/ledger/test_engine_ledger.py
"""
import http.server
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
LEDGER = REPO / "packaging" / "demesne-cli" / "demesne-ledger"


class Engine(http.server.BaseHTTPRequestHandler):
    root = ""
    undone = []          # bodies POSTed to /undo
    reverted = set()     # (turn, path)
    calls = []

    CHANGES = {
        "t1": [("notes/list.txt", "M", ["- milk", "+ oat milk", "+ bread"]), ("new.txt", "A", ["+ hello"])],
        "t2": [],
        "t3": [("report.md", "M", ["+ line"])],
        "t4": [("half.txt", "A", ["+ started"])],
        "t5": [("broken.txt", "M", ["+ x"])],
        "t6": [],
    }

    @classmethod
    def sessions(cls):
        def turn(tid, sid, text, status="completed", done="2026-12-02T10:00:40.000Z", **more):
            return {"id": tid, "sessionId": sid, "content": text, "responseText": "", "status": status,
                    "permissionMode": "ask", "thinkingEnabled": None,
                    **{"createdAt": "2026-12-02T10:00:00.000Z", "completedAt": done, **more}}
        return [
            {"id": "s1", "title": "Shopping", "workspace": {"id": "w1", "root": cls.root}, "turns": [
                turn("t1", "s1", "add oat milk and bread\nto my list"),
                turn("t2", "s1", "what's on the list?"),
                turn("tc", "s1", "", kind="compaction"),
                turn("tr", "s1", "still going", status="running", done=None)]},
            {"id": "s2", "title": "No folder", "workspace": None, "turns": [turn("t9", "s2", "hi")]},
            {"id": "s3", "title": "Report", "workspace": {"id": "w1", "root": cls.root}, "turns": [
                turn("t3", "s3", "add a line to the report")]},
            {"id": "s4", "title": "Stopped", "workspace": {"id": "w1", "root": cls.root}, "turns": [
                turn("t4", "s4", "write a long file", status="cancelled", done=None,
                     createdAt="2026-12-02T09:00:00.000Z"),
                turn("t5", "s4", "fix it", status="failed", done="2026-12-02T09:10:30.000Z",
                     createdAt="2026-12-02T09:10:00.000Z"),
                turn("t6", "s4", "never mind", status="cancelled", done=None,
                     createdAt="2026-12-02T09:20:00.000Z")]},
        ]

    def log_message(self, *a):
        pass

    def reply(self, body, code=200):
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        Engine.calls.append(self.path)
        if self.headers.get("Authorization") != "Bearer secret":
            return self.reply({"error": {"code": "unauthorized", "message": "no"}}, 401)
        path, _, query = self.path.partition("?")
        parts = path.strip("/").split("/")
        if path == "/v1/sessions":
            return self.reply({"sessions": self.sessions()})
        if len(parts) == 3 and parts[1] == "sessions":
            for s in self.sessions():
                if s["id"] == parts[2]:
                    return self.reply({"session": s, "lastEventId": 7})   # as the engine answers
        if len(parts) == 4 and parts[3] == "changes":
            turn = query.split("=", 1)[1]
            return self.reply({"turnId": turn, "changes": [
                {"path": p, "operation": op, "reverted": (turn, p) in Engine.reverted, "diff": d}
                for p, op, d in self.CHANGES.get(turn, [])]})
        self.reply({"error": {"code": "not_found", "message": "Route not found"}}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path.endswith("/undo"):
            if body.get("turnId") == "t3":
                return self.reply({"error": {"code": "conflict",
                                             "message": "Workspace changed at report.md; undo refused"}}, 409)
            Engine.undone.append(body)
            for p, _op, _d in self.CHANGES[body["turnId"]]:
                if "paths" not in body or p in body["paths"]:
                    Engine.reverted.add((body["turnId"], p))
            return self.reply({})
        self.reply({"error": {"code": "not_found", "message": "Route not found"}}, 404)


class LedgerFromEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(cls.tmp.name)
        cls.work = t / "home" / "Documents"
        (cls.work / "notes").mkdir(parents=True)
        (cls.work / "notes" / "list.txt").write_text("eggs\noat milk\nbread\ntea\n")
        (t / "data").mkdir()
        (t / "data" / "daemon.token").write_text("secret\n")
        Engine.root = str(cls.work)
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Engine)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.env = dict(os.environ, DEMESNE_SERVER=f"http://127.0.0.1:{cls.server.server_port}",
                       DEMESNE_DATA_DIR=str(t / "data"), XDG_CACHE_HOME=str(t / "cache"),
                       PATH=str(t / "nojournal") + ":/usr/bin:/bin")
        # No journal in the test: journalctl answers nothing.
        (t / "nojournal").mkdir()
        (t / "nojournal" / "journalctl").write_text("#!/bin/sh\nexit 0\n")
        (t / "nojournal" / "journalctl").chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.tmp.cleanup()

    def setUp(self):
        Engine.undone, Engine.reverted, Engine.calls = [], set(), []
        cache = pathlib.Path(self.env["XDG_CACHE_HOME"]) / "demesne" / "ledger-engine.json"
        cache.unlink(missing_ok=True)

    def ledger(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(LEDGER), *args], capture_output=True, text=True, env=self.env)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
        return p

    def test_turns_that_changed_files_are_entries(self):
        rows = json.loads(self.ledger("--json").stdout)
        self.assertEqual([r["session"] for r in rows],
                         ["engine.s1.t1", "engine.s3.t3", "engine.s4.t5", "engine.s4.t4"])
        r = rows[0]
        self.assertEqual(r["agent"], "demesne")
        self.assertEqual(r["title"], "add oat milk and bread to my list")
        self.assertEqual(r["project"], str(self.work))
        self.assertEqual(r["files"], [str(self.work / "notes/list.txt"), str(self.work / "new.txt")])
        self.assertEqual(r["end"] - r["start"], 40)

    def test_stopped_and_failed_turns_that_changed_files_are_entries(self):
        rows = {r["session"]: r for r in json.loads(self.ledger("--json").stdout)}
        stopped, failed = rows["engine.s4.t4"], rows["engine.s4.t5"]
        self.assertEqual((stopped["status"], stopped["exit"], stopped["files"]),
                         ("stopped", "1", [str(self.work / "half.txt")]))
        self.assertEqual(stopped["end"], stopped["start"])      # no end time from the engine
        self.assertEqual((failed["status"], failed["end"] - failed["start"]), ("failed", 30))
        self.assertNotIn("engine.s4.t6", rows)                  # stopped before it changed anything
        self.assertEqual(rows["engine.s1.t1"]["status"], "done")
        self.assertIn("(stopped)", self.ledger().stdout)
        # The engine can put back only finished work: no Undo is offered, and asking says why.
        self.assertIs(stopped["undoable"], False)
        self.assertIs(failed["undoable"], False)
        self.assertIs(rows["engine.s1.t1"]["undoable"], True)
        p = self.ledger("--engine-undo", "engine.s4.t4", ok=False)
        self.assertEqual(p.returncode, 1)
        self.assertIn("stopped before it finished", p.stderr)
        self.assertEqual(Engine.undone, [])

    def test_title_is_what_was_asked(self):
        sys.path.insert(0, str(REPO / "tests" / "ledger"))
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("demesne_ledger", str(LEDGER))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("demesne_ledger", loader))
        loader.exec_module(mod)
        self.assertEqual(mod.asked("This is an errand: someone set it up to run on its own.\n\n"
                                   "Errand: Sort my Downloads\nIt runs: every weekday at 7.\n\nDo it."),
                         "Errand: Sort my Downloads")
        self.assertEqual(mod.asked("Tidy this folder.\n\n<using-apps>\nYou can use apps\n</using-apps>"
                                   "\n\n<target>\nFiles window\n</target>"), "Tidy this folder.")
        long = mod.asked("word " * 60)
        self.assertTrue(long.endswith("word…") and len(long) <= 101)

    def test_agent_filter(self):
        self.assertEqual(len(json.loads(self.ledger("--json", "--agent", "demesne").stdout)), 4)
        self.assertEqual(json.loads(self.ledger("--json", "--agent", "claude").stdout), [])

    def test_since(self):
        self.assertEqual(json.loads(self.ledger("--json", "--since", "2026-12-02 12:00:00 UTC").stdout), [])
        self.assertEqual(len(json.loads(self.ledger("--json", "--since", "2026-12-01").stdout)), 4)

    def test_tsv_for_files(self):
        lines = self.ledger("--tsv").stdout.splitlines()
        self.assertEqual(len(lines), 5)
        end, agent, session, path = lines[0].split("\t")
        self.assertEqual((agent, session, path), ("demesne", "engine.s1.t1", str(self.work / "notes/list.txt")))
        self.assertTrue(end.isdigit())

    def test_asked_again_within_a_moment_is_one_engine_call(self):
        self.ledger("--tsv")
        first = len(Engine.calls)
        self.ledger("--tsv")
        self.assertEqual(len(Engine.calls), first)

    def test_undo_a_turn(self):
        self.ledger("--json")
        self.ledger("--engine-undo", "engine.s1.t1")
        self.assertEqual(Engine.undone, [{"turnId": "t1"}])
        rows = json.loads(self.ledger("--json").stdout)       # the cache was dropped
        r = next(r for r in rows if r["session"] == "engine.s1.t1")
        self.assertEqual(r["files"], [])
        self.assertEqual(len(r["undone"]), 2)

    def test_undo_one_file(self):
        self.ledger("--engine-undo", "engine.s1.t1", str(self.work / "new.txt"))
        self.assertEqual(Engine.undone, [{"turnId": "t1", "paths": ["new.txt"]}])
        r = json.loads(self.ledger("--json").stdout)[0]
        self.assertEqual(r["files"], [str(self.work / "notes/list.txt")])

    def test_refused_undo_says_why(self):
        p = self.ledger("--engine-undo", "engine.s3.t3", ok=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("undo refused", p.stderr)

    def test_diff_for_the_text_editor(self):
        out = self.ledger("--engine-diff", "engine.s1.t1", str(self.work / "notes/list.txt")).stdout
        self.assertIn("@@ -2,1 +2,2 @@", out)
        self.assertIn("\n-milk\n+oat milk\n+bread\n", out)

    def test_one_entry(self):
        out = self.ledger("--session", "engine.s1.t1").stdout
        self.assertIn("Asked: add oat milk and bread to my list", out)
        self.assertIn("demesne undo engine.s1.t1", out)

    def test_engine_off_is_just_an_empty_ledger(self):
        env = dict(self.env, DEMESNE_SERVER="http://127.0.0.1:9")
        p = subprocess.run([sys.executable, str(LEDGER), "--json"], capture_output=True, text=True, env=env)
        self.assertEqual((p.returncode, json.loads(p.stdout)), (0, []))


if __name__ == "__main__":
    unittest.main()
