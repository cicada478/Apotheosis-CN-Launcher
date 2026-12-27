use super::*;

impl History {
    pub(super) fn decision_entry(&self, cx: &mut Context<Self>) -> Div {
        let d = &self.data["detail"];
        if num(&d["decisions"]) == 0 {
            return txt("本局没有逐步决策记录，仍可查看已有战绩。", 14., DIM);
        }
        plate()
            .child(
                row()
                    .child(heading("决策复盘"))
                    .child(txt(
                        format!(
                            "共 {} 步    ·    玩家分歧 {} 次",
                            d["decisions"], d["different"]
                        ),
                        14.,
                        DIM,
                    ))
                    .child(div().flex_1())
                    .child(action(100, "查看全部", false, cx, |a| {
                        a.open_decisions(Value::Null, 0)
                    }))
                    .when(num(&d["highlights"]) > 0, |r| {
                        r.child(action(
                            101,
                            format!("值得回看  {}", d["highlights"]),
                            true,
                            cx,
                            |a| a.open_decisions(Value::Null, 1),
                        ))
                    }),
            )
            .when(num(&d["merged"]) > 0, |p| {
                p.child(txt(
                    format!(
                        "已合并 {} 个等价动作，展开候选可查看原始操作。",
                        d["merged"]
                    ),
                    13.,
                    TEAL,
                ))
            })
    }

    pub(super) fn open_decisions(&mut self, floor: Value, focus: usize) {
        self.send(json!({"op":"decisions", "key":self.data["key"], "floor":floor, "focus":focus}))
    }
    fn filter_decisions(&mut self, focus: usize, category: Value, offset: usize) {
        self.send(
            json!({"op":"decisions","key":self.data["key"],"floor":self.decisions["floor"],
                         "focus":focus,"category":category,"offset":offset}),
        )
    }
    pub(super) fn turn_page(&mut self, next: bool) {
        let d = &self.decisions;
        let i = num(&d["offset"]);
        if (next && i < num(&d["last"])) || (!next && i > 0) {
            self.filter_decisions(
                num(&d["focus"]),
                d["category"].clone(),
                if next { i + 1 } else { i - 1 },
            )
        }
    }

    pub(super) fn decision_stats(d: &Value) -> Div {
        let stats = arr(&d["stats"]);
        let mut panel = plate().child(row().child(heading("玩家决策一致率")).child(txt(
            format!("有决策记录  {} / {} 局", d["covered"], d["games"]),
            14.,
            DIM,
        )));
        if stats.is_empty() {
            panel = panel.child(txt("没有可比较的玩家多选记录。", 15., DIM))
        } else {
            panel = panel.child(row().children(
                ["决策类型", "隐藏提示", "提示曾显示"].map(|v| txt(v, 14., DIM).flex_1()),
            ));
            for s in stats {
                panel = panel.child(row().children(
                    (0..3).map(|i| txt(val(&s[i]), 15., [WHITE, TEAL, GOLD][i]).flex_1()),
                ))
            }
        }
        panel.child(txt(
            format!(
                "一致次数 / 可比次数    ·    排除 AI 操作 {} 次、单一候选或信息不足 {} 次",
                d["auto"], d["excluded"]
            ),
            13.,
            DIM,
        ))
    }

    fn decision_card(&self, r: &Value, i: usize, cx: &mut Context<Self>) -> impl IntoElement {
        let open = self.expanded == Some(i);
        let mut card = plate()
            .gap_1()
            .id(("step", i))
            .cursor_pointer()
            .when(open, |d| d.border_color(rgb(0x55948f)))
            .hover(|d| d.bg(rgb(0x203640)))
            .on_click(cx.listener(move |a, _, _, cx| {
                a.expanded = if open { None } else { Some(i) };
                cx.notify()
            }))
            .child(
                row()
                    .child(txt(
                        format!(
                            "{}   #{}    {}",
                            if open { "▾" } else { "▸" },
                            r["index"],
                            val(&r["title"])
                        ),
                        14.,
                        DIM,
                    ))
                    .child(div().flex_1())
                    .child(txt(
                        val(&r["reason"]),
                        14.,
                        if r["agreed"] == false { RED } else { GOLD },
                    )),
            )
            .child(
                row()
                    .child(
                        txt(
                            format!("{}    {}", val(&r["actor"]), val(&r["played"])),
                            16.,
                            WHITE,
                        )
                        .flex_1(),
                    )
                    .child(txt(format!("AI 首选    {}", val(&r["top"])), 16., TEAL).flex_1())
                    .child(txt(val(&r["source"]), 13., DIM)),
            );
        if open {
            if r["floor"].is_number() {
                let step = r["index"].clone();
                card = card.child(
                    row()
                        .id(("drill-step", i))
                        .child(action(
                            200 + i,
                            "收藏或练习这一步",
                            false,
                            cx,
                            move |a| a.open_drill(Value::Null, step.clone()),
                        ))
                        .child(txt("从对应楼层的存档开始", 13., DIM))
                        .on_click(|_, _, cx| cx.stop_propagation()),
                );
            }
            card = card.child(div().h(px(1.)).bg(rgb(LINE)).my_1());
            if arr(&r["choices"]).is_empty() {
                card = card.child(txt("这一步未记录候选方案。", 14., DIM))
            } else {
                card = card.child(
                    row()
                        .child(txt("策略概率", 13., DIM).w(px(86.)))
                        .child(txt("候选动作", 13., DIM).flex_1())
                        .child(txt("原始操作", 13., DIM).flex_1())
                        .child(txt("标记", 13., DIM).w(px(180.))),
                );
                for o in arr(&r["choices"]) {
                    let n = num(&o["count"]);
                    let name = if n > 1 {
                        format!("{} ×{n}", val(&o["label"]))
                    } else {
                        val(&o["label"])
                    };
                    card = card.child(
                        row()
                            .py_1()
                            .child(txt(val(&o["prob"]), 15., GOLD).w(px(86.)))
                            .child(txt(name, 15., WHITE).flex_1())
                            .child(txt(val(&o["inputs"]), 13., DIM).flex_1())
                            .child(txt(val(&o["tags"]), 14., TEAL).w(px(180.))),
                    );
                }
            }
        }
        card
    }

    pub(super) fn decision_panel(&self, cx: &mut Context<Self>) -> Div {
        let d = &self.decisions;
        let scope = if d["floor"].is_number() {
            format!("第 {} 层", d["floor"])
        } else {
            "整局".into()
        };
        let current = num(&d["offset"]);
        let last = num(&d["last"]);
        let mut nav = row()
            .child(heading(format!("决策复盘   /   {scope}")))
            .child(txt(
                format!("筛选出 {} / {} 步", d["matches"], d["total"]),
                14.,
                DIM,
            ))
            .child(div().flex_1());
        if self.review.is_object() {
            nav = nav.child(action(
                102,
                if d["floor"].is_number() {
                    "看整局"
                } else {
                    "只看本层"
                },
                false,
                cx,
                |a| {
                    let floor = if a.decisions["floor"].is_number() {
                        Value::Null
                    } else {
                        a.review["n"].clone()
                    };
                    a.open_decisions(floor, num(&a.decisions["focus"]))
                },
            ))
        }
        nav = nav
            .child(
                action(103, "‹ 上页", false, cx, |a| a.turn_page(false)).opacity(if current > 0 {
                    1.
                } else {
                    0.45
                }),
            )
            .child(txt(format!("{} / {}", current + 1, last + 1), 14., WHITE))
            .child(
                action(104, "下页 ›", false, cx, |a| a.turn_page(true))
                    .opacity(if current < last { 1. } else { 0.45 }),
            )
            .child(action(105, "返回", true, cx, |a| {
                if !a.busy {
                    a.decisions = Value::Null
                }
            }));
        let mut filters = row().flex_wrap().gap_1();
        for (j, v) in arr(&d["focuses"]).iter().enumerate() {
            filters = filters.child(
                action(110 + j, val(v), num(&d["focus"]) == j, cx, move |a| {
                    a.filter_decisions(j, a.decisions["category"].clone(), 0)
                })
                .px_2(),
            )
        }
        let mut cats = row().flex_wrap().gap_1();
        for (j, v) in arr(&d["categories"]).iter().enumerate() {
            let name = v.clone();
            cats = cats.child(
                action(140 + j, val(v), d["category"] == *v, cx, move |a| {
                    a.filter_decisions(num(&a.decisions["focus"]), name.clone(), 0)
                })
                .px_2()
                .h(px(27.))
                .text_size(px(13.)),
            )
        }
        let mut content = stack();
        if d["legacy"] == true {
            content = content.child(txt(
                "含旧日志，部分候选或提示状态可能缺失。旧记录里无法区分的同名操作不计入分歧。",
                13.,
                GOLD,
            ))
        }
        if arr(&d["items"]).is_empty() {
            content = content.child(plate().child(txt(
                if num(&d["total"]) == 0 {
                    "本层未记录决策。"
                } else {
                    "没有符合条件的决策，请调整上方筛选。"
                },
                16.,
                DIM,
            )))
        }
        for (i, r) in arr(&d["items"]).iter().enumerate() {
            content = content.child(self.decision_card(r, i, cx))
        }
        stack().flex_1().min_h_0().child(nav).child(filters).child(cats)
            .child(txt("值得回看优先列出玩家分歧和推荐调整。前两项策略概率差不足 10 个百分点时，AI 自动操作每层精选一步。",13.,DIM))
            .child(row().flex_1().min_h_0()
                .child(div().flex_1().h_full().min_w_0().id("decision-list").track_scroll(&self.decision_scroll)
                    .overflow_y_scroll().child(content))
                .child(scrollbar(&self.decision_scroll,cx)))
    }
}
