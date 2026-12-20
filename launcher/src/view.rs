use super::*;
use gpui::prelude::*;
use std::sync::Arc;

const IVORY: u32 = 0xffedca;
const GOLD: u32 = 0xffcf64;
const DIM: u32 = 0xacaeac;
const LABELS: [&str; 9] = [
    "进阶等级",
    "游戏语言",
    "游戏种子",
    "窗口分辨率",
    "操作间隔",
    "结算后",
    "运行环境",
    "主动 SL 策略",
    "读档上限",
];

const FIELDS: [(f32, f32); 9] = [
    (91., 309.),
    (91., 368.),
    (91., 427.),
    (486., 309.),
    (486., 368.),
    (486., 427.),
    (91., 522.),
    (486., 522.),
    (486., 579.),
];
fn field_width(i: usize) -> f32 {
    match i {
        6 => 218.,
        7 => 186.,
        _ => 198.,
    }
}

pub fn title_controls() -> Div {
    div()
        .absolute()
        .top_0()
        .left_0()
        .w_full()
        .h(px(45.))
        .flex()
        .justify_end()
        .items_center()
        .child(
            div()
                .flex_1()
                .h_full()
                .window_control_area(WindowControlArea::Drag),
        )
        .children(["—", "□", "×"].into_iter().enumerate().map(|(i, label)| {
            div()
                .id(("caption", i))
                .w(px(48.))
                .h(px(40.))
                .text_color(rgb(IVORY))
                .text_size(px(if i == 2 { 27. } else { 21. }))
                .flex()
                .justify_center()
                .items_center()
                .cursor_pointer()
                .on_click(move |_, w, _| match i {
                    0 => w.minimize_window(),
                    1 => w.zoom_window(),
                    _ => w.remove_window(),
                })
                .hover(move |d| {
                    d.bg(if i == 2 {
                        rgba(0xa33535ee)
                    } else {
                        rgba(0xffffff22)
                    })
                })
                .child(label)
        }))
}

fn tab(active: bool) -> impl IntoElement {
    canvas(
        |_, _, _| (),
        move |bounds, _, window, _| {
            let w = f32::from(bounds.size.width);
            let h = f32::from(bounds.size.height);
            let cut = h * 0.26;
            for inset in [0., 2.] {
                let mut path = PathBuilder::fill();
                let p = |x, y| bounds.origin + point(px(x), px(y));
                path.move_to(p(inset, h - inset));
                for (x, y) in [
                    (cut * 0.5 + inset, cut + inset),
                    (cut + inset, inset),
                    (w - cut - inset, inset),
                    (w - cut * 0.5 - inset, cut + inset),
                    (w - inset, h - inset),
                    (inset, h - inset),
                ] {
                    path.line_to(p(x, y));
                }
                let (a, b) = match (active, inset == 0.) {
                    (true, true) => (0x90d9dd, 0x428896),
                    (false, true) => (0x617d89, 0x324450),
                    (true, false) => (0x3c8190, 0x1d4250),
                    (false, false) => (0x2f4753, 0x16232b),
                };
                if let Ok(path) = path.build() {
                    window.paint_path(
                        path,
                        linear_gradient(
                            180.,
                            linear_color_stop(rgb(a), 0.),
                            linear_color_stop(rgb(b), 1.),
                        ),
                    )
                }
            }
        },
    )
    .absolute()
    .size_full()
}

// All positions are logical coordinates on the V3 1586 x 992 artboard.
#[derive(Clone, Copy)]
struct Layout(f32);
impl Layout {
    fn p(self, n: f32) -> Pixels {
        px(n * self.0)
    }
    fn rect(self, x: f32, y: f32, w: f32, h: f32) -> Div {
        div()
            .absolute()
            .left(self.p(x))
            .top(self.p(y))
            .w(self.p(w))
            .h(self.p(h))
            .flex()
            .items_center()
    }
    fn text(
        self,
        x: f32,
        y: f32,
        w: f32,
        h: f32,
        size: f32,
        color: u32,
        t: impl Into<String>,
    ) -> Div {
        self.rect(x, y, w, h)
            .text_size(self.p(size))
            .line_height(self.p(size * 1.32))
            .text_color(rgb(color))
            .child(t.into())
    }
    // Crop transparent padding using the source sprite's visible pixel bounds.
    fn sprite(self, pic: &Arc<Image>, dest: [f32; 4], src: [f32; 6]) -> Div {
        let [x, y, w, h] = dest;
        let [l, t, cw, ch, iw, ih] = src;
        self.rect(x, y, w, h).overflow_hidden().child(
            img(pic.clone())
                .absolute()
                .left(self.p(-l * w / cw))
                .top(self.p(-t * h / ch))
                .w(self.p(iw * w / cw))
                .h(self.p(ih * h / ch))
                .object_fit(ObjectFit::Fill),
        )
    }
    fn button(
        self,
        x: f32,
        y: f32,
        w: f32,
        h: f32,
        size: f32,
        text: impl Into<String>,
        active: bool,
    ) -> Div {
        self.text(x, y, w, h, size, if active { GOLD } else { IVORY }, text)
            .justify_center()
            .bg(rgb(if active { 0x316878 } else { 0x253944 }))
            .border_1()
            .border_color(rgb(if active { 0x77bfc6 } else { 0x57707b }))
            .rounded(self.p(8.))
    }
}

fn click(
    d: Div,
    id: usize,
    cx: &mut Context<Launcher>,
    f: impl Fn(&mut Launcher) + 'static,
) -> Stateful<Div> {
    d.id(("control", id))
        .cursor_pointer()
        .hover(|s| s.bg(rgba(0x558b9ee8)).text_color(rgb(0xffe498)))
        .active(|s| s.bg(rgb(0x18323a)))
        .on_click(cx.listener(move |app, _, _, cx| {
            f(app);
            cx.notify()
        }))
}

impl Launcher {
    fn label(&self, i: usize, v: usize) -> String {
        match i {
            0 => v.to_string(),
            2 => {
                if self.seed.is_empty() {
                    "留空随机".into()
                } else {
                    self.seed.clone()
                }
            }
            _ => self.state["options"][i][v]
                .as_str()
                .unwrap_or("…")
                .replace('x', " × "),
        }
    }
    fn info(&self) -> String {
        let mut s = match self.values[6] {
            0 => "不连接 Steam，使用隔离存档。".into(),
            1 => "记录 Steam 时长，使用隔离存档，不触发成就。".into(),
            _ if self.cap() < 0 => "无法读取个人存档，请先从 Steam 原版游戏初始化存档。".into(),
            _ => format!(
                "槽 {} · 最高进阶 {} · 第四幕{}\n{}",
                self.profile[0].as_i64().unwrap_or(0) + 1,
                self.cap(),
                if self.profile[2] == true {
                    "已开放"
                } else {
                    "未开放"
                },
                if self.eligible() {
                    "结算后同步进度，保留原版未完成局。"
                } else {
                    "练习局，不同步进度或成就。"
                }
            ),
        };
        if self.values[7] != 0 {
            s.push_str("\nAI 阵亡时重试，玩家可手动读档。")
        }
        s
    }
    fn settings(&self, l: Layout, cx: &mut Context<Self>) -> Div {
        let mut ui = l
            .rect(0., 0., 1586., 992.)
            .child(l.sprite(
                &self.art.panel,
                [42., 184., 828., 560.],
                [304., 127., 1308., 820., 1920., 1080.],
            ))
            .child(l.text(88., 191., 240., 58., 38., GOLD, "游戏设置"));
        for (i, (x, y)) in FIELDS.into_iter().enumerate() {
            let disabled =
                self.running() || (i == 8 && self.values[7] == 0) || (i == 0 && self.cap() < 1);
            let color = if disabled { DIM } else { IVORY };
            let name = self.label(i, self.values[i]);
            let font_size = if i == 6 && self.values[i] != 0 {
                18.
            } else if i == 2 && name.len() > 9 {
                19.
            } else {
                23.
            };
            let width = field_width(i);
            let input = l
                .rect(x + 337. - width, y, width, 42.)
                .px(l.p(10.))
                .justify_between()
                .text_size(l.p(font_size))
                .text_color(rgb(if i == 2 && self.seed.is_empty() {
                    DIM
                } else {
                    color
                }))
                .bg(rgb(if disabled { 0x343d41 } else { 0x20323e }))
                .border_1()
                .border_color(rgb(0x607682))
                .rounded(l.p(7.))
                .child(name)
                .when(i != 2, |d| d.child(div().text_size(l.p(14.)).child("▼")));
            ui = ui.child(l.text(x, y, 140., 42., 23., color, LABELS[i]));
            if disabled {
                ui = ui.child(input)
            } else {
                ui = ui.child(click(input, i, cx, move |a| {
                    a.popup = Some(if i == 2 {
                        Popup::Seed(a.seed.clone())
                    } else {
                        Popup::Field(i)
                    })
                }));
            }
        }
        let enabled = self.eligible() && !self.running();
        let award = l
            .rect(90., 564., 355., 44.)
            .child(l.sprite(
                &self.art.checkbox,
                [0., 7., 30., 30.],
                [0., 0., 32., 32., 32., 32.],
            ))
            .when(self.award, |d| {
                d.child(l.text(3., 0., 32., 40., 26., GOLD, "✓"))
            })
            .child(l.text(
                40.,
                0.,
                312.,
                44.,
                19.,
                if enabled { GOLD } else { DIM },
                "允许本局触发 Steam 成就（实验性）",
            ));
        if enabled {
            ui = ui.child(click(award, 10, cx, |a| a.award = !a.award))
        } else {
            ui = ui.child(award)
        }
        ui = ui.child(l.text(91., 608., 346., 88., 17., 0xbcc7c7, self.info()));
        let reload = l.button(544., 636., 232., 44., 23., "主动读档", false);
        if self.state["reloadable"] == true {
            ui = ui.child(click(reload, 11, cx, |a| a.send(json!({"op":"reload"}))))
        } else {
            ui = ui.child(reload.opacity(0.55))
        }
        ui
    }

    fn dropdown(&self, i: usize, l: Layout, cx: &mut Context<Self>) -> Div {
        let items: Vec<usize> = if i == 0 {
            (0..=self.cap().max(0) as usize).rev().collect()
        } else {
            (0..self.state["options"][i].as_array().map_or(0, Vec::len)).collect()
        };
        let (x, y) = FIELDS[i];
        let width = field_width(i);
        let h = items.len().min(8) as f32 * 44. + 6.;
        let top = if y + 48. + h > 982. {
            y - h - 4.
        } else {
            y + 46.
        };
        let mut list = l
            .rect(x + 337. - width, top, width, h)
            .flex_col()
            .items_start()
            .bg(rgb(0x182931))
            .border_2()
            .border_color(rgb(0x638c99))
            .rounded_md()
            .shadow_xl()
            .id(("options", i))
            .overflow_y_scroll()
            .occlude();
        for v in items {
            let selected = self.values[i] == v;
            let item = div()
                .flex()
                .flex_none()
                .items_center()
                .w_full()
                .h(l.p(44.))
                .px(l.p(10.))
                .text_size(l.p(if i == 6 { 18. } else { 22. }))
                .text_color(rgb(if selected { GOLD } else { IVORY }))
                .when(selected, |el| el.bg(rgb(0x305767)))
                .justify_between()
                .child(self.label(i, v))
                .when(selected && i == 0, |d| d.child("✓"));
            list = list.child(click(item, 500 + v, cx, move |app| app.choose(i, v)));
        }
        l.rect(0., 0., 1586., 992.)
            .child(div().absolute().size_full().occlude().on_mouse_down(
                MouseButton::Left,
                cx.listener(|a, _, _, cx| {
                    a.popup = None;
                    cx.notify()
                }),
            ))
            .child(list)
    }
    fn modal(&self, pop: Popup, l: Layout, cx: &mut Context<Self>) -> Div {
        let mut mask = l.rect(0., 0., 1586., 992.).bg(rgba(0x050910b8)).occlude();
        let (title, items) = match &pop {
            Popup::Field(i) => return self.dropdown(*i, l, cx),
            Popup::Floors(list, _) => ("选择楼层入口", list.iter().map(|v| *v as usize).collect()),
            Popup::Seed(_) => ("游戏种子", vec![]),
            Popup::Award => ("确认本局成就", vec![]),
            Popup::Reload(..) => ("主动读档", vec![]),
            Popup::Notice(_) => ("提示", vec![]),
        };
        let cols = if items.len() > 21 {
            10
        } else if items.len() > 8 {
            7
        } else if items.len() > 4 {
            2
        } else {
            1
        };
        let rows = items.len().div_ceil(cols).max(2);
        let w = if cols > 2 { 900. } else { 700. };
        let h = 206. + rows as f32 * 67.;
        let mut box_ui = l
            .rect((1586. - w) / 2., (992. - h) / 2., w, h)
            .bg(rgb(0x19262c))
            .border_4()
            .border_color(rgb(0x436c79))
            .rounded(l.p(18.))
            .shadow_xl()
            .child(l.text(0., 18., w, 56., 34., GOLD, title).justify_center());
        for (j, v) in items.iter().copied().enumerate() {
            let (label, chosen) = match pop {
                Popup::Field(i) => (self.label(i, v), self.values[i] == v),
                _ => (v.to_string(), false),
            };
            let dx = (w - 76.) / cols as f32;
            let b = l.button(
                36. + dx * (j % cols) as f32,
                94. + 67. * (j / cols) as f32,
                dx - 9.,
                55.,
                25.,
                label,
                chosen,
            );
            let choice = pop.clone();
            box_ui = box_ui.child(click(b, 100 + j, cx, move |a| match &choice {
                Popup::Field(i) => a.choose(*i, v),
                Popup::Floors(_, run) => a.popup = Some(Popup::Reload(v as i64, run.clone())),
                _ => (),
            }));
        }
        if items.is_empty() {
            let msg = match &pop {
                Popup::Seed(s) => {
                    box_ui =
                        box_ui.child(l.button(65., 87., 560., 62., 29., format!("{s}│"), true));
                    "留空随机 · 可粘贴 · Delete 清空 · O 请用 0 代替".into()
                }
                Popup::Award => {
                    "本局将放宽模组限制。\nAI 操作也可能永久解锁当前 Steam 账号成就。\n是否继续？"
                        .into()
                }
                Popup::Reload(n, _) => {
                    format!("将关闭本次游戏窗口，用第 {n} 层入口重新启动。\n是否继续？")
                }
                Popup::Notice(s) => s.clone(),
                _ => String::new(),
            };
            let seed = matches!(pop, Popup::Seed(_));
            let body = l
                .rect(
                    42.,
                    if seed { 153. } else { 79. },
                    w - 92.,
                    if seed { 78. } else { 146. },
                )
                .flex_col()
                .justify_center()
                .items_center()
                .text_size(l.p(23.))
                .line_height(l.p(35.))
                .text_color(rgb(IVORY));
            let mut lines = div().flex().flex_col().items_center().w_full();
            for line in msg.lines() {
                lines = lines.child(
                    div()
                        .w_full()
                        .text_center()
                        .whitespace_normal()
                        .child(line.to_owned()),
                );
            }
            box_ui = box_ui.child(
                body.child(
                    div()
                        .id("notice-body")
                        .w_full()
                        .max_h_full()
                        .overflow_y_scroll()
                        .child(lines),
                ),
            );
            box_ui = box_ui.child(click(
                l.button(w - 263., h - 85., 205., 55., 25., "确定", true),
                51,
                cx,
                |a| a.confirm(),
            ));
        }
        let left = if items.is_empty() {
            50.
        } else {
            (w - 205.) / 2.
        };
        box_ui = box_ui.child(click(
            l.button(left, h - 85., 205., 55., 25., "返回", false),
            50,
            cx,
            |a| a.popup = None,
        ));
        mask = mask.child(box_ui);
        mask
    }
}

impl Render for Launcher {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let size = window.viewport_size();
        let (w, h) = (f32::from(size.width), f32::from(size.height));
        let l = Layout((w / 1586.).min(h / 992.));
        let mut ui = l
            .rect(0., 0., 1586., 992.)
            .left(px((w - 1586. * l.0) / 2.))
            .top(px((h - 992. * l.0) / 2.))
            .overflow_hidden()
            .font_family("Source Han Serif SC")
            .font_weight(FontWeight::BOLD)
            .child(l.sprite(
                &self.art.portrait,
                [0., 0., 1586., 992.],
                [0., 0., 1920., 1200., 1920., 1200.],
            ))
            .child(
                l.text(66., 15., 420., 70., 61., IVORY, "APOTHEOSIS")
                    .font_family("Kreon"),
            )
            .child(l.text(452., 19., 365., 70., 34., IVORY, "杀戮尖塔 AI"));
        for (i, t) in ["自动游玩 · AI 操作", "辅助决策 · 玩家操作"]
            .into_iter()
            .enumerate()
        {
            let selected = self.advise == (i == 1);
            let b = l
                .rect(82. + 393. * i as f32, 103., 392., 64.)
                .child(tab(selected))
                .child(
                    l.text(
                        0.,
                        0.,
                        392.,
                        64.,
                        30.,
                        if selected { GOLD } else { IVORY },
                        t,
                    )
                    .justify_center(),
                );
            ui = ui.child(
                b.id(("mode", i))
                    .cursor_pointer()
                    .hover(|d| d.opacity(0.86))
                    .on_click(cx.listener(move |a, _, _, cx| {
                        if !a.running() {
                            a.advise = i == 1;
                            cx.notify()
                        }
                    })),
            );
        }
        ui = ui.child(self.settings(l, cx));
        for (i, (t, op)) in [
            ("启动日志", "log"),
            ("战绩统计", "history"),
            ("进度备份", "backup"),
            ("异常报告", "report"),
        ]
        .into_iter()
        .enumerate()
        {
            let x = 78. + 202. * i as f32;
            if op == "history" {
                ui = ui.child(
                    l.text(x, 759., 163., 58., 28., IVORY, t)
                        .justify_center()
                        .rounded_md()
                        .id("history")
                        .cursor_pointer()
                        .hover(|d| d.bg(rgba(0x558b9ee8)).text_color(rgb(GOLD)))
                        .on_click(cx.listener(|app, _, _, cx| {
                            if let Err(e) = history::open(app, cx) {
                                app.popup = Some(Popup::Notice(e.to_string()));
                                cx.notify()
                            }
                        })),
                )
            } else {
                ui = ui.child(click(
                    l.text(x, 759., 163., 58., 28., IVORY, t)
                        .justify_center()
                        .rounded_md(),
                    30 + i,
                    cx,
                    move |a| a.send(json!({"op":op})),
                ));
            }
            if i < 3 {
                ui = ui.child(l.text(x + 171., 759., 30., 58., 17., GOLD, "◆"))
            }
        }
        let status = if self.offline {
            "启动接口已断开"
        } else {
            self.state["status"].as_str().unwrap_or("正在加载…")
        };
        let warning = self.offline || self.state["warning"] == true;
        ui = ui
            .child(
                l.rect(0., 822., 962., 170.)
                    .bg(rgba(0x080f16cc))
                    .rounded_tr_xl(),
            )
            .child(l.text(
                91.,
                833.,
                855.,
                44.,
                21.,
                IVORY,
                "P  切换控制权     F  AI 提示     L  近期记录     C  牌组     [ ]  调速",
            ))
            .child(l.text(
                92.,
                875.,
                852.,
                88.,
                21.,
                if warning { GOLD } else { 0xa6dfd4 },
                format!("●  {status}"),
            ))
            .child(l.sprite(
                &self.art.icon,
                [1048., 724., 84., 84.],
                [25., 25., 151., 151., 200., 200.],
            ))
            .child(l.text(1162., 713., 380., 102., 50., IVORY, "铁甲战士"))
            .child(l.sprite(
                &self.art.confirm,
                [977., 807., 609., 116.],
                [241., 36., 271., 72., 512., 256.],
            ));
        let launch = l
            .text(
                1030.,
                813.,
                550.,
                104.,
                48.,
                GOLD,
                if self.starting() {
                    "正在启动…"
                } else if self.running() {
                    "游戏运行中"
                } else {
                    "启动游戏  →"
                },
            )
            .justify_center()
            .rounded_xl();
        if self.running() || self.cap() < 0 || self.offline || self.state.is_null() {
            ui = ui.child(launch.opacity(0.65))
        } else {
            ui = ui.child(click(launch, 40, cx, |a| a.start(false)))
        }
        if let Some(p) = self.popup.clone() {
            ui = ui.child(self.modal(p, l, cx))
        }
        div()
            .size_full()
            .relative()
            .bg(rgb(0x0c0a0a))
            .track_focus(&self.focus)
            .on_key_down(cx.listener(Self::key))
            .child(ui)
            .child(title_controls())
    }
}
