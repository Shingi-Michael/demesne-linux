//! demesne-look: what is on screen, for Demesne's point-at-anything.
//!
//!   demesne-look windows      JSON: the outputs, and the windows on the
//!                             workspaces you can see, with where they are
//!   demesne-look shot FILE    a PNG of every output (one FILE per output:
//!                             FILE for the first, FILE.<name>.png for others)
//!
//! COSMIC tells clients where windows are (cosmic-toplevel-info v2) and lets
//! them copy the screen (ext-image-copy-capture). `demesne-point`, the Python
//! overlay, asks this helper instead of speaking Wayland itself.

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
use std::{fs, io, sync::Mutex};

struct App {
    registry_state: RegistryState,
    output_state: OutputState,
    shm: Option<Shm>,
    toplevels: Option<ToplevelInfoState>,
    workspaces: Option<WorkspaceState>,
    screencopy: Option<ScreencopyState>,
    shots_done: usize,
    shots_ok: usize,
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
    pool: Mutex<RawPool>,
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
        let (width, height) = formats.buffer_size;
        let shm = self.shm.as_ref().expect("wl_shm");
        let mut pool = RawPool::new(width as usize * height as usize * 4, shm).expect("shm pool");
        // Abgr8888 in Wayland's little-endian naming is R,G,B,A bytes: PNG's RGBA.
        let buffer = pool.create_buffer(0, width as i32, height as i32, width as i32 * 4, wl_shm::Format::Abgr8888, (), qh);
        let path = session.data::<SessionData>().map(|d| d.path.clone()).unwrap_or_default();
        session.capture(&buffer, &[], qh, FrameData {
            frame_data: ScreencopyFrameData::default(),
            path,
            pool: Mutex::new(pool),
            size: formats.buffer_size,
        });
    }

    fn stopped(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &CaptureSession) {}

    fn ready(&mut self, _: &Connection, _: &QueueHandle<Self>, frame: &CaptureFrame, _: cctk::screencopy::Frame) {
        let data = frame.data::<FrameData>().expect("frame data");
        let mut pool = data.pool.lock().unwrap();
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

    fn failed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &CaptureFrame, reason: WEnum<FailureReason>) {
        eprintln!("demesne-look: capture failed: {reason:?}");
        self.shots_done += 1;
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
    if !matches!(cmd, "windows" | "shot") || (cmd == "shot" && args.len() < 3) {
        eprintln!("usage: demesne-look windows | demesne-look shot FILE.png");
        std::process::exit(2);
    }
    let conn = Connection::connect_to_env().unwrap_or_else(|e| {
        eprintln!("demesne-look: no Wayland display: {e}");
        std::process::exit(1)
    });
    let (globals, mut queue) = registry_queue_init::<App>(&conn).expect("registry");
    let qh = queue.handle();
    let registry_state = RegistryState::new(&globals);
    let output_state = OutputState::new(&globals, &qh);
    let mut app = App {
        shm: if cmd == "shot" { Shm::bind(&globals, &qh).ok() } else { None },
        toplevels: if cmd == "windows" { ToplevelInfoState::try_new(&registry_state, &qh) } else { None },
        workspaces: if cmd == "windows" { Some(WorkspaceState::new(&registry_state, &qh)) } else { None },
        screencopy: if cmd == "shot" { Some(ScreencopyState::new(&globals, &qh)) } else { None },
        registry_state,
        output_state,
        shots_done: 0,
        shots_ok: 0,
    };
    // Outputs, then toplevel handles, then their cosmic details and done.
    for _ in 0..3 {
        queue.roundtrip(&mut app).expect("roundtrip");
    }

    if cmd == "windows" {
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
