//! 把主窗口临时撑成整屏无边框置顶（取色器 / 模拟锁屏共用）。
//!
//! 逻辑与截图遮罩一致：先把窗口挪到屏幕外摆好尺寸，再搬回来，避免用户看到
//! "首页被拉大成全屏"的过渡帧。

use egui::Context;

pub struct Cover {
    pub on: bool,
    covered: bool,
    tries: u32,
    prev: Option<egui::Vec2>,
}

impl Default for Cover {
    fn default() -> Self {
        Self {
            on: false,
            covered: false,
            tries: 0,
            prev: None,
        }
    }
}

impl Cover {
    pub fn open(&mut self, ctx: &Context) {
        self.on = true;
        self.covered = false;
        self.tries = 0;
        if self.prev.is_none() {
            self.prev = Some(ctx.screen_rect().size());
        }
        crate::platform::park_own_window();
    }

    /// 每帧调用：窗口尺寸不对就再发一次命令
    pub fn frame(&mut self, ctx: &Context) {
        if !self.on {
            return;
        }
        let ppp = ctx.pixels_per_point().max(0.5);
        let (vx, vy, vw, vh) = crate::platform::virtual_rect();
        let want = egui::vec2(vw as f32 / ppp - 1.0, vh as f32 / ppp - 1.0);
        let off = (ctx.screen_rect().size() - want).length() > 3.0;
        if !self.covered || off {
            if self.tries < 8 {
                self.tries += 1;
                ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(false));
                ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(
                    egui::WindowLevel::AlwaysOnTop,
                ));
                ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(
                    vx as f32, vy as f32,
                )));
                ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(want));
            }
            ctx.request_repaint();
        } else {
            self.covered = true;
        }
        if let Some((x, _, _, _)) = crate::platform::own_window_rect() {
            if x <= -30000 && !off {
                crate::platform::own_window_fullscreen(vx, vy, vw, vh);
            }
        }
    }

    pub fn close(&mut self, ctx: &Context) {
        if !self.on {
            return;
        }
        self.on = false;
        self.covered = false;
        self.tries = 0;
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(egui::WindowLevel::Normal));
        let back = self.prev.unwrap_or(egui::vec2(1000.0, 720.0));
        ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(120.0, 90.0)));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(back));
        let ppp = ctx.pixels_per_point().max(0.5);
        crate::platform::own_window_normal(
            120,
            90,
            (back.x * ppp).round() as i32,
            (back.y * ppp).round() as i32,
        );
        self.prev = None;
    }
}