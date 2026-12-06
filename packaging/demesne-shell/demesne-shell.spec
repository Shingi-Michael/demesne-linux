# The Demesne shell: what the OS adds on top of COSMIC so Demesne's agent
# harness is part of the desktop. First the composer.
Name:           demesne-shell
Version:        0.1
Release:        35
Summary:        The Demesne composer, over any app
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Requires:       python3
Requires:       /usr/bin/gdbus
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       python3dist(markdown-it-py)
Requires:       gtk4
Requires:       gtk4-layer-shell
Requires:       demesne-engine >= 0.1-2
Requires:       demesne-dock >= 0.1-9
Requires:       at-spi2-core
# Screenshots: the clipboard; recordings: GStreamer (rawvideoparse,
# videoconvert, vp8enc, webmmux) and gst-launch-1.0.
Requires:       wl-clipboard
Requires:       gstreamer1
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       xdg-utils
# The theme its windows wear (demesne_theme.py); Night without it.
Requires:       demesne-themes >= 0.3-21
Recommends:     demesne-automation >= 0.1-6
Recommends:     rsms-inter-fonts
Recommends:     jetbrains-mono-fonts

%description
Press Super anywhere and the composer comes up over whatever is open: say what
to do, pick Ask, Auto or Plan, the folder it works in, the model and how hard
it thinks, and watch the context ring. The turn runs in place above the input
and asks there before it changes anything. Nothing else stays on screen: a
slim pill at the top right shows only when something needs you, then fades.
Esc, Super or a click on another window puts it away; the turn keeps
running.

Super + . points at anything: the screen dims, whatever is under the pointer
stays lit with its name, scroll widens the pick to its panel, window or the
whole screen, drag picks an area and Shift picks several. The composer then
opens beside what you picked, holding it, and the agent light laps it while
the turn runs.

Print takes a screenshot the same way (demesne-capture): the screen dims
and the window under the pointer stays lit with its size; drag for an area.
A slim pill picks Area, Window or Screen and Photo or Record. Photos are
saved to Pictures/Screenshots and copied; a corner card offers Copy, Show in
Files and Ask. Recordings save to Videos/Screencasts as WebM, with a
Recording pill and Stop over the clock island.

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/composer.py %{buildroot}%{_datadir}/demesne/shell/composer.py
install -Dm0644 $S/demesne_engine.py %{buildroot}%{_datadir}/demesne/shell/demesne_engine.py
install -Dm0644 $S/markdown_gtk.py %{buildroot}%{_datadir}/demesne/shell/markdown_gtk.py
install -Dm0644 $S/point.py %{buildroot}%{_datadir}/demesne/shell/point.py
install -Dm0644 $S/capture.py %{buildroot}%{_datadir}/demesne/shell/capture.py
install -Dm0755 $S/demesne-composer %{buildroot}%{_bindir}/demesne-composer
install -Dm0755 $S/demesne-settings-info %{buildroot}%{_libexecdir}/demesne-settings-info
install -Dm0755 $S/demesne-point %{buildroot}%{_bindir}/demesne-point
install -Dm0755 $S/demesne-capture %{buildroot}%{_bindir}/demesne-capture
install -Dm0644 $S/org.demesne.Composer.desktop %{buildroot}%{_datadir}/applications/org.demesne.Composer.desktop
install -Dm0644 $S/org.demesne.ComposerButton.desktop %{buildroot}%{_datadir}/applications/org.demesne.ComposerButton.desktop
install -Dm0644 $S/branding/mark.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/org.demesne.Composer.svg
install -Dm0644 $S/demesne-composer-autostart.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/demesne-composer.desktop

# Composers from before 0.1-9 can't restart themselves on new code; stop
# them once, and the next Super starts the new one. From 0.1-9 on the
# composer watches its own files and restarts by itself.
%triggerun -- demesne-shell < 0.1-9
pkill -f /usr/share/demesne/shell/composer.py >/dev/null 2>&1 || :

%files
%dir %{_datadir}/demesne
%{_datadir}/demesne/shell
%{_bindir}/demesne-composer
%{_libexecdir}/demesne-settings-info
%{_bindir}/demesne-point
%{_bindir}/demesne-capture
%{_datadir}/applications/org.demesne.Composer.desktop
%{_datadir}/applications/org.demesne.ComposerButton.desktop
%{_datadir}/icons/hicolor/scalable/apps/org.demesne.Composer.svg
%{_sysconfdir}/xdg/autostart/demesne-composer.desktop

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.1-35
- Apps started from the composer, Point and the screenshot Lens no longer
  inherit the gtk4-layer-shell preload, which made GTK 3 apps such as the
  Claude and ChatGPT desktop apps abort as they started.

* Sat Dec 05 2026 Demesne Developers - 0.1-34
- Composer, Point and the screenshot Lens wear the current theme: in Graphite
  their glass and greys are neutral, blue stays the accent. The composer
  starts again in the new colours when the theme changes (once idle).

* Sat Dec 05 2026 Demesne Developers - 0.1-33
- Ctrl+N starts a new chat. Esc closes the All chats list first.
- A reopened errand chat shows "Errand: <its task>" instead of the errand
  runner's instructions.

* Sat Dec 05 2026 Demesne Developers - 0.1-32
- A step that misses (a file that isn't there) says so in grey ("not there",
  "already there", "not allowed") instead of a red "failed". Red is kept
  for a task that really failed.

* Sat Dec 05 2026 Demesne Developers - 0.1-31
- Super opens the composer in milliseconds: it asks the running composer
  over D-Bus instead of starting Python and GTK first. At login the composer
  sets up its window early, and a login start never hides a composer that
  Super already opened.

* Fri Dec 04 2026 Demesne Developers - 0.1-30
- Your last three chats sit as small chips along the top of the composer.
  Click one to go back to it, folder and all; the one you are in is lit.
  All chats lists the rest. New chat and each finished turn refresh the strip.

* Fri Dec 04 2026 Demesne Developers - 0.1-29
- No more cards on the right edge. One slim pill at the top right shows only
  when something needs you: the engine is down while you use the composer,
  context is 85% full (Compact), or a task changed files (Undo). It fades
  after a few seconds and holds while the pointer is on it. The chat says
  when a task's files were put back.

* Thu Dec 03 2026 Demesne Developers - 0.1-28
- Engine client: a chat can be made with a name; a stream that is stopped ends
  quietly (no "Exception in thread" on the terminal).

* Thu Dec 03 2026 Demesne Developers - 0.1-27
- An ask from another app (--ask with --from) starts its own chat instead of
  continuing the one that was open in the composer

* Thu Dec 03 2026 Demesne Developers - 0.1-26
- Words: the composer says "task", not "turn" ("That didn't finish", "Put back
  what this changed", Undo "every task")

* Thu Dec 03 2026 Demesne Developers - 0.1-25
- Screenshot Lens: Enter and Space take the picture. A button on the pill held
  the keyboard focus, so in Screen mode they switched to Area instead.

* Thu Dec 03 2026 Demesne Developers - 0.1-24
- Model names: gpt-6.1-sol reads as GPT-6.1 Sol.

* Thu Dec 03 2026 Demesne Developers - 0.1-23
- Composer: an ask that comes from another app says where it came from. A
  chip ("in Text Editor · ~/notes.md") sits above the field and stays under
  what you asked, and the agent is told too (demesne-composer --ask TEXT
  --from APP --about WHAT; --from alone opens the composer holding the chip)

* Wed Dec 02 2026 Demesne Developers - 0.1-22
- Providers: while a browser sign-in waits, the composer shows "Open the
  sign-in page" and "Copy the link", so a browser that didn't open (or opened
  out of sight) no longer leaves you stuck on "Waiting for browser".

* Wed Dec 02 2026 Demesne Developers - 0.1-21
- Stepping aside now notices app use: the engine sends a tool's arguments as
  JSON text, which 0.1-20 skipped, so the composer and cards stayed up.
- Fix a crash on the first app step (apps_step read before it was set).
- Point at anything: the pictures are copied into the chat's folder as
  .demesne-pointed-N.png, because the agent can't open ~/.local/state and
  answered "I couldn't view the selected window".

* Wed Dec 02 2026 Demesne Developers - 0.1-20
- The composer steps aside while the agent uses apps: once it opens its own
  screen, the composer and cards hide so you can watch; the top bar's island
  shows the app and step, a click on it (or Super) peeks at the chat, and
  the composer comes back with the result when the turn ends.

* Tue Dec 01 2026 Demesne Developers - 0.1-19
- The composer's light (and the pointed-at glow) redraws 20 times a second
  instead of every frame; the whole desktop stuttered while an agent worked.
- The agent is told every app action ends with a fresh look and about
  demesne-computer do, so it stops spending a round trip per look.

* Tue Dec 01 2026 Demesne Developers - 0.1-18
- The composer's agent can use apps: each new chat tells it about its own
  screen (demesne-computer, the one errands use). Before, asked to open the
  Text Editor and type, it said it couldn't use apps and wrote the file
  directly instead.
  The agent sees its screen with view_image and is told the user's real
  home for file dialogs (its own commands get a scratch HOME).

* Tue Dec 01 2026 Demesne Developers - 0.1-16
- The composer tells the compositor what the agent is doing
  ($XDG_RUNTIME_DIR/demesne/agent: working, asking or idle), so the window
  it works in carries the same light

* Tue Dec 01 2026 Demesne Developers - 0.1-15
- demesne-settings-info: what Settings' Demesne pages show (model,
  providers, charters, snapshots, recent agent sessions). Sentences typed
  in Settings' ask field go to `demesne-composer --ask`.

* Tue Dec 01 2026 Demesne Developers - 0.1-14
- The composer tells the top bar's middle island what the turn is doing
  ($XDG_RUNTIME_DIR/demesne/pulse.json); with the island running, an ask
  shows there instead of the composer taking the screen

* Tue Dec 01 2026 Demesne Developers - 0.1-13
- Errands: when what you type has a when in it ("every weekday at 7",
  "tonight", "when a file lands in Downloads"), a "Becomes an errand" box
  opens under the input with when, the apps it uses, what it does on its
  own and what waits for you. Enter saves it (demesne-errand add); "Run
  once now" runs the task as a normal turn.

* Tue Dec 01 2026 Demesne Developers - 0.1-12
- Screenshots and recordings, "Lens" (demesne-capture): Print dims the
  screen and lights the window under the pointer with its name and size,
  drag for an area; one slim pill for Area / Window / Screen and Photo /
  Record. Photos go to Pictures/Screenshots and the clipboard, with a corner
  card (Copy, Show in Files, Ask: the composer opens holding the picture).
  Recordings: dashed red hairline round the area, "Recording 0:12 Stop"
  over the clock island, saved to Videos/Screencasts as WebM.

* Tue Dec 01 2026 Demesne Developers - 0.1-11
- Point at anything (Super + ., or the target button in the composer): the
  screen dims and the window, panel or button under the pointer stays lit
  with its name (COSMIC's window positions + the accessibility tree); scroll
  widens, drag picks an area, Shift picks several, Enter or a click finishes.
  The composer opens beside the targets holding them as chips, tells the agent
  where each is with a picture of it, and the agent light laps them while the
  turn runs.

* Tue Dec 01 2026 Demesne Developers - 0.1-10
- `demesne-composer --ask "<text>"` shows the composer and sends the text, for
  the app library's "Ask Demesne" row. The composer keeps its model in its
  state file so the library can name it.

* Tue Dec 01 2026 Demesne Developers - 0.1-9
- The composer restarts itself on new code after `demesne update` (at once
  when idle, else when the turn ends or it is put away), keeping the chat,
  folder, mode and anything typed. No more pkill after an update.

* Tue Dec 01 2026 Demesne Developers - 0.1-8
- Replies are parsed by markdown-it-py (CommonMark with GFM tables and
  strikethrough) like the app's marked: nested lists, code blocks inside
  list items, task lists, escapes and links render properly.
- The composer no longer takes over the screen: it sits in the top layer
  (under fullscreen windows), takes the keyboard only while you are in it,
  and clicking another window puts it away. Cards stay while a turn runs.

* Tue Dec 01 2026 Demesne Developers - 0.1-7
- The composer looks like the Demesne app: the halo (a blue light runs round
  the panel while working, amber arc while it waits on you, red dash on a
  failure), tool rows with verb, target and ✓ time in a response column, and
  replies as Markdown with the d mark, plus model · time under the turn

* Tue Dec 01 2026 Demesne Developers - 0.1-6
- Providers in the model picker: sign in to Codex, ChatGPT and OpenRouter in
  the browser, add an Anthropic key, sign out (demesne-providers, the
  harness's own Settings › Providers); demesne-composer --providers

* Tue Dec 01 2026 Demesne Developers - 0.1-5
- The composer no longer sits on "Engine starting…": only /v1/status decides
  whether the engine is up, it looks again every 2 s while down, and the
  Engine row says what systemd reports with a click to (re)start it

* Tue Dec 01 2026 Demesne Developers - 0.1-4
- Fix the composer dying with a Wayland protocol error on COSMIC: GTK 4.22+
  already owns each surface's background-effect object, so drop
  libdemesne-blur and ask for the blur with CSS backdrop-filter instead

* Mon Nov 30 2026 Demesne Developers - 0.1-3
- Real glass: COSMIC blurs behind the composer, the model picker and the
  cards (ext-background-effect-v1, via libdemesne-blur)

* Mon Nov 30 2026 Demesne Developers - 0.1-2
- The d mark in the dock opens the composer; --session opens a chat (from a
  planet in the dock)

* Sun Nov 29 2026 Demesne Developers - 0.1-1
- The composer on Super: Ask/Auto/Plan, folder, model picker with thinking,
  context ring, turns in place with the permission row, and the right-edge
  cards (Environment, Context, Changes with Undo, Agents).
