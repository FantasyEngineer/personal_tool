use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Clone, Copy, PartialEq, Eq)]
enum Method {
    EqualPayment,
    EqualPrincipal,
}

#[derive(Default)]
pub struct LoanTool {
    principal: String,
    rate: String,
    years: String,
    method: Option<Method>,
    result: String,
    error: Option<String>,
}

impl LoanTool {
    fn method(&self) -> Method {
        self.method.unwrap_or(Method::EqualPayment)
    }

    fn compute(&mut self) {
        self.error = None;
        self.result.clear();

        let principal: f64 = match self.principal.trim().parse::<f64>() {
            Ok(v) if v > 0.0 => v * 10_000.0,
            _ => {
                self.error = Some("贷款金额请填万元数字，如 120".to_owned());
                return;
            }
        };
        let rate: f64 = match self.rate.trim().parse::<f64>() {
            Ok(v) if v >= 0.0 => v / 100.0 / 12.0,
            _ => {
                self.error = Some("年利率请填百分数，如 3.85".to_owned());
                return;
            }
        };
        let months: u32 = match self.years.trim().parse::<f64>() {
            Ok(v) if v > 0.0 => (v * 12.0).round() as u32,
            _ => {
                self.error = Some("年限请填年数，如 30".to_owned());
                return;
            }
        };

        let mut out = String::new();
        out.push_str(&format!(
            "贷款 {:.2} 万元 · 年利率 {:.2}% · {} 年（{} 期）\n\n",
            principal / 10_000.0,
            rate * 12.0 * 100.0,
            months / 12,
            months
        ));

        match self.method() {
            Method::EqualPayment => {
                let factor = (1.0 + rate).powi(months as i32);
                let monthly = if rate == 0.0 {
                    principal / months as f64
                } else {
                    principal * rate * factor / (factor - 1.0)
                };
                let total = monthly * months as f64;
                out.push_str("方式：等额本息\n");
                out.push_str(&format!("每月月供：{:.2} 元\n", monthly));
                out.push_str(&format!("还款总额：{:.2} 元\n", total));
                out.push_str(&format!("利息总额：{:.2} 元\n", total - principal));
                out.push_str(&format!(
                    "利息占比：{:.1}%\n\n",
                    (total - principal) / total * 100.0
                ));
                out.push_str("前 6 期明细（本金 / 利息 / 剩余本金）：\n");
                let mut rest = principal;
                for month in 1..=6.min(months) {
                    let interest = rest * rate;
                    let capital = monthly - interest;
                    rest -= capital;
                    out.push_str(&format!(
                        "  第 {:>2} 期  {:>10.2}  {:>10.2}  {:>12.2}\n",
                        month, capital, interest, rest.max(0.0)
                    ));
                }
            }
            Method::EqualPrincipal => {
                let capital = principal / months as f64;
                let mut rest = principal;
                let mut total_interest = 0.0;
                let mut first = 0.0;
                let mut last = 0.0;
                for month in 1..=months {
                    let interest = rest * rate;
                    total_interest += interest;
                    let payment = capital + interest;
                    if month == 1 {
                        first = payment;
                    }
                    last = payment;
                    rest -= capital;
                }
                out.push_str("方式：等额本金\n");
                out.push_str(&format!("每月本金：{:.2} 元\n", capital));
                out.push_str(&format!("首月月供：{:.2} 元\n", first));
                out.push_str(&format!("末月月供：{:.2} 元\n", last));
                out.push_str(&format!(
                    "还款总额：{:.2} 元\n",
                    principal + total_interest
                ));
                out.push_str(&format!("利息总额：{:.2} 元\n", total_interest));
                out.push_str(&format!(
                    "比等额本息少付：约 {:.2} 元\n\n",
                    equal_payment_interest(principal, rate, months) - total_interest
                ));
                out.push_str("前 6 期明细（本金 / 利息 / 剩余本金）：\n");
                let mut rest = principal;
                for month in 1..=6.min(months) {
                    let interest = rest * rate;
                    rest -= capital;
                    out.push_str(&format!(
                        "  第 {:>2} 期  {:>10.2}  {:>10.2}  {:>12.2}\n",
                        month, capital, interest, rest.max(0.0)
                    ));
                }
            }
        }

        self.result = out;
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(8.0);

        ui.horizontal(|ui| {
            ui.label(RichText::new("贷款金额（万元）").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.principal)
                    .desired_width(90.0)
                    .hint_text("120"),
            );
            ui.add_space(10.0);
            ui.label(RichText::new("年利率（%）").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.rate)
                    .desired_width(70.0)
                    .hint_text("3.85"),
            );
            ui.add_space(10.0);
            ui.label(RichText::new("年限（年）").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.years)
                    .desired_width(60.0)
                    .hint_text("30"),
            );
        });

        ui.add_space(6.0);
        let mut method = self.method();
        ui.horizontal(|ui| {
            ui.selectable_value(&mut method, Method::EqualPayment, "等额本息");
            ui.selectable_value(&mut method, Method::EqualPrincipal, "等额本金");
            self.method = Some(method);
            if ui.button("计算").clicked() {
                self.compute();
            }
        });

        if let Some(err) = &self.error {
            ui.add_space(4.0);
            widgets::status(ui, false, err);
        }
        if !self.result.is_empty() {
            ui.add_space(8.0);
            widgets::output(ui, &self.result.clone(), 16);
        }
    }
}

fn equal_payment_interest(principal: f64, rate: f64, months: u32) -> f64 {
    if rate == 0.0 {
        return 0.0;
    }
    let factor = (1.0 + rate).powi(months as i32);
    let monthly = principal * rate * factor / (factor - 1.0);
    monthly * months as f64 - principal
}
