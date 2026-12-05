//! The right island of Demesne's top bar: quick settings and notifications
//! in one glass sheet ("One sheet", approved 2026-12-01).
//!
//! The island shows volume, Wi-Fi, battery and a bell. A click drops the
//! sheet under it, top to bottom in the order you reach for things:
//!
//! - the date, with Settings, Lock and Power;
//! - four tiles (Wi-Fi, Bluetooth, Focus, Appearance) whose left half
//!   toggles and whose arrow opens more (the Wi-Fi list, or Settings);
//! - volume with the output device, brightness with the battery;
//! - notifications, grouped by app, with Clear.
//!
//! This island is the machine only. Everything about the agent (asks, what is
//! running, what it did) lives in the middle island's Activity sheet.
//!
//! Everything system-side goes through the usual tools (nmcli, wpctl,
//! bluetoothctl, logind, sysfs and COSMIC's own config files), so nothing
//! here needs privileges. Notifications are read by monitoring the session
//! bus for Notify calls; cosmic-notifications still draws the toasts.

use cosmic::app::{Core, Task};
use cosmic::iced::platform_specific::shell::wayland::commands::popup::destroy_popup;
use cosmic::iced::{self, window, Alignment, Background, Border, Color, Length, Rectangle, Subscription};
use cosmic::widget::{self, rectangle_tracker::*};
use cosmic::Element;
use std::collections::HashMap;
use std::process::Command;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

const APP_ID: &str = "org.demesne.Quick";

const BLUE: u32 = 0x8FB0FB;
const MUTED: u32 = 0x80858C;
const SECONDARY: u32 = 0xB3B7BD;
const STRONG: u32 = 0xE8EBF4;

const WIDTH: f32 = 412.0;

fn rgb(hex: u32) -> Color {
    Color::from_rgb8((hex >> 16) as u8, (hex >> 8) as u8, hex as u8)
}

fn rgba(hex: u32, a: f32) -> Color {
    Color { a, ..rgb(hex) }
}

fn white(a: f32) -> Color {
    Color::from_rgba(1.0, 1.0, 1.0, a)
}

fn now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

fn short(text: &str, max: usize) -> String {
    let text = text.trim();
    if text.chars().count() <= max {
        return text.to_string();
    }
    let mut out: String = text.chars().take(max.saturating_sub(1)).collect();
    out = out.trim_end().to_string();
    out.push('…');
    out
}

fn ago(t: f64) -> String {
    let s = (now() - t).max(0.0) as u64;
    match s {
        0..=59 => "now".into(),
        60..=3599 => format!("{} min", s / 60),
        3600..=86399 => format!("{} h", s / 3600),
        _ => format!("{} d", s / 86400),
    }
}

// ---- the system ------------------------------------------------------------

/// Runs a tool and returns what it printed. A tool that does not answer in
/// three seconds is stopped: `bluetoothctl show` waits for ever on a machine
/// without Bluetooth, and one stuck copy every few seconds used up the
/// applet's open files.
fn run(cmd: &str, args: &[&str]) -> Option<String> {
    use std::io::Read;
    let mut child = Command::new(cmd)
        .args(args)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::null())
        .spawn()
        .ok()?;
    // Read on another thread, so a tool that prints a lot can't fill the pipe.
    let mut stdout = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut text = String::new();
        let _ = stdout.read_to_string(&mut text);
        text
    });
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(3);
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break Some(status),
            Ok(None) if std::time::Instant::now() < deadline => std::thread::sleep(std::time::Duration::from_millis(20)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                break None;
            }
        }
    };
    let text = reader.join().ok()?;
    status.filter(|s| s.success()).map(|_| text)
}

fn spawn(cmd: &str, args: &[&str]) {
    let _ = Command::new(cmd).args(args).spawn();
}

/// Split one line of `nmcli -t` output on unescaped colons.
fn nm_fields(line: &str) -> Vec<String> {
    let mut out = vec![String::new()];
    let mut esc = false;
    for c in line.chars() {
        if esc {
            out.last_mut().unwrap().push(c);
            esc = false;
        } else if c == '\\' {
            esc = true;
        } else if c == ':' {
            out.push(String::new());
        } else {
            out.last_mut().unwrap().push(c);
        }
    }
    out
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Net {
    ssid: String,
    signal: u8,
    secure: bool,
    active: bool,
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Sys {
    wifi: Option<bool>,
    net: Option<Net>,
    networks: Vec<Net>,
    wired: bool,
    bt: Option<bool>,
    bt_device: Option<String>,
    volume: Option<f32>,
    muted: bool,
    output: Option<String>,
    backlight: Option<(String, u32, u32)>,
    battery: Option<(u8, bool)>,
    focus: bool,
    dark: bool,
    /// The dark look is Graphite (its #181818 background), not Milky Way Night.
    graphite: bool,
}

fn cosmic_config(path: &str) -> std::path::PathBuf {
    let base = std::env::var("XDG_CONFIG_HOME")
        .unwrap_or_else(|_| format!("{}/.config", std::env::var("HOME").unwrap_or_default()));
    std::path::PathBuf::from(format!("{base}/cosmic/{path}"))
}

fn read_flag(path: &str, default: bool) -> bool {
    std::fs::read_to_string(cosmic_config(path)).map(|s| s.trim() == "true").unwrap_or(default)
}

fn write_flag(path: &str, value: bool) {
    let p = cosmic_config(path);
    if let Some(dir) = p.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    let _ = std::fs::write(p, if value { "true" } else { "false" });
}

const FOCUS: &str = "com.system76.CosmicNotifications/v1/do_not_disturb";
const DARK: &str = "com.system76.CosmicTheme.Mode/v1/is_dark";
const DARK_BG: &str = "com.system76.CosmicTheme.Dark.Builder/v2/bg_color";

fn wifi_list(rescan: bool) -> Vec<Net> {
    let rescan = if rescan { "auto" } else { "no" };
    let Some(out) = run("nmcli", &["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", rescan]) else {
        return Vec::new();
    };
    let mut nets: Vec<Net> = Vec::new();
    for line in out.lines() {
        let f = nm_fields(line);
        if f.len() < 4 || f[1].is_empty() {
            continue;
        }
        let net = Net {
            ssid: f[1].clone(),
            signal: f[2].parse().unwrap_or(0),
            secure: !f[3].is_empty() && f[3] != "--",
            active: f[0].trim() == "*",
        };
        match nets.iter_mut().find(|n| n.ssid == net.ssid) {
            Some(n) => {
                n.active |= net.active;
                n.signal = n.signal.max(net.signal);
            }
            None => nets.push(net),
        }
    }
    nets.sort_by_key(|n| (!n.active, std::cmp::Reverse(n.signal)));
    nets
}

fn load_sys(with_networks: bool) -> Sys {
    let mut s = Sys::default();
    s.wifi = run("nmcli", &["-t", "-f", "WIFI", "radio"]).map(|o| o.trim() == "enabled");
    if s.wifi == Some(true) {
        let nets = wifi_list(false);
        s.net = nets.iter().find(|n| n.active).cloned();
        if with_networks {
            s.networks = nets;
        }
    }
    if let Some(out) = run("nmcli", &["-t", "-f", "TYPE,STATE", "dev"]) {
        s.wired = out.lines().any(|l| l.starts_with("ethernet:connected"));
    }
    // Only where there is a Bluetooth radio: without one bluetoothctl waits
    // until run() gives up, and every refresh (volume included) came 3 s late.
    let has_bt = std::path::Path::new("/sys/class/bluetooth").exists();
    if let Some(out) = has_bt.then(|| run("bluetoothctl", &["show"])).flatten() {
        s.bt = Some(out.contains("Powered: yes"));
        if s.bt == Some(true) {
            s.bt_device = run("bluetoothctl", &["devices", "Connected"]).and_then(|o| {
                o.lines().next().map(|l| l.splitn(3, ' ').nth(2).unwrap_or("").to_string()).filter(|n| !n.is_empty())
            });
        }
    }
    if let Some(out) = run("wpctl", &["get-volume", "@DEFAULT_AUDIO_SINK@"]) {
        s.volume = out.split_whitespace().nth(1).and_then(|v| v.parse::<f32>().ok());
        s.muted = out.contains("MUTED");
        s.output = run("wpctl", &["inspect", "@DEFAULT_AUDIO_SINK@"]).and_then(|o| {
            o.lines()
                .find(|l| l.contains("node.description"))
                .and_then(|l| l.split('"').nth(1))
                .map(str::to_string)
        });
    }
    if let Ok(dir) = std::fs::read_dir("/sys/class/backlight") {
        for e in dir.flatten() {
            let p = e.path();
            let num = |f: &str| std::fs::read_to_string(p.join(f)).ok()?.trim().parse::<u32>().ok();
            if let (Some(cur), Some(max)) = (num("brightness"), num("max_brightness")) {
                if max > 0 {
                    s.backlight = Some((e.file_name().to_string_lossy().into_owned(), cur, max));
                    break;
                }
            }
        }
    }
    if let Ok(dir) = std::fs::read_dir("/sys/class/power_supply") {
        for e in dir.flatten() {
            let p = e.path();
            let kind = std::fs::read_to_string(p.join("type")).unwrap_or_default();
            if kind.trim() != "Battery" {
                continue;
            }
            if let Some(cap) = std::fs::read_to_string(p.join("capacity")).ok().and_then(|c| c.trim().parse::<u8>().ok()) {
                let status = std::fs::read_to_string(p.join("status")).unwrap_or_default();
                s.battery = Some((cap, status.trim() == "Charging" || status.trim() == "Full"));
                break;
            }
        }
    }
    s.focus = read_flag(FOCUS, false);
    s.dark = read_flag(DARK, true);
    s.graphite = std::fs::read_to_string(cosmic_config(DARK_BG))
        // Settings writes Some("#181818FF"); `demesne theme set`, Some((red: 0.0941, ...)).
        .map(|c| c.to_uppercase().contains("#181818") || c.matches("0.0941").count() >= 3)
        .unwrap_or(false);
    s
}

// ---- notifications ---------------------------------------------------------

#[derive(Clone, Debug, PartialEq)]
struct Note {
    app: String,
    icon: String,
    summary: String,
    body: String,
    at: f64,
}

type Notes = Arc<Mutex<Vec<Note>>>;

/// Watch the session bus for Notify calls and keep them, newest first.
fn watch_notifications(notes: Notes) {
    std::thread::spawn(move || {
        let watch = || -> zbus::Result<()> {
            use zbus::message::Type;
            let conn = zbus::blocking::Connection::session()?;
            let rule = zbus::MatchRule::builder()
                .msg_type(Type::MethodCall)
                .interface("org.freedesktop.Notifications")?
                .member("Notify")?
                .build();
            zbus::blocking::fdo::MonitoringProxy::new(&conn)?.become_monitor(&[rule], 0)?;
            for msg in zbus::blocking::MessageIterator::from(&conn) {
                let Ok(msg) = msg else { continue };
                let header = msg.header();
                if header.member().map(|m| m.as_str()) != Some("Notify") {
                    continue;
                }
                type Args = (String, u32, String, String, String, Vec<String>, HashMap<String, zbus::zvariant::OwnedValue>, i32);
                let Ok((app, replaces, icon, summary, body, _actions, hints, _timeout)) = msg.body().deserialize::<Args>() else {
                    continue;
                };
                if hints.get("transient").is_some_and(|v| bool::try_from(v).unwrap_or(false)) {
                    continue;
                }
                if summary.trim().is_empty() && body.trim().is_empty() {
                    continue;
                }
                let body = strip_markup(&body);
                let note = Note { app: if app.is_empty() { "Notification".into() } else { app }, icon, summary, body, at: now() };
                let mut list = notes.lock().unwrap();
                // A replacement updates the same app's latest card.
                if replaces != 0 {
                    if let Some(pos) = list.iter().position(|n| n.app == note.app && n.summary == note.summary) {
                        list.remove(pos);
                    }
                }
                list.insert(0, note);
                list.truncate(50);
            }
            Ok(())
        };
        loop {
            let _ = watch();
            std::thread::sleep(Duration::from_secs(5));
        }
    });
}

fn strip_markup(s: &str) -> String {
    let mut out = String::new();
    let mut tag = false;
    for c in s.chars() {
        match c {
            '<' => tag = true,
            '>' => tag = false,
            _ if !tag => out.push(c),
            _ => {}
        }
    }
    out.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"")
}

/// Notifications grouped by app: the latest of each, with how many.
fn grouped(notes: &[Note]) -> Vec<(Note, usize)> {
    let mut out: Vec<(Note, usize)> = Vec::new();
    for n in notes {
        match out.iter_mut().find(|(g, _)| g.app == n.app) {
            Some((_, c)) => *c += 1,
            None => out.push((n.clone(), 1)),
        }
    }
    out
}

// ---- the applet ------------------------------------------------------------

#[derive(Clone, Copy, Debug, PartialEq)]
enum Page {
    Main,
    Wifi,
}

struct Quick {
    core: Core,
    sys: Sys,
    notes: Notes,
    shown: Vec<Note>,
    seen_at: f64,
    popup: Option<window::Id>,
    page: Page,
    rectangle: Rectangle,
    tracker: Option<RectangleTracker<u32>>,
    volume_drag: Option<f32>,
    bright_drag: Option<f32>,
    ticks: u32,
    /// DEMESNE_QUICK_DEMO=1: sample content and the sheet open, for screenshots.
    demo: bool,
}

#[derive(Clone, Debug)]
enum Message {
    Tick,
    Sys(Sys),
    Toggle,
    Page(Page),
    Wifi(bool),
    Connect(String, bool),
    Bluetooth(bool),
    Focus(bool),
    Dark(bool),
    Volume(f32),
    VolumeDone,
    Mute,
    Brightness(f32),
    BrightnessDone,
    Clear,
    Run(&'static str, &'static [&'static str]),
    Done,
    Rectangle(RectangleUpdate<u32>),
    CloseRequested(window::Id),
    #[allow(dead_code)]
    Surface(cosmic::surface::Action<Message>),
}

fn background<T: Send + 'static>(f: impl FnOnce() -> T + Send + 'static, wrap: impl FnOnce(T) -> Message + Send + 'static) -> Task<Message> {
    cosmic::task::future(async move {
        match tokio::task::spawn_blocking(f).await {
            Ok(v) => wrap(v),
            Err(_) => Message::Done,
        }
    })
}

fn chore(f: impl FnOnce() + Send + 'static) -> Task<Message> {
    background(f, |_| Message::Done)
}

impl cosmic::Application for Quick {
    type Executor = cosmic::executor::Default;
    type Flags = ();
    type Message = Message;
    const APP_ID: &'static str = APP_ID;

    fn core(&self) -> &Core {
        &self.core
    }

    fn core_mut(&mut self) -> &mut Core {
        &mut self.core
    }

    fn init(core: Core, _flags: ()) -> (Self, Task<Message>) {
        let notes: Notes = Arc::new(Mutex::new(Vec::new()));
        watch_notifications(notes.clone());
        let app = Self {
            core,
            sys: Sys::default(),
            notes,
            shown: Vec::new(),
            seen_at: now(),
            popup: None,
            page: Page::Main,
            rectangle: Rectangle::default(),
            tracker: None,
            volume_drag: None,
            bright_drag: None,
            ticks: 0,
            demo: std::env::var_os("DEMESNE_QUICK_DEMO").is_some(),
        };
        if app.demo {
            let mut app = app;
            app.fill_demo();
            let page = if std::env::var("DEMESNE_QUICK_DEMO").as_deref() == Ok("wifi") { Page::Wifi } else { Page::Main };
            app.page = page;
            return (app, Task::none());
        }
        let t = background(|| load_sys(false), Message::Sys);
        (app, t)
    }

    fn style(&self) -> Option<iced::theme::Style> {
        Some(cosmic::applet::style())
    }

    fn subscription(&self) -> Subscription<Message> {
        Subscription::batch([
            iced::time::every(Duration::from_secs(1)).map(|_| Message::Tick),
            rectangle_tracker_subscription(0).map(|e| Message::Rectangle(e.1)),
        ])
    }

    fn update(&mut self, message: Message) -> Task<Message> {
        match message {
            Message::Tick if self.demo => {
                self.ticks += 1;
            }
            Message::Tick => {
                self.ticks += 1;
                self.shown = self.notes.lock().unwrap().clone();
                let open = self.popup.is_some();
                let mut tasks = Vec::new();
                // The island needs the state every few seconds; the open sheet every second or two.
                if (open && self.ticks % 2 == 0) || self.ticks % 5 == 0 {
                    let nets = open && self.page == Page::Wifi;
                    tasks.push(background(move || load_sys(nets), Message::Sys));
                }
                return Task::batch(tasks);
            }
            Message::Sys(s) => self.sys = s,
            Message::Toggle => {
                if let Some(p) = self.popup.take() {
                    return destroy_popup(p);
                }
                self.page = Page::Main;
                self.seen_at = now();
                return Task::batch([self.open_sheet(), background(|| load_sys(false), Message::Sys)]);
            }
            Message::Page(p) => {
                self.page = p;
                if p == Page::Wifi {
                    return background(
                        || {
                            let mut s = load_sys(false);
                            s.networks = wifi_list(true);
                            s
                        },
                        Message::Sys,
                    );
                }
            }
            Message::Wifi(on) => {
                self.sys.wifi = Some(on);
                return chore(move || {
                    let _ = run("nmcli", &["radio", "wifi", if on { "on" } else { "off" }]);
                });
            }
            Message::Connect(ssid, secure) => {
                return chore(move || {
                    let known = run("nmcli", &["-t", "-f", "NAME", "connection", "show"])
                        .is_some_and(|o| o.lines().any(|l| l == ssid));
                    let ok = if known {
                        run("nmcli", &["connection", "up", "id", &ssid]).is_some()
                    } else if !secure {
                        run("nmcli", &["dev", "wifi", "connect", &ssid]).is_some()
                    } else {
                        false
                    };
                    // A new secured network needs its password: COSMIC's Wi-Fi page asks for it.
                    if !ok {
                        spawn("cosmic-settings", &["wireless"]);
                    }
                });
            }
            Message::Bluetooth(on) => {
                self.sys.bt = Some(on);
                return chore(move || {
                    let _ = run("bluetoothctl", &["power", if on { "on" } else { "off" }]);
                });
            }
            Message::Focus(on) => {
                self.sys.focus = on;
                write_flag(FOCUS, on);
            }
            Message::Dark(on) => {
                self.sys.dark = on;
                write_flag(DARK, on);
            }
            Message::Volume(v) => {
                self.volume_drag = Some(v);
                self.sys.volume = Some(v / 100.0);
                let level = format!("{:.2}", v / 100.0);
                return chore(move || {
                    let _ = run("wpctl", &["set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", &level]);
                });
            }
            Message::VolumeDone => self.volume_drag = None,
            Message::Mute => {
                self.sys.muted = !self.sys.muted;
                return chore(|| {
                    let _ = run("wpctl", &["set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"]);
                });
            }
            Message::Brightness(v) => {
                self.bright_drag = Some(v);
                if let Some((name, _, max)) = self.sys.backlight.clone() {
                    let value = ((v / 100.0) * max as f32).round().max(1.0) as u32;
                    self.sys.backlight = Some((name.clone(), value, max));
                    return chore(move || {
                        let _ = run(
                            "busctl",
                            &[
                                "call",
                                "org.freedesktop.login1",
                                "/org/freedesktop/login1/session/auto",
                                "org.freedesktop.login1.Session",
                                "SetBrightness",
                                "ssu",
                                "backlight",
                                &name,
                                &value.to_string(),
                            ],
                        );
                    });
                }
            }
            Message::BrightnessDone => self.bright_drag = None,
            Message::Clear => {
                self.notes.lock().unwrap().clear();
                self.shown.clear();
            }
            Message::Run(cmd, args) => {
                let close = self.popup.take().map(destroy_popup);
                spawn(cmd, args);
                if let Some(c) = close {
                    return c;
                }
            }
            Message::Done => {}
            Message::Rectangle(u) => match u {
                RectangleUpdate::Rectangle(r) => self.rectangle = r.1,
                RectangleUpdate::Init(t) => self.tracker = Some(t),
            },
            Message::CloseRequested(id) => {
                if self.popup == Some(id) {
                    self.popup = None;
                }
            }
            Message::Surface(action) => {
                return cosmic::task::message(cosmic::Action::Surface(action));
            }
        }
        Task::none()
    }

    fn view(&self) -> Element<'_, Message> {
        // Demo: the sheet itself in a plain window, so it can be screenshotted anywhere.
        if self.demo {
            return self.view_window(window::Id::RESERVED);
        }
        let s = &self.sys;
        let mut items: Vec<Element<'_, Message>> = vec![sym(volume_icon(s), 16)];
        if s.wired && s.net.is_none() {
            items.push(sym("network-wired-symbolic", 16));
        } else if s.wifi.is_some() {
            items.push(sym(wifi_icon(s.wifi == Some(true), s.net.as_ref().map(|n| n.signal)), 16));
        }
        if let Some((cap, charging)) = s.battery {
            items.push(
                widget::row::with_children(vec![sym(&battery_icon(cap, charging), 16), widget::text::body(format!("{cap}%")).into()])
                    .spacing(5)
                    .align_y(Alignment::Center)
                    .into(),
            );
        }
        let unseen = self.shown.iter().any(|n| n.at > self.seen_at);
        let mut bell: Vec<Element<'_, Message>> =
            vec![sym(if s.focus { "weather-clear-night-symbolic" } else { "notification-symbolic" }, 16)];
        if unseen {
            bell.push(dot(BLUE, 7.0));
        }
        items.push(widget::row::with_children(bell).spacing(3).align_y(Alignment::Center).into());
        let (icon_size, _) = self.core.applet.suggested_size(true);
        let content = widget::container(widget::row::with_children(items).spacing(14).align_y(Alignment::Center))
            .height(Length::Fixed(f32::from(icon_size) + 8.0))
            .padding([0, 8])
            .align_y(Alignment::Center);
        let button = widget::button::custom(content)
            .padding(0)
            .on_press_down(Message::Toggle)
            .class(cosmic::theme::Button::AppletIcon);
        let tracked: Element<'_, Message> = match self.tracker.as_ref() {
            Some(t) => t.container(0, button).ignore_bounds(true).into(),
            None => button.into(),
        };
        self.core.applet.autosize_window(tracked).into()
    }

    fn view_window(&self, _id: window::Id) -> Element<'_, Message> {
        let body = match self.page {
            Page::Main => self.main_page(),
            Page::Wifi => self.wifi_page(),
        };
        let sheet = widget::container(body).padding(14).width(Length::Fixed(WIDTH));
        // libcosmic caps applet popups at 360 px; the sheet is wider.
        self.core.applet.popup_container(sheet).limits(sheet_limits()).into()
    }

    fn on_close_requested(&self, id: window::Id) -> Option<Message> {
        Some(Message::CloseRequested(id))
    }
}

// ---- pieces ----------------------------------------------------------------

fn sym<'a>(name: &str, size: u16) -> Element<'a, Message> {
    widget::icon::from_name(name.to_string()).size(size).symbolic(true).icon().into()
}

fn volume_icon(s: &Sys) -> &'static str {
    match s.volume {
        _ if s.muted => "audio-volume-muted-symbolic",
        None => "audio-volume-muted-symbolic",
        Some(v) if v <= 0.0 => "audio-volume-muted-symbolic",
        Some(v) if v < 0.34 => "audio-volume-low-symbolic",
        Some(v) if v < 0.67 => "audio-volume-medium-symbolic",
        _ => "audio-volume-high-symbolic",
    }
}

fn wifi_icon(on: bool, signal: Option<u8>) -> &'static str {
    match (on, signal) {
        (false, _) => "network-wireless-disabled-symbolic",
        (true, None) => "network-wireless-offline-symbolic",
        (true, Some(s)) if s < 30 => "network-wireless-signal-weak-symbolic",
        (true, Some(s)) if s < 55 => "network-wireless-signal-ok-symbolic",
        (true, Some(s)) if s < 80 => "network-wireless-signal-good-symbolic",
        _ => "network-wireless-signal-excellent-symbolic",
    }
}

fn battery_icon(cap: u8, charging: bool) -> String {
    let level = match cap {
        0..=10 => "empty",
        11..=30 => "caution",
        31..=60 => "low",
        61..=90 => "good",
        _ => "full",
    };
    if charging { format!("battery-{level}-charging-symbolic") } else { format!("battery-{level}-symbolic") }
}

fn dot<'a>(colour: u32, size: f32) -> Element<'a, Message> {
    widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
        .width(Length::Fixed(size))
        .height(Length::Fixed(size))
        .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
            background: Some(Background::Color(rgb(colour))),
            border: Border { radius: (size / 2.0).into(), ..Default::default() },
            ..Default::default()
        }))
        .into()
}

fn surface(bg: Color, border: Color, radius: f32) -> cosmic::theme::Container<'static> {
    cosmic::theme::Container::custom(move |_| widget::container::Style {
        background: Some(Background::Color(bg)),
        border: Border { radius: radius.into(), width: 1.0, color: border },
        ..Default::default()
    })
}

fn colour(hex: u32) -> cosmic::theme::Text {
    cosmic::theme::Text::Color(rgb(hex))
}

/// A plain text button (no fill until hovered).
fn link<'a>(label: impl Into<String>, hex: u32, msg: Message) -> Element<'a, Message> {
    widget::button::custom(widget::text::body(label.into()).class(colour(hex)))
        .padding([6, 8])
        .on_press(msg)
        .class(cosmic::theme::Button::Text)
        .into()
}

/// A round icon button (Settings, Lock, Power, back).
fn round<'a>(icon: &str, msg: Message) -> Element<'a, Message> {
    let inner = widget::container(sym(icon, 16))
        .width(Length::Fixed(30.0))
        .height(Length::Fixed(30.0))
        .align_x(Alignment::Center)
        .align_y(Alignment::Center)
        .class(surface(white(0.07), Color::TRANSPARENT, 15.0));
    widget::button::custom(inner).padding(0).on_press(msg).class(cosmic::theme::Button::Text).into()
}

fn caption_row<'a>(title: &str, mut extra: Vec<Element<'a, Message>>, action: Option<Element<'a, Message>>) -> Element<'a, Message> {
    let mut items: Vec<Element<'a, Message>> =
        vec![widget::text::body(title.to_string()).font(cosmic::font::semibold()).class(colour(SECONDARY)).into()];
    items.append(&mut extra);
    items.push(widget::space::horizontal().into());
    if let Some(a) = action {
        items.push(a);
    }
    widget::container(widget::row::with_children(items).spacing(8).align_y(Alignment::Center))
        .padding([0, 0, 0, 4])
        .into()
}

/// The hairline box that holds rows.
fn hairline_box<'a>(rows: Vec<Element<'a, Message>>) -> Element<'a, Message> {
    let mut items: Vec<Element<'a, Message>> = Vec::new();
    let n = rows.len();
    for (i, r) in rows.into_iter().enumerate() {
        items.push(widget::container(r).padding([10, 12]).width(Length::Fill).into());
        if i + 1 < n {
            items.push(widget::container(widget::divider::horizontal::light()).padding([0, 12]).into());
        }
    }
    widget::container(widget::column::with_children(items))
        .width(Length::Fill)
        .class(surface(Color::from_rgba(0.0, 0.0, 0.0, 0.2), white(0.08), 16.0))
        .into()
}

/// A tile: the left half toggles, the arrow opens more.
fn tile<'a>(icon: &str, name: &str, state: String, on: bool, toggle: Option<Message>, more: Message) -> Element<'a, Message> {
    let circle = widget::container(sym(icon, 16))
        .width(Length::Fixed(32.0))
        .height(Length::Fixed(32.0))
        .align_x(Alignment::Center)
        .align_y(Alignment::Center)
        .class(if on { surface(rgb(BLUE), Color::TRANSPARENT, 16.0) } else { surface(white(0.09), Color::TRANSPARENT, 16.0) });
    let words = widget::column::with_children(vec![
        widget::text::body(name.to_string()).font(cosmic::font::semibold()).class(colour(STRONG)).into(),
        widget::text::caption(short(&state, 18)).class(colour(if on { SECONDARY } else { MUTED })).into(),
    ]);
    let left = widget::container(widget::row::with_children(vec![circle.into(), words.into()]).spacing(10).align_y(Alignment::Center))
        .padding([0, 10])
        .height(Length::Fill)
        .width(Length::Fill)
        .align_y(Alignment::Center);
    let mut left_btn = widget::button::custom(left).padding(0).width(Length::Fill).height(Length::Fill).class(cosmic::theme::Button::Text);
    left_btn = left_btn.on_press(toggle.unwrap_or_else(|| more.clone()));
    let arrow = widget::button::custom(
        widget::container(sym("go-next-symbolic", 14))
            .width(Length::Fixed(30.0))
            .height(Length::Fill)
            .align_x(Alignment::Center)
            .align_y(Alignment::Center),
    )
    .padding(0)
    .height(Length::Fill)
    .on_press(more)
    .class(cosmic::theme::Button::Text);
    let rule = widget::container(widget::Space::new().width(Length::Fixed(1.0)).height(Length::Fixed(24.0)))
        .class(surface(white(0.10), Color::TRANSPARENT, 0.0));
    let rule = widget::container(rule).height(Length::Fill).align_y(Alignment::Center);
    let (bg, edge) = if on { (rgba(BLUE, 0.13), rgba(BLUE, 0.25)) } else { (white(0.06), white(0.05)) };
    widget::container(widget::row::with_children(vec![left_btn.into(), rule.into(), arrow.into()]))
        .height(Length::Fixed(52.0))
        .width(Length::Fill)
        .class(surface(bg, edge, 16.0))
        .into()
}

/// A thick slider row: icon, track, value, and a chip on the right.
fn slider_row<'a>(
    icon: &str,
    icon_msg: Option<Message>,
    value: f32,
    on_change: fn(f32) -> Message,
    on_release: Message,
    chip_el: Option<Element<'a, Message>>,
) -> Element<'a, Message> {
    let icon_el: Element<'a, Message> = match icon_msg {
        Some(m) => widget::button::custom(sym(icon, 16)).padding(0).on_press(m).class(cosmic::theme::Button::Text).into(),
        None => sym(icon, 16),
    };
    let track = widget::container(
        widget::row::with_children(vec![
            icon_el,
            widget::slider(0.0..=100.0, value, on_change).on_release(on_release).width(Length::Fill).into(),
            widget::text::caption(format!("{:.0}%", value)).class(colour(MUTED)).into(),
        ])
        .spacing(10)
        .align_y(Alignment::Center),
    )
    .padding([0, 12])
    .height(Length::Fixed(34.0))
    .width(Length::Fill)
    .align_y(Alignment::Center)
    .class(surface(white(0.08), Color::TRANSPARENT, 17.0));
    let mut items: Vec<Element<'a, Message>> = vec![track.into()];
    if let Some(c) = chip_el {
        items.push(c);
    }
    widget::row::with_children(items).spacing(8).align_y(Alignment::Center).into()
}

fn side_chip<'a>(icon: &str, text: String, msg: Option<Message>) -> Element<'a, Message> {
    let inner = widget::container(
        widget::row::with_children(vec![sym(icon, 14), widget::text::caption(short(&text, 12)).class(colour(SECONDARY)).into()])
            .spacing(6)
            .align_y(Alignment::Center),
    )
    .padding([0, 11])
    .height(Length::Fixed(34.0))
    .align_y(Alignment::Center)
    .class(surface(white(0.08), Color::TRANSPARENT, 17.0));
    match msg {
        Some(m) => widget::button::custom(inner).padding(0).on_press(m).class(cosmic::theme::Button::Text).into(),
        None => inner.into(),
    }
}

impl Quick {
    fn fill_demo(&mut self) {
        let net = |ssid: &str, signal, secure, active| Net { ssid: ssid.into(), signal, secure, active };
        self.sys = Sys {
            wifi: Some(true),
            net: Some(net("Home 5G", 82, true, true)),
            networks: vec![
                net("Home 5G", 82, true, true),
                net("Home 2.4", 70, true, false),
                net("Kitchen Mesh", 48, true, false),
                net("Pixel hotspot", 40, true, false),
                net("Cafe Guest", 22, false, false),
            ],
            wired: false,
            bt: Some(true),
            bt_device: Some("AirPods Pro".into()),
            volume: Some(0.62),
            muted: false,
            output: Some("AirPods".into()),
            backlight: Some(("demo".into(), 78, 100)),
            battery: Some((84, false)),
            focus: false,
            dark: true,
            graphite: false,
        };
        let t = now();
        let note = |app: &str, icon: &str, summary: &str, body: &str, ago: f64| Note { app: app.into(), icon: icon.into(), summary: summary.into(), body: body.into(), at: t - ago };
        self.shown = vec![
            note("Demesne", "emblem-ok-symbolic", "docs finished", "Changed 3 files in ~/Work/demesne-linux", 240.0),
            note("Demesne", "emblem-ok-symbolic", "tests finished", "All 42 passed", 600.0),
            note("Firefox", "folder-download-symbolic", "Download complete", "Fedora-45-aarch64.iso", 1080.0),
            note("Calendar", "x-office-calendar-symbolic", "Design review", "Today at 2:00 PM", 3600.0),
        ];
        self.seen_at = t;
    }

    fn main_page(&self) -> Element<'_, Message> {
        let s = &self.sys;
        let mut col: Vec<Element<'_, Message>> = Vec::new();

        // Header: the date, Settings, Lock, Power.
        let date = chrono::Local::now().format("%A, %-d %B").to_string();
        col.push(
            widget::container(
                widget::row::with_children(vec![
                    widget::text(date).size(15.0).font(cosmic::font::semibold()).class(colour(STRONG)).into(),
                    widget::space::horizontal().into(),
                    round("emblem-system-symbolic", Message::Run("cosmic-settings", &[])),
                    round("system-lock-screen-symbolic", Message::Run("loginctl", &["lock-session"])),
                    round("system-shutdown-symbolic", Message::Run("cosmic-osd", &["shutdown"])),
                ])
                .spacing(8)
                .align_y(Alignment::Center),
            )
            .padding([2, 2, 0, 4])
            .into(),
        );

        // Tiles.
        let wifi_state = match (s.wifi, &s.net) {
            (Some(false), _) => "Off".to_string(),
            (Some(true), Some(n)) => n.ssid.clone(),
            (Some(true), None) => if s.wired { "Wired".into() } else { "Not connected".into() },
            (None, _) => if s.wired { "Wired".into() } else { "No Wi-Fi".into() },
        };
        let bt_state = match (s.bt, &s.bt_device) {
            (None, _) => "No adapter".to_string(),
            (Some(false), _) => "Off".into(),
            (Some(true), Some(d)) => d.clone(),
            (Some(true), None) => "On".into(),
        };
        let wifi_tile = tile(
            "network-wireless-symbolic",
            "Wi-Fi",
            wifi_state,
            s.wifi == Some(true),
            s.wifi.map(|on| Message::Wifi(!on)),
            Message::Page(Page::Wifi),
        );
        let bt_tile = tile(
            "bluetooth-symbolic",
            "Bluetooth",
            bt_state,
            s.bt == Some(true),
            s.bt.map(|on| Message::Bluetooth(!on)),
            Message::Run("cosmic-settings", &["bluetooth"]),
        );
        let focus_tile = tile(
            "weather-clear-night-symbolic",
            "Focus",
            if s.focus { "On · asks still come".into() } else { "Off".into() },
            s.focus,
            Some(Message::Focus(!s.focus)),
            Message::Run("cosmic-settings", &["notifications"]),
        );
        let look_tile = tile(
            if s.dark { "weather-clear-night-symbolic" } else { "weather-clear-symbolic" },
            "Appearance",
            if !s.dark { "Dawn".into() } else if s.graphite { "Graphite".into() } else { "Night".into() },
            !s.dark,
            Some(Message::Dark(!s.dark)),
            Message::Run("cosmic-settings", &["appearance"]),
        );
        col.push(widget::row::with_children(vec![wifi_tile, bt_tile]).spacing(8).into());
        col.push(widget::row::with_children(vec![focus_tile, look_tile]).spacing(8).into());

        // Sliders.
        if let Some(v) = s.volume {
            let value = self.volume_drag.unwrap_or((v * 100.0).clamp(0.0, 100.0));
            let out = s.output.clone().map(|o| {
                let name = o.split(" Analog").next().unwrap_or(&o).to_string();
                side_chip("audio-headphones-symbolic", name, Some(Message::Run("cosmic-settings", &["sound"])))
            });
            col.push(slider_row(volume_icon(s), Some(Message::Mute), value, Message::Volume, Message::VolumeDone, out));
        }
        let battery_chip = s
            .battery
            .map(|(cap, charging)| side_chip(&battery_icon(cap, charging), format!("{cap}%"), Some(Message::Run("cosmic-settings", &["power"]))));
        match &s.backlight {
            Some((_, cur, max)) => {
                let value = self.bright_drag.unwrap_or(*cur as f32 / *max as f32 * 100.0);
                col.push(slider_row(
                    "display-brightness-symbolic",
                    None,
                    value,
                    Message::Brightness,
                    Message::BrightnessDone,
                    battery_chip,
                ));
            }
            None => {
                if let Some(c) = battery_chip {
                    col.push(widget::row::with_children(vec![widget::space::horizontal().into(), c]).into());
                }
            }
        }

        // Notifications.
        let clear = (!self.shown.is_empty()).then(|| link("Clear", MUTED, Message::Clear));
        col.push(caption_row("Notifications", Vec::new(), clear));
        if s.focus {
            col.push(
                widget::container(
                    widget::row::with_children(vec![
                        sym("weather-clear-night-symbolic", 16),
                        widget::text::caption("Focus is holding notifications. Agent asks still come through.")
                            .class(colour(SECONDARY))
                            .into(),
                    ])
                    .spacing(8)
                    .align_y(Alignment::Center),
                )
                .padding([9, 12])
                .width(Length::Fill)
                .class(surface(rgba(BLUE, 0.10), Color::TRANSPARENT, 12.0))
                .into(),
            );
        }
        let groups = grouped(&self.shown);
        if groups.is_empty() {
            col.push(hairline_box(vec![widget::text::body("Nothing new").class(colour(MUTED)).into()]));
        } else {
            let mut rows: Vec<Element<'_, Message>> = groups.iter().take(3).map(|(n, c)| note_row(n, *c)).collect();
            if groups.len() > 3 {
                rows.push(
                    widget::container(widget::text::caption(format!("{} more", groups.len() - 3)).class(colour(MUTED)))
                        .width(Length::Fill)
                        .align_x(Alignment::Center)
                        .into(),
                );
            }
            col.push(hairline_box(rows));
        }

        widget::column::with_children(col).spacing(10).into()
    }

    fn wifi_page(&self) -> Element<'_, Message> {
        let s = &self.sys;
        let on = s.wifi == Some(true);
        let mut col: Vec<Element<'_, Message>> = vec![widget::row::with_children(vec![
            round("go-previous-symbolic", Message::Page(Page::Main)),
            widget::text("Wi-Fi").size(15.0).font(cosmic::font::semibold()).class(colour(STRONG)).into(),
            widget::space::horizontal().into(),
            widget::toggler(on).on_toggle(Message::Wifi).into(),
        ])
        .spacing(10)
        .align_y(Alignment::Center)
        .into()];
        if on {
            let net_row = |n: &Net| -> Element<'_, Message> {
                let mut items: Vec<Element<'_, Message>> = vec![
                    sym(wifi_icon(true, Some(n.signal)), 16),
                    widget::text::body(short(&n.ssid, 30)).class(colour(if n.active { STRONG } else { SECONDARY })).width(Length::Fill).into(),
                ];
                if n.active {
                    items.push(widget::text::caption("Connected").class(colour(BLUE)).into());
                } else if n.secure {
                    items.push(sym("system-lock-screen-symbolic", 13));
                } else {
                    items.push(widget::text::caption("Open").class(colour(MUTED)).into());
                }
                let row = widget::row::with_children(items).spacing(11).align_y(Alignment::Center);
                if n.active {
                    row.into()
                } else {
                    widget::button::custom(row)
                        .padding(0)
                        .width(Length::Fill)
                        .on_press(Message::Connect(n.ssid.clone(), n.secure))
                        .class(cosmic::theme::Button::Text)
                        .into()
                }
            };
            if let Some(n) = s.networks.iter().find(|n| n.active) {
                col.push(hairline_box(vec![net_row(n)]));
            }
            let others: Vec<Element<'_, Message>> = s.networks.iter().filter(|n| !n.active).take(8).map(net_row).collect();
            col.push(caption_row("Other networks", Vec::new(), None));
            if others.is_empty() {
                col.push(hairline_box(vec![widget::text::body("Looking for networks…").class(colour(MUTED)).into()]));
            } else {
                col.push(hairline_box(others));
            }
        }
        col.push(link("Network settings", MUTED, Message::Run("cosmic-settings", &["wireless"])));
        widget::column::with_children(col).spacing(10).into()
    }

    fn open_sheet(&mut self) -> Task<Message> {
        cosmic::surface::surface_task(cosmic::surface::action::app_popup(
            |_| Default::default(),
            |app: &mut Self| {
                let new_id = window::Id::unique();
                app.popup = Some(new_id);
                let mut settings = app.core.applet.get_popup_settings(app.core.main_window_id().unwrap(), new_id, None, None, None);
                let Rectangle { x, y, width, height } = app.rectangle;
                settings.positioner.anchor_rect = Rectangle::<i32> {
                    x: x.max(1.) as i32,
                    y: y.max(1.) as i32,
                    width: width.max(1.) as i32,
                    height: height.max(1.) as i32,
                };
                settings.positioner.size = None;
                settings.positioner.size_limits = sheet_limits();
                settings
            },
            None,
        ))
    }
}

fn sheet_limits() -> cosmic::iced::Limits {
    cosmic::iced::Limits::NONE.min_height(1.0).min_width(WIDTH).max_width(WIDTH).max_height(1000.0)
}

fn note_row<'a>(n: &Note, count: usize) -> Element<'a, Message> {
    let icon_name = if n.icon.is_empty() || n.icon.contains('/') { "dialog-information-symbolic".to_string() } else { n.icon.clone() };
    let icon = widget::container(widget::icon::from_name(icon_name).size(18).icon())
        .width(Length::Fixed(30.0))
        .height(Length::Fixed(30.0))
        .align_x(Alignment::Center)
        .align_y(Alignment::Center)
        .class(surface(white(0.08), Color::TRANSPARENT, 9.0));
    let mut head: Vec<Element<'a, Message>> =
        vec![widget::text::body(short(if n.summary.is_empty() { &n.app } else { &n.summary }, 34)).font(cosmic::font::semibold()).class(colour(STRONG)).into()];
    if count > 1 {
        head.push(
            widget::container(widget::text::caption(count.to_string()).class(colour(SECONDARY)))
                .padding([0, 6])
                .class(surface(white(0.08), Color::TRANSPARENT, 8.0))
                .into(),
        );
    }
    head.push(widget::space::horizontal().into());
    head.push(widget::text::caption(ago(n.at)).class(colour(MUTED)).into());
    let line = if n.body.is_empty() { n.app.clone() } else { n.body.replace('\n', " ") };
    let words = widget::column::with_children(vec![
        widget::row::with_children(head).spacing(6).align_y(Alignment::Center).into(),
        widget::text::caption(short(&line, 52)).class(colour(SECONDARY)).into(),
    ])
    .spacing(2)
    .width(Length::Fill);
    widget::row::with_children(vec![icon.into(), words.into()]).spacing(11).into()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn run_returns_output_and_gives_up_on_a_tool_that_hangs() {
        assert_eq!(run("echo", &["hi"]).as_deref(), Some("hi\n"));
        assert_eq!(run("false", &[]), None);
        let started = std::time::Instant::now();
        assert_eq!(run("sleep", &["30"]), None);
        assert!(started.elapsed() < std::time::Duration::from_secs(6));
    }
}

fn main() -> iced::Result {
    cosmic::applet::run::<Quick>(())
}
