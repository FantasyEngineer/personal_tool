//! 文字雨（黑客帝国代码雨）：照原版做成独立的无边框置顶全屏窗口，
//! 黑底 + 0/1 字符往下掉，ESC 或双击任意处退出；开启期间按住系统不休眠。

use crate::platform;
use egui::{Color32, Context};

const CELL_W: f32 = 18.0;
const CELL_H: f32 = 22.0;
const TAIL: i32 = 12;

pub struct MatrixTool {
    active: bool,
    drops: Vec<i32>,
    cols: i32,
    rows: i32,
    last_step: Option<std::time::Instant>,
    msg: Option<String>,
}

impl Default for MatrixTool {
    fn default() -> Self {
        Self {
            active: false,
            drops: Vec::new(),
            cols: 0,
            rows: 0,
            last_step: None,
            msg: None,
        }
    }
}

impl MatrixTool {
    pub fn active(&self) -> bool {
        self.active
    }

    /// 从外面（热键）关掉文字雨
    pub fn stop(&mut self) {
        if !self.active {
            return;
        }
        self.active = false;
        self.drops.clear();
        platform::keep_awake(false);
        self.msg = Some("文字雨已关闭".to_owned());
    }

    pub fn start(&mut self, ctx: &Context) {
        if self.active {
            return;
        }
        self.active = true;
        self.drops.clear();
        self.cols = 0;
        self.rows = 0;
        self.last_step = Some(std::time::Instant::now());
        self.msg = Some("文字雨已开启（ESC / 双击退出）".to_owned());
        platform::keep_awake(true);
        ctx.request_repaint();
    }

    fn ensure_grid(&mut self, w: f32, h: f32) {
        let cols = ((w / CELL_W).floor() as i32 + 1).max(1);
        let rows = ((h / CELL_H).floor() as i32 + 1).max(1);
        if cols != self.cols || rows != self.rows || self.drops.len() as i32 != cols {
            self.cols = cols;
            self.rows = rows;
            self.drops = (0..cols).map(|_| rand_small(rows)).collect();
        }
    }

    fn step(&mut self) {
        use rand::Rng;
        let mut rng = rand::thread_rng();
        for i in 0..self.drops.len() {
            self.drops[i] += 1;
            if self.drops[i] * CELL_H as i32 > self.rows * CELL_H as i32
                && rng.gen_bool(0.025)
            {
                self.drops[i] = rng.gen_range(0..3);
            }
        }
    }

    pub fn ui(&mut self, ui: &mut egui::Ui, ctx: &Context) {
        ui.add_space(10.0);
        ui.label(
            egui::RichText::new(
                "点「开启文字雨」后整块屏幕变成代码雨，按 ESC 或双击任意位置退出；开启期间不让电脑休眠。",
            )
            .size(13.0),
        );
        ui.add_space(12.0);
        if crate::ui::theme::primary_button(
            ui,
            &crate::ui::theme::Pal::of(false),
            "开启文字雨",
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
        // 无边框窗口客户区比请求位置低 44pt，抵掉再留余量
        let size = egui::vec2(vw as f32 / ppp, vh as f32 / ppp + 104.0);
        let pos = egui::pos2(vx as f32 / ppp, vy as f32 / ppp - 44.0);
        self.ensure_grid(vw as f32 / ppp, vh as f32 / ppp);

        let mut close_now = false;
        let (cols, rows) = (self.cols, self.rows);
        let drops = self.drops.clone();

        ctx.show_viewport_immediate(
            egui::ViewportId::from_hash_of("matrix-rain"),
            egui::ViewportBuilder::default()
                .with_title("文字雨")
                .with_decorations(false)
                .with_resizable(false)
                .with_position(pos)
                .with_inner_size(size)
                .with_window_level(egui::WindowLevel::AlwaysOnTop)
                .with_taskbar(false),
            |vctx, _class| {
                egui::CentralPanel::default()
                    .frame(egui::Frame::none().fill(Color32::BLACK))
                    .show(vctx, |ui| {
                        let rect = ui.max_rect();
                        let painter = ui.painter();

                        painter.rect_filled(rect, 0.0, Color32::BLACK);
                        if cols <= 0 {
                            return;
                        }
                        // 尾巴上的字符按由新到旧递减亮度，做出拖尾
                        let font = egui::FontId::monospace(15.0);
                        let mut tail: Vec<std::sync::Arc<egui::Galley>> = (0..TAIL)
                            .map(|k| {
                                let a = (235.0 * (1.0 - k as f32 / TAIL as f32)).max(14.0);
                                painter.layout_no_wrap(
                                    "0".to_owned(),
                                    font.clone(),
                                    Color32::from_rgba_unmultiplied(180, 255, 180, a as u8),
                                )
                            })
                            .collect();
                        let head = painter.layout_no_wrap(
                            "1".to_owned(),
                            font.clone(),
                            Color32::from_rgb(210, 255, 210),
                        );
                        tail.push(head.clone());
                        for i in 0..cols {
                            let y0 = drops.get(i as usize).copied().unwrap_or(0);
                            let x = rect.left() + i as f32 * CELL_W + 3.0;
                            for k in 0..=TAIL {
                                let gy = y0 - (TAIL - k);
                                if gy < 0 {
                                    continue;
                                }
                                let py = rect.top() + gy as f32 * CELL_H;
                                if py > rect.bottom() {
                                    continue;
                                }
                                let g = tail[k as usize].clone();
                                painter.galley(egui::pos2(x, py), g, Color32::WHITE);
                            }
                        }
                        let _ = rows;
                    });
                vctx.request_repaint_after(std::time::Duration::from_millis(50));
                // 原版：左键双击或 ESC 退出
                if vctx.input(|i| i.pointer.button_double_clicked(egui::PointerButton::Primary)) {
                    close_now = true;
                }
                if vctx.input(|i| i.key_pressed(egui::Key::Escape)) {
                    close_now = true;
                }
                vctx.input(|i| !i.viewport().close_requested()) && !close_now
            },
        );

        if close_now {
            self.active = false;
            self.drops.clear();
            platform::keep_awake(false);
            self.msg = Some("文字雨已关闭".to_owned());
            return;
        }

        // 50ms 一步，跟原版节奏一致
        let due = self
            .last_step
            .map(|t| t.elapsed() >= std::time::Duration::from_millis(50))
            .unwrap_or(true);
        if due {
            self.step();
            self.last_step = Some(std::time::Instant::now());
        }
        ctx.request_repaint();
    }
}

fn rand_small(rows: i32) -> i32 {
    use rand::Rng;
    rand::thread_rng().gen_range(0..rows.max(1))
}