use super::*;
use gpui::prelude::*;

const GOLD: u32 = 0xffd380;
const WHITE: u32 = 0xffefd3;
const TEAL: u32 = 0x80e2cf;
const DIM: u32 = 0xb0c4ce;
const RED: u32 = 0xff9690;
const PANEL: u32 = 0x192931;
const LINE: u32 = 0x385460;
const HERO: &str = "images/ui/charSelect/ironcladPortrait.jpg";
const TYPES: [(&str, &str, u32); 4] = [
    ("ATTACK", "攻击", RED),
    ("SKILL", "技能", TEAL),
    ("POWER", "能力", GOLD),
    ("OTHER", "其他", 0xb7b6f8),
];

pub struct History {
    tx: async_channel::Sender<Value>,
    focus: FocusHandle,
    seed_anchor: Option<usize>,
    seed_end: usize,
    copied: bool,
    data: Value,
    page: usize,
    filters: [usize; 5],
    menu: Option<usize>,
    review: Value,
    hover: Option<usize>,
    busy: bool,
    error: String,
    list_scroll: ScrollHandle,
    detail_scroll: ScrollHandle,
    review_scroll: ScrollHandle,
}

pub fn open(app: &mut Launcher, cx: &mut Context<Launcher>) -> Result<()> {
    if let Some(win) = app.history {
        if win
            .update(cx, |h, w, cx| {
                w.activate_window();
                h.refresh();
                cx.notify()
            })
            .is_ok()
        {
            return Ok(());
        }
    }
    let (tx, rx) = bridge::open("history_bridge.py")?;
    let screen = cx.primary_display().unwrap().bounds().size;
    let bounds = Bounds::centered(
        None,
        size(
            (screen.width * 0.94).min(px(1340.)),
            (screen.height * 0.88).min(px(870.)),
        ),
        cx,
    );
    app.history = Some(cx.open_window(
        WindowOptions {
            window_bounds: Some(WindowBounds::Windowed(bounds)),
            window_min_size: Some(size(px(936.), px(570.))),
            titlebar: Some(TitlebarOptions {
                title: Some("Apotheosis · 战绩统计".into()),
                appears_transparent: true,
                ..Default::default()
            }),
            ..Default::default()
        },
        move |window, cx| {
            cx.new(|cx| {
                let focus = cx.focus_handle();
                window.focus(&focus);
                cx.spawn(async move |this, cx| {
                    while let Ok(v) = rx.recv().await {
                        if this
                            .update(cx, |h: &mut History, cx| {
                                h.busy = false;
                                if let Some(err) = v["error"].as_str() {
                                    h.error = err.to_owned()
                                } else if v["review"].is_object() {
                                    h.hover = None;
                                    h.clear_selection();
                                    h.review = v["review"].clone();
                                    h.review_scroll.set_offset(Default::default())
                                } else if v["rows"].is_array() {
                                    h.clear_selection();
                                    h.data = v;
                                    h.hover = None
                                }
                                cx.notify()
                            })
                            .is_err()
                        {
                            return;
                        }
                    }
                    let _ = this.update(cx, |h, cx| {
                        h.error = "战绩读取进程已退出，请重新打开窗口".into();
                        h.busy = false;
                        cx.notify()
                    });
                })
                .detach();
                let mut h = History {
                    tx,
                    focus,
                    seed_anchor: None,
                    seed_end: 0,
                    copied: false,
                    data: Value::Null,
                    page: 0,
                    filters: [0; 5],
                    menu: None,
                    review: Value::Null,
                    hover: None,
                    busy: false,
                    error: String::new(),
                    list_scroll: ScrollHandle::new(),
                    detail_scroll: ScrollHandle::new(),
                    review_scroll: ScrollHandle::new(),
                };
                h.refresh();
                h
            })
        },
    )?);
    Ok(())
}

fn arr(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], Vec::as_slice)
}
fn val(v: &Value) -> String {
    match v {
        Value::Null => "—".into(),
        Value::String(s) => s.clone(),
        _ => v.to_string(),
    }
}
fn num(v: &Value) -> usize {
    v.as_u64().unwrap_or(0) as usize
}
fn txt(t: impl Into<String>, sz: f32, col: u32) -> Div {
    div()
        .text_size(px(sz))
        .line_height(px(sz * 1.45))
        .text_color(rgb(col))
        .child(t.into())
}
fn row() -> Div {
    div().flex().items_center().gap_2().flex_none()
}
fn stack() -> Div {
    div().flex().flex_col().flex_none().gap_2()
}
fn plate() -> Div {
    stack()
        .rounded_lg()
        .border_1()
        .border_color(rgb(LINE))
        .bg(rgb(PANEL))
        .p_3()
}
fn heading(s: impl Into<String>) -> Div {
    txt(s, 18., GOLD).font_weight(FontWeight::BOLD)
}
fn action(
    id: usize,
    t: impl Into<String>,
    on: bool,
    cx: &mut Context<History>,
    f: impl Fn(&mut History) + 'static,
) -> Stateful<Div> {
    row()
        .id(("action", id))
        .justify_center()
        .h(px(33.))
        .px_3()
        .rounded_md()
        .border_1()
        .border_color(rgb(if on { 0x65a4ad } else { LINE }))
        .bg(rgb(if on { 0x285963 } else { 0x1c303b }))
        .text_color(rgb(if on { GOLD } else { WHITE }))
        .child(t.into())
        .cursor_pointer()
        .hover(|d| d.bg(rgb(0x356271)))
        .on_click(cx.listener(move |a, _, _, cx| {
            f(a);
            cx.notify()
        }))
}
fn status(t: &Value) -> u32 {
    match t.as_str() {
        Some("胜利") => GOLD,
        Some("击杀心脏") => TEAL,
        Some("阵亡") => RED,
        _ => DIM,
    }
}
fn accent(t: &Value) -> u32 {
    match t.as_str() {
        Some("新增") => TEAL,
        Some("移除") => RED,
        Some("升级") => GOLD,
        Some("转化") => 0xcda4ff,
        _ => LINE,
    }
}
fn pic(path: &str, w: f32, h: f32) -> impl IntoElement {
    div()
        .w(px(w))
        .h(px(h))
        .flex_none()
        .overflow_hidden()
        .rounded_sm()
        .child(
            img(SharedString::from(path.to_string()))
                .size_full()
                .object_fit(ObjectFit::Cover),
        )
}
// Read the measured size during painting, after the scroll container has laid out its children.
fn scrollbar(handle: &ScrollHandle, cx: &mut Context<History>) -> Div {
    let paint = handle.clone();
    let click = handle.clone();
    let drag = handle.clone();
    let scroll = |handle: &ScrollHandle, y: Pixels| {
        let h = f32::from(handle.bounds().size.height);
        let max = f32::from(handle.max_offset().height);
        if h <= 0. || max <= 0. {
            return;
        }
        let thumb = (h * h / (h + max)).max(25.);
        let t = (f32::from(y - handle.bounds().origin.y) - thumb / 2.) / (h - thumb).max(1.);
        handle.set_offset(point(px(0.), px(-max * t.clamp(0., 1.))));
    };
    div()
        .w(px(10.))
        .flex_none()
        .h_full()
        .cursor_pointer()
        .on_mouse_down(
            MouseButton::Left,
            cx.listener(move |_, e: &MouseDownEvent, _, cx| {
                scroll(&click, e.position.y);
                cx.notify()
            }),
        )
        .on_mouse_move(cx.listener(move |_, e: &MouseMoveEvent, _, cx| {
            if e.pressed_button == Some(MouseButton::Left) {
                scroll(&drag, e.position.y);
                cx.notify()
            }
        }))
        .child(
            canvas(
                |_, _, _| (),
                move |b, _, w, _| {
                    let h = f32::from(b.size.height);
                    let max = f32::from(paint.max_offset().height);
                    if max <= 0. || h <= 0. {
                        return;
                    }
                    let thumb = (h * h / (h + max)).max(25.);
                    let y = (h - thumb) * (-f32::from(paint.offset().y) / max).clamp(0., 1.);
                    w.paint_quad(fill(
                        Bounds::new(b.origin + point(px(3.), px(0.)), size(px(3.), px(h))),
                        rgb(LINE),
                    ));
                    w.paint_quad(fill(
                        Bounds::new(b.origin + point(px(2.), px(y)), size(px(5.), px(thumb))),
                        rgb(0x94b4b9),
                    ));
                },
            )
            .size_full(),
        )
}

struct Tip(Value);
impl Render for Tip {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        let v = &self.0;
        let mut ui = plate()
            .font_family("Source Han Serif SC")
            .font_weight(FontWeight::MEDIUM)
            .w(px(298.))
            .border_color(rgb(GOLD))
            .shadow_xl();
        if let Some(path) = v[3].as_str() {
            let size = if path.contains("1024Portraits") {
                (270., 146.)
            } else {
                (58., 58.)
            };
            ui = ui.child(pic(path, size.0, size.1));
        }
        for (i, color) in [GOLD, TEAL, WHITE].into_iter().enumerate() {
            if let Some(s) = v[i].as_str().filter(|s| !s.is_empty()) {
                ui = ui.child(txt(s, if i == 0 { 18. } else { 14. }, color))
            }
        }
        ui
    }
}
fn tip(d: Stateful<Div>, data: &Value) -> Stateful<Div> {
    let payload = data.clone();
    d.tooltip(move |_, cx| cx.new(|_| Tip(payload.clone())).into())
}
fn items(data: &[Value], group: &'static str, offers: bool) -> Div {
    let mut grid = div().flex().flex_wrap().flex_none().gap_2();
    for (idx, v) in data.iter().enumerate() {
        let title = val(&v["tip"][0]);
        let count = num(&v["count"]);
        let title = if count > 1 {
            format!("{title} ×{count}")
        } else {
            title
        };
        let chosen = v["chosen"] == true;
        let mut item = if offers {
            stack().w(px(184.)).p_2().items_center()
        } else {
            row().w(px(164.)).px_1().min_h(px(45.))
        };
        item = item
            .bg(rgb(if chosen { 0x22534e } else { 0x203540 }))
            .border_1()
            .border_color(rgb(if chosen { TEAL } else { accent(&v["mark"]) }))
            .rounded_md();
        if let Some(path) = v["tip"][3].as_str() {
            let (w, h) = if offers {
                (164., 77.)
            } else if v["kind"] == "遗物" {
                (37., 37.)
            } else {
                (48., 34.)
            };
            item = item.child(pic(path, w, h))
        }
        let mut label = stack().gap_0().flex_1().child(txt(title, 14., WHITE));
        if offers {
            label = label.child(txt(
                if chosen { "已选" } else { "未选" },
                13.,
                if chosen { TEAL } else { DIM },
            ))
        }
        if !v["mark"].is_null() {
            label = label.child(txt(val(&v["mark"]), 12., accent(&v["mark"])))
        }
        grid = grid.child(tip(item.child(label).id((group, idx)), &v["tip"]));
    }
    grid
}

impl History {
    fn request(&mut self, op: &str, key: Value, floor: Value) {
        if self.busy {
            return;
        }
        self.error.clear();
        self.busy = self
            .tx
            .try_send(
                json!({"op":op,"page":self.page,"filters":self.filters,"key":key,"floor":floor}),
            )
            .is_ok();
    }
    fn reset(&mut self, op: &str) {
        self.menu = None;
        self.review = Value::Null;
        self.hover = None;
        self.list_scroll.set_offset(Default::default());
        self.detail_scroll.set_offset(Default::default());
        self.request(op, Value::Null, Value::Null)
    }
    fn refresh(&mut self) {
        if !self.busy {
            self.reset("refresh")
        }
    }
    fn go(&mut self, n: Value) {
        if n.is_number() {
            self.request("review", self.data["key"].clone(), n)
        }
    }
    fn clear_selection(&mut self) {
        self.seed_anchor = None;
        self.copied = false;
    }
    fn seed(&self) -> &str {
        arr(&self.data["rows"])
            .iter()
            .find(|r| r["key"] == self.data["key"])
            .and_then(|r| r["seed"].as_str())
            .unwrap_or("")
    }
    fn copy_seed(&mut self, all: bool, cx: &mut Context<Self>) {
        let Some(anchor) = self.seed_anchor.or(all.then_some(0)) else {
            return;
        };
        let seed = self.seed();
        let text = if all {
            seed.to_owned()
        } else {
            seed.chars()
                .skip(anchor.min(self.seed_end))
                .take(anchor.abs_diff(self.seed_end) + 1)
                .collect()
        };
        if text.is_empty() {
            return;
        }
        if all {
            self.seed_end = seed.chars().count() - 1;
            self.seed_anchor = Some(0);
        }
        cx.write_to_clipboard(ClipboardItem::new_string(text));
        self.copied = true;
        cx.notify();
    }
    fn seed_view(&self, cx: &mut Context<Self>) -> Div {
        let seed = self.seed();
        let mut digits = row()
            .gap_0()
            .id("seed-value")
            .cursor_text()
            .rounded_sm()
            .bg(rgba(0x09121788))
            .px_1();
        for (i, ch) in seed.chars().enumerate() {
            let selected = self
                .seed_anchor
                .is_some_and(|a| (a.min(self.seed_end)..=a.max(self.seed_end)).contains(&i));
            let cell = row()
                .id(("seed-char", i))
                .justify_center()
                .w(px(11.))
                .h(px(25.))
                .text_size(px(16.))
                .child(ch.to_string())
                .when(selected, |d| d.bg(rgb(0x327784)).text_color(rgb(0xffffff)))
                .on_mouse_down(
                    MouseButton::Left,
                    cx.listener(move |a, e: &MouseDownEvent, _, cx| {
                        a.copied = false;
                        if e.click_count >= 2 {
                            a.seed_anchor = Some(0);
                            a.seed_end = a.seed().chars().count().saturating_sub(1);
                        } else {
                            a.seed_anchor = Some(i);
                            a.seed_end = i;
                        }
                        cx.notify()
                    }),
                )
                .on_mouse_move(cx.listener(move |a, e: &MouseMoveEvent, _, cx| {
                    if e.pressed_button == Some(MouseButton::Left)
                        && a.seed_anchor.is_some()
                        && a.seed_end != i
                    {
                        a.seed_end = i;
                        a.copied = false;
                        cx.notify()
                    }
                }));
            digits = digits.child(cell);
        }
        row().child(txt("种子", 15., WHITE)).child(digits).child(
            row()
                .id("copy-seed")
                .h(px(25.))
                .px_2()
                .rounded_md()
                .cursor_pointer()
                .bg(rgb(0x244450))
                .hover(|d| d.bg(rgb(0x356776)))
                .child(txt(
                    if self.copied { "已复制" } else { "复制" },
                    13.,
                    if self.copied { TEAL } else { GOLD },
                ))
                .on_click(cx.listener(|a, _, _, cx| a.copy_seed(true, cx))),
        )
    }
    fn key(&mut self, e: &KeyDownEvent, w: &mut Window, cx: &mut Context<Self>) {
        if e.keystroke.modifiers.control
            && self.review.is_null()
            && self.page != 1
            && !self.seed().is_empty()
        {
            match e.keystroke.key.as_str() {
                "a" => {
                    self.seed_anchor = Some(0);
                    self.seed_end = self.seed().chars().count() - 1;
                    self.copied = false;
                    cx.notify();
                    return;
                }
                "c" => {
                    self.copy_seed(false, cx);
                    return;
                }
                _ => (),
            }
        }
        match e.keystroke.key.as_str() {
            "escape" if self.seed_anchor.is_some() && self.menu.is_none() => self.clear_selection(),
            "escape" if self.menu.is_some() => self.menu = None,
            "escape" if self.review.is_object() => self.review = Value::Null,
            "escape" => w.remove_window(),
            "left" => self.go(self.review["nav"][1].clone()),
            "right" => self.go(self.review["nav"][2].clone()),
            _ => return,
        }
        cx.notify();
    }
    fn listing(&self, cx: &mut Context<Self>) -> Stateful<Div> {
        let mut list = stack()
            .id("records")
            .w(px(277.))
            .h_full()
            .track_scroll(&self.list_scroll)
            .overflow_y_scroll();
        for (i, r) in arr(&self.data["rows"]).iter().enumerate() {
            let key = r["key"].clone();
            let active = self.data["key"] == key;
            let color = status(&r["status"]);
            let item = plate()
                .gap_1()
                .id(("run", i))
                .cursor_pointer()
                .when(active, |d| d.border_color(rgb(GOLD)).bg(rgb(0x264550)))
                .hover(|d| d.bg(rgb(0x28404c)))
                .child(
                    row()
                        .justify_between()
                        .child(txt(
                            format!("A{}   {}", val(&r["asc"]), val(&r["status"])),
                            17.,
                            color,
                        ))
                        .child(txt(
                            format!(
                                "{}第 {} 层",
                                if r["fav"] == true { "★  " } else { "" },
                                val(&r["floor"])
                            ),
                            14.,
                            GOLD,
                        )),
                )
                .child(txt(
                    format!(
                        "{} / {} / {}",
                        val(&r["env"]),
                        val(&r["mode"]),
                        val(&r["kind"])
                    ),
                    13.,
                    WHITE,
                ))
                .child(
                    row()
                        .justify_between()
                        .child(txt(val(&r["time"]), 13., DIM))
                        .child(txt(format!("生命 {}", val(&r["hp"])), 13., DIM)),
                )
                .on_click(cx.listener(move |a, e: &ClickEvent, _, cx| {
                    if e.click_count() >= 2 {
                        let _ = a.tx.try_send(json!({"op":"open","key":key}));
                    } else if !a.busy && a.data["key"] != key {
                        a.detail_scroll.set_offset(Default::default());
                        a.request("list", key.clone(), Value::Null)
                    }
                    cx.notify()
                }));
            list = list.child(item);
        }
        list
    }
    fn floor(&self, d: Div, n: usize, chart: bool, cx: &mut Context<Self>) -> Stateful<Div> {
        let d = d
            .id((if chart { "hp" } else { "room" }, n))
            .cursor_pointer()
            .on_hover(cx.listener(move |a, over: &bool, _, cx| {
                if *over {
                    a.hover = Some(n)
                } else if a.hover == Some(n) {
                    a.hover = None
                }
                cx.notify()
            }))
            .on_click(cx.listener(move |a, _, _, cx| {
                a.go(json!(n));
                cx.notify()
            }));
        tip(d, &self.data["detail"]["floors"][n - 1])
    }
    fn chart(&self, cx: &mut Context<Self>) -> Div {
        let d = &self.data["detail"];
        let series = ["cap", "hp"].map(|k| {
            arr(&d[k])
                .iter()
                .map(|v| v.as_f64().unwrap_or(0.) as f32)
                .collect::<Vec<_>>()
        });
        let n = series[1].len();
        if n == 0 {
            return div();
        }
        let peak = series.iter().flatten().copied().fold(1., f32::max);
        let active = self.review["n"]
            .as_u64()
            .map(|v| v as usize)
            .or(self.hover)
            .filter(|i| *i > 0 && *i <= n);
        let title = row()
            .child(heading("逐层生命"))
            .child(txt("● 剩余生命", 13., TEAL))
            .child(txt("● 生命上限", 13., DIM))
            .when_some(active, |el, i| {
                el.child(txt(
                    format!("第 {i} 层  ·  生命 {}", series[1][i - 1]),
                    14.,
                    GOLD,
                ))
            });
        let mut graph = row().relative().gap_0().h(px(88.)).w_full().child(
            canvas(
                |_, _, _| (),
                move |b, _, w, _| {
                    let p = |x: f32, y: f32| b.origin + point(b.size.width * x, b.size.height * y);
                    let line = |w: &mut Window, pts: Vec<Point<Pixels>>, width, color| {
                        if pts.len() < 2 {
                            return;
                        }
                        let mut path = PathBuilder::stroke(px(width));
                        path.move_to(pts[0]);
                        for pt in &pts[1..] {
                            path.line_to(*pt)
                        }
                        if let Ok(path) = path.build() {
                            w.paint_path(path, rgb(color))
                        }
                    };
                    for y in [0.02, 0.5, 0.98] {
                        line(w, vec![p(0., y), p(1., y)], 1., LINE)
                    }
                    for (j, values) in series.iter().enumerate() {
                        line(
                            w,
                            values
                                .iter()
                                .enumerate()
                                .map(|(i, v)| {
                                    p(
                                        (i as f32 + 0.5) / values.len() as f32,
                                        0.98 - 0.96 * v / peak,
                                    )
                                })
                                .collect(),
                            2.,
                            [DIM, TEAL][j],
                        );
                    }
                    if let Some(i) = active {
                        let x = (i as f32 - 0.5) / n as f32;
                        line(w, vec![p(x, 0.), p(x, 1.)], 1.5, GOLD);
                        let y = 0.98 - 0.96 * series[1][i - 1] / peak;
                        line(
                            w,
                            vec![
                                p(x, y) + point(px(-3.), px(0.)),
                                p(x, y) + point(px(3.), px(0.)),
                            ],
                            6.,
                            GOLD,
                        )
                    }
                },
            )
            .absolute()
            .size_full(),
        );
        for i in 1..=n {
            let hit = div().h_full().flex_1();
            graph = if i <= arr(&d["floors"]).len() {
                graph.child(self.floor(hit, i, true, cx))
            } else {
                graph.child(hit)
            }
        }
        stack()
            .gap_1()
            .child(title)
            .child(
                row()
                    .child(
                        stack().h(px(98.)).justify_between().children(
                            [peak, peak / 2., 0.].map(|v| txt(format!("{v:.0}"), 12., DIM)),
                        ),
                    )
                    .child(stack().flex_1().child(graph)),
            )
            .child(
                row()
                    .justify_between()
                    .child(txt("第 1 层", 12., DIM))
                    .child(txt(format!("第 {n} 层"), 12., DIM)),
            )
    }
    fn route(&self, cx: &mut Context<Self>) -> Div {
        let d = &self.data["detail"];
        if arr(&d["floors"]).is_empty() {
            return txt("没有匹配的原版楼层记录", 15., DIM);
        }
        let mut result = stack().child(
            row()
                .child(heading("爬塔路线"))
                .child(txt("悬停联动生命曲线   /   单击楼层复盘", 13., DIM))
                .when(d["neow"] == true, |el| {
                    el.child(action(84, "涅奥奖励 ›", false, cx, |a| {
                        a.go(json!(0))
                    }))
                }),
        );
        for (act, chunk) in arr(&d["floors"]).chunks(17).enumerate() {
            let mut line = row()
                .gap_0()
                .h(px(57.))
                .bg(rgb(if act % 2 == 0 { 0x14242e } else { 0x203540 }))
                .rounded_md()
                .child(
                    txt(["一幕", "二幕", "三幕", "终幕"][act.min(3)], 13., GOLD)
                        .w(px(46.))
                        .pl_2(),
                );
            for (j, t) in chunk.iter().enumerate() {
                let n = act * 17 + j + 1;
                let active = self.hover == Some(n);
                let tile = stack()
                    .gap_0()
                    .items_center()
                    .justify_center()
                    .w(relative(0.053))
                    .h_full()
                    .when(active, |el| el.bg(rgb(0x47616a)).rounded_md())
                    .child(
                        div()
                            .rounded_full()
                            .bg(rgb(if active { GOLD } else { 0xd6be90 }))
                            .size(px(27.))
                            .child(pic(&val(&t[3]), 27., 27.)),
                    )
                    .child(txt(n.to_string(), 13., if active { GOLD } else { WHITE }));
                line = line.child(self.floor(tile, n, false, cx))
            }
            result = result.child(line)
        }
        result
    }
    fn detail(&self, cx: &mut Context<Self>) -> Div {
        let Some(r) = arr(&self.data["rows"])
            .iter()
            .find(|r| r["key"] == self.data["key"])
        else {
            return plate().child(heading("没有符合条件的对局")).child(txt(
                "请切换筛选条件或刷新记录。",
                15.,
                DIM,
            ));
        };
        let d = &self.data["detail"];
        let fav = r["fav"] == true;
        let mut body = stack()
            .gap_3()
            .child(
                plate()
                    .relative()
                    .overflow_hidden()
                    .child(
                        img(HERO)
                            .absolute()
                            .size_full()
                            .object_fit(ObjectFit::Cover)
                            .opacity(0.46),
                    )
                    .child(
                        row()
                            .relative()
                            .justify_between()
                            .child(
                                txt(
                                    format!(
                                        "A{}   {}    /    得分 {}",
                                        val(&r["asc"]),
                                        val(&r["status"]),
                                        val(&d["score"])
                                    ),
                                    22.,
                                    WHITE,
                                )
                                .font_weight(FontWeight::BOLD),
                            )
                            .child(action(
                                71,
                                if fav { "★ 已收藏" } else { "☆ 收藏" },
                                fav,
                                cx,
                                |a| a.request("favorite", a.data["key"].clone(), Value::Null),
                            )),
                    )
                    .child(row().relative().child(self.seed_view(cx)).child(txt(
                        format!(
                            "  ·  金币 {}   ·  {} 段记录",
                            val(&d["gold"]),
                            val(&r["parts"])
                        ),
                        15.,
                        WHITE,
                    ))),
            )
            .child(plate().child(self.chart(cx)).child(self.route(cx)));
        let relics = arr(&d["relics"]);
        if !relics.is_empty() {
            body = body.child(
                plate()
                    .child(heading(format!("遗物   /   {}", relics.len())))
                    .child(items(relics, "relics", false)),
            )
        }
        let cards = arr(&d["deck"]);
        let total: usize = cards.iter().map(|v| num(&v["count"])).sum();
        let mut deck = plate().child(heading(format!("牌组   /   {total} 张")));
        if total == 0 {
            deck = deck.child(txt("没有可用的牌组快照", 14., DIM))
        }
        for (key, label, color) in TYPES {
            let group = cards
                .iter()
                .filter(|c| c["kind"] == key)
                .cloned()
                .collect::<Vec<_>>();
            if !group.is_empty() {
                let n: usize = group.iter().map(|v| num(&v["count"])).sum();
                deck = deck
                    .child(txt(format!("{label}   {n}"), 15., color))
                    .child(items(&group, key, false))
            }
        }
        body = body.child(deck).child(txt(
            format!(
                "异常读档 {} 次    ·    主动 SL {} 次    ·    开局为{}",
                val(&r["recover"]),
                val(&r["active"]),
                val(&r["mode"])
            ),
            14.,
            DIM,
        ));
        for line in arr(&d["audit"]) {
            body = body.child(txt(val(line), 14., TEAL));
        }
        if num(&r["human"]) > 0 && arr(&d["audit"]).is_empty() {
            body = body.child(txt(
                format!(
                    "玩家决策 {} 次，其中 {} 次与 AI 首选一致",
                    val(&r["human"]),
                    val(&r["agreed"])
                ),
                15.,
                TEAL,
            ))
        }
        body
    }
    fn career(&self) -> Div {
        let c = &self.data["career"];
        if c.is_null() {
            return plate().child(heading("当前筛选范围没有已结算对局"));
        }
        let mut body = stack().gap_3().child(
            row().children(
                [
                    ("最高通关进阶", "best"),
                    ("最高得分", "score"),
                    ("累计楼层", "floors"),
                    ("结算明细", "coverage"),
                ]
                .map(|(title, key)| {
                    plate()
                        .flex_1()
                        .child(txt(title, 14., DIM))
                        .child(txt(val(&c[key]), 21., GOLD))
                }),
            ),
        );
        let mut levels = plate().child(
            row()
                .child(heading("进阶战绩"))
                .child(txt("● 击杀心脏", 14., TEAL))
                .child(txt("● 其他胜利", 14., GOLD))
                .child(txt("● 阵亡", 14., RED)),
        );
        for v in arr(&c["levels"]) {
            let wins = num(&v[1]) + num(&v[2]);
            let total = wins + num(&v[3]);
            let bar =
                row()
                    .flex_1()
                    .gap_0()
                    .children([TEAL, GOLD, RED].into_iter().enumerate().map(|(i, color)| {
                        div()
                            .w(relative(num(&v[i + 1]) as f32 / total as f32))
                            .h(px(13.))
                            .bg(rgb(color))
                    }));
            levels = levels.child(
                row()
                    .child(txt(val(&v[0]), 16., WHITE).w(px(64.)))
                    .child(bar)
                    .child(
                        txt(
                            format!(
                                "  {wins} 胜 / {total} 局   {:.0}%",
                                wins as f32 * 100. / total as f32
                            ),
                            15.,
                            WHITE,
                        )
                        .w(px(195.)),
                    ),
            )
        }
        body = body.child(levels);
        if !arr(&c["rooms"]).is_empty() {
            body = body.child(
                row().children(
                    ["精英房", "商店", "营火休息", "营火升级"]
                        .into_iter()
                        .enumerate()
                        .map(|(i, k)| {
                            plate().flex_1().child(txt(
                                format!("{k}    {} 次", val(&c["rooms"][i])),
                                16.,
                                TEAL,
                            ))
                        }),
                ),
            )
        }
        let games = num(&c["games"]);
        if games == 0 {
            return body;
        }
        let total = arr(&c["types"]).iter().map(num).sum::<usize>().max(1);
        body = body.child(
            plate()
                .child(heading(format!("牌组构成   /   {games} 局快照")))
                .child(row().gap_0().children(TYPES.iter().enumerate().map(
                    |(i, (_, _, color))| {
                        div()
                            .w(relative(num(&c["types"][i]) as f32 / total as f32))
                            .h(px(15.))
                            .bg(rgb(*color))
                    },
                )))
                .child(
                    row().children(TYPES.iter().enumerate().map(|(i, (_, name, color))| {
                        txt(format!("{name}   {} 张", val(&c["types"][i])), 15., *color).flex_1()
                    })),
                ),
        );
        let mut ranks = row().items_start();
        for (key, label) in [("cards", "常见非基础牌"), ("relics", "常见遗物")] {
            let mut list = plate()
                .flex_1()
                .child(heading(format!("{label}   /   持有局数")));
            for (j, item) in arr(&c[key]).iter().enumerate() {
                let mut r = row().id((key, j)).min_h(px(38.));
                if let Some(p) = item["tip"][3].as_str() {
                    r = r.child(pic(p, 36., 32.))
                }
                let count = num(&item["count"]);
                r = r
                    .child(txt(val(&item["name"]), 14., WHITE).w(px(112.)))
                    .child(
                        div().flex_1().child(
                            div()
                                .h(px(7.))
                                .bg(rgb(TEAL))
                                .w(relative(count as f32 / games as f32)),
                        ),
                    )
                    .child(txt(format!("{count} 局"), 14., DIM));
                list = list.child(tip(r, &item["tip"]));
            }
            ranks = ranks.child(list)
        }
        body.child(ranks)
    }
    fn review_panel(&self, cx: &mut Context<Self>) -> Div {
        let v = &self.review;
        let mut nav = row().justify_between().child(heading(val(&v["title"])));
        for (i, t) in ["‹ 上次选牌", "‹ 上一层", "下一层 ›", "下次选牌 ›"]
            .into_iter()
            .enumerate()
        {
            if v["nav"][i].is_number() {
                nav = nav.child(action(90 + i, t, false, cx, move |a| {
                    a.go(a.review["nav"][i].clone())
                }))
            } else {
                nav = nav.child(txt(t, 14., DIM).opacity(0.5))
            }
        }
        nav = nav.child(action(94, "返回战绩", true, cx, |a| {
            a.review = Value::Null
        }));
        let mut content = stack().gap_3().child(txt(val(&v["desc"]), 15., WHITE));
        for (i, d) in arr(&v["delta"]).iter().enumerate() {
            let n = num(&d["count"]);
            let name = format!(
                "{}    {}{}",
                val(&d["kind"]),
                val(&d["label"]),
                if n > 1 {
                    format!(" ×{n}")
                } else {
                    String::new()
                }
            );
            content = content.child(tip(
                txt(name, 15., accent(&d["kind"])).id(("diff", i)),
                &d["tip"],
            ));
        }
        for (i, b) in arr(&v["blocks"]).iter().enumerate() {
            let mut section = plate().id(("block", i)).child(heading(val(&b["title"])));
            if let Some(cards) = b["offers"].as_array() {
                section = section.child(items(cards, "offers", true))
            }
            if let Some(cards) = b["deck"].as_array() {
                section = section.child(txt(val(&b["stats"]), 14., TEAL));
                if let Some(relics) = b["relics"].as_array() {
                    section = section
                        .child(txt(format!("遗物   {}", relics.len()), 14., GOLD))
                        .child(items(relics, "inventory", false))
                } else {
                    section = section.child(txt("遗物   未记录", 14., DIM))
                }
                if let Some(ps) = b["potions"].as_array() {
                    let count = ps.iter().filter(|v| !v.is_null()).count();
                    section =
                        section
                            .child(txt(format!("药水   {count} / {}", ps.len()), 14., GOLD))
                            .child(row().flex_wrap().children(ps.iter().enumerate().map(
                                |(j, p)| {
                                    txt(
                                        format!("{}    {}", j + 1, p.as_str().unwrap_or("空槽")),
                                        14.,
                                        if p.is_null() { DIM } else { TEAL },
                                    )
                                    .bg(rgb(0x223944))
                                    .px_3()
                                    .py_1()
                                    .rounded_md()
                                },
                            )));
                } else {
                    section = section.child(txt("药水   未记录", 14., DIM))
                }
                section = section.child(items(cards, "snapshot", false));
            }
            content = content.child(section)
        }
        stack()
            .flex_1()
            .min_h_0()
            .child(nav)
            .child(self.chart(cx))
            .child(
                row()
                    .flex_1()
                    .min_h_0()
                    .child(
                        div()
                            .flex_1()
                            .h_full()
                            .min_w_0()
                            .id("floor-review")
                            .track_scroll(&self.review_scroll)
                            .overflow_y_scroll()
                            .child(content),
                    )
                    .child(scrollbar(&self.review_scroll, cx)),
            )
    }
    fn dropdown(&self, i: usize, cx: &mut Context<Self>) -> Div {
        let options = arr(&self.data["options"][i]);
        let mut list = stack()
            .absolute()
            .left(px(20. + i as f32 * 177.))
            .top(px(189.))
            .w(px(169.))
            .gap_0()
            .max_h(px(303.))
            .bg(rgb(0x162831))
            .border_1()
            .border_color(rgb(0x6a8e9a))
            .rounded_md()
            .shadow_xl()
            .id(("filter-options", i))
            .overflow_y_scroll()
            .occlude();
        for (j, v) in options.iter().enumerate() {
            let d = row()
                .id(("option", j))
                .px_3()
                .h(px(34.))
                .child(val(v))
                .cursor_pointer()
                .when(self.filters[i] == j, |d| {
                    d.bg(rgb(0x285664)).text_color(rgb(GOLD))
                })
                .hover(|d| d.bg(rgb(0x396270)))
                .on_click(cx.listener(move |a, _, _, cx| {
                    a.filters[i] = j;
                    a.reset("list");
                    cx.notify()
                }));
            list = list.child(d)
        }
        div()
            .absolute()
            .size_full()
            .child(div().absolute().size_full().occlude().on_mouse_down(
                MouseButton::Left,
                cx.listener(|a, _, _, cx| {
                    a.menu = None;
                    cx.notify()
                }),
            ))
            .child(list)
    }
}

impl Render for History {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let mut ui = div()
            .size_full()
            .relative()
            .flex()
            .flex_col()
            .bg(rgb(0x0d171e))
            .font_family("Source Han Serif SC")
            .font_weight(FontWeight::MEDIUM)
            .text_size(px(15.))
            .text_color(rgb(WHITE))
            .track_focus(&self.focus)
            .on_key_down(cx.listener(Self::key))
            .child(
                img(HERO)
                    .absolute()
                    .size_full()
                    .object_fit(ObjectFit::Cover)
                    .opacity(0.13),
            );
        let mut main = stack().relative().h_full().px_5().pb_3();
        main = main.child(
            row()
                .h(px(46.))
                .child(pic("images/ui/charSelect/ironcladButton.png", 39., 39.))
                .child(
                    txt("APOTHEOSIS", 22., GOLD)
                        .font_family("Kreon")
                        .font_weight(FontWeight::BOLD),
                )
                .child(txt(" /   铁甲战士    ·    战绩统计", 16., WHITE)),
        );
        if self.review.is_object() {
            main = main.child(self.review_panel(cx));
        } else {
            let mut nav = row().h(px(33.));
            for (i, title) in ["历史战绩", "个人生涯", "我的收藏"].into_iter().enumerate()
            {
                nav = nav.child(action(1 + i, title, i == self.page, cx, move |a| {
                    if !a.busy {
                        a.page = i;
                        a.reset("list")
                    }
                }))
            }
            nav = nav
                .child(div().flex_1())
                .child(action(6, "原始记录", false, cx, |a| {
                    a.request("open", Value::Null, Value::Null)
                }))
                .child(action(7, "刷新", false, cx, |a| a.refresh()));
            main = main.child(nav).child(
                row().h(px(51.)).children(
                    ["已结算", "胜负", "胜率", "击杀心脏", "平均楼层"]
                        .into_iter()
                        .enumerate()
                        .map(|(i, title)| {
                            row()
                                .flex_1()
                                .h_full()
                                .justify_center()
                                .bg(rgb(PANEL))
                                .border_1()
                                .border_color(rgb(LINE))
                                .rounded_md()
                                .child(txt(title, 14., DIM))
                                .child(
                                    txt(val(&self.data["summary"][i]), 17., TEAL)
                                        .font_weight(FontWeight::BOLD),
                                )
                        }),
                ),
            );
            let mut filters = row().h(px(33.));
            for i in 0..5 {
                let label = val(&self.data["options"][i][self.filters[i]]);
                filters = filters.child(
                    action(
                        20 + i,
                        format!("{label}    ▾"),
                        self.filters[i] != 0,
                        cx,
                        move |a| {
                            if !a.busy {
                                a.menu = Some(i)
                            }
                        },
                    )
                    .w(px(169.)),
                )
            }
            main = main.child(filters);
            let mut panel = row().flex_1().min_h_0().items_start().gap_2();
            if self.page != 1 {
                panel = panel
                    .child(self.listing(cx))
                    .child(scrollbar(&self.list_scroll, cx))
            }
            let body = if self.page == 1 {
                self.career()
            } else {
                self.detail(cx)
            };
            main = main.child(
                panel
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .h_full()
                            .id("detail")
                            .track_scroll(&self.detail_scroll)
                            .overflow_y_scroll()
                            .child(body),
                    )
                    .child(scrollbar(&self.detail_scroll, cx)),
            );
        }
        let footer = if self.busy {
            "正在读取记录…"
        } else if !self.error.is_empty() {
            &self.error
        } else if self.review.is_object() {
            "← / → 切换楼层     ·     Esc 返回战绩    ·    悬停查看详情"
        } else {
            "悬停楼层、卡牌或遗物查看详情    ·    双击对局打开日志目录    ·    按开局模式统计，默认含练习局，未结算不计胜率。"
        };
        main =
            main.child(txt(footer, 13., if self.error.is_empty() { DIM } else { RED }).flex_none());
        ui = ui.child(main);
        if let Some(i) = self.menu {
            ui = ui.child(self.dropdown(i, cx))
        }
        ui.child(view::title_controls())
    }
}
