# Demesne's desktop apps (GTK 4 / libadwaita, Python): Welcome, Ledger, Agents.
Name:           demesne-apps
Version:        0.3
Release:        22
Summary:        Demesne desktop apps: Welcome, Ledger, Agents and System Monitor
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       demesne-cli >= 0.1-14
Requires:       demesne-logos
Requires:       demesne-shell >= 0.1-22
Requires:       gtk4-layer-shell
Requires:       demesne-search
# The theme its windows wear (demesne_theme.py); Night without it.
Requires:       demesne-themes >= 0.3-21

%description
Demesne's first run: before the first login, demesne-hello makes your account
in the composer's look; after it, the composer shows you round on the real
desktop (providers, how agents ask, and the keys that summon Demesne). Ledger shows what agents
did, with an Undo per session. Agents shows running Keep sessions with a stop
button and what each agent's charter allows. System Monitor shows how busy
the computer is and who is making it busy: agents (with their processes,
Pause and Stop) above apps.

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/demesne_ui.py %{buildroot}%{_datadir}/demesne/py/demesne_ui.py
for f in common hello system tour; do
    install -Dm0644 $S/welcome/$f.py %{buildroot}%{_datadir}/demesne/welcome/$f.py
done
for app in welcome hello ledger-app agents agent-launch monitor; do
    install -Dm0755 $S/demesne-$app %{buildroot}%{_bindir}/demesne-$app
done
for d in $S/org.demesne.*.desktop; do
    install -Dm0644 $d %{buildroot}%{_datadir}/applications/$(basename $d)
done
install -Dm0644 $S/demesne-welcome-autostart.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/demesne-welcome.desktop
install -Dm0644 $S/cosmic-shortcuts-custom %{buildroot}%{_datadir}/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom
install -Dm0755 $S/demesne-apply-cosmic-panel %{buildroot}%{_libexecdir}/demesne-apply-cosmic-panel
install -d %{buildroot}%{_datadir}/demesne/badges
install -m0644 $S/branding/badges/*.svg %{buildroot}%{_datadir}/demesne/badges/

%triggerin -- cosmic-applets
%{_libexecdir}/demesne-apply-cosmic-panel || :

%files
%{_datadir}/demesne/py
%{_datadir}/demesne/welcome
%{_datadir}/demesne/badges
%{_bindir}/demesne-*
%{_datadir}/applications/org.demesne.*.desktop
%{_sysconfdir}/xdg/autostart/demesne-welcome.desktop
%{_datadir}/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom
%{_libexecdir}/demesne-apply-cosmic-panel

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.3-22
- System Monitor wears the current theme and repaints when it changes;
  Welcome and the Agents app know a theme picked in Settings > Appearance.

* Thu Dec 03 2026 Demesne Developers - 0.3-21
- System Monitor: apps show their real names (no launch id tail, no cut-off
  15 letter names), and the desktop's own background pieces stay out of the
  Apps list unless one is busy.
- System Monitor: rows keep their places while the pointer moves, so Quit
  lands on the row that was aimed at.

* Thu Dec 03 2026 Demesne Developers - 0.3-20
- Ledger: a run still going says "running", not "0 files changed · running".

* Thu Dec 03 2026 Demesne Developers - 0.3-19
- Agents leaves the app list and the dock: agents are set up in Settings >
  Agents & trust (Super Shift A opens it) and watched in the Activity sheet.
  Super Shift D (start the default agent in a terminal) is gone; use
  `demesne agent run`

* Thu Dec 03 2026 Demesne Developers - 0.3-18
- Ledger: says "task" where it said "session", like the rest of Demesne.

* Thu Dec 03 2026 Demesne Developers - 0.3-17
- Super A opens quick search on its list of apps (demesne-search --apps)
  instead of the separate app library; the welcome no longer lists it

* Thu Dec 03 2026 Demesne Developers - 0.3-16
- Welcome tour: the sheet stays against the bottom edge and shrinks with what
  it says; provider chips are as wide as their own words; when you are already
  signed in it says so instead of asking; the ask step shows only the ask; the
  key column fits the keys. No hidden folder path in the footer.

* Wed Dec 02 2026 Demesne Developers - 0.3-15
- Ledger: entries show their steps (commands run, clicks and typing in apps),
  errands that changed no files appear, and stopped or failed work is marked.
- Ledger: no Undo button on work that did not finish (it cannot be put back yet).

* Thu Dec 03 2026 Demesne Developers - 0.3-14
- System Monitor: a sentence in its search opens the composer marked
  "in System Monitor" instead of adding "(from System Monitor)" to your words

* Thu Dec 03 2026 Demesne Developers - 0.3-13
- System Monitor and Agents show what Demesne itself is working on, named by
  the chat, with Stop. Until now they only listed agents run in the Keep, so
  they said "No agents running" while the composer was busy

* Thu Dec 03 2026 Demesne Developers - 0.3-12
- Ledger: Demesne's own work appears, with what you asked as the title, the
  files it changed and an Undo for each ask. "Everyone" or one of Demesne and
  your agents in the filter; files that were put back are listed as such

* Wed Dec 02 2026 Demesne Developers - 0.3-11
- Welcome: the provider buttons (ChatGPT, Codex, OpenRouter, Anthropic) were
  clipped to a sliver under the footer, because they arrive after the sheet
  opens and the sheet never grew. It now grows to fit them, so a fresh
  install can sign in to a model.
- Welcome: while a browser sign-in waits, the sheet moves under the windows
  so it can't cover the sign-in page, and offers "Open the sign-in page" and
  "Copy the link" in case no browser came up.

* Tue Dec 01 2026 Demesne Developers - 0.3-10
- Super+A opens the app library ("Ask or open"), as COSMIC and the library's
  design expect; starting your default agent moves to Super+Shift+D.

* Tue Dec 01 2026 Demesne Developers - 0.3-9
- Print, Shift + Print and Super + Shift + S take screenshots with
  demesne-capture (the Lens) instead of COSMIC's picker; Super + Shift + R
  records the screen (press it again to stop).

* Tue Dec 01 2026 Demesne Developers - 0.3-8
- New System Monitor (demesne-monitor), "Quiet tools": processor, memory,
  disk and network meters, then Agents above Apps. Each running Keep session
  shows the processes it started, its share of the processor and memory, its
  folder, and Pause/Resume and Stop (demesne agent ...). Apps are grouped the
  way the desktop launched them. Search filters; a sentence asks Demesne.

* Tue Dec 01 2026 Demesne Developers - 0.3-7
- Super + . points at anything (demesne-point): pick a window, a panel, a
  button or an area and the composer opens holding it.

* Tue Dec 01 2026 Demesne Developers - 0.3-6
- New first run, "learn by doing". demesne-hello makes the first account
  before anyone signs in, as a conversation in the composer's glass panel
  (name, username, password, then the language, keyboard, time zone and
  network it found, each one click to change).
- After the first login the composer shows you round on the real desktop:
  provider chips that sign in right there, a choice between agents asking
  before each change or working freely, then a real ask pill dropping from
  the top (allow it to save those choices), then the Demesne keys COSMIC has
  bound, each ticked when you press it. Replaces the old Welcome window.

* Tue Dec 01 2026 Demesne Developers - 0.3-5
- Super+Space opens Demesne quick search (demesne-search). It replaces
  COSMIC's Super+Space keyboard layout switch; switching layouts is still in
  Settings › Keyboard and the panel.

* Tue Dec 01 2026 Demesne Developers - 0.3-4
- Super+Shift+S takes a screenshot (cosmic-screenshot): Mac keyboards in UTM
  have no Print key.

* Sun Nov 29 2026 Demesne Developers - 0.3-3
- Super opens the Demesne composer (demesne-shell) instead of the launcher

* Sun Nov 29 2026 Demesne Developers - 0.3-2
- Agents and Ledger use their own line icons from the Demesne icon theme

* Sun Nov 29 2026 Demesne Developers - 0.3-1
- Milky Way look: Inter, the app palette, planet badges, "Welcome to your Demesne"

* Sun Nov 29 2026 Demesne Developers - 0.2-1
- Agents app (running sessions, pause/stop, charters), Super+A, dock pins
- Welcome ("Claim your demesne"), agent badges
