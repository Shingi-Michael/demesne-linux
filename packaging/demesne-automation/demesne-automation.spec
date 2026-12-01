# Demesne Automation: errands, work the computer does while you are away.
Name:           demesne-automation
Version:        0.1
Release:        1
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
Requires:       demesne-shell >= 0.1-12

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

%prep

%build

%install
S=%{_sourcedir}
install -Dm0644 $S/errands.py %{buildroot}%{_datadir}/demesne/automation/errands.py
install -Dm0755 $S/demesne-errand %{buildroot}%{_bindir}/demesne-errand

%files
%{_datadir}/demesne/automation
%{_bindir}/demesne-errand

%changelog
* Tue Dec 01 2026 Demesne Developers - 0.1-1
- Errands: demesne-errand add/list/run/remove/pause/resume/report/answer/undo.
  The when is read with plain rules (weekdays, days, weekends, mornings,
  tonight, tomorrow, at 6pm, in 20 minutes, when a file lands in a folder)
  and becomes a systemd user timer or path unit. Unattended runs go through
  the engine in ask mode; the errand's rules answer each permission and
  anything outside them waits for you (notification, report).
