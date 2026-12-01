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
| cosmic-greeter | `0001-demesne-milky-way-login.patch` | The sign-in screen as part of the desktop: the wallpaper's blurred copy (`<name>-blur.png` beside it, when the theme ships one) under the overview's veil, the Islands top bar (d mark, date and time, status), one glass sheet with your planet, "Welcome back, <name>", the date and a pill password field, and a glass shelf in the dock's spot with session, on-screen keyboard, accessibility and power. Adds `src/demesne.rs`, the glass pieces both screens share. |
| cosmic-greeter | `0002-demesne-milky-way-lock.patch` | The lock screen in the same layout: lock icon, date and time in the middle island, "Locked since <time>" in the sheet, and your running agents on the shelf (asked from the Demesne engine every 4 s). An agent's ask shows as the slim ask pill in the sheet and an amber middle island, without the command and without Allow until you unlock. |
| cosmic-app-library | `0001-demesne-ask-or-open.patch` | The app library as one glass sheet under the top bar ("Ask or open"): a field that opens apps or asks Demesne, the dock's pinned apps, every app A to Z in a hairline box (no folders), results as rows, and an "Ask Demesne" row that hands the text to `demesne-composer --ask`. Written against COSMIC epoch-1.12.0. |
| cosmic-notifications | `0001-demesne-milky-way-cards.patch` | Notifications as Demesne cards, like the composer's: 340 px wide with 12 px corners, the app on a header row over a hairline, then the summary in semibold over the body. |
| cosmic-files | `0001-demesne-who-touched-it.patch` | Files knows who touched what (design/files, direction A): no side panel (places are chips under the header), a "Changed by" column ("You", or the agent with an accent edge on the row and Undo for that file), and a strip above the list while an agent works in the folder (Pause) or after it changed files there (Review, Undo all). Reads `demesne ledger --tsv` and `demesne agent ps --tsv`; stays plain COSMIC Files without them. Written against COSMIC epoch-1.12.0. |

Only the desktop image uses these, so the base-image CI does not build them;
`.github/workflows/overrides.yml` builds them on pull requests that touch this
folder, and `publish-rpms.yml` builds and publishes them from main.
Building a Rust package takes a while; run it in the builder VM:

    limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-overrides.sh
