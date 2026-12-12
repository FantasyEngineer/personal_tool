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
    tab: usize,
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
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let mut idx = self.tab;
        let body_h = (crate::ui::theme::body_height() - 34.0).max(160.0);

        ui.allocate_ui_with_layout(
            egui::vec2(ui.available_width(), body_h),
            egui::Layout::top_down(egui::Align::Min),
            |ui| match idx {
                0 => self.qr_ui(ui, &pal),
                1 => self.uuid_ui(ui, &pal),
                _ => self.random_ui(ui, &pal),
            },
        );

        crate::ui::theme::bottom_tabs(ui, &pal, &["二维码", "UUID", "随机数"], &mut idx);
        self.tab = idx;
    }

    fn qr_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.horizontal(|ui| {
            crate::ui::theme::field(ui, pal, &mut self.qr_text, 320.0, "输入内容后点生成");
            if crate::ui::theme::primary_button(ui, pal, "生成二维码", 100.0).clicked() {
                self.build_qr();
            }
        });
        ui.add_space(8.0);
        if let Some(err) = &self.qr_error {
            ui.label(
                RichText::new(err)
                    .size(12.0)
                    .color(egui::Color32::from_rgb(0xC5, 0x22, 0x1F)),
            );
        }
        if let Some(code) = &self.qr {
            let size = 260.0_f32.min(ui.available_width());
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
                        let min = rect.min + egui::vec2(x as f32 * cell, y as f32 * cell);
                        painter.rect_filled(
                            egui::Rect::from_min_size(min, egui::vec2(cell, cell)),
                            0.0,
                            Color32::BLACK,
                        );
                    }
                }
            }
            ui.add_space(4.0);
            widgets::hint(ui, &format!("版本 {modules}×{modules} 模块 · 纯本地生成"));
        } else if self.qr_error.is_none() {
            widgets::hint(ui, "二维码在这里显示");
        }
    }

    fn uuid_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("数量").size(12.0).color(pal.ink));
            crate::ui::theme::field(ui, pal, &mut self.uuid_count, 80.0, "5");
            if crate::ui::theme::primary_button(ui, pal, "生成", 70.0).clicked() {
                self.gen_uuid();
            }
            if !self.uuids.is_empty() && crate::ui::theme::flat_button(ui, pal, "全部复制").clicked()
            {
                ui.ctx().copy_text(self.uuids.join("\n"));
            }
        });
        ui.add_space(8.0);
        if self.uuids.is_empty() {
            widgets::hint(ui, "点生成后逐条列出");
        } else {
            let h = (crate::ui::theme::body_height() - 120.0).max(120.0);
            egui::ScrollArea::vertical()
                .id_salt("uuid-list")
                .auto_shrink([false, false])
                .max_height(h)
                .show(ui, |ui| {
                    for id in &self.uuids {
                        ui.horizontal(|ui| {
                            ui.label(RichText::new(id).monospace().size(13.0));
                            widgets::copy(ui, id);
                        });
                    }
                });
        }
    }

    fn random_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("长度").size(12.0).color(pal.ink));
            crate::ui::theme::field(ui, pal, &mut self.random_len, 80.0, "16");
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
            if crate::ui::theme::primary_button(ui, pal, "生成", 70.0).clicked() {
                self.gen_random();
            }
        });
        ui.add_space(10.0);
        if !self.random_result.is_empty() {
            ui.horizontal(|ui| {
                ui.label(RichText::new(&self.random_result).monospace().size(15.0));
                widgets::copy(ui, &self.random_result);
            });
        } else {
            widgets::hint(ui, "点生成立即得到随机串");
        }
    }
}
