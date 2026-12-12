use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Default)]
pub struct NumberTool {
    tab: usize,
    input: String,
    base: Option<u32>,
    result: String,
    error: Option<String>,

    roman_in: String,
    roman_out: String,

    amount: String,
    amount_out: String,
}

impl NumberTool {
    fn base(&self) -> u32 {
        self.base.unwrap_or(10)
    }

    fn convert(&mut self) {
        self.error = None;
        self.result.clear();
        let text = self.input.trim().replace('_', "");
        if text.is_empty() {
            return;
        }
        match i64::from_str_radix(&text, self.base()) {
            Ok(value) => {
                let mut out = String::new();
                out.push_str(&format!("十进制：{value}\n"));
                out.push_str(&format!("二进制：{value:b}\n"));
                out.push_str(&format!("八进制：{value:o}\n"));
                out.push_str(&format!("十六进制：{value:X}\n"));
                if value >= 0 && value <= 0x10FFFF {
                    if let Some(ch) = char::from_u32(value as u32) {
                        if !ch.is_control() {
                            out.push_str(&format!("Unicode：U+{value:04X}  {ch}\n"));
                        }
                    }
                }
                if value >= 0 {
                    out.push_str(&format!("字节：{}\n", (value as f64) / 1024.0));
                }
                self.result = out;
            }
            Err(e) => self.error = Some(format!("{} 进制下解析失败：{e}", self.base())),
        }
    }

    fn roman(&mut self) {
        let text = self.roman_in.trim().to_owned();
        if text.is_empty() {
            self.roman_out.clear();
            return;
        }
        if let Ok(value) = text.parse::<i64>() {
            self.roman_out = match to_roman(value) {
                Some(s) => s,
                None => "超出范围（1 ~ 3999）".to_owned(),
            };
        } else {
            self.roman_out = match from_roman(&text) {
                Some(v) => v.to_string(),
                None => "不是合法的罗马数字".to_owned(),
            };
        }
    }

    fn rmb(&mut self) {
        match self.amount.trim().parse::<f64>() {
            Ok(value) => self.amount_out = rmb_upper(value),
            Err(_) => self.amount_out = "请输入数字金额".to_owned(),
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let total_h = (crate::ui::theme::body_height() - 34.0).max(200.0);
        let col_w = ((ui.available_width() - 14.0) / 2.0).max(220.0);
        let mut idx = self.tab;

        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 14.0;

            // 左：输入与操作
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    match idx {
                        0 => self.base_ui(ui, &pal),
                        1 => self.roman_ui(ui, &pal),
                        _ => self.rmb_ui(ui, &pal),
                    }
                },
            );

            // 右：结果
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.label(
                        RichText::new("结果")
                            .size(12.0)
                            .strong()
                            .color(pal.ink),
                    );
                    ui.add_space(6.0);
                    let text = match idx {
                        0 => self.result.clone(),
                        1 => self.roman_out.clone(),
                        _ => self.amount_out.clone(),
                    };
                    let mut view = text.clone();
                    egui::Frame::none()
                        .fill(if ui.visuals().dark_mode {
                            egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                        } else {
                            egui::Color32::WHITE
                        })
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(8.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 18.0);
                            ui.set_min_height((total_h - 74.0).max(120.0));
                            if text.is_empty() {
                                ui.label(
                                    RichText::new("转换结果会显示在这里")
                                        .size(12.0)
                                        .color(pal.muted),
                                );
                            } else {
                                ui.add(
                                    egui::TextEdit::multiline(&mut view)
                                        .font(egui::TextStyle::Monospace)
                                        .desired_width(f32::INFINITY)
                                        .desired_rows(10)
                                        .interactive(false),
                                );
                            }
                        });
                    if !text.is_empty()
                        && crate::ui::theme::flat_button(ui, &pal, "复制").clicked()
                    {
                        ui.ctx().copy_text(text);
                    }
                },
            );
        });

        crate::ui::theme::bottom_tabs(ui, &pal, &["进制", "罗马数字", "金额大写"], &mut idx);
        self.tab = idx;
    }

    fn base_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        let mut base = self.base();
        ui.horizontal(|ui| {
            ui.label(RichText::new("源进制").size(12.0).color(pal.ink));
            for b in [2u32, 8, 10, 16] {
                ui.radio_value(&mut base, b, b.to_string());
            }
            self.base = Some(base);
        });
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            crate::ui::theme::field(ui, pal, &mut self.input, 200.0, "FF / 1010 / 255");
            if crate::ui::theme::primary_button(ui, pal, "转换", 70.0).clicked() {
                self.convert();
            }
        });
        if let Some(err) = &self.error {
            ui.add_space(4.0);
            ui.label(
                RichText::new(err)
                    .size(12.0)
                    .color(egui::Color32::from_rgb(0xC5, 0x22, 0x1F)),
            );
        }
    }

    fn roman_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.label(RichText::new("阿拉伯数字 ↔ 罗马数字").size(12.0).color(pal.ink));
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            crate::ui::theme::field(ui, pal, &mut self.roman_in, 200.0, "2026 或 MMXXVI");
            if crate::ui::theme::primary_button(ui, pal, "互转", 70.0).clicked() {
                self.roman();
            }
        });
    }

    fn rmb_ui(&mut self, ui: &mut Ui, pal: &crate::ui::theme::Pal) {
        ui.label(RichText::new("金额小写 → 人民币大写").size(12.0).color(pal.ink));
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            crate::ui::theme::field(ui, pal, &mut self.amount, 200.0, "12345.67");
            if crate::ui::theme::primary_button(ui, pal, "转换", 70.0).clicked() {
                self.rmb();
            }
        });
    }
}

fn to_roman(mut value: i64) -> Option<String> {
    if !(1..=3999).contains(&value) {
        return None;
    }
    const TABLE: &[(i64, &str)] = &[
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    ];
    let mut out = String::new();
    for (number, symbol) in TABLE {
        while value >= *number {
            out.push_str(symbol);
            value -= number;
        }
    }
    Some(out)
}

fn from_roman(text: &str) -> Option<i64> {
    let mut total = 0i64;
    let mut previous = 0i64;
    for ch in text.to_uppercase().chars().rev() {
        let value = match ch {
            'I' => 1,
            'V' => 5,
            'X' => 10,
            'L' => 50,
            'C' => 100,
            'D' => 500,
            'M' => 1000,
            _ => return None,
        };
        if value < previous {
            total -= value;
        } else {
            total += value;
            previous = value;
        }
    }
    if total > 0 {
        Some(total)
    } else {
        None
    }
}

fn rmb_upper(amount: f64) -> String {
    let digits = ["零", "壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖"];
    let units = ["", "拾", "佰", "仟"];
    let sections = ["", "万", "亿", "万亿"];

    let negative = amount < 0.0;
    let amount = amount.abs();
    let yuan = amount.trunc() as i64;
    let cents = (amount.fract() * 100.0).round() as i64;

    let mut out = String::new();
    if negative {
        out.push_str("负");
    }

    if yuan == 0 {
        out.push_str("零元");
    } else {
        let mut groups: Vec<i64> = Vec::new();
        let mut rest = yuan;
        while rest > 0 {
            groups.push(rest % 10000);
            rest /= 10000;
        }

        for (index, group) in groups.iter().enumerate().rev() {
            let mut text = String::new();
            let mut pending_zero = false;
            for position in (0..4).rev() {
                let digit = (group / 10i64.pow(position)) % 10;
                if digit == 0 {
                    pending_zero = true;
                } else {
                    if pending_zero && !text.is_empty() {
                        text.push_str("零");
                    }
                    pending_zero = false;
                    text.push_str(digits[digit as usize]);
                    text.push_str(units[position as usize]);
                }
            }
            if text.is_empty() {
                if !out.is_empty() && !out.ends_with('零') {
                    out.push('零');
                }
            } else {
                out.push_str(&text);
                out.push_str(sections[index]);
            }
        }
        while out.ends_with('零') {
            out.pop();
        }
        out.push_str("元");
    }

    let jiao = cents / 10;
    let fen = cents % 10;
    if jiao == 0 && fen == 0 {
        out.push_str("整");
    } else {
        if jiao > 0 {
            out.push_str(digits[jiao as usize]);
            out.push_str("角");
        } else if fen > 0 {
            out.push_str("零");
        }
        if fen > 0 {
            out.push_str(digits[fen as usize]);
            out.push_str("分");
        }
    }

    out
}