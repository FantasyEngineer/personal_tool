use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Default)]
pub struct ColorTool {
    hex_input: String,
    rgb: Option<[u8; 3]>,
}

impl ColorTool {
    fn set_hex(&mut self, text: &str) {
        if let Some(rgb) = parse_hex(text) {
            self.rgb = Some(rgb);
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.label(RichText::new("HEX").size(13.0));
            let resp = ui.add(
                egui::TextEdit::singleline(&mut self.hex_input)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(160.0)
                    .hint_text("#1A73E8"),
            );
            if resp.changed() {
                let text = self.hex_input.clone();
                self.set_hex(&text);
            }
        });

        let mut rgb = self.rgb.unwrap_or([0x1a, 0x73, 0xe8]);
        ui.horizontal(|ui| {
            ui.label(RichText::new("取色").size(13.0));
            if egui::color_picker::color_edit_button_srgb(ui, &mut rgb).changed() {
                self.rgb = Some(rgb);
                self.hex_input = format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2]);
            }

            let (rect, _) = ui.allocate_exact_size(egui::vec2(120.0, 28.0), egui::Sense::hover());
            ui.painter()
                .rect_filled(rect, 4.0, egui::Color32::from_rgb(rgb[0], rgb[1], rgb[2]));
        });

        self.rgb = Some(rgb);

        ui.add_space(10.0);
        let (r, g, b) = (rgb[0], rgb[1], rgb[2]);
        let (h, s, l) = rgb_to_hsl(r, g, b);
        let (hv, sv, vv) = rgb_to_hsv(r, g, b);
        let (c, m, y, k) = rgb_to_cmyk(r, g, b);

        widgets::section(ui, "转换结果");
        widgets::kv(ui, "HEX", &format!("#{r:02X}{g:02X}{b:02X}"));
        widgets::kv(ui, "HEX（小写）", &format!("#{r:02x}{g:02x}{b:02x}"));
        widgets::kv(ui, "RGB", &format!("{r}, {g}, {b}"));
        widgets::kv(ui, "RGBA", &format!("{r}, {g}, {b}, 255"));
        widgets::kv(ui, "CSS rgb()", &format!("rgb({r}, {g}, {b})"));
        widgets::kv(ui, "HSL", &format!("{h:.0}°, {s:.0}%, {l:.0}%"));
        widgets::kv(ui, "HSV", &format!("{hv:.0}°, {sv:.0}%, {vv:.0}%"));
        widgets::kv(
            ui,
            "CMYK",
            &format!("{:.0}%, {:.0}%, {:.0}%, {:.0}%", c * 100.0, m * 100.0, y * 100.0, k * 100.0),
        );
        widgets::kv(
            ui,
            "整数",
            &format!("{}", (r as u32) << 16 | (g as u32) << 8 | b as u32),
        );
    }
}

fn parse_hex(text: &str) -> Option<[u8; 3]> {
    let clean = text.trim().trim_start_matches('#');
    match clean.len() {
        3 => {
            let mut out = [0u8; 3];
            for (index, ch) in clean.chars().enumerate() {
                let value = ch.to_digit(16)? as u8;
                out[index] = value * 17;
            }
            Some(out)
        }
        6 => {
            let value = u32::from_str_radix(clean, 16).ok()?;
            Some([
                ((value >> 16) & 0xFF) as u8,
                ((value >> 8) & 0xFF) as u8,
                (value & 0xFF) as u8,
            ])
        }
        8 => {
            let value = u32::from_str_radix(clean, 16).ok()?;
            Some([
                ((value >> 16) & 0xFF) as u8,
                ((value >> 8) & 0xFF) as u8,
                (value & 0xFF) as u8,
            ])
        }
        _ => None,
    }
}

fn rgb_to_hsl(r: u8, g: u8, b: u8) -> (f64, f64, f64) {
    let (r, g, b) = (r as f64 / 255.0, g as f64 / 255.0, b as f64 / 255.0);
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    let l = (max + min) / 2.0;
    if (max - min).abs() < f64::EPSILON {
        return (0.0, 0.0, l * 100.0);
    }
    let d = max - min;
    let s = if l > 0.5 {
        d / (2.0 - max - min)
    } else {
        d / (max + min)
    };
    let h = if max == r {
        ((g - b) / d + if g < b { 6.0 } else { 0.0 }) / 6.0
    } else if max == g {
        ((b - r) / d + 2.0) / 6.0
    } else {
        ((r - g) / d + 4.0) / 6.0
    };
    (h * 360.0, s * 100.0, l * 100.0)
}

fn rgb_to_hsv(r: u8, g: u8, b: u8) -> (f64, f64, f64) {
    let (r, g, b) = (r as f64 / 255.0, g as f64 / 255.0, b as f64 / 255.0);
    let max = r.max(g).max(b);
    let min = r.min(g).min(b);
    let d = max - min;
    let h = if d < f64::EPSILON {
        0.0
    } else if max == r {
        60.0 * (((g - b) / d) % 6.0)
    } else if max == g {
        60.0 * (((b - r) / d) + 2.0)
    } else {
        60.0 * (((r - g) / d) + 4.0)
    };
    let h = if h < 0.0 { h + 360.0 } else { h };
    let s = if max < f64::EPSILON { 0.0 } else { d / max };
    (h, s * 100.0, max * 100.0)
}

fn rgb_to_cmyk(r: u8, g: u8, b: u8) -> (f64, f64, f64, f64) {
    let (r, g, b) = (r as f64 / 255.0, g as f64 / 255.0, b as f64 / 255.0);
    let k = 1.0 - r.max(g).max(b);
    if k >= 1.0 {
        return (0.0, 0.0, 0.0, 1.0);
    }
    (
        (1.0 - r - k) / (1.0 - k),
        (1.0 - g - k) / (1.0 - k),
        (1.0 - b - k) / (1.0 - k),
        k,
    )
}
