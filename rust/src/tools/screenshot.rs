use crate::platform::{self, Shot};
use crate::ui::widgets;
use egui::Ui;
use std::sync::mpsc::{channel, Receiver};
use std::time::Duration;

enum Msg {
    Shot(Shot),
    Progress(String),
    Fail(String),
}

pub struct ShotTool {
    shot: Option<Shot>,
    tex: Option<egui::TextureHandle>,
    ver: u64,
    /// 选中的区域（图像像素坐标）
    sel: Option<(i32, i32, i32, i32)>,
    drag_from: Option<egui::Pos2>,
    msg: String,
    msg_ok: bool,
    rx: Option<Receiver<Msg>>,
    busy: bool,
    steps: usize,
    notches: i32,
    name_hint: String,
}

impl Default for ShotTool {
    fn default() -> Self {
        Self {
            shot: None,
            tex: None,
            ver: 0,
            sel: None,
            drag_from: None,
            msg: "点「全屏截图」开始；截完可以在预览上拖拽框选，再保存或复制".to_owned(),
            msg_ok: true,
            rx: None,
            busy: false,
            steps: 10,
            notches: -3,
            name_hint: String::new(),
        }
    }
}

impl ShotTool {
    fn set_shot(&mut self, shot: Shot) {
        self.shot = Some(shot);
        self.sel = None;
        self.ver += 1;
        self.tex = None;
    }

    fn spawn(&mut self, ctx: &egui::Context, f: impl FnOnce() -> Msg + Send + 'static) {
        let (tx, rx) = channel();
        self.rx = Some(rx);
        self.busy = true;
        let ctx = ctx.clone();
        std::thread::spawn(move || {
            let msg = f();
            let _ = tx.send(msg);
            ctx.request_repaint();
        });
    }

    fn poll(&mut self, ctx: &egui::Context) {
        let Some(rx) = self.rx.take() else { return };
        match rx.try_recv() {
            Ok(Msg::Shot(shot)) => {
                let (w, h) = (shot.w, shot.h);
                self.set_shot(shot);
                self.msg = format!("已截图 {w} × {h}");
                self.msg_ok = true;
                self.busy = false;
                ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            }
            Ok(Msg::Progress(text)) => {
                self.msg = text;
                self.msg_ok = true;
                self.rx = Some(rx);
                ctx.request_repaint_after(Duration::from_millis(120));
            }

            Ok(Msg::Fail(text)) => {
                self.msg = text;
                self.msg_ok = false;
                self.busy = false;
                ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            }
            Err(std::sync::mpsc::TryRecvError::Empty) => {
                self.rx = Some(rx);
                ctx.request_repaint_after(Duration::from_millis(120));
            }
            Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                self.busy = false;
                self.msg = "后台任务异常结束".to_owned();
                self.msg_ok = false;
            }
        }
    }

    /// 当前要处理的图：有选区就裁，没有就整张
    fn target(&self) -> Result<Shot, String> {
        let shot = self.shot.as_ref().ok_or("还没有截图")?;
        match self.sel {
            Some((x, y, w, h)) if w > 2 && h > 2 => Ok(shot.crop(x, y, w, h)),
            _ => Ok(shot.clone()),
        }
    }

    fn do_save(&mut self) {
        let img = match self.target() {
            Ok(i) => i,
            Err(e) => {
                self.msg = e;
                self.msg_ok = false;
                return;
            }
        };
        let name = if self.name_hint.trim().is_empty() {
            format!("shot-{}.png", chrono::Local::now().format("%Y%m%d-%H%M%S"))
        } else {
            let mut n = self.name_hint.trim().to_owned();
            if !n.to_lowercase().ends_with(".png") {
                n.push_str(".png");
            }
            n
        };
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
        match self.target().and_then(|i| platform::copy_shot(&i)) {
            Ok(()) => {
                self.msg = "已复制到剪贴板，可以粘到微信/文档里".to_owned();
                self.msg_ok = true;
            }
            Err(e) => {
                self.msg = e;
                self.msg_ok = false;
            }
        }
    }

    fn start_scroll(&mut self, ctx: &egui::Context) {
        let Some((sx, sy, sw, sh)) = self.sel else {
            self.msg = "先在全屏截图预览上拖一个区域，再开始滚动拼接".to_owned();
            self.msg_ok = false;
            return;
        };
        let (vx, vy, _, _) = platform::virtual_rect();
        let rect = (vx + sx, vy + sy, sw, sh);
        let steps = self.steps.clamp(1, 60);
        let notches = self.notches;
        let ctx2 = ctx.clone();

        // 把自己最小化，别挡着要截的窗口
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        self.msg = "3 秒后开始：请先把鼠标移到要长截图的窗口内容上".to_owned();
        self.msg_ok = true;

        let (tx, rx) = channel();
        self.rx = Some(rx);
        self.busy = true;
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(3));
            let _ = tx.send(Msg::Progress("正在滚动并拼接…".to_owned()));
            let ctx3 = ctx2.clone();
            let res = platform::capture_scrolling(rect, steps, notches, move |i, total| {
                let _ = i;
                let _ = total;
                ctx3.request_repaint();
            });
            match res {
                Ok(shot) => {
                    let _ = tx.send(Msg::Shot(shot));
                }
                Err(e) => {
                    let _ = tx.send(Msg::Fail(format!("长截图失败：{e}")));
                }
            }
            ctx2.request_repaint();
        });
    }

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);

        widgets::hint(
            ui,
            "GDI 抓屏，多显示器取整块虚拟屏；截完在预览图上按住左键拖拽即可框选区域",
        );
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.add_enabled_ui(!self.busy, |ui| {
                if ui.button("全屏截图").clicked() {
                    self.msg = "抓屏中…".to_owned();
                    self.spawn(ctx, || match platform::capture_full() {
                        Ok(s) => Msg::Shot(s),
                        Err(e) => Msg::Fail(e),
                    });
                }
                if ui.button("延时 3 秒").clicked() {
                    self.msg = "3 秒后抓屏（可以先去把要截的窗口摆好）".to_owned();
                    ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
                    self.spawn(ctx, || {
                        std::thread::sleep(Duration::from_secs(3));
                        match platform::capture_full() {
                            Ok(s) => Msg::Shot(s),
                            Err(e) => Msg::Fail(e),
                        }
                    });
                }
                if ui.button("清除选区").clicked() {
                    self.sel = None;
                }
            });
            if self.busy {
                ui.spinner();
            }
        });

        ui.add_space(6.0);
        widgets::status(ui, self.msg_ok, &self.msg);
        ui.add_space(6.0);

        // 预览 + 拖拽框选
        if self.shot.is_some() {
            if self.tex.is_none() {
                if let Some(shot) = &self.shot {
                    self.tex = Some(ctx.load_texture(
                        format!("shot-{}", self.ver),
                        shot.color_image(),
                        egui::TextureOptions::LINEAR,
                    ));
                }
            }

            let mut new_sel = None;
            let mut finish_drag = false;
            if let (Some(shot), Some(tex)) = (&self.shot, &self.tex) {
                let max_w = ui.available_width().max(240.0);
                let max_h = 420.0;
                let scale = (max_w / shot.w as f32)
                    .min(max_h / shot.h as f32)
                    .min(1.0)
                    .max(0.001);
                let size = egui::vec2(shot.w as f32 * scale, shot.h as f32 * scale);
                let (rect, resp) = ui.allocate_exact_size(size, egui::Sense::click_and_drag());
                let painter = ui.painter_at(rect);
                painter.image(
                    tex.id(),
                    rect,
                    egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                    egui::Color32::WHITE,
                );

                let to_img = |p: egui::Pos2| {
                    let v = p - rect.min;
                    egui::pos2((v.x / scale).clamp(0.0, shot.w as f32), (v.y / scale).clamp(0.0, shot.h as f32))
                };

                if resp.drag_started() {
                    if let Some(p) = resp.interact_pointer_pos() {
                        self.drag_from = Some(to_img(p));
                    }
                }
                if resp.dragged() {
                    if let (Some(from), Some(p)) = (self.drag_from, resp.interact_pointer_pos()) {
                        let to = to_img(p);
                        let x = from.x.min(to.x) as i32;
                        let y = from.y.min(to.y) as i32;
                        let w = (from.x - to.x).abs() as i32;
                        let h = (from.y - to.y).abs() as i32;
                        new_sel = Some((x, y, w, h));
                    }
                }
                if resp.drag_stopped() {
                    self.drag_from = None;
                    finish_drag = true;
                }

                let cur = new_sel.or(self.sel);
                if let Some((x, y, w, h)) = cur {
                    if w > 1 && h > 1 {
                        let r = egui::Rect::from_min_size(
                            rect.min + egui::vec2(x as f32 * scale, y as f32 * scale),
                            egui::vec2(w as f32 * scale, h as f32 * scale),
                        );
                        let painter = ui.painter_at(rect);
                        painter.rect_stroke(
                            r,
                            egui::Rounding::ZERO,
                            egui::Stroke::new(1.5_f32, egui::Color32::from_rgb(0xff, 0xc1, 0x07)),
                        );
                        // 选区内提亮、外面压暗，一眼看清选了哪儿
                        let dim = egui::Color32::from_black_alpha(90);
                        painter.rect_filled(
                            egui::Rect::from_min_max(rect.min, egui::pos2(rect.max.x, r.min.y)),
                            0.0,
                            dim,
                        );
                        painter.rect_filled(
                            egui::Rect::from_min_max(egui::pos2(rect.min.x, r.max.y), rect.max),
                            0.0,
                            dim,
                        );
                        painter.rect_filled(
                            egui::Rect::from_min_max(
                                egui::pos2(rect.min.x, r.min.y),
                                egui::pos2(r.min.x, r.max.y),
                            ),
                            0.0,
                            dim,
                        );
                        painter.rect_filled(
                            egui::Rect::from_min_max(
                                egui::pos2(r.max.x, r.min.y),
                                egui::pos2(rect.max.x, r.max.y),
                            ),
                            0.0,
                            dim,
                        );
                    }
                }
            }
            if let Some(s) = new_sel {
                self.sel = Some(s);
            }
            if finish_drag {
                if let Some((_, _, w, h)) = self.sel {
                    if w < 3 || h < 3 {
                        self.sel = None;
                    }
                }
            }

            ui.add_space(6.0);
            let info = match self.sel {
                Some((x, y, w, h)) => format!("选区：{w} × {h}  @ ({x}, {y})"),
                None => {
                    let (w, h) = self.shot.as_ref().map(|s| (s.w, s.h)).unwrap_or((0, 0));
                    format!("未框选，将处理整张 {w} × {h}")
                }
            };
            widgets::hint(ui, &info);

            ui.horizontal(|ui| {
                if ui.button("保存 PNG").clicked() {
                    self.do_save();
                }
                if ui.button("复制图片").clicked() {
                    self.do_copy();
                }
                ui.add(
                    egui::TextEdit::singleline(&mut self.name_hint)
                        .hint_text("另存文件名（可空）")
                        .desired_width(200.0),
                );
            });
        }

        ui.add_space(10.0);
        widgets::section(ui, "滚动长截图");
        widgets::hint(
            ui,
            "先截一张全屏并在预览上框出要长截的区域 → 点开始 → 把鼠标移到目标窗口 → 自动滚轮并拼接",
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
        widgets::hint(
            ui,
            "依赖系统「悬停在非活动窗口上时滚动它」这个设置（Win10/11 默认开启）；滚太快会漏内容，可把格数调到 -2",
        );
    }
}