#!/usr/bin/env sh
# Try Demesne's look on the running desktop at once, straight from this repo,
# before any package is built. Run it inside the VM (no sudo):
#
#   sh ~/Projects/demesne/scripts/try-look.sh          # apply the dock, glass and icons
#   sh ~/Projects/demesne/scripts/try-look.sh --undo   # back to the installed packages
#
# It writes only your own settings (~/.config/cosmic) and icons
# (~/.local/share/icons/Demesne); COSMIC picks them up live. Once a change
# ships in a package, --undo hands over to the packaged defaults.
set -eu
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CFG="${XDG_CONFIG_HOME:-$HOME/.config}/cosmic"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons"
# The settings try-look writes, so --undo removes exactly those.
KEYS="com.system76.CosmicPanel.Dock/v1/plugins_center com.system76.CosmicPanel.Dock/v1/anchor_gap
com.system76.CosmicPanel.Dock/v1/expand_to_edges com.system76.CosmicPanel.Dock/v1/background
com.system76.CosmicPanel.Dock/v1/opacity com.system76.CosmicPanel.Dock/v1/border_radius_override
com.system76.CosmicPanel.Dock/v1/border_width com.system76.CosmicPanel.Dock/v1/padding_override
com.system76.CosmicPanel.Dock/v1/spacing com.system76.CosmicPanel.Dock/v1/margin
com.system76.CosmicPanel.Dock/v1/exclusive_zone com.system76.CosmicPanel.Dock/v1/autohide
com.system76.CosmicPanel.Dock/v1/autohide_behavior
com.system76.CosmicAppList/v1/favorites com.system76.CosmicTk/v1/icon_theme
com.system76.CosmicPanel.Panel/v1/anchor_gap com.system76.CosmicPanel.Panel/v1/expand_to_edges
com.system76.CosmicPanel.Panel/v1/background com.system76.CosmicPanel.Panel/v1/opacity
com.system76.CosmicPanel.Panel/v1/size com.system76.CosmicPanel.Panel/v1/padding_override
com.system76.CosmicPanel.Panel/v1/spacing com.system76.CosmicPanel.Panel/v1/border_radius_override
com.system76.CosmicPanel.Panel/v1/border_width com.system76.CosmicPanel.Panel/v1/plugins_wings
com.system76.CosmicPanel.Panel/v1/plugins_center com.system76.CosmicPanelButton/v1/configs
com.system76.CosmicAppletTime/v1/format_strftime"
for k in color_schemes_dark color_schemes_light syntax_theme_dark syntax_theme_light font_name font_size use_bright_bold; do
    KEYS="$KEYS com.system76.CosmicTerm/v1/$k"
done
for t in Dark Light; do
    for k in frosted frosted_panel frosted_applets frosted_system_interface icon_theme; do
        KEYS="$KEYS com.system76.CosmicTheme.$t.Builder/v2/$k"
    done
    # Glass windows: COSMIC reads the flag from the computed theme too.
    KEYS="$KEYS com.system76.CosmicTheme.$t.Builder/v2/frosted_windows com.system76.CosmicTheme.$t/v2/frosted_windows"
done

if [ "${1:-}" = "--undo" ]; then
    for k in $KEYS; do rm -f "$CFG/$k"; done
    rm -rf "$ICONS/Demesne"
    echo "Back to the installed look."
    exit 0
fi

mkdir -p "$ICONS"
rm -rf "$ICONS/Demesne"
cp -a "$REPO/packaging/demesne-themes/icons/Demesne" "$ICONS/"
DEMESNE_COSMIC_DIR="$CFG" sh "$REPO/packaging/demesne-themes/demesne-apply-cosmic-dock"
DEMESNE_COSMIC_DIR="$CFG" sh "$REPO/packaging/demesne-themes/demesne-apply-cosmic-desktop"
for t in Dark Light; do
    for d in "" .Builder; do
        mkdir -p "$CFG/com.system76.CosmicTheme.$t$d/v2"
        cp "$REPO/packaging/demesne-themes/cosmic/com.system76.CosmicTheme.$t$d/v2/frosted_windows" \
            "$CFG/com.system76.CosmicTheme.$t$d/v2/frosted_windows"
    done
done
echo "Applied the dock, glass windows and icons from $REPO."
echo "If the dock doesn't change within a few seconds: log out and back in. Undo: $0 --undo"
