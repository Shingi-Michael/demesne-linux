# Demesne themes: data-only theme files, their wallpapers and boot splashes.
# `demesne theme set <name>` (demesne-cli) applies a theme.
Name:           demesne-themes
Version:        0.2
Release:        3
Summary:        Demesne themes: Heraldic Dark and Heraldic Light
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros

Source0:        plymouth.script.in
Source1:        demesne-apply-cosmic-theme
Source2:        demesne-greeter-wallpaper.tmpfiles

Requires:       plymouth-plugin-script
Requires(post): plymouth-scripts
# Our wallpapers take over the distribution-default wallpaper paths that
# cosmic-bg (and the COSMIC greeter) point at.
Provides:       desktop-backgrounds-compat = 46
Provides:       system-backgrounds-compat = 46
Obsoletes:      desktop-backgrounds-compat < 46

%description
Demesne's "modern heraldic" themes. Each theme is one data file
(/usr/share/demesne/themes/<name>/theme.toml) with its wallpaper and a
matching Plymouth boot splash. Heraldic Dark is the default.

%prep

%build

%install
B=%{_sourcedir}/branding
for t in heraldic-dark heraldic-light; do
    d=%{buildroot}%{_datadir}/demesne/themes/$t
    install -Dm0644 %{_sourcedir}/themes/$t/theme.toml $d/theme.toml
done
for v in dark light; do
    d=%{buildroot}%{_datadir}/demesne/themes/heraldic-$v
    install -m0644 $B/wallpapers/demesne-$v.jxl $d/wallpaper.jxl
    install -m0644 $B/wallpapers/demesne-$v.png $d/wallpaper.png
done

bg=%{buildroot}%{_datadir}/backgrounds
install -d $bg/images
ln -s ../demesne/themes/heraldic-light/wallpaper.jxl $bg/default.jxl
ln -s ../demesne/themes/heraldic-dark/wallpaper.jxl  $bg/default-dark.jxl
ln -s ../../demesne/themes/heraldic-light/wallpaper.jxl $bg/images/default.jxl
ln -s ../../demesne/themes/heraldic-dark/wallpaper.jxl  $bg/images/default-dark.jxl

# One Plymouth theme per Demesne theme (colours can't be read at boot).
mk_ply() {
    name=$1 bg=$2 fg=$3 bar=$4
    d=%{buildroot}%{_datadir}/plymouth/themes/$name
    install -d $d
    sed -e "s/@BG@/$bg/" -e "s/@FG@/$fg/" %{SOURCE0} > $d/$name.script
    cat > $d/$name.plymouth <<PLY
[Plymouth Theme]
Name=$name
Description=Demesne boot splash
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/$name
ScriptFile=/usr/share/plymouth/themes/$name/$name.script
PLY
    install -m0644 $B/plymouth/mark.png $B/plymouth/track.png $d/
    install -m0644 $B/plymouth/$bar $d/bar.png
}
mk_ply demesne-heraldic-dark  "0.086, 0.094, 0.110" "0.95, 0.92, 0.87" bar.png
mk_ply demesne-heraldic-light "0.949, 0.922, 0.867" "0.09, 0.09, 0.11" bar-vert.png

install -Dm0755 %{SOURCE1} %{buildroot}%{_libexecdir}/demesne-apply-cosmic-theme
install -Dm0644 %{SOURCE2} %{buildroot}%{_tmpfilesdir}/demesne-greeter-wallpaper.conf

%post
plymouth-set-default-theme demesne-heraldic-dark || :

%triggerin -- cosmic-settings cosmic-bg
%{_libexecdir}/demesne-apply-cosmic-theme || :

%files
%{_datadir}/demesne/themes
%{_datadir}/backgrounds/default.jxl
%{_datadir}/backgrounds/default-dark.jxl
%dir %{_datadir}/backgrounds/images
%{_datadir}/backgrounds/images/default.jxl
%{_datadir}/backgrounds/images/default-dark.jxl
%{_datadir}/plymouth/themes/demesne-heraldic-dark
%{_datadir}/plymouth/themes/demesne-heraldic-light
%{_libexecdir}/demesne-apply-cosmic-theme
%{_tmpfilesdir}/demesne-greeter-wallpaper.conf

%changelog
* Sun Nov 29 2026 Demesne Developers - 0.2-3
- Don't write through hard-linked COSMIC defaults (all keys became Gules)

* Sun Nov 29 2026 Demesne Developers - 0.2-2
- Greeter and desktop default wallpaper: Heraldic PNGs (the greeter can't read .jxl)

* Sun Nov 29 2026 Demesne Developers - 0.2-1
- Heraldic Dark and Heraldic Light themes, wallpapers and boot splashes
