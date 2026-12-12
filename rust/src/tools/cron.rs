use crate::ui::widgets;
use chrono::{Local, Utc};
use cron::Schedule;
use egui::{RichText, Ui};
use std::str::FromStr;

const PRESETS: &[(&str, &str)] = &[
    ("每分钟", "* * * * *"),
    ("每 5 分钟", "*/5 * * * *"),
    ("每小时整点", "0 * * * *"),
    ("每天 9:00", "0 9 * * *"),
    ("工作日 9:00", "0 9 * * MON-FRI"),
    ("每周一 8:30", "30 8 * * MON"),
    ("每月 1 号 0:00", "0 0 1 * *"),
    ("每天 18:00", "0 18 * * *"),
];

#[derive(Default)]
pub struct CronTool {
    expr: String,
    result: String,
    error: Option<String>,
}

impl CronTool {
    fn run(&mut self) {
        self.error = None;
        self.result.clear();
        let expr = self.expr.trim();
        if expr.is_empty() {
            return;
        }
        let normalized = normalize(expr);
        match Schedule::from_str(&normalized) {
            Ok(schedule) => {
                let mut out = String::new();
                out.push_str(&format!("解析用表达式：{normalized}\n\n接下来 8 次执行（本地时间）：\n"));
                for (index, dt) in schedule.upcoming(Utc).take(8).enumerate() {
                    out.push_str(&format!(
                        "{:>2}. {}\n",
                        index + 1,
                        dt.with_timezone(&Local).format("%Y-%m-%d %H:%M:%S %a")
                    ));
                }
                self.result = out;
            }
            Err(e) => self.error = Some(e.to_string()),
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.expr)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(300.0)
                    .hint_text("0 9 * * MON-FRI"),
            );
            if ui.button("解析").clicked() {
                self.run();
            }
        });

        ui.add_space(4.0);
        ui.horizontal_wrapped(|ui| {
            widgets::hint(ui, "常用：");
            for (name, expr) in PRESETS {
                if ui.small_button(*name).clicked() {
                    self.expr = (*expr).to_owned();
                    self.run();
                }
            }
        });

        if let Some(err) = &self.error {
            ui.add_space(6.0);
            widgets::status(ui, false, &format!("表达式有误：{err}"));
        }
        if !self.result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.result.clone(), 12);
        }

        ui.add_space(12.0);
        widgets::section(ui, "字段说明");
        let rows = [
            ("第 1 段", "分钟 0-59"),
            ("第 2 段", "小时 0-23"),
            ("第 3 段", "日 1-31"),
            ("第 4 段", "月 1-12 或 JAN-DEC"),
            ("第 5 段", "周 0-6 或 SUN-SAT（0/7 都是周日）"),
        ];
        for (left, right) in rows {
            ui.horizontal(|ui| {
                ui.add_sized(
                    [70.0, 18.0],
                    egui::Label::new(RichText::new(left).size(12.0).color(egui::Color32::from_gray(140))),
                );
                ui.label(RichText::new(right).size(13.0));
            });
        }
        widgets::hint(ui, "符号：* 任意 · , 列表 · - 区间 · / 步长");
    }
}

fn normalize(expr: &str) -> String {
    let parts: Vec<&str> = expr.split_whitespace().collect();
    if parts.len() == 5 {
        format!("0 {}", parts.join(" "))
    } else {
        expr.to_owned()
    }
}
