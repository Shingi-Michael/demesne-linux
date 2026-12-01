# Patched Fedora packages

Demesne normally uses Fedora's packages unchanged. When one needs a small fix,
its patch lives here, one folder per package, and `scripts/build-overrides.sh`
rebuilds the current Fedora source RPM with the patch applied into
`mkosi.packages/` (release suffix `.demesne1`, so it wins over Fedora's build
until Fedora ships a newer release; then rebuild). When a package's patches
change, bump the number in `overrides/<package>/RELEASE` (`.demesne2`, …) so
installed systems pick up the new build.

| Package | Patch | Why |
| --- | --- | --- |
| cosmic-initial-setup | `0001-screen-reader-off-by-default.patch` | Upstream turns the screen reader on when first boot starts; Demesne leaves it off (still one toggle away). |
| cosmic-greeter | `0001-demesne-milky-way-login.patch` | The Milky Way login screen: wallpaper as a band across the top, "Welcome back, <name>" and the password box on the black of space below, the d mark bottom-left and system controls (session, on-screen keyboard, accessibility, power) bottom-right. Colours and font come from the Demesne theme. |
| cosmic-greeter | `0002-demesne-milky-way-lock.patch` | The lock screen in the same layout: the wallpaper band, "Locked · date · time", "Welcome back, <name>" and the password box, the d mark bottom-left, on-screen keyboard and suspend bottom-right. |
| cosmic-notifications | `0001-demesne-milky-way-cards.patch` | Notifications as Demesne cards, like the composer's: 340 px wide with 12 px corners, the app on a header row over a hairline, then the summary in semibold over the body. |
| cosmic-settings | `0001-demesne-front-page.patch` | Settings as Demesne's front page: no side panel; an ask field (a setting's name opens it, a sentence goes to the composer), a Demesne card (release, model, agents running, sandbox), then the pages in four groups (Demesne, Look, This computer, System) as hairline rows. Every page opens as one centred column with a back button. Adds Demesne's own pages: Models & providers, Composer, Trust & safety (sandbox, what each agent can reach, undo snapshots) and Ledger, which read `demesne-settings-info` and act through `demesne-providers`, `demesne undo` and `demesne charter`. |

Only the desktop image uses these, so the base-image CI does not build them;
`.github/workflows/overrides.yml` builds them on pull requests that touch this
folder, and `publish-rpms.yml` builds and publishes them from main.
Building a Rust package takes a while; run it in the builder VM:

    limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-overrides.sh
