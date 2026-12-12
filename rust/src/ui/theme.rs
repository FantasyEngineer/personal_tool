//! 首页配色与手绘控件。
//!
//! 原版是「白色卡片 + 浅灰页底 + 淡蓝按钮 + 蓝色高亮」的路子，这里按同一套关系重画，
//! 只是把圆角、留白、悬停态统一了，深浅两套主题都从这里取色。

use egui::{Color32, FontId, Response, Sense, Stroke, Ui, Vec2};

pub struct Pal {
    pub page: Color32,
    pub card: Color32,
    pub border: Color32,
    pub text: Color32,
    pub muted: Color32,
    pub title: Color32,
    pub accent: Color32,
    pub btn_bg: Color32,
    pub btn_border: Color32,
    pub btn_hover_bg: Color32,
    pub chip_bg: Color32,
    pub chip_border: Color32,
    pub bar_bg: Color32,
}

fn rgb(v: u32) -> Color32 {
    Color32::from_rgb((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

impl Pal {
    pub fn of(dark: bool) -> Self {
        if dark {
            Self {
                page: rgb(0x16191F),
                card: rgb(0x20242C),
                border: rgb(0x2F3641),
                text: rgb(0xD6DEEA),
                muted: rgb(0x8A96A8),
                title: rgb(0x9DAEC6),
                accent: rgb(0x5AA2FF),
                btn_bg: rgb(0x272C35),
                btn_border: rgb(0x343C48),
                btn_hover_bg: rgb(0x2C3A4E),
                chip_bg: rgb(0x252A33),
                chip_border: rgb(0x363E4B),
                bar_bg: rgb(0x1B1F26),
            }
        } else {
            Self {
                page: rgb(0xF5F7FA),
                card: rgb(0xFFFFFF),
                border: rgb(0xE4EAF2),
                text: rgb(0x33435A),
                muted: rgb(0x8290A5),
                title: rgb(0x53657E),
                accent: rgb(0x1A73E8),
                btn_bg: rgb(0xF8FAFD),
                btn_border: rgb(0xE8EDF5),
                btn_hover_bg: rgb(0xF0F6FF),
                chip_bg: rgb(0xF4F7FC),
                chip_border: rgb(0xDFE7F3),
                bar_bg: rgb(0xFAFBFD),
            }
        }
    }
}

/// 白底圆角卡片：首页的分类块、搜索框、历史面板都是它。
pub fn panel<R>(ui: &mut Ui, pal: &Pal, add: impl FnOnce(&mut Ui) -> R) -> R {
    panel_pad(ui, pal, (14.0, 10.0, 14.0, 12.0), add)
}

/// 同 `panel`，但可指定内边距（左、上、右、下）。搜索框这类矮卡片用它收高度。
pub fn panel_pad<R>(
    ui: &mut Ui,
    pal: &Pal,
    pad: (f32, f32, f32, f32),
    add: impl FnOnce(&mut Ui) -> R,
) -> R {
    let frame = egui::Frame::none()
        .fill(pal.card)
        .stroke(Stroke::new(1.0, pal.border))
        .rounding(egui::Rounding::same(10.0))
        .inner_margin(egui::Margin {
            left: pad.0,
            right: pad.2,
            top: pad.1,
            bottom: pad.3,
        });
    frame
        .show(ui, |ui| {
            ui.set_width(ui.available_width());
            add(ui)
        })
        .inner
}

fn painter_text(ui: &Ui, rect: egui::Rect, text: &str, size: f32, color: Color32) {
    let galley = ui
        .painter()
        .layout_no_wrap(text.to_owned(), FontId::proportional(size), color);
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, color);
}

/// 分类里的工具按钮：固定高度、按列宽自适应，悬停变蓝。
pub fn tool_button(ui: &mut Ui, pal: &Pal, label: &str, w: f32) -> Response {
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 36.0), Sense::click());
    let hovered = resp.hovered();
    let (bg, border, fg) = if hovered {
        (pal.btn_hover_bg, pal.accent, pal.accent)
    } else {
        (pal.btn_bg, pal.btn_border, pal.text)
    };
    ui.painter().rect(rect, 6.0, bg, Stroke::new(1.0, border));
    painter_text(ui, rect, label, 13.0, fg);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

/// 最近使用的小胶囊
pub fn chip(ui: &mut Ui, pal: &Pal, label: &str) -> Response {
    let font = FontId::proportional(12.0);
    let galley = ui
        .painter()
        .layout_no_wrap(label.to_owned(), font, pal.text);
    let w = galley.size().x + 26.0;
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 26.0), Sense::click());
    let hovered = resp.hovered();
    let (bg, border, fg) = if hovered {
        (pal.btn_hover_bg, pal.accent, pal.accent)
    } else {
        (pal.chip_bg, pal.chip_border, pal.text)
    };
    ui.painter().rect(rect, 13.0, bg, Stroke::new(1.0, border));
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, fg);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

/// 历史面板上的「最近使用 / 搜索记录」小标签，选中态带下划线。
pub fn tab(ui: &mut Ui, pal: &Pal, label: &str, active: bool) -> Response {
    let font = FontId::proportional(12.0);
    let galley = ui.painter().layout_no_wrap(
        label.to_owned(),
        font,
        if active { pal.accent } else { pal.muted },
    );
    let (rect, resp) =
        ui.allocate_exact_size(Vec2::new(galley.size().x + 4.0, 22.0), Sense::click());
    let hovered = resp.hovered();
    let color = if active || hovered {
        pal.accent
    } else {
        pal.muted
    };
    let pos = egui::pos2(rect.left() + 2.0, rect.center().y - galley.size().y * 0.5);
    ui.painter().galley(pos, galley, color);
    if active {
        ui.painter().hline(
            egui::Rangef::new(rect.left() + 2.0, rect.right() - 2.0),
            rect.bottom() - 2.0,
            Stroke::new(2.0, pal.accent),
        );
    }
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

/// 右上角的「全部 N ▾」：只是一行小字，点开弹菜单。
pub fn link_menu(ui: &mut Ui, pal: &Pal, label: &str, add: impl FnOnce(&mut Ui)) {
    let resp = ui.add(
        egui::Label::new(egui::RichText::new(label).size(11.0).color(pal.muted))
            .sense(Sense::click()),
    );
    if resp.hovered() {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    let id = ui.make_persistent_id(("link-menu", label));
    if resp.clicked() {
        ui.memory_mut(|m| m.toggle_popup(id));
    }
    egui::popup_below_widget(
        ui,
        id,
        &resp,
        egui::PopupCloseBehavior::CloseOnClickOutside,
        |ui| {
            ui.set_min_width(180.0);
            add(ui);
        },
    );
}

/// 底部状态栏里的小按钮（设置 / 检查更新）
pub fn bar_button(ui: &mut Ui, pal: &Pal, label: &str) -> Response {
    let galley = ui
        .painter()
        .layout_no_wrap(label.to_owned(), FontId::proportional(12.0), pal.text);
    let w = galley.size().x + 20.0;
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 22.0), Sense::click());
    let hovered = resp.hovered();
    let (bg, border, fg) = if hovered {
        (pal.btn_hover_bg, pal.accent, pal.accent)
    } else {
        (pal.card, pal.chip_border, pal.text)
    };
    ui.painter().rect(rect, 5.0, bg, Stroke::new(1.0, border));
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, fg);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}