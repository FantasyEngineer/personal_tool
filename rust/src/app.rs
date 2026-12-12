//! 应用外壳：顶栏、首页（搜索 / 最近使用 / 分类网格）、工具页。

use crate::catalog::{self, Cat, Meta};
use crate::config::{self, Settings};
use crate::fonts;
use crate::tools;
use crate::ui::widgets;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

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
    pins: Vec<tools::pin::PinWin>,
    tray: Option<crate::tray::Tray>,
    hot_flag: Arc<AtomicBool>,
    alert: Option<String>,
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

        // 后台线程轮询全局热键，边沿触发后置标志并唤醒本帧；不依赖 egui 的定时重绘
        let hot_flag = Arc::new(AtomicBool::new(false));
        {
            let ctx = cc.egui_ctx.clone();
            let flag = hot_flag.clone();
            std::thread::spawn(move || {
                let mut prev = false;
                loop {
                    std::thread::sleep(std::time::Duration::from_millis(80));
                    let down = crate::tray::hotkey_down();
                    if down && !prev {
                        flag.store(true, Ordering::SeqCst);
                        ctx.request_repaint();
                    }
                    prev = down;
                }
            });
        }

        let app = Self {
            route: start.map(Route::Tool).unwrap_or(Route::Home),
            search: String::new(),
            recent,
            dark,
            hub: tools::Hub::default(),
            pins: Vec::new(),
            tray: crate::tray::init(),
            hot_flag,
            alert: None,
        };
        app.restyle(&cc.egui_ctx);

        // 调试用：TOOLBOX_PIN=1 启动时贴一张测试图，验证置顶浮窗
        if std::env::var("TOOLBOX_PIN").is_ok() {
            let img = image::RgbaImage::from_fn(360, 220, |x, y| {
                image::Rgba([(x % 256) as u8, (y % 256) as u8, 170, 255])
            });
            tools::pin::request(
                &cc.egui_ctx,
                "贴图测试".to_owned(),
                &image::DynamicImage::ImageRgba8(img),
            );
        }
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
        self.shell(ctx);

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

        // 贴图窗口和提醒弹窗画在最外层
        tools::pin::show(ctx, &mut self.pins);
        self.alert_window(ctx);
    }
}

impl App {
    /// 托盘、全局热键、提醒轮询、关闭到托盘
    fn shell(&mut self, ctx: &egui::Context) {
        // 1) 托盘事件
        if let Some(tray) = &self.tray {
            if let Some(ev) = crate::tray::poll(tray) {
                match ev {
                    crate::tray::TrayEvent::Open => {
                        ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
                        ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                    }
                    crate::tray::TrayEvent::Shot => {
                        ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
                        ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                        self.open("screenshot");
                        self.hub.start_shot(ctx);
                    }
                    crate::tray::TrayEvent::Quit => {
                        ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    }
                }
            }
        }

        // 2) 全局热键 Ctrl+Alt+S：后台线程置标志，本帧消费
        if self.hot_flag.swap(false, Ordering::SeqCst) {
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
            self.open("screenshot");
            self.hub.start_shot(ctx);
        }

        // 3) 关窗时如果托盘还在，就收进托盘而不是退出
        if self.tray.is_some() && ctx.input(|i| i.viewport().close_requested()) {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(false));
        }

        // 4) 提醒事项
        if let Some(title) = self.hub.poll_reminder(ctx) {
            self.alert = Some(title);
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
        }

        // 5) 新贴图请求
        if let Some(pin) = tools::pin::poll(ctx) {
            self.pins.push(pin);
        }
    }

    fn alert_window(&mut self, ctx: &egui::Context) {
        let Some(title) = self.alert.clone() else { return };
        let mut close = false;
        let mut snooze: Option<i64> = None;
        egui::Window::new("提醒")
            .collapsible(false)
            .resizable(false)
            .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
            .show(ctx, |ui| {
                ui.add_space(4.0);
                ui.label(egui::RichText::new(title).size(18.0).strong());
                ui.add_space(2.0);
                widgets::hint(ui, "关掉这一条就不会再重复响");
                ui.add_space(10.0);
                ui.horizontal(|ui| {
                    if ui.button("知道了").clicked() {
                        close = true;
                    }
                    for m in [5i64, 10, 30] {
                        if ui.button(format!("{m} 分钟后再说")).clicked() {
                            snooze = Some(m);
                            close = true;
                        }
                    }
                });
            });
        if let Some(m) = snooze {
            self.hub.snooze_reminder(m);
        }
        if close {
            self.alert = None;
        }
    }
}