//! 通用界面零件：标题、提示、输入框、结果块、复制按钮。

pub use egui;

use egui::{Color32, RichText, Ui};

#[allow(dead_code)]
pub fn title(ui: &mut Ui, text: &str) {
    ui.add_space(2.0);
    ui.label(RichText::new(text).size(20.0).strong());
    ui.add_space(6.0);
}

pub fn hint(ui: &mut Ui, text: &str) {
    ui.label(RichText::new(text).size(12.0).color(Color32::from_gray(140)));
}

pub fn section(ui: &mut Ui, text: &str) {
    ui.add_space(6.0);
    ui.label(RichText::new(text).size(14.0).strong());
    ui.add_space(2.0);
}

pub fn copy(ui: &mut Ui, text: &str) {
    if ui.small_button("复制").on_hover_text("复制到剪贴板").clicked() {
        ui.ctx().copy_text(text.to_owned());
    }
}

pub fn mono_area(ui: &mut Ui, _id: &str, text: &mut String, rows: usize) {
    let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
    let h = ((rows as f32) * 21.0).clamp(84.0, 420.0);
    let w = ui.available_width();
    egui::Frame::none()
        .stroke(egui::Stroke::new(1.0, pal.flat_border))
        .rounding(egui::Rounding::same(4.0))
        .inner_margin(egui::Margin::same(4.0))
        .show(ui, |ui| {
            ui.add_sized(
                egui::vec2((w - 12.0).max(80.0), h),
                egui::TextEdit::multiline(text)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(f32::INFINITY),
            );
        });
}

pub fn output(ui: &mut Ui, text: &str, rows: usize) {
    if text.is_empty() {
        hint(ui, "（结果为空）");
        return;
    }
    let mut view = text.to_owned();
    let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
    ui.horizontal(|ui| {
        copy(ui, text);
        hint(ui, &format!("{} 字符", text.chars().count()));
    });
    let h = ((rows as f32) * 21.0).clamp(84.0, 420.0);
    let w = ui.available_width();
    egui::Frame::none()
        .stroke(egui::Stroke::new(1.0, pal.flat_border))
        .rounding(egui::Rounding::same(4.0))
        .inner_margin(egui::Margin::same(4.0))
        .show(ui, |ui| {
            ui.add_sized(
                egui::vec2((w - 12.0).max(80.0), h),
                egui::TextEdit::multiline(&mut view)
                    .font(egui::TextStyle::Monospace)
                    .desired_width(f32::INFINITY)
                    .interactive(false),
            );
        });
}

/// 一行「标签 + 值 + 复制按钮」
pub fn kv(ui: &mut Ui, key: &str, value: &str) {
    ui.horizontal(|ui| {
        ui.add_sized(
            [120.0, 18.0],
            egui::Label::new(RichText::new(key).size(12.0).color(Color32::from_gray(140))),
        );
        ui.label(RichText::new(value).monospace().size(13.0));
        copy(ui, value);
    });
}

#[allow(dead_code)]
pub fn card<R>(ui: &mut Ui, add: impl FnOnce(&mut Ui) -> R) -> R {
    let frame = egui::Frame::none()
        .fill(ui.visuals().faint_bg_color)
        .rounding(egui::Rounding::same(8.0))
        .inner_margin(egui::Margin::same(12.0));
    frame.show(ui, |ui| {
        ui.set_width(ui.available_width());
        add(ui)
    })
    .inner
}

/// 结果是否成功：成功绿色，失败红色
pub fn status(ui: &mut Ui, ok: bool, text: &str) {
    let color = if ok {
        Color32::from_rgb(0x1e, 0x8e, 0x3e)
    } else {
        Color32::from_rgb(0xc5, 0x22, 0x1f)
    };
    ui.label(RichText::new(text).size(12.0).color(color));
}