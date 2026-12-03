#!/usr/bin/python3
"""`demesne agent ps` lists Demesne's own running turns, and `agent stop` cancels one.

A stand-in engine answers /v1/status and takes the cancel.

    python3 tests/ledger/test_engine_running.py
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
KEEP = REPO / "packaging" / "demesne-cli" / "demesne-keep"


class Engine(http.server.BaseHTTPRequestHandler):
    cancelled = []
    stopped = []     # commands

    def log_message(self, *a):
        pass

    def reply(self, body, code=200):
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/v1/status" and self.headers.get("Authorization") == "Bearer secret":
            return self.reply({"model": "m", "active": [
                {"id": "s1", "title": "Tidy my Downloads", "workspace": "/home/u/Downloads", "turnId": "t1",
                 "turnStatus": "running", "createdAt": "2026-12-02T10:00:00.000Z", "updatedAt": "x"},
                {"id": "s2", "title": "New session", "workspace": None, "turnId": "t2",
                 "turnStatus": "queued", "createdAt": "2026-12-02T10:01:00.000Z", "updatedAt": "x"}]})
        if self.path == "/v1/sessions/s1/commands":
            return self.reply({"commands": [{"id": "c1", "status": "running"}, {"id": "c0", "status": "exited"}]})
        self.reply({}, 404)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path.startswith("/v1/sessions/") and self.path.endswith("/stop"):
            Engine.stopped.append(self.path.split("/")[5])
            return self.reply({"stopping": True}, 202)
        if self.path.startswith("/v1/turns/") and self.path.endswith("/cancel"):
            Engine.cancelled.append(self.path.split("/")[3])
            return self.reply({})
        self.reply({}, 404)


class Running(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(cls.tmp.name)
        (t / "data").mkdir()
        (t / "data" / "daemon.token").write_text("secret\n")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Engine)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.env = dict(os.environ, DEMESNE_SERVER=f"http://127.0.0.1:{cls.server.server_port}",
                       DEMESNE_DATA_DIR=str(t / "data"), XDG_STATE_HOME=str(t / "state"),
                       XDG_CONFIG_HOME=str(t / "config"))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.tmp.cleanup()

    def keep(self, *args, env=None):
        return subprocess.run([sys.executable, str(KEEP), *args], capture_output=True, text=True,
                              env=env or self.env)

    def test_running_turns_are_listed(self):
        rows = json.loads(self.keep("agent", "ps", "--json").stdout)
        self.assertEqual([r["session"] for r in rows], ["engine.s1.t1", "engine.s2.t2"])
        self.assertEqual((rows[0]["agent"], rows[0]["project"], rows[0]["title"], rows[0]["engine"]),
                         ("demesne", "/home/u/Downloads", "Tidy my Downloads", True))
        self.assertEqual(rows[0]["started"], 1796205600)
        self.assertEqual((rows[1]["project"], rows[1]["title"]), ("", ""))

    def test_tsv_for_files(self):
        first = self.keep("agent", "ps", "--tsv").stdout.splitlines()[0]
        self.assertEqual(first, "engine.s1.t1\tdemesne\t1796205600\t/home/u/Downloads")

    def test_stop_cancels_the_turn(self):
        p = self.keep("agent", "stop", "engine.s1.t1")
        self.assertEqual((p.returncode, Engine.cancelled), (0, ["t1"]))
        self.assertEqual(Engine.stopped, ["c1"])     # the command it had started is stopped with it

    def test_pause_is_refused_in_words(self):
        p = self.keep("agent", "pause", "engine.s1.t1")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("stopped, not paused", p.stderr)

    def test_engine_off_lists_nothing(self):
        p = self.keep("agent", "ps", "--json", env=dict(self.env, DEMESNE_SERVER="http://127.0.0.1:9"))
        self.assertEqual((p.returncode, json.loads(p.stdout)), (0, []))


if __name__ == "__main__":
    unittest.main()
