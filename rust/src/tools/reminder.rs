//! 提醒事项：到点弹提示 + 提示音，存本机 JSON，支持每天 / 工作日 / 每周 / 每月 / 每 N 天 / 仅一次。

use crate::config;
use crate::ui::widgets;
use chrono::{Datelike, Local, NaiveDateTime, Timelike};
use egui::Ui;
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Clone, Copy, PartialEq, Eq, Debug)]
pub enum Kind {
    Once,
    Daily,
    Workday,
    EveryNDays,
    Weekly,
    Monthly,
}

impl Default for Kind {
    fn default() -> Self {
        Kind::Daily
    }
}

impl Kind {
    const ALL: [Kind; 6] = [
        Kind::Once,
        Kind::Daily,
        Kind::Workday,
        Kind::EveryNDays,
        Kind::Weekly,
        Kind::Monthly,
    ];

    fn label(self) -> &'static str {
        match self {
            Kind::Once => "仅一次",
            Kind::Daily => "每天",
            Kind::Workday => "工作日",
            Kind::EveryNDays => "每 N 天",
            Kind::Weekly => "每周",
            Kind::Monthly => "每月",
        }
    }
}

#[derive(Serialize, Deserialize, Clone)]
pub struct Reminder {
    #[serde(default)]
    pub id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default = "default_time")]
    pub time: String,
    #[serde(default)]
    pub kind: Kind,
    #[serde(default = "default_one")]
    pub n: u32,
    #[serde(default = "default_one")]
    pub weekday: u32,
    #[serde(default = "default_one")]
    pub day: u32,
    #[serde(default = "default_true")]
    pub enabled: bool,
    /// 上次触发的时刻槽位 "YYYY-MM-DD HH:MM"，用来防重复
    #[serde(default)]
    pub last: String,
    #[serde(default)]
    pub created: String,
}

fn default_time() -> String {
    "09:00".to_owned()
}
fn default_one() -> u32 {
    1
}
fn default_true() -> bool {
    true
}

impl Reminder {
    fn new(title: String, time: String, kind: Kind) -> Self {
        Self {
            id: format!("{}", Local::now().timestamp_millis()),
            title,
            time,
            kind,
            n: 2,
            weekday: Local::now().weekday().num_days_from_monday() + 1,
            day: Local::now().day(),
            enabled: true,
            last: String::new(),
            created: Local::now().format("%Y-%m-%d %H:%M").to_string(),
        }
    }

    fn hm(&self) -> (u32, u32) {
        let mut it = self.time.split(':');
        let hh = it.next().and_then(|s| s.trim().parse().ok()).unwrap_or(0u32);
        let mm = it.next().and_then(|s| s.trim().parse().ok()).unwrap_or(0u32);
        (hh.min(23), mm.min(59))
    }

    fn describe(&self) -> String {
        match self.kind {
            Kind::Once => format!("{} 一次性", self.time),
            Kind::Daily => format!("每天 {}", self.time),
            Kind::Workday => format!("工作日 {}", self.time),
            Kind::EveryNDays => format!("每 {} 天 {}", self.n.max(1), self.time),
            Kind::Weekly => {
                const W: [&str; 7] = ["一", "二", "三", "四", "五", "六", "日"];
                let w = W[(self.weekday.clamp(1, 7) - 1) as usize];
                format!("每周{w} {}", self.time)
            }
            Kind::Monthly => format!("每月 {} 号 {}", self.day.clamp(1, 31), self.time),
        }
    }

    /// 当前这一分钟是否该响
    fn due(&self, now: &NaiveDateTime) -> bool {
        if !self.enabled {
            return false;
        }
        let (hh, mm) = self.hm();
        if now.hour() != hh || now.minute() != mm {
            return false;
        }
        let slot = now.format("%Y-%m-%d %H:%M").to_string();
        if self.last == slot {
            return false;
        }
        let ok = match self.kind {
            Kind::Once => true,
            Kind::Daily => true,
            Kind::Workday => now.weekday().num_days_from_monday() < 5,
            Kind::EveryNDays => {
                let n = self.n.max(1) as i64;
                if self.last.is_empty() {
                    true
                } else {
                    let prev = NaiveDateTime::parse_from_str(
                        &format!("{}:00", self.last),
                        "%Y-%m-%d %H:%M:%S",
                    )
                    .ok();
                    match prev {
                        Some(p) => (now.date() - p.date()).num_days() >= n,
                        None => true,
                    }
                }
            }
            Kind::Weekly => now.weekday().num_days_from_monday() + 1 == self.weekday.clamp(1, 7),
            Kind::Monthly => now.day() == self.day.clamp(1, 31),
        };
        ok
    }
}

pub struct ReminderTool {
    items: Vec<Reminder>,
    title: String,
    time: String,
    kind: Kind,
    n: u32,
    weekday: u32,
    day: u32,
    sound: bool,
    msg: String,
    ok: bool,
    last_minute: String,
    snooze: Option<(String, NaiveDateTime)>,
}

impl Default for ReminderTool {
    fn default() -> Self {
        let mut me = Self {
            items: Vec::new(),
            title: String::new(),
            time: "09:00".to_owned(),
            kind: Kind::Daily,
            n: 2,
            weekday: 1,
            day: 1,
            sound: true,
            msg: String::new(),
            ok: true,
            last_minute: String::new(),
            snooze: None,
        };
        me.load();
        me
    }
}

fn store() -> Option<std::path::PathBuf> {
    config::dir().map(|d| d.join("reminders.json"))
}

impl ReminderTool {
    fn load(&mut self) {
        let Some(path) = store() else { return };
        let Ok(text) = std::fs::read_to_string(path) else { return };
        self.items = serde_json::from_str(&text).unwrap_or_default();
        self.msg = format!("载入 {} 条提醒", self.items.len());
    }

    fn save(&mut self) {
        let Some(path) = store() else { return };
        if let Some(parent) = path.parent() {
            let _ = std::fs::create_dir_all(parent);
        }
        match serde_json::to_string_pretty(&self.items) {
            Ok(text) => {
                let _ = std::fs::write(path, text);
                self.ok = true;
            }
            Err(e) => {
                self.msg = format!("保存失败：{e}");
                self.ok = false;
            }
        }
    }

    fn add(&mut self) {
        let title = self.title.trim().to_owned();
        if title.is_empty() {
            self.msg = "先写个标题，比如「上班打卡」".to_owned();
            self.ok = false;
            return;
        }
        let mut r = Reminder::new(title, self.time.clone(), self.kind);
        r.n = self.n.max(1);
        r.weekday = self.weekday.clamp(1, 7);
        r.day = self.day.clamp(1, 31);
        self.items.insert(0, r);
        self.title.clear();
        self.save();
        self.msg = format!("已添加，共 {} 条", self.items.len());
    }

    /// 每帧调用：到点就返回提示文本
    pub fn poll(&mut self, ctx: &egui::Context) -> Option<String> {
        let now = Local::now();
        let minute = now.format("%Y-%m-%d %H:%M").to_string();
        if minute != self.last_minute {
            self.last_minute = minute.clone();
            // 到点的提醒
            let mut fired: Vec<(usize, String)> = Vec::new();
            for (i, r) in self.items.iter().enumerate() {
                if r.due(&now.naive_local()) {
                    fired.push((i, r.title.clone()));
                }
            }
            if let Some((i, title)) = fired.into_iter().next() {
                self.items[i].last = minute.clone();
                if self.items[i].kind == Kind::Once {
                    self.items[i].enabled = false;
                }
                self.save();
                if self.sound {
                    crate::platform::beep();
                }
                return Some(title);
            }
            // 稍后提醒
            if let Some((title, at)) = self.snooze.clone() {
                if now.naive_local() >= at {
                    self.snooze = None;
                    if self.sound {
                        crate::platform::beep();
                    }
                    return Some(title);
                }
            }
            // 每 20 秒醒一次足够
            ctx.request_repaint_after(std::time::Duration::from_secs(20));
        }
        None
    }

    pub fn snooze(&mut self, minutes: i64) {
        let at = Local::now().naive_local() + chrono::Duration::minutes(minutes);
        let title = self
            .items
            .iter()
            .find(|r| r.enabled)
            .map(|r| r.title.clone())
            .unwrap_or_else(|| "提醒".to_owned());
        self.snooze = Some((title, at));
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.title)
                    .hint_text("提醒内容，如「打卡」")
                    .desired_width(220.0),
            );
            ui.add(
                egui::TextEdit::singleline(&mut self.time)
                    .hint_text("HH:MM")
                    .desired_width(64.0),
            );
            egui::ComboBox::from_id_salt("reminder-kind")
                .selected_text(self.kind.label())
                .show_ui(ui, |ui| {
                    for k in Kind::ALL {
                        ui.selectable_value(&mut self.kind, k, k.label());
                    }
                });
            match self.kind {
                Kind::EveryNDays => {
                    ui.add(egui::DragValue::new(&mut self.n).range(2..=365).suffix(" 天"));
                }
                Kind::Weekly => {
                    egui::ComboBox::from_id_salt("reminder-weekday")
                        .selected_text(format!("周{}", "一二三四五六日".chars().nth((self.weekday.clamp(1, 7) - 1) as usize).unwrap_or('一')))
                        .show_ui(ui, |ui| {
                            for w in 1..=7u32 {
                                let name = format!("周{}", "一二三四五六日".chars().nth((w - 1) as usize).unwrap());
                                ui.selectable_value(&mut self.weekday, w, name);
                            }
                        });
                }
                Kind::Monthly => {
                    ui.add(egui::DragValue::new(&mut self.day).range(1..=31).suffix(" 号"));
                }
                _ => {}
            }
            if ui.button("添加").clicked() {
                self.add();
            }
            ui.checkbox(&mut self.sound, "提示音");
        });

        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);
        ui.add_space(8.0);

        if self.items.is_empty() {
            widgets::hint(ui, "还没有提醒。选好时间点「添加」就会保存到本机。");
            return;
        }

        widgets::section(ui, &format!("共 {} 条", self.items.len()));
        let mut changed = false;
        let mut remove: Option<usize> = None;
        egui::ScrollArea::vertical()
            .id_salt("reminder-list")
            .auto_shrink([false, false])
            .show(ui, |ui| {
                for (i, r) in self.items.iter_mut().enumerate() {
                    ui.horizontal(|ui| {
                        if ui.checkbox(&mut r.enabled, "").changed() {
                            changed = true;
                        }
                        ui.add_sized(
                            [220.0, 18.0],
                            egui::Label::new(egui::RichText::new(&r.title).size(13.0).strong()),
                        );
                        widgets::hint(ui, &r.describe());
                        if !r.last.is_empty() {
                            widgets::hint(ui, &format!("上次 {}", r.last));
                        }
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                if ui.small_button("删除").clicked() {
                                    remove = Some(i);
                                }
                                if ui.small_button("改时间").on_hover_text("以当前输入框的时间替换").clicked() {
                                    r.time = self.time.clone();
                                    changed = true;
                                }
                            },
                        );
                    });
                }
            });
        if let Some(i) = remove {
            self.items.remove(i);
            changed = true;
        }
        if changed {
            self.save();
        }

        ui.add_space(6.0);
        if ui.button("清空全部").clicked() {
            self.items.clear();
            self.save();
        }
    }
}
