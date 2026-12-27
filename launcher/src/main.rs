#![windows_subsystem = "windows"]
mod assets;
mod bridge;
mod history;
mod portable;
mod view;

use anyhow::Result;
use gpui::*;
use serde_json::{Value, json};
use std::{fs, path::PathBuf, time::Duration};

#[derive(Clone)]
enum Popup {
    Field(usize),
    Seed(String),
    Award,
    Floors(Vec<i64>, String),
    Reload(i64, String),
    Notice(String),
}

struct Launcher {
    art: assets::Art,
    focus: FocusHandle,
    tx: async_channel::Sender<Value>,
    state: Value,
    profile: Value,
    values: [usize; 9],
    seed: String,
    advise: bool,
    award: bool,
    requests: std::collections::VecDeque<String>,
    offline: bool,
    popup: Option<Popup>,
    history: Option<WindowHandle<history::History>>,
}

impl Launcher {
    fn running(&self) -> bool {
        self.state["running"] == true || self.starting()
    }
    fn starting(&self) -> bool {
        self.requests.iter().any(|op| op == "start")
    }
    fn cap(&self) -> i64 {
        if self.values[6] == 2 {
            self.profile[1].as_i64().unwrap_or(-1)
        } else {
            20
        }
    }
    fn eligible(&self) -> bool {
        self.values[6] == 2 && self.cap() >= 0 && self.seed.is_empty() && self.values[7] == 0
    }
    fn send(&mut self, mut req: Value) {
        // Coalesce background polls only. Never drop a user action during a profile read.
        let op = req["op"].as_str().unwrap_or_default().to_owned();
        if self.offline
            || (op == "poll" && !self.requests.is_empty())
            || self.requests.contains(&op)
        {
            return;
        }
        req["personal"] = json!(self.values[6] == 2);
        if self.tx.try_send(req).is_ok() {
            self.requests.push_back(op);
        }
    }
    fn start(&mut self, confirmed: bool) {
        if self.running() || self.cap() < 0 || self.offline {
            return;
        }
        if self.award && !confirmed {
            self.popup = Some(Popup::Award);
            return;
        }
        let mut values = json!(self.values);
        values[2] = json!(self.seed);
        self.send(json!({"op":"start","values":values,"profile":self.profile,
            "advise":self.advise,"award":self.award,"confirmed":confirmed}));
        self.popup = None;
    }
    fn receive(&mut self, state: Value) {
        self.requests.pop_front();
        if state["running"] == true {
            self.award = false;
        }
        if self.values[6] == 2 && !state["profile"].is_null() && state["profile"] != self.profile {
            self.profile = state["profile"].clone();
            self.values[0] = self.cap().max(0) as usize;
            self.award = false;
            self.popup = None;
        }
        if let Some(err) = state["error"].as_str() {
            self.popup = Some(Popup::Notice(err.to_owned()));
        } else if let Some(list) = state["floors"].as_array() {
            let floors: Vec<_> = list.iter().filter_map(Value::as_i64).collect();
            let run = state["run"].as_str().unwrap_or_default().to_owned();
            self.popup = Some(if floors.len() == 1 {
                Popup::Reload(floors[0], run)
            } else {
                Popup::Floors(floors, run)
            });
        }
        if !state["running"].as_bool().unwrap_or(false)
            && matches!(self.popup, Some(Popup::Reload(..) | Popup::Floors(..)))
        {
            self.popup = None;
        }
        self.state = state;
    }
    fn choose(&mut self, field: usize, value: usize) {
        self.popup = None;
        if field == 6 && self.values[6] != value {
            self.profile = Value::Null;
            self.values[0] = 20;
            self.award = false;
        }
        self.values[field] = value;
        if !self.eligible() {
            self.award = false;
        }
        if field == 6 {
            self.send(json!({"op":"poll"}));
        }
    }
    fn confirm(&mut self) {
        match self.popup.take() {
            Some(Popup::Seed(s)) => {
                if s.len() > 13 || !s.bytes().all(|b| b.is_ascii_alphanumeric() && b != b'O') {
                    self.popup = Some(Popup::Notice(
                        "种子最多 13 位，字母 O 请用数字 0 代替。".into(),
                    ));
                } else {
                    self.seed = s;
                    if !self.eligible() {
                        self.award = false;
                    }
                }
            }
            Some(Popup::Award) => self.start(true),
            Some(Popup::Reload(floor, run)) => {
                self.send(json!({"op":"reload","floor":floor,"run":run}))
            }
            _ => (),
        }
    }
    fn key(&mut self, e: &KeyDownEvent, _: &mut Window, cx: &mut Context<Self>) {
        let k = &e.keystroke;
        match k.key.as_str() {
            "escape" => self.popup = None,
            "enter" => self.confirm(),
            _ => {
                if let Some(Popup::Seed(s)) = &mut self.popup {
                    match k.key.as_str() {
                        "backspace" => {
                            s.pop();
                        }
                        "delete" => s.clear(),
                        "v" if k.modifiers.control => {
                            if let Some(text) = cx.read_from_clipboard().and_then(|a| a.text()) {
                                let value = text.trim().to_ascii_uppercase();
                                if value.len() <= 13
                                    && value.bytes().all(|b| b.is_ascii_alphanumeric())
                                {
                                    *s = value;
                                } else {
                                    self.popup = Some(Popup::Notice(
                                        "种子只能包含最多 13 位字母和数字。".into(),
                                    ));
                                }
                            }
                        }
                        key if key.len() == 1
                            && key.as_bytes()[0].is_ascii_alphanumeric()
                            && !k.modifiers.control
                            && s.len() < 13 =>
                        {
                            s.push_str(&key.to_ascii_uppercase())
                        }
                        _ => (),
                    }
                }
            }
        }
        cx.notify();
    }
}

fn root() -> Result<PathBuf> {
    for base in [std::env::current_exe()?, std::env::current_dir()?] {
        for dir in base.ancestors() {
            if dir.join("app/launcher_bridge.py").is_file() {
                return Ok(dir.to_owned());
            }
        }
    }
    anyhow::bail!("请从项目目录启动")
}

fn run() -> Result<()> {
    std::env::set_current_dir(root()?)?;
    if !portable::prepare()? {
        return Ok(());
    }
    let mut art = assets::Art::load()?;
    let (tx, rx) = bridge::open("launcher_bridge.py")?;
    Application::new()
        .with_assets(assets::GameAssets::open()?)
        .run(move |cx| {
            art.register(cx).expect("原版字体加载失败");
            let screen = cx.primary_display().unwrap().bounds().size;
            let scale = (f32::from(screen.width) / 1350.)
                .min(f32::from(screen.height) / 920.)
                .min(1.);
            let bounds = Bounds::centered(None, size(px(1280. * scale), px(800. * scale)), cx);
            cx.open_window(
                WindowOptions {
                    window_bounds: Some(WindowBounds::Windowed(bounds)),
                    titlebar: Some(TitlebarOptions {
                        appears_transparent: true,
                        title: Some("Apotheosis · 杀戮尖塔 AI".into()),
                        ..Default::default()
                    }),
                    window_min_size: Some(size(px(860.), px(540.))),
                    ..Default::default()
                },
                move |window, cx| {
                    cx.new(|cx| {
                        let focus = cx.focus_handle();
                        window.focus(&focus);
                        cx.spawn(async move |this, cx| {
                            while let Ok(state) = rx.recv().await {
                                if this
                                    .update(cx, |app: &mut Launcher, cx| {
                                        let redraw = app.starting()
                                            || app.state != state
                                            || state.get("error").is_some()
                                            || state.get("floors").is_some();
                                        app.receive(state);
                                        if redraw {
                                            if let Some(win)=app.history {
                                                let _=win.update(cx, |h,_,cx|{
                                                    h.practice_progress(&app.state,app.running(),cx)
                                                });
                                            }
                                            cx.notify()
                                        }
                                    })
                                    .is_err()
                                {
                                    return;
                                }
                            }
                            let _ = this.update(cx, |app, cx| {
                                app.offline = true;
                                app.popup = Some(Popup::Notice(
                                    "启动接口已断开。请检查 Python 环境并重启启动器。".into(),
                                ));
                                cx.notify()
                            });
                        })
                        .detach();
                        cx.spawn(async move |this, cx| {
                            loop {
                                Timer::after(Duration::from_millis(1500)).await;
                                if this
                                    .update(cx, |app: &mut Launcher, _| {
                                        if app.running() || app.values[6] == 2 {
                                            app.send(json!({"op":"poll"}))
                                        }
                                    })
                                    .is_err()
                                {
                                    break;
                                }
                            }
                        })
                        .detach();
                        let mut app = Launcher {
                            art,
                            focus,
                            tx,
                            state: Value::Null,
                            profile: Value::Null,
                            values: [20, 0, 0, 1, 0, 0, 0, 0, 0],
                            seed: String::new(),
                            advise: true,
                            award: false,
                            requests: Default::default(),
                            offline: false,
                            popup: None,
                            history: None,
                        };
                        app.send(json!({"op":"poll"}));
                        app
                    })
                },
            )
            .expect("无法创建启动器窗口");
            cx.on_window_closed(|cx| {
                if cx.windows().is_empty() {
                    cx.quit()
                }
            })
            .detach();
            cx.activate(true);
        });
    Ok(())
}

fn log_error(message: String) {
    let _ = fs::create_dir_all("logs");
    let _ = fs::write("logs/launcher-error.log", message);
}

fn main() {
    // Windows resolves the native imports before entering main. The installer
    // uses this path to test the loader without opening a window or a session.
    if std::env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--check-runtime")) {
        return;
    }
    std::panic::set_hook(Box::new(|e| {
        log_error(e.to_string());
    }));
    if let Err(e) = run() {
        log_error(format!("{e:#}"));
        portable::show_error(&format!("{e:#}"));
        std::process::exit(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[::core::prelude::v1::test]
    fn confirm_during_profile_poll_is_queued_exactly_once() {
        std::env::set_current_dir(root().unwrap()).unwrap();
        let art = assets::Art::load().unwrap();
        let (tx, rx) = async_channel::unbounded();
        Application::headless().run(move |cx| {
            let mut app = Launcher {
                art,
                focus: cx.focus_handle(),
                tx,
                state: json!({"running":false}),
                profile: json!([0, 7, true]),
                values: [7, 0, 0, 1, 0, 0, 2, 0, 0],
                seed: String::new(),
                advise: true,
                award: true,
                requests: Default::default(),
                offline: false,
                popup: None,
                history: None,
            };
            app.send(json!({"op":"poll"}));
            app.start(false);
            assert!(matches!(app.popup, Some(Popup::Award)));
            app.confirm();
            app.start(true);
            assert_eq!(rx.try_recv().unwrap()["op"], "poll");
            let request = rx.try_recv().unwrap();
            assert_eq!(request["op"], "start");
            assert_eq!(request["confirmed"], true);
            assert!(rx.is_empty());
            app.receive(json!({"running":false,"profile":[0,7,true]}));
            assert!(app.starting());
            app.receive(json!({"running":true}));
            assert!(!app.starting() && app.running() && !app.award);
            cx.quit();
        });
    }
}
