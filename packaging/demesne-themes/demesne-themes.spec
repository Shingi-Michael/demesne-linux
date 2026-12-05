# Demesne themes: data-only theme files, their wallpapers and boot splashes.
# `demesne theme set <name>` (demesne-cli) applies a theme.
Name:           demesne-themes
Version:        0.3
Release:        21
Summary:        Demesne themes: Milky Way Night, Milky Way Dawn and Graphite
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros

Source0:        plymouth.script.in
Source1:        demesne-apply-cosmic-theme
Source2:        demesne-greeter-wallpaper.tmpfiles
Source3:        demesne-apply-cosmic-dock
Source4:        demesne-apply-cosmic-desktop
Source5:        demesne-prompt.sh
Source6:        demesne_theme.py

Requires:       plymouth-plugin-script
# The interface font of the Milky Way look (as in the Demesne app).
Requires:       rsms-inter-fonts
Requires(post): plymouth-scripts
# The terminal's font in the Milky Way look (Noto Sans Mono without it).
Recommends:     jetbrains-mono-fonts-all
# Our wallpapers take over the distribution-default wallpaper paths that
# cosmic-bg (and the COSMIC greeter) point at.
Provides:       desktop-backgrounds-compat = 46
Provides:       system-backgrounds-compat = 46
Obsoletes:      desktop-backgrounds-compat < 46

%description
Demesne's Milky Way themes, matching the Demesne app: the black of space,
starlight text and a cool blue accent. Each theme is one data file
(/usr/share/demesne/themes/<name>/theme.toml) with its wallpaper and a
matching Plymouth boot splash. Milky Way Night is the default; Graphite is
a neutral dark with the same blue accent.

%prep

%build

%install
B=%{_sourcedir}/branding
for t in milky-way-night milky-way-dawn graphite; do
    d=%{buildroot}%{_datadir}/demesne/themes/$t
    install -Dm0644 %{_sourcedir}/themes/$t/theme.toml $d/theme.toml
done
# Graphite's wallpaper is one flat colour (PNG only: nothing points COSMIC's
# .jxl defaults at it).
d=%{buildroot}%{_datadir}/demesne/themes/graphite
install -m0644 $B/wallpapers/demesne-graphite.png $d/wallpaper.png
install -m0644 $B/wallpapers/demesne-graphite-blur.png $d/wallpaper-blur.png
for v in night:dark dawn:light; do
    d=%{buildroot}%{_datadir}/demesne/themes/milky-way-${v%%:*}
    install -m0644 $B/wallpapers/demesne-${v#*:}.jxl $d/wallpaper.jxl
    install -m0644 $B/wallpapers/demesne-${v#*:}.png $d/wallpaper.png
    install -m0644 $B/wallpapers/demesne-${v#*:}-blur.png $d/wallpaper-blur.png
done
# Old theme names (0.2) are mapped by `demesne theme`, not by symlinks here:
# rpm can't turn 0.2's heraldic-* directories into symlinks on upgrade.

bg=%{buildroot}%{_datadir}/backgrounds
install -d $bg/images
ln -s ../demesne/themes/milky-way-dawn/wallpaper.jxl $bg/default.jxl
ln -s ../demesne/themes/milky-way-night/wallpaper.jxl $bg/default-dark.jxl
ln -s ../../demesne/themes/milky-way-dawn/wallpaper.jxl $bg/images/default.jxl
ln -s ../../demesne/themes/milky-way-night/wallpaper.jxl $bg/images/default-dark.jxl

# One Plymouth theme per Demesne theme (colours can't be read at boot). The
# images are branding/generate.py's: the theme's blurred backdrop (as the lock
# and sign-in screens draw it), the mark, its line of light and the disk sheet.
mk_ply() {
    name=$1 bg=$2 sfx=$3
    d=%{buildroot}%{_datadir}/plymouth/themes/$name
    install -d $d
    sed -e "s/@BG@/$bg/" %{SOURCE0} > $d/$name.script
    cat > $d/$name.plymouth <<PLY
[Plymouth Theme]
Name=$name
Description=Demesne boot splash
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/$name
ScriptFile=/usr/share/plymouth/themes/$name/$name.script
PLY
    install -m0644 $B/plymouth/backdrop$sfx.png $d/backdrop.png
    for f in mark track sweep sheet bullet; do
        install -m0644 $B/plymouth/$f.png $d/$f.png
    done
}
mk_ply demesne-milky-way-night "0.031, 0.035, 0.051" ""
mk_ply demesne-milky-way-dawn  "0.031, 0.035, 0.051" "-dawn"

install -Dm0755 %{SOURCE1} %{buildroot}%{_libexecdir}/demesne-apply-cosmic-theme
install -Dm0644 %{SOURCE2} %{buildroot}%{_tmpfilesdir}/demesne-greeter-wallpaper.conf
install -Dm0755 %{SOURCE3} %{buildroot}%{_libexecdir}/demesne-apply-cosmic-dock
install -Dm0755 %{SOURCE4} %{buildroot}%{_libexecdir}/demesne-apply-cosmic-desktop
install -Dm0644 %{SOURCE5} %{buildroot}%{_sysconfdir}/profile.d/demesne-prompt.sh
# The theme Demesne's own windows wear (composer, search, Point, Monitor).
install -Dm0644 %{SOURCE6} %{buildroot}%{_datadir}/demesne/python/demesne_theme.py
# Demesne app, folder and file icons; interface icons fall back to COSMIC's.
install -d %{buildroot}%{_datadir}/icons
cp -a %{_sourcedir}/icons/Demesne %{buildroot}%{_datadir}/icons/
# COSMIC theme (computed + builder) that demesne-apply-cosmic-theme installs.
install -d %{buildroot}%{_datadir}/demesne
cp -a %{_sourcedir}/cosmic %{buildroot}%{_datadir}/demesne/
# Milky Way Night, Dawn and Graphite as COSMIC theme bundles, so Settings >
# Appearance shows them by name (with the wallpaper) and can always go back to
# them. Graphite's computed theme is only a bundle (cosmic-graphite/), never
# the system default.
for v in milky-way-night:cosmic:Dark milky-way-dawn:cosmic:Light graphite:cosmic-graphite:Dark; do
    # (No ${v%%:*} here: RPM turns %% into %.)
    IFS=: read -r slug src mode <<< "$v"
    b=%{buildroot}%{_datadir}/cosmic/com.system76.CosmicThemeBundle.$slug
    install -d $b.Theme $b.Builder $b.Background/v1
    cp -a %{_sourcedir}/$src/com.system76.CosmicTheme.$mode/v2 $b.Theme/
    cp -a %{_sourcedir}/$src/com.system76.CosmicTheme.$mode.Builder/v2 $b.Builder/
    cat > $b.Background/v1/all <<RON
(
    output: "all",
    source: Path("%{_datadir}/demesne/themes/$slug/wallpaper.png"),
    filter_by_theme: false,
    rotation_frequency: 3600,
    transition_duration: 500,
    filter_method: Lanczos,
    scaling_mode: Zoom,
    sampling_method: Alphanumeric,
)
RON
    printf 'true' > $b.Background/v1/same-on-all
done

%post
plymouth-set-default-theme demesne-milky-way-night || :
%{_libexecdir}/demesne-apply-cosmic-dock || :
%{_libexecdir}/demesne-apply-cosmic-desktop || :
touch --no-create %{_datadir}/icons/Demesne &>/dev/null || :

%posttrans
gtk-update-icon-cache %{_datadir}/icons/Demesne &>/dev/null || :

%triggerin -- cosmic-settings cosmic-bg cosmic-panel cosmic-applets
%{_libexecdir}/demesne-apply-cosmic-theme || :
%{_libexecdir}/demesne-apply-cosmic-dock || :
%{_libexecdir}/demesne-apply-cosmic-desktop || :

# The terminal picks JetBrains Mono once it's installed.
%triggerin -- cosmic-term jetbrains-mono-fonts-all
%{_libexecdir}/demesne-apply-cosmic-desktop || :

%files
%{_datadir}/demesne/themes
%{_datadir}/backgrounds/default.jxl
%{_datadir}/backgrounds/default-dark.jxl
%dir %{_datadir}/backgrounds/images
%{_datadir}/backgrounds/images/default.jxl
%{_datadir}/backgrounds/images/default-dark.jxl
%{_datadir}/demesne/cosmic
%{_datadir}/plymouth/themes/demesne-milky-way-night
%{_datadir}/plymouth/themes/demesne-milky-way-dawn
%{_libexecdir}/demesne-apply-cosmic-theme
%{_libexecdir}/demesne-apply-cosmic-dock
%{_libexecdir}/demesne-apply-cosmic-desktop
%config(noreplace) %{_sysconfdir}/profile.d/demesne-prompt.sh
%{_datadir}/cosmic/com.system76.CosmicThemeBundle.milky-way-*
%{_datadir}/cosmic/com.system76.CosmicThemeBundle.graphite.*
%dir %{_datadir}/demesne/python
%{_datadir}/demesne/python/demesne_theme.py
%{_datadir}/icons/Demesne
%{_tmpfilesdir}/demesne-greeter-wallpaper.conf

%changelog
* Sat Dec 05 2026 Demesne Developers - 0.3-21
- Graphite: a neutral dark theme with Milky Way's blue accent, a flat
  #181818 wallpaper and a Settings > Appearance bundle
- demesne_theme.py: the theme Demesne's own windows wear (Night's colours
  swapped for a dark theme's [shell] table), shared by the shell apps

* Sat Dec 05 2026 Demesne Developers - 0.3-20
- Terminal: no line under a command that changed files; the next prompt
  shows a small grey "3 changed · undo" at its right end instead. A failed
  command's line is shorter ("✕ Failed · why").

* Thu Dec 03 2026 Demesne Developers - 0.3-19
- Dock: Agents is no longer pinned (agents are set up in Settings)

* Thu Dec 03 2026 Demesne Developers - 0.3-18
- Dock: apps only. The agent planets are gone from it; the top bar's middle
  island shows what the agent is doing

* Thu Dec 03 2026 Demesne Developers - 0.3-17
- Shell: ask opens the composer marked "in Terminal" with the folder

* Tue Dec 01 2026 Demesne Developers - 0.3-16
- Glass windows: COSMIC frosts every window's title bar and backdrop
  (frosted_windows), while lists, cards and the terminal stay solid and
  maximised windows go solid; 14 px corners and the quiet focus outline stay

* Tue Dec 01 2026 Demesne Developers - 0.3-15
- The top bar's right island is Demesne's quick settings (demesne-quick)
  instead of COSMIC's separate sound, network, battery, notifications and
  power applets; notification toasts come from the top right

* Tue Dec 01 2026 Demesne Developers - 0.3-14
- The top bar as three glass islands 8 px under the screen edge: the d. mark
  and workspaces, the Demesne pulse (the time, or the running agent) in the
  middle, and sound, network, battery, notifications and power

* Tue Dec 01 2026 Demesne Developers - 0.3-13
- A softly blurred copy of each Milky Way wallpaper (wallpaper-blur.png) for
  the lock and sign-in screens, which draw it under their glass

* Tue Dec 01 2026 Demesne Developers - 0.3-12
- Terminal: "demesne-linux main ›" prompt and one quiet line under a command
  when it helps (Failed · Ask why, Changed N files · Show diff · Undo,
  Done in 4m); "? text" asks Demesne; why / undo / changes commands

* Tue Dec 01 2026 Demesne Developers - 0.3-11
- Dock: the slim capsule (52 px instead of 58, size S, fully round at 26 px,
  islands' glass) to sit with the top bar's islands

* Tue Dec 01 2026 Demesne Developers - 0.3-10
- Boot splash, "Same room": the sign-in screen with nothing on it yet (the
  same blurred, darkened wallpaper, the mark and a short sweeping line of
  light), so sign-in arrives without the background changing; the disk
  password asks in the sign-in screen's glass sheet

* Tue Dec 01 2026 Demesne Developers - 0.3-8
- Plain, familiar app icons: a rounded square in each app's colour with a
  simple white drawing, for 23 apps and their common aliases (the composer
  keeps the d mark tile); blue folders and white file pages to match

* Mon Nov 30 2026 Demesne Developers - 0.3-7
- The rest of the desktop in the Milky Way look: a new boot splash (the
  planet's lit edge rising under twinkling stars, a glass unlock box), a slim
  glass top bar with a constellation app button and "Monday · 6:59 PM",
  Milky Way Night and Dawn as Settings theme bundles, 10-12 px corners and a
  quiet focus outline, the terminal's colours and JetBrains Mono by default,
  and Demesne folder, file-type and app icons
- A "~/Work ›" shell prompt in the theme's colours (/etc/profile.d)

* Mon Nov 30 2026 Demesne Developers - 0.3-6
- Dock: the d mark opens the composer, and your agents follow the apps as
  planets (demesne-dock)

* Sun Nov 29 2026 Demesne Developers - 0.3-5
- Ship COSMIC's computed theme, not only the builder: the accent, lock
  screen, blur flags and icon theme were still stock (cyan) until Settings
  re-applied the theme. Inter is now the interface font.

* Sun Nov 29 2026 Demesne Developers - 0.3-4
- Dock hides like the Mac dock: it slides away when a window covers it and
  returns when the pointer reaches the bottom edge; windows get full height.

* Sun Nov 29 2026 Demesne Developers - 0.3-3
- Glass dock: one floating see-through capsule that COSMIC blurs, with a
  hairline rim; the d mark opens the launcher, pinned apps as line icons
  (new Demesne icon theme over COSMIC's); blur on for panel popups and the launcher

* Sun Nov 29 2026 Demesne Developers - 0.3-2
- Drop the heraldic-* alias symlinks: they made the upgrade from 0.2 fail
  (a directory can't become a symlink); demesne-theme maps the old names

* Sun Nov 29 2026 Demesne Developers - 0.3-1
- Milky Way: Night and Dawn themes in the Demesne app's palette, its night and
  dawn wallpapers, the d-and-ringed-planet boot splash; Inter as the UI font

* Sun Nov 29 2026 Demesne Developers - 0.2-3
- Don't write through hard-linked COSMIC defaults (all keys became Gules)

* Sun Nov 29 2026 Demesne Developers - 0.2-2
- Greeter and desktop default wallpaper: Heraldic PNGs (the greeter can't read .jxl)

* Sun Nov 29 2026 Demesne Developers - 0.2-1
- Heraldic Dark and Heraldic Light themes, wallpapers and boot splashes
