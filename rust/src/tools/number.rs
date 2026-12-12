use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Default)]
pub struct NumberTool {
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
        widgets::section(ui, "进制转换");
        let mut base = self.base();
        ui.horizontal(|ui| {
            ui.label(RichText::new("源进制").size(13.0));
            for b in [2u32, 8, 10, 16] {
                ui.radio_value(&mut base, b, b.to_string());
            }
            self.base = Some(base);
        });
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.input)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(240.0)
                    .hint_text("FF / 1010 / 255"),
            );
            if ui.button("转换").clicked() {
                self.convert();
            }
        });
        if let Some(err) = &self.error {
            widgets::status(ui, false, err);
        }
        if !self.result.is_empty() {
            widgets::output(ui, &self.result.clone(), 6);
        }

        ui.add_space(12.0);
        widgets::section(ui, "罗马数字");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.roman_in)
                    .desired_width(200.0)
                    .hint_text("2026 或 MMXXVI"),
            );
            if ui.button("互转").clicked() {
                self.roman();
            }
            if !self.roman_out.is_empty() {
                ui.label(RichText::new(&self.roman_out).monospace().size(14.0));
                widgets::copy(ui, &self.roman_out);
            }
        });

        ui.add_space(12.0);
        widgets::section(ui, "金额大写");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.amount)
                    .desired_width(200.0)
                    .hint_text("12345.67"),
            );
            if ui.button("转换").clicked() {
                self.rmb();
            }
        });
        if !self.amount_out.is_empty() {
            ui.horizontal(|ui| {
                ui.label(RichText::new(&self.amount_out).size(15.0));
                widgets::copy(ui, &self.amount_out);
            });
        }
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