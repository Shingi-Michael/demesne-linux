# Demesne's dock applets (Rust, libcosmic). Built with cargo; crates are
# fetched at build time (CI builds in a Fedora container with network).
%global debug_package %{nil}

Name:           demesne-dock
Version:        0.1
Release:        16
Summary:        Demesne's agents in the COSMIC dock and top bar, quick settings and demesne-look
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux

BuildRequires:  cargo
BuildRequires:  rust
BuildRequires:  gcc
BuildRequires:  git-core
BuildRequires:  pkgconfig(xkbcommon)
BuildRequires:  pkgconfig(wayland-client)
BuildRequires:  pkgconfig(fontconfig)
BuildRequires:  pkgconfig(freetype2)
BuildRequires:  pkgconfig(expat)
Requires:       cosmic-panel
Requires:       demesne-engine
# The quick settings sheet drives these; each part hides when its tool is missing.
Recommends:     NetworkManager
Recommends:     wireplumber
Recommends:     bluez
Recommends:     cosmic-notifications

%description
One planet per recent chat in the Demesne engine, after a hairline that
splits them from the apps. Working: a breathing blue ring, the top bar's
light. Waiting for you: a still amber ring. Ready: plain. Asleep: dimmed.
Hover for its name, click to open it in the composer.

Also demesne-look, which tells Demesne's point-at-anything where windows are
on screen and takes the picture of what was picked.

And the middle island of the top bar (demesne-pulse): the date and time at
rest; while an agent works, what it is doing, its tools, time, context and
model in a breathing blue light; when it asks, amber, with a card to allow or
deny the step.

And the right island (demesne-quick): one glass sheet with Wi-Fi, Bluetooth,
Focus and Appearance tiles, volume and brightness, anything an agent is
waiting on (the slim ask pill), one row per agent with Pause all, and your
notifications grouped by app.

%prep

%build
cd %{_sourcedir}
export CARGO_HOME=%{_builddir}/cargo
cargo build --release --locked --target-dir %{_builddir}/target

%install
install -Dm0755 %{_builddir}/target/release/demesne-quick %{buildroot}%{_bindir}/demesne-quick
install -Dm0644 %{_sourcedir}/org.demesne.Quick.desktop %{buildroot}%{_datadir}/applications/org.demesne.Quick.desktop
install -Dm0755 %{_builddir}/target/release/demesne-agent-planets %{buildroot}%{_bindir}/demesne-agent-planets
install -Dm0755 %{_builddir}/target/release/demesne-look %{buildroot}%{_bindir}/demesne-look
install -Dm0755 %{_builddir}/target/release/demesne-pulse %{buildroot}%{_bindir}/demesne-pulse
install -Dm0644 %{_sourcedir}/org.demesne.Pulse.desktop %{buildroot}%{_datadir}/applications/org.demesne.Pulse.desktop
install -Dm0644 %{_sourcedir}/org.demesne.AgentPlanets.desktop %{buildroot}%{_datadir}/applications/org.demesne.AgentPlanets.desktop

%files
%{_bindir}/demesne-quick
%{_datadir}/applications/org.demesne.Quick.desktop
%{_bindir}/demesne-pulse
%{_datadir}/applications/org.demesne.Pulse.desktop
%{_bindir}/demesne-agent-planets
%{_bindir}/demesne-look
%{_datadir}/applications/org.demesne.AgentPlanets.desktop

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.1-16
- Activity sheet: Esc closes it, and it no longer jumps sideways when Stop
  ends the work (the top bar pill keeps its width while the sheet is open).

* Sat Dec 05 2026 Demesne Developers - 0.1-15
- Quick settings: the Appearance tile says Graphite when that is the dark look.
- Pulse and quick settings: the greys they draw themselves (text, the ask
  pop-up's glass) turn neutral in Graphite.

* Thu Dec 03 2026 Demesne Developers - 0.1-14
- Quick settings: no Bluetooth check on a machine without Bluetooth, so the
  volume and the rest are read at once instead of 3 s late.

* Thu Dec 03 2026 Demesne Developers - 0.1-13
- Activity: work without a name reads "claude task", not "claude session"

* Thu Dec 03 2026 Demesne Developers - 0.1-12
- Top bar: a click on the middle island opens the Activity sheet: what waits
  for you (every ask, with Deny and Allow), what is working (Stop), what was
  done today (Undo, from the Ledger) and errands planned for later, with
  links to the Ledger, Settings and the composer. It used to open the
  composer, or a card for one ask only
- Quick settings: the right island is the machine only (tiles, sliders,
  notifications). Its Agents rows, Pause all and its copy of the ask pill are
  gone; all of that is in the Activity sheet
- Quick settings: a system tool that does not answer in three seconds is
  stopped. On a machine without Bluetooth, bluetoothctl hung for ever, a new
  copy every five seconds, until the applet ran out of open files

* Wed Dec 02 2026 Demesne Developers - 0.1-11
- demesne-pulse: the ask pop-up was capped narrower than its pill, which cut
  Deny and Allow off the right edge; it now has its own width. A command ask
  reads as the command ("ls /tmp"), not as the tool call's JSON.

* Wed Dec 02 2026 Demesne Developers - 0.1-10
- demesne-pulse: an ask no longer says Demesne "runs in the sandbox" (it does
  not); it says it runs as you, so it asks.

* Wed Dec 02 2026 Demesne Developers - 0.1-9
- demesne-pulse: while the agent uses apps, the island reads "Using Text
  Editor · Typing · 0:12" (from the composer's pulse.json app and step).

* Tue Dec 01 2026 Demesne Developers - 0.1-8
- demesne-look windows waits for cosmic-comp's window details, which come on
  its next refresh. It returned no windows at all, so Point at anything
  (Super + .) only ever offered the whole screen.

* Tue Dec 01 2026 Demesne Developers - 0.1-6
- demesne-quick: the top bar's right island, quick settings and
  notifications in one glass sheet ("One sheet")

* Tue Dec 01 2026 Demesne Developers - 0.1-5
- demesne-pulse: the top bar's middle island (clock, the running turn, and
  the ask as Demesne's shared slim pill; the island reads "Waiting for you")

* Tue Dec 01 2026 Demesne Developers - 0.1-4
- demesne-look stream: raw frames of the screen (or an area of it) at a
  steady rate on stdout, for screen recordings with demesne-capture.

* Tue Dec 01 2026 Demesne Developers - 0.1-3
- Planets for the slim dock: smaller, a hairline before them, a breathing
  blue ring while working and an amber ring (not red) when waiting

* Tue Dec 01 2026 Demesne Developers - 0.1-2
- demesne-look: window positions (cosmic-toplevel-info) and screen pictures
  (ext-image-copy-capture) for point-at-anything.

* Mon Nov 30 2026 Demesne Developers - 0.1-1
- Agents as planets in the dock.
