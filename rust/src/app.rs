//! 应用外壳：首页（搜索 / 分类网格）、工具页、底部状态栏、设置窗口。

use crate::catalog::{self, Cat, Meta};
use crate::config::{self, Settings};
use crate::fonts;
use crate::platform::{self, SysStat};
use crate::tools;
use crate::tools::updater;
use crate::ui::widgets;
use std::sync::atomic::{AtomicBool, Ordering};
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
        let recent = settings.recent.clone();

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
        self.recent.truncate(12);
        self.persist();
    }

    fn home(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        let mut pick: Option<&'static str> = None;

        ui.add_space(2.0);
        ui.horizontal(|ui| {
            ui.label(egui::RichText::new("系统工具箱").size(24.0).strong());
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.button(if self.dark { "浅色" } else { "深色" }).clicked() {
                    self.dark = !self.dark;
                    self.persist();
                    self.restyle(ctx);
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
                                    pick = Some(meta.id);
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
                            let button =
                                egui::Button::new(egui::RichText::new(meta.name).size(14.0))
                                    .min_size(egui::vec2(164.0, 52.0));
                            if ui.add(button).on_hover_text(meta.tip).clicked() {
                                pick = Some(meta.id);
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
            });

        if let Some(id) = pick {
            self.activate(id, ctx);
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
        self.refresh_sys();
        ctx.request_repaint_after(std::time::Duration::from_secs(1));

        let gb = |b: u64| b as f64 / 1024.0 / 1024.0 / 1024.0;
        let mem_pct = if self.sys.mem_total > 0 {
            self.sys.mem_used as f32 / self.sys.mem_total as f32 * 100.0
        } else {
            0.0
        };

        ui.add_space(2.0);
        ui.horizontal(|ui| {
            // CPU
            let cpu = ui
                .add(egui::Label::new(format!("CPU {:.0}%", self.sys.cpu)).sense(egui::Sense::click()))
                .on_hover_text("点击打开任务管理器");
            if cpu.clicked() {
                let _ = std::process::Command::new("taskmgr").spawn();
            }

            // 内存
            let mem = ui
                .add(
                    egui::Label::new(format!(
                        "内存 {:.0}%  {:.1}/{:.1} GB",
                        mem_pct,
                        gb(self.sys.mem_used),
                        gb(self.sys.mem_total)
                    ))
                    .sense(egui::Sense::click()),
                )
                .on_hover_text("点击打开任务管理器");
            if mem.clicked() {
                let _ = std::process::Command::new("taskmgr").spawn();
            }

            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                // 检查更新
                if ui
                    .add_enabled(!self.upd_busy, egui::Button::new("检查更新").small())
                    .on_hover_text("拉 Gitee 上的 version.json 比对版本")
                    .clicked()
                {
                    self.check_update(ctx);
                }
                // 设置
                if ui.add(egui::Button::new("设置").small()).clicked() {
                    self.show_settings = true;
                }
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
                    .add(egui::Label::new(label).sense(egui::Sense::click()))
                    .on_hover_text("点击复制本机内网 IP");
                if ip.clicked() {
                    ctx.copy_text(self.ip.clone());
                    self.ip_copied_at = Some(std::time::Instant::now());
                    ctx.request_repaint();
                }

                if !self.upd_msg.is_empty() {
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
        egui::Window::new("设置")
            .open(&mut open)
            .collapsible(false)
            .resizable(false)
            .default_width(420.0)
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
            egui::TopBottomPanel::bottom("bottom-bar").show(ctx, |ui| {
                self.bottom_bar(ui, ctx);
            });
        }

        egui::CentralPanel::default()
            .frame(
                egui::Frame::none()
                    .fill(ctx.style().visuals.panel_fill)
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
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    std::process::exit(0);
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