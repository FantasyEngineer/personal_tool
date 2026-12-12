use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Default)]
pub struct DivmodTool {
    a: String,
    b: String,
    result: String,
    error: Option<String>,
}

impl DivmodTool {
    fn compute(&mut self) {
        self.error = None;
        self.result.clear();
        let a: f64 = match self.a.trim().parse() {
            Ok(v) => v,
            Err(_) => {
                self.error = Some("被除数不是数字".to_owned());
                return;
            }
        };
        let b: f64 = match self.b.trim().parse() {
            Ok(v) => v,
            Err(_) => {
                self.error = Some("除数不是数字".to_owned());
                return;
            }
        };
        if b == 0.0 {
            self.error = Some("除数不能为 0".to_owned());
            return;
        }

        let quotient = (a / b).trunc();
        let remainder = a - quotient * b;
        let mut out = String::new();
        out.push_str(&format!("{a} ÷ {b} = {}\n", a / b));
        out.push_str(&format!("商（整除）：{quotient}\n"));
        out.push_str(&format!("余数：{remainder}\n"));

        if a >= 0.0 && b > 0.0 && a.fract() == 0.0 && b.fract() == 0.0 {
            let (ia, ib) = (a as i64, b as i64);
            out.push_str(&format!("整数除法：{ia} / {ib} = {} … {}\n", ia / ib, ia % ib));
            out.push_str(&format!("向上取整：{}\n", (ia + ib - 1) / ib));
        }
        self.result = out;
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(10.0);

        ui.horizontal(|ui| {
            ui.label(RichText::new("被除数").size(13.0));
            ui.add(egui::TextEdit::singleline(&mut self.a).desired_width(140.0));
            ui.label(RichText::new("÷").size(16.0));
            ui.label(RichText::new("除数").size(13.0));
            ui.add(egui::TextEdit::singleline(&mut self.b).desired_width(140.0));
            if ui.button("计算").clicked() {
                self.compute();
            }
        });

        if let Some(err) = &self.error {
            ui.add_space(6.0);
            widgets::status(ui, false, err);
        }
        if !self.result.is_empty() {
            ui.add_space(8.0);
            widgets::output(ui, &self.result.clone(), 8);
        }
    }
}
