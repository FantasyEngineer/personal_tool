use crate::ui::widgets;
use egui::{RichText, Ui};
use regex::Regex;

const PRESETS: &[(&str, &str)] = &[
    ("邮箱", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ("手机号", r"1[3-9]\d{9}"),
    ("IPv4", r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"),
    ("URL", r"https?://[^\s]+"),
    ("日期", r"\d{4}-\d{2}-\d{2}"),
    ("时间", r"\b\d{2}:\d{2}(?::\d{2})?\b"),
    ("中文", r"[\u4e00-\u9fa5]+"),
    ("十六进制颜色", r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b"),
    ("UUID", r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"),
];

#[derive(Default)]
struct Options {
    ignore_case: bool,
    multi_line: bool,
    dot_all: bool,
}

#[derive(Default)]
pub struct RegexTool {
    pattern: String,
    text: String,
    error: Option<String>,
    hits: Vec<Hit>,
    opts: Options,
}

struct Hit {
    range: (usize, usize),
    groups: Vec<String>,
}

impl RegexTool {
    fn run(&mut self) {
        self.hits.clear();
        self.error = None;
        if self.pattern.is_empty() {
            return;
        }
        let mut prefix = String::from("(?");
        if self.opts.ignore_case {
            prefix.push('i');
        }
        if self.opts.multi_line {
            prefix.push('m');
        }
        if self.opts.dot_all {
            prefix.push('s');
        }
        prefix.push(')');
        let full = if prefix == "(?)" {
            self.pattern.clone()
        } else {
            format!("{prefix}{}", self.pattern)
        };

        let regex = match Regex::new(&full) {
            Ok(r) => r,
            Err(e) => {
                self.error = Some(e.to_string());
                return;
            }
        };

        for caps in regex.captures_iter(&self.text).take(2000) {
            let whole = caps.get(0).unwrap();
            let mut groups = Vec::new();
            for i in 1..caps.len() {
                groups.push(
                    caps.get(i)
                        .map(|m| m.as_str().to_owned())
                        .unwrap_or_else(|| "(未捕获)".to_owned()),
                );
            }
            self.hits.push(Hit {
                range: (whole.start(), whole.end()),
                groups,
            });
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.label(RichText::new("表达式").size(13.0));
            let width = (ui.available_width() - 10.0).max(200.0);
            let resp = ui.add(
                egui::TextEdit::singleline(&mut self.pattern)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(width)
                    .hint_text(r"如：\d{4}-\d{2}-\d{2}"),
            );
            if resp.changed() {
                self.run();
            }
        });

        ui.horizontal(|ui| {
            if ui.checkbox(&mut self.opts.ignore_case, "忽略大小写").changed() {
                self.run();
            }
            if ui.checkbox(&mut self.opts.multi_line, "多行 ^$").changed() {
                self.run();
            }
            if ui.checkbox(&mut self.opts.dot_all, ". 匹配换行").changed() {
                self.run();
            }
        });

        ui.add_space(4.0);
        ui.horizontal_wrapped(|ui| {
            widgets::hint(ui, "常用：");
            for (name, pattern) in PRESETS {
                if ui.small_button(*name).clicked() {
                    self.pattern = (*pattern).to_owned();
                    self.run();
                }
            }
        });

        ui.add_space(6.0);
        ui.label(RichText::new("测试文本").size(13.0));
        if ui
            .add(
                egui::TextEdit::multiline(&mut self.text)
                    .font(egui::TextStyle::Monospace)
                    .desired_rows(8)
                    .desired_width(f32::INFINITY),
            )
            .changed()
        {
            self.run();
        }

        ui.add_space(6.0);
        match &self.error {
            Some(err) => widgets::status(ui, false, &format!("表达式有误：{err}")),
            None => {
                let ok = !self.pattern.is_empty();
                widgets::status(
                    ui,
                    ok || self.hits.is_empty(),
                    &format!("命中 {} 处", self.hits.len()),
                )
            }
        }

        if !self.hits.is_empty() {
            ui.add_space(6.0);
            egui::ScrollArea::vertical()
                .id_salt("regex-hits")
                .max_height(260.0)
                .show(ui, |ui| {
                    for (index, hit) in self.hits.iter().enumerate() {
                        let text = &self.text[hit.range.0..hit.range.1];
                        ui.horizontal(|ui| {
                            ui.label(
                                RichText::new(format!("#{index}"))
                                    .size(12.0)
                                    .color(egui::Color32::from_gray(150)),
                            );
                            ui.label(RichText::new(text).monospace().size(13.0));
                            widgets::copy(ui, text);
                        });
                        if !hit.groups.is_empty() {
                            ui.horizontal_wrapped(|ui| {
                                ui.add_space(18.0);
                                for (gi, group) in hit.groups.iter().enumerate() {
                                    ui.label(
                                        RichText::new(format!("${}: {group}", gi + 1))
                                            .size(12.0)
                                            .color(egui::Color32::from_rgb(0x1a, 0x5c, 0xc8)),
                                    );
                                }
                            });
                        }
                    }
                });
        }
    }
}
