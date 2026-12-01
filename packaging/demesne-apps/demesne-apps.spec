# Demesne's desktop apps (GTK 4 / libadwaita, Python): Welcome, Ledger, Agents.
Name:           demesne-apps
Version:        0.3
Release:        6
Summary:        Demesne desktop apps: Welcome, Ledger and Agents
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       demesne-cli
Requires:       demesne-logos
Requires:       demesne-shell
Requires:       demesne-search

%description
The Welcome app ("Claim your demesne") runs once after the first login to pick
an agent (or none), privacy defaults and light or dark. Ledger shows what agents
did, with an Undo per session. Agents shows running Keep sessions with a stop
button and what each agent's charter allows.

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/demesne_ui.py %{buildroot}%{_datadir}/demesne/py/demesne_ui.py
for app in welcome ledger-app agents agent-launch; do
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
%{_datadir}/demesne/badges
%{_bindir}/demesne-*
%{_datadir}/applications/org.demesne.*.desktop
%{_sysconfdir}/xdg/autostart/demesne-welcome.desktop
%{_datadir}/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom
%{_libexecdir}/demesne-apply-cosmic-panel

%changelog
* Tue Dec 01 2026 Demesne Developers - 0.3-6
- Super+A opens the app library ("Ask or open"), as COSMIC and the library's
  design expect; starting your default agent moves to Super+Shift+D.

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
