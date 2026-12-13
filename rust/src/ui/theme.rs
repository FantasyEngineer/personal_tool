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
    /// 工具页内容区的 1px 边框（原版 QTabWidget::pane #E0E0E0）
    pub pane: Color32,
    /// 工具页里的平按钮：底 #F0F0F0、边 #D0D0D0、字 #333333
    pub flat_bg: Color32,
    pub flat_border: Color32,
    pub flat_hover: Color32,
    pub ink: Color32,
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
                pane: rgb(0x2F3641),
                flat_bg: rgb(0x272C35),
                flat_border: rgb(0x39414E),
                flat_hover: rgb(0x323A46),
                ink: rgb(0xD6DEEA),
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
                pane: rgb(0xE0E0E0),
                flat_bg: rgb(0xF0F0F0),
                flat_border: rgb(0xD0D0D0),
                flat_hover: rgb(0xE0E0E0),
                ink: rgb(0x333333),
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
/// 带 1px 边框的单行输入框（原版 QLineEdit：高 28、边 #D0D0D0、圆角 4）。
pub fn field(ui: &mut Ui, pal: &Pal, text: &mut String, w: f32, hint: &str) -> Response {
    let mut out: Option<Response> = None;
    egui::Frame::none()
        .fill(if ui.visuals().dark_mode {
            Color32::from_rgb(0x1A, 0x1E, 0x25)
        } else {
            Color32::WHITE
        })
        .stroke(Stroke::new(1.0, pal.flat_border))
        .rounding(egui::Rounding::same(4.0))
        .inner_margin(egui::Margin {
            left: 7.0,
            right: 7.0,
            top: 4.0,
            bottom: 4.0,
        })
        .show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 0.0;
            out = Some(ui.add_sized(
                Vec2::new((w - 16.0).max(40.0), 18.0),
                egui::TextEdit::singleline(text)
                    .frame(false)
                    .desired_width(f32::INFINITY)
                    .hint_text(hint),
            ));
        });
    out.unwrap_or_else(|| ui.allocate_response(Vec2::ZERO, Sense::hover()))
}

/// 密码输入框（把内容打成圆点），外观与 field 一致
pub fn pass_field(ui: &mut Ui, pal: &Pal, text: &mut String, w: f32, hint: &str) -> Response {
    let mut out: Option<Response> = None;
    egui::Frame::none()
        .fill(if ui.visuals().dark_mode {
            Color32::from_rgb(0x1A, 0x1E, 0x25)
        } else {
            Color32::WHITE
        })
        .stroke(Stroke::new(1.0, pal.flat_border))
        .rounding(egui::Rounding::same(4.0))
        .inner_margin(egui::Margin {
            left: 7.0,
            right: 7.0,
            top: 4.0,
            bottom: 4.0,
        })
        .show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 0.0;
            out = Some(ui.add_sized(
                Vec2::new((w - 16.0).max(40.0), 18.0),
                egui::TextEdit::singleline(text)
                    .frame(false)
                    .password(true)
                    .desired_width(f32::INFINITY)
                    .hint_text(hint),
            ));
        });
    out.unwrap_or_else(|| ui.allocate_response(Vec2::ZERO, Sense::hover()))
}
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

// ---------------- 工具页（二级页面）控件 ----------------

/// 工具页里的平按钮：高 28、圆角 4、灰底灰边，悬停蓝边蓝字（对应原版 QPushButton）。
pub fn flat_button(ui: &mut Ui, pal: &Pal, label: &str) -> Response {
    let galley = ui
        .painter()
        .layout_no_wrap(label.to_owned(), FontId::proportional(12.0), pal.ink);
    let w = galley.size().x + 20.0;
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 28.0), Sense::click());
    let hovered = resp.hovered();
    let (bg, border, fg) = if hovered {
        (pal.flat_hover, pal.accent, pal.accent)
    } else {
        (pal.flat_bg, pal.flat_border, pal.ink)
    };
    ui.painter().rect(rect, 4.0, bg, Stroke::new(1.0, border));
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, fg);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

/// 主按钮（原版「格式化」那种蓝底白字，最小 70×28）。
pub fn primary_button(ui: &mut Ui, pal: &Pal, label: &str, min_w: f32) -> Response {
    let galley =
        ui.painter()
            .layout_no_wrap(label.to_owned(), FontId::proportional(12.0), Color32::WHITE);
    let w = (galley.size().x + 24.0).max(min_w);
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 28.0), Sense::click());
    let hovered = resp.hovered();
    let bg = if hovered {
        Color32::from_rgb(0x15, 0x57, 0xB0)
    } else {
        pal.accent
    };
    ui.painter().rect(rect, 4.0, bg, Stroke::NONE);
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, Color32::WHITE);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

/// 绿色主按钮（原版「解码」那种 #34A853）。
pub fn success_button(ui: &mut Ui, pal: &Pal, label: &str, min_w: f32) -> Response {
    let galley =
        ui.painter()
            .layout_no_wrap(label.to_owned(), FontId::proportional(12.0), Color32::WHITE);
    let w = (galley.size().x + 24.0).max(min_w);
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 28.0), Sense::click());
    let hovered = resp.hovered();
    let bg = if hovered {
        Color32::from_rgb(0x2D, 0x8E, 0x47)
    } else {
        Color32::from_rgb(0x34, 0xA8, 0x53)
    };
    ui.painter().rect(rect, 4.0, bg, Stroke::NONE);
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, Color32::WHITE);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    let _ = pal;
    resp
}

/// 可切换的模式按钮（原版「文本哈希 / 文件哈希」那种）：选中蓝底白字。
pub fn mode_button(ui: &mut Ui, pal: &Pal, label: &str, checked: bool, w: f32) -> Response {
    let galley = ui.painter().layout_no_wrap(
        label.to_owned(),
        FontId::proportional(12.0),
        if checked { Color32::WHITE } else { pal.ink },
    );
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 30.0), Sense::click());
    let hovered = resp.hovered();
    let (bg, border, fg) = if checked {
        (pal.accent, pal.accent, Color32::WHITE)
    } else if hovered {
        (pal.flat_hover, pal.flat_border, pal.accent)
    } else {
        (pal.flat_bg, pal.flat_border, pal.ink)
    };
    ui.painter().rect(rect, 4.0, bg, Stroke::new(1.0, border));
    let pos = rect.center() - galley.size() * 0.5;
    ui.painter().galley(pos, galley, fg);
    if hovered {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    resp
}

use std::sync::atomic::{AtomicU32, Ordering};

static BODY_H: AtomicU32 = AtomicU32::new(0);

/// 工具页内容区的可用高度（由 app::tool_page 每帧写入，避免在 ScrollArea 里量不到）。
pub fn set_body_height(h: f32) {
    BODY_H.store(h.max(0.0) as u32, Ordering::Relaxed);
}

pub fn body_height() -> f32 {
    match BODY_H.load(Ordering::Relaxed) {
        0 => 420.0,
        v => v as f32,
    }
}

/// 页面底部的子工具标签（原版 QTabWidget 放 South 的效果）。
pub fn bottom_tabs(ui: &mut Ui, pal: &Pal, labels: &[&str], selected: &mut usize) {
    // 照原版贴到内容区底部：先吃掉剩余高度
    let rest = body_height() - ui.min_rect().height() - 32.0;
    if rest > 0.0 {
        ui.add_space(rest);
    } else {
        ui.add_space(6.0);
    }
    ui.horizontal(|ui| {
        ui.spacing_mut().item_spacing.x = 3.0;
        for (i, label) in labels.iter().enumerate() {
            let (resp, _) = page_tab(ui, pal, label, *selected == i, false);
            if resp.clicked() {
                *selected = i;
            }
        }
    });
}

/// 底部标签：选中白底蓝字，未选中浅灰底灰字，带 × 关闭。
/// 返回 (标签响应, 是否点了 ×)
pub fn page_tab(ui: &mut Ui, pal: &Pal, label: &str, active: bool, closable: bool) -> (Response, bool) {
    let font = FontId::proportional(12.0);
    let galley = ui.painter().layout_no_wrap(label.to_owned(), font, pal.ink);
    let close_w = if closable { 16.0 } else { 0.0 };
    let w = galley.size().x + 24.0 + close_w;
    let (rect, resp) = ui.allocate_exact_size(Vec2::new(w, 26.0), Sense::click());

    let (bg, border) = if active {
        (pal.card, pal.pane)
    } else {
        (pal.chip_bg, pal.pane)
    };
    let color = if active || resp.hovered() {
        pal.accent
    } else {
        pal.muted
    };
    ui.painter().rect(rect, 4.0, bg, Stroke::new(1.0, border));
    if active {
        // 选中态：把下边那截边框盖掉，视觉上和内容区连成一片
        ui.painter().hline(
            egui::Rangef::new(rect.left() + 1.0, rect.right() - 1.0),
            rect.bottom() - 1.0,
            Stroke::new(1.0, pal.card),
        );
    }
    let pos = egui::pos2(rect.left() + 10.0, rect.center().y - galley.size().y * 0.5);
    ui.painter().galley(pos, galley, color);

    let mut closed = false;
    if closable {
        let x_rect = egui::Rect::from_center_size(
            egui::pos2(rect.right() - 11.0, rect.center().y),
            egui::vec2(14.0, 14.0),
        );
        let x_resp = ui.interact(x_rect, ui.id().with(("tab-x", label)), Sense::click());
        let xc = if x_resp.hovered() {
            Color32::from_rgb(0xD0, 0x3A, 0x2F)
        } else {
            pal.muted
        };
        let c = x_rect.center();
        let s = 3.0;
        ui.painter().line_segment(
            [
                egui::pos2(c.x - s, c.y - s),
                egui::pos2(c.x + s, c.y + s),
            ],
            Stroke::new(1.2, xc),
        );
        ui.painter().line_segment(
            [
                egui::pos2(c.x - s, c.y + s),
                egui::pos2(c.x + s, c.y - s),
            ],
            Stroke::new(1.2, xc),
        );
        closed = x_resp.clicked();
    }

    if resp.hovered() && !active {
        ui.ctx().set_cursor_icon(egui::CursorIcon::PointingHand);
    }
    (resp, closed)
}