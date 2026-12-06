# Demesne quick search: Super Space from anywhere, find anything or ask.
Name:           demesne-search
Version:        0.1
Release:        7
Summary:        Demesne quick search on Super Space
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       gtk4-layer-shell
# The theme its windows wear (demesne_theme.py); Night without it.
Requires:       demesne-themes >= 0.3-21
Recommends:     demesne-shell
Recommends:     demesne-cli
Recommends:     rsms-inter-fonts

%description
Press Super Space anywhere and a glass search pill comes up over whatever is
open, with the results in a card beneath it. One box finds apps, files and
folders in your home, Settings pages (Dark style and Do not disturb switch
right in the row), what agents did (the Ledger, with Undo) and sums. Type a
sentence and it offers "Ask Demesne", which hands it to the composer when
you press Enter.

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/search.py %{buildroot}%{_datadir}/demesne/search/search.py
install -Dm0755 $S/demesne-search %{buildroot}%{_bindir}/demesne-search
install -Dm0644 $S/demesne-search-autostart.desktop %{buildroot}%{_sysconfdir}/xdg/autostart/demesne-search.desktop

%files
%{_datadir}/demesne/search
%{_bindir}/demesne-search
%{_sysconfdir}/xdg/autostart/demesne-search.desktop

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.1-7
- Apps started from quick search no longer inherit the gtk4-layer-shell
  preload, which made GTK 3 apps such as the Claude and ChatGPT desktop apps
  abort as they started.

* Sat Dec 05 2026 Demesne Developers - 0.1-6
- Quick search wears the current theme (Graphite's neutral greys), and
  starts again in the new colours when the theme changes.

* Thu Dec 03 2026 Demesne Developers - 0.1-5
- Finds Settings' Models & providers and Agents & trust pages

* Thu Dec 03 2026 Demesne Developers - 0.1-4
- `demesne-search --apps` (Super A) opens the same box on the list of every
  app, by name; typing searches as always. The results scroll when they are
  taller than the card, and the chosen row stays in view

* Wed Dec 02 2026 Demesne Developers - 0.1-3
- A Ledger result with steps but no files says "3 steps", not "0 files".

* Thu Dec 03 2026 Demesne Developers - 0.1-2
- Ledger results for Demesne's own work are named by what you asked

* Tue Dec 01 2026 Demesne Developers - 0.1-1
- Quick search on Super Space ("Beam"): a glass pill with the results in a
  card under it. Apps, files and folders in ~, Settings pages with Dark style
  and Do not disturb switches in the row, the Ledger with Undo (press twice),
  sums (Enter copies), and "Ask Demesne" for a sentence
  (demesne-composer --ask). Recent picks show when it opens.
