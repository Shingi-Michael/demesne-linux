# Demesne logos: the Milky Way mark under the icon and pixmap names that
# desktops, About pages and boot tools look for. Replaces fedora-logos and
# generic-logos. Artwork comes from branding/ (see branding/palette.md).
Name:           demesne-logos
Version:        0.3
Release:        1
Summary:        Demesne logos and icons
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch

Provides:       system-logos = %{version}-%{release}
Provides:       redhat-logos = %{version}-%{release}
Conflicts:      fedora-logos
Conflicts:      generic-logos
Obsoletes:      generic-logos < 100

%description
The Demesne mark (a d whose full stop is a ringed planet, as in the Demesne
app) installed as the
distribution logo, os-release LOGO icon (demesne-logo-icon) and compatibility
names used by Fedora software.

%prep

%build

%install
B=%{_sourcedir}/branding
icons=%{buildroot}%{_datadir}/icons/hicolor
for s in 16 32 48 64 128 256 512; do
    for n in demesne-logo-icon distributor-logo fedora-logo-icon start-here; do
        install -Dm0644 $B/png/mark-$s.png $icons/${s}x${s}/apps/$n.png
    done
done
for n in demesne-logo-icon distributor-logo fedora-logo-icon start-here; do
    install -Dm0644 $B/mark.svg $icons/scalable/apps/$n.svg
done
install -Dm0644 $B/mark.svg $icons/scalable/places/start-here.svg
install -Dm0644 $B/mark-mono-black.svg $icons/symbolic/apps/demesne-logo-icon-symbolic.svg

pix=%{buildroot}%{_datadir}/pixmaps
install -Dm0644 $B/png/lockup.png $pix/demesne-logo.png
install -Dm0644 $B/png/lockup.png $pix/fedora-logo.png
install -Dm0644 $B/png/mark-48.png $pix/demesne-logo-small.png
install -Dm0644 $B/png/mark-48.png $pix/fedora-logo-small.png
install -Dm0644 $B/png/mark-mono-white-256.png $pix/system-logo-white.png
install -Dm0644 $B/mark.svg $pix/fedora-logo-sprite.svg

install -d %{buildroot}%{_datadir}/demesne/branding
cp -a $B/mark.svg $B/mark-mono-white.svg $B/mark-mono-black.svg \
      $B/lockup.svg $B/lockup-dark.svg $B/palette.md \
      %{buildroot}%{_datadir}/demesne/branding/

%files
%{_datadir}/icons/hicolor/*/apps/demesne-logo-icon*
%{_datadir}/icons/hicolor/*/apps/distributor-logo.*
%{_datadir}/icons/hicolor/*/apps/fedora-logo-icon.*
%{_datadir}/icons/hicolor/*/apps/start-here.*
%{_datadir}/icons/hicolor/scalable/places/start-here.svg
%{_datadir}/pixmaps/demesne-logo.png
%{_datadir}/pixmaps/demesne-logo-small.png
%{_datadir}/pixmaps/fedora-logo.png
%{_datadir}/pixmaps/fedora-logo-small.png
%{_datadir}/pixmaps/system-logo-white.png
%{_datadir}/pixmaps/fedora-logo-sprite.svg
%dir %{_datadir}/demesne
%{_datadir}/demesne/branding

%changelog
* Sun Nov 29 2026 Demesne Developers - 0.3-1
- Milky Way mark: the d and its ringed-planet full stop

* Sat Nov 28 2026 Demesne Developers - 0.1-1
- Heraldic mark ("modern heraldic" direction)
