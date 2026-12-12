//! 贴图置顶浮窗（对齐原 PyQt 版 PinnedImageWindow）：
//! 无边框、永远在最上层；拖拽移动；滚轮缩放、Ctrl+滚轮调透明度；
//! 双击 / Esc 隐藏（可由"显示全部贴图"恢复）；Delete 关闭；
//! 右键菜单：复制图片 / 保存 PNG / 原始大小 / 不透明度 / 隐藏 / 关闭；
//! 键盘快捷键齐全。

use crate::platform;
use egui::{Color32, Id, Rect, Sense, Stroke, Vec2};
use image::DynamicImage;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};

fn hide_all() -> &'static AtomicBool {
    static H: AtomicBool = AtomicBool::new(false);
    &H
}

/// 下一次渲染时清除所有贴图的"单张隐藏"状态（由"显示全部贴图"触发）
fn reveal_flag() -> &'static AtomicBool {
    static R: AtomicBool = AtomicBool::new(false);
    &R
}

/// 一键隐藏 / 显示全部贴图；显示全部时同时恢复被单张隐藏的贴图
pub fn set_hidden_all(hide: bool) {
    hide_all().store(hide, Ordering::Relaxed);
    if !hide {
        reveal_flag().store(true, Ordering::Relaxed);
    }
}

pub fn hidden_all() -> bool {
    hide_all().load(Ordering::Relaxed)
}

fn queue() -> &'static Mutex<Vec<Request>> {
    static QUEUE: OnceLock<Mutex<Vec<Request>>> = OnceLock::new();
    QUEUE.get_or_init(|| Mutex::new(Vec::new()))
}

const INK: Color32 = Color32::from_rgb(0x34, 0x40, 0x54);
const SOFT: Color32 = Color32::from_rgb(0xD9, 0xE0, 0xEA);
const MAX_SCALE: f32 = 5.0;
const MIN_SCALE: f32 = 0.1;

pub struct PinWin {
    name: String,
    /// 原始像素尺寸
    orig: Vec2,
    /// 相对原始大小的缩放系数（0.1 ~ 5.0）
    scale: f32,
    /// 不透明度（0.1 ~ 1.0）
    opacity: f32,
    image: egui::ColorImage,
    tex: Option<egui::TextureHandle>,
    /// 缓存纹理对应的透明度（变化时重建纹理）
    tex_opacity: f32,
    seed: u64,
    hidden: bool,
    closed: bool,
}

struct Request {
    name: String,
    image: egui::ColorImage,
}

/// 由图片处理等页面发起一次贴图请求
pub fn request(_ctx: &egui::Context, name: String, img: &DynamicImage) {
    let rgba = img.to_rgba8();
    let image = egui::ColorImage::from_rgba_unmultiplied(
        [rgba.width() as usize, rgba.height() as usize],
        rgba.as_raw(),
    );
    if let Ok(mut q) = queue().lock() {
        q.push(Request { name, image });
    }
}

/// 主循环里取出待创建的贴图窗口
pub fn poll(_ctx: &egui::Context) -> Option<PinWin> {
    let req = queue().lock().ok().and_then(|mut q| q.pop())?;
    let (w, h) = (req.image.size[0] as f32, req.image.size[1] as f32);
    let fit = (900.0 / w).min(700.0 / h).min(1.0).clamp(MIN_SCALE, MAX_SCALE);
    let seed = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(1);
    Some(PinWin {
        name: req.name,
        orig: Vec2::new(w, h),
        scale: fit,
        opacity: 1.0,
        image: req.image,
        tex: None,
        tex_opacity: 1.0,
        seed,
        hidden: false,
        closed: false,
    })
}

impl PinWin {
    fn size(&self) -> Vec2 {
        let s = self.orig * self.scale;
        Vec2::new(s.x.max(32.0), s.y.max(32.0))
    }

    fn zoom(&mut self, factor: f32) {
        self.scale = (self.scale * factor).clamp(MIN_SCALE, MAX_SCALE);
    }

    fn reset_size(&mut self) {
        self.scale = 1.0;
    }

    fn set_opacity(&mut self, v: f32) {
        self.opacity = v.clamp(0.1, 1.0);
    }

    /// 取（按当前透明度预乘 alpha 的）纹理；透明度变化时重建
    fn texture(&mut self, ctx: &egui::Context) -> Option<egui::TextureId> {
        if self.tex.is_none() || (self.tex_opacity - self.opacity).abs() > 1e-3 {
            let mut img = self.image.clone();
            let a = self.opacity;
            for px in img.pixels.iter_mut() {
                let alpha = (px.a() as f32 * a).round() as u8;
                *px = Color32::from_rgba_unmultiplied(px.r(), px.g(), px.b(), alpha);
            }
            self.tex = Some(ctx.load_texture(
                format!("pin-{}", self.seed),
                img,
                egui::TextureOptions::LINEAR,
            ));
            self.tex_opacity = self.opacity;
        }
        self.tex.as_ref().map(|t| t.id())
    }

    fn copy_image(&self) {
        let (w, h) = (self.image.size[0], self.image.size[1]);
        if let Ok(shot) = platform::shot_from_rgba(w, h, self.image.as_raw().to_vec()) {
            let _ = platform::copy_shot(&shot);
        }
    }

    fn save_image(&self) {
        let (w, h) = (self.image.size[0], self.image.size[1]);
        let name = format!("pin-{}.png", chrono::Local::now().format("%Y%m%d-%H%M%S"));
        let Some(path) = rfd::FileDialog::new()
            .add_filter("PNG 图片", &["png"])
            .set_file_name(&name)
            .save_file()
        else {
            return;
        };
        if let Ok(shot) = platform::shot_from_rgba(w, h, self.image.as_raw().to_vec()) {
            let _ = platform::save_png(&shot, &path);
        }
    }
}

/// 逐帧渲染所有贴图窗口，关掉的会被移出列表
pub fn show(ctx: &egui::Context, pins: &mut Vec<PinWin>) {
    let reveal = reveal_flag().swap(false, Ordering::Relaxed);
    let global_hidden = hidden_all();

    for pin in pins.iter_mut() {
        if pin.closed {
            continue;
        }
        if reveal {
            pin.hidden = false;
        }
        let eff_hidden = global_hidden || pin.hidden;

        let id = egui::ViewportId::from_hash_of(("toolbox-pin", pin.seed));
        let builder = egui::ViewportBuilder::default()
            .with_title(&pin.name)
            .with_inner_size(pin.size())
            .with_decorations(false)
            .with_always_on_top()
            .with_resizable(true)
            .with_min_inner_size([32.0, 32.0])
            .with_visible(!eff_hidden);

        let tex = pin.texture(ctx);
        let mut close = false;
        let mut hide = false;

        ctx.show_viewport_immediate(id, builder, |ctx, _class| {
            if ctx.input(|i| i.viewport().close_requested()) {
                close = true;
            }
            egui::CentralPanel::default()
                .frame(egui::Frame::none())
                .show(ctx, |ui| {
                    let avail = ui.available_size();
                    let Some(tid) = tex else { return };
                    let resp = ui.add(
                        egui::Image::new((tid, avail))
                            .sense(Sense::click_and_drag())
                            .maintain_aspect_ratio(true),
                    );

                    if resp.dragged() {
                        ctx.send_viewport_cmd(egui::ViewportCommand::StartDrag);
                    }

                    let scroll = ctx.input(|i| i.raw_scroll_delta.y);
                    let ctrl = ctx.input(|i| i.modifiers.ctrl);
                    if resp.hovered() && scroll.abs() > 0.1 {
                        if ctrl {
                            pin.set_opacity(pin.opacity + (if scroll > 0.0 { 0.1 } else { -0.1 }));
                        } else {
                            let f = if scroll > 0.0 { 1.1 } else { 1.0 / 1.1 };
                            pin.zoom(f);
                            ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size()));
                        }
                    }

                    if resp.double_clicked() {
                        hide = true;
                    }

                    // 键盘快捷键
                    let key = |k: egui::Key| ctx.input(|i| i.key_pressed(k));
                    if key(egui::Key::Escape) {
                        hide = true;
                    } else if key(egui::Key::Delete) {
                        close = true;
                    } else if ctrl && key(egui::Key::C) {
                        pin.copy_image();
                    } else if ctrl && key(egui::Key::S) {
                        pin.save_image();
                    } else if !ctrl && key(egui::Key::Num0) {
                        pin.reset_size();
                        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size()));
                    } else if ctrl && (key(egui::Key::Plus) || key(egui::Key::Equals)) {
                        pin.set_opacity(pin.opacity + 0.1);
                    } else if ctrl && key(egui::Key::Minus) {
                        pin.set_opacity(pin.opacity - 0.1);
                    } else if !ctrl && (key(egui::Key::Plus) || key(egui::Key::Equals)) {
                        pin.zoom(1.1);
                        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size()));
                    } else if !ctrl && key(egui::Key::Minus) {
                        pin.zoom(1.0 / 1.1);
                        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size()));
                    }

                    resp.context_menu(|ui| {
                        if ui.button("复制图片\tCtrl+C").clicked() {
                            pin.copy_image();
                            ui.close_menu();
                        }
                        if ui.button("保存 PNG\tCtrl+S").clicked() {
                            pin.save_image();
                            ui.close_menu();
                        }
                        if ui.button("原始大小\t0").clicked() {
                            pin.reset_size();
                            ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size()));
                            ui.close_menu();
                        }
                        ui.menu_button("不透明度", |ui| {
                            for pct in [100, 75, 50, 25] {
                                let op = pct as f32 / 100.0;
                                let checked = (pin.opacity - op).abs() < 0.01;
                                if ui.selectable_label(checked, format!("{}%", pct)).clicked() {
                                    pin.set_opacity(op);
                                }
                            }
                        });
                        ui.separator();
                        if ui.button("隐藏贴图\t双击 / Esc").clicked() {
                            hide = true;
                            ui.close_menu();
                        }
                        if ui.button("关闭贴图\tDelete").clicked() {
                            close = true;
                            ui.close_menu();
                        }
                    });

                    // 悬停时显示右上角关闭按钮与左下角信息
                    if resp.hovered() {
                        let p = ui.painter();
                        let rect = ui.max_rect();
                        let btn = Rect::from_min_size(
                            egui::pos2(rect.max.x - 26.0, rect.min.y + 4.0),
                            Vec2::new(22.0, 22.0),
                        );
                        p.rect_filled(btn, 3.0, Color32::WHITE);
                        p.rect_stroke(btn, 3.0, Stroke::new(1.0_f32, SOFT));
                        p.text(
                            btn.center(),
                            egui::Align2::CENTER_CENTER,
                            "×",
                            egui::FontId::proportional(16.0),
                            INK,
                        );
                        let bresp = ui.interact(
                            btn,
                            Id::new(("pin-close", pin.seed)),
                            Sense::click(),
                        );
                        if bresp.clicked() {
                            close = true;
                        }

                        let info = format!(
                            "{:.0}% · 透明度 {:.0}%",
                            pin.scale * 100.0,
                            pin.opacity * 100.0
                        );
                        let info_pos = egui::pos2(rect.min.x + 6.0, rect.max.y - 24.0);
                        let info_w = ui.painter().layout_no_wrap(
                            info.clone(),
                            egui::FontId::proportional(11.0),
                            Color32::WHITE,
                        );
                        let info_rect = Rect::from_min_size(
                            info_pos,
                            Vec2::new(info_w.size().x + 12.0, 18.0),
                        );
                        p.rect_filled(info_rect, 3.0, Color32::from_rgba_unmultiplied(32, 43, 61, 190));
                        p.text(
                            info_rect.center(),
                            egui::Align2::CENTER_CENTER,
                            info,
                            egui::FontId::proportional(11.0),
                            Color32::WHITE,
                        );
                    }
                });
        });

        if hide {
            pin.hidden = true;
        }
        if close {
            pin.closed = true;
        }
    }
    pins.retain(|p| !p.closed);
}
