use crate::ui::widgets;
use chrono::{DateTime, Datelike, Local, TimeZone, Utc};
use chrono_tz::Tz;
use egui::Ui;

const ZONES: &[(&str, Tz)] = &[
    ("UTC", Tz::UTC),
    ("上海", Tz::Asia__Shanghai),
    ("东京", Tz::Asia__Tokyo),
    ("新加坡", Tz::Asia__Singapore),
    ("伦敦", Tz::Europe__London),
    ("巴黎", Tz::Europe__Paris),
    ("纽约", Tz::America__New_York),
    ("洛杉矶", Tz::America__Los_Angeles),
    ("悉尼", Tz::Australia__Sydney),
];

#[derive(Default)]
pub struct DatetimeTool {
    ts_input: String,
    ts_output: String,
    ts_error: Option<String>,

    date_input: String,
    date_output: String,
    date_error: Option<String>,
}

impl DatetimeTool {
    fn convert_ts(&mut self) {
        self.ts_error = None;
        self.ts_output.clear();
        let raw = self.ts_input.trim().replace('_', "");
        let value: i64 = match raw.parse() {
            Ok(v) => v,
            Err(_) => {
                self.ts_error = Some("请输入整数时间戳".to_owned());
                return;
            }
        };

        // 按位数判断单位：10 位秒、13 位毫秒、16 位微秒、19 位纳秒
        let digits = raw.trim_start_matches('-').len();
        let (secs, nanos) = match digits {
            0..=11 => (value, 0),
            12..=14 => (value / 1_000, (value % 1_000 * 1_000_000) as u32),
            15..=17 => (value / 1_000_000, (value % 1_000_000 * 1_000) as u32),
            _ => (value / 1_000_000_000, (value % 1_000_000_000) as u32),
        };

        let Some(dt) = DateTime::from_timestamp(secs, nanos) else {
            self.ts_error = Some("超出可表示范围".to_owned());
            return;
        };

        let unit = match digits {
            0..=11 => "秒",
            12..=14 => "毫秒",
            15..=17 => "微秒",
            _ => "纳秒",
        };

        let mut out = String::new();
        out.push_str(&format!("识别为：{unit}（{digits} 位）\n"));
        out.push_str(&format!(
            "本地：{}\n",
            dt.with_timezone(&Local).format("%Y-%m-%d %H:%M:%S%.3f %:z")
        ));
        out.push_str(&format!("RFC3339：{}\n\n", dt.to_rfc3339_opts(chrono::SecondsFormat::Millis, true)));
        for (name, zone) in ZONES {
            let local = dt.with_timezone(zone);
            out.push_str(&format!(
                "{:<6} {} {}\n",
                name,
                local.format("%Y-%m-%d %H:%M:%S"),
                local.format("%:z")
            ));
        }
        self.ts_output = out;
    }

    fn parse_date(&mut self) {
        self.date_error = None;
        self.date_output.clear();
        let text = self.date_input.trim().to_owned();
        if text.is_empty() {
            return;
        }

        let parsed: Option<DateTime<Local>> = if let Ok(dt) = DateTime::parse_from_rfc3339(&text) {
            Some(dt.with_timezone(&Local))
        } else {
            let formats = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
                "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d",
                "%Y%m%d",
            ];
            formats
                .iter()
                .find_map(|f| chrono::NaiveDateTime::parse_from_str(&text, f).ok())
                .map(|naive| Local.from_local_datetime(&naive).single())
                .flatten()
                .or_else(|| {
                    chrono::NaiveDate::parse_from_str(&text, "%Y-%m-%d")
                        .ok()
                        .and_then(|d| d.and_hms_opt(0, 0, 0))
                        .and_then(|naive| Local.from_local_datetime(&naive).single())
                })
        };

        match parsed {
            Some(dt) => {
                let utc = dt.with_timezone(&Utc);
                let mut out = String::new();
                out.push_str(&format!("秒：{}\n", dt.timestamp()));
                out.push_str(&format!("毫秒：{}\n", dt.timestamp_millis()));
                out.push_str(&format!("微秒：{}\n", dt.timestamp_micros()));
                out.push_str(&format!("UTC：{}\n", utc.format("%Y-%m-%d %H:%M:%S")));
                out.push_str(&format!("星期：{}\n", weekday_cn(&dt)));
                out.push_str(&format!("年内第 {} 天\n", dt.ordinal()));
                out.push_str(&format!("ISO 周：{}", dt.format("%G-W%V")));
                self.date_output = out;
            }
            None => self.date_error = Some("识别不了这个日期格式".to_owned()),
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        widgets::section(ui, "时间戳 → 日期");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.ts_input)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(220.0)
                    .hint_text("1735689600 或 1735689600000"),
            );
            if ui.button("转换").clicked() {
                self.convert_ts();
            }
            if ui.button("当前时间").clicked() {
                self.ts_input = Local::now().timestamp().to_string();
                self.convert_ts();
            }
        });
        if let Some(err) = &self.ts_error {
            widgets::status(ui, false, err);
        }
        if !self.ts_output.is_empty() {
            ui.add_space(4.0);
            widgets::output(ui, &self.ts_output.clone(), 12);
        }

        ui.add_space(12.0);
        widgets::section(ui, "日期 → 时间戳");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.date_input)
                    .desired_width(260.0)
                    .hint_text("2026-12-12 18:30:00"),
            );
            if ui.button("计算").clicked() {
                self.parse_date();
            }
            if ui.button("填入当前").clicked() {
                self.date_input = Local::now().format("%Y-%m-%d %H:%M:%S").to_string();
                self.parse_date();
            }
        });
        if let Some(err) = &self.date_error {
            widgets::status(ui, false, err);
        }
        if !self.date_output.is_empty() {
            ui.add_space(4.0);
            widgets::output(ui, &self.date_output.clone(), 8);
        }
    }
}

fn weekday_cn(dt: &DateTime<Local>) -> &'static str {
    use chrono::Datelike;
    match dt.weekday().num_days_from_monday() {
        0 => "周一",
        1 => "周二",
        2 => "周三",
        3 => "周四",
        4 => "周五",
        5 => "周六",
        _ => "周日",
    }
}
