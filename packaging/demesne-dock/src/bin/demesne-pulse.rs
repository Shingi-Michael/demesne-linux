//! The middle island of Demesne's top bar.
//!
//! At rest it is the date and time. While an agent works it becomes the turn:
//! the d. mark, what it is doing, how many tools it has used, how long it has
//! run, how full the context is and the model, inside a blue light that
//! breathes. When the agent stops to ask, it turns amber; a click drops a card
//! under the island to allow or deny the step, so the composer doesn't have to
//! take the screen.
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

struct Pulse {
    core: Core,
    snap: Snapshot,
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
    cosmic::iced::Limits::NONE.min_height(1.0).min_width(ASK_WIDTH).max_width(ASK_WIDTH).max_height(400.0)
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
            seen: None,
            popup: None,
            rectangle: Rectangle::default(),
            tracker: None,
            phase: 0.0,
            started_at: Instant::now(),
            details: false,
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
        // The breathing light: ~20 frames a second, only while a turn runs.
        if working {
            subs.push(iced::time::every(Duration::from_millis(50)).map(|_| Message::Frame));
        }
        Subscription::batch(subs)
    }

    fn update(&mut self, message: Message) -> Task<Message> {
        match message {
            Message::Poll => return refresh(),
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
                // The step was answered elsewhere: put the card away.
                if asked_before.is_some() && asks_now.is_none() {
                    if let Some(p) = self.popup.take() {
                        return destroy_popup(p);
                    }
                }
            }
            Message::Clicked => {
                let asking = self.snap.turn.as_ref().is_some_and(|t| t.ask.is_some());
                if let Some(p) = self.popup.take() {
                    return destroy_popup(p);
                }
                if asking {
                    self.details = false;
                    return self.open_card();
                }
                let mut cmd = std::process::Command::new("demesne-composer");
                if let Some(t) = &self.snap.turn {
                    cmd.arg("--session").arg(&t.session);
                }
                let _ = cmd.spawn();
            }
            Message::Decide(id, decision) => {
                let close = self.popup.take().map(destroy_popup);
                let send = cosmic::task::future(async move {
                    let path = format!("/v1/permissions/{id}");
                    let body = serde_json::json!({ "decision": decision });
                    let _ = tokio::task::spawn_blocking(move || engine::post(&path, &body)).await;
                    Message::Decided
                });
                return match close {
                    Some(c) => Task::batch([c, send]),
                    None => send,
                };
            }
            Message::Decided => return refresh(),
            Message::ToggleDetails => self.details = !self.details,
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

    /// The ask, as Demesne's shared slim pill: one 44 px glass line reading
    /// planet · agent · "wants to run" · command · Deny · Allow. The reason
    /// and "Always allow" open from the agent's name.
    fn view_window(&self, _id: window::Id) -> Element<'_, Message> {
        let Some((turn, ask)) = self.snap.turn.as_ref().and_then(|t| t.ask.as_ref().map(|a| (t, a))) else {
            return self.core.applet.popup_container(widget::text::body("Nothing to answer")).into();
        };
        let id = ask.id.clone();
        let planet_colour = planet_colour(&turn.session);
        let planet = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(11.0))
            .height(Length::Fixed(11.0))
            .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
                background: Some(Background::Color(planet_colour)),
                border: Border { radius: 6.0.into(), width: 1.0, color: Color::from_rgba(1.0, 1.0, 1.0, 0.35) },
                ..Default::default()
            }));
        let name = widget::button::custom(widget::text::body(short(&turn.title, 18)).font(cosmic::font::semibold()).class(cosmic::theme::Text::Color(rgb(STRONG))))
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
        .padding([0, 6, 0, 16]);
        let mut col: Vec<Element<'_, Message>> = Vec::new();
        if self.details {
            let always = widget::button::custom(widget::text::body(format!("Always allow {}", short(&plain(&ask.summary), 48))).class(cosmic::theme::Text::Color(rgb(BLUE))))
                .padding(0)
                .class(cosmic::theme::Button::Text)
                .on_press(Message::Decide(id, "allow_always"));
            let why = format!("{} · step {} · runs as you, so it asks", short(&turn.title, 40), turn.tools.max(1));
            col.push(
                widget::column::with_children(vec![
                    widget::text::caption(why).class(muted()).into(),
                    always.into(),
                ])
                .spacing(6)
                .padding([10, 16, 0, 16])
                .into(),
            );
        }
        col.push(pill.into());
        let body = widget::container(widget::column::with_children(col))
            .width(Length::Fixed(ASK_WIDTH))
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

impl Pulse {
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

fn main() -> iced::Result {
    cosmic::applet::run::<Pulse>(())
}
