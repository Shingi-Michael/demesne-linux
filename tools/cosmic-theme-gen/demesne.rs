use cosmic_config::{Config, CosmicConfigEntry};
use cosmic_theme::palette::{Srgb, Srgba};
use cosmic_theme::*;

fn rgb(r: f32, g: f32, b: f32) -> Option<Srgb> { Some(Srgb::new(r, g, b)) }

fn main() {
    for dark in [true, false] {
        let mut b = if dark { ThemeBuilder::dark() } else { ThemeBuilder::light() };
        if dark {
            b.accent = rgb(0.561, 0.690, 0.984);
            b.bg_color = Some(Srgba::new(0.031, 0.035, 0.051, 1.0));
            b.destructive = rgb(0.937, 0.545, 0.545);
            b.success = rgb(0.443, 0.788, 0.580);
            b.warning = rgb(0.906, 0.725, 0.416);
            b.text_tint = rgb(0.863, 0.871, 0.886);
        } else {
            b.accent = rgb(0.188, 0.329, 0.753);
            b.bg_color = Some(Srgba::new(0.969, 0.969, 0.988, 1.0));
            b.destructive = rgb(0.702, 0.188, 0.165);
            b.success = rgb(0.086, 0.416, 0.247);
            b.warning = rgb(0.522, 0.329, 0.000);
            b.text_tint = rgb(0.141, 0.157, 0.227);
        }
        b.frosted = BlurStrength::Medium;
        // Glass windows: the title bar and window backdrop are frosted, lists,
        // cards and the terminal stay solid; maximised windows go solid.
        b.frosted_windows = true;
        b.frosted_maximized_apps = false;
        b.frosted_panel = true;
        b.frosted_applets = true;
        b.frosted_system_interface = true;
        b.icon_theme = "Demesne".into();
        b.font.family = "Inter".into();
        let b2 = b.clone();
        let theme = b.build();
        let (tid, bid) = if dark { (DARK_THEME_ID, DARK_THEME_BUILDER_ID) } else { (LIGHT_THEME_ID, LIGHT_THEME_BUILDER_ID) };
        let c = Config::new(tid, Theme::VERSION).unwrap();
        theme.write_entry(&c).unwrap();
        let c = Config::new(bid, ThemeBuilder::VERSION).unwrap();
        b2.write_entry(&c).unwrap();
    }
}
