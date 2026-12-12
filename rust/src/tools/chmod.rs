use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Default)]
pub struct ChmodTool {
    bits: [bool; 9],
    octal: String,
    symbolic: String,
    note: Option<String>,
}

impl ChmodTool {
    fn refresh(&mut self) {
        let mut octal = String::new();
        let mut symbol = String::new();
        for group in 0..3 {
            let mut value = 0;
            let (r, w, x) = (
                self.bits[group * 3],
                self.bits[group * 3 + 1],
                self.bits[group * 3 + 2],
            );
            if r {
                value += 4;
                symbol.push('r');
            } else {
                symbol.push('-');
            }
            if w {
                value += 2;
                symbol.push('w');
            } else {
                symbol.push('-');
            }
            if x {
                value += 1;
                symbol.push('x');
            } else {
                symbol.push('-');
            }
            octal.push_str(&value.to_string());
        }
        self.octal = octal;
        self.symbolic = symbol;
    }

    fn apply_octal(&mut self) {
        self.note = None;
        let text = self.octal.trim().trim_start_matches('0');
        if text.len() > 3 || text.is_empty() || !text.chars().all(|c| ('0'..='7').contains(&c)) {
            self.note = Some("八进制权限位是 0~7 的三位数字，如 755".to_owned());
            return;
        }
        let padded = format!("{text:0>3}");
        self.bits = [false; 9];
        for (group, ch) in padded.chars().enumerate() {
            let value = ch.to_digit(8).unwrap_or(0) as usize;
            self.bits[group * 3] = value & 4 != 0;
            self.bits[group * 3 + 1] = value & 2 != 0;
            self.bits[group * 3 + 2] = value & 1 != 0;
        }
        self.refresh();
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(8.0);

        let labels = ["读 r (4)", "写 w (2)", "执行 x (1)"];
        let groups = ["所有者 u", "用户组 g", "其他人 o"];

        ui.horizontal_top(|ui| {
            for (group, group_name) in groups.iter().enumerate() {
                ui.vertical(|ui| {
                    ui.label(RichText::new(*group_name).size(13.0).strong());
                    for position in 0..3 {
                        let index = group * 3 + position;
                        let mut checked = self.bits[index];
                        if ui.checkbox(&mut checked, labels[position]).changed() {
                            self.bits[index] = checked;
                            self.refresh();
                        }
                    }
                });
                ui.add_space(16.0);
            }
        });

        ui.add_space(10.0);
        ui.horizontal(|ui| {
            ui.label(RichText::new("八进制").size(13.0));
            let resp = ui.add(
                egui::TextEdit::singleline(&mut self.octal)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(90.0)
                    .hint_text("755"),
            );
            if resp.changed() {
                self.apply_octal();
            }
            if let Some(note) = &self.note {
                widgets::hint(ui, note);
            }
        });

        if !self.symbolic.is_empty() {
            ui.add_space(6.0);
            widgets::kv(ui, "符号", &self.symbolic);
            widgets::kv(ui, "等价写法", &format!("chmod {}", self.octal));
            widgets::kv(
                ui,
                "权限列表",
                &format!("-{}", self.symbolic),
            );
        }

        ui.add_space(12.0);
        widgets::section(ui, "速查");
        for (octal, meaning) in [
            ("644", "文件：所有者读写，其他人只读"),
            ("600", "私密文件：只有所有者可读写"),
            ("755", "目录/脚本：所有者可写，其他人可读可执行"),
            ("700", "私有目录：只有所有者可进出"),
            ("775", "团队目录：同组可写"),
            ("777", "所有人可读写执行（慎用）"),
        ] {
            ui.horizontal(|ui| {
                ui.label(RichText::new(octal).monospace().size(13.0));
                ui.label(RichText::new(meaning).size(12.0).color(egui::Color32::from_gray(140)));
            });
        }
    }
}
