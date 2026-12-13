//! 模拟锁屏：单独开一个无边框置顶窗口铺满整屏，照系统锁屏的版式画日期、大号时间，
//! 点两下（或 ESC）解锁。期间按住系统不休眠，后台程序继续跑。

use crate::platform;
use chrono::Local;
use egui::{Color32, Context};

pub struct FakeLock {
    active: bool,
    clicks: u32,
    started: Option<std::time::Instant>,
    msg: Option<String>,
}

impl Default for FakeLock {
    fn default() -> Self {
        Self {
            active: false,
            clicks: 0,
            started: None,
            msg: None,
        }
    }
}

impl FakeLock {
    pub fn active(&self) -> bool {
        self.active
    }

    /// 从外面（热键）关掉模拟锁屏
    pub fn stop(&mut self) {
        if !self.active {
            return;
        }
        self.active = false;
        self.clicks = 0;
        self.msg = Some("已退出模拟锁屏".to_owned());
    }

    pub fn start(&mut self, ctx: &Context) {
        if self.active {
            return;
        }
        self.active = true;
        self.clicks = 0;
        self.started = Some(std::time::Instant::now());
        self.msg = Some("模拟锁屏已启动（点两下 / ESC 退出）".to_owned());
        platform::keep_awake(true);
        ctx.request_repaint();
    }

    pub fn ui(&mut self, ui: &mut egui::Ui, ctx: &Context) {
        ui.add_space(10.0);
        ui.label(
            egui::RichText::new(
                "把整块屏幕变成系统锁屏的样子：日期在上、大号时间居中，点两下退出；期间不让电脑休眠。",
            )
            .size(13.0),
        );
        ui.add_space(12.0);
        if crate::ui::theme::primary_button(
            ui,
            &crate::ui::theme::Pal::of(false),
            "开始模拟锁屏",
            130.0,
        )
        .clicked()
        {
            self.start(ctx);
        }
        if let Some(m) = &self.msg {
            ui.add_space(8.0);
            crate::ui::widgets::status(ui, true, m);
        }
    }

    pub fn tick(&mut self, ctx: &Context) {
        if !self.active {
            return;
        }
        let (vx, vy, vw, vh) = platform::virtual_rect();
        let ppp = ctx.pixels_per_point().max(0.5);
        // 无边框窗口的客户区实际比请求位置低 44pt，这里抵掉，再给底部留余量
        let size = egui::vec2(vw as f32 / ppp, vh as f32 / ppp + 104.0);
        let pos = egui::pos2(vx as f32 / ppp, vy as f32 / ppp - 44.0);

        let armed = self
            .started
            .map(|t| t.elapsed().as_millis() > 400)
            .unwrap_or(false);
        let mut close_now = false;
        let clicks = self.clicks;
        let mut hit = false;
        let mut esc_hit = false;

        ctx.show_viewport_immediate(
            egui::ViewportId::from_hash_of("fake-lock"),
            egui::ViewportBuilder::default()
                .with_title("锁屏")
                .with_decorations(false)
                .with_resizable(false)
                .with_position(pos)
                .with_inner_size(size)
                .with_window_level(egui::WindowLevel::AlwaysOnTop)
                .with_taskbar(false),
            |vctx, _class| {
                egui::CentralPanel::default()
                    .frame(egui::Frame::none().fill(Color32::from_rgb(10, 14, 26)))
                    .show(vctx, |ui| {
                        let rect = ui.max_rect();
                        let painter = ui.painter();
                        // 整块深色底（无边框窗口会往上溢出 44pt，纯色才不会露边）
                        painter.rect_filled(rect, 0.0, Color32::from_rgb(12, 16, 28));

                        let now = Local::now();
                        let weekday = match now.format("%A").to_string().as_str() {
                            "Monday" => "星期一",
                            "Tuesday" => "星期二",
                            "Wednesday" => "星期三",
                            "Thursday" => "星期四",
                            "Friday" => "星期五",
                            "Saturday" => "星期六",
                            _ => "星期日",
                        };
                        let date = format!("{} {}", now.format("%Y年%m月%d日"), weekday);
                        painter.text(
                            egui::pos2(rect.center().x, rect.top() + rect.height() * 0.27),
                            egui::Align2::CENTER_CENTER,
                            date,
                            egui::FontId::proportional(22.0),
                            Color32::from_rgb(226, 232, 240),
                        );
                        painter.text(
                            egui::pos2(rect.center().x, rect.top() + rect.height() * 0.40),
                            egui::Align2::CENTER_CENTER,
                            now.format("%H:%M").to_string(),
                            egui::FontId::proportional(150.0),
                            Color32::from_rgb(246, 249, 252),
                        );
                        painter.text(
                            egui::pos2(rect.center().x, rect.top() + rect.height() * 0.63),
                            egui::Align2::CENTER_CENTER,
                            if clicks == 0 {
                                "点击任意位置解锁"
                            } else {
                                "再点一次解锁"
                            },
                            egui::FontId::proportional(16.0),
                            Color32::from_rgb(170, 182, 196),
                        );
                        painter.text(
                            egui::pos2(rect.center().x, rect.bottom() - 42.0),
                            egui::Align2::CENTER_CENTER,
                            "点两下（或按 ESC）退出模拟锁屏 · 期间保持唤醒",
                            egui::FontId::proportional(12.5),
                            Color32::from_rgb(140, 152, 166),
                        );
                    });
                vctx.request_repaint_after(std::time::Duration::from_millis(300));
                hit = vctx.input(|i| i.pointer.any_pressed());
                esc_hit = vctx.input(|i| i.key_pressed(egui::Key::Escape));
                vctx.input(|i| !i.viewport().close_requested()) && !close_now
            },
        );

        let pressed = armed && hit;
        let esc = esc_hit;
        if esc {
            close_now = true;
        } else if pressed {
            self.clicks += 1;
            if self.clicks >= 2 {
                close_now = true;
            }
        }
        if close_now {
            self.active = false;
            self.clicks = 0;
            platform::keep_awake(false);
            self.msg = Some("已退出模拟锁屏".to_owned());
            return;
        }
        ctx.request_repaint();
    }
}