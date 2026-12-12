use crate::platform;
use crate::ui::widgets;
use egui::{Align2, Color32, FontId, Ui};
use std::time::{Duration, Instant};

#[derive(Clone, Copy, PartialEq)]
enum Awake {
    Off,
    Always,
    Timed(Instant),
}

pub struct LockTool {
    locked: bool,
    fullscreen: bool,
    tip: String,
    awake: Awake,
    msg: String,
}

impl Default for LockTool {
    fn default() -> Self {
        Self {
            locked: false,
            fullscreen: true,
            tip: "点击任意位置退出".to_owned(),
            awake: Awake::Off,
            msg: String::new(),
        }
    }
}

impl LockTool {
    fn awake_on(&self) -> bool {
        match self.awake {
            Awake::Off => false,
            Awake::Always => true,
            Awake::Timed(t) => Instant::now() < t,
        }
    }

    fn set_awake(&mut self, mode: Awake) {
        self.awake = mode;
        let on = self.awake_on();
        platform::keep_awake(on);
        self.msg = match self.awake {
            Awake::Off => "已恢复系统默认的休眠/熄屏策略".to_owned(),
            Awake::Always => "屏幕会一直亮着，离开本页后仍生效，记得回来关掉".to_owned(),
            Awake::Timed(_) => "定时防黑屏已开启".to_owned(),
        };
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        // 定时到期自动收回
        if let Awake::Timed(t) = self.awake {
            if Instant::now() >= t {
                self.set_awake(Awake::Off);
                self.msg = "定时结束，已恢复默认熄屏策略".to_owned();
            }
        }

        widgets::hint(
            ui,
            "挂机展示、演示、远程看屏时用：一块全屏黑幕遮住桌面，同时按住让系统别休眠",
        );
        ui.add_space(8.0);

        ui.horizontal(|ui| {
            if ui.button("立即锁屏").clicked() {
                self.locked = true;
                if self.fullscreen {
                    ui.ctx()
                        .send_viewport_cmd(egui::ViewportCommand::Fullscreen(true));
                }
                platform::keep_awake(true);
                self.msg = "已进入锁屏；点一下画面就能出来".to_owned();
            }
            ui.checkbox(&mut self.fullscreen, "锁屏时全屏");
        });

        ui.add_space(6.0);
        ui.horizontal(|ui| {
            ui.label("屏上提示：");
            ui.add(
                egui::TextEdit::singleline(&mut self.tip)
                    .desired_width(280.0)
                    .hint_text("留空则只显示时间"),
            );
        });

        ui.add_space(10.0);
        widgets::section(ui, "防黑屏 / 防休眠");
        ui.horizontal_wrapped(|ui| {
            if ui.button("一直保持").clicked() {
                self.set_awake(Awake::Always);
            }
            if ui.button("30 分钟").clicked() {
                self.set_awake(Awake::Timed(Instant::now() + Duration::from_secs(30 * 60)));
            }
            if ui.button("1 小时").clicked() {
                self.set_awake(Awake::Timed(Instant::now() + Duration::from_secs(60 * 60)));
            }
            if ui.button("关闭").clicked() {
                self.set_awake(Awake::Off);
            }
        });
        ui.add_space(4.0);
        let (on, desc) = match self.awake {
            Awake::Off => (false, "当前：系统默认".to_owned()),
            Awake::Always => (true, "当前：一直保持".to_owned()),
            Awake::Timed(t) => {
                let left = t.saturating_duration_since(Instant::now()).as_secs();
                (
                    true,
                    format!("当前：还剩 {} 分 {} 秒", left / 60, left % 60),
                )
            }
        };
        widgets::status(ui, on, &desc);
        if on {
            ui.ctx().request_repaint_after(Duration::from_secs(1));
        }
        ui.add_space(6.0);
        if !self.msg.is_empty() {
            widgets::hint(ui, &self.msg);
        }

        if self.locked {
            self.overlay(ui);
        }
    }

    fn overlay(&mut self, ui: &mut Ui) {
        let ctx = ui.ctx().clone();
        let screen = ctx.screen_rect();
        let now = chrono::Local::now();
        let time = now.format("%H:%M:%S").to_string();
        let date = now.format("%Y-%m-%d  %A").to_string();
        let tip = self.tip.clone();

        let mut unlock = false;
        egui::Area::new(egui::Id::new("lock-overlay"))
            .fixed_pos(screen.min)
            .order(egui::Order::Foreground)
            .interactable(true)
            .show(&ctx, |ui| {
                let (rect, resp) = ui.allocate_exact_size(screen.size(), egui::Sense::click());
                ui.painter()
                    .rect_filled(rect, 0.0, Color32::from_rgb(9, 11, 16));
                let center = rect.center();
                ui.painter().text(
                    center - egui::vec2(0.0, 40.0),
                    Align2::CENTER_CENTER,
                    &time,
                    FontId::proportional(96.0),
                    Color32::from_rgb(235, 238, 245),
                );
                ui.painter().text(
                    center + egui::vec2(0.0, 40.0),
                    Align2::CENTER_CENTER,
                    &date,
                    FontId::proportional(22.0),
                    Color32::from_rgb(150, 158, 172),
                );
                if !tip.is_empty() {
                    ui.painter().text(
                        rect.center_bottom() - egui::vec2(0.0, 48.0),
                        Align2::CENTER_CENTER,
                        &tip,
                        FontId::proportional(14.0),
                        Color32::from_rgb(110, 118, 132),
                    );
                }
                if resp.clicked() {
                    unlock = true;
                }
            });

        // 时钟每秒刷新
        ctx.request_repaint_after(Duration::from_millis(500));

        if unlock {
            self.locked = false;
            if self.fullscreen {
                ctx.send_viewport_cmd(egui::ViewportCommand::Fullscreen(false));
            }
            if self.awake == Awake::Off {
                platform::keep_awake(false);
            } else {
                platform::keep_awake(true);
            }
            self.msg = "已退出锁屏".to_owned();
        }
    }
}