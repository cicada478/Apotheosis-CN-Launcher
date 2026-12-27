use super::*;

impl History {
    pub(super) fn open_drill(&mut self, floor: Value, step: Value) {
        self.send(json!({"op":"practice","key":self.data["key"],"floor":floor,"step":step}))
    }

    fn reload_book(&mut self, tab: usize, id: Value, toggle: bool, refresh: bool) {
        let p = &self.practice;
        self.send(
            json!({"op":"practice","key":p["key"],"floor":p["floor"],"step":p["step"],
                         "tab":tab,"selected":id,"toggle":toggle,"refresh":refresh}),
        )
    }

    fn refresh_point(&mut self, toggle: bool) {
        self.reload_book(
            num(&self.practice["tab"]),
            self.practice["current"]["id"].clone(),
            toggle,
            !toggle,
        )
    }

    pub(crate) fn practice_progress(
        &mut self,
        state: &Value,
        running: bool,
        cx: &mut Context<Self>,
    ) {
        if !self.exercising {
            return;
        }
        self.practice_status = state["error"]
            .as_str()
            .or(state["status"].as_str())
            .unwrap_or("")
            .to_owned();
        self.exercising = running;
        if !running && self.practice.is_object() {
            self.refresh_point(false)
        }
        cx.notify()
    }

    fn launch_drill(&mut self, mode: &str, cx: &mut Context<Self>) {
        if self.busy || self.exercising {
            return;
        }
        let token = self.practice["current"]["token"].clone();
        let sent = self
            .launcher
            .update(cx, |app, cx| {
                if app.running() || app.offline {
                    return false;
                }
                app.send(json!({"op":"start","values":app.values,"drill":token,"mode":mode}));
                cx.notify();
                app.starting()
            })
            .unwrap_or(false);
        self.exercising = sent;
        self.practice_status = if sent {
            "正在载入练习副本…"
        } else {
            "已有对局运行中或启动接口不可用。"
        }
        .into();
    }

    pub(super) fn practice_panel(&self, cx: &mut Context<Self>) -> Div {
        let p = &self.practice;
        let current = &p["current"];
        let mut nav = row().child(heading(if p["key"].is_null() {
            "练习与错题本"
        } else {
            "选择练习起点"
        }));
        for (i, t) in arr(&p["tabs"]).iter().enumerate() {
            nav = nav.child(action(300 + i, val(t), num(&p["tab"]) == i, cx, move |a| {
                a.reload_book(i, Value::Null, false, false)
            }))
        }
        nav = nav
            .child(div().flex_1())
            .child(action(305, "刷新", false, cx, |a| a.refresh_point(false)))
            .child(action(306, "返回", true, cx, |a| {
                if !a.busy {
                    a.practice = Value::Null
                }
            }));
        let mut list = stack()
            .id("practice-list")
            .w(px(304.))
            .h_full()
            .overflow_y_scroll()
            .track_scroll(&self.practice_list);
        for (i, item) in arr(&p["items"]).iter().enumerate() {
            let id = item["id"].clone();
            let active = id == current["id"];
            let desc = if item["note"].is_object() {
                format!(
                    "{}    {}",
                    val(&item["note"]["kind"]),
                    val(&item["note"]["played"])
                )
            } else {
                format!("种子  {}", val(&item["seed"]))
            };
            list = list.child(
                plate()
                    .id(("practice", i))
                    .gap_1()
                    .cursor_pointer()
                    .when(active, |d| d.border_color(rgb(GOLD)).bg(rgb(0x264550)))
                    .hover(|d| d.bg(rgb(0x28404c)))
                    .child(txt(val(&item["title"]), 15., WHITE))
                    .child(txt(desc, 13., DIM))
                    .child(
                        row()
                            .child(txt(
                                if item["pinned"] == true {
                                    "★ 已收藏"
                                } else {
                                    ""
                                },
                                13.,
                                GOLD,
                            ))
                            .child(txt(
                                if item["death"] == true { "阵亡" } else { "" },
                                13.,
                                RED,
                            ))
                            .child(div().flex_1())
                            .child(txt(format!("{} 次记录", item["n"]), 13., TEAL)),
                    )
                    .on_click(cx.listener(move |a, _, _, cx| {
                        a.reload_book(num(&a.practice["tab"]), id.clone(), false, false);
                        cx.notify()
                    })),
            )
        }
        let body = if current.is_null() {
            plate().child(heading("没有符合条件的练习"))
                .child(txt("可从历史战绩点「选层练习」，或在展开的决策里收藏具体操作。阵亡局面会自动收录。",15.,DIM))
                .child(txt("若原局没有对应存档，仍可回看已有决策。",14.,DIM))
        } else {
            self.point_detail(cx)
        };
        stack()
            .flex_1()
            .min_h_0()
            .child(nav)
            .when(!self.practice_status.is_empty(), |d| {
                d.child(txt(self.practice_status.clone(), 14., GOLD))
            })
            .child(
                row()
                    .flex_1()
                    .min_h_0()
                    .items_start()
                    .child(list)
                    .child(scrollbar(&self.practice_list, cx))
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .h_full()
                            .id("practice-body")
                            .track_scroll(&self.practice_detail)
                            .overflow_y_scroll()
                            .child(body),
                    )
                    .child(scrollbar(&self.practice_detail, cx)),
            )
    }

    fn point_detail(&self, cx: &mut Context<Self>) -> Div {
        let p = &self.practice;
        let item = &p["current"];
        let pin = item["pinned"] == true;
        let mut card = plate()
            .child(
                row()
                    .justify_between()
                    .child(heading(val(&item["title"])))
                    .child(action(
                        310,
                        if pin {
                            "★ 取消收藏"
                        } else {
                            "☆ 加入错题本"
                        },
                        pin,
                        cx,
                        |a| a.refresh_point(true),
                    )),
            )
            .child(txt(
                format!(
                    "种子 {}    ·    起始生命 {}    ·    目标  {}",
                    val(&item["seed"]),
                    val(&p["hp"]),
                    val(&p["goal"])
                ),
                14.,
                DIM,
            ));
        let note = &item["note"];
        if note.is_object() {
            card = card
                .child(txt(
                    format!(
                        "{}  ·  回合 {}     {}选了 {}     AI 首选 {}",
                        val(&note["kind"]),
                        val(&note["turn"]),
                        val(&note["actor"]),
                        val(&note["played"]),
                        val(&note["top"])
                    ),
                    15.,
                    GOLD,
                ))
                .child(txt(
                    "从本层存档重打。所选操作用于定位复盘，无法直接跳到出牌瞬间。",
                    13.,
                    DIM,
                ))
        }
        if p["problem"] != "" {
            card = card.child(txt(val(&p["problem"]), 15., RED))
        } else {
            let mut start = row();
            for (i, (mode, label)) in [
                ("blind", "隐藏提示练习"),
                ("guided", "辅助练习"),
                ("ai", "观看 AI 示范"),
            ]
            .into_iter()
            .enumerate()
            {
                start = start.child(
                    row()
                        .id(("mode", i))
                        .h(px(38.))
                        .flex_1()
                        .justify_center()
                        .rounded_md()
                        .bg(rgb(if i == 0 { 0x266058 } else { 0x294450 }))
                        .cursor_pointer()
                        .when(self.exercising, |d| d.opacity(0.5))
                        .hover(|d| d.bg(rgb(0x37736d)))
                        .child(txt(label, 15., WHITE))
                        .on_click(cx.listener(move |a, _, _, cx| {
                            a.launch_drill(mode, cx);
                            cx.notify()
                        })),
                )
            }
            card = card.child(start).child(txt(
                "从同一份副本开始，达到目标后自动结束。按 P 切换控制权，按 F 开关提示。",
                13.,
                DIM,
            ))
        }
        if item["event"] == true && p["problem"] == "" {
            card = card.child(txt(
                "部分事件需要先手动操作。AI 无法接管时，可改用隐藏提示练习。",
                13.,
                GOLD,
            ))
        }
        let mut scores = row();
        for s in arr(&p["stats"]) {
            scores = scores.child(
                plate()
                    .flex_1()
                    .child(txt(val(&s["title"]), 15., GOLD))
                    .child(txt(
                        format!(
                            "完成 {} / {} 次    ·    最佳剩余生命 {}",
                            s["wins"],
                            s["n"],
                            val(&s["best"])
                        ),
                        15.,
                        TEAL,
                    )),
            )
        }
        let mut body = stack().child(card).child(scores);
        let mut history = plate().child(heading("练习记录")).child(txt(
            "次数只计已完成或阵亡的挑战。混合操作单列，最佳生命只比较达成目标的记录。",
            13.,
            DIM,
        ));
        for h in arr(&p["history"]) {
            history = history.child(
                row()
                    .child(txt(val(&h["at"]), 14., DIM).w(px(104.)))
                    .child(txt(val(&h["mode"]), 14., WHITE).flex_1())
                    .child(
                        txt(
                            val(&h["result"]),
                            14.,
                            if h["success"] == true { TEAL } else { GOLD },
                        )
                        .w(px(65.)),
                    )
                    .child(txt(
                        format!(
                            "生命 {}    {} 回合    {} 步",
                            val(&h["hp"]),
                            h["turns"],
                            h["steps"]
                        ),
                        14.,
                        WHITE,
                    )),
            )
        }
        if arr(&p["history"]).is_empty() {
            history = history.child(txt(
                "还没有练习记录。完成一次挑战后，结果会显示在这里。",
                14.,
                DIM,
            ))
        }
        body = body.child(history);
        let compare = plate()
            .child(heading("人机对比  /  最近一次有效挑战"))
            .when(p["difference"] != "", |d| {
                d.child(txt(val(&p["difference"]), 15., GOLD))
            })
            .child(txt(
                "按各自的操作顺序列出回合和动作。行动改变后，两边的局面可能不同。",
                13.,
                DIM,
            ));
        let mut sides = row().items_start();
        for (side, name) in [("player", "玩家"), ("ai", "AI 示范")] {
            let a = &p["latest"][side];
            let mut col = stack().flex_1().child(txt(name, 16., GOLD));
            if a.is_object() {
                col = col.child(txt(
                    format!(
                        "{}   ·   生命 {}   ·   {} 步",
                        val(&a["result"]),
                        val(&a["hp"]),
                        a["steps"]
                    ),
                    14.,
                    TEAL,
                ));
                for action in arr(&a["actions"]) {
                    col = col.child(txt(val(action), 14., WHITE))
                }
            } else {
                col = col.child(txt("暂无有效记录", 14., DIM))
            }
            sides = sides.child(col)
        }
        body.child(compare.child(sides))
    }
}
