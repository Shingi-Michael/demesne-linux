Name:           demesne-cli
Version:        0.1
Release:        15
Summary:        The demesne command: update, undo, agents in the Keep
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros
Source0:        demesne
Source1:        demesne-keep
Source2:        demesne-theme
Source3:        demesne-ledger
Source4:        demesne-steward-mcp
Source5:        AGENTS.md
Source6:        demesne-model
Source7:        demesne-model.service
Source8:        demesne-term
Source9:        demesne-term-handler.desktop

Requires:       dnf5
Requires:       util-linux
Requires:       python3 >= 3.11
Requires:       bubblewrap
Requires:       curl
Recommends:     btrfs-progs
Recommends:     snapper
Recommends:     ramalama

%description
The Keep runs AI agent CLIs (Claude Code, Codex, opencode) sandboxed: only
the project folder is writable, the rest of your home is hidden, sudo can't
work and only the hosts in the agent's charter are reachable. Every session
is snapshotted and can be undone.

One command for looking after a Demesne system. "demesne update" takes a
read-only btrfs snapshot of the system and then upgrades every package, from
Fedora and from Demesne's own repository.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_bindir}/demesne
install -Dm0755 %{SOURCE1} %{buildroot}%{_libexecdir}/demesne-keep
install -Dm0755 %{SOURCE2} %{buildroot}%{_libexecdir}/demesne-theme
install -Dm0755 %{SOURCE3} %{buildroot}%{_libexecdir}/demesne-ledger
install -Dm0755 %{SOURCE4} %{buildroot}%{_libexecdir}/demesne-steward-mcp
install -Dm0644 %{SOURCE5} %{buildroot}%{_datadir}/demesne/AGENTS.md
install -Dm0755 %{SOURCE6} %{buildroot}%{_libexecdir}/demesne-model
install -Dm0644 %{SOURCE7} %{buildroot}%{_userunitdir}/demesne-model.service
install -Dm0755 %{SOURCE8} %{buildroot}%{_libexecdir}/demesne-term
install -Dm0644 %{SOURCE9} %{buildroot}%{_datadir}/applications/demesne-term-handler.desktop
install -d %{buildroot}%{_sysconfdir}/demesne/charters
install -m0644 %{_sourcedir}/charters/*.toml %{buildroot}%{_sysconfdir}/demesne/charters/

%files
%{_bindir}/demesne
%{_libexecdir}/demesne-keep
%{_libexecdir}/demesne-theme
%{_libexecdir}/demesne-ledger
%{_libexecdir}/demesne-steward-mcp
%dir %{_datadir}/demesne
%{_datadir}/demesne/AGENTS.md
%{_libexecdir}/demesne-model
%{_userunitdir}/demesne-model.service
%{_libexecdir}/demesne-term
%{_datadir}/applications/demesne-term-handler.desktop
%dir %{_sysconfdir}/demesne
%dir %{_sysconfdir}/demesne/charters
%config(noreplace) %{_sysconfdir}/demesne/charters/*.toml

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.1-15
- demesne theme set graphite: the neutral dark theme. Setting a theme also
  writes its computed COSMIC theme, so the switch shows at once.
- The Steward's dark_mode keeps Graphite when you had it.

* Wed Dec 02 2026 Demesne Developers - 0.1-14
- demesne ledger: errand runs and what Demesne did in apps are entries too,
  each with its steps ("Ran ls -la", "Clicked Send"); an errand or a turn
  that changed no file is listed with its steps instead of being left out.
- demesne ledger: a turn that was stopped or failed after changing files is
  an entry too, so its Undo is not lost.

* Wed Dec 02 2026 Demesne Developers - 0.1-13
- demesne-term: a snapshot that does not come within 3 seconds is skipped
  (and snapshots pause for five minutes). A stuck snapperd used to hang every
  terminal command before it ran, and new tabs never showed a prompt.

* Thu Dec 03 2026 Demesne Developers - 0.1-12
- Terminal: "Ask why" opens the composer marked "in Terminal" with the folder

* Thu Dec 03 2026 Demesne Developers - 0.1-11
- demesne agent ps also lists Demesne's own running turns (what the composer
  or an errand is doing right now, from the engine), and demesne agent stop
  cancels one. They can be stopped, not paused

* Thu Dec 03 2026 Demesne Developers - 0.1-10
- The Ledger now lists Demesne's own work, not only agents run in the Keep:
  every ask (from the composer, an errand, the top bar) that changed files is
  an entry, read from the engine. `demesne undo <entry>` puts a turn back, or
  only the files named, and `--diff FILE` shows what it changed. Files'
  "Changed by", the Text Editor's agent lines, Settings and search all read
  the Ledger, so they see the composer's work too

* Tue Dec 01 2026 Demesne Developers - 0.1-9
- demesne undo <session> --diff FILE, for the Text Editor's agent lines

* Tue Dec 01 2026 Demesne Developers - 0.1-8
- demesne-term: per-command snapshots and Undo, "why" for failed commands,
  and the demesne-term: link handler behind the terminal's quiet line

* Tue Dec 01 2026 Demesne Developers - 0.1-7
- demesne ledger --tsv and agent ps --tsv for Files; demesne undo <session> FILE... restores single files

* Sun Nov 29 2026 Demesne Developers - 0.1-6
- Themes renamed to milky-way-night / milky-way-dawn (old names still work)

* Sun Nov 29 2026 Demesne Developers - 0.1-5
- demesne model (RamaLama), local agent charter, Keep local_ports; agent ps/stop/pause/resume

* Sun Nov 29 2026 Demesne Developers - 0.1-4
- demesne ledger; Steward MCP server (charter steward_tools); shared AGENTS.md
  and Steward registration for claude, codex and opencode in the Keep

* Sun Nov 29 2026 Demesne Developers - 0.1-3
- demesne theme list|current|set

* Sun Nov 29 2026 Demesne Developers - 0.1-2
- demesne agent run: AI agents sandboxed in the Keep (bubblewrap + host
  allowlist proxy), governed by charters in /etc/demesne/charters
- demesne update uses snapper pre/post snapshots; demesne undo rolls back
  updates (snapper rollback) and agent sessions (snapper undochange in /home)

* Sun Nov 29 2026 Demesne Developers - 0.1-1
- demesne update / snapshots / version
