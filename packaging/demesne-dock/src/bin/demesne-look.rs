//! demesne-look: what is on screen, for Demesne's point-at-anything.
//!
//!   demesne-look windows      JSON: the outputs, and the windows on the
//!                             workspaces you can see, with where they are
//!   demesne-look shot FILE    a PNG of every output (one FILE per output:
//!                             FILE for the first, FILE.<name>.png for others)
//!   demesne-look stream [--fps N] [X Y W H]
//!                             raw RGBA frames of the first output (or that
//!                             area of it, in logical pixels) on stdout, N a
//!                             second (default 30), for `demesne-capture` to
//!                             pipe into an encoder. The first line on stderr
//!                             is "size W H". Close stdin to stop.
//!
//! COSMIC tells clients where windows are (cosmic-toplevel-info v2) and lets
//! them copy the screen (ext-image-copy-capture). `demesne-point` and
//! `demesne-capture`, the Python overlays, ask this helper instead of
//! speaking Wayland themselves.

use cosmic::cctk::{
    self,
    screencopy::{
        CaptureFrame, CaptureOptions, CaptureSession, CaptureSource, FailureReason, Formats,
        ScreencopyFrameData, ScreencopyFrameDataExt, ScreencopyHandler, ScreencopySessionData,
        ScreencopySessionDataExt, ScreencopyState,
    },
    sctk::{
        self,
        output::{OutputHandler, OutputState},
        registry::{ProvidesRegistryState, RegistryState},
        shm::{raw::RawPool, Shm, ShmHandler},
    },
    toplevel_info::{ToplevelInfoHandler, ToplevelInfoState},
    wayland_client::{
        delegate_noop,
        globals::registry_queue_init,
        protocol::{wl_buffer, wl_output, wl_shm},
        Connection, QueueHandle, WEnum,
    },
    wayland_protocols::ext::{
        foreign_toplevel_list::v1::client::ext_foreign_toplevel_handle_v1,
        workspace::v1::client::ext_workspace_handle_v1,
    },
    workspace::{WorkspaceHandler, WorkspaceState},
};
use cctk::cosmic_protocols::toplevel_info::v1::client::zcosmic_toplevel_handle_v1;
use serde_json::json;
use std::{
    fs,
    io::{self, Read, Write},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};

struct App {
    registry_state: RegistryState,
    output_state: OutputState,
    shm: Option<Shm>,
    toplevels: Option<ToplevelInfoState>,
    workspaces: Option<WorkspaceState>,
    screencopy: Option<ScreencopyState>,
    shots_done: usize,
    shots_ok: usize,
    stream: Option<Stream>,
}

/// A running `stream`: one buffer captured again and again; the newest
/// frame (cropped) waits in `latest` for the writer thread.
struct Stream {
    /// Logical area of the output, or None for all of it.
    area: Option<(i32, i32, i32, i32)>,
    logical: (i32, i32),
    buffer: Option<(RawPool, wl_buffer::WlBuffer, (u32, u32))>,
    session: Option<CaptureSession>,
    crop: (usize, usize, usize, usize),
    latest: Arc<Mutex<Option<Vec<u8>>>>,
}

impl ProvidesRegistryState for App {
    fn registry(&mut self) -> &mut RegistryState {
        &mut self.registry_state
    }
    sctk::registry_handlers!(OutputState);
}

impl OutputHandler for App {
    fn output_state(&mut self) -> &mut OutputState {
        &mut self.output_state
    }
    fn new_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
    fn update_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
    fn output_destroyed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
}

impl ShmHandler for App {
    fn shm_state(&mut self) -> &mut Shm {
        self.shm.as_mut().expect("wl_shm")
    }
}

impl ToplevelInfoHandler for App {
    fn toplevel_info_state(&mut self) -> &mut ToplevelInfoState {
        self.toplevels.as_mut().expect("toplevel info")
    }
    fn new_toplevel(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &ext_foreign_toplevel_handle_v1::ExtForeignToplevelHandleV1) {}
    fn update_toplevel(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &ext_foreign_toplevel_handle_v1::ExtForeignToplevelHandleV1) {}
    fn toplevel_closed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &ext_foreign_toplevel_handle_v1::ExtForeignToplevelHandleV1) {}
}

impl WorkspaceHandler for App {
    fn workspace_state(&mut self) -> &mut WorkspaceState {
        self.workspaces.as_mut().expect("workspaces")
    }
    fn done(&mut self) {}
}

struct SessionData {
    session_data: ScreencopySessionData,
    path: String,
}

impl ScreencopySessionDataExt for SessionData {
    fn screencopy_session_data(&self) -> &ScreencopySessionData {
        &self.session_data
    }
}

struct FrameData {
    frame_data: ScreencopyFrameData,
    path: String,
    /// None while streaming: the buffer lives in `App::stream`.
    pool: Option<Mutex<RawPool>>,
    size: (u32, u32),
}

impl ScreencopyFrameDataExt for FrameData {
    fn screencopy_frame_data(&self) -> &ScreencopyFrameData {
        &self.frame_data
    }
}

impl ScreencopyHandler for App {
    fn screencopy_state(&mut self) -> &mut ScreencopyState {
        self.screencopy.as_mut().expect("screencopy")
    }

    fn init_done(&mut self, _: &Connection, qh: &QueueHandle<Self>, session: &CaptureSession, formats: &Formats) {
        if self.stream.is_some() {
            self.stream_init(qh, session, formats);
            return;
        }
        let (width, height) = formats.buffer_size;
        let shm = self.shm.as_ref().expect("wl_shm");
        let mut pool = RawPool::new(width as usize * height as usize * 4, shm).expect("shm pool");
        // Abgr8888 in Wayland's little-endian naming is R,G,B,A bytes: PNG's RGBA.
        let buffer = pool.create_buffer(0, width as i32, height as i32, width as i32 * 4, wl_shm::Format::Abgr8888, (), qh);
        let path = session.data::<SessionData>().map(|d| d.path.clone()).unwrap_or_default();
        session.capture(&buffer, &[], qh, FrameData {
            frame_data: ScreencopyFrameData::default(),
            path,
            pool: Some(Mutex::new(pool)),
            size: formats.buffer_size,
        });
    }

    fn stopped(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &CaptureSession) {}

    fn ready(&mut self, _: &Connection, qh: &QueueHandle<Self>, frame: &CaptureFrame, _: cctk::screencopy::Frame) {
        let data = frame.data::<FrameData>().expect("frame data");
        let Some(pool) = data.pool.as_ref() else {
            self.stream_ready(qh);
            return;
        };
        let mut pool = pool.lock().unwrap();
        let written = (|| -> Result<(), Box<dyn std::error::Error>> {
            let file = io::BufWriter::new(fs::File::create(&data.path)?);
            let mut encoder = png::Encoder::new(file, data.size.0, data.size.1);
            encoder.set_color(png::ColorType::Rgba);
            encoder.set_depth(png::BitDepth::Eight);
            encoder.set_compression(png::Compression::Fast);
            let mut writer = encoder.write_header()?;
            writer.write_image_data(pool.mmap())?;
            Ok(())
        })();
        match written {
            Ok(()) => self.shots_ok += 1,
            Err(e) => eprintln!("demesne-look: {}: {e}", data.path),
        }
        self.shots_done += 1;
    }

    fn failed(&mut self, _: &Connection, qh: &QueueHandle<Self>, _: &CaptureFrame, reason: WEnum<FailureReason>) {
        if self.stream.is_some() {
            // A missed frame (say, mid-resize): ask again, the writer keeps
            // repeating the last good one meanwhile.
            if matches!(reason, WEnum::Value(FailureReason::Stopped)) {
                eprintln!("demesne-look: the compositor stopped the stream");
                std::process::exit(1);
            }
            std::thread::sleep(Duration::from_millis(10));
            self.stream_capture(qh);
            return;
        }
        eprintln!("demesne-look: capture failed: {reason:?}");
        self.shots_done += 1;
    }
}

impl App {
    fn stream_init(&mut self, qh: &QueueHandle<Self>, session: &CaptureSession, formats: &Formats) {
        let (bw, bh) = formats.buffer_size;
        let shm = self.shm.as_ref().expect("wl_shm");
        let st = self.stream.as_mut().unwrap();
        let first = st.buffer.is_none();
        let mut pool = RawPool::new(bw as usize * bh as usize * 4, shm).expect("shm pool");
        let buffer = pool.create_buffer(0, bw as i32, bh as i32, bw as i32 * 4, wl_shm::Format::Abgr8888, (), qh);
        st.buffer = Some((pool, buffer, (bw, bh)));
        st.session = Some(session.clone());
        if first {
            // Logical area -> buffer pixels, even sizes for the encoder.
            let sx = bw as f64 / st.logical.0.max(1) as f64;
            let sy = bh as f64 / st.logical.1.max(1) as f64;
            let (x, y, w, h) = st.area.unwrap_or((0, 0, st.logical.0, st.logical.1));
            let x0 = ((x as f64 * sx).round().max(0.0) as usize).min(bw as usize - 2);
            let y0 = ((y as f64 * sy).round().max(0.0) as usize).min(bh as usize - 2);
            let mut w = ((w as f64 * sx).round() as usize).min(bw as usize - x0).max(2);
            let mut h = ((h as f64 * sy).round() as usize).min(bh as usize - y0).max(2);
            w -= w % 2;
            h -= h % 2;
            st.crop = (x0, y0, w, h);
            eprintln!("size {w} {h}");
        }
        self.stream_capture(qh);
    }

    fn stream_capture(&mut self, qh: &QueueHandle<Self>) {
        let st = self.stream.as_ref().unwrap();
        if let (Some(session), Some((_, buffer, size))) = (st.session.as_ref(), st.buffer.as_ref()) {
            session.capture(buffer, &[], qh, FrameData {
                frame_data: ScreencopyFrameData::default(),
                path: String::new(),
                pool: None,
                size: *size,
            });
        }
    }

    fn stream_ready(&mut self, qh: &QueueHandle<Self>) {
        {
            let st = self.stream.as_mut().unwrap();
            let (x0, y0, w, h) = st.crop;
            if let Some((pool, _, (bw, _))) = st.buffer.as_mut() {
                let stride = *bw as usize * 4;
                let src = pool.mmap();
                let mut out = Vec::with_capacity(w * h * 4);
                for row in y0..y0 + h {
                    let start = row * stride + x0 * 4;
                    out.extend_from_slice(&src[start..start + w * 4]);
                }
                *st.latest.lock().unwrap() = Some(out);
            }
        }
        self.stream_capture(qh);
    }
}

/// Write the newest frame `fps` times a second, so the video keeps time even
/// when nothing on screen changes (and no new frame arrives). Ends the
/// process when stdin closes or stdout goes away.
fn stream_writer(latest: Arc<Mutex<Option<Vec<u8>>>>, fps: u32, stop: Arc<AtomicBool>) {
    let mut out = io::stdout().lock();
    let tick = Duration::from_secs_f64(1.0 / fps.max(1) as f64);
    let mut start = None;
    let mut written: u32 = 0;
    loop {
        let frame = latest.lock().unwrap().clone();
        let Some(frame) = frame else {
            if stop.load(Ordering::Relaxed) {
                std::process::exit(1);
            }
            std::thread::sleep(Duration::from_millis(5));
            continue;
        };
        let t0 = *start.get_or_insert_with(Instant::now);
        if out.write_all(&frame).is_err() {
            std::process::exit(0);
        }
        written += 1;
        if stop.load(Ordering::Relaxed) {
            let _ = out.flush();
            std::process::exit(0);
        }
        let next = t0 + tick * written;
        let now = Instant::now();
        if next > now {
            std::thread::sleep(next - now);
        }
    }
}

sctk::delegate_output!(App);
sctk::delegate_registry!(App);
sctk::delegate_shm!(App);
cctk::delegate_toplevel_info!(App);
cctk::delegate_workspace!(App);
cctk::delegate_screencopy!(App);
delegate_noop!(App: ignore wl_buffer::WlBuffer);

fn outputs_json(app: &App) -> Vec<serde_json::Value> {
    app.output_state
        .outputs()
        .filter_map(|o| {
            let info = app.output_state.info(&o)?;
            let (x, y) = info.logical_position.unwrap_or((0, 0));
            let (w, h) = info.logical_size.unwrap_or((0, 0));
            Some(json!({"name": info.name, "x": x, "y": y, "width": w, "height": h, "scale": info.scale_factor}))
        })
        .collect()
}

fn windows(app: &App) -> serde_json::Value {
    let mut out = Vec::new();
    let active_ws: Vec<_> = app
        .workspaces
        .as_ref()
        .map(|ws| {
            ws.workspaces()
                .filter(|w| w.state.contains(ext_workspace_handle_v1::State::Active))
                .map(|w| w.handle.clone())
                .collect()
        })
        .unwrap_or_default();
    if let Some(tl) = app.toplevels.as_ref() {
        for t in tl.toplevels() {
            let minimized = t.state.contains(&zcosmic_toplevel_handle_v1::State::Minimized);
            // A window on a workspace nobody is looking at isn't on screen.
            let shown = active_ws.is_empty() || t.workspace.is_empty() || t.workspace.iter().any(|w| active_ws.contains(w));
            if minimized || !shown {
                continue;
            }
            for (output, g) in &t.geometry {
                let (ox, oy) = app
                    .output_state
                    .info(output)
                    .and_then(|i| i.logical_position)
                    .unwrap_or((0, 0));
                out.push(json!({
                    "title": t.title,
                    "app_id": t.app_id,
                    "x": ox + g.x, "y": oy + g.y, "width": g.width, "height": g.height,
                    "active": t.state.contains(&zcosmic_toplevel_handle_v1::State::Activated),
                    "maximized": t.state.contains(&zcosmic_toplevel_handle_v1::State::Maximized),
                    "fullscreen": t.state.contains(&zcosmic_toplevel_handle_v1::State::Fullscreen),
                    "sticky": t.state.contains(&zcosmic_toplevel_handle_v1::State::Sticky),
                }));
            }
        }
    }
    json!({"outputs": outputs_json(app), "windows": out})
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let cmd = args.get(1).map(String::as_str).unwrap_or("");
    fn usage() -> ! {
        eprintln!("usage: demesne-look windows | demesne-look shot FILE.png | demesne-look stream [--fps N] [X Y W H]");
        std::process::exit(2)
    }
    if !matches!(cmd, "windows" | "shot" | "stream") || (cmd == "shot" && args.len() < 3) {
        usage();
    }
    let mut fps = 30u32;
    let mut area = None;
    if cmd == "stream" {
        let mut nums = Vec::new();
        let mut it = args[2..].iter();
        while let Some(a) = it.next() {
            if a == "--fps" {
                fps = it.next().and_then(|v| v.parse().ok()).unwrap_or_else(|| usage());
            } else {
                nums.push(a.parse::<i32>().unwrap_or_else(|_| usage()));
            }
        }
        match nums.len() {
            0 => {}
            4 => area = Some((nums[0], nums[1], nums[2], nums[3])),
            _ => usage(),
        }
    }
    let capturing = cmd == "shot" || cmd == "stream";
    let conn = Connection::connect_to_env().unwrap_or_else(|e| {
        eprintln!("demesne-look: no Wayland display: {e}");
        std::process::exit(1)
    });
    let (globals, mut queue) = registry_queue_init::<App>(&conn).expect("registry");
    let qh = queue.handle();
    let registry_state = RegistryState::new(&globals);
    let output_state = OutputState::new(&globals, &qh);
    let mut app = App {
        shm: if capturing { Shm::bind(&globals, &qh).ok() } else { None },
        toplevels: if cmd == "windows" { ToplevelInfoState::try_new(&registry_state, &qh) } else { None },
        workspaces: if cmd == "windows" { Some(WorkspaceState::new(&registry_state, &qh)) } else { None },
        screencopy: if capturing { Some(ScreencopyState::new(&globals, &qh)) } else { None },
        registry_state,
        output_state,
        shots_done: 0,
        shots_ok: 0,
        stream: None,
    };
    // Outputs, then toplevel handles, then their cosmic details and done.
    for _ in 0..3 {
        queue.roundtrip(&mut app).expect("roundtrip");
    }

    if cmd == "windows" {
        // cosmic-comp sends a window's cosmic details (state, geometry) on its
        // next refresh, after the roundtrip that asked for them; without this
        // wait every window comes back without a position and the list is
        // empty, so Point at anything only ever offers the whole screen.
        // A window only shows up in toplevels() once its cosmic details are
        // done, so wait until the list is non-empty and every window in it
        // has a position (or 800 ms pass: a desktop with no windows at all).
        let started = std::time::Instant::now();
        while let Some(tl) = app.toplevels.as_ref() {
            let mut any = false;
            let mut waiting = false;
            for t in tl.toplevels() {
                any = true;
                waiting |= t.geometry.is_empty()
                    && !t.state.contains(&zcosmic_toplevel_handle_v1::State::Minimized);
            }
            if (any && !waiting) || started.elapsed() > std::time::Duration::from_millis(800) {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(20));
            queue.roundtrip(&mut app).expect("roundtrip");
        }
        if app.toplevels.is_none() {
            eprintln!("demesne-look: this compositor doesn't share window positions");
        }
        println!("{}", windows(&app));
        return;
    }

    if app.shm.is_none() {
        eprintln!("demesne-look: no wl_shm");
        std::process::exit(1);
    }
    if cmd == "stream" {
        let Some(output) = app.output_state.outputs().next() else {
            eprintln!("demesne-look: no output");
            std::process::exit(1);
        };
        let logical = app.output_state.info(&output).and_then(|i| i.logical_size).unwrap_or((0, 0));
        let latest = Arc::new(Mutex::new(None));
        app.stream = Some(Stream {
            area,
            logical,
            buffer: None,
            session: None,
            crop: (0, 0, 0, 0),
            latest: latest.clone(),
        });
        let capturer = app.screencopy.as_ref().unwrap().capturer().clone();
        let _session = capturer
            .create_session(&CaptureSource::Output(output.clone()), CaptureOptions::empty(), &qh, SessionData {
                session_data: ScreencopySessionData::default(),
                path: String::new(),
            })
            .unwrap_or_else(|e| {
                eprintln!("demesne-look: can't capture: {e:?}");
                std::process::exit(1)
            });
        let stop = Arc::new(AtomicBool::new(false));
        {
            let stop = stop.clone();
            std::thread::spawn(move || {
                let mut sink = [0u8; 256];
                let mut stdin = io::stdin();
                while matches!(stdin.read(&mut sink), Ok(n) if n > 0) {}
                stop.store(true, Ordering::Relaxed);
            });
        }
        std::thread::spawn(move || stream_writer(latest, fps, stop));
        loop {
            queue.blocking_dispatch(&mut app).expect("dispatch");
        }
    }

    let base = args[2].clone();
    let outputs: Vec<_> = app.output_state.outputs().collect();
    let mut sessions = Vec::new();
    for (i, output) in outputs.iter().enumerate() {
        let name = app.output_state.info(output).and_then(|i| i.name).unwrap_or_else(|| i.to_string());
        let path = if i == 0 { base.clone() } else { format!("{base}.{name}.png") };
        let capturer = app.screencopy.as_ref().unwrap().capturer().clone();
        match capturer.create_session(&CaptureSource::Output(output.clone()), CaptureOptions::empty(), &qh, SessionData {
            session_data: ScreencopySessionData::default(),
            path,
        }) {
            Ok(s) => sessions.push(s),
            Err(e) => eprintln!("demesne-look: can't capture {name}: {e:?}"),
        }
    }
    while app.shots_done < sessions.len() {
        queue.blocking_dispatch(&mut app).expect("dispatch");
    }
    std::process::exit(if app.shots_ok > 0 { 0 } else { 1 });
}
