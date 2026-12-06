//! The middle island of Demesne's top bar.
//!
//! At rest it is the date and time. While an agent works it becomes the turn:
//! the d. mark, what it is doing, how many tools it has used, how long it has
//! run, how full the context is and the model, inside a blue light that
//! breathes. When the agent stops to ask, it turns amber; a click drops a card
//! under the island to allow or deny the step, so the composer doesn't have to
//! take the screen.
//!
//! A click opens the Activity sheet, the one place for everything about the
//! agent: what waits for you (the ask pill), what is working (Stop), what was
//! done today (Undo) and what is planned for later (errands).
//!
//! What the turn is doing comes from the composer
//! ($XDG_RUNTIME_DIR/demesne/pulse.json) and from the engine itself (any
//! running chat and its pending permission), so a turn started elsewhere still
//! shows.

#[path = "../engine.rs"]
mod engine;

use cosmic::app::{Core, Task};
use cosmic::iced::platform_specific::shell::wayland::commands::popup::destroy_popup;
use cosmic::iced::{self, window, Alignment, Background, Border, Color, Length, Rectangle, Subscription};
use cosmic::widget::{self, rectangle_tracker::*};
use cosmic::Element;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const APP_ID: &str = "org.demesne.Pulse";

const BLUE: u32 = 0x8FB0FB;
const BRIGHT: u32 = 0xA9C4FF;
const AMBER: u32 = 0xE7B96A;
const MUTED: u32 = 0x80858C;
const STRONG: u32 = 0xE8EBF4;
const SECONDARY: u32 = 0xB3B7BD;
const CITRON: u32 = 0x71C994;

// The planets' colours, as in the dock (demesne-agent-planets).
const PLANET_COLOURS: [u32; 5] = [0x8FB0FB, 0xC9A27A, 0x7FC4C0, 0xB79BE8, 0xE0A3B5];

fn planet_colour(id: &str) -> Color {
    let h = id.bytes().fold(0u32, |a, b| a.wrapping_mul(31).wrapping_add(b as u32));
    rgb(PLANET_COLOURS[(h as usize) % PLANET_COLOURS.len()])
}

fn pill_button(bg: Color) -> widget::button::Style {
    widget::button::Style {
        background: Some(Background::Color(bg)),
        border_radius: 999.0.into(),
        ..widget::button::Style::new()
    }
}

fn rgb(hex: u32) -> Color {
    Color::from_rgb8((hex >> 16) as u8, (hex >> 8) as u8, hex as u8)
}

fn rgba(hex: u32, a: f32) -> Color {
    Color { a, ..rgb(hex) }
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Ask {
    id: String,
    summary: String,
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Turn {
    session: String,
    title: String,
    tools: u32,
    started: Option<f64>,
    used: u64,
    capacity: u64,
    ask: Option<Ask>,
    /// While the agent uses apps on its own screen (the composer steps aside):
    /// which app, and what it is doing there.
    app: Option<String>,
    step: Option<String>,
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Snapshot {
    model: Option<String>,
    turn: Option<Turn>,
}

/// Something an agent is doing now.
#[derive(Clone, Debug, Default, PartialEq)]
struct Work {
    /// The id `demesne agent stop` takes.
    id: String,
    title: String,
    started: f64,
    /// The composer chat it belongs to, when it is Demesne's own work.
    chat: Option<String>,
}

/// Something that finished today, from the Ledger.
#[derive(Clone, Debug, Default, PartialEq)]
struct Done {
    /// The id `demesne undo` takes.
    id: String,
    title: String,
    ended: f64,
    files: usize,
    undone: bool,
}

/// A step that waits for a yes or no.
#[derive(Clone, Debug, Default, PartialEq)]
struct Waiting {
    session: String,
    title: String,
    ask: Ask,
}

/// What the Activity sheet shows.
#[derive(Clone, Debug, Default, PartialEq)]
struct Activity {
    waiting: Vec<Waiting>,
    working: Vec<Work>,
    done: Vec<Done>,
    /// Errands: what, and when.
    later: Vec<(String, String)>,
}

/// Where a row or a link in the sheet leads.
#[derive(Clone, Debug)]
enum Open {
    Chat(String),
    Composer,
    Ledger,
    Settings,
}

struct Pulse {
    core: Core,
    snap: Snapshot,
    activity: Activity,
    /// When we first saw the running turn, for the elapsed time when the
    /// composer didn't say when it started.
    seen: Option<(String, f64)>,
    popup: Option<window::Id>,
    rectangle: Rectangle,
    tracker: Option<RectangleTracker<u32>>,
    phase: f32,
    started_at: Instant,
    /// The ask's reason and "Always allow", opened from the agent's name.
    details: bool,
    /// The pill's width when the sheet opened. While the sheet is open the
    /// pill keeps at least this width: when a Stop ends the work the pill
    /// would shrink, the panel would re-centre it, and the sheet hanging
    /// from it would jump sideways under the pointer.
    held_width: Option<f32>,
}

#[derive(Clone, Debug)]
enum Message {
    Poll,
    Frame,
    Loaded(Snapshot),
    Clicked,
    Decide(String, &'static str),
    Decided,
    ToggleDetails,
    ActivityLoaded(Activity),
    Stop(String),
    Undo(String),
    /// A key while the sheet is open: true for Esc.
    Key(bool),
    Open(Open),
    Rectangle(RectangleUpdate<u32>),
    CloseRequested(window::Id),
    #[allow(dead_code)]
    Surface(cosmic::surface::Action<Message>),
}

fn now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

/// "claude-opus-5-5" → "Opus 5.5", "gpt-5.1-codex" → "Gpt 5.1 Codex".
fn pretty_model(id: &str) -> String {
    let id = id.rsplit('/').next().unwrap_or(id);
    let id = id.strip_prefix("claude-").unwrap_or(id);
    let mut words: Vec<String> = Vec::new();
    let mut version: Vec<&str> = Vec::new();
    for part in id.split('-') {
        if part.chars().all(|c| c.is_ascii_digit()) && part.len() <= 2 {
            version.push(part);
        } else if part.chars().all(|c| c.is_ascii_digit()) {
            // a date stamp: leave it out
        } else {
            if !version.is_empty() {
                words.push(version.join("."));
                version.clear();
            }
            let mut c = part.chars();
            words.push(c.next().map(|f| f.to_uppercase().chain(c).collect()).unwrap_or_default());
        }
    }
    if !version.is_empty() {
        words.push(version.join("."));
    }
    words.join(" ")
}

/// The ask pill is this wide; its pop-up must be allowed to be, too.
const ASK_WIDTH: f32 = 640.0;

fn ask_limits() -> cosmic::iced::Limits {
    cosmic::iced::Limits::NONE.min_height(1.0).min_width(ASK_WIDTH).max_width(ASK_WIDTH).max_height(720.0)
}

/// The engine words an ask as `tool: {json}`. A command reads better as the
/// command itself: `run_command: {"argv":["ls","/tmp"]}` becomes `ls /tmp`.
fn plain(summary: &str) -> String {
    let Some((_, rest)) = summary.split_once(": ") else {
        return summary.to_string();
    };
    let Ok(args) = serde_json::from_str::<serde_json::Value>(rest) else {
        return summary.to_string();
    };
    if let Some(argv) = args["argv"].as_array() {
        let words: Vec<&str> = argv.iter().filter_map(|w| w.as_str()).collect();
        if !words.is_empty() {
            return words.join(" ");
        }
    }
    if let Some(command) = args["command"].as_str() {
        return command.to_string();
    }
    summary.to_string()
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

fn pulse_file() -> Option<serde_json::Value> {
    let dir = std::env::var("XDG_RUNTIME_DIR").ok()?;
    let raw = std::fs::read(format!("{dir}/demesne/pulse.json")).ok()?;
    serde_json::from_slice(&raw).ok()
}

/// What is running now: the engine decides whether a chat is running and
/// whether it asks; the composer's file adds the tool count, start time and
/// context for the chat it follows.
fn load() -> Snapshot {
    let file = pulse_file();
    let Some(status) = engine::get("/v1/status") else {
        return Snapshot::default();
    };
    let model = status["model"].as_str().map(str::to_string);
    let active: Vec<String> = status["active"]
        .as_array()
        .map(|a| a.iter().filter_map(|s| s["id"].as_str().map(str::to_string)).collect())
        .unwrap_or_default();
    // Prefer the chat the composer follows when it is running.
    let file_session = file.as_ref().and_then(|f| f["session"].as_str()).map(str::to_string);
    let Some(id) = file_session
        .clone()
        .filter(|s| active.contains(s))
        .or_else(|| active.first().cloned())
    else {
        return Snapshot { model, turn: None };
    };
    let detail = engine::get(&format!("/v1/sessions/{id}"));
    let session = detail.as_ref().map(|d| if d["session"].is_object() { &d["session"] } else { d });
    let title = session
        .and_then(|s| s["title"].as_str())
        .filter(|t| !t.is_empty() && *t != "New session")
        .unwrap_or("Working")
        .to_string();
    let ask = detail.as_ref().and_then(|d| {
        let p = d["pendingPermissions"].as_array()?.first()?;
        let id = p["permissionId"].as_str().or(p["id"].as_str())?.to_string();
        let summary = p["summary"].as_str().or(p["name"].as_str()).unwrap_or("Wants to go ahead").to_string();
        Some(Ask { id, summary })
    });
    let mut turn = Turn { session: id.clone(), title, ask, ..Default::default() };
    if let Some(f) = file.filter(|_| file_session.as_deref() == Some(id.as_str())) {
        turn.tools = f["tools"].as_u64().unwrap_or(0) as u32;
        turn.started = f["started"].as_f64();
        turn.used = f["used"].as_u64().unwrap_or(0);
        turn.capacity = f["capacity"].as_u64().unwrap_or(0);
        turn.app = f["app"].as_str().map(str::to_string);
        turn.step = f["step"].as_str().map(str::to_string);
        if turn.ask.is_none() {
            if let Some(a) = f["ask"].as_object() {
                if let (Some(id), Some(summary)) = (a.get("id").and_then(|v| v.as_str()), a.get("summary").and_then(|v| v.as_str())) {
                    turn.ask = Some(Ask { id: id.to_string(), summary: summary.to_string() });
                }
            }
        }
    }
    Snapshot { model, turn: Some(turn) }
}

fn run_json(program: &str, args: &[&str]) -> Option<serde_json::Value> {
    let out = std::process::Command::new(program)
        .args(args)
        .stdin(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .output()
        .ok()?;
    serde_json::from_slice(&out.stdout).ok()
}

fn run_quiet(program: &str, args: &[&str]) {
    let _ = std::process::Command::new(program)
        .args(args)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .status();
}

fn folder_name(path: &str) -> &str {
    path.trim_end_matches('/').rsplit('/').next().unwrap_or(path)
}

/// `demesne agent ps --json`: agents in the Keep and Demesne's own running work.
fn parse_working(ps: &serde_json::Value) -> Vec<Work> {
    let Some(rows) = ps.as_array() else { return Vec::new() };
    rows.iter()
        .filter_map(|r| {
            let id = r["session"].as_str()?.to_string();
            let agent = r["agent"].as_str().unwrap_or("agent");
            let engine = r["engine"].as_bool().unwrap_or(false);
            let title = match r["title"].as_str().filter(|t| !t.is_empty()) {
                Some(t) => t.to_string(),
                None if engine => "Working".to_string(),
                None => match r["project"].as_str().map(folder_name).filter(|p| !p.is_empty()) {
                    Some(p) => format!("{agent} in {p}"),
                    None => agent.to_string(),
                },
            };
            // Demesne's own work is "engine.<chat>.<turn>".
            let chat = if engine { id.split('.').nth(1).map(str::to_string) } else { None };
            Some(Work { id, title, started: r["started"].as_f64().unwrap_or(0.0), chat })
        })
        .collect()
}

/// `demesne ledger --json --since today`: the newest finished work first.
fn parse_done(ledger: &serde_json::Value, max: usize) -> Vec<Done> {
    let Some(rows) = ledger.as_array() else { return Vec::new() };
    rows.iter()
        .filter_map(|r| {
            let ended = r["end"].as_f64()?;
            let id = r["session"].as_str()?.to_string();
            let files = r["files"].as_array().map(Vec::len).unwrap_or(0);
            let put_back = r["undone"].as_array().map(Vec::len).unwrap_or(0);
            if files == 0 && put_back == 0 {
                return None; // it changed nothing: nothing to review or undo
            }
            let title = match r["title"].as_str().filter(|t| !t.is_empty()) {
                Some(t) => t.to_string(),
                None => format!("{} task", r["agent"].as_str().unwrap_or("A")),
            };
            Some(Done { id, title, ended, files: files.max(put_back), undone: files == 0 })
        })
        .take(max)
        .collect()
}

/// `demesne-errand list --json`: the errands that are switched on.
fn parse_later(errands: &serde_json::Value, max: usize) -> Vec<(String, String)> {
    let Some(rows) = errands.as_array() else { return Vec::new() };
    rows.iter()
        .filter(|e| e["enabled"].as_bool().unwrap_or(true))
        .filter_map(|e| {
            let what = e["name"].as_str().or(e["task"].as_str())?.to_string();
            Some((what, e["when"]["label"].as_str().unwrap_or("Later").to_string()))
        })
        .take(max)
        .collect()
}

/// What was typed for a turn: its first line, without the context the
/// composer adds after it (`<pointed-at>`, `<asked-from>` and so on).
fn asked_in(detail: &serde_json::Value, turn: &str) -> Option<String> {
    let session = if detail["session"].is_object() { &detail["session"] } else { detail };
    let turns = session["turns"].as_array().or(detail["turns"].as_array())?;
    let content = turns.iter().find(|t| t["id"].as_str() == Some(turn))?["content"].as_str()?;
    let typed = content.split("\n\n<").next().unwrap_or(content);
    let line = typed.lines().map(str::trim).find(|l| !l.is_empty())?;
    Some(line.to_string())
}

fn pending_asks(detail: &serde_json::Value) -> Vec<Ask> {
    let Some(list) = detail["pendingPermissions"].as_array() else { return Vec::new() };
    list.iter()
        .filter_map(|p| {
            let id = p["permissionId"].as_str().or(p["id"].as_str())?.to_string();
            let summary = p["summary"].as_str().or(p["name"].as_str()).unwrap_or("Wants to go ahead").to_string();
            Some(Ask { id, summary })
        })
        .collect()
}

/// Everything the sheet shows. DEMESNE_PULSE_DEMO=1 gives sample rows, for
/// screenshots.
fn load_activity() -> Activity {
    if std::env::var_os("DEMESNE_PULSE_DEMO").is_some() {
        return demo_activity();
    }
    let mut working = run_json("demesne", &["agent", "ps", "--json"]).map(|v| parse_working(&v)).unwrap_or_default();
    let mut waiting = Vec::new();
    for w in &mut working {
        let Some(chat) = w.chat.clone() else { continue };
        if let Some(detail) = engine::get(&format!("/v1/sessions/{chat}")) {
            // A chat without a name yet: say what was asked instead of "Working".
            if w.title == "Working" {
                if let Some(asked) = w.id.split('.').nth(2).and_then(|turn| asked_in(&detail, turn)) {
                    w.title = asked;
                }
            }
            for ask in pending_asks(&detail) {
                waiting.push(Waiting { session: chat.clone(), title: w.title.clone(), ask });
            }
        }
    }
    let done = run_json("demesne", &["ledger", "--json", "--since", "today"]).map(|v| parse_done(&v, 4)).unwrap_or_default();
    let later = run_json("demesne-errand", &["list", "--json"]).map(|v| parse_later(&v, 3)).unwrap_or_default();
    Activity { waiting, working, done, later }
}

fn demo_activity() -> Activity {
    let t = now();
    Activity {
        waiting: vec![Waiting {
            session: "demo".into(),
            title: "Tidy Photos".into(),
            ask: Ask { id: "demo".into(), summary: "run_command: {\"argv\":[\"rm\",\"IMG_0041 copy.jpg\"]}".into() },
        }],
        working: vec![Work { id: "engine.demo.1".into(), title: "Rename photos by date and place".into(), started: t - 95.0, chat: Some("demo".into()) }],
        done: vec![
            Done { id: "engine.demo.0".into(), title: "Turn on Night for evenings".into(), ended: t - 2900.0, files: 1, undone: false },
            Done { id: "engine.demo.2".into(), title: "Tidy Downloads".into(), ended: t - 9000.0, files: 31, undone: false },
        ],
        later: vec![("Back up Work".into(), "Every day at 9:00 PM".into())],
    }
}

fn clock_text() -> (String, String) {
    let now = chrono::Local::now();
    (now.format("%A %-d %b").to_string(), now.format("%-I:%M %p").to_string())
}

fn elapsed_text(secs: f64) -> String {
    let s = secs.max(0.0) as u64;
    if s >= 3600 {
        format!("{}:{:02}:{:02}", s / 3600, (s / 60) % 60, s % 60)
    } else {
        format!("{}:{:02}", s / 60, s % 60)
    }
}

impl cosmic::Application for Pulse {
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
        let app = Self {
            core,
            snap: Snapshot::default(),
            activity: Activity::default(),
            seen: None,
            popup: None,
            rectangle: Rectangle::default(),
            tracker: None,
            phase: 0.0,
            started_at: Instant::now(),
            details: false,
            held_width: None,
        };
        (app, refresh())
    }

    fn style(&self) -> Option<iced::theme::Style> {
        Some(cosmic::applet::style())
    }

    fn subscription(&self) -> Subscription<Message> {
        let working = self.snap.turn.is_some();
        let mut subs = vec![
            iced::time::every(Duration::from_secs(1)).map(|_| Message::Poll),
            rectangle_tracker_subscription(0).map(|e| Message::Rectangle(e.1)),
        ];
        if self.popup.is_some() {
            subs.push(iced::keyboard::listen().map(|e| {
                Message::Key(matches!(
                    e,
                    iced::keyboard::Event::KeyPressed { key: iced::keyboard::Key::Named(iced::keyboard::key::Named::Escape), .. }
                ))
            }));
        }
        // The breathing light: ~20 frames a second, only while a turn runs.
        if working {
            subs.push(iced::time::every(Duration::from_millis(50)).map(|_| Message::Frame));
        }
        Subscription::batch(subs)
    }

    fn update(&mut self, message: Message) -> Task<Message> {
        match message {
            Message::Poll => {
                // The open sheet keeps itself current.
                return if self.popup.is_some() { Task::batch([refresh(), refresh_activity()]) } else { refresh() };
            }
            Message::Frame => {
                // One breath every 3.2 s, like the composer's rim light.
                let t = self.started_at.elapsed().as_secs_f32();
                self.phase = (t / 3.2 * std::f32::consts::TAU).sin() * 0.5 + 0.5;
            }
            Message::Loaded(snap) => {
                match &snap.turn {
                    Some(t) if self.seen.as_ref().map(|s| &s.0) != Some(&t.session) => {
                        self.seen = Some((t.session.clone(), now()));
                    }
                    None => self.seen = None,
                    _ => {}
                }
                let asked_before = self.snap.turn.as_ref().and_then(|t| t.ask.clone());
                let asks_now = snap.turn.as_ref().and_then(|t| t.ask.clone());
                self.snap = snap;
                // The step was answered elsewhere: the sheet shows what is left.
                if asked_before != asks_now && self.popup.is_some() {
                    return refresh_activity();
                }
            }
            Message::Clicked => {
                if let Some(p) = self.popup.take() {
                    self.held_width = None;
                    return destroy_popup(p);
                }
                self.details = false;
                self.held_width = Some(self.rectangle.width).filter(|w| *w > 1.0);
                if std::env::var_os("DEMESNE_PULSE_DEBUG").is_some() {
                    eprintln!("pulse: open sheet, rectangle {:?}, hold {:?}", self.rectangle, self.held_width);
                }
                return Task::batch([self.open_card(), refresh_activity()]);
            }
            Message::Decide(id, decision) => {
                // Answered: it leaves the sheet at once; the rest stays open.
                self.activity.waiting.retain(|w| w.ask.id != id);
                return cosmic::task::future(async move {
                    let path = format!("/v1/permissions/{id}");
                    let body = serde_json::json!({ "decision": decision });
                    let _ = tokio::task::spawn_blocking(move || engine::post(&path, &body)).await;
                    Message::Decided
                });
            }
            Message::Decided => return Task::batch([refresh(), refresh_activity()]),
            Message::ToggleDetails => self.details = !self.details,
            Message::ActivityLoaded(activity) => self.activity = activity,
            Message::Stop(id) => {
                self.activity.working.retain(|w| w.id != id);
                return cosmic::task::future(async move {
                    let _ = tokio::task::spawn_blocking(move || run_quiet("demesne", &["agent", "stop", &id])).await;
                    Message::Decided
                });
            }
            Message::Undo(id) => {
                if let Some(d) = self.activity.done.iter_mut().find(|d| d.id == id) {
                    d.undone = true;
                }
                return cosmic::task::future(async move {
                    let _ = tokio::task::spawn_blocking(move || run_quiet("demesne", &["undo", &id])).await;
                    Message::Decided
                });
            }
            Message::Open(what) => {
                let mut cmd = match &what {
                    Open::Chat(chat) => {
                        let mut c = std::process::Command::new("demesne-composer");
                        c.arg("--session").arg(chat);
                        c
                    }
                    Open::Composer => std::process::Command::new("demesne-composer"),
                    Open::Ledger => std::process::Command::new("demesne-ledger-app"),
                    Open::Settings => {
                        let mut c = std::process::Command::new("cosmic-settings");
                        c.arg("demesne-models");
                        c
                    }
                };
                let _ = cmd.spawn();
                self.held_width = None;
                if let Some(p) = self.popup.take() {
                    return destroy_popup(p);
                }
            }
            Message::Rectangle(u) => match u {
                RectangleUpdate::Rectangle(r) => {
                    if std::env::var_os("DEMESNE_PULSE_DEBUG").is_some() {
                        eprintln!("pulse: rectangle {:?}", r.1);
                    }
                    self.rectangle = r.1
                }
                RectangleUpdate::Init(t) => self.tracker = Some(t),
            },
            Message::CloseRequested(id) => {
                if self.popup == Some(id) {
                    self.popup = None;
                    self.held_width = None;
                }
            }
            Message::Key(false) => {}
            Message::Key(true) => {
                self.held_width = None;
                if let Some(p) = self.popup.take() {
                    return destroy_popup(p);
                }
            }
            Message::Surface(action) => {
                return cosmic::task::message(cosmic::Action::Surface(action));
            }
        }
        Task::none()
    }

    fn view(&self) -> Element<'_, Message> {
        let (icon_size, _) = self.core.applet.suggested_size(true);
        let height = f32::from(icon_size) + 8.0;
        let content: Element<'_, Message> = match &self.snap.turn {
            None => self.rest_view(),
            Some(t) if t.ask.is_some() => self.ask_view(t),
            Some(t) => self.work_view(t),
        };
        let tint = match &self.snap.turn {
            None => None,
            Some(t) if t.ask.is_some() => Some((rgba(AMBER, 0.10), rgba(AMBER, 0.55))),
            Some(_) => Some((rgba(BLUE, 0.06 + 0.06 * self.phase), rgba(BRIGHT, 0.20 + 0.55 * self.phase))),
        };
        // While the sheet is open the pill never gets narrower (see held_width).
        let content: Element<'_, Message> = match self.held_width.filter(|_| self.popup.is_some()) {
            Some(w) => widget::column::with_children(vec![
                content,
                widget::Space::new().width(Length::Fixed((w - 20.0).max(0.0))).height(Length::Fixed(0.0)).into(),
            ])
            .align_x(Alignment::Center)
            .into(),
            None => content,
        };
        let pill = widget::container(content)
            .height(Length::Fixed(height))
            .padding([0, 10])
            .align_y(Alignment::Center)
            .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
                background: tint.map(|(bg, _)| Background::Color(bg)),
                border: Border {
                    radius: (height / 2.0).into(),
                    width: if tint.is_some() { 1.5 } else { 0.0 },
                    color: tint.map(|(_, b)| b).unwrap_or(Color::TRANSPARENT),
                },
                ..Default::default()
            }));
        let button = widget::button::custom(pill)
            .padding(0)
            .on_press_down(Message::Clicked)
            .class(cosmic::theme::Button::AppletIcon);
        let tracked: Element<'_, Message> = match self.tracker.as_ref() {
            Some(t) => t.container(0, button).ignore_bounds(true).into(),
            None => button.into(),
        };
        self.core.applet.autosize_window(tracked).into()
    }

    /// The Activity sheet: waiting for you, working, done today, later.
    fn view_window(&self, _id: window::Id) -> Element<'_, Message> {
        let a = &self.activity;
        let mut col: Vec<Element<'_, Message>> = Vec::new();
        if !a.waiting.is_empty() {
            col.push(heading("Waiting for you"));
            for w in &a.waiting {
                col.push(self.ask_pill(w));
            }
        }
        if !a.working.is_empty() {
            col.push(heading("Working"));
            let rows = a
                .working
                .iter()
                .map(|w| {
                    let stop = small_button("Stop", Message::Stop(w.id.clone()));
                    let open = w.chat.clone().map(|c| Message::Open(Open::Chat(c)));
                    sheet_row(rgb(BLUE), short(&w.title, 46), elapsed_text(now() - w.started), Some(stop), open)
                })
                .collect();
            col.push(boxed(rows));
        }
        if !a.done.is_empty() {
            col.push(heading("Done today"));
            let rows = a
                .done
                .iter()
                .map(|d| {
                    let files = if d.files == 1 { "1 file".to_string() } else { format!("{} files", d.files) };
                    let side: Element<'_, Message> = if d.undone {
                        widget::text::caption("Undone").class(muted()).into()
                    } else {
                        small_button("Undo", Message::Undo(d.id.clone()))
                    };
                    sheet_row(rgb(CITRON), short(&d.title, 40), format!("{files} · {}", clock_of(d.ended)), Some(side), Some(Message::Open(Open::Ledger)))
                })
                .collect();
            col.push(boxed(rows));
        }
        if !a.later.is_empty() {
            col.push(heading("Later"));
            let rows = a.later.iter().map(|(what, when)| sheet_row(rgb(MUTED), short(what, 40), when.clone(), None, None)).collect();
            col.push(boxed(rows));
        }
        if a.waiting.is_empty() && a.working.is_empty() && a.done.is_empty() && a.later.is_empty() {
            col.push(
                widget::container(widget::text::body("Nothing running, and nothing changed today.").class(muted()))
                    .padding([6, 4])
                    .into(),
            );
        }
        col.push(
            widget::row::with_children(vec![
                link("All history", Message::Open(Open::Ledger)),
                link("Models and trust", Message::Open(Open::Settings)),
                widget::space::horizontal().into(),
                link("Ask Demesne", Message::Open(Open::Composer)),
            ])
            .spacing(18)
            .padding([2, 4])
            .align_y(Alignment::Center)
            .into(),
        );
        let body = widget::container(widget::column::with_children(col).spacing(8))
            .width(Length::Fixed(ASK_WIDTH))
            .padding(14)
            .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                background: Some(Background::Color(Color::from_rgba8(30, 33, 42, 0.92))),
                border: Border { radius: 22.0.into(), width: 1.0, color: Color::from_rgba(1.0, 1.0, 1.0, 0.10) },
                text_color: Some(rgb(STRONG)),
                ..Default::default()
            }));
        // Without its own limits the applet pop-up is capped narrower than the
        // pill, which cut Deny and Allow off its right edge.
        self.core.applet.popup_container(body).limits(ask_limits()).into()
    }

    fn on_close_requested(&self, id: window::Id) -> Option<Message> {
        Some(Message::CloseRequested(id))
    }
}

fn muted() -> cosmic::theme::Text {
    cosmic::theme::Text::Color(rgb(MUTED))
}

/// The d. mark: a lowercase d whose full stop is blue.
fn mark<'a>(size: f32) -> Element<'a, Message> {
    widget::row::with_children(vec![
        widget::text("d").size(size).font(cosmic::font::bold()).class(cosmic::theme::Text::Color(rgb(STRONG))).into(),
        widget::text(".").size(size).font(cosmic::font::bold()).class(cosmic::theme::Text::Color(rgb(BRIGHT))).into(),
    ])
    .into()
}

/// "4:12 PM" for a moment given in seconds since the epoch.
fn clock_of(secs: f64) -> String {
    use chrono::TimeZone;
    match chrono::Local.timestamp_opt(secs as i64, 0).single() {
        Some(t) => t.format("%-I:%M %p").to_string(),
        None => String::new(),
    }
}

fn heading<'a>(text: &'static str) -> Element<'a, Message> {
    widget::container(widget::text::caption(text).class(muted())).padding([4, 4, 0, 4]).into()
}

fn link<'a>(text: &'static str, message: Message) -> Element<'a, Message> {
    widget::button::custom(widget::text::caption(text).class(cosmic::theme::Text::Color(rgb(BLUE))))
        .padding(0)
        .class(cosmic::theme::Button::Text)
        .on_press(message)
        .into()
}

fn small_button<'a>(text: &'static str, message: Message) -> Element<'a, Message> {
    widget::button::custom(widget::text::caption(text).class(cosmic::theme::Text::Color(rgb(STRONG))))
        .padding([4, 11])
        .class(cosmic::theme::Button::Custom {
            active: Box::new(|_, _| pill_button(Color::from_rgba(1.0, 1.0, 1.0, 0.08))),
            disabled: Box::new(|_| pill_button(Color::from_rgba(1.0, 1.0, 1.0, 0.05))),
            hovered: Box::new(|_, _| pill_button(Color::from_rgba(1.0, 1.0, 1.0, 0.16))),
            pressed: Box::new(|_, _| pill_button(Color::from_rgba(1.0, 1.0, 1.0, 0.16))),
        })
        .on_press(message)
        .into()
}

/// One line of the sheet: a dot, what it is, a quiet detail, and its button.
fn sheet_row<'a>(dot: Color, title: String, detail: String, side: Option<Element<'a, Message>>, open: Option<Message>) -> Element<'a, Message> {
    let dot = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
        .width(Length::Fixed(8.0))
        .height(Length::Fixed(8.0))
        .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
            background: Some(Background::Color(dot)),
            border: Border { radius: 4.0.into(), ..Default::default() },
            ..Default::default()
        }));
    let name: Element<'a, Message> = match open {
        Some(message) => widget::button::custom(widget::text::body(title).class(cosmic::theme::Text::Color(rgb(STRONG))))
            .padding(0)
            .class(cosmic::theme::Button::Text)
            .on_press(message)
            .into(),
        None => widget::text::body(title).class(cosmic::theme::Text::Color(rgb(STRONG))).into(),
    };
    let mut items: Vec<Element<'a, Message>> = vec![
        dot.into(),
        name,
        widget::space::horizontal().into(),
        widget::text::caption(detail).class(muted()).into(),
    ];
    if let Some(side) = side {
        items.push(side);
    }
    widget::row::with_children(items)
        .spacing(10)
        .align_y(Alignment::Center)
        .height(Length::Fixed(40.0))
        .padding([0, 10, 0, 14])
        .into()
}

/// Rows in one rounded box, as lists are everywhere in Demesne.
fn boxed<'a>(rows: Vec<Element<'a, Message>>) -> Element<'a, Message> {
    let mut children: Vec<Element<'a, Message>> = Vec::new();
    for (i, row) in rows.into_iter().enumerate() {
        if i > 0 {
            children.push(
                widget::container(widget::space::horizontal().width(Length::Fill))
                    .height(Length::Fixed(1.0))
                    .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                        background: Some(Background::Color(Color::from_rgba(1.0, 1.0, 1.0, 0.07))),
                        ..Default::default()
                    }))
                    .into(),
            );
        }
        children.push(row);
    }
    widget::container(widget::column::with_children(children))
        .class(cosmic::theme::Container::custom(|_| widget::container::Style {
            background: Some(Background::Color(Color::from_rgba(1.0, 1.0, 1.0, 0.04))),
            border: Border { radius: 12.0.into(), width: 1.0, color: Color::from_rgba(1.0, 1.0, 1.0, 0.07) },
            ..Default::default()
        }))
        .into()
}

impl Pulse {
    /// The ask, as Demesne's shared slim pill: one 44 px line reading
    /// planet · agent · "wants to run" · command · Deny · Allow. The reason
    /// and "Always allow" open from the agent's name.
    fn ask_pill<'a>(&'a self, w: &'a Waiting) -> Element<'a, Message> {
        let ask = &w.ask;
        let id = ask.id.clone();
        let planet_colour = planet_colour(&w.session);
        let planet = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(11.0))
            .height(Length::Fixed(11.0))
            .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
                background: Some(Background::Color(planet_colour)),
                border: Border { radius: 6.0.into(), width: 1.0, color: Color::from_rgba(1.0, 1.0, 1.0, 0.35) },
                ..Default::default()
            }));
        let name = widget::button::custom(widget::text::body(short(&w.title, 18)).font(cosmic::font::semibold()).class(cosmic::theme::Text::Color(rgb(STRONG))))
            .padding(0)
            .class(cosmic::theme::Button::Text)
            .on_press(Message::ToggleDetails);
        let deny = widget::button::custom(widget::text::body("Deny").class(cosmic::theme::Text::Color(rgb(SECONDARY))))
            .padding([6, 10])
            .class(cosmic::theme::Button::Text)
            .on_press(Message::Decide(id.clone(), "deny"));
        let allow = widget::button::custom(widget::text::body("Allow").font(cosmic::font::semibold()).class(cosmic::theme::Text::Color(rgb(0x0B1020))))
            .padding([6, 14])
            .class(cosmic::theme::Button::Custom {
                active: Box::new(|_, _| pill_button(rgb(BLUE))),
                disabled: Box::new(|_| pill_button(rgb(BLUE))),
                hovered: Box::new(|_, _| pill_button(rgb(BRIGHT))),
                pressed: Box::new(|_, _| pill_button(rgb(BRIGHT))),
            })
            .on_press(Message::Decide(id.clone(), "allow_once"));
        let pill = widget::row::with_children(vec![
            planet.into(),
            name.into(),
            widget::text::body("wants to run").class(cosmic::theme::Text::Color(rgb(SECONDARY))).into(),
            widget::text::monotext(short(&plain(&ask.summary), 30)).class(cosmic::theme::Text::Color(rgb(STRONG))).into(),
            widget::space::horizontal().into(),
            deny.into(),
            allow.into(),
        ])
        .spacing(9)
        .align_y(Alignment::Center)
        .height(Length::Fixed(44.0))
        .padding([0, 6, 0, 14]);
        let mut col: Vec<Element<'a, Message>> = Vec::new();
        if self.details {
            let always = widget::button::custom(widget::text::body(format!("Always allow {}", short(&plain(&ask.summary), 48))).class(cosmic::theme::Text::Color(rgb(BLUE))))
                .padding(0)
                .class(cosmic::theme::Button::Text)
                .on_press(Message::Decide(id, "allow_always"));
            let why = format!("{} · runs as you, so it asks", short(&w.title, 40));
            col.push(
                widget::column::with_children(vec![
                    widget::text::caption(why).class(muted()).into(),
                    always.into(),
                ])
                .spacing(6)
                .padding([10, 14, 0, 14])
                .into(),
            );
        }
        col.push(pill.into());
        widget::container(widget::column::with_children(col))
            .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                background: Some(Background::Color(rgba(AMBER, 0.07))),
                border: Border { radius: 22.0.into(), width: 1.0, color: rgba(AMBER, 0.55) },
                ..Default::default()
            }))
            .into()
    }

    fn rest_view(&self) -> Element<'_, Message> {
        let (day, time) = clock_text();
        widget::row::with_children(vec![
            widget::text::body(day).font(cosmic::font::semibold()).into(),
            widget::text::body(time).class(muted()).into(),
        ])
        .spacing(10)
        .align_y(Alignment::Center)
        .into()
    }

    fn work_view(&self, t: &Turn) -> Element<'_, Message> {
        let started = t.started.or(self.seen.as_ref().map(|s| s.1)).unwrap_or_else(now);
        if let Some(app) = &t.app {
            // Using apps: the composer has stepped aside, so the island says
            // where the agent is and what it is doing. A click peeks at the chat.
            let mut items: Vec<Element<'_, Message>> = vec![
                mark(14.0),
                widget::text::body(format!("Using {}", short(app, 28))).font(cosmic::font::semibold()).into(),
            ];
            if let Some(step) = &t.step {
                items.push(widget::text::body(short(step, 24)).class(muted()).into());
            }
            items.push(widget::text::body(elapsed_text(now() - started)).class(muted()).into());
            return widget::row::with_children(items).spacing(10).align_y(Alignment::Center).into();
        }
        let mut items: Vec<Element<'_, Message>> = vec![
            mark(14.0),
            widget::text::body(short(&t.title, 42)).font(cosmic::font::semibold()).into(),
        ];
        if t.tools > 0 {
            let word = if t.tools == 1 { "tool" } else { "tools" };
            items.push(
                widget::container(widget::text::caption(format!("{} {word}", t.tools)))
                    .padding([2, 8])
                    .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                        background: Some(Background::Color(Color::from_rgba(1.0, 1.0, 1.0, 0.07))),
                        border: Border { radius: 999.0.into(), ..Default::default() },
                        ..Default::default()
                    }))
                    .into(),
            );
        }
        items.push(widget::text::body(elapsed_text(now() - started)).class(muted()).into());
        if t.capacity > 0 {
            items.push(context_meter(t.used as f32 / t.capacity as f32));
        }
        if let Some(m) = &self.snap.model {
            items.push(widget::text::body(pretty_model(m)).class(muted()).into());
        }
        widget::row::with_children(items).spacing(10).align_y(Alignment::Center).into()
    }

    fn ask_view(&self, t: &Turn) -> Element<'_, Message> {
        let summary = t.ask.as_ref().map(|a| a.summary.as_str()).unwrap_or("");
        let dot = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(7.0))
            .height(Length::Fixed(7.0))
            .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                background: Some(Background::Color(rgb(AMBER))),
                border: Border { radius: 4.0.into(), ..Default::default() },
                ..Default::default()
            }));
        widget::row::with_children(vec![
            dot.into(),
            widget::text::body("Waiting for you").font(cosmic::font::semibold()).class(cosmic::theme::Text::Color(rgb(AMBER))).into(),
            widget::text::monotext(short(&plain(summary), 40)).class(muted()).into(),
        ])
        .spacing(10)
        .align_y(Alignment::Center)
        .into()
    }

    fn open_card(&mut self) -> Task<Message> {
        cosmic::surface::surface_task(cosmic::surface::action::app_popup(
            |_| Default::default(),
            |app: &mut Self| {
                let new_id = window::Id::unique();
                app.popup = Some(new_id);
                let mut settings = app.core.applet.get_popup_settings(
                    app.core.main_window_id().unwrap(),
                    new_id,
                    None,
                    None,
                    None,
                );
                let Rectangle { x, y, width, height } = app.rectangle;
                settings.positioner.anchor_rect = Rectangle::<i32> {
                    x: x.max(1.) as i32,
                    y: y.max(1.) as i32,
                    width: width.max(1.) as i32,
                    height: height.max(1.) as i32,
                };
                settings.positioner.size = None;
                settings.positioner.size_limits = ask_limits();
                settings
            },
            None,
        ))
    }
}

/// How full the context is: a short track that fills blue (amber past 80%).
fn context_meter<'a>(frac: f32) -> Element<'a, Message> {
    let frac = frac.clamp(0.0, 1.0);
    let colour = if frac > 0.8 { rgb(AMBER) } else { rgb(BLUE) };
    let width = 22.0;
    let fill = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
        .width(Length::Fixed((width * frac).max(2.0)))
        .height(Length::Fixed(4.0))
        .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
            background: Some(Background::Color(colour)),
            border: Border { radius: 2.0.into(), ..Default::default() },
            ..Default::default()
        }));
    widget::container(fill)
        .width(Length::Fixed(width))
        .height(Length::Fixed(4.0))
        .class(cosmic::theme::Container::custom(|_| widget::container::Style {
            background: Some(Background::Color(Color::from_rgba(1.0, 1.0, 1.0, 0.14))),
            border: Border { radius: 2.0.into(), ..Default::default() },
            ..Default::default()
        }))
        .into()
}

fn refresh() -> Task<Message> {
    cosmic::task::future(async {
        let snap = tokio::task::spawn_blocking(load).await.unwrap_or_default();
        Message::Loaded(snap)
    })
}

fn refresh_activity() -> Task<Message> {
    cosmic::task::future(async {
        let activity = tokio::task::spawn_blocking(load_activity).await.unwrap_or_default();
        Message::ActivityLoaded(activity)
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn working_names_demesnes_own_work_and_keep_agents() {
        let ps = json!([
            {"session": "engine.s1.t9", "agent": "demesne", "started": 10.0, "project": "/home/m/Work", "engine": true, "title": "Rename photos"},
            {"session": "engine.s2.t1", "agent": "demesne", "started": 11.0, "project": "", "engine": true, "title": ""},
            {"session": "claude-20261202-1", "agent": "claude", "started": 12.0, "project": "/home/m/Work/site/"}
        ]);
        let w = parse_working(&ps);
        assert_eq!(w.len(), 3);
        assert_eq!((w[0].title.as_str(), w[0].chat.as_deref()), ("Rename photos", Some("s1")));
        assert_eq!(w[1].title, "Working");
        assert_eq!((w[2].title.as_str(), w[2].chat.as_deref()), ("claude in site", None));
    }

    #[test]
    fn done_skips_unfinished_and_empty_and_marks_undone() {
        let ledger = json!([
            {"session": "engine.s1.t3", "agent": "demesne", "title": "Still going", "start": 5.0, "end": null, "files": ["a"]},
            {"session": "engine.s1.t2", "agent": "demesne", "title": "Tidy Downloads", "start": 3.0, "end": 4.0, "files": ["a", "b"], "undone": []},
            {"session": "engine.s1.t1", "agent": "demesne", "title": "Just a question", "start": 1.0, "end": 2.0, "files": []},
            {"session": "claude-1", "agent": "claude", "start": 0.5, "end": 0.9, "files": [], "undone": ["x"]}
        ]);
        let d = parse_done(&ledger, 4);
        assert_eq!(d.len(), 2);
        assert_eq!((d[0].title.as_str(), d[0].files, d[0].undone), ("Tidy Downloads", 2, false));
        assert_eq!((d[1].title.as_str(), d[1].files, d[1].undone), ("claude task", 1, true));
        assert_eq!(parse_done(&ledger, 1).len(), 1);
    }

    #[test]
    fn later_lists_errands_that_are_on() {
        let errands = json!([
            {"id": "a", "name": "Back up Work", "task": "back up ~/Work", "enabled": true, "when": {"label": "Every day at 9:00 PM"}},
            {"id": "b", "task": "old one", "enabled": false, "when": {"label": "Every hour"}},
            {"id": "c", "task": "sort invoices", "when": {}}
        ]);
        assert_eq!(
            parse_later(&errands, 3),
            vec![("Back up Work".to_string(), "Every day at 9:00 PM".to_string()), ("sort invoices".to_string(), "Later".to_string())]
        );
    }

    #[test]
    fn a_nameless_chat_is_named_by_what_was_asked() {
        let detail = json!({"session": {"turns": [
            {"id": "t1", "content": "earlier"},
            {"id": "t2", "content": "\nRename these by date\nand place\n\n<asked-from>\nin Files\n</asked-from>"}
        ]}});
        assert_eq!(asked_in(&detail, "t2").as_deref(), Some("Rename these by date"));
        assert_eq!(asked_in(&detail, "t9"), None);
        assert_eq!(asked_in(&json!({"turns": [{"id": "t1", "content": "hello"}]}), "t1").as_deref(), Some("hello"));
    }

    #[test]
    fn asks_come_from_every_pending_permission() {
        let detail = json!({"pendingPermissions": [{"permissionId": "p1", "summary": "run_command: {\"argv\":[\"ls\"]}"}, {"id": "p2", "name": "write_file"}]});
        let asks = pending_asks(&detail);
        assert_eq!(asks.len(), 2);
        assert_eq!(plain(&asks[0].summary), "ls");
        assert_eq!(asks[1], Ask { id: "p2".into(), summary: "write_file".into() });
    }
}

fn main() -> iced::Result {
    cosmic::applet::run::<Pulse>(())
}
