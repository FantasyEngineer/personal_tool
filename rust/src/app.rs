//! 应用外壳：首页（搜索 / 分类网格）、工具页、底部状态栏、设置窗口。

use crate::catalog::{self, Cat, Meta};
use crate::config::{self, Settings};
use crate::fonts;
use crate::platform::{self, SysStat};
use crate::tools;
use crate::tools::updater;
use crate::ui::theme::{self, Pal};
use crate::ui::widgets;
use std::sync::{Arc, Mutex};

#[derive(Clone, PartialEq, Eq)]
enum Route {
    Home,
    Tool(&'static str),
}

/// 检查更新的异步结果槽
type UpdSlot = Arc<Mutex<Option<Result<updater::Remote, String>>>>;

pub struct App {
    route: Route,
    search: String,
    recent: Vec<String>,
    /// 搜索过 / 打开过的关键词，历史面板第二页
    searches: Vec<String>,
    /// 0=最近使用 1=搜索记录
    hist: u8,
    dark: bool,
    hub: tools::Hub,
    pins: Vec<tools::pin::PinWin>,
    tray: Option<crate::tray::Tray>,
    alert: Option<String>,
    /// true=普通提示（只有一个「知道了」），false=提醒事项（带稍后）
    alert_toast: bool,

    // 底部栏
    sys: SysStat,
    sys_at: std::time::Instant,
    ip: String,
    ip_copied_at: Option<std::time::Instant>,

    // 更新
    upd_slot: UpdSlot,
    upd_busy: bool,
    upd_msg: String,

    // 设置
    show_settings: bool,
    autostart: bool,
}

impl App {
    pub fn new(cc: &eframe::CreationContext<'_>) -> Self {
        fonts::install(&cc.egui_ctx);

        let settings = config::load();
        let dark = settings.dark.unwrap_or(false);
        let mut recent = settings.recent.clone();
        recent.truncate(24);
        let searches = settings.searches.clone();

        // 便于调试/截图：TOOLBOX_OPEN=screenshot 直接开某个工具
        let start = std::env::var("TOOLBOX_OPEN")
            .ok()
            .and_then(|v| catalog::TOOLS.iter().find(|m| m.id == v.trim()).map(|m| m.id));

        // 后台线程轮询全局热键，命中就投进托盘事件队列（窗口隐藏时也会先把窗口叫回来）
        {
            let ctx = cc.egui_ctx.clone();
            std::thread::spawn(move || loop {
                std::thread::sleep(std::time::Duration::from_millis(80));
                if let Some(ev) = crate::tray::hotkey_scan() {
                    crate::tray::push(ev);
                }
                ctx.request_repaint_after(std::time::Duration::from_millis(500));
            });
        }

        let mut app = Self {
            route: start.map(Route::Tool).unwrap_or(Route::Home),
            search: String::new(),
            recent,
            searches,
            hist: 0,
            dark,
            hub: tools::Hub::default(),
            pins: Vec::new(),
            tray: None,
            alert: None,
            alert_toast: false,
            sys: SysStat::default(),
            sys_at: std::time::Instant::now() - std::time::Duration::from_secs(5),
            ip: platform::local_ip().unwrap_or_else(|| "未联网".to_owned()),
            ip_copied_at: None,
            upd_slot: Arc::new(Mutex::new(None)),
            upd_busy: false,
            upd_msg: String::new(),
            show_settings: false,
            autostart: autostart_on(),
        };
        app.restyle(&cc.egui_ctx);
        app.tray = crate::tray::init(&cc.egui_ctx);
        crate::ipc::set_ctx(&cc.egui_ctx);

        // 调试用：TOOLBOX_SHOT=1 启动即拉起截图遮罩
        if std::env::var("TOOLBOX_SHOT").is_ok() {
            app.hub.start_shot(&cc.egui_ctx);
        }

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
        let pal = Pal::of(self.dark);
        let mut style = (*ctx.style()).clone();
        style.visuals = if self.dark {
            egui::Visuals::dark()
        } else {
            egui::Visuals::light()
        };
        style.visuals.panel_fill = pal.page;
        style.visuals.window_fill = pal.card;
        style.visuals.extreme_bg_color = if self.dark {
            egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
        } else {
            egui::Color32::from_rgb(0xFF, 0xFF, 0xFF)
        };
        style.visuals.widgets.noninteractive.bg_stroke =
            egui::Stroke::new(1.0, pal.border);
        style.spacing.item_spacing = egui::vec2(10.0, 8.0);
        style.spacing.button_padding = egui::vec2(10.0, 6.0);
        style.spacing.interact_size.y = 26.0;
        ctx.set_style(style);
    }

    fn persist(&self) {
        config::save(&Settings {
            recent: self.recent.clone(),
            searches: self.searches.clone(),
            dark: Some(self.dark),
        });
    }

    fn open(&mut self, id: &'static str) {
        self.recent.retain(|x| x != id);
        self.recent.insert(0, id.to_owned());
        self.recent.truncate(24);
        self.remember_search();
        self.persist();
        self.route = Route::Tool(id);
    }

    /// 点工具：截图/长截图不进页面，直接拉起遮罩（和原版一致）
    fn activate(&mut self, id: &'static str, ctx: &egui::Context) {
        match id {
            "screenshot" => {
                self.remember(id);
                self.hub.start_shot(ctx);
            }
            "longshot" => {
                self.remember(id);
                self.hub.start_long_shot(ctx);
            }
            _ => self.open(id),
        }
    }

    fn remember(&mut self, id: &str) {
        self.recent.retain(|x| x != id);
        self.recent.insert(0, id.to_owned());
        self.recent.truncate(24);
        self.remember_search();
        self.persist();
    }

    /// 带搜索词点开工具时，把这次关键词收进「搜索记录」
    fn remember_search(&mut self) {
        let q = self.search.trim().to_owned();
        if q.is_empty() {
            return;
        }
        self.searches.retain(|x| x != &q);
        self.searches.insert(0, q);
        self.searches.truncate(24);
    }

    fn home(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let pal = Pal::of(self.dark);
        let mut pick: Option<&'static str> = None;
        let mut submit = false;

        // ---- 搜索框 ----
        theme::panel_pad(ui, &pal, (14.0, 8.0, 14.0, 8.0), |ui| {
            ui.horizontal(|ui| {
                let right = if self.search.is_empty() { 0.0 } else { 26.0 };
                let width = (ui.available_width() - right).max(120.0);
                let te = ui.add(
                    egui::TextEdit::singleline(&mut self.search)
                        .frame(false)
                        .font(egui::FontId::proportional(13.0))
                        .margin(egui::vec2(2.0, 5.0))
                        .hint_text(
                            egui::RichText::new("搜索工具、功能或拼音 · 唯一结果按 Enter 打开")
                                .size(13.0)
                                .color(pal.muted),
                        )
                        .desired_width(width)
                        .text_color(pal.text),
                );
                if (te.has_focus() || te.lost_focus())
                    && ui.input(|i| i.key_pressed(egui::Key::Enter))
                {
                    submit = true;
                }
                if !self.search.is_empty() {
                    if ui
                        .add(egui::Button::new(egui::RichText::new("×").size(14.0)).frame(false))
                        .on_hover_text("清空")
                        .clicked()
                    {
                        self.search.clear();
                    }
                }
            });
        });

        ui.add_space(10.0);

        // ---- 最近使用 / 搜索记录 ----
        theme::panel_pad(ui, &pal, (14.0, 8.0, 14.0, 10.0), |ui| {
            ui.horizontal(|ui| {
                if theme::tab(ui, &pal, "最近使用", self.hist == 0).clicked() {
                    self.hist = 0;
                }
                ui.add_space(4.0);
                if theme::tab(ui, &pal, "搜索记录", self.hist == 1).clicked() {
                    self.hist = 1;
                }

                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let total = if self.hist == 0 {
                        self.recent.len()
                    } else {
                        self.searches.len()
                    };
                    if total > 0 {
                        let label = format!("全部 {total}");
                        theme::link_menu(ui, &pal, &label, |ui| {
                            let items: Vec<String> = if self.hist == 0 {
                                self.recent
                                    .iter()
                                    .map(|id| catalog::name_of(id).to_owned())
                                    .collect()
                            } else {
                                self.searches.clone()
                            };
                            for (i, item) in items.iter().enumerate() {
                                if ui.button(item).clicked() {
                                    if self.hist == 0 {
                                        if let Some(meta) = catalog::find(&self.recent[i]) {
                                            pick = Some(meta.id);
                                        }
                                    } else {
                                        self.search = item.clone();
                                    }
                                }
                            }
                            ui.separator();
                            if ui.button("清空记录").clicked() {
                                if self.hist == 0 {
                                    self.recent.clear();
                                } else {
                                    self.searches.clear();
                                }
                            }
                        });
                    }
                });
            });

            ui.add_space(8.0);

            let recent_ids = self.recent.clone();
            let searches = self.searches.clone();
            let empty = if self.hist == 0 {
                recent_ids.is_empty()
            } else {
                searches.is_empty()
            };
            if empty {
                widgets::hint(
                    ui,
                    if self.hist == 0 {
                        "用过的工具会出现在这里"
                    } else {
                        "搜过的关键词会出现在这里"
                    },
                );
            } else {
                ui.horizontal_wrapped(|ui| {
                    ui.spacing_mut().item_spacing = egui::vec2(6.0, 6.0);
                    if self.hist == 0 {
                        for id in &recent_ids {
                            if let Some(meta) = catalog::find(id) {
                                if theme::chip(ui, &pal, meta.name).clicked() {
                                    pick = Some(meta.id);
                                }
                            }
                        }
                    } else {
                        for kw in &searches {
                            if theme::chip(ui, &pal, kw).clicked() {
                                self.search = kw.clone();
                            }
                        }
                    }
                });
            }
        });

        ui.add_space(10.0);

        // ---- 分类卡片 ----
        let mut shown = 0usize;
        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .show(ui, |ui| {
                for cat in Cat::ALL {
                    let list: Vec<&Meta> = catalog::listed()
                        .filter(|m| m.cat == cat && catalog::matches(m, &self.search))
                        .collect();
                    if list.is_empty() {
                        continue;
                    }
                    shown += list.len();

                    theme::panel(ui, &pal, |ui| {
                        ui.label(
                            egui::RichText::new(cat.name())
                                .size(12.5)
                                .strong()
                                .color(pal.title),
                        );
                        ui.add_space(8.0);

                        let gap = 8.0;
                        let avail = ui.available_width();
                        let cols = (((avail + gap) / (96.0 + gap)).floor() as usize).max(1);
                        let cell =
                            (avail - gap * (cols - 1) as f32) / cols as f32;
                        for (row, chunk) in list.chunks(cols).enumerate() {
                            if row > 0 {
                                ui.add_space(gap);
                            }
                            ui.horizontal(|ui| {
                                ui.spacing_mut().item_spacing.x = gap;
                                for meta in chunk {
                                    if theme::tool_button(ui, &pal, meta.name, cell)
                                        .on_hover_text(meta.tip)
                                        .clicked()
                                    {
                                        pick = Some(meta.id);
                                    }
                                }
                            });
                        }
                    });
                    ui.add_space(10.0);
                }

                if shown == 0 {
                    theme::panel(ui, &pal, |ui| {
                        widgets::hint(ui, "没有匹配的工具，换个关键词试试");
                    });
                }
                ui.add_space(4.0);
            });

        // Enter 只开唯一结果（和原版一致）
        if submit {
            let hits: Vec<&Meta> = catalog::listed()
                .filter(|m| catalog::matches(m, &self.search))
                .collect();
            if hits.len() == 1 {
                pick = Some(hits[0].id);
            }
        }

        if let Some(id) = pick {
            self.activate(id, ctx);
        }
    }

    fn tool_page(&mut self, ui: &mut egui::Ui, ctx: &egui::Context, id: &'static str) {
        let pal = Pal::of(self.dark);
        let meta = catalog::find(id);

        let frame = egui::Frame::none()
            .fill(pal.card)
            .stroke(egui::Stroke::new(1.0, pal.border))
            .rounding(egui::Rounding::same(10.0))
            .inner_margin(egui::Margin::symmetric(16.0, 14.0));

        frame.show(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.set_min_height(ui.available_height());

            ui.horizontal(|ui| {
                if theme::bar_button(ui, &pal, "← 返回").clicked() {
                    self.route = Route::Home;
                }
                ui.add_space(6.0);
                ui.label(
                    egui::RichText::new(catalog::name_of(id))
                        .size(17.0)
                        .strong()
                        .color(pal.text),
                );
                if let Some(meta) = meta {
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        widgets::hint(ui, meta.tip);
                    });
                }
            });

            ui.add_space(8.0);
            ui.separator();
            ui.add_space(6.0);

            egui::ScrollArea::vertical()
                .auto_shrink([false, false])
                .show(ui, |ui| {
                    self.hub.show(id, ui, ctx);
                });
        });
    }

    // ---------------- 底部状态栏 ----------------

    fn refresh_sys(&mut self) {
        if self.sys_at.elapsed() >= std::time::Duration::from_millis(900) {
            self.sys = platform::sys_stat();
            self.sys_at = std::time::Instant::now();
            if self.ip == "未联网" || self.ip.is_empty() {
                if let Some(ip) = platform::local_ip() {
                    self.ip = ip;
                }
            }
        }
    }

    fn bottom_bar(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let pal = Pal::of(self.dark);
        self.refresh_sys();
        ctx.request_repaint_after(std::time::Duration::from_secs(1));

        let gb = |b: u64| b as f64 / 1024.0 / 1024.0 / 1024.0;
        let mem_pct = if self.sys.mem_total > 0 {
            self.sys.mem_used as f32 / self.sys.mem_total as f32 * 100.0
        } else {
            0.0
        };

        // 顶边细线，和页面分开
        let rect = ui.max_rect();
        ui.painter().hline(
            rect.x_range(),
            rect.top(),
            egui::Stroke::new(1.0, pal.border),
        );

        ui.add_space(2.0);
        ui.horizontal(|ui| {
            let small = |t: String| {
                egui::RichText::new(t)
                    .size(12.0)
                    .color(pal.muted)
            };

            // CPU
            let cpu = ui
                .add(
                    egui::Label::new(small(format!("CPU {:.0}%", self.sys.cpu)))
                        .sense(egui::Sense::click()),
                )
                .on_hover_text("点击打开任务管理器");
            if cpu.clicked() {
                let _ = std::process::Command::new("taskmgr").spawn();
            }

            ui.add_space(6.0);

            // 内存
            let mem = ui
                .add(
                    egui::Label::new(small(format!(
                        "内存 {:.1} / {:.1} GB ({:.0}%)",
                        gb(self.sys.mem_used),
                        gb(self.sys.mem_total),
                        mem_pct
                    )))
                    .sense(egui::Sense::click()),
                )
                .on_hover_text("点击打开任务管理器");
            if mem.clicked() {
                let _ = std::process::Command::new("taskmgr").spawn();
            }

            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                // 检查更新
                if theme::bar_button(ui, &pal, "检查更新")
                    .on_hover_text("比对线上的 version.json")
                    .clicked()
                    && !self.upd_busy
                {
                    self.check_update(ctx);
                }
                ui.add_space(4.0);
                // 设置
                if theme::bar_button(ui, &pal, "设置").clicked() {
                    self.show_settings = true;
                }
                ui.add_space(6.0);
                // IP
                let label = if self
                    .ip_copied_at
                    .map(|t| t.elapsed().as_secs() < 2)
                    .unwrap_or(false)
                {
                    "已复制 IP".to_owned()
                } else {
                    format!("IP: {}", self.ip)
                };
                let ip = ui
                    .add(
                        egui::Label::new(
                            egui::RichText::new(label).size(12.0).color(pal.muted),
                        )
                        .sense(egui::Sense::click()),
                    )
                    .on_hover_text("点击复制本机内网 IP");
                if ip.clicked() {
                    ctx.copy_text(self.ip.clone());
                    self.ip_copied_at = Some(std::time::Instant::now());
                    ctx.request_repaint();
                }

                if !self.upd_msg.is_empty() {
                    ui.add_space(6.0);
                    widgets::hint(ui, &self.upd_msg);
                }
            });
        });
    }

    // ---------------- 检查更新 ----------------

    fn check_update(&mut self, ctx: &egui::Context) {
        if self.upd_busy {
            return;
        }
        self.upd_busy = true;
        self.upd_msg = "检查中…".to_owned();
        let slot = self.upd_slot.clone();
        let ctx = ctx.clone();
        std::thread::spawn(move || {
            let res = updater::fetch_remote();
            if let Ok(mut g) = slot.lock() {
                *g = Some(res);
            }
            ctx.request_repaint();
        });
    }

    fn poll_update(&mut self, ctx: &egui::Context) {
        let res = self.upd_slot.lock().ok().and_then(|mut g| g.take());
        let Some(res) = res else { return };
        self.upd_busy = false;
        match res {
            Ok(r) => {
                if updater::is_newer(&r.version, updater::local_version()) {
                    self.upd_msg = format!("有新版本 {}", r.version);
                    self.alert = Some(format!(
                        "有新版本 {}（本地 {}）\n{}\n发布页已在检查更新里，可直接打开",
                        r.version,
                        updater::local_version(),
                        if r.notes.is_empty() { "无更新说明" } else { r.notes.trim() }
                    ));
                    updater::open_release_page();
                } else {
                    self.upd_msg = format!("已是最新 {}", updater::local_version());
                }
            }
            Err(e) => {
                self.upd_msg = format!("检查失败：{e}");
            }
        }
        ctx.request_repaint();
    }

    // ---------------- 设置窗口 ----------------

    fn settings_window(&mut self, ctx: &egui::Context) {
        if !self.show_settings {
            return;
        }
        let mut open = true;
        let frame = egui::Frame::window(&ctx.style())
            .fill(Pal::of(self.dark).card)
            .rounding(10.0)
            .inner_margin(egui::Margin::same(16.0));
        egui::Window::new("设置")
            .open(&mut open)
            .collapsible(false)
            .resizable(false)
            .frame(frame)
            .default_width(460.0)
            .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
            .show(ctx, |ui| {
                widgets::section(ui, "外观");
                ui.horizontal(|ui| {
                    if ui.selectable_label(!self.dark, "浅色").clicked() && self.dark {
                        self.dark = false;
                        self.persist();
                        self.restyle(ctx);
                    }
                    if ui.selectable_label(self.dark, "深色").clicked() && !self.dark {
                        self.dark = true;
                        self.persist();
                        self.restyle(ctx);
                    }
                });

                ui.add_space(8.0);
                widgets::section(ui, "启动与窗口");
                let mut auto = self.autostart;
                if ui.checkbox(&mut auto, "开机自启（当前用户）").changed() {
                    set_autostart(auto);
                    self.autostart = autostart_on();
                }
                widgets::hint(ui, "关闭主窗口时收进托盘，托盘菜单里可以退出");

                ui.add_space(8.0);
                widgets::section(ui, "文件位置");
                ui.horizontal(|ui| {
                    if ui.button("打开配置目录").clicked() {
                        if let Some(dir) = config::dir() {
                            let _ = std::process::Command::new("explorer").arg(dir).spawn();
                        }
                    }
                    if ui.button("打开程序所在目录").clicked() {
                        if let Ok(exe) = std::env::current_exe() {
                            if let Some(d) = exe.parent() {
                                let _ = std::process::Command::new("explorer").arg(d).spawn();
                            }
                        }
                    }
                });

                ui.add_space(8.0);
                widgets::section(ui, "快捷键");
                for (k, v) in [
                    ("Ctrl+Alt+S", "截图（框选后 Enter 复制、Ctrl+S 保存、Ctrl+T 贴图）"),
                    ("Ctrl+Alt+Shift+S", "框完直接复制到剪贴板"),
                    ("Ctrl+Alt+L", "长截图（框选后自动滚动拼接）"),
                    ("Ctrl+Alt+V", "把剪贴板里的图片贴到桌面"),
                    ("Ctrl+Alt+H", "隐藏 / 显示全部贴图"),
                ] {
                    widgets::kv(ui, k, v);
                }

                ui.add_space(8.0);
                widgets::section(ui, "关于");
                widgets::kv(ui, "版本", updater::local_version());
                widgets::kv(ui, "运行环境", "Rust + egui · 单文件 · 无 Python 依赖");
                ui.horizontal(|ui| {
                    if ui.button("源码仓库").clicked() {
                        let _ = std::process::Command::new("cmd")
                            .args([
                                "/C",
                                "start",
                                "",
                                "https://gitee.com/jimmy_hou/personal_tool",
                            ])
                            .spawn();
                    }
                    if ui.add_enabled(!self.upd_busy, egui::Button::new("检查更新")).clicked() {
                        self.check_update(ctx);
                    }
                });
                if !self.upd_msg.is_empty() {
                    widgets::hint(ui, &self.upd_msg);
                }

                ui.add_space(10.0);
                ui.separator();
                ui.add_space(6.0);
                ui.horizontal(|ui| {
                    if ui.button("退出程序").clicked() {
                        let _ = self.tray.take();
                        crate::platform::exit_now(0);
                    }
                    widgets::hint(ui, "关窗口只是收进托盘，真要退出点这里");
                });
            });
        if !open {
            self.show_settings = false;
        }
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        self.shell(ctx);
        self.poll_update(ctx);

        if matches!(self.route, Route::Home) {
            let pal = Pal::of(self.dark);
            egui::TopBottomPanel::bottom("bottom-bar")
                .frame(
                    egui::Frame::none()
                        .fill(pal.bar_bg)
                        .inner_margin(egui::Margin::symmetric(18.0, 5.0)),
                )
                .show(ctx, |ui| {
                    self.bottom_bar(ui, ctx);
                });
        }

        egui::CentralPanel::default()
            .frame(
                egui::Frame::none()
                    .fill(Pal::of(self.dark).page)
                    .inner_margin(egui::Margin::symmetric(18.0, 14.0)),
            )
            .show(ctx, |ui| match self.route.clone() {
                Route::Home => self.home(ui, ctx),
                Route::Tool(id) => self.tool_page(ui, ctx, id),
            });

        // 贴图窗口、提醒弹窗、设置窗口画在最外层
        self.hub.tick(ctx);
        tools::pin::show(ctx, &mut self.pins);
        self.alert_window(ctx);
        self.settings_window(ctx);
    }
}

impl App {
    /// 托盘、全局热键、提醒轮询、关闭到托盘
    fn shell(&mut self, ctx: &egui::Context) {
        // 0) 第二个实例发来的命令：把它要的窗口叫出来，或者按它要求退出
        while let Some(cmd) = crate::ipc::poll() {
            match cmd.as_str() {
                "quit" => {
                    let _ = self.tray.take();
                    crate::platform::exit_now(0);
                }
                "show" => {
                    crate::platform::show_own_window();
                    ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                }
                _ => {}
            }
        }

        // 1) 托盘 / 全局热键事件：可能一次积压多条，全部消费
        loop {
            let Some(ev) = crate::tray::poll() else { break };
            match ev {
                crate::tray::TrayEvent::Open => {
                    crate::platform::show_own_window();
                    ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                }
                crate::tray::TrayEvent::Shot => {
                    crate::platform::show_own_window();
                    self.hub.start_shot(ctx);
                }
                crate::tray::TrayEvent::ShotCopy => {
                    crate::platform::show_own_window();
                    self.hub.start_shot_copy(ctx);
                }
                crate::tray::TrayEvent::LongShot => {
                    crate::platform::show_own_window();
                    self.hub.start_long_shot(ctx);
                }
                crate::tray::TrayEvent::PasteImage => {
                    self.hub.paste_image(ctx);
                }
                crate::tray::TrayEvent::TogglePins => {
                    self.hub.toggle_pins(ctx);
                }
                crate::tray::TrayEvent::Quit => {
                    // 先 drop 托盘图标再退出，否则任务栏会留下一个点不动的幽灵图标
                    let _ = self.tray.take();
                    crate::platform::exit_now(0);
                }
            }
        }

        // 2) 关窗时如果托盘还在，就收进托盘而不是退出。
        //    用 Win32 隐藏窗口：egui 的 Visible(false) 会让 eframe 停帧，托盘事件就永远消费不到。
        if self.tray.is_some() && ctx.input(|i| i.viewport().close_requested()) {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            crate::platform::hide_own_window();
        }

        // 4) 提醒事项
        if let Some(title) = self.hub.poll_reminder(ctx) {
            self.alert = Some(title);
            self.alert_toast = false;
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
        }

        // 5) 新贴图请求
        if let Some(pin) = tools::pin::poll(ctx) {
            self.pins.push(pin);
        }

        // 6) 长截图等一次性提示
        if let Some(t) = self.hub.take_toast() {
            self.alert = Some(t);
            self.alert_toast = true;
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
            ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
        }
    }

    fn alert_window(&mut self, ctx: &egui::Context) {
        let Some(title) = self.alert.clone() else { return };
        let mut close = false;
        let mut snooze: Option<i64> = None;
        let toast = self.alert_toast;
        egui::Window::new(if toast { "提示" } else { "提醒" })
            .collapsible(false)
            .resizable(false)
            .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
            .show(ctx, |ui| {
                ui.add_space(4.0);
                ui.label(egui::RichText::new(&title).size(15.0).strong());
                ui.add_space(8.0);
                ui.horizontal(|ui| {
                    if ui.button("知道了").clicked() {
                        close = true;
                    }
                    if toast {
                        return;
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

// ---------------- 开机自启（HKCU Run，不碰系统级设置） ----------------

const RUN_KEY: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";
const RUN_NAME: &str = "ToolboxRS";

fn autostart_on() -> bool {
    std::process::Command::new("reg")
        .args(["query", RUN_KEY, "/v", RUN_NAME])
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false)
}

fn set_autostart(on: bool) {
    if on {
        let Ok(exe) = std::env::current_exe() else { return };
        let val = format!("\"{}\"", exe.display());
        let _ = std::process::Command::new("reg")
            .args([
                "add", RUN_KEY, "/v", RUN_NAME, "/t", "REG_SZ", "/d", &val, "/f",
            ])
            .output();
    } else {
        let _ = std::process::Command::new("reg")
            .args(["delete", RUN_KEY, "/v", RUN_NAME, "/f"])
            .output();
    }
}