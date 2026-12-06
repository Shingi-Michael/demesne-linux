# Demesne Automation: errands, work the computer does while you are away.
Name:           demesne-automation
Version:        0.1
Release:        9
Summary:        Demesne errands: hand the computer work to do later or again and again
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Requires:       python3 >= 3.11
Requires:       systemd
Requires:       util-linux
Requires:       libnotify
Requires:       demesne-engine >= 0.1-2
# The runner talks to the engine through the shell's client (demesne_engine.py).
Requires:       demesne-shell >= 0.1-28
# Computer use: the errand's own screen (nested sway), its keyboard (wtype),
# pictures (grim) and what is on screen (AT-SPI).
Requires:       sway
Requires:       wtype
Requires:       grim
Requires:       python3-gobject
Requires:       at-spi2-core
Requires:       gtk4
Requires:       gtk4-layer-shell
# The theme its windows wear (demesne_theme.py); Night without it.
Requires:       demesne-themes >= 0.3-21

%description
Type something with a when in it into the composer ("every weekday at 7,
sort my Downloads", "tonight, summarise my reading list", "when a file lands
in Downloads, rename it") and it becomes an errand. Each errand is a systemd
user timer (or a folder watch) that runs it through the Demesne engine in its
own chat, under its rules: reading never asks, editing files and using apps
are allowed unless you said otherwise, and deleting, sending, paying and
installing always wait for you. Every step goes to the journal for the
Ledger, the engine keeps what each run changed for Undo, and
`demesne-errand pause` stops everything at once.

Errands can use apps too. demesne-computer gives each run its own screen, a
window on your desktop with its own pointer and keyboard: it opens apps,
reads what is on screen from the accessibility tree, clicks things by name,
types and presses keys. A click on anything that sends, pays, deletes or
installs waits for you, and clicking inside the errand's window takes over
until you hand it back.

When you unlock and errands ran (or wait for you) since you locked, one
"While you were away" sheet hangs from the top bar: a row per run with Undo,
the slim ask pill for anything waiting (Deny / Allow), and Undo all.

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/errands.py %{buildroot}%{_datadir}/demesne/automation/errands.py
install -Dm0755 $S/demesne-errand %{buildroot}%{_bindir}/demesne-errand
install -Dm0755 $S/demesne-computer %{buildroot}%{_bindir}/demesne-computer
install -Dm0644 $S/away.py %{buildroot}%{_datadir}/demesne/automation/away.py
install -Dm0755 $S/demesne-away %{buildroot}%{_bindir}/demesne-away
install -Dm0644 $S/demesne-away-autostart.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/demesne-away.desktop
install -Dm0644 $S/80-demesne-automation.conf %{buildroot}%{_datadir}/dnf5/libdnf.conf.d/80-demesne-automation.conf

%files
%{_datadir}/demesne/automation
%{_bindir}/demesne-errand
%{_bindir}/demesne-computer
%{_bindir}/demesne-away
%{_sysconfdir}/xdg/autostart/demesne-away.desktop
%{_datadir}/dnf5/libdnf.conf.d/80-demesne-automation.conf

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.1-9
- "While you were away" wears the current theme (Graphite's greys).

* Thu Dec 03 2026 Demesne Developers - 0.1-8
- Errands: the chat an errand runs in carries the errand's name, so an ask
  says which errand wants something (it said "Working"). The errand's
  instructions use your own name. "tonight" said after that time reads
  "Tomorrow night".

* Wed Dec 02 2026 Demesne Developers - 0.1-7
- The journal says "You took over", not a fixed name.
- Errands: an ask for permission no longer crashes the run, and steps keep
  their detail (the engine sends arguments as text).

* Tue Dec 01 2026 Demesne Developers - 0.1-6
- Computer use is faster: every action (open, click, type, keys, scroll,
  focus) ends with a fresh look, and look saves the window's picture when it
  has no accessibility tree. New `do "click 4; type 'Hi'; keys Return"` runs
  several steps in one command; errand rules check every click and typed
  word in it. The Text Editor test went from ~90 s to ~40 s to the saved file.

* Tue Dec 01 2026 Demesne Developers - 0.1-5
- demesne-computer works when the engine runs it: the engine gives an agent's
  commands a scratch HOME and no XDG_RUNTIME_DIR, so the screen never started
  ("its screen didn't start") and the runner and the agent kept the session
  in different places. Use the signed-in person's home, runtime folder and
  session bus.
- Don't let sway's recommendations (foot, wmenu, swaylock, the wlroots
  portal...) in on update: libdnf5 exclude_from_weak drop-in.
- Errand runs are told to look at their screen with view_image.

* Tue Dec 01 2026 Demesne Developers - 0.1-3
- While you were away: demesne-away watches logind's LockedHint and, on
  unlock, opens a glass sheet under the top bar with what errands did since
  the lock (Undo per run, Undo all), the slim ask pill for waiting runs
  (Deny / Allow, Enter allows) and a link to the Ledger.

* Tue Dec 01 2026 Demesne Developers - 0.1-2
- Computer use: demesne-computer start/open/look/click/type/keys/scroll/
  focus/screenshot/takeover/handback/stop. Each errand run gets a nested sway
  screen with a persistent virtual pointer (a small Wayland client in the
  tool) and wtype for keys; look lists numbered things from AT-SPI. The
  errand's rules read demesne-computer commands: look never asks, using apps
  is allowed, clicks on Send/Pay/Delete/Install (by number or by point) wait,
  and anything chained after it counts as a plain command.

* Tue Dec 01 2026 Demesne Developers - 0.1-1
- Errands: demesne-errand add/list/run/remove/pause/resume/report/answer/undo.
  The when is read with plain rules (weekdays, days, weekends, mornings,
  tonight, tomorrow, at 6pm, in 20 minutes, when a file lands in a folder)
  and becomes a systemd user timer or path unit. Unattended runs go through
  the engine in ask mode; the errand's rules answer each permission and
  anything outside them waits for you (notification, report).
