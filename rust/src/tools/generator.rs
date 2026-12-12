use crate::ui::widgets;
use egui::{Color32, RichText, Ui};
use qrcode::types::Color as QrColor;
use qrcode::QrCode;
use rand::Rng;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Charset {
    Alnum,
    Hex,
    Base64Url,
    Digits,
}

impl Charset {
    fn sample(self) -> &'static str {
        match self {
            Charset::Alnum => "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789",
            Charset::Hex => "0123456789abcdef",
            Charset::Base64Url => "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_",
            Charset::Digits => "0123456789",
        }
    }
    fn name(self) -> &'static str {
        match self {
            Charset::Alnum => "字母数字（去易混）",
            Charset::Hex => "十六进制",
            Charset::Base64Url => "Base64URL",
            Charset::Digits => "纯数字",
        }
    }
}

#[derive(Default)]
pub struct GeneratorTool {
    uuid_count: String,
    uuids: Vec<String>,

    random_len: String,
    charset: Option<Charset>,
    random_result: String,

    qr_text: String,
    qr: Option<QrCode>,
    qr_error: Option<String>,
}

impl GeneratorTool {
    fn gen_uuid(&mut self) {
        let count: usize = self.uuid_count.trim().parse().unwrap_or(5).min(50);
        self.uuids = (0..count.max(1))
            .map(|_| uuid::Uuid::new_v4().to_string())
            .collect();
    }

    fn gen_random(&mut self) {
        let len: usize = self.random_len.trim().parse().unwrap_or(16).min(256);
        let charset = self.charset.unwrap_or(Charset::Alnum).sample();
        let chars: Vec<char> = charset.chars().collect();
        let mut rng = rand::thread_rng();
        self.random_result = (0..len.max(1))
            .map(|_| chars[rng.gen_range(0..chars.len())])
            .collect();
    }

    fn build_qr(&mut self) {
        self.qr_error = None;
        if self.qr_text.trim().is_empty() {
            self.qr = None;
            return;
        }
        match QrCode::new(self.qr_text.as_bytes()) {
            Ok(code) => self.qr = Some(code),
            Err(e) => {
                self.qr = None;
                self.qr_error = Some(format!("{e}"));
            }
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let width = ui.available_width();
        let half = (width - 16.0) / 2.0;

        ui.horizontal_top(|ui| {
            ui.allocate_ui_with_layout(
                egui::vec2(half, 0.0),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    widgets::section(ui, "UUID v4");
                    ui.horizontal(|ui| {
                        ui.add(
                            egui::TextEdit::singleline(&mut self.uuid_count)
                                .desired_width(60.0)
                                .hint_text("5"),
                        );
                        if ui.button("生成").clicked() {
                            self.gen_uuid();
                        }
                        if !self.uuids.is_empty() && ui.button("全部复制").clicked() {
                            ui.ctx().copy_text(self.uuids.join("\n"));
                        }
                    });
                    if self.uuids.is_empty() {
                        widgets::hint(ui, "点生成后逐条列出");
                    } else {
                        egui::ScrollArea::vertical()
                            .id_salt("uuid-list")
                            .max_height(160.0)
                            .show(ui, |ui| {
                                for id in &self.uuids {
                                    ui.horizontal(|ui| {
                                        ui.label(RichText::new(id).monospace().size(13.0));
                                        widgets::copy(ui, id);
                                    });
                                }
                            });
                    }

                    ui.add_space(14.0);
                    widgets::section(ui, "随机串");
                    ui.horizontal(|ui| {
                        ui.add(
                            egui::TextEdit::singleline(&mut self.random_len)
                                .desired_width(60.0)
                                .hint_text("16"),
                        );
                        let mut charset = self.charset.unwrap_or(Charset::Alnum);
                        egui::ComboBox::from_id_salt("charset")
                            .selected_text(charset.name())
                            .show_ui(ui, |ui| {
                                for c in [
                                    Charset::Alnum,
                                    Charset::Hex,
                                    Charset::Base64Url,
                                    Charset::Digits,
                                ] {
                                    ui.selectable_value(&mut charset, c, c.name());
                                }
                            });
                        self.charset = Some(charset);
                        if ui.button("生成").clicked() {
                            self.gen_random();
                        }
                    });
                    if !self.random_result.is_empty() {
                        ui.horizontal(|ui| {
                            ui.label(RichText::new(&self.random_result).monospace().size(13.0));
                            widgets::copy(ui, &self.random_result);
                        });
                    }
                },
            );

            ui.add_space(16.0);

            ui.allocate_ui_with_layout(
                egui::vec2(half, 0.0),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    widgets::section(ui, "二维码");
                    ui.add(
                        egui::TextEdit::singleline(&mut self.qr_text)
                            .desired_width(f32::INFINITY)
                            .hint_text("输入内容后点生成"),
                    );
                    if ui.button("生成二维码").clicked() {
                        self.build_qr();
                    }
                    if let Some(err) = &self.qr_error {
                        widgets::status(ui, false, err);
                    }
                    if let Some(code) = &self.qr {
                        let size = 240.0_f32.min(ui.available_width());
                        let (resp, painter) =
                            ui.allocate_painter(egui::vec2(size, size), egui::Sense::hover());
                        let rect = resp.rect;
                        painter.rect_filled(rect, 0.0, Color32::WHITE);
                        let modules = code.width();
                        let cell = size / modules as f32;
                        let colors = code.to_colors();
                        for y in 0..modules {
                            for x in 0..modules {
                                if colors[y * modules + x] == QrColor::Dark {
                                    let min = rect.min
                                        + egui::vec2(x as f32 * cell, y as f32 * cell);
                                    painter.rect_filled(
                                        egui::Rect::from_min_size(
                                            min,
                                            egui::vec2(cell, cell),
                                        ),
                                        0.0,
                                        Color32::BLACK,
                                    );
                                }
                            }
                        }
                        widgets::hint(ui, &format!("版本 {modules}×{modules} 模块 · 纯本地生成"));
                    } else if self.qr_error.is_none() {
                        widgets::hint(ui, "二维码在这里显示，可右键截图保存");
                    }
                },
            );
        });
    }
}