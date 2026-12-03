"""Demesne errands: work you hand the computer to do later, or again and again.

An errand is what you'd type into the composer with a "when" in it:
"every weekday at 7, sort my Downloads", "tonight, summarise my reading list",
"when a file lands in Downloads, rename it". This module is shared by the
composer (to spot the when and show the errand line) and by demesne-errand
(which stores errands, schedules them as systemd user timers and runs them
through the engine under the errand's rules).

Nothing here talks to a model: the timing is read with plain rules, so the
errand line appears as you type, and the same words always mean the same time.
"""
import datetime as dt
import json
import os
import pathlib
import re
import secrets
import tomllib

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "demesne" / "errands"
STATE = pathlib.Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "demesne" / "errands"
UNITS = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "systemd" / "user"
PAUSED = STATE / "paused"

# ---- when ------------------------------------------------------------------

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PARTS = {"morning": (8, 0), "afternoon": (14, 0), "evening": (19, 0), "night": (22, 0)}
TIME = r"(?:at\s+)?(?P<t>noon|midnight|\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?)"
FOLDERS = {"downloads": "Downloads", "documents": "Documents", "desktop": "Desktop",
           "pictures": "Pictures", "photos": "Pictures", "music": "Music", "videos": "Videos"}


def _clock(t, default=(9, 0), part=None):
    """'7', '7pm', '19:30', 'noon' -> (hour, minute)."""
    if not t:
        return PARTS.get(part, default)
    t = t.strip().lower().replace(".", "")
    if t == "noon":
        return (12, 0)
    if t == "midnight":
        return (0, 0)
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if not m:
        return default
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    elif ap == "am" and h == 12:
        h = 0
    elif not ap and part in ("afternoon", "evening", "night") and h < 12:
        h += 12
    if h > 23 or mi > 59:
        return default
    return (h, mi)


def _hm(h, m):
    return f"{h}:{m:02d}"


def _folder(words):
    w = words.strip().strip(".,").lower()
    w = re.sub(r"^(?:my|the)\s+", "", w)
    w = re.sub(r"\s+folder$", "", w)
    if w in FOLDERS:
        return "~/" + FOLDERS[w]
    if w.startswith("~/") or w.startswith("/"):
        return w
    return None


RULES = []


def rule(pattern):
    def wrap(fn):
        RULES.append((re.compile(pattern, re.I), fn))
        return fn
    return wrap


@rule(r"\b(?:every|each)\s+(?:weekday|work\s*day)s?(?:\s+(?P<part>morning|afternoon|evening|night))?(?:\s+" + TIME + r")?")
def _weekdays(m, now):
    h, mi = _clock(m.group("t"), (8, 0), m.group("part"))
    return {"kind": "calendar", "on_calendar": f"Mon..Fri *-*-* {h:02d}:{mi:02d}:00",
            "label": f"Weekdays at {_hm(h, mi)}"}


@rule(r"\b(?:on\s+)?weekdays(?:\s+(?P<part>morning|afternoon|evening|night))?(?:\s+" + TIME + r")?")
def _weekdays2(m, now):
    return _weekdays(m, now)


@rule(r"\b(?:every|each)\s+weekend(?:\s+(?P<part>morning|afternoon|evening|night))?(?:\s+" + TIME + r")?")
def _weekend(m, now):
    h, mi = _clock(m.group("t"), (10, 0), m.group("part"))
    return {"kind": "calendar", "on_calendar": f"Sat,Sun *-*-* {h:02d}:{mi:02d}:00",
            "label": f"Weekends at {_hm(h, mi)}"}


@rule(r"\b(?:every|each)\s+(?P<d>monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:\s+(?P<part>morning|afternoon|evening|night))?(?:\s+" + TIME + r")?")
def _weekly(m, now):
    d = DAYS.index(m.group("d").lower())
    h, mi = _clock(m.group("t"), (9, 0), m.group("part"))
    return {"kind": "calendar", "on_calendar": f"{DAY_SHORT[d]} *-*-* {h:02d}:{mi:02d}:00",
            "label": f"Every {DAYS[d].capitalize()} at {_hm(h, mi)}"}


@rule(r"\b(?:every|each)\s+(?P<part>morning|afternoon|evening|night)(?:\s+" + TIME + r")?")
def _daily_part(m, now):
    h, mi = _clock(m.group("t"), None, m.group("part"))
    return {"kind": "calendar", "on_calendar": f"*-*-* {h:02d}:{mi:02d}:00",
            "label": f"Every day at {_hm(h, mi)}"}


@rule(r"\b(?:every\s*day|daily|each\s+day)(?:\s+" + TIME + r")?")
def _daily(m, now):
    h, mi = _clock(m.group("t"), (9, 0))
    return {"kind": "calendar", "on_calendar": f"*-*-* {h:02d}:{mi:02d}:00",
            "label": f"Every day at {_hm(h, mi)}"}


@rule(r"\b(?:every\s+hour|hourly)\b")
def _hourly(m, now):
    return {"kind": "calendar", "on_calendar": "hourly", "label": "Every hour"}


@rule(r"\b(?:when(?:ever)?|each\s+time|every\s+time)\s+(?:a\s+|any\s+|new\s+|a\s+new\s+)?(?:file|download|something|anything)s?\s+(?:lands?|arrives?|appears?|shows?\s+up|is\s+(?:added|saved)|gets?\s+(?:added|saved))\s+(?:in|to|into)\s+(?P<f>(?:my\s+|the\s+)?[~/\w.\- ]+?)(?=[,.;]|\s+(?:then|and)\b|$)")
def _path(m, now):
    folder = _folder(m.group("f"))
    if not folder:
        return None
    return {"kind": "path", "path": folder, "label": f"When a file lands in {folder.rsplit('/', 1)[-1]}"}


def _once(day, h, mi, label):
    when = dt.datetime.combine(day, dt.time(h, mi))
    return {"kind": "once", "on_calendar": when.strftime("%Y-%m-%d %H:%M:00"), "at": when.isoformat(timespec="minutes"),
            "label": label}


@rule(r"\btonight(?:\s+" + TIME + r")?")
def _tonight(m, now):
    h, mi = _clock(m.group("t"), (22, 0), "night")
    if (h, mi) > (now.hour, now.minute):
        return _once(now.date(), h, mi, f"Tonight at {_hm(h, mi)}")
    # Said after that time has passed: it is tomorrow night, so say so.
    return _once(now.date() + dt.timedelta(days=1), h, mi, f"Tomorrow night at {_hm(h, mi)}")


@rule(r"\btomorrow(?:\s+(?P<part>morning|afternoon|evening|night))?(?:\s+" + TIME + r")?")
def _tomorrow(m, now):
    h, mi = _clock(m.group("t"), (9, 0), m.group("part"))
    return _once(now.date() + dt.timedelta(days=1), h, mi, f"Tomorrow at {_hm(h, mi)}")


@rule(r"\bin\s+(?P<n>\d+|an?|half\s+an)\s+(?P<u>minute|min|hour|hr)s?\b")
def _in(m, now):
    n = m.group("n").lower()
    mins = 30 if n.startswith("half") else (1 if n in ("a", "an") else int(n))
    if m.group("u").lower().startswith("h") and not n.startswith("half"):
        mins *= 60
    when = now + dt.timedelta(minutes=mins)
    return _once(when.date(), when.hour, when.minute, f"Today at {_hm(when.hour, when.minute)}"
                 if when.date() == now.date() else f"Tomorrow at {_hm(when.hour, when.minute)}")


@rule(r"\b(?:later\s+)?(?:today\s+)?at\s+(?P<t>noon|midnight|\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)|\d{1,2}:\d{2})")
def _at(m, now):
    h, mi = _clock(m.group("t"))
    day = now.date() if (h, mi) > (now.hour, now.minute) else now.date() + dt.timedelta(days=1)
    return _once(day, h, mi, ("Today" if day == now.date() else "Tomorrow") + f" at {_hm(h, mi)}")


def parse_when(text, now=None):
    """Find the "when" in what you typed.

    Returns (when, task) where task is the text with the timing taken out, or
    (None, text) when there's no when in it.
    """
    now = now or dt.datetime.now()
    best = None
    for pattern, fn in RULES:
        m = pattern.search(text)
        if not m:
            continue
        when = fn(m, now)
        if when and (best is None or m.start() < best[1].start()):
            best = (when, m)
    if not best:
        return None, text
    when, m = best
    task = (text[:m.start()] + " " + text[m.end():])
    task = re.sub(r"\s+", " ", task).strip(" ,.;:-")
    task = re.sub(r"^(?:,|then|and)\s+", "", task, flags=re.I)
    if task:
        task = task[0].upper() + task[1:]
    return when, task


# ---- rules: what an errand may do on its own ---------------------------------

# Every engine tool falls in one group. "read" never asks; "edit" and "commands"
# are allowed or wait per errand; "delete", "send" and "install" always wait
# (Settings, Trust can't turn those off for unattended work).
GROUPS = {
    "read": {"read_file", "read_files", "list_files", "search_files", "git_status", "git_diff", "git_history",
             "command_logs", "wait_for", "screenshot", "read_screen"},
    "edit": {"edit_file", "write_file", "move_path"},
    "commands": {"run_command", "command_stop"},
    "apps": {"open_app", "click", "type_text", "press_keys", "scroll", "focus_window"},
    "delete": {"delete_path"},
}
ALWAYS_WAIT = ("delete", "send", "install", "pay")
LABELS = {"edit": "Edit and move files", "commands": "Run commands", "apps": "Use your apps",
          "delete": "Delete anything", "send": "Send anything", "install": "Install software", "pay": "Spend money"}
DEFAULT_ALLOW = ["edit", "apps"]


COMPUTER_READ = {"look", "status", "screenshot", "start", "stop", "--help", "-h", "takeover", "handback"}
COMPUTER_STATE = pathlib.Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "demesne" / "computer"


def computer_command(arguments):
    """('click', ['4', '--session', 'x']) for a `demesne-computer ...` command, else None."""
    import shlex
    if isinstance(arguments, str):          # the engine sends a tool's arguments as JSON text
        try:
            arguments = json.loads(arguments)
        except ValueError:
            return None
    if not isinstance(arguments, dict):
        return None
    # run_command carries the command as "argv" (a list); older shapes used a string.
    cmd = arguments.get("argv") or arguments.get("command") or arguments.get("cmd") or ""
    if isinstance(cmd, list):
        words = [str(w) for w in cmd]
        cmd = " ".join(words)
    else:
        try:
            words = shlex.split(cmd)
        except ValueError:
            return None
    if not words or pathlib.Path(words[0]).name != "demesne-computer" or len(words) < 2:
        return None
    # One command only: anything chained after it is a different command.
    if any(w in ("&&", "||", ";", "|", "&") for w in words) or any(c in cmd for c in "`$<>\n"):
        return None
    return words[1], words[2:]


def do_clicks(rest):
    """The click targets in `demesne-computer do "click 4; type hi; click 9"`
    (each as click_label's argument list), or None if the steps can't be read."""
    import shlex
    session = []
    if "--session" in rest:
        i = rest.index("--session")
        session = ["--session", rest[i + 1]] if i + 1 < len(rest) else []
    steps = [w for w in rest if not w.startswith("--") and w not in session]
    if not steps:
        return None
    try:
        lex = shlex.shlex(steps[0], posix=True, punctuation_chars=";")
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        return None
    out, cur = [], []
    for tok in toks + [";"]:
        if tok == ";":
            if cur and cur[0] == "click":
                out.append([w for w in cur[1:] if not w.startswith("--")][:1] + session)
            cur = []
        else:
            cur.append(tok)
    return out


def click_label(rest):
    """What `demesne-computer click N` would hit, from that session's last look."""
    session = None
    if "--session" in rest:
        i = rest.index("--session")
        session = rest[i + 1] if i + 1 < len(rest) else None
    target = next((w for w in rest if not w.startswith("-") and w != session), "")
    files = [COMPUTER_STATE / f"{session}.json"] if session else \
        sorted(COMPUTER_STATE.glob("*.json"), key=lambda p: p.stat().st_mtime)[-1:] if COMPUTER_STATE.exists() else []
    for f in files:
        try:
            things = json.loads(f.read_text()).get("things", [])
        except (OSError, ValueError):
            continue
        m = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", target)
        for t in things:
            if str(t.get("n")) == target:
                return t.get("name", "")
        if m:  # a click by point counts as the named thing it lands on (within 40 px)
            x, y = int(m.group(1)), int(m.group(2))
            near = [t for t in things if abs(t.get("x", -999) - x) < 40 and abs(t.get("y", -999) - y) < 40]
            return " ".join(t.get("name", "") for t in near)
    return "unknown target" if not re.fullmatch(r"\d+\s*,\s*\d+", target) else ""


def group_of(tool_name, arguments=None):
    if tool_name == "run_command":
        cc = computer_command(arguments)
        if cc:
            sub, rest = cc
            if sub in COMPUTER_READ:
                return "read"
            clicks = [rest] if sub == "click" else do_clicks(rest) if sub == "do" else []
            if clicks is None:
                return "other"  # a `do` we can't read: wait
            for c in clicks:
                label = click_label(c)
                if label == "unknown target":
                    return "other"  # can't tell what it would hit: wait
                risky = risky_action({"target": label})
                if risky:
                    return risky
            if sub == "do":
                # Typed text and keys count too: `do "type Send; keys Return"`.
                risky = risky_action({"text": " ".join(rest)})
                if risky:
                    return risky
            return "apps"
    for g, names in GROUPS.items():
        if tool_name in names:
            # A click on a button that sends, pays, deletes or installs waits.
            if g == "apps" and arguments:
                risky = risky_action(arguments)
                if risky:
                    return risky
            return g
    return "other"


RISKY = {"send": r"\b(send|submit|post|publish|reply all|share)\b",
         "pay": r"\b(pay|buy|purchase|checkout|check out|order|subscribe|donate)\b",
         "delete": r"\b(delete|remove|erase|empty trash|discard)\b",
         "install": r"\b(install|update now|upgrade)\b"}


def risky_action(arguments):
    target = " ".join(str(arguments.get(k, "")) for k in ("target", "label", "name", "text", "keys"))
    for g, pat in RISKY.items():
        if re.search(pat, target, re.I):
            return g
    return None


def decide(errand, tool_name, arguments=None):
    """'allow' or 'wait' for one permission request in an unattended run."""
    g = group_of(tool_name, arguments)
    if g == "read":
        return "allow"
    if g in ALWAYS_WAIT or g == "other":
        return "wait"
    return "allow" if g in errand.get("allow", DEFAULT_ALLOW) else "wait"


APPS = {"mail": "Mail", "email": "Mail", "inbox": "Mail", "reply": "Mail", "replies": "Mail",
        "download": "Files", "folder": "Files", "file": "Files", "photo": "Files",
        "note": "Notes", "notes": "Notes", "summar": "Notes",
        "browser": "Firefox", "tab": "Firefox", "web": "Firefox", "website": "Firefox", "page": "Firefox",
        "calendar": "Calendar", "meeting": "Calendar", "terminal": "Terminal", "command": "Terminal",
        "spreadsheet": "Spreadsheet", "document": "Writer", "doc": "Writer"}


def guess_apps(task):
    found = []
    for word, app in APPS.items():
        if re.search(r"\b" + word, task, re.I) and app not in found:
            found.append(app)
    return found[:4]


def preview(text, now=None):
    """What the composer shows under your words, or None if there's no when."""
    when, task = parse_when(text, now)
    if not when or not task:
        return None
    allow = list(DEFAULT_ALLOW)
    waits = ["send", "delete"]
    if re.search(r"\b(run|build|test|compile|script|command)\b", task, re.I):
        waits.append("commands")
    if re.search(r"\b(install|update)\b", task, re.I):
        waits.append("install")
    return {"when": when, "task": task, "apps": guess_apps(task), "allow": allow, "waits": waits,
            "allow_labels": [LABELS[a] for a in allow], "wait_labels": [LABELS[w] for w in waits]}


# ---- storage ------------------------------------------------------------------

def _toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v))


def _toml(d, table=None):
    out = [f"[{table}]"] if table else []
    for k, v in d.items():
        if not isinstance(v, dict):
            out.append(f"{k} = {_toml_value(v)}")
    for k, v in d.items():
        if isinstance(v, dict):
            out.append("")
            out.append(_toml(v, f"{table}.{k}" if table else k))
    return "\n".join(out)


def new_id(task):
    slug = re.sub(r"[^a-z0-9]+", "-", task.lower()).strip("-")[:24].strip("-") or "errand"
    return f"{slug}-{secrets.token_hex(2)}"


def save(errand):
    CONFIG.mkdir(parents=True, exist_ok=True)
    path = CONFIG / f"{errand['id']}.toml"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(_toml(errand) + "\n")
    tmp.replace(path)
    return path


def load(errand_id):
    path = CONFIG / f"{errand_id}.toml"
    try:
        return tomllib.loads(path.read_text())
    except (OSError, ValueError):
        return None


def all_errands():
    out = []
    for p in sorted(CONFIG.glob("*.toml")):
        try:
            out.append(tomllib.loads(p.read_text()))
        except (OSError, ValueError):
            continue
    return out


def make(text=None, task=None, when=None, workspace=None, allow=None, model=None, now=None):
    if text is not None:
        p = preview(text, now)
        if not p:
            raise ValueError("No when in that: say when it should run, like \"every weekday at 7\" or \"tonight\".")
        task, when, allow = p["task"], p["when"], allow or p["allow"]
    errand = {"id": new_id(task), "name": task if len(task) <= 40 else task[:39].rstrip() + "…", "task": task,
              "workspace": str(workspace or HOME), "allow": allow or list(DEFAULT_ALLOW),
              "created": dt.datetime.now().isoformat(timespec="seconds"), "enabled": True, "when": when}
    if model:
        errand["model"] = model
    return errand


# ---- runs ---------------------------------------------------------------------

def runs_dir(errand_id):
    return STATE / "runs" / errand_id


def save_run(run):
    d = runs_dir(run["errand"])
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{run['id']}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(run, indent=1))
    tmp.replace(path)


def runs(errand_id=None, since=None):
    base = STATE / "runs"
    dirs = [base / errand_id] if errand_id else (sorted(base.iterdir()) if base.exists() else [])
    out = []
    for d in dirs:
        for p in d.glob("*.json"):
            try:
                r = json.loads(p.read_text())
            except (OSError, ValueError):
                continue
            if since and r.get("started", "") < since:
                continue
            out.append(r)
    out.sort(key=lambda r: r.get("started", ""))
    return out


def is_paused():
    return PAUSED.exists()


# ---- systemd units --------------------------------------------------------------

def unit_name(errand_id, kind):
    return f"demesne-errand-{errand_id}.{kind}"


def units(errand):
    """The user units that start an errand: {filename: text}."""
    eid, when = errand["id"], errand["when"]
    service = (
        "[Unit]\n"
        f"Description=Demesne errand: {errand['name']}\n"
        "Wants=demesne-engine.service\nAfter=demesne-engine.service\n\n"
        "[Service]\nType=exec\n"
        f"ExecStart=/usr/bin/demesne-errand run {eid}\n"
        # The run itself waits for you when it needs to, so it can be long.
        "TimeoutStartSec=infinity\n"
    )
    out = {unit_name(eid, "service"): service}
    if when["kind"] == "path":
        folder = when["path"].replace("~", "%h", 1)
        out[unit_name(eid, "path")] = (
            "[Unit]\n"
            f"Description=Demesne errand: {errand['name']} (watching {when['path']})\n\n"
            f"[Path]\nPathChanged={folder}\nTriggerLimitIntervalSec=60\nTriggerLimitBurst=5\n\n"
            "[Install]\nWantedBy=default.target\n"
        )
    else:
        out[unit_name(eid, "timer")] = (
            "[Unit]\n"
            f"Description=Demesne errand: {errand['name']} ({when['label']})\n\n"
            f"[Timer]\nOnCalendar={when['on_calendar']}\n"
            # If the computer was asleep, run it when it wakes.
            "Persistent=true\nAccuracySec=30s\n\n"
            "[Install]\nWantedBy=timers.target\n"
        )
    return out


def trigger_unit(errand):
    return unit_name(errand["id"], "path" if errand["when"]["kind"] == "path" else "timer")
