# The engine is the Demesne agent harness's own daemon (demesned, from
# github.com/Shingi-Michael/demesne-cli at the commit in HARNESS_COMMIT), built
# by scripts/build-engine.sh into engine.tar.gz before rpmbuild runs.
%global debug_package %{nil}
%global __strip /bin/true
%global _build_id_links none

Name:           demesne-engine
Version:        0.1
Release:        2
Summary:        The Demesne agent engine: models, turns, tools and permissions
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-cli
# A self-contained binary plus sharp's native modules: nothing to resolve.
AutoReqProv:    no
Source0:        engine.tar.gz
Source1:        demesne-engine.service
Source2:        90-demesne-engine.preset
Source3:        demesne-engine-setup
Source4:        HARNESS_COMMIT
Source5:        demesne-providers
BuildRequires:  systemd-rpm-macros
Requires:       python3
Recommends:     demesne-cli

%description
The same engine the Demesne app runs, as a service of your desktop session:
it holds your chats, runs the model's tools with the permissions you give it,
and serves the composer, cards and dock on 127.0.0.1:7337. Nothing listens
beyond this computer.

%prep

%build

%install
install -d %{buildroot}%{_prefix}/lib/demesne/engine
tar -xzf %{SOURCE0} -C %{buildroot}%{_prefix}/lib/demesne/engine
install -Dm0644 %{SOURCE4} %{buildroot}%{_prefix}/lib/demesne/engine/HARNESS_COMMIT
install -Dm0644 %{SOURCE1} %{buildroot}%{_userunitdir}/demesne-engine.service
install -Dm0644 %{SOURCE2} %{buildroot}%{_userpresetdir}/90-demesne-engine.preset
install -Dm0755 %{SOURCE3} %{buildroot}%{_libexecdir}/demesne-engine-setup
install -Dm0755 %{SOURCE5} %{buildroot}%{_bindir}/demesne-providers

%post
%systemd_user_post demesne-engine.service

%preun
%systemd_user_preun demesne-engine.service

%files
%dir %{_prefix}/lib/demesne
%{_prefix}/lib/demesne/engine
%{_userunitdir}/demesne-engine.service
%{_userpresetdir}/90-demesne-engine.preset
%{_libexecdir}/demesne-engine-setup
%{_bindir}/demesne-providers

%changelog
* Tue Dec 01 2026 Demesne Developers - 0.1-2
- demesne-providers: the harness's Settings › Providers (Codex, ChatGPT,
  OpenRouter, Anthropic sign-in) for the composer

* Sun Nov 29 2026 Demesne Developers - 0.1-1
- First package: demesned from demesne-cli, as a user service.
