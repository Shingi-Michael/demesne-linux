#!/usr/bin/env python3
"""Preview mock-ups of Demesne's desktop surfaces (top bar and app library,
notifications, Settings, Files, terminal), drawn from the real theme values,
wallpaper and icon files, rendered to PNG with Playwright:

    python3 tools/surface-previews/gen.py OUTDIR
    node tools/surface-previews/shoot.js OUTDIR

These are mock-ups of what COSMIC draws with Demesne's settings, not
screenshots; the boot splash previews are real Plymouth renders.
"""
import base64, pathlib, sys

REPO = pathlib.Path(__file__).resolve().parents[2]
ICONS = REPO / "packaging/demesne-themes/icons/Demesne/scalable"
WALL = REPO / "branding/wallpapers/demesne-dark.png"
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/previews")

INK, SURF, RAISED, RULE = "#08090D", "#0E1016", "#181B23", "#1F2330"
PAPER, STRONG, SEC, MUTED = "#DCDEE2", "#E8EBF4", "#B3B7BD", "#80858C"
BLUE, BRIGHT, AMBER, GREEN, RED = "#8FB0FB", "#A9C4FF", "#E7B96A", "#71C994", "#EF8B8B"
HAIR = "rgba(255,255,255,0.09)"


def icon(sub, name, size):
    data = base64.b64encode((ICONS / sub / f"{name}.svg").read_bytes()).decode()
    return f'<img src="data:image/svg+xml;base64,{data}" width="{size}" height="{size}" alt="">'


def sym(d, size=16, color=SEC, sw=1.7):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"><path d="{d}"/></svg>')


S = dict(
    wifi="M2 9a16 16 0 0 1 20 0M5 12.5a11 11 0 0 1 14 0M8.5 16a6 6 0 0 1 7 0M12 19.5h.01",
    vol="M4 9h4l5-4v14l-5-4H4zM17 9a4 4 0 0 1 0 6M19.5 6.5a8 8 0 0 1 0 11",
    bt="M7 7l10 10-5 4V3l5 4L7 17",
    bell="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0",
    power="M12 3v8M7 6a8 8 0 1 0 10 0",
    search="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-3.5-3.5",
    close="M6 6l12 12M18 6 6 18", min="M6 12h12", max="M6 6h12v12H6z",
    back="M15 5l-7 7 7 7", fwd="M9 5l7 7-7 7",
    grid="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", list="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01",
    wall="M4 5h16v14H4zM4 16l4.5-4.5 3.5 3.5 3-3 5 5", palette="M12 3a9 9 0 1 0 0 18c1 0 1.5-.8 1.5-1.5 0-1.5 1-2 2-2h2A3.5 3.5 0 0 0 21 14 9 9 0 0 0 12 3zM7.5 11h.01M10 7.5h.01M14.5 7.5h.01",
    dock="M3 17h18v3H3zM6 13h3v3H6zM11 13h3v3h-3z", panel="M3 4h18v3H3z", ws="M3 7h12v10H3zM9 4h12v10",
    disp="M4 5h16v11H4zM9 20h6M12 16v4", net="M2 9a16 16 0 0 1 20 0M5 12.5a11 11 0 0 1 14 0M8.5 16a6 6 0 0 1 7 0",
    sound=None, kbd="M3 7h18v10H3zM7 11h.01M11 11h.01M15 11h.01M7 14h10", user="M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM5 20a7 7 0 0 1 14 0",
    shield="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6z", info="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 11v6M12 7.5h.01",
    battery="M3 7h15v10H3zM21 10v4", check="M5 12l5 5 9-10", chev="M9 6l6 6-6 6", tab="M12 5v14M5 12h14",
)
S["sound"] = S["vol"]

CONST = "".join(f'<circle cx="{x}" cy="{y}" r="1.7" fill="{BRIGHT if (x, y) == (12, 12) else PAPER}"/>'
                for x in (5, 12, 19) for y in (5, 12, 19))
CONST_SVG = f'<svg width="18" height="18" viewBox="0 0 24 24">{CONST}</svg>'

GLASS = ("background: radial-gradient(120% 120% at 0% 0%, rgba(255,255,255,0.10), transparent 60%), "
         "linear-gradient(180deg, rgba(44,47,58,0.62), rgba(16,18,24,0.78)); backdrop-filter: blur(22px) saturate(1.3); "
         "box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), 0 0 0 1px rgba(255,255,255,0.08), 0 24px 48px -18px rgba(0,0,0,0.85);")

CSS = f"""
*{{box-sizing:border-box}} body{{margin:0;background:{INK};font-family:Inter,sans-serif;color:{PAPER}}}
.screen{{width:1440px;height:900px;position:relative;overflow:hidden;background:{INK} url('data:image/png;base64,{{WALL}}') center/cover}}
.bar{{position:absolute;top:0;left:0;right:0;height:32px;display:flex;align-items:center;justify-content:space-between;padding:0 10px;
  background:rgba(8,9,13,0.72);backdrop-filter:blur(18px);font-size:13px;z-index:5}}
.bar .l,.bar .r{{display:flex;align-items:center;gap:4px}}
.bar .btn{{height:26px;min-width:30px;padding:0 7px;border-radius:999px;display:flex;align-items:center;justify-content:center;gap:6px}}
.bar .on{{background:rgba(255,255,255,0.10)}}
.ws{{display:flex;gap:4px;margin-left:4px}} .ws span{{height:22px;min-width:22px;border-radius:999px;display:flex;align-items:center;justify-content:center;font-size:12px;color:{SEC}}}
.ws .cur{{background:{BLUE};color:#0E1016;font-weight:600;min-width:30px}}
.clock{{position:absolute;left:50%;transform:translateX(-50%);font-weight:500;color:{STRONG}}}
.glass{{{GLASS}}}
.win{{position:absolute;background:{SURF};border-radius:10px;border:1px solid {RULE};box-shadow:0 24px 64px rgba(0,0,0,.6);overflow:hidden;display:flex;flex-direction:column}}
.win.focus{{border-color:#4A5A82}}
.head{{height:44px;flex:none;display:flex;align-items:center;gap:8px;padding:0 8px 0 12px;border-bottom:1px solid {RULE};background:{SURF}}}
.head .t{{flex:1;text-align:center;font-weight:600;font-size:13px;color:{STRONG}}}
.ctl{{display:flex;gap:2px}} .ctl span{{width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center}}
.ctl span:last-child{{background:rgba(255,255,255,0.06)}}
.ib{{width:30px;height:30px;border-radius:999px;display:flex;align-items:center;justify-content:center}}
.mono{{font-family:'JetBrains Mono',monospace}}
.box{{border:1px solid {RULE};border-radius:12px;background:{RAISED};overflow:hidden}}
.row{{display:flex;align-items:center;gap:12px;padding:12px 16px;font-size:13px;border-top:1px solid {RULE}}}
.row:first-child{{border-top:0}}
.muted{{color:{MUTED}}} .sec{{color:{SEC}}}
.side{{background:{INK};border-right:1px solid {RULE};padding:10px 8px;display:flex;flex-direction:column;gap:2px}}
.nav{{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:10px;font-size:13px;color:{SEC}}}
.nav.sel{{background:rgba(143,176,251,0.14);color:{STRONG}}}
.cap{{font-size:11px;color:{MUTED};padding:12px 10px 4px;letter-spacing:.02em}}
"""


def bar():
    tray = "".join(f'<span class="btn">{sym(S[k], 16, SEC)}</span>' for k in ("vol", "bt", "wifi"))
    return (f'<div class="bar"><div class="l"><span class="btn">{CONST_SVG}</span>'
            f'<span class="ws"><span class="cur">1</span><span>2</span><span>3</span></span></div>'
            f'<div class="clock">Monday · 6:59 PM</div>'
            f'<div class="r">{tray}<span class="btn">{sym(S["battery"], 17, SEC)}<span class="sec" style="font-size:12px">84%</span></span>'
            f'<span class="btn">{sym(S["bell"], 16, SEC)}</span><span class="btn">{sym(S["power"], 16, SEC)}</span></div></div>')


def dock():
    apps = ["com.system76.CosmicFiles", "firefox", "com.system76.CosmicTerm", "org.demesne.Ledger",
            "org.demesne.Agents", "com.system76.CosmicSettings"]
    ic = "".join(f'<span style="width:44px;height:44px;display:flex;align-items:center;justify-content:center">{icon("apps", a, 24)}</span>' for a in apps)
    mark = icon("apps", "com.system76.CosmicPanelLauncherButton", 28)
    return (f'<div class="glass" style="position:absolute;bottom:12px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:4px;padding:8px 14px;border-radius:999px">'
            f'<span style="width:44px;height:44px;display:flex;align-items:center;justify-content:center">{mark}</span>'
            f'<span style="width:1px;height:26px;background:rgba(255,255,255,.12);margin:0 4px"></span>{ic}</div>')


def win_head(title, extra_l="", extra_r=""):
    ctl = "".join(f'<span>{sym(S[k], 13, MUTED)}</span>' for k in ("min", "max", "close"))
    return f'<div class="head">{extra_l}<div class="t">{title}</div>{extra_r}<div class="ctl">{ctl}</div></div>'


def screen(inner):
    return f'<div class="screen">{bar()}{inner}</div>'


# ------------------------------------------------------------ app library
def library():
    apps = [("com.system76.CosmicFiles", "Files"), ("firefox", "Firefox"), ("com.system76.CosmicTerm", "Terminal"),
            ("com.system76.CosmicEdit", "Text Editor"), ("org.demesne.Agents", "Agents"), ("org.demesne.Ledger", "Ledger"),
            ("org.demesne.Composer", "Composer"), ("com.system76.CosmicStore", "Store"), ("com.system76.CosmicPlayer", "Media Player"),
            ("com.system76.CosmicScreenshot", "Screenshot"), ("com.system76.CosmicSettings", "Settings"), ("org.demesne.Welcome", "Welcome")]
    cells = "".join(
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:10px;padding:16px 4px;border-radius:12px;{"background:rgba(255,255,255,0.08);" if i == 0 else ""}">'
        f'<div style="width:64px;height:64px;border-radius:16px;display:flex;align-items:center;justify-content:center">{icon("apps", a, 40)}</div>'
        f'<div style="font-size:13px;color:{PAPER}">{n}</div></div>' for i, (a, n) in enumerate(apps))
    groups = "".join(f'<span style="padding:6px 14px;border-radius:999px;font-size:13px;{"background:rgba(143,176,251,0.16);color:" + STRONG if g == "Library home" else "color:" + SEC}">{g}</span>'
                     for g in ("Library home", "Demesne", "System", "Utilities", "+"))
    panel = (f'<div class="glass" style="position:absolute;top:56px;left:50%;transform:translateX(-50%);width:760px;border-radius:16px;padding:18px 22px">'
             f'<div style="display:flex;align-items:center;gap:10px;height:40px;padding:0 14px;border-radius:999px;background:rgba(8,9,13,0.55);border:1px solid {HAIR};color:{MUTED};font-size:14px">'
             f'{sym(S["search"], 16, MUTED)}Type to search apps</div>'
             f'<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:4px;margin-top:16px">{cells}</div>'
             f'<div style="height:1px;background:{HAIR};margin:14px 0"></div>'
             f'<div style="display:flex;gap:6px;justify-content:center">{groups}</div></div>')
    return screen(panel + dock())


# ---------------------------------------------------------- notifications
def notif(app_icon, app, when, summary, body, extra=""):
    return (f'<div class="glass" style="width:340px;border-radius:12px;padding:12px 14px">'
            f'<div style="display:flex;align-items:center;gap:8px;font-size:12px;color:{MUTED}">{app_icon}<span style="flex:1">{app} · {when}</span>{sym(S["close"], 14, MUTED)}</div>'
            f'<div style="height:1px;background:{HAIR};margin:8px 0 9px"></div>'
            f'<div style="font-size:14px;font-weight:600;color:{STRONG}">{summary}</div>'
            f'<div style="font-size:13px;color:{SEC};margin-top:4px;line-height:1.4">{body}</div>{extra}</div>')


def notifications():
    planet = f'<span style="width:14px;height:14px;border-radius:50%;background:radial-gradient(circle at 32% 30%, #fff8, {AMBER} 55%)"></span>'
    btns = (f'<div style="display:flex;gap:8px;margin-top:12px"><span style="flex:1;text-align:center;padding:7px 0;border-radius:999px;background:{BLUE};color:#0E1016;font-size:13px;font-weight:600">Review changes</span>'
            f'<span style="flex:1;text-align:center;padding:7px 0;border-radius:999px;background:rgba(255,255,255,0.08);font-size:13px">Undo</span></div>')
    stack = (f'<div style="position:absolute;top:44px;right:16px;display:flex;flex-direction:column;gap:10px">'
             + notif(planet, "Claude", "now", "Downloads tidied", "Moved 31 screenshots to Pictures/Screenshots and named them by date. Snapshot 42 can undo it.")
             + notif(icon("apps", "com.system76.CosmicSettings", 14), "System", "2 min ago", "Update ready", "Demesne 0.3-7 is ready. It installs the next time you restart.")
             + notif(icon("apps", "firefox", 14), "Firefox", "8 min ago", "Download finished", "fedora-45-notes.pdf · 310 KB")
             + '</div>')
    w = (f'<div class="win" style="left:120px;top:110px;width:720px;height:520px">{win_head("Firefox · Fedora docs")}'
         f'<div style="padding:26px 30px;display:flex;flex-direction:column;gap:12px"><div style="font-size:20px;font-weight:600;color:{STRONG}">Getting started with bootc</div>'
         + "".join(f'<div style="height:10px;width:{w};border-radius:5px;background:{RAISED}"></div>' for w in ("62%", "94%", "88%", "91%", "40%", "0", "86%", "92%", "70%"))
         + '</div></div>')
    return screen(w + stack + dock())


# --------------------------------------------------------------- settings
def bundle_card(name, bg, fg, acc, wall, sel):
    border = f"2px solid {BLUE}" if sel else f"1px solid {RULE}"
    return (f'<div style="width:204px;border-radius:12px;overflow:hidden;border:{border};background:{bg}">'
            f'<div style="height:64px;background:url(data:image/png;base64,{wall}) center/cover"></div>'
            f'<div style="padding:10px 12px;display:flex;flex-direction:column;gap:5px">'
            f'<div style="height:4px;width:80px;border-radius:2px;background:{fg};opacity:.8"></div>'
            f'<div style="height:4px;width:56px;border-radius:2px;background:{fg};opacity:.45"></div>'
            f'<div style="display:flex;align-items:center;justify-content:space-between;margin-top:4px"><span style="font-size:12px;font-weight:600;color:{fg}">{name}</span>'
            f'<span style="width:16px;height:16px;border-radius:50%;background:{acc}"></span></div></div></div>')


def settings(wall_b64, dawn_b64):
    nav = [("wifi", "Network"), ("bt", "Bluetooth"), ("palette", "Appearance"), ("wall", "Wallpaper"), ("dock", "Dock"),
           ("panel", "Panel"), ("ws", "Workspaces"), ("disp", "Displays"), ("sound", "Sound"), ("kbd", "Keyboard"),
           ("battery", "Power"), ("user", "Users"), ("info", "About")]
    side = (f'<div class="side" style="width:236px"><div style="display:flex;align-items:center;gap:8px;height:34px;padding:0 12px;border-radius:999px;background:{RAISED};color:{MUTED};font-size:13px;margin-bottom:8px">{sym(S["search"], 14, MUTED)}Search settings</div>'
            + "".join(f'<div class="nav{" sel" if n == "Appearance" else ""}">{sym(S[k], 16, BRIGHT if n == "Appearance" else SEC)}{n}</div>' for k, n in nav) + '</div>')
    swatches = "".join(f'<span style="width:26px;height:26px;border-radius:50%;background:{c};{"box-shadow:0 0 0 2px #0E1016,0 0 0 4px " + c if i == 0 else ""}"></span>'
                       for i, c in enumerate((BLUE, "#86C9E8", GREEN, AMBER, RED, "#B9A8F8", "#DCDEE2")))

    def tog(on):
        return (f'<span style="width:40px;height:22px;border-radius:999px;background:{BLUE if on else "#2A2F3D"};position:relative">'
                f'<span style="position:absolute;top:3px;{"right" if on else "left"}:3px;width:16px;height:16px;border-radius:50%;background:{"#0E1016" if on else SEC}"></span></span>')
    rows = [("Night or dawn", "Follows the theme you pick", f'<span class="sec">Night</span>{sym(S["chev"], 14, MUTED)}'),
            ("Accent", "", f'<span style="display:flex;gap:10px">{swatches}</span>'),
            ("Glass", "Blur behind the dock, bar, composer and cards", tog(True)),
            ("Corners", "", '<span class="sec">Round · 10–12 px</span>'),
            ("Interface font", "", '<span class="sec">Inter 10</span>'),
            ("Terminal font", "", '<span class="sec mono" style="font-size:12px">JetBrains Mono 13</span>')]
    box = '<div class="box">' + "".join(
        f'<div class="row"><div style="flex:1"><div style="color:{STRONG}">{t}</div>{f"<div class=muted style=font-size:12px;margin-top:2px>{s}</div>" if s else ""}</div>{r}</div>' for t, s, r in rows) + '</div>'
    page = (f'<div style="flex:1;padding:22px 28px;overflow:hidden">'
            f'<div style="font-size:22px;font-weight:600;color:{STRONG}">Appearance</div>'
            f'<div class="cap" style="padding-left:0;margin-top:14px">Theme</div>'
            f'<div style="display:flex;gap:14px;margin:4px 0 22px">{bundle_card("Milky Way Night", INK, PAPER, BLUE, wall_b64, True)}{bundle_card("Milky Way Dawn", "#F7F7FC", "#24283A", "#3054C0", dawn_b64, False)}'
            f'<div style="width:204px;border-radius:12px;border:1px dashed {RULE};display:flex;align-items:center;justify-content:center;color:{MUTED};font-size:13px;gap:6px">{sym(S["tab"], 14, MUTED)}Save current as…</div></div>'
            f'{box}</div>')
    w = (f'<div class="win focus" style="left:200px;top:72px;width:1040px;height:720px">{win_head("Settings")}'
         f'<div style="flex:1;display:flex">{side}{page}</div></div>')
    return screen(w)


# ------------------------------------------------------------------ files
def files():
    places = [("user-home", "Home"), ("folder-documents", "Documents"), ("folder-download", "Downloads"),
              ("folder-music", "Music"), ("folder-pictures", "Pictures"), ("folder-videos", "Videos"), ("user-trash", "Trash")]
    side = (f'<div class="side" style="width:212px">' + "".join(
        f'<div class="nav{" sel" if n == "Home" else ""}">{icon("places", i, 18)}{n}</div>' for i, n in places)
        + f'<div class="cap">Devices</div><div class="nav">{icon("places", "network-server", 18)}Demesne disk</div>'
        + f'<div class="nav">{icon("places", "folder-remote", 18)}Shared (Mac)</div></div>')
    items = [("places", "folder-documents", "Documents"), ("places", "folder-download", "Downloads"), ("places", "folder-music", "Music"),
             ("places", "folder-pictures", "Pictures"), ("places", "folder-videos", "Videos"), ("places", "folder", "Work"),
             ("places", "folder-publicshare", "Public"), ("places", "folder-templates", "Templates"), ("places", "folder-remote", "Shared"),
             ("mimetypes", "application-pdf", "fedora-45-notes.pdf"), ("mimetypes", "text-x-markdown", "plan.md"),
             ("mimetypes", "text-x-python", "tidy.py"), ("mimetypes", "image-x-generic", "planet-edge.png"),
             ("mimetypes", "x-office-spreadsheet", "budget.ods"), ("mimetypes", "application-zip", "photos.zip"),
             ("mimetypes", "package-x-rpm", "demesne-themes.rpm")]
    grid = "".join(
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:8px;padding:12px 4px;border-radius:12px;{"background:rgba(143,176,251,0.14);" if n == "Work" else ""}">'
        f'{icon(s, i, 64)}<div style="font-size:12.5px;color:{PAPER};text-align:center;max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{n}</div></div>' for s, i, n in items)
    tools = (f'<span class="ib">{sym(S["back"], 16, SEC)}</span><span class="ib">{sym(S["fwd"], 16, MUTED)}</span>'
             f'<span style="display:flex;align-items:center;gap:6px;padding:0 12px;height:30px;border-radius:999px;background:{RAISED};font-size:13px;color:{STRONG}">{icon("places", "user-home", 16)}mike</span>')
    right = f'<span class="ib">{sym(S["search"], 16, SEC)}</span><span class="ib" style="background:rgba(255,255,255,0.08)">{sym(S["grid"], 15, STRONG)}</span><span class="ib">{sym(S["list"], 16, SEC)}</span>'
    body = (f'<div style="flex:1;display:flex">{side}<div style="flex:1;padding:16px 18px">'
            f'<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:6px">{grid}</div>'
            f'<div style="position:absolute;bottom:14px;right:20px;font-size:12px;color:{MUTED}">9 folders, 7 files · 214 GB free</div></div></div>')
    w = f'<div class="win focus" style="left:170px;top:70px;width:1100px;height:700px">{win_head("Home", tools, right)}{body}</div>'
    return screen(w)


# --------------------------------------------------------------- terminal
def terminal():
    c = dict(fg=PAPER, mut=MUTED, blue=BLUE, green=GREEN, amber=AMBER, red=RED, mag="#B9A8F8", cyan="#86C9E8", strong=STRONG)

    def p(cwd, cmd):
        return (f'<div><span style="color:{c["blue"]}">{cwd}</span> <span style="color:{c["mut"]}">›</span> '
                f'<span style="color:{c["strong"]}">{cmd}</span></div>')
    lines = [
        p("~", "demesne version"),
        f'<div>Demesne <span style="color:{c["strong"]}">0.3</span> “Milky Way” · Fedora 45 · COSMIC 1.12</div>',
        f'<div style="color:{c["mut"]}">engine running · 2 agents · last snapshot 42, 6:41 PM</div>', "<br>",
        p("~", "ls"),
        f'<div><span style="color:{c["blue"]};font-weight:700">Documents  Downloads  Music  Pictures  Shared  Videos  Work</span>  <span style="color:{c["green"]}">tidy.py</span>  plan.md</div>', "<br>",
        p("~/Work/demesne-linux", "git status -sb"),
        f'<div><span style="color:{c["green"]}">## claude/desktop-surfaces</span>...<span style="color:{c["red"]}">origin/main</span> [ahead 3]</div>',
        f'<div><span style="color:{c["amber"]}"> M</span> packaging/demesne-themes/plymouth.script.in</div>',
        f'<div><span style="color:{c["amber"]}"> M</span> packaging/demesne-themes/demesne-themes.spec</div>',
        f'<div><span style="color:{c["green"]}">A </span> branding/icons.py</div>', "<br>",
        p("~/Work/demesne-linux", "demesne ledger --today"),
        f'<div><span style="color:{c["mut"]}">6:41 PM</span>  <span style="color:{c["amber"]}">claude</span>   ~/Downloads   31 files moved   <span style="color:{c["green"]}">undo: snapshot 42</span></div>',
        f'<div><span style="color:{c["mut"]}">2:10 PM</span>  <span style="color:{c["cyan"]}">local</span>    ~/Work        2 files edited   <span style="color:{c["green"]}">undo: snapshot 39</span></div>',
        f'<div><span style="color:{c["mut"]}">9:03 AM</span>  <span style="color:{c["mag"]}">codex</span>    ~/Work        refused github.com:22  <span style="color:{c["red"]}">blocked</span></div>', "<br>",
        f'<div><span style="color:{c["blue"]}">~/Work/demesne-linux</span> <span style="color:{c["mut"]}">›</span> <span style="display:inline-block;width:9px;height:17px;background:{c["blue"]};vertical-align:-3px"></span></div>',
    ]
    palette = "".join(f'<span style="width:18px;height:18px;border-radius:4px;background:{x}"></span>'
                      for x in ("#181B23", RED, GREEN, AMBER, BLUE, "#B9A8F8", "#86C9E8", PAPER))
    tabs = (f'<span style="display:flex;align-items:center;gap:8px;padding:0 14px;height:30px;border-radius:999px;background:{RAISED};font-size:12.5px;color:{STRONG}">demesne-linux</span>'
            f'<span style="display:flex;align-items:center;padding:0 12px;height:30px;font-size:12.5px;color:{MUTED}">~</span><span class="ib">{sym(S["tab"], 14, SEC)}</span>')
    body = (f'<div class="mono" style="flex:1;background:{INK};padding:16px 20px;font-size:14px;line-height:1.55;color:{PAPER}">{"".join(lines)}'
            f'<div style="position:absolute;right:18px;bottom:14px;display:flex;gap:5px;opacity:.9">{palette}</div></div>')
    w = f'<div class="win focus" style="left:230px;top:96px;width:980px;height:640px">{win_head("", tabs)}{body}</div>'
    return screen(w + dock())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    import io
    def b64(path, size):
        im = Image.open(path).convert("RGB")
        im.thumbnail(size)
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=88)
        return base64.b64encode(buf.getvalue()).decode()
    wall = b64(WALL, (1440, 900))
    css = CSS.replace("{WALL}", wall)
    small_n = b64(WALL, (420, 260))
    small_d = b64(REPO / "branding/wallpapers/demesne-light.png", (420, 260))
    pages = {"top-bar-and-app-library": library(), "notifications": notifications(),
             "settings-appearance": settings(small_n, small_d), "files": files(), "terminal": terminal()}
    for name, html in pages.items():
        (OUT / f"{name}.html").write_text(f'<!doctype html><meta charset="utf-8"><style>{css}</style>{html}')
    print("\n".join(str(OUT / f"{n}.html") for n in pages))


if __name__ == "__main__":
    main()
