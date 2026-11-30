# Patched Fedora packages

Demesne normally uses Fedora's packages unchanged. When one needs a small fix,
its patch lives here, one folder per package, and `scripts/build-overrides.sh`
rebuilds the current Fedora source RPM with the patch applied into
`mkosi.packages/` (release suffix `.demesne1`, so it wins over Fedora's build
until Fedora ships a newer release; then rebuild).

| Package | Patch | Why |
| --- | --- | --- |
| cosmic-initial-setup | `0001-screen-reader-off-by-default.patch` | Upstream turns the screen reader on when first boot starts; Demesne leaves it off (still one toggle away). |
| cosmic-greeter | `0001-demesne-milky-way-login.patch` | The Milky Way login screen: wallpaper as a band across the top, "Welcome back, <name>" and the password box on the black of space below, the d mark bottom-left and system controls (session, on-screen keyboard, accessibility, power) bottom-right. Colours and font come from the Demesne theme. |

Only the desktop image uses these, so the base-image CI does not build them;
`.github/workflows/overrides.yml` builds them on pull requests that touch this
folder, and `publish-rpms.yml` builds and publishes them from main.
Building a Rust package takes a while; run it in the builder VM:

    limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-overrides.sh
