"""A small client for the Demesne engine (demesned on 127.0.0.1:7337).

The engine is the agent harness's own daemon: the same chats, models, tools
and permissions as the Demesne app. The shell (composer, cards, dock) only
talks to it over this HTTP API; it never runs a model or a tool itself.
"""
import http.client
import json
import os
import pathlib
import threading
import urllib.error
import urllib.request

HOME = pathlib.Path.home()
DATA = pathlib.Path(os.environ.get("DEMESNE_DATA_DIR", HOME / ".demesne"))
SERVER = os.environ.get("DEMESNE_SERVER", "http://127.0.0.1:7337")
CONFIG_FILE = pathlib.Path(os.environ.get("DEMESNE_CONFIG_FILE", DATA / "config.toml"))


class EngineError(Exception):
    def __init__(self, message, code=None, status=None):
        super().__init__(message)
        self.code = code
        self.status = status


def _token():
    try:
        return (DATA / "daemon.token").read_text().strip()
    except OSError:
        return ""


def request(path, body=None, method=None, timeout=15):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(SERVER + path, data=data, method=method or ("POST" if body is not None else "GET"))
    req.add_header("Authorization", f"Bearer {_token()}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("error", {})
        except (ValueError, OSError):
            err = {}
        raise EngineError(err.get("message") or f"engine said {e.code}", err.get("code"), e.code) from None
    except (urllib.error.URLError, OSError) as e:
        raise EngineError("The Demesne engine isn't running", "offline") from e


def status():
    return request("/v1/status", timeout=3)


def models():
    return request("/v1/models").get("models", [])


def set_model(model, reasoning=None):
    body = {"model": model}
    if reasoning:
        body["reasoning"] = reasoning
    return request("/v1/model", body)


def create_session(workspace, title=None):
    body = {"workspacePath": str(workspace), "trustWorkspace": True}
    if title:
        body["title"] = title[:200]
    return request("/v1/sessions", body)["session"]


def sessions():
    """Chats, newest first: id, title, workspace, updatedAt."""
    return request("/v1/sessions").get("sessions", [])


def session(session_id):
    return request(f"/v1/sessions/{session_id}")


def submit(session_id, text, mode):
    body = {"content": text, "permissionMode": "allow" if mode == "auto" else "ask"}
    if mode == "plan":
        body["planOnly"] = True
    return request(f"/v1/sessions/{session_id}/turns", body)["turn"]


def cancel(turn_id):
    return request(f"/v1/turns/{turn_id}/cancel", {})


def resolve_permission(permission_id, decision):
    return request(f"/v1/permissions/{permission_id}", {"decision": decision})


def undo(session_id):
    return request(f"/v1/sessions/{session_id}/undo", {})


def compact(session_id):
    return request(f"/v1/sessions/{session_id}/compact", {})


def agents(workspace):
    try:
        return request(f"/v1/agents?workspace={urllib.request.quote(str(workspace))}").get("agents", [])
    except EngineError:
        return []


def heartbeat_on():
    try:
        return bool(request("/v1/connectors", timeout=3).get("heartbeat"))
    except EngineError:
        return False


class EventStream(threading.Thread):
    """Follows one session's events (server-sent events) on a thread.

    on_event(event) is called on this thread; marshal to the UI yourself.
    Reconnects after the engine restarts, resuming from the last event seen.
    """

    def __init__(self, session_id, after, on_event, on_state=None):
        super().__init__(daemon=True)
        self.session_id = session_id
        self.after = after
        self.on_event = on_event
        self.on_state = on_state or (lambda online: None)
        self._stop = threading.Event()
        self._conn = None

    def stop(self):
        self._stop.set()
        try:
            if self._conn:
                self._conn.close()
        except OSError:
            pass

    def run(self):
        delay = 0.5
        host = SERVER.split("://", 1)[1].rstrip("/")
        while not self._stop.is_set():
            try:
                self._conn = http.client.HTTPConnection(host, timeout=None)
                self._conn.request("GET", f"/v1/events?session_id={self.session_id}&after={self.after}",
                                   headers={"Authorization": f"Bearer {_token()}", "Accept": "text/event-stream"})
                resp = self._conn.getresponse()
                if resp.status != 200:
                    raise OSError(f"events: {resp.status}")
                self.on_state(True)
                delay = 0.5
                data = []
                while not self._stop.is_set():
                    line = resp.readline()
                    if not line:
                        break
                    line = line.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("data:"):
                        data.append(line[5:].lstrip())
                    elif not line and data:
                        try:
                            event = json.loads("\n".join(data))
                        except ValueError:
                            event = None
                        data = []
                        if event:
                            self.after = max(self.after, int(event.get("eventId", 0)))
                            self.on_event(event)
            except (OSError, http.client.HTTPException, ValueError, AttributeError):
                # ValueError and AttributeError: stop() closed the connection
                # under a read, which is how a stream is meant to end.
                pass
            if self._stop.is_set():
                break
            self.on_state(False)
            self._stop.wait(delay)
            delay = min(delay * 2, 5)


# Adding a provider: the engine watches config.toml and reloads it.
def add_anthropic(api_key, model="claude-opus-5-5"):
    import tomllib
    try:
        current = tomllib.loads(CONFIG_FILE.read_text())
    except (OSError, ValueError):
        current = {}
    text = CONFIG_FILE.read_text() if CONFIG_FILE.exists() else ""
    if "anthropic" in current.get("additional_providers", {}):
        return
    text += (
        "\n[additional_providers.anthropic]\n"
        'id = "Anthropic"\n'
        'url = "https://api.anthropic.com/v1"\n'
        f"model = {json.dumps(model)}\n"
        f"api_key = {json.dumps(api_key)}\n"
        "context_window = 200000\n"
        "max_output_tokens = 16384\n"
    )
    CONFIG_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    CONFIG_FILE.write_text(text)
    CONFIG_FILE.chmod(0o600)
    try:
        request("/v1/daemon/reload", {})
    except EngineError:
        pass
