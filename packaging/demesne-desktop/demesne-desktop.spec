# Demesne desktop integration: first-boot account creation with COSMIC Initial
# Setup, the heraldic wallpapers and COSMIC palette, and the Plymouth splash.
Name:           demesne-desktop
Version:        0.1
Release:        1
Summary:        Demesne desktop defaults, look and first-boot setup
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Source0:        demesne-greeter-start
Source1:        greetd-initial-setup.toml
Source2:        cosmic-greeter-demesne.conf
Source3:        demesne-initial-setup.sysusers
Source4:        demesne-initial-setup.tmpfiles
Source5:        demesne.plymouth
Source6:        demesne.script
Source7:        demesne-apply-cosmic-theme

BuildRequires:  systemd-rpm-macros
Requires:       cosmic-greeter
Requires:       cosmic-initial-setup
Requires:       greetd
Requires:       accountsservice
Requires:       dbus-daemon
Requires:       plymouth-plugin-script
Requires(post): plymouth-scripts

# Our wallpapers take over the distribution-default wallpaper paths that
# cosmic-bg (and other desktops) point at.
Provides:       desktop-backgrounds-compat = 46
Provides:       system-backgrounds-compat = 46
Obsoletes:      desktop-backgrounds-compat < 46
%{?sysusers_requires_compat}

%description
First boot on the Demesne desktop runs COSMIC Initial Setup to create your
account (no default passwords), then the COSMIC greeter takes over. Also sets
the Demesne wallpapers, COSMIC accent colours and the Plymouth boot splash.

%prep

%build

%install
install -Dm0755 %{SOURCE0} %{buildroot}%{_libexecdir}/demesne-greeter-start
install -Dm0644 %{SOURCE1} %{buildroot}%{_datadir}/demesne/greetd-initial-setup.toml
install -Dm0644 %{SOURCE2} %{buildroot}%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
install -Dm0644 %{SOURCE3} %{buildroot}%{_sysusersdir}/demesne-initial-setup.conf
install -Dm0644 %{SOURCE4} %{buildroot}%{_tmpfilesdir}/demesne-initial-setup.conf

B=%{_sourcedir}/branding
bg=%{buildroot}%{_datadir}/backgrounds
install -d $bg/demesne $bg/images
for v in dark light; do
    install -m0644 $B/wallpapers/demesne-$v.jxl $B/wallpapers/demesne-$v.png $B/wallpapers/demesne-$v.svg $bg/demesne/
done
ln -s demesne/demesne-light.jxl $bg/default.jxl
ln -s demesne/demesne-dark.jxl  $bg/default-dark.jxl
ln -s ../demesne/demesne-light.jxl $bg/images/default.jxl
ln -s ../demesne/demesne-dark.jxl  $bg/images/default-dark.jxl

ply=%{buildroot}%{_datadir}/plymouth/themes/demesne
install -Dm0644 %{SOURCE5} $ply/demesne.plymouth
install -Dm0644 %{SOURCE6} $ply/demesne.script
install -m0644 $B/plymouth/mark.png $B/plymouth/bar.png $B/plymouth/track.png $ply/

install -Dm0755 %{SOURCE7} %{buildroot}%{_libexecdir}/demesne-apply-cosmic-theme

%pre
%sysusers_create_compat %{SOURCE3}

%post
plymouth-set-default-theme demesne || :

%triggerin -- cosmic-settings
%{_libexecdir}/demesne-apply-cosmic-theme || :

%files
%{_libexecdir}/demesne-greeter-start
%dir %{_datadir}/demesne
%{_datadir}/demesne/greetd-initial-setup.toml
%dir %{_unitdir}/cosmic-greeter.service.d
%{_unitdir}/cosmic-greeter.service.d/50-demesne.conf
%{_sysusersdir}/demesne-initial-setup.conf
%{_tmpfilesdir}/demesne-initial-setup.conf
%{_libexecdir}/demesne-apply-cosmic-theme
%{_datadir}/backgrounds/demesne
%{_datadir}/backgrounds/default.jxl
%{_datadir}/backgrounds/default-dark.jxl
%dir %{_datadir}/backgrounds/images
%{_datadir}/backgrounds/images/default.jxl
%{_datadir}/backgrounds/images/default-dark.jxl
%{_datadir}/plymouth/themes/demesne

%changelog
* Sat Nov 28 2026 Demesne Developers - 0.1-1
- First boot runs COSMIC Initial Setup instead of shipping a test account
- Heraldic wallpapers, COSMIC palette and Plymouth splash
