# Demesne's dock applets (Rust, libcosmic). Built with cargo; crates are
# fetched at build time (CI builds in a Fedora container with network).
%global debug_package %{nil}

Name:           demesne-dock
Version:        0.1
Release:        2
Summary:        Demesne's agents as planets in the COSMIC dock
License:        MIT
URL:            https://github.com/Shingi-Michael/demesne-linux

BuildRequires:  cargo
BuildRequires:  rust
BuildRequires:  gcc
BuildRequires:  git-core
BuildRequires:  pkgconfig(xkbcommon)
BuildRequires:  pkgconfig(wayland-client)
BuildRequires:  pkgconfig(fontconfig)
BuildRequires:  pkgconfig(freetype2)
BuildRequires:  pkgconfig(expat)
Requires:       cosmic-panel
Requires:       demesne-engine

%description
One planet per recent chat in the Demesne engine, after a hairline that
splits them from the apps. Working: a breathing blue ring, the top bar's
light. Waiting for you: a still amber ring. Ready: plain. Asleep: dimmed.
Hover for its name, click to open it in the composer.

%prep

%build
cd %{_sourcedir}
export CARGO_HOME=%{_builddir}/cargo
cargo build --release --locked --target-dir %{_builddir}/target

%install
install -Dm0755 %{_builddir}/target/release/demesne-agent-planets %{buildroot}%{_bindir}/demesne-agent-planets
install -Dm0644 %{_sourcedir}/org.demesne.AgentPlanets.desktop %{buildroot}%{_datadir}/applications/org.demesne.AgentPlanets.desktop

%files
%{_bindir}/demesne-agent-planets
%{_datadir}/applications/org.demesne.AgentPlanets.desktop

%changelog
* Tue Dec 01 2026 Demesne Developers - 0.1-2
- Planets for the slim dock: smaller, a hairline before them, a breathing
  blue ring while working and an amber ring (not red) when waiting

* Mon Nov 30 2026 Demesne Developers - 0.1-1
- Agents as planets in the dock.
