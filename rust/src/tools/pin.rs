//! 贴图置顶浮窗：把一张图贴成无边框、永远在最上层的小窗口，双击关掉。

use image::DynamicImage;
use std::sync::{Mutex, OnceLock};

fn hide_all() -> &'static std::sync::atomic::AtomicBool {
    static HIDDEN: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
    &HIDDEN
}

/// 一键隐藏 / 显示全部贴图
pub fn set_hidden_all(hide: bool) {
    hide_all().store(hide, std::sync::atomic::Ordering::Relaxed);
}

pub fn hidden_all() -> bool {
    hide_all().load(std::sync::atomic::Ordering::Relaxed)
}

fn queue() -> &'static Mutex<Vec<Request>> {
    static QUEUE: OnceLock<Mutex<Vec<Request>>> = OnceLock::new();
    QUEUE.get_or_init(|| Mutex::new(Vec::new()))
}

pub struct PinWin {
    name: String,
    size: egui::Vec2,
    tex: Option<egui::TextureHandle>,
    image: egui::ColorImage,
    seed: u64,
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
    let scale = (900.0 / w).min(700.0 / h).min(1.0);
    let seed = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(1);
    Some(PinWin {
        name: req.name,
        size: egui::vec2((w * scale).max(120.0), (h * scale).max(80.0)),
        tex: None,
        image: req.image,
        seed,
        closed: false,
    })
}

/// 逐帧渲染所有贴图窗口，关掉的会被移出列表
pub fn show(ctx: &egui::Context, pins: &mut Vec<PinWin>) {
    if hidden_all() {
        return;
    }
    for pin in pins.iter_mut() {
        if pin.tex.is_none() {
            pin.tex = Some(ctx.load_texture(
                format!("pin-{}", pin.seed),
                pin.image.clone(),
                egui::TextureOptions::LINEAR,
            ));
        }
        let tex = pin.tex.as_ref().map(|t| t.id());
        let mut closed = false;

        let id = egui::ViewportId::from_hash_of(("toolbox-pin", pin.seed));
        let builder = egui::ViewportBuilder::default()
            .with_title(&pin.name)
            .with_inner_size(pin.size)
            .with_decorations(false)
            .with_always_on_top()
            .with_resizable(true)
            .with_min_inner_size([80.0, 60.0]);

        ctx.show_viewport_immediate(id, builder, |ctx, _class| {
            if ctx.input(|i| i.viewport().close_requested()) {
                closed = true;
            }
            egui::CentralPanel::default()
                .frame(egui::Frame::none())
                .show(ctx, |ui| {
                    let avail = ui.available_size();
                    if let Some(tid) = tex {
                        let resp = ui.add(
                            egui::Image::new((tid, avail))
                                .sense(egui::Sense::click_and_drag())
                                .maintain_aspect_ratio(true),
                        );
                        if resp.dragged() {
                            ctx.send_viewport_cmd(egui::ViewportCommand::StartDrag);
                        }
                        if resp.hovered() {
                            let scroll = ctx.input(|i| i.raw_scroll_delta.y);
                            if scroll.abs() > 0.1 {
                                let f = if scroll > 0.0 { 1.1 } else { 1.0 / 1.1 };
                                pin.size = egui::vec2(
                                    (pin.size.x * f).clamp(80.0, 3000.0),
                                    (pin.size.y * f).clamp(60.0, 3000.0),
                                );
                                ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(pin.size));
                            }
                        }
                        if resp.double_clicked() {
                            ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                        }
                        resp.context_menu(|ui| {
                            if ui.button("关闭这张贴图").clicked() {
                                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                                ui.close_menu();
                            }
                            if ui.button("复制原图到剪贴板").clicked() {
                                let (w, h) = (pin.image.size[0], pin.image.size[1]);
                                if let Ok(shot) = crate::platform::shot_from_rgba(
                                    w,
                                    h,
                                    pin.image.as_raw().to_vec(),
                                ) {
                                    let _ = crate::platform::copy_shot(&shot);
                                }
                                ui.close_menu();
                            }
                        });
                    }
                });
        });

        if closed {
            pin.closed = true;
        }
    }
    pins.retain(|p| !p.closed);
}

pub fn any_open(pins: &[PinWin]) -> bool {
    !pins.is_empty()
}