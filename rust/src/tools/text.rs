use crate::ui::widgets;
use egui::{RichText, Ui};
use std::collections::BTreeMap;

#[derive(Default)]
pub struct TextTool {
    tab: usize,
    diff: crate::tools::diffx::DiffTool,
    input: String,
    output: String,
    naming_input: String,
}

impl TextTool {
    fn apply<F: Fn(&str) -> String>(&mut self, f: F) {
        self.output = f(&self.input);
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let mut idx = self.tab;
        if idx == 1 {
            self.diff.ui(ui);
        } else {
            self.process_ui(ui);
        }
        crate::ui::theme::bottom_tabs(ui, &pal, &["处理与统计", "文本对比"], &mut idx);
        self.tab = idx;
    }

    fn process_ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.label(RichText::new("输入").size(13.0));
        widgets::mono_area(ui, "text-in", &mut self.input, 10);

        ui.add_space(4.0);
        ui.horizontal_wrapped(|ui| {
            if ui.button("排序 ↑").clicked() {
                self.apply(|s| {
                    let mut lines: Vec<&str> = s.lines().collect();
                    lines.sort();
                    lines.join("\n")
                });
            }
            if ui.button("排序 ↓").clicked() {
                self.apply(|s| {
                    let mut lines: Vec<&str> = s.lines().collect();
                    lines.sort();
                    lines.reverse();
                    lines.join("\n")
                });
            }
            if ui.button("去重").clicked() {
                self.apply(|s| {
                    let mut seen = std::collections::HashSet::new();
                    s.lines()
                        .filter(|l| seen.insert(l.to_string()))
                        .collect::<Vec<_>>()
                        .join("\n")
                });
            }
            if ui.button("去重 + 计数").clicked() {
                self.apply(|s| {
                    let mut counter: BTreeMap<&str, usize> = BTreeMap::new();
                    for line in s.lines() {
                        *counter.entry(line).or_insert(0) += 1;
                    }
                    counter
                        .iter()
                        .map(|(line, n)| format!("{n:>6}  {line}"))
                        .collect::<Vec<_>>()
                        .join("\n")
                });
            }
            if ui.button("去空行").clicked() {
                self.apply(|s| {
                    s.lines()
                        .filter(|l| !l.trim().is_empty())
                        .collect::<Vec<_>>()
                        .join("\n")
                });
            }
            if ui.button("去首尾空格").clicked() {
                self.apply(|s| s.lines().map(|l| l.trim()).collect::<Vec<_>>().join("\n"));
            }
            if ui.button("合并成一行").clicked() {
                self.apply(|s| {
                    s.split_whitespace().collect::<Vec<_>>().join(" ")
                });
            }
            if ui.button("SQL IN").clicked() {
                self.apply(|s| {
                    let items: Vec<String> = s
                        .lines()
                        .map(|l| l.trim())
                        .filter(|l| !l.is_empty())
                        .map(|l| format!("'{}'", l.replace('\'', "''")))
                        .collect();
                    format!("({})", items.join(", "))
                });
            }
            if ui.button("清空").clicked() {
                self.input.clear();
                self.output.clear();
            }
        });

        ui.add_space(8.0);
        ui.horizontal_wrapped(|ui| {
            let chars = self.input.chars().count();
            let lines = if self.input.is_empty() {
                0
            } else {
                self.input.lines().count()
            };
            let words = self.input.split_whitespace().count();
            widgets::hint(
                ui,
                &format!(
                    "统计：{chars} 字符 · {lines} 行 · {words} 词 · {} 字节",
                    self.input.len()
                ),
            );
        });

        ui.add_space(6.0);
        ui.label(RichText::new("结果").size(13.0));
        widgets::output(ui, &self.output, 10);

        ui.add_space(12.0);
        widgets::section(ui, "命名风格转换");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.naming_input)
                    .desired_width(260.0)
                    .hint_text("如 user_name / UserName / user-name"),
            );
        });
        if !self.naming_input.trim().is_empty() {
            let words = split_words(&self.naming_input);
            let variants = [
                ("snake_case", words.join("_").to_lowercase()),
                ("kebab-case", words.join("-").to_lowercase()),
                ("camelCase", camel(&words, false)),
                ("PascalCase", camel(&words, true)),
                ("CONSTANT_CASE", words.join("_").to_uppercase()),
                ("dot.case", words.join(".").to_lowercase()),
            ];
            for (name, value) in variants {
                widgets::kv(ui, name, &value);
            }
        }
    }
}

fn split_words(input: &str) -> Vec<String> {
    let mut words = Vec::new();
    let mut current = String::new();
    let mut prev_lower = false;

    for ch in input.chars() {
        if !ch.is_alphanumeric() {
            if !current.is_empty() {
                words.push(std::mem::take(&mut current));
            }
            prev_lower = false;
            continue;
        }
        if ch.is_uppercase() && prev_lower && !current.is_empty() {
            words.push(std::mem::take(&mut current));
        }
        prev_lower = ch.is_lowercase() || ch.is_numeric();
        current.push(ch);
    }
    if !current.is_empty() {
        words.push(current);
    }
    words
}

fn camel(words: &[String], pascal: bool) -> String {
    let mut out = String::new();
    for (index, word) in words.iter().enumerate() {
        let lower = word.to_lowercase();
        if index == 0 && !pascal {
            out.push_str(&lower);
        } else {
            let mut chars = lower.chars();
            if let Some(first) = chars.next() {
                out.push(first.to_uppercase().next().unwrap_or(first));
                out.push_str(chars.as_str());
            }
        }
    }
    out
}
