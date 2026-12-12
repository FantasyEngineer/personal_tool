//! 应用外壳：顶栏、首页（搜索 / 最近使用 / 分类网格）、工具页。

use crate::catalog::{self, Cat, Meta};
use crate::config::{self, Settings};
use crate::fonts;
use crate::tools;
use crate::ui::widgets;

#[derive(Clone, PartialEq, Eq)]
enum Route {
    Home,
    Tool(&'static str),
}

pub struct App {
    route: Route,
    search: String,
    recent: Vec<String>,
    dark: bool,
    hub: tools::Hub,
}

impl App {
    pub fn new(cc: &eframe::CreationContext<'_>) -> Self {
        fonts::install(&cc.egui_ctx);

        let settings = config::load();
        let dark = settings.dark.unwrap_or(false);
        let recent = settings.recent.clone();

        // 便于调试/截图：TOOLBOX_OPEN=screenshot 直接开某个工具
        let start = std::env::var("TOOLBOX_OPEN")
            .ok()
            .and_then(|v| catalog::TOOLS.iter().find(|m| m.id == v.trim()).map(|m| m.id));

        let app = Self {
            route: start.map(Route::Tool).unwrap_or(Route::Home),
            search: String::new(),
            recent,
            dark,
            hub: tools::Hub::default(),
        };
        app.restyle(&cc.egui_ctx);
        app
    }

    fn restyle(&self, ctx: &egui::Context) {
        let mut style = (*ctx.style()).clone();
        style.visuals = if self.dark {
            egui::Visuals::dark()
        } else {
            egui::Visuals::light()
        };
        style.spacing.item_spacing = egui::vec2(10.0, 8.0);
        style.spacing.button_padding = egui::vec2(10.0, 6.0);
        style.spacing.interact_size.y = 26.0;
        ctx.set_style(style);
    }

    fn persist(&self) {
        config::save(&Settings {
            recent: self.recent.clone(),
            dark: Some(self.dark),
        });
    }

    fn open(&mut self, id: &'static str) {
        self.recent.retain(|x| x != id);
        self.recent.insert(0, id.to_owned());
        self.recent.truncate(12);
        self.persist();
        self.route = Route::Tool(id);
    }

    fn home(&mut self, ui: &mut egui::Ui) {
        let mut open: Option<&'static str> = None;

        ui.add_space(4.0);
        ui.horizontal(|ui| {
            ui.label(egui::RichText::new("系统工具箱").size(24.0).strong());
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.button(if self.dark { "浅色" } else { "深色" }).clicked() {
                    self.dark = !self.dark;
                    self.persist();
                }
            });
        });
        widgets::hint(ui, "全部本地运行，不联网、不上传");
        ui.add_space(10.0);

        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.search)
                    .hint_text("搜索工具：json / 时间戳 / 二维码 / yanse …")
                    .desired_width(ui.available_width() - 70.0),
            );
            if ui.button("清空").clicked() {
                self.search.clear();
            }
        });
        ui.add_space(8.0);

        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .show(ui, |ui| {
                if self.search.trim().is_empty() && !self.recent.is_empty() {
                    widgets::section(ui, "最近使用");
                    ui.horizontal_wrapped(|ui| {
                        let ids = self.recent.clone();
                        for id in ids {
                            if let Some(meta) = catalog::find(&id) {
                                if ui
                                    .add_sized(
                                        [150.0, 34.0],
                                        egui::Button::new(egui::RichText::new(meta.name).size(13.0)),
                                    )
                                    .on_hover_text(meta.tip)
                                    .clicked()
                                {
                                    open = Some(meta.id);
                                }
                            }
                        }
                    });
                    ui.add_space(8.0);
                }

                for cat in Cat::ALL {
                    let list: Vec<&Meta> = catalog::TOOLS
                        .iter()
                        .filter(|m| m.cat == cat && catalog::matches(m, &self.search))
                        .collect();
                    if list.is_empty() {
                        continue;
                    }
                    widgets::section(ui, cat.name());
                    ui.horizontal_wrapped(|ui| {
                        ui.spacing_mut().item_spacing = egui::vec2(10.0, 10.0);
                        for meta in list {
                            let button = egui::Button::new(
                                egui::RichText::new(meta.name).size(14.0),
                            )
                            .min_size(egui::vec2(164.0, 52.0));
                            if ui.add(button).on_hover_text(meta.tip).clicked() {
                                open = Some(meta.id);
                            }
                        }
                    });
                    ui.add_space(4.0);
                }

                if catalog::TOOLS
                    .iter()
                    .all(|m| !catalog::matches(m, &self.search))
                {
                    ui.add_space(20.0);
                    widgets::hint(ui, "没有匹配的工具，换个关键词试试");
                }

                ui.add_space(16.0);
                widgets::hint(
                    ui,
                    "Rust + egui 重写版 · 单二进制 · 无 Python 运行时 · OCR 用系统引擎",
                );
            });

        if let Some(id) = open {
            self.open(id);
        }
    }

    fn tool_page(&mut self, ui: &mut egui::Ui, ctx: &egui::Context, id: &'static str) {
        let meta = catalog::find(id);
        ui.horizontal(|ui| {
            if ui.button("← 返回").clicked() {
                self.route = Route::Home;
            }
            ui.add_space(4.0);
            ui.label(egui::RichText::new(catalog::name_of(id)).size(20.0).strong());
            if let Some(meta) = meta {
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    widgets::hint(ui, meta.tip);
                });
            }
        });
        ui.separator();

        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .show(ui, |ui| {
                self.hub.show(id, ui, ctx);
            });
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        egui::CentralPanel::default()
            .frame(
                egui::Frame::none()
                    .fill(ctx.style().visuals.panel_fill)
                    .inner_margin(egui::Margin::symmetric(18.0, 14.0)),
            )
            .show(ctx, |ui| match self.route.clone() {
                Route::Home => self.home(ui),
                Route::Tool(id) => self.tool_page(ui, ctx, id),
            });
    }
}