# Demesne release identity. Replaces fedora-release the way Fedora remixes do
# (compare generic-release): it owns os-release and friends, provides
# system-release(45) so dnf keeps using Fedora 45 repositories, and conflicts
# with the Fedora and generic release packages.
%global fedora_release 45

Name:           demesne-release
Version:        0.3
Release:        2
Summary:        Demesne release files
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Source0:        os-release
Source1:        issue
Source2:        issue.net
Source3:        motd
Source4:        macros.dist
Source5:        20-demesne-defaults.conf
Source6:        demesne.repo
Source7:        50-demesne-root.conf

Provides:       system-release
Provides:       system-release(%{fedora_release})
Provides:       system-release(releasever) = %{fedora_release}
Provides:       base-module(platform:f%{fedora_release})
Provides:       demesne-release-identity = %{version}-%{release}

Conflicts:      fedora-release
Conflicts:      fedora-release-common
Conflicts:      fedora-release-identity
Conflicts:      generic-release
Conflicts:      generic-release-common

Requires:       fedora-repos(%{fedora_release})
Requires:       redhat-systemd-presets

%description
Release files for Demesne, a local-first Linux distribution built on Fedora:
os-release, issue, motd and the rpm dist macros.

%prep

%build

%install
install -Dm0644 %{SOURCE0} %{buildroot}%{_prefix}/lib/os-release
install -d %{buildroot}%{_sysconfdir}
ln -s ../usr/lib/os-release %{buildroot}%{_sysconfdir}/os-release

echo "Demesne release 0.3 (Milky Way)" > %{buildroot}%{_prefix}/lib/demesne-release
ln -s ../usr/lib/demesne-release %{buildroot}%{_sysconfdir}/demesne-release
for f in system-release redhat-release fedora-release; do
    ln -s demesne-release %{buildroot}%{_sysconfdir}/$f
done
echo "cpe:/o:demesne:demesne:0.3" > %{buildroot}%{_prefix}/lib/system-release-cpe
ln -s ../usr/lib/system-release-cpe %{buildroot}%{_sysconfdir}/system-release-cpe

install -Dm0644 %{SOURCE1} %{buildroot}%{_prefix}/lib/issue
install -Dm0644 %{SOURCE2} %{buildroot}%{_prefix}/lib/issue.net
ln -s ../usr/lib/issue %{buildroot}%{_sysconfdir}/issue
ln -s ../usr/lib/issue.net %{buildroot}%{_sysconfdir}/issue.net
install -d %{buildroot}%{_sysconfdir}/issue.d

# util-linux login(1) reads /usr/share/misc/motd before /etc/motd (which stays
# owned by the setup package, for local messages).
install -Dm0644 %{SOURCE3} %{buildroot}%{_datadir}/misc/motd

install -Dm0644 %{SOURCE4} %{buildroot}%{_prefix}/lib/rpm/macros.d/macros.dist
install -Dm0644 %{SOURCE5} %{buildroot}%{_datadir}/dnf5/libdnf.conf.d/20-demesne-defaults.conf
install -Dm0644 %{SOURCE6} %{buildroot}%{_sysconfdir}/yum.repos.d/demesne.repo
install -Dm0644 %{SOURCE7} %{buildroot}%{_prefix}/lib/repart.d/50-demesne-root.conf

%files
%{_prefix}/lib/os-release
%{_sysconfdir}/os-release
%{_prefix}/lib/demesne-release
%{_sysconfdir}/demesne-release
%{_sysconfdir}/system-release
%{_sysconfdir}/redhat-release
%{_sysconfdir}/fedora-release
%{_prefix}/lib/system-release-cpe
%{_sysconfdir}/system-release-cpe
%{_prefix}/lib/issue
%{_prefix}/lib/issue.net
%config(noreplace) %{_sysconfdir}/issue
%config(noreplace) %{_sysconfdir}/issue.net
%dir %{_sysconfdir}/issue.d
%{_datadir}/misc/motd
%{_prefix}/lib/rpm/macros.d/macros.dist
%{_datadir}/dnf5/libdnf.conf.d/20-demesne-defaults.conf
%config(noreplace) %{_sysconfdir}/yum.repos.d/demesne.repo
%{_prefix}/lib/repart.d/50-demesne-root.conf

%changelog
* Sun Nov 29 2026 Demesne Developers - 0.3-2
- Grow the root partition to fill the disk at boot (the image was built
  just big enough, so / filled up and dnf failed with no space left).

* Sun Nov 29 2026 Demesne Developers - 0.3-1
- Demesne 0.3 "Milky Way"

* Sun Nov 29 2026 Demesne Developers - 0.2-1
- Demesne 0.2

* Sun Nov 29 2026 Demesne Developers - 0.1-2
- Add the Demesne package repository (updates for Demesne's own packages)

* Sat Nov 28 2026 Demesne Developers - 0.1-1
- Initial release package for Demesne 0.1 "Freehold"
