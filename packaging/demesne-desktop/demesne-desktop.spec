# Demesne desktop integration: first-boot account creation with COSMIC Initial Setup.
Name:           demesne-desktop
Version:        0.1
Release:        1
Summary:        Demesne desktop defaults and first-boot setup
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Source0:        demesne-greeter-start
Source1:        greetd-initial-setup.toml
Source2:        cosmic-greeter-demesne.conf
Source3:        demesne-initial-setup.sysusers
Source4:        demesne-initial-setup.tmpfiles

BuildRequires:  systemd-rpm-macros
Requires:       cosmic-greeter
Requires:       cosmic-initial-setup
Requires:       greetd
Requires:       accountsservice
Requires:       dbus-daemon
%{?sysusers_requires_compat}

%description
First boot on the Demesne desktop runs COSMIC Initial Setup to create your
account (no default passwords), then the COSMIC greeter takes over.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_libexecdir}/demesne-greeter-start
install -Dm0644 %{SOURCE1} %{buildroot}%{_datadir}/demesne/greetd-initial-setup.toml
install -Dm0644 %{SOURCE2} %{buildroot}%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
install -Dm0644 %{SOURCE3} %{buildroot}%{_sysusersdir}/demesne-initial-setup.conf
install -Dm0644 %{SOURCE4} %{buildroot}%{_tmpfilesdir}/demesne-initial-setup.conf

%pre
%sysusers_create_compat %{SOURCE3}

%files
%{_libexecdir}/demesne-greeter-start
%dir %{_datadir}/demesne
%{_datadir}/demesne/greetd-initial-setup.toml
%dir %{_unitdir}/cosmic-greeter.service.d
%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
%{_sysusersdir}/demesne-initial-setup.conf
%{_tmpfilesdir}/demesne-initial-setup.conf

%changelog
* Sat Nov 28 2026 Demesne Developers - 0.1-1
- First boot runs COSMIC Initial Setup instead of shipping a test account
