use crate::ui::widgets;
use base64::engine::general_purpose::{STANDARD, URL_SAFE_NO_PAD};
use base64::Engine;
use egui::{RichText, Ui};
use percent_encoding::{percent_decode_str, utf8_percent_encode, NON_ALPHANUMERIC};

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Base64,
    Url,
    Unicode,
}

#[derive(Default)]
pub struct CodecTool {
    mode: Option<Mode>,
    input: String,
    output: String,
    error: Option<String>,
}

impl CodecTool {
    fn mode(&self) -> Mode {
        self.mode.unwrap_or(Mode::Base64)
    }

    fn encode(&mut self) {
        self.error = None;
        self.output = match self.mode() {
            Mode::Base64 => STANDARD.encode(self.input.as_bytes()),
            Mode::Url => utf8_percent_encode(&self.input, NON_ALPHANUMERIC).to_string(),
            Mode::Unicode => {
                let mut out = String::new();
                for ch in self.input.chars() {
                    let code = ch as u32;
                    if code < 128 {
                        out.push(ch);
                    } else if code <= 0xFFFF {
                        out.push_str(&format!("\\u{code:04X}"));
                    } else {
                        out.push_str(&format!("\\u{{{code:X}}}"));
                    }
                }
                out
            }
        };
    }

    fn decode(&mut self) {
        self.error = None;
        let text = self.input.trim().to_owned();
        self.output = match self.mode() {
            Mode::Base64 => {
                let engine = if text.contains('-') || text.contains('_') {
                    URL_SAFE_NO_PAD
                } else {
                    STANDARD
                };
                match engine.decode(text.as_bytes()) {
                    Ok(bytes) => match String::from_utf8(bytes) {
                        Ok(s) => s,
                        Err(e) => {
                            self.error = Some(format!("解码成功但不是 UTF-8 文本：{} 字节", e.as_bytes().len()));
                            String::new()
                        }
                    },
                    Err(e) => {
                        self.error = Some(e.to_string());
                        String::new()
                    }
                }
            }
            Mode::Url => percent_decode_str(&text)
                .decode_utf8()
                .map(|s| s.into_owned())
                .unwrap_or_else(|e| {
                    self.error = Some(e.to_string());
                    String::new()
                }),
            Mode::Unicode => {
                let mut out = String::new();
                let mut chars = text.chars().peekable();
                while let Some(c) = chars.next() {
                    if c == '\\' && chars.peek() == Some(&'u') {
                        chars.next();
                        if chars.peek() == Some(&'{') {
                            chars.next();
                            let mut hex = String::new();
                            for c in chars.by_ref() {
                                if c == '}' {
                                    break;
                                }
                                hex.push(c);
                            }
                            match u32::from_str_radix(&hex, 16).ok().and_then(char::from_u32) {
                                Some(ch) => out.push(ch),
                                None => {
                                    self.error = Some(format!("无法解析 \\u{{{hex}}}"));
                                }
                            }
                        } else {
                            let mut hex = String::new();
                            for _ in 0..4 {
                                match chars.next() {
                                    Some(c) => hex.push(c),
                                    None => break,
                                }
                            }
                            match u32::from_str_radix(&hex, 16).ok().and_then(char::from_u32) {
                                Some(ch) => out.push(ch),
                                None => self.error = Some(format!("无法解析 \\u{hex}")),
                            }
                        }
                    } else {
                        out.push(c);
                    }
                }
                out
            }
        };
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let total_w = ui.available_width();
        let total_h = (crate::ui::theme::body_height() - 34.0).max(200.0);
        let col_w = ((total_w - 14.0) / 2.0).max(180.0);
        let mut idx = match self.mode() {
            Mode::Base64 => 0,
            Mode::Url => 1,
            Mode::Unicode => 2,
        };

        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 14.0;

            // 左：输入内容 + 编码 / 解码
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        ui.label(RichText::new("输入内容").size(12.0).strong().color(pal.ink));
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                ui.spacing_mut().item_spacing.x = 8.0;
                                if crate::ui::theme::success_button(ui, &pal, "解码", 60.0)
                                    .clicked()
                                {
                                    self.decode();
                                }
                                if crate::ui::theme::primary_button(ui, &pal, "编码", 60.0)
                                    .clicked()
                                {
                                    self.encode();
                                }
                            },
                        );
                    });
                    ui.add_space(6.0);
                    let h = (total_h - 30.0).max(140.0);
                    egui::Frame::none()
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.set_min_height(h);
                            ui.add_sized(
                                egui::vec2(col_w - 16.0, h - 6.0),
                                egui::TextEdit::multiline(&mut self.input)
                                    .font(egui::TextStyle::Monospace)
                                    .desired_width(f32::INFINITY)
                                    .hint_text("要编码 / 解码的内容"),
                            );
                        });
                },
            );

            // 右：结果 + 交换 / 复制
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        ui.label(RichText::new("结果").size(12.0).strong().color(pal.ink));
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                ui.spacing_mut().item_spacing.x = 8.0;
                                if crate::ui::theme::flat_button(ui, &pal, "复制").clicked() {
                                    ui.ctx().copy_text(self.output.clone());
                                }
                                if crate::ui::theme::flat_button(ui, &pal, "交换").clicked() {
                                    std::mem::swap(&mut self.input, &mut self.output);
                                }
                            },
                        );
                    });
                    ui.add_space(6.0);
                    let h = (total_h - 30.0).max(140.0);
                    let mut out = self.output.clone();
                    egui::Frame::none()
                        .fill(if ui.visuals().dark_mode {
                            egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                        } else {
                            egui::Color32::WHITE
                        })
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.set_min_height(h);
                            egui::ScrollArea::vertical()
                                .id_salt("codec-out")
                                .auto_shrink([false, false])
                                .max_height(h - 6.0)
                                .show(ui, |ui| {
                                    ui.add_sized(
                                        egui::vec2(col_w - 18.0, h - 8.0),
                                        egui::TextEdit::multiline(&mut out)
                                            .font(egui::TextStyle::Monospace)
                                            .desired_width(f32::INFINITY)
                                            .interactive(false),
                                    );
                                });
                        });
                    if let Some(err) = &self.error {
                        ui.add_space(4.0);
                        ui.label(
                            RichText::new(err)
                                .size(12.0)
                                .color(egui::Color32::from_rgb(0xC5, 0x22, 0x1F)),
                        );
                    }
                },
            );
        });

        // 底部子工具标签：Base64 / URL / Unicode 转义（原版就是 South 方向的 QTabWidget）
        crate::ui::theme::bottom_tabs(
            ui,
            &pal,
            &["Base64", "URL", "Unicode 转义"],
            &mut idx,
        );
        self.mode = Some(match idx {
            1 => Mode::Url,
            2 => Mode::Unicode,
            _ => Mode::Base64,
        });
    }
}