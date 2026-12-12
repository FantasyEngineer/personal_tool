//! 截图贴图：全屏遮罩上直接框选，选完出工具条（复制 / 保存 / 贴图 / 识别文字 /
//! 矩形 / 箭头 / 画笔 / 撤销 / 取色），Esc 取消、Enter 复制。
//!
//! 流程和原 PyQt 版一致：先最小化主窗口 → 抓整块虚拟屏 → 铺满全屏的无边框置顶窗口
//! 上做选区 → 确认后自动复制到剪贴板。

use crate::platform::{self, Shot};
use crate::tools::pin;
use crate::ui::widgets;
use egui::{Color32, Pos2, Rect, Sense, Stroke, Ui};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

/// 后台抓屏结果（主窗口最小化时 egui 不重绘，所以只能靠静态槽 + 后台线程
/// 主动 restore 窗口来把结果交回 UI 线程）
fn pending() -> &'static Mutex<Option<Result<Shot, String>>> {
    static SLOT: OnceLock<Mutex<Option<Result<Shot, String>>>> = OnceLock::new();
    SLOT.get_or_init(|| Mutex::new(None))
}

fn ocr_slot() -> &'static Mutex<Option<String>> {
    static SLOT: OnceLock<Mutex<Option<String>>> = OnceLock::new();
    SLOT.get_or_init(|| Mutex::new(None))
}

const PALETTE: [Color32; 5] = [
    Color32::from_rgb(0xe5, 0x39, 0x35),
    Color32::from_rgb(0xff, 0xb3, 0x00),
    Color32::from_rgb(0x43, 0xa0, 0x47),
    Color32::from_rgb(0x1e, 0x88, 0xe5),
    Color32::WHITE,
];

#[derive(Clone, Copy, PartialEq)]
enum Tool {
    None,
    Rect,
    Arrow,
    Brush,
}

impl Tool {
    fn label(self) -> &'static str {
        match self {
            Tool::None => "框选",
            Tool::Rect => "矩形",
            Tool::Arrow => "箭头",
            Tool::Brush => "画笔",
        }
    }
}

struct Anno {
    tool: Tool,
    pts: Vec<Pos2>,
    color: Color32,
}

pub struct ShotTool {
    shot: Option<Shot>,
    tex: Option<egui::TextureHandle>,
    ver: u64,
    /// 选区（图像像素坐标）
    sel: Option<(i32, i32, i32, i32)>,
    drag_from: Option<Pos2>,
    tool: Tool,
    color: Color32,
    annos: Vec<Anno>,
    cur: Option<Anno>,

    last: Option<Shot>,
    last_tex: Option<egui::TextureHandle>,
    ocr_text: String,
    ocr_src: String,

    msg: String,
    msg_ok: bool,
    /// 抓完屏后是否要弹全屏遮罩
    expect_overlay: bool,
    /// 本次抓屏的目标：true=弹遮罩框选，false=只回主页预览（长截图）
    mode_overlay: bool,
    focus_sent: bool,
    prev_size: Option<egui::Vec2>,
    autostarted: bool,
    busy: bool,
    steps: usize,
    notches: i32,
}

impl Default for ShotTool {
    fn default() -> Self {
        Self {
            shot: None,
            tex: None,
            ver: 0,
            sel: None,
            drag_from: None,
            tool: Tool::None,
            color: PALETTE[0],
            annos: Vec::new(),
            cur: None,
            last: None,
            last_tex: None,
            ocr_text: String::new(),
            ocr_src: String::new(),
            msg: "点「开始截图」：屏幕会变暗，按住左键拖出选区，Enter 复制、Esc 取消".to_owned(),
            msg_ok: true,
            expect_overlay: false,
            mode_overlay: false,
            focus_sent: false,
            prev_size: None,
            autostarted: false,
            busy: false,
            steps: 10,
            notches: -3,
        }
    }
}

impl ShotTool {
    fn poll(&mut self, ctx: &egui::Context) {
        let got = pending().lock().unwrap().take();
        if let Some(res) = got {
            self.busy = false;
            match res {
                Ok(shot) => {
                    let (w, h) = (shot.w, shot.h);
                    self.shot = Some(shot);
                    self.tex = None;
                    self.sel = None;
                    self.annos.clear();
                    self.cur = None;
                    self.expect_overlay = self.mode_overlay;
                    if self.mode_overlay {
                        self.cover(ctx);
                    }
                    self.ver += 1;
                    self.msg = if self.mode_overlay {
                        format!("{w} × {h}，拖出选区后 Enter 复制、Esc 取消")
                    } else {
                        format!("长截图完成：{w} × {h}")
                    };
                    self.msg_ok = true;
                }
                Err(e) => {
                    self.msg = e;
                    self.msg_ok = false;
                }
            }
            ctx.request_repaint();
        }
        if let Some(text) = ocr_slot().lock().unwrap().take() {
            self.ocr_text = text;
            self.ocr_src = "来自截图选区".to_owned();
            self.busy = false;
            ctx.request_repaint();
        }
    }

    /// 开始区域截图：主窗口最小化 → 后台抓屏 → 断言恢复窗口把结果交回 UI
    fn start_capture(&mut self, ctx: &egui::Context) {
        self.busy = true;
        self.mode_overlay = true;
        if self.prev_size.is_none() {
            self.prev_size = Some(ctx.screen_rect().size());
        }
        self.msg = "正在抓屏…".to_owned();
        self.msg_ok = true;
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        std::thread::spawn(|| {
            std::thread::sleep(Duration::from_millis(320));
            let res = platform::capture_full();
            *pending().lock().unwrap() = Some(res);
            std::thread::sleep(Duration::from_millis(60));
            platform::restore_own_window();
        });
    }

    fn finish(&mut self, ctx: &egui::Context, action: &str) {
        if action != "已取消截图" {
            self.remember();
        }
        self.expect_overlay = false;
        self.mode_overlay = false;
        self.drag_from = None;
        self.cur = None;
        self.tool = Tool::None;
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(egui::WindowLevel::Normal));
        let back = self.prev_size.unwrap_or(egui::vec2(1000.0, 720.0));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(back));
        self.prev_size = None;
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
        self.msg = action.to_owned();
        self.msg_ok = true;
    }

    /// 把主窗口撑成整屏无边框置顶，用来铺遮罩。
    /// 每帧都调：窗口尺寸没对齐就再发一次命令（窗口刚恢复时命令可能被丢掉）。
    fn cover(&mut self, ctx: &egui::Context) {
        let ppp = ctx.pixels_per_point().max(0.5);
        let (_, _, vw, vh) = platform::virtual_rect();
        let want = egui::vec2(vw as f32 / ppp, vh as f32 / ppp);
        let cur = ctx.screen_rect().size();
        if (cur - want).length() > 3.0 {
            ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(false));
            ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(
                egui::WindowLevel::AlwaysOnTop,
            ));
            ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(0.0, 0.0)));
            ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(want));
            ctx.request_repaint();
        }
    }

    /// 选区 + 标注烘焙成最终图
    fn compose(&self) -> Option<Shot> {
        let shot = self.shot.as_ref()?;
        let (x, y, w, h) = self
            .sel
            .filter(|(_, _, w, h)| *w > 2 && *h > 2)
            .unwrap_or((0, 0, shot.w as i32, shot.h as i32));
        let mut out = shot.crop(x, y, w, h);
        for a in &self.annos {
            draw_anno(&mut out, a, (x, y));
        }
        Some(out)
    }

    fn to_image(&self) -> Option<image::DynamicImage> {
        let s = self.compose()?;
        let buf = image::RgbaImage::from_raw(s.w as u32, s.h as u32, s.px.clone())?;
        Some(image::DynamicImage::ImageRgba8(buf))
    }

    fn do_save(&mut self) {
        let Some(img) = self.compose() else { return };
        let name = format!("shot-{}.png", chrono::Local::now().format("%Y%m%d-%H%M%S"));
        if let Some(path) = rfd::FileDialog::new()
            .add_filter("PNG 图片", &["png"])
            .set_file_name(&name)
            .save_file()
        {
            match platform::save_png(&img, &path) {
                Ok(()) => {
                    self.msg = format!("已保存：{}", path.display());
                    self.msg_ok = true;
                }
                Err(e) => {
                    self.msg = e;
                    self.msg_ok = false;
                }
            }
        }
    }

    fn do_copy(&mut self) {
        let Some(img) = self.compose() else { return };
        match platform::copy_shot(&img) {
            Ok(()) => {
                self.msg = format!("已复制 {} × {} 到剪贴板", img.w, img.h);
                self.msg_ok = true;
            }
            Err(e) => {
                self.msg = e;
                self.msg_ok = false;
            }
        }
    }

    fn do_pin(&mut self, ctx: &egui::Context) {
        let Some(img) = self.to_image() else { return };
        pin::request(ctx, "贴图".to_owned(), &img);
        self.msg = "已贴到桌面最上层（双击关闭）".to_owned();
        self.msg_ok = true;
    }

    fn do_ocr(&mut self, _ctx: &egui::Context) {
        let Some(img) = self.compose() else { return };
        self.ocr_text = "识别中…".to_owned();
        let png = match platform::encode_png(&img) {
            Ok(p) => p,
            Err(e) => {
                self.ocr_text = format!("编码失败：{e}");
                return;
            }
        };
        self.busy = true;
        std::thread::spawn(move || {
            let text =
                platform::ocr_png(&png, "zh-Hans").unwrap_or_else(|e| format!("识别失败：{e}"));
            *ocr_slot().lock().unwrap() = Some(text);
            std::thread::sleep(Duration::from_millis(50));
            platform::restore_own_window();
        });
    }

    fn start_scroll(&mut self, ctx: &egui::Context) {
        let Some((sx, sy, sw, sh)) = self.sel else {
            self.msg = "先「开始截图」框出要长截的区域（或框完点保存再取消），再回来开始滚动".to_owned();
            self.msg_ok = false;
            return;
        };
        let (vx, vy, _, _) = platform::virtual_rect();
        let rect = (vx + sx, vy + sy, sw, sh);
        let steps = self.steps.clamp(1, 60);
        let notches = self.notches;
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        self.msg = "3 秒后开始：请把鼠标移到要长截的窗口内容上".to_owned();
        self.msg_ok = true;
        self.busy = true;
        self.expect_overlay = false;

        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(3));
            let res = platform::capture_scrolling(rect, steps, notches, |_, _| {});
            *pending().lock().unwrap() = Some(res);
            std::thread::sleep(Duration::from_millis(60));
            platform::restore_own_window();
        });
    }

    // ---------------- 遮罩层 ----------------

    fn overlay(&mut self, ctx: &egui::Context) {
        let Some(shot) = self.shot.take() else { return };
        self.cover(ctx);
        let ppp = ctx.pixels_per_point().max(0.5);
        let screen = ctx.screen_rect();
        ctx.request_repaint();

        if self.tex.is_none() {
            self.tex = Some(ctx.load_texture(
                format!("shot-overlay-{}", self.ver),
                shot.color_image(),
                egui::TextureOptions::NEAREST,
            ));
        }
        let tex_id = self.tex.as_ref().map(|t| t.id());

        let mut close = false;
        let mut action: Option<&'static str> = None;

        egui::Area::new(egui::Id::new("shot-overlay"))
            .order(egui::Order::Foreground)
            .fixed_pos(screen.min)
            .show(ctx, |ui| {
                ui.set_clip_rect(screen);
                let (rect, resp) =
                    ui.allocate_exact_size(screen.size(), Sense::click_and_drag());
                let painter = ui.painter_at(rect);
                let octx = ui.ctx().clone();

                        if let Some(tid) = tex_id {
                            painter.image(
                                tid,
                                rect,
                                Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                                Color32::WHITE,
                            );
                        }

                        let to_px = |p: Pos2| -> Pos2 {
                            let v = p - rect.min;
                            egui::pos2(
                                (v.x * ppp).clamp(0.0, shot.w as f32),
                                (v.y * ppp).clamp(0.0, shot.h as f32),
                            )
                        };

                        // 拖拽：没选工具时是框选，选了工具就在选区里画标注
                        let pointer = octx.input(|i| i.pointer.hover_pos());
                        if resp.drag_started() {
                            if let Some(p) = resp.interact_pointer_pos() {
                                let px = to_px(p);
                                if self.tool == Tool::None {
                                    self.drag_from = Some(px);
                                    self.sel = Some((px.x as i32, px.y as i32, 0, 0));
                                    self.annos.clear();
                                } else if let Some(s) = self.sel {
                                    if inside(px, s) {
                                        self.cur = Some(Anno {
                                            tool: self.tool,
                                            pts: vec![px],
                                            color: self.color,
                                        });
                                    }
                                }
                            }
                        }
                        if resp.dragged() {
                            if let Some(p) = resp.interact_pointer_pos() {
                                let px = to_px(p);
                                if let Some(from) = self.drag_from {
                                    let x = from.x.min(px.x) as i32;
                                    let y = from.y.min(px.y) as i32;
                                    let w = (from.x - px.x).abs() as i32;
                                    let h = (from.y - px.y).abs() as i32;
                                    self.sel = Some((x, y, w, h));
                                } else if let Some(cur) = self.cur.as_mut() {
                                    cur.pts.push(px);
                                }
                            }
                        }
                        if resp.drag_stopped() {
                            self.drag_from = None;
                            if let Some(cur) = self.cur.take() {
                                if cur.pts.len() > 1 || cur.tool == Tool::Rect {
                                    self.annos.push(cur);
                                }
                            }
                            if let Some((_, _, w, h)) = self.sel {
                                if w < 4 || h < 4 {
                                    self.sel = None;
                                }
                            }
                        }

                        // 选区外的压暗 + 边框 + 尺寸
                        let sel_rect = self.sel.map(|(x, y, w, h)| {
                            Rect::from_min_size(
                                rect.min + egui::vec2(x as f32 / ppp, y as f32 / ppp),
                                egui::vec2(w as f32 / ppp, h as f32 / ppp),
                            )
                        });
                        let dim = Color32::from_black_alpha(120);
                        match sel_rect {
                            Some(r) => {
                                painter.rect_filled(
                                    Rect::from_min_max(rect.min, egui::pos2(rect.max.x, r.min.y)),
                                    0.0,
                                    dim,
                                );
                                painter.rect_filled(
                                    Rect::from_min_max(egui::pos2(rect.min.x, r.max.y), rect.max),
                                    0.0,
                                    dim,
                                );
                                painter.rect_filled(
                                    Rect::from_min_max(
                                        egui::pos2(rect.min.x, r.min.y),
                                        egui::pos2(r.min.x, r.max.y),
                                    ),
                                    0.0,
                                    dim,
                                );
                                painter.rect_filled(
                                    Rect::from_min_max(
                                        egui::pos2(r.max.x, r.min.y),
                                        egui::pos2(rect.max.x, r.max.y),
                                    ),
                                    0.0,
                                    dim,
                                );
                                painter.rect_stroke(
                                    r,
                                    0.0,
                                    Stroke::new(1.0, Color32::from_rgb(0x1e, 0x88, 0xe5)),
                                );
                                if let Some((_, _, w, h)) = self.sel {
                                    let label = format!("{w} × {h}");
                                    let lp = egui::pos2(r.min.x + 4.0, (r.min.y - 18.0).max(rect.min.y));
                                    painter.text(
                                        lp,
                                        egui::Align2::LEFT_TOP,
                                        label,
                                        egui::FontId::monospace(13.0),
                                        Color32::from_rgb(0xff, 0xc1, 0x07),
                                    );
                                }
                            }
                            None => {
                                painter.rect_filled(rect, 0.0, dim);
                            }
                        }

                        // 已画的标注
                        for a in &self.annos {
                            paint_anno(&painter, a, rect.min, ppp);
                        }
                        if let Some(a) = &self.cur {
                            paint_anno(&painter, a, rect.min, ppp);
                        }

                        // 放大镜 + 取色
                        if let Some(p) = pointer {
                            if rect.contains(p) {
                                let px = to_px(p);
                                let (ix, iy) = (px.x as i32, px.y as i32);
                                let rgb = sample(&shot, ix, iy);
                                let hex = format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2]);
                                let box_size = 96.0;
                                let off = egui::vec2(18.0, 18.0);
                                let mut bp = p + off;
                                if bp.x + box_size > rect.max.x {
                                    bp.x = p.x - box_size - 18.0;
                                }
                                if bp.y + box_size + 20.0 > rect.max.y {
                                    bp.y = p.y - box_size - 38.0;
                                }
                                let br = Rect::from_min_size(bp, egui::vec2(box_size, box_size + 20.0));
                                painter.rect_filled(br, 3.0, Color32::from_black_alpha(210));
                                painter.rect_stroke(
                                    br,
                                    3.0,
                                    Stroke::new(1.0, Color32::from_gray(90)),
                                );
                                // 9×9 像素放大成 96×96
                                let cell = box_size / 9.0;
                                for dy in -4..=4 {
                                    for dx in -4..=4 {
                                        let c = sample(&shot, ix + dx, iy + dy);
                                        let cell_rect = Rect::from_min_size(
                                            bp + egui::vec2((dx + 4) as f32 * cell, (dy + 4) as f32 * cell),
                                            egui::vec2(cell, cell),
                                        );
                                        painter.rect_filled(
                                            cell_rect,
                                            0.0,
                                            Color32::from_rgb(c[0], c[1], c[2]),
                                        );
                                    }
                                }
                                painter.rect_stroke(
                                    Rect::from_min_size(
                                        bp + egui::vec2(4.0 * cell, 4.0 * cell),
                                        egui::vec2(cell, cell),
                                    ),
                                    0.0,
                                    Stroke::new(1.0, Color32::WHITE),
                                );
                                painter.text(
                                    bp + egui::vec2(4.0, box_size + 3.0),
                                    egui::Align2::LEFT_TOP,
                                    format!("{hex}  ({},{},{})", rgb[0], rgb[1], rgb[2]),
                                    egui::FontId::monospace(11.0),
                                    Color32::from_rgb(0xdd, 0xdd, 0xdd),
                                );
                                if octx.input(|i| i.key_pressed(egui::Key::C)) {
                                    octx.copy_text(hex);
                                }
                            }
                        }

                        // 键盘
                        if octx.input(|i| i.viewport().close_requested()) {
                            close = true;
                        }
                        let (esc, enter) = octx.input(|i| {
                            (
                                i.key_pressed(egui::Key::Escape),
                                i.key_pressed(egui::Key::Enter),
                            )
                        });
                        if esc {
                            action = Some("已取消截图");
                        }
                        if enter && self.sel.is_some() {
                            action = Some("copied");
                        }

                        // 工具条
                        if let Some(r) = sel_rect {
                            let bar_size = egui::vec2(392.0, 44.0);
                            let mut bp = egui::pos2(
                                r.min.x,
                                (r.max.y + 8.0).min(rect.max.y - bar_size.y - 4.0),
                            );
                            bp.x = bp.x.min(rect.max.x - bar_size.x - 4.0).max(rect.min.x + 4.0);
                            egui::Area::new(egui::Id::new("shot-bar"))
                                .order(egui::Order::Foreground)
                                .fixed_pos(bp)
                                .show(&octx, |ui| {
                                    egui::Frame::popup(ui.style())
                                        .inner_margin(egui::Margin::symmetric(8.0, 6.0))
                                        .show(ui, |ui| {
                                            ui.horizontal(|ui| {
                                                if ui.button("复制").on_hover_text("Enter").clicked() {
                                                    action = Some("copied");
                                                }
                                                if ui.button("保存").clicked() {
                                                    action = Some("saved");
                                                }
                                                if ui.button("贴图").clicked() {
                                                    action = Some("pinned");
                                                }
                                                if ui.button("识别文字").clicked() {
                                                    action = Some("ocr");
                                                }
                                                ui.separator();
                                                for t in [Tool::Rect, Tool::Arrow, Tool::Brush] {
                                                    if ui
                                                        .selectable_label(self.tool == t, t.label())
                                                        .clicked()
                                                    {
                                                        self.tool =
                                                            if self.tool == t { Tool::None } else { t };
                                                    }
                                                }
                                                ui.separator();
                                                for c in PALETTE {
                                                    let (r2, p2) = ui.allocate_exact_size(
                                                        egui::vec2(16.0, 16.0),
                                                        Sense::click(),
                                                    );
                                                    ui.painter().rect_filled(r2, 3.0, c);
                                                    if p2.clicked() {
                                                        self.color = c;
                                                    }
                                                    if self.color == c {
                                                        ui.painter().rect_stroke(
                                                            r2,
                                                            3.0,
                                                            Stroke::new(1.0, Color32::WHITE),
                                                        );
                                                    }
                                                }
                                                if ui.button("撤销").clicked() {
                                                    self.annos.pop();
                                                }
                                                if ui.button("取消").clicked() {
                                                    action = Some("已取消截图");
                                                }
                                            });
                                        });
                                });
                        }
            });

        // 遮罩关掉之后统一收尾
        self.shot = Some(shot);
        if let Some(act) = action {
            match act {
                "copied" => {
                    self.do_copy();
                    let m = self.msg.clone();
                    self.finish(ctx, &m);
                }
                "saved" => {
                    self.do_save();
                    self.do_copy();
                    let m = self.msg.clone();
                    self.finish(ctx, &m);
                }
                "pinned" => {
                    self.do_pin(ctx);
                    self.finish(ctx, "已贴到桌面最上层（双击关闭）");
                }
                "ocr" => {
                    self.do_ocr(ctx);
                    self.finish(ctx, "正在识别选区文字…");
                }
                other => {
                    self.finish(ctx, other);
                }
            }
        } else if close {
            self.finish(ctx, "已取消截图");
        }
    }

    // ---------------- 主页面 ----------------

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);

        // 调试用：TOOLBOX_SHOT=1 启动即进截图
        if !self.autostarted {
            self.autostarted = true;
            if std::env::var("TOOLBOX_SHOT").is_ok() && !self.busy {
                self.start_capture(ctx);
            }
        }

        widgets::hint(
            ui,
            "区域截屏：全屏变暗后拖出选区，工具条里可标注、取色、识别文字、贴到桌面",
        );
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            if ui
                .add_enabled(!self.busy, egui::Button::new("开始截图"))
                .clicked()
            {
                self.start_capture(ctx);
            }
            widgets::hint(ui, "Enter 复制 · Esc 取消 · C 复制鼠标处颜色");
            if self.busy {
                ui.spinner();
            }
        });
        ui.add_space(4.0);
        widgets::status(ui, self.msg_ok, &self.msg);

        ui.horizontal(|ui| {
            if ui.button("贴剪贴板图片").clicked() {
                match platform::clipboard_image() {
                    Ok(shot) => match image::RgbaImage::from_raw(shot.w as u32, shot.h as u32, shot.px.clone()) {
                        Some(buf) => {
                            let img = image::DynamicImage::ImageRgba8(buf);
                            pin::request(ctx, "贴图".to_owned(), &img);
                            self.msg = "已把剪贴板图片贴到最上层".to_owned();
                            self.msg_ok = true;
                        }
                        None => {
                            self.msg = "剪贴板图片解析失败".to_owned();
                            self.msg_ok = false;
                        }
                    },
                    Err(e) => {
                        self.msg = e;
                        self.msg_ok = false;
                    }
                }
            }
            if ui.button("隐藏全部贴图").clicked() {
                pin::set_hidden_all(true);
            }
            if ui.button("显示全部贴图").clicked() {
                pin::set_hidden_all(false);
            }
            widgets::hint(ui, "贴图窗口滚轮缩放、拖拽移动、双击关闭");
        });

        if self.expect_overlay && self.shot.is_some() {
            self.overlay(ctx);
        }

        // 上次结果
        if let Some(last) = &self.last {
            ui.add_space(8.0);
            widgets::section(ui, "上次结果");
            if self.last_tex.is_none() {
                self.last_tex = Some(ctx.load_texture(
                    "shot-last",
                    last.color_image(),
                    egui::TextureOptions::LINEAR,
                ));
            }
            if let Some(tex) = &self.last_tex {
                let size = tex.size_vec2();
                let max_w = ui.available_width().min(720.0);
                let scale = (max_w / size.x).min(300.0 / size.y).min(1.0);
                ui.add(egui::Image::new(egui::load::SizedTexture::new(
                    tex.id(),
                    size * scale,
                )));
            }
            ui.horizontal(|ui| {
                if ui.button("再复制一次").clicked() {
                    if let Some(img) = &self.last {
                        match platform::copy_shot(img) {
                            Ok(()) => self.msg = "已复制".to_owned(),
                            Err(e) => self.msg = e,
                        }
                    }
                }
            });
        }

        if !self.ocr_text.is_empty() {
            ui.add_space(8.0);
            widgets::section(ui, "识别结果");
            ui.horizontal(|ui| {
                widgets::copy(ui, &self.ocr_text);
                if !self.ocr_src.is_empty() {
                    widgets::hint(ui, &self.ocr_src);
                }
            });
            let mut view = self.ocr_text.clone();
            egui::ScrollArea::vertical()
                .id_salt("shot-ocr")
                .max_height(160.0)
                .show(ui, |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut view)
                            .desired_rows(6)
                            .desired_width(f32::INFINITY)
                            .interactive(false),
                    );
                });
        }

        ui.add_space(12.0);
        widgets::section(ui, "滚动长截图");
        widgets::hint(
            ui,
            "先「开始截图」框出要长截的区域并复制/取消回主界面 → 设好参数点开始 → 3 秒内把鼠标移到目标窗口",
        );
        ui.horizontal(|ui| {
            ui.label("滚动次数");
            ui.add(egui::DragValue::new(&mut self.steps).range(1..=60));
            ui.label("每次格数");
            ui.add(egui::DragValue::new(&mut self.notches).range(-10..=-1));
            if ui
                .add_enabled(!self.busy, egui::Button::new("开始滚动拼接"))
                .clicked()
            {
                self.start_scroll(ctx);
            }
        });
    }

    /// 截图确认后由 overlay 调用，把结果留给主页面显示
    pub(crate) fn remember(&mut self) {
        if let Some(img) = self.compose() {
            self.last_tex = None;
            self.last = Some(img);
        }
    }
}


fn inside(p: Pos2, sel: (i32, i32, i32, i32)) -> bool {
    let (x, y, w, h) = sel;
    p.x >= x as f32 && p.x <= (x + w) as f32 && p.y >= y as f32 && p.y <= (y + h) as f32
}

fn sample(shot: &Shot, x: i32, y: i32) -> [u8; 3] {
    let x = x.clamp(0, shot.w as i32 - 1) as usize;
    let y = y.clamp(0, shot.h as i32 - 1) as usize;
    let i = (y * shot.w + x) * 4;
    [shot.px[i], shot.px[i + 1], shot.px[i + 2]]
}

fn paint_anno(painter: &egui::Painter, a: &Anno, origin: Pos2, ppp: f32) {
    let stroke = Stroke::new(2.0_f32, a.color);
    let map = |p: Pos2| -> Pos2 { origin + egui::vec2(p.x / ppp, p.y / ppp) };
    match a.tool {
        Tool::Rect => {
            if let (Some(f), Some(l)) = (a.pts.first(), a.pts.last()) {
                let r = Rect::from_two_pos(map(*f), map(*l));
                painter.rect_stroke(r, 0.0, stroke);
            }
        }
        Tool::Arrow => {
            if a.pts.len() >= 2 {
                let f = map(a.pts[0]);
                let l = map(*a.pts.last().unwrap());
                painter.line_segment([f, l], stroke);
                arrow_head(painter, f, l, stroke);
            }
        }
        Tool::Brush => {
            for w in a.pts.windows(2) {
                painter.line_segment([map(w[0]), map(w[1])], stroke);
            }
        }
        Tool::None => {}
    }
}

fn arrow_head(painter: &egui::Painter, from: Pos2, to: Pos2, stroke: Stroke) {
    let v = to - from;
    let len = v.length().max(0.01);
    let dir = v / len;
    let size = 12.0;
    let left = rotate(dir, 2.5) * size;
    let right = rotate(dir, -2.5) * size;
    painter.line_segment([to, to + left], stroke);
    painter.line_segment([to, to + right], stroke);
}

fn rotate(v: egui::Vec2, rad: f32) -> egui::Vec2 {
    egui::vec2(
        v.x * rad.cos() - v.y * rad.sin(),
        v.x * rad.sin() + v.y * rad.cos(),
    )
}

/// 把标注画进像素缓冲（用于保存/复制/贴图）
fn draw_anno(img: &mut Shot, a: &Anno, offset: (i32, i32)) {
    let (ox, oy) = offset;
    let col = [a.color.r(), a.color.g(), a.color.b(), 255];
    let pts: Vec<(i32, i32)> = a
        .pts
        .iter()
        .map(|p| (p.x as i32 - ox, p.y as i32 - oy))
        .collect();
    match a.tool {
        Tool::Rect => {
            if let (Some(f), Some(l)) = (pts.first(), pts.last()) {
                let (x0, x1) = (f.0.min(l.0), f.0.max(l.0));
                let (y0, y1) = (f.1.min(l.1), f.1.max(l.1));
                line(img, x0, y0, x1, y0, col);
                line(img, x0, y1, x1, y1, col);
                line(img, x0, y0, x0, y1, col);
                line(img, x1, y0, x1, y1, col);
            }
        }
        Tool::Arrow => {
            if pts.len() >= 2 {
                let f = pts[0];
                let l = *pts.last().unwrap();
                line(img, f.0, f.1, l.0, l.1, col);
                let dx = (l.0 - f.0) as f32;
                let dy = (l.1 - f.1) as f32;
                let len = (dx * dx + dy * dy).sqrt().max(1.0);
                let (ux, uy) = (dx / len, dy / len);
                for s in [2.5f32, -2.5] {
                    let (c, si) = (s.cos(), s.sin());
                    let hx = (ux * c - uy * si) * 12.0;
                    let hy = (ux * si + uy * c) * 12.0;
                    line(img, l.0, l.1, l.0 + hx as i32, l.1 + hy as i32, col);
                }
            }
        }
        Tool::Brush => {
            for w in pts.windows(2) {
                line(img, w[0].0, w[0].1, w[1].0, w[1].1, col);
            }
        }
        Tool::None => {}
    }
}

fn line(img: &mut Shot, x0: i32, y0: i32, x1: i32, y1: i32, col: [u8; 4]) {
    let (mut x, mut y) = (x0, y0);
    let dx = (x1 - x0).abs();
    let dy = -(y1 - y0).abs();
    let sx = if x0 < x1 { 1 } else { -1 };
    let sy = if y0 < y1 { 1 } else { -1 };
    let mut err = dx + dy;
    loop {
        for oy in -1..=1 {
            for ox in -1..=1 {
                put(img, x + ox, y + oy, col);
            }
        }
        if x == x1 && y == y1 {
            break;
        }
        let e2 = 2 * err;
        if e2 >= dy {
            err += dy;
            x += sx;
        }
        if e2 <= dx {
            err += dx;
            y += sy;
        }
    }
}

fn put(img: &mut Shot, x: i32, y: i32, col: [u8; 4]) {
    if x < 0 || y < 0 || x >= img.w as i32 || y >= img.h as i32 {
        return;
    }
    let i = (y as usize * img.w + x as usize) * 4;
    img.px[i] = col[0];
    img.px[i + 1] = col[1];
    img.px[i + 2] = col[2];
    img.px[i + 3] = col[3];
}