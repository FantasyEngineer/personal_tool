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

    bc_text: String,
    bc_bits: Vec<u8>,
    bc_error: Option<String>,
    bc_msg: Option<String>,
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

    fn build_barcode(&mut self) {
        self.bc_error = None;
        self.bc_msg = None;
        if self.bc_text.trim().is_empty() {
            self.bc_bits.clear();
            return;
        }
        let text = self.bc_text.trim();
        if let Some(c) = text.chars().find(|c| (*c as u32) < 32 || (*c as u32) > 126) {
            self.bc_bits.clear();
            self.bc_error = Some(format!("Code 128 只支持可打印 ASCII，含有不支持的字符「{c}」"));
            return;
        }
        // 库要求显式给出起始字符集：Ɓ 表示 Code 128 B
        let data = format!("\u{0181}{text}");
        match barcoders::sym::code128::Code128::new(&data) {
            Ok(e) => self.bc_bits = e.encode(),
            Err(e) => {
                self.bc_bits.clear();
                self.bc_error = Some(format!("{e}"));
            }
        }
    }

    /// 把条形码画成一张位图，宽度按模块数铺开
    fn barcode_shot(&self) -> Option<crate::platform::Shot> {
        if self.bc_bits.is_empty() {
            return None;
        }
        let quiet = 10usize;
        let total = self.bc_bits.len() + quiet * 2;
        let module = (1400 / total).max(2);
        let (w, bar_h) = (total * module, 180usize);
        let h = bar_h + 40;
        let mut px = vec![255u8; w * h * 4];
        for (i, b) in self.bc_bits.iter().enumerate() {
            if *b == 0 {
                continue;
            }
            let x0 = (quiet + i) * module;
            for y in 0..bar_h {
                for x in x0..(x0 + module) {
                    let idx = (y * w + x) * 4;
                    px[idx] = 0;
                    px[idx + 1] = 0;
                    px[idx + 2] = 0;
                    px[idx + 3] = 255;
                }
            }
        }
        Some(crate::platform::Shot { w, h, px })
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
                1 => self.barcode_ui(ui, &pal),
                2 => self.uuid_ui(ui, &pal),
                _ => self.random_ui(ui, &pal),
            },
        );

        crate::ui::theme::bottom_tabs(
            ui,
            &pal,
            &["二维码", "条形码", "UUID", "随机数"],
            &mut idx,
        );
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

    fn barcode_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.label(RichText::new("内容").size(12.0).color(pal.ink));
        ui.add(
            egui::TextEdit::multiline(&mut self.bc_text)
                .hint_text("输入文字/链接（Code 128，可打印 ASCII）")
                .desired_rows(2)
                .desired_width(f32::INFINITY),
        );
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            if crate::ui::theme::primary_button(ui, pal, "生成", 90.0).clicked() {
                self.build_barcode();
            }
            if crate::ui::theme::bar_button(ui, pal, "粘贴").clicked() {
                let t = crate::platform::clipboard_text();
                if !t.trim().is_empty() {
                    self.bc_text = t;
                }
            }
            if crate::ui::theme::bar_button(ui, pal, "保存图片").clicked() {
                if let Some(shot) = self.barcode_shot() {
                    if let Some(path) = rfd::FileDialog::new()
                        .set_file_name("barcode.png")
                        .add_filter("PNG 图片", &["png"])
                        .save_file()
                    {
                        self.bc_msg = Some(match crate::platform::save_png(&shot, &path) {
                            Ok(_) => "已保存".to_owned(),
                            Err(e) => format!("保存失败：{e}"),
                        });
                    }
                } else {
                    self.bc_msg = Some("请先生成条形码".to_owned());
                }
            }
        });
        ui.add_space(6.0);
        if let Some(err) = &self.bc_error {
            ui.label(
                RichText::new(err)
                    .size(12.0)
                    .color(egui::Color32::from_rgb(0xC5, 0x22, 0x1F)),
            );
        }
        if let Some(m) = &self.bc_msg {
            widgets::hint(ui, m);
        }
        if self.bc_bits.is_empty() {
            if self.bc_error.is_none() {
                widgets::hint(ui, "请输入内容");
            }
            return;
        }
        let (resp, painter) = ui.allocate_painter(
            egui::vec2(ui.available_width(), 190.0),
            egui::Sense::hover(),
        );
        let rect = resp.rect;
        painter.rect_filled(rect, 0.0, Color32::WHITE);
        let total = self.bc_bits.len() + 20;
        let cw = rect.width() / total as f32;
        for (i, b) in self.bc_bits.iter().enumerate() {
            if *b == 0 {
                continue;
            }
            let x = rect.left() + (10 + i) as f32 * cw;
            painter.rect_filled(
                egui::Rect::from_min_size(
                    egui::pos2(x, rect.top() + 6.0),
                    egui::vec2(cw.max(1.0), 140.0),
                ),
                0.0,
                Color32::BLACK,
            );
        }
        widgets::hint(ui, "Code 128 · 纯本地生成");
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
