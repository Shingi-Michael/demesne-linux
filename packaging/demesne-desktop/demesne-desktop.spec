# Demesne desktop integration: first-boot account creation with COSMIC Initial Setup.
Name:           demesne-desktop
Version:        0.1
Release:        4
Summary:        Demesne desktop defaults and first-boot setup
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Source0:        demesne-greeter-select
Source1:        greetd-initial-setup.toml
Source2:        cosmic-greeter-demesne.conf
Source3:        demesne-initial-setup.sysusers
Source4:        demesne-initial-setup.tmpfiles
Source5:        demesne-shared-folder
Source6:        demesne-shared-folder-check
Source7:        demesne-shared-folder.service
Source8:        80-demesne-desktop.preset
Source9:        recovery-shell.conf

BuildRequires:  systemd-rpm-macros
Requires:       cosmic-greeter
Requires:       cosmic-initial-setup
Requires:       greetd
Requires:       accountsservice
Requires:       dbus-daemon
Requires:       bindfs
%{?sysusers_requires_compat}
%{?systemd_requires}

%description
First boot on the Demesne desktop runs COSMIC Initial Setup to create your
account (no default passwords), then the COSMIC greeter takes over.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_libexecdir}/demesne-greeter-select
install -Dm0644 %{SOURCE1} %{buildroot}%{_datadir}/demesne/greetd-initial-setup.toml
install -Dm0644 %{SOURCE2} %{buildroot}%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
for u in emergency rescue; do
    install -Dm0644 %{SOURCE9} %{buildroot}%{_unitdir}/$u.service.d/50-demesne-recovery.conf
done
install -Dm0644 %{SOURCE3} %{buildroot}%{_sysusersdir}/demesne-initial-setup.conf
install -Dm0644 %{SOURCE4} %{buildroot}%{_tmpfilesdir}/demesne-initial-setup.conf
install -Dm0755 %{SOURCE5} %{buildroot}%{_libexecdir}/demesne-shared-folder
install -Dm0755 %{SOURCE6} %{buildroot}%{_libexecdir}/demesne-shared-folder-check
install -Dm0644 %{SOURCE7} %{buildroot}%{_unitdir}/demesne-shared-folder.service
install -Dm0644 %{SOURCE8} %{buildroot}%{_presetdir}/80-demesne-desktop.preset

%pre
%sysusers_create_compat %{SOURCE3}

%post
%systemd_post demesne-shared-folder.service

%preun
%systemd_preun demesne-shared-folder.service

%files
%{_libexecdir}/demesne-greeter-select
%dir %{_datadir}/demesne
%{_datadir}/demesne/greetd-initial-setup.toml
%dir %{_unitdir}/cosmic-greeter.service.d
%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
%dir %{_unitdir}/emergency.service.d
%{_unitdir}/emergency.service.d/50-demesne-recovery.conf
%dir %{_unitdir}/rescue.service.d
%{_unitdir}/rescue.service.d/50-demesne-recovery.conf
%{_sysusersdir}/demesne-initial-setup.conf
%{_tmpfilesdir}/demesne-initial-setup.conf
%{_libexecdir}/demesne-shared-folder
%{_libexecdir}/demesne-shared-folder-check
%{_unitdir}/demesne-shared-folder.service
%{_presetdir}/80-demesne-desktop.preset

%changelog
* Sun Nov 29 2026 Demesne Developers - 0.1-4
- Emergency and rescue mode open a shell even though root is locked, so a
  machine that fails to boot (e.g. a full disk) can still be repaired.

* Sun Nov 29 2026 Demesne Developers - 0.1-3
- Show the Mac's UTM shared folder as ~/Shared (9p + bindfs owner mapping)

* Sun Nov 29 2026 Demesne Developers - 0.1-2
- Start greetd directly (choose its config in ExecStartPre) so SELinux runs it
  as xdm_t; through a wrapper it stayed unconfined and user logins failed

* Sat Nov 28 2026 Demesne Developers - 0.1-1
- First boot runs COSMIC Initial Setup instead of shipping a test account
