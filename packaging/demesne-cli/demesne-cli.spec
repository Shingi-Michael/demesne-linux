Name:           demesne-cli
Version:        0.1
Release:        1
Summary:        The demesne command: update, snapshots, version
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch
Source0:        demesne

Requires:       dnf5
Requires:       util-linux
Recommends:     btrfs-progs

%description
One command for looking after a Demesne system. "demesne update" takes a
read-only btrfs snapshot of the system and then upgrades every package, from
Fedora and from Demesne's own repository.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_bindir}/demesne

%files
%{_bindir}/demesne

%changelog
* Sun Nov 29 2026 Demesne Developers - 0.1-1
- demesne update / snapshots / version
