"""What the first boot changes on the machine, without any UI.

Runs as the cosmic-initial-setup user, whose polkit rule (shipped by
cosmic-initial-setup) lets it create accounts and set the language, keyboard,
time zone and Wi-Fi without a password, exactly as COSMIC Initial Setup does.

DEMESNE_HELLO_DRY=1 changes nothing (for screenshots and tests).
"""
import ctypes
import ctypes.util
import os
import pwd
import re
import subprocess

DRY = os.environ.get("DEMESNE_HELLO_DRY") == "1"

RESERVED = {"root", "admin", "daemon", "bin", "sys", "sync", "games", "man", "nobody", "demesne",
            "cosmic-initial-setup", "cosmic-greeter", "greetd", "gdm", "user", "guest", "test"}

LANGS = {
    "en": "English", "de": "Deutsch", "fr": "Français", "es": "Español", "it": "Italiano",
    "pt": "Português", "nl": "Nederlands", "sv": "Svenska", "da": "Dansk", "nb": "Norsk bokmål",
    "fi": "Suomi", "pl": "Polski", "cs": "Čeština", "hu": "Magyar", "ro": "Română",
    "tr": "Türkçe", "el": "Ελληνικά", "ru": "Русский", "uk": "Українська", "ar": "العربية",
    "he": "עברית", "hi": "हिन्दी", "ja": "日本語", "ko": "한국어", "zh": "中文", "id": "Bahasa Indonesia",
    "vi": "Tiếng Việt", "th": "ไทย", "sw": "Kiswahili", "sn": "chiShona", "zu": "isiZulu",
    "af": "Afrikaans", "ca": "Català", "eu": "Euskara", "gl": "Galego", "ga": "Gaeilge",
}
COUNTRIES = {
    "US": "US", "GB": "UK", "AU": "Australia", "CA": "Canada", "IE": "Ireland", "NZ": "New Zealand",
    "ZA": "South Africa", "ZW": "Zimbabwe", "IN": "India", "DE": "Germany", "AT": "Austria",
    "CH": "Switzerland", "FR": "France", "BE": "Belgium", "ES": "Spain", "MX": "Mexico",
    "AR": "Argentina", "BR": "Brazil", "PT": "Portugal", "IT": "Italy", "NL": "Netherlands",
    "CN": "China", "TW": "Taiwan", "HK": "Hong Kong", "JP": "Japan", "KR": "Korea",
    "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "FI": "Finland", "PL": "Poland",
    "RU": "Russia", "UA": "Ukraine", "TR": "Türkiye", "GR": "Greece", "IL": "Israel",
    "EG": "Egypt", "SA": "Saudi Arabia", "KE": "Kenya", "NG": "Nigeria", "SG": "Singapore",
}


def run(*cmd, timeout=20, stdin=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=stdin)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


# ---- names -----------------------------------------------------------------
def username_for(full_name):
    """'Mike Kamucheka' -> 'mike'. Lowercase ASCII, starts with a letter, free."""
    word = (full_name.strip().split() or ["user"])[0].lower()
    base = re.sub(r"[^a-z0-9_-]", "", word.encode("ascii", "ignore").decode())
    if not base or not base[0].isalpha():
        base = "user" + base
    base = base[:28]
    name, n = base, 1
    while not username_ok(name):
        n += 1
        name = f"{base}{n}"
    return name


def username_problem(name):
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", name or ""):
        return "Use lowercase letters, numbers, - or _, starting with a letter."
    if name in RESERVED:
        return f"“{name}” is kept for the system. Try another."
    try:
        pwd.getpwnam(name)
        return f"“{name}” is already taken. Try another."
    except KeyError:
        return None


def username_ok(name):
    return username_problem(name) is None


# ---- language, keyboard, time zone -----------------------------------------
def locale_name(code):
    """'en_US.UTF-8' -> 'English (US)'."""
    base = code.split(".")[0].split("@")[0]
    lang, _, country = base.partition("_")
    name = LANGS.get(lang, lang or code)
    return f"{name} ({COUNTRIES.get(country, country)})" if country else name


def current_locale():
    rc, out, _ = run("localectl", "status")
    m = re.search(r"LANG=(\S+)", out)
    return m.group(1) if m else (os.environ.get("LANG") or "en_US.UTF-8")


def locales():
    rc, out, _ = run("localectl", "list-locales")
    found = [l.strip() for l in out.splitlines() if l.strip() and not l.startswith("C.")]
    return found or ["en_US.UTF-8"]


def keymap_names():
    names = {}
    try:
        section = None
        for line in open("/usr/share/X11/xkb/rules/evdev.lst", encoding="utf-8"):
            if line.startswith("!"):
                section = line[1:].strip()
                continue
            if section == "layout" and line.strip():
                key, _, desc = line.strip().partition(" ")
                names[key] = desc.strip()
    except OSError:
        pass
    return names


def current_keymap():
    rc, out, _ = run("localectl", "status")
    m = re.search(r"X11 Layout:\s*(\S+)", out)
    return (m.group(1) if m else "us").split(",")[0]


def keymaps():
    names = keymap_names()
    rc, out, _ = run("localectl", "list-x11-keymap-layouts")
    keys = [l.strip() for l in out.splitlines() if l.strip()] or sorted(names) or ["us"]
    return [(k, names.get(k, k)) for k in keys]


def tz_name(tz):
    """'America/Los_Angeles' -> 'Los Angeles · America'."""
    if "/" not in tz:
        return tz
    region, _, city = tz.partition("/")
    return f"{city.split('/')[-1].replace('_', ' ')} · {region.replace('_', ' ')}"


def current_timezone():
    rc, out, _ = run("timedatectl", "show", "-p", "Timezone", "--value")
    return out.strip() or "UTC"


def timezones():
    rc, out, _ = run("timedatectl", "list-timezones")
    return [l.strip() for l in out.splitlines() if l.strip()] or ["UTC"]


# ---- network ----------------------------------------------------------------
def network_state():
    """(connected, has_wifi, name of the connection or '')."""
    rc, out, _ = run("nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device")
    connected, wifi, name = False, False, ""
    for line in out.splitlines():
        parts = line.split(":")
        if len(parts) < 3:
            continue
        kind, state, conn = parts[0], parts[1], ":".join(parts[2:])
        wifi |= kind == "wifi"
        if state == "connected" and kind in ("wifi", "ethernet"):
            connected = True
            name = name or ("Wired" if kind == "ethernet" else conn)
    return connected, wifi, name


def wifi_networks():
    rc, out, _ = run("nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "auto",
                     timeout=30)
    best = {}
    for line in out.splitlines():
        parts = re.split(r"(?<!\\):", line)
        if len(parts) < 3 or not parts[0]:
            continue
        ssid = parts[0].replace("\\:", ":")
        signal = int(parts[1] or 0)
        secure = parts[2] not in ("", "--")
        if ssid not in best or best[ssid][0] < signal:
            best[ssid] = (signal, secure)
    return sorted(((s, sig, sec) for s, (sig, sec) in best.items()), key=lambda x: -x[1])


def connect_wifi(ssid, password=None):
    if DRY:
        return None
    cmd = ["nmcli", "device", "wifi", "connect", ssid]
    if password:
        cmd += ["password", password]
    rc, out, err = run(*cmd, timeout=45)
    return None if rc == 0 else (err.strip().splitlines() or ["Couldn't connect."])[-1]


# ---- the account ---------------------------------------------------------------
def hash_password(password):
    """A crypt(3) hash for AccountsService (yescrypt, Fedora's default)."""
    lib = ctypes.util.find_library("crypt")
    if lib:
        try:
            c = ctypes.CDLL(lib)
            c.crypt_gensalt.restype = ctypes.c_char_p
            c.crypt_gensalt.argtypes = [ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_int]
            c.crypt.restype = ctypes.c_char_p
            c.crypt.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
            salt = c.crypt_gensalt(None, 0, None, 0)
            if salt:
                hashed = c.crypt(password.encode(), salt)
                if hashed and not hashed.startswith(b"*"):
                    return hashed.decode()
        except (OSError, AttributeError):
            pass
    rc, out, _ = run("openssl", "passwd", "-6", "-stdin", stdin=password + "\n")
    if rc == 0 and out.startswith("$6$"):
        return out.strip()
    raise RuntimeError("Couldn't hash the password (no libcrypt or openssl).")


def _bus():
    from gi.repository import Gio
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


def _call(bus, name, path, iface, method, args, reply=None):
    from gi.repository import Gio, GLib
    return bus.call_sync(name, path, iface, method, args,
                         GLib.VariantType(reply) if reply else None,
                         Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000, None)


def create_account(full_name, username, password):
    """Make the first account (an administrator), like COSMIC Initial Setup."""
    if DRY:
        return
    from gi.repository import GLib
    hashed = hash_password(password)
    bus = _bus()
    res = _call(bus, "org.freedesktop.Accounts", "/org/freedesktop/Accounts",
                "org.freedesktop.Accounts", "CreateUser",
                GLib.Variant("(ssi)", (username, full_name, 1)), "(o)")
    path = res.unpack()[0]
    user = "org.freedesktop.Accounts.User"
    _call(bus, "org.freedesktop.Accounts", path, user, "SetPassword", GLib.Variant("(ss)", (hashed, "")))
    try:
        _call(bus, "org.freedesktop.Accounts", path, user, "SetAccountType", GLib.Variant("(i)", (1,)))
    except GLib.Error:
        pass


def apply_region(locale, keymap, timezone, changed):
    """Set what changed; a failure here never undoes the account."""
    if DRY:
        return []
    from gi.repository import GLib
    bus, problems = _bus(), []
    if "locale" in changed:
        try:
            _call(bus, "org.freedesktop.locale1", "/org/freedesktop/locale1", "org.freedesktop.locale1",
                  "SetLocale", GLib.Variant("(asb)", ([f"LANG={locale}"], True)))
        except GLib.Error as e:
            problems.append(f"language: {e.message}")
    if "keymap" in changed:
        try:
            _call(bus, "org.freedesktop.locale1", "/org/freedesktop/locale1", "org.freedesktop.locale1",
                  "SetX11Keyboard", GLib.Variant("(ssssbb)", (keymap, "", "", "", True, True)))
        except GLib.Error as e:
            problems.append(f"keyboard: {e.message}")
    if "timezone" in changed:
        try:
            _call(bus, "org.freedesktop.timedate1", "/org/freedesktop/timedate1", "org.freedesktop.timedate1",
                  "SetTimezone", GLib.Variant("(sb)", (timezone, True)))
        except GLib.Error as e:
            problems.append(f"time zone: {e.message}")
    return problems


def finish_session():
    """Hand over to the normal sign-in screen.

    greetd only picks its config (first boot or sign-in) when it starts, so
    restart it: demesne-desktop's polkit rule lets this user restart
    cosmic-greeter.service and nothing else. If that is refused, log out of
    the setup session as COSMIC Initial Setup does.
    """
    if DRY:
        return
    rc, _, _ = run("systemctl", "--no-block", "restart", "cosmic-greeter.service")
    if rc != 0:
        subprocess.Popen(["loginctl", "terminate-user", "cosmic-initial-setup"])
