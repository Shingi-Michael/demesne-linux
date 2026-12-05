//! Which dark look the desktop wears, for the colours these applets draw
//! themselves. Most of what they draw comes from COSMIC's theme, which a
//! theme already changes; this covers the few Milky Way Night greys written
//! here (text greys, the ask pop-up's glass). Graphite, the neutral dark,
//! swaps them for its own, as demesne_theme.py does for the Python windows.

use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

const DARK_BG: &str = "com.system76.CosmicTheme.Dark.Builder/v2/bg_color";

static GRAPHITE: AtomicBool = AtomicBool::new(false);
static CHECKED: AtomicU64 = AtomicU64::new(0);

fn read_graphite() -> bool {
    let base = std::env::var("XDG_CONFIG_HOME")
        .unwrap_or_else(|_| format!("{}/.config", std::env::var("HOME").unwrap_or_default()));
    std::fs::read_to_string(format!("{base}/cosmic/{DARK_BG}"))
        // Settings writes Some("#181818FF"); `demesne theme set`, Some((red: 0.0941, ...)).
        .map(|c| c.to_uppercase().contains("#181818") || c.matches("0.0941").count() >= 3)
        .unwrap_or(false)
}

/// The dark look is Graphite (its #181818 background), not Milky Way Night.
/// Read from COSMIC's config at most every two seconds.
pub fn graphite() -> bool {
    let now = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    let last = CHECKED.load(Ordering::Relaxed);
    if last == 0 || now.saturating_sub(last) >= 2 {
        CHECKED.store(now.max(1), Ordering::Relaxed);
        GRAPHITE.store(read_graphite(), Ordering::Relaxed);
    }
    GRAPHITE.load(Ordering::Relaxed)
}

/// A Night colour as the current look's (packaging/demesne-themes/themes/graphite/theme.toml [shell]).
pub fn tint(hex: u32) -> u32 {
    if !graphite() {
        return hex;
    }
    match hex {
        0xE8EBF4 => 0xF2F2F2, // strong
        0xB3B7BD => 0xB4B4B4, // secondary
        0x80858C => 0x949494, // muted
        0x1E212A => 0x262626, // pills and the ask pop-up's glass
        other => other,
    }
}
