//! Demesne's agents as planets in the COSMIC dock.
//!
//! One planet per recent chat in the Demesne engine (the agent harness's
//! daemon on 127.0.0.1:7337), after a hairline that splits them from the apps
//! (the dock design "A · Slim capsule"). A working agent's planet wears the
//! top bar's breathing blue light as a ring; one that waits for you wears a
//! still amber ring (amber only ever means "waiting"); a ready one is plain and
//! an asleep one dimmed. Hover for its name; click to open it in the composer.

use cosmic::app::{Core, Task};
use cosmic::iced::{self, Alignment, Background, Border, Color, Length, Subscription};
use cosmic::widget;
use cosmic::Element;
use std::io::{Read, Write};
use std::net::TcpStream;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const APP_ID: &str = "org.demesne.AgentPlanets";
const MAX_PLANETS: usize = 4;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum State {
    Working,
    Asks,
    Ready,
    Asleep,
}

#[derive(Clone, Debug)]
struct Agent {
    id: String,
    title: String,
    state: State,
}

struct Planets {
    core: Core,
    agents: Vec<Agent>,
    online: bool,
    started_at: Instant,
    /// The breath of the working ring, 0..1.
    phase: f32,
}

#[derive(Clone, Debug)]
enum Message {
    Tick,
    Frame,
    Loaded(Option<Vec<Agent>>),
    Open(Option<String>),
    Surface(cosmic::surface::Action<Message>),
}

fn rgb(hex: u32) -> Color {
    Color::from_rgb8((hex >> 16) as u8, (hex >> 8) as u8, hex as u8)
}

// The planets' own colours, from the harness's Milky Way art.
const PLANET_COLOURS: [u32; 5] = [0x8FB0FB, 0xC9A27A, 0x7FC4C0, 0xB79BE8, 0xE0A3B5];

fn planet_colour(id: &str) -> Color {
    let h = id.bytes().fold(0u32, |a, b| a.wrapping_mul(31).wrapping_add(b as u32));
    rgb(PLANET_COLOURS[(h as usize) % PLANET_COLOURS.len()])
}

const BLUE_BRIGHT: u32 = 0xA9C4FF;
const AMBER: u32 = 0xE7B96A;

fn state_word(state: State) -> &'static str {
    match state {
        State::Working => "working",
        State::Asks => "waiting for you",
        State::Ready => "ready",
        State::Asleep => "asleep",
    }
}

// ---- the engine ------------------------------------------------------------

fn token() -> Option<String> {
    let home = std::env::var("HOME").ok()?;
    let dir = std::env::var("DEMESNE_DATA_DIR").unwrap_or(format!("{home}/.demesne"));
    std::fs::read_to_string(format!("{dir}/daemon.token")).ok().map(|t| t.trim().to_string())
}

fn get(path: &str) -> Option<serde_json::Value> {
    let token = token()?;
    let addr = "127.0.0.1:7337".parse().ok()?;
    let mut stream = TcpStream::connect_timeout(&addr, Duration::from_millis(400)).ok()?;
    stream.set_read_timeout(Some(Duration::from_secs(3))).ok()?;
    write!(
        stream,
        "GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {token}\r\nAccept: application/json\r\nConnection: close\r\n\r\n"
    )
    .ok()?;
    let mut raw = Vec::new();
    stream.read_to_end(&mut raw).ok()?;
    let split = raw.windows(4).position(|w| w == b"\r\n\r\n")?;
    let head = String::from_utf8_lossy(&raw[..split]).to_ascii_lowercase();
    if !head.starts_with("http/1.1 200") {
        return None;
    }
    let mut body = raw[split + 4..].to_vec();
    if head.contains("transfer-encoding: chunked") {
        body = dechunk(&body)?;
    }
    serde_json::from_slice(&body).ok()
}

fn dechunk(mut data: &[u8]) -> Option<Vec<u8>> {
    let mut out = Vec::new();
    loop {
        let line_end = data.windows(2).position(|w| w == b"\r\n")?;
        let size_str = std::str::from_utf8(&data[..line_end]).ok()?;
        let size = usize::from_str_radix(size_str.split(';').next()?.trim(), 16).ok()?;
        data = &data[line_end + 2..];
        if size == 0 {
            return Some(out);
        }
        out.extend_from_slice(data.get(..size)?);
        data = data.get(size + 2..)?;
    }
}

/// Seconds since the epoch of an RFC 3339 UTC time ("2026-11-30T07:26:23.020Z").
fn epoch_seconds(stamp: &str) -> Option<i64> {
    let b = stamp.as_bytes();
    if b.len() < 19 {
        return None;
    }
    let num = |r: std::ops::Range<usize>| stamp.get(r)?.parse::<i64>().ok();
    let (y, m, d) = (num(0..4)?, num(5..7)?, num(8..10)?);
    let (hh, mm, ss) = (num(11..13)?, num(14..16)?, num(17..19)?);
    // Days from civil (Howard Hinnant's algorithm).
    let y = if m <= 2 { y - 1 } else { y };
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = y - era * 400;
    let mp = (m + 9) % 12;
    let doy = (153 * mp + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    let days = era * 146097 + doe - 719468;
    Some(days * 86400 + hh * 3600 + mm * 60 + ss)
}

fn load() -> Option<Vec<Agent>> {
    let status = get("/v1/status")?;
    let sessions = get("/v1/sessions")?;
    let active: Vec<String> = status["active"]
        .as_array()
        .map(|a| a.iter().filter_map(|s| s["id"].as_str().map(str::to_string)).collect())
        .unwrap_or_default();
    let now = SystemTime::now().duration_since(UNIX_EPOCH).ok()?.as_secs() as i64;
    let mut list: Vec<(i64, Agent)> = Vec::new();
    for s in sessions["sessions"].as_array()? {
        let Some(id) = s["id"].as_str() else { continue };
        if !s["archivedAt"].is_null() {
            continue;
        }
        let updated = s["updatedAt"].as_str().and_then(epoch_seconds).unwrap_or(0);
        let is_active = active.iter().any(|a| a == id);
        // Planets are the chats of the last three days, and anything running.
        if !is_active && now - updated > 3 * 86400 {
            continue;
        }
        let mut state = if is_active {
            State::Working
        } else if now - updated < 3600 {
            State::Ready
        } else {
            State::Asleep
        };
        if is_active {
            if let Some(detail) = get(&format!("/v1/sessions/{id}")) {
                if detail["pendingPermissions"].as_array().is_some_and(|p| !p.is_empty())
                    || detail["pendingQuestions"].as_array().is_some_and(|p| !p.is_empty())
                {
                    state = State::Asks;
                }
            }
        }
        let title = s["title"].as_str().unwrap_or("Chat").to_string();
        let folder = s["workspace"]["root"]
            .as_str()
            .and_then(|r| r.rsplit('/').next())
            .unwrap_or("")
            .to_string();
        let title = if folder.is_empty() || title == "New session" {
            if folder.is_empty() { title } else { format!("Demesne · {folder}") }
        } else {
            title
        };
        list.push((updated, Agent { id: id.to_string(), title, state }));
    }
    // Running and asking first, then the most recent.
    list.sort_by_key(|(updated, a)| (matches!(a.state, State::Ready | State::Asleep), -updated));
    Some(list.into_iter().take(MAX_PLANETS).map(|(_, a)| a).collect())
}

// ---- the applet ------------------------------------------------------------

impl cosmic::Application for Planets {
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
        (Self { core, agents: Vec::new(), online: false, started_at: Instant::now(), phase: 1.0 }, refresh())
    }

    fn style(&self) -> Option<iced::theme::Style> {
        Some(cosmic::applet::style())
    }

    fn subscription(&self) -> Subscription<Message> {
        let mut subs = vec![iced::time::every(Duration::from_secs(2)).map(|_| Message::Tick)];
        // The breathing ring: ~20 frames a second, only while an agent works.
        if self.agents.iter().any(|a| a.state == State::Working) {
            subs.push(iced::time::every(Duration::from_millis(50)).map(|_| Message::Frame));
        }
        Subscription::batch(subs)
    }

    fn update(&mut self, message: Message) -> Task<Message> {
        match message {
            Message::Tick => return refresh(),
            Message::Frame => {
                // One breath every 3.2 s, the same as the top bar's pulse.
                let t = self.started_at.elapsed().as_secs_f32();
                self.phase = (t / 3.2 * std::f32::consts::TAU).sin() * 0.5 + 0.5;
            }
            Message::Loaded(Some(agents)) => {
                self.online = true;
                self.agents = agents;
            }
            Message::Loaded(None) => self.online = false,
            Message::Open(id) => {
                let mut cmd = std::process::Command::new("demesne-composer");
                if let Some(id) = id {
                    cmd.arg("--session").arg(id);
                }
                let _ = cmd.spawn();
            }
            Message::Surface(action) => {
                return cosmic::task::message(cosmic::Action::Surface(action));
            }
        }
        Task::none()
    }

    fn view(&self) -> Element<'_, Message> {
        let (size, _) = self.core.applet.suggested_size(false);
        let size = f32::from(size);
        let horizontal = self.core.applet.is_horizontal();
        let mut items: Vec<Element<'_, Message>> = vec![self.hairline(size, horizontal)];
        if self.agents.is_empty() {
            // One quiet planet: the composer, before any chat exists.
            let label = if self.online { "Demesne · no chats yet" } else { "Demesne engine is starting" };
            items.push(self.planet(size, rgb(0x8FB0FB), State::Asleep, label.to_string(), None));
        }
        for a in &self.agents {
            let label = format!("{} · {}", a.title, state_word(a.state));
            items.push(self.planet(size, planet_colour(&a.id), a.state, label, Some(a.id.clone())));
        }
        let content: Element<'_, Message> = if horizontal {
            widget::row::with_children(items).spacing(2).align_y(Alignment::Center).into()
        } else {
            widget::column::with_children(items).spacing(2).align_x(Alignment::Center).into()
        };
        self.core.applet.autosize_window(content).into()
    }
}

impl Planets {
    /// The hairline between the pinned apps and the agents.
    fn hairline(&self, size: f32, horizontal: bool) -> Element<'_, Message> {
        let long = size * 0.7;
        let (w, h) = if horizontal { (1.0, long) } else { (long, 1.0) };
        let line = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(w))
            .height(Length::Fixed(h))
            .class(cosmic::theme::Container::custom(|_| widget::container::Style {
                background: Some(Background::Color(Color { a: 0.12, ..Color::WHITE })),
                ..Default::default()
            }));
        let pad = if horizontal { [0.0, 6.0] } else { [6.0, 0.0] };
        widget::container(line).padding(pad).into()
    }

    fn planet(&self, size: f32, colour: Color, state: State, label: String, id: Option<String>) -> Element<'_, Message> {
        let body = (size * 0.42).round();
        let ring = (size * 0.74).round();
        let dim = if state == State::Asleep { 0.4 } else { 1.0 };
        let sphere = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(body))
            .height(Length::Fixed(body))
            .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
                background: Some(Background::Color(Color { a: dim, ..colour })),
                border: Border { radius: (body / 2.0).into(), width: 1.0, color: Color { a: 0.25 * dim, ..Color::WHITE } },
                ..Default::default()
            }));
        // Working: the blue light breathing (35%..100%). Waiting: still amber.
        let ring_colour = match state {
            State::Working => Some(Color { a: 0.35 + 0.65 * self.phase, ..rgb(BLUE_BRIGHT) }),
            State::Asks => Some(rgb(AMBER)),
            State::Ready | State::Asleep => None,
        };
        let halo = widget::container(widget::space::horizontal().width(Length::Fixed(0.0)))
            .width(Length::Fixed(ring))
            .height(Length::Fixed(ring))
            .class(cosmic::theme::Container::custom(move |_| widget::container::Style {
                border: Border {
                    radius: (ring / 2.0).into(),
                    width: if ring_colour.is_some() { 1.5 } else { 0.0 },
                    color: ring_colour.unwrap_or(Color::TRANSPARENT),
                },
                ..Default::default()
            }));
        let planet = iced::widget::stack![
            widget::container(halo).center(Length::Fixed(size)),
            widget::container(sphere).center(Length::Fixed(size)),
        ]
        .width(Length::Fixed(size))
        .height(Length::Fixed(size));
        let button = self.core.applet.button_from_element(planet, false).on_press(Message::Open(id));
        self.core
            .applet
            .applet_tooltip(button, label, false, Message::Surface, None)
            .into()
    }
}

fn refresh() -> Task<Message> {
    cosmic::task::future(async {
        let agents = tokio::task::spawn_blocking(load).await.ok().flatten();
        Message::Loaded(agents)
    })
}

fn main() -> iced::Result {
    cosmic::applet::run::<Planets>(())
}
