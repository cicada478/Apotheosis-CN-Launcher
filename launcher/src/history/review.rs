use super::*;

impl History {
    pub(super) fn career(&self) -> Div {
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
        body = body
            .child(Self::decision_stats(&c["decisions"]))
            .child(levels);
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
    pub(super) fn review_panel(&self, cx: &mut Context<Self>) -> Div {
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
        let mut content = stack().gap_3().child(
            row()
                .child(action(95, "本层决策", true, cx, |a| {
                    a.open_decisions(a.review["n"].clone(), 0)
                }))
                .child(action(96, "练习本层", false, cx, |a| {
                    a.open_drill(a.review["n"].clone(), Value::Null)
                }))
                .child(txt(val(&v["desc"]), 15., WHITE).flex_1()),
        );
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
}
