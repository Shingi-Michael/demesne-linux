# The Demesne shell: what the OS adds on top of COSMIC so Demesne's agent
# harness is part of the desktop. First the composer and its cards.
Name:           demesne-shell
Version:        0.1
Release:        4
Summary:        The Demesne composer and cards, over any app
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildRequires:  gcc
BuildRequires:  pkgconfig(wayland-client)
BuildRequires:  wayland-protocols-devel
BuildRequires:  wayland-devel

Requires:       python3
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk4
Requires:       gtk4-layer-shell
Requires:       demesne-engine
Requires:       demesne-dock
Recommends:     rsms-inter-fonts
Recommends:     jetbrains-mono-fonts

%description
Press Super anywhere and the composer comes up over whatever is open: say what
to do, pick Ask, Auto or Plan, the folder it works in, the model and how hard
it thinks, and watch the context ring. The turn runs in place above the input
and asks there before it changes anything. While the composer is open, cards
on the right edge show the environment, context, changes (with Undo) and your
agents. Esc puts it away; the turn keeps running.

%prep

%build
sh %{_sourcedir}/blur/build.sh

%install
S=%{_sourcedir}
install -Dm0644 $S/composer.py %{buildroot}%{_datadir}/demesne/shell/composer.py
install -Dm0755 $S/blur/libdemesne-blur.so %{buildroot}%{_libdir}/demesne/libdemesne-blur.so
install -Dm0644 $S/demesne_engine.py %{buildroot}%{_datadir}/demesne/shell/demesne_engine.py
install -Dm0755 $S/demesne-composer %{buildroot}%{_bindir}/demesne-composer
install -Dm0644 $S/org.demesne.Composer.desktop %{buildroot}%{_datadir}/applications/org.demesne.Composer.desktop
install -Dm0644 $S/org.demesne.ComposerButton.desktop %{buildroot}%{_datadir}/applications/org.demesne.ComposerButton.desktop
install -Dm0644 $S/branding/mark.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/org.demesne.Composer.svg
install -Dm0644 $S/demesne-composer-autostart.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/demesne-composer.desktop

%files
%dir %{_libdir}/demesne
%{_libdir}/demesne/libdemesne-blur.so
%dir %{_datadir}/demesne
%{_datadir}/demesne/shell
%{_bindir}/demesne-composer
%{_datadir}/applications/org.demesne.Composer.desktop
%{_datadir}/applications/org.demesne.ComposerButton.desktop
%{_datadir}/icons/hicolor/scalable/apps/org.demesne.Composer.svg
%{_sysconfdir}/xdg/autostart/demesne-composer.desktop

%changelog
* Tue Dec 01 2026 Demesne Developers - 0.1-4
- Fix the composer dying with a Wayland protocol error on COSMIC: blur only
  when the compositor says it can, and release each window's blur object
  before it hides so a surface never gets a second one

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
