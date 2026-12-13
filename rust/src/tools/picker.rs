//! 取色器：先把主窗口藏起来抓一张全屏，再用一个无边框置顶窗口铺满屏幕做放大镜取色。
//! 左键或 ESC 退出，C 复制颜色，X 切换 HEX / RGB。

use crate::platform::{self, Shot};
use egui::{Color32, Context};
use std::sync::mpsc::{channel, Receiver};

pub struct PickerTool {
    active: bool,
    shot: Option<Shot>,
    tex: Option<egui::TextureHandle>,
    rx: Option<Receiver<Result<Shot, String>>>,
    fmt: usize, // 0 = HEX, 1 = RGB
    ready_at: Option<std::time::Instant>,
    msg: Option<String>,
}

impl Default for PickerTool {
    fn default() -> Self {
        Self {
            active: false,
            shot: None,
            tex: None,
            rx: None,
            fmt: 0,
            ready_at: None,
            msg: None,
        }
    }
}

impl PickerTool {
    pub fn active(&self) -> bool {
        self.active
    }

    pub fn start(&mut self, ctx: &Context) {
        if self.active {
            return;
        }
        self.active = true;
        self.shot = None;
        self.tex = None;
        self.ready_at = None;
        self.msg = None;
        // 主窗口先藏起来，别把自己也抓进取色图里（先关掉隐藏动画，否则会抓到半透明的自己）
        platform::disable_window_animation();
        platform::park_own_window();
        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx = ctx.clone();
        std::thread::spawn(move || {
            std::thread::sleep(std::time::Duration::from_millis(500));
            let _ = tx.send(platform::capture_full());
            ctx.request_repaint();
        });
    }

    pub fn ui(&mut self, ui: &mut egui::Ui, ctx: &Context) {
        ui.add_space(10.0);
        ui.label(
            egui::RichText::new(
                "点「开始取色」后主窗口会让开，屏幕上出现全屏放大镜：左键取色并复制，C 复制，X 切换 HEX / RGB，ESC 退出。",
            )
            .size(13.0),
        );
        ui.add_space(12.0);
        if crate::ui::theme::primary_button(
            ui,
            &crate::ui::theme::Pal::of(false),
            "开始取色",
            110.0,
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
        if let Some(rx) = &self.rx {
            match rx.try_recv() {
                Ok(Ok(s)) => {
                    self.shot = Some(s);
                    self.tex = None;
                    self.rx = None;
                    self.ready_at = Some(std::time::Instant::now());
                }
                Ok(Err(e)) => {
                    self.rx = None;
                    self.msg = Some(format!("抓屏失败：{e}"));
                    self.finish();
                    return;
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => {
                    ctx.request_repaint_after(std::time::Duration::from_millis(80));
                    return;
                }
                Err(_) => {
                    self.rx = None;
                    self.msg = Some("抓屏失败".to_owned());
                    self.finish();
                    return;
                }
            }
        }
        if self.shot.is_none() {
            return;
        }
        if self.tex.is_none() {
            let img = self.shot.as_ref().unwrap().color_image();
            self.tex = Some(ctx.load_texture("picker-shot", img, Default::default()));
        }
        let armed = self
            .ready_at
            .map(|t| t.elapsed().as_millis() > 300)
            .unwrap_or(false);

        let (vx, vy, vw, vh) = platform::virtual_rect();
        let ppp = ctx.pixels_per_point().max(0.5);
        // 高度多给 60：无边框窗口的客户区会比请求值矮一截，多出来的部分在屏幕外
        let size = egui::vec2(vw as f32 / ppp, vh as f32 / ppp + 104.0);
        let pos = egui::pos2(vx as f32 / ppp, vy as f32 / ppp - 44.0);

        let mut close_now = false;
        let mut copied: Option<String> = None;
        let shot = self.shot.as_ref().unwrap();
        let tex = self.tex.as_ref().unwrap();
        let mut fmt = self.fmt;
        ctx.show_viewport_immediate(
            egui::ViewportId::from_hash_of("picker-overlay"),
            egui::ViewportBuilder::default()
                .with_title("取色器")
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
                        // 无边框窗口的客户区比屏幕高出 44pt，图像按真实屏幕尺寸下移对齐
                        let img = egui::Rect::from_min_size(
                            egui::pos2(rect.left(), rect.top() + 44.0),
                            egui::vec2(shot.w as f32 / ppp, shot.h as f32 / ppp),
                        );
                        let painter = ui.painter();
                        painter.image(
                            tex.id(),
                            img,
                            egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                            Color32::WHITE,
                        );
                        draw(
                            &mut fmt,
                            armed,
                            &mut close_now,
                            &mut copied,
                            vctx,
                            ui,
                            rect,
                            img,
                            shot,
                        );
                    });
                vctx.input(|i| !i.viewport().close_requested()) && !close_now
            },
        );
        self.fmt = fmt;

        if let Some(text) = copied {
            platform::set_clipboard_text(&text);
            self.msg = Some(format!("已复制 {text}"));
            self.finish();
            return;
        }
        if close_now {
            self.finish();
            return;
        }
        ctx.request_repaint();
    }

    fn finish(&mut self) {
        if !self.active {
            return;
        }
        self.active = false;
        self.shot = None;
        self.tex = None;
        self.rx = None;
        platform::unpark_own_window();
    }

    fn text_of(fmt: usize, c: Color32) -> String {
        if fmt == 0 {
            format!("#{:02X}{:02X}{:02X}", c.r(), c.g(), c.b())
        } else {
            format!("rgb({}, {}, {})", c.r(), c.g(), c.b())
        }
    }
}

#[allow(clippy::too_many_arguments)]
fn draw(
    fmt: &mut usize,
    armed: bool,
    close_now: &mut bool,
    copied: &mut Option<String>,
    vctx: &Context,
    ui: &mut egui::Ui,
    rect: egui::Rect,
    img: egui::Rect,
    shot: &Shot,
) {
    let painter = ui.painter();
    let Some(p) = vctx.pointer_hover_pos().or_else(|| vctx.pointer_latest_pos()) else {
        return;
    };
    let p = if rect.contains(p) { p } else { rect.center() };
    let sx = shot.w as f32 / img.width();
    let sy = shot.h as f32 / img.height();
    let px = (((p.x - img.min.x) * sx).round() as i32).clamp(0, shot.w as i32 - 1);
    let py = (((p.y - img.min.y) * sy).round() as i32).clamp(0, shot.h as i32 - 1);
    let color = {
        let i = ((py as usize) * shot.w + px as usize) * 4;
        if i + 3 < shot.px.len() {
            Color32::from_rgb(shot.px[i], shot.px[i + 1], shot.px[i + 2])
        } else {
            Color32::BLACK
        }
    };

    // 十字准线
    let line = Color32::from_rgba_unmultiplied(255, 60, 60, 210);
    painter.line_segment(
        [egui::pos2(rect.left(), p.y), egui::pos2(rect.right(), p.y)],
        egui::Stroke::new(1.0, line),
    );
    painter.line_segment(
        [egui::pos2(p.x, rect.top()), egui::pos2(p.x, rect.bottom())],
        egui::Stroke::new(1.0, line),
    );

    // 放大镜：光标周围 21×21 像素放大 8 倍
    let zoom = 8.0f32;
    let span = 21i32;
    let half = span / 2;
    let box_w = span as f32 * zoom;
    let mut bx = p.x + 26.0;
    let mut by = p.y + 26.0;
    if bx + box_w + 20.0 > rect.right() {
        bx = p.x - 26.0 - box_w;
    }
    if by + box_w + 96.0 > rect.bottom() {
        by = rect.bottom() - box_w - 100.0;
    }
    let lens = egui::Rect::from_min_size(egui::pos2(bx, by), egui::vec2(box_w, box_w));
    painter.rect_filled(lens.expand(4.0), 4.0, Color32::from_rgb(24, 24, 24));
    for dy in 0..span {
        for dx in 0..span {
            let cx = (px - half + dx).clamp(0, shot.w as i32 - 1);
            let cy = (py - half + dy).clamp(0, shot.h as i32 - 1);
            let i = ((cy as usize) * shot.w + cx as usize) * 4;
            let c = if i + 3 < shot.px.len() {
                Color32::from_rgb(shot.px[i], shot.px[i + 1], shot.px[i + 2])
            } else {
                Color32::BLACK
            };
            painter.rect_filled(
                egui::Rect::from_min_size(
                    egui::pos2(bx + dx as f32 * zoom, by + dy as f32 * zoom),
                    egui::vec2(zoom, zoom),
                ),
                0.0,
                c,
            );
        }
    }
    painter.rect_stroke(
        egui::Rect::from_min_size(
            egui::pos2(bx + half as f32 * zoom, by + half as f32 * zoom),
            egui::vec2(zoom, zoom),
        ),
        0.0,
        egui::Stroke::new(1.5, Color32::WHITE),
    );
    painter.rect_stroke(lens, 4.0, egui::Stroke::new(1.0, Color32::from_gray(90)));

    // 色值面板
    let info = egui::Rect::from_min_size(
        egui::pos2(bx, by + box_w + 10.0),
        egui::vec2(box_w.max(170.0), 62.0),
    );
    painter.rect_filled(info, 4.0, Color32::from_rgb(24, 24, 24));
    painter.rect_filled(
        egui::Rect::from_min_size(info.min + egui::vec2(6.0, 7.0), egui::vec2(36.0, 36.0)),
        3.0,
        color,
    );
    let txt = format!(
        "{}\nR {}  G {}  B {}",
        PickerTool::text_of(*fmt, color),
        color.r(),
        color.g(),
        color.b()
    );
    painter.text(
        info.min + egui::vec2(50.0, 8.0),
        egui::Align2::LEFT_TOP,
        txt,
        egui::FontId::monospace(13.0),
        Color32::from_rgb(235, 235, 235),
    );

    // 底部提示
    let tip = "左键取色并复制 · C 复制 · X 切换 HEX / RGB · ESC 退出";
    let tip_pos = egui::pos2(rect.center().x, rect.bottom() - 26.0);
    let galley = painter.layout_no_wrap(
        tip.to_owned(),
        egui::FontId::proportional(13.0),
        Color32::from_rgb(238, 238, 238),
    );
    let bg = egui::Rect::from_center_size(
        tip_pos,
        egui::vec2(galley.size().x + 24.0, galley.size().y + 12.0),
    );
    painter.rect_filled(bg, 6.0, Color32::from_rgba_unmultiplied(20, 20, 20, 210));
    painter.galley(
        bg.center() - galley.size() / 2.0,
        galley,
        Color32::from_rgb(238, 238, 238),
    );

    // 交互（刚铺满那一下不算）
    let pressed = armed && vctx.input(|i| i.pointer.primary_clicked());
    let right = armed && vctx.input(|i| i.pointer.secondary_clicked());
    let esc = vctx.input(|i| i.key_pressed(egui::Key::Escape));
    if vctx.input(|i| i.key_pressed(egui::Key::X)) {
        *fmt = 1 - *fmt;
    }
    if pressed || (armed && vctx.input(|i| i.key_pressed(egui::Key::C))) {
        *copied = Some(PickerTool::text_of(*fmt, color));
        *close_now = true;
        return;
    }
    if right || esc {
        *close_now = true;
    }
}