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

/// 原版里带「底部标签」的工具：每个标签存一份独立输入，互不干扰。
/// 只放不会自己起后台线程的页面，避免多个标签各拉一个线程。
fn tabbed(id: &str) -> bool {
    matches!(id, "json")
}

/// 一个标签页：名字 + 这套工具自己的全部状态
struct PageTab {
    title: String,
    hub: tools::Hub,
}

struct PageTabs {
    tabs: Vec<PageTab>,
    active: usize,
}

impl PageTabs {
    fn new(base: &str) -> Self {
        Self {
            tabs: vec![PageTab {
                title: format!("{base} 1"),
                hub: tools::Hub::default(),
            }],
            active: 0,
        }
    }

    fn next_title(&self, base: &str) -> String {
        let mut n = 1;
        loop {
            let t = format!("{base} {n}");
            if !self.tabs.iter().any(|x| x.title == t) {
                return t;
            }
            n += 1;
        }
    }
}

enum TabAct {
    Switch(usize),
    Close(usize),
    Add,
}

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
    set_tab: usize,
    sort_open: bool,
    cat_order: Vec<String>,
    hotkey_edit: Vec<String>,
    hotkey_recording: Option<usize>,
    hotkey_msg: String,
    ocr_mode: usize,
    ocr_base: String,
    ocr_key: String,
    ocr_model: String,
    ocr_msg: String,
    ocr_installing: bool,
    ocr_rx: Option<std::sync::mpsc::Receiver<Result<String, String>>>,
    s3_msg: String,

    // 二级页面的底部标签
    page_tabs: std::collections::HashMap<&'static str, PageTabs>,
    /// 正在重命名的标签：(工具 id, 第几个标签, 正在输入的名字)
    renaming: Option<(&'static str, usize, String)>,
}

impl App {
    pub fn new(cc: &eframe::CreationContext<'_>) -> Self {
        fonts::install(&cc.egui_ctx);

        let settings = config::load();
        let dark = settings.dark.unwrap_or(false);
        let mut recent = settings.recent.clone();
        recent.truncate(24);
        let searches = settings.searches.clone();
        config::load_hidden(&settings.hidden);
        config::load_hotkeys(&settings.hotkeys);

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
            set_tab: 0,
            sort_open: false,
            cat_order: settings.cat_order.clone(),
            hotkey_edit: config::HOTKEY_ACTIONS
                .iter()
                .map(|(a, _, _)| {
                    settings
                        .hotkeys
                        .get(*a)
                        .cloned()
                        .unwrap_or_else(|| config::default_hotkey(a).to_owned())
                })
                .collect(),
            hotkey_recording: None,
            hotkey_msg: String::new(),
            ocr_mode: match settings.ocr_mode.as_deref() {
                Some("rapidocr") => 1,
                Some("llm") => 2,
                _ => 0,
            },
            ocr_base: settings.ocr_base_url.clone().unwrap_or_default(),
            ocr_key: settings.ocr_api_key.clone().unwrap_or_default(),
            ocr_model: settings.ocr_model.clone().unwrap_or_default(),
            ocr_msg: String::new(),
            ocr_installing: false,
            ocr_rx: None,
            s3_msg: String::new(),
            page_tabs: std::collections::HashMap::new(),
            renaming: None,
        };
        app.restyle(&cc.egui_ctx);
        app.tray = crate::tray::init(&cc.egui_ctx);
        crate::ipc::set_ctx(&cc.egui_ctx);

        // 调试用：TOOLBOX_SHOT=1 启动即拉起截图遮罩
        if std::env::var("TOOLBOX_SHOT").is_ok() {
            app.hub.start_shot(&cc.egui_ctx);
        }

        // 调试用：TOOLBOX_SETTINGS=通用/快捷键/文字识别/对象存储 启动即打开设置页
        if let Ok(tab) = std::env::var("TOOLBOX_SETTINGS") {
            app.show_settings = true;
            app.set_tab = match tab.trim() {
                "快捷键" => 1,
                "文字识别" => 2,
                "对象存储" => 3,
                _ => 0,
            };
        }

        // 调试用：TOOLBOX_AUTO=fakelock / colorpick 启动即铺满全屏（截图核对用）
        match std::env::var("TOOLBOX_AUTO").unwrap_or_default().as_str() {
            "fakelock" => app.hub.start_fake_lock(&cc.egui_ctx),
            "colorpick" => app.hub.start_pick(&cc.egui_ctx),
            _ => {}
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

        // ---- 二级页面控件样式：照原版 Qt 样式表来 ----
        // 平按钮 #F0F0F0 底 / #D0D0D0 边 / 12px 字，悬停变 #E0E0E0 + 蓝边蓝字
        {
            let w = &mut style.visuals.widgets;
            for s in [
                &mut w.inactive,
                &mut w.hovered,
                &mut w.active,
                &mut w.open,
            ] {
                s.rounding = egui::Rounding::same(4.0);
                s.expansion = 0.0;
            }
            w.inactive.bg_fill = pal.flat_bg;
            w.inactive.weak_bg_fill = pal.flat_bg;
            w.inactive.bg_stroke = egui::Stroke::new(1.0, pal.flat_border);
            w.inactive.fg_stroke = egui::Stroke::new(1.0, pal.ink);

            w.hovered.bg_fill = pal.flat_hover;
            w.hovered.weak_bg_fill = pal.flat_hover;
            w.hovered.bg_stroke = egui::Stroke::new(1.0, pal.accent);
            w.hovered.fg_stroke = egui::Stroke::new(1.0, pal.accent);

            w.active.bg_fill = pal.flat_hover;
            w.active.weak_bg_fill = pal.flat_hover;
            w.active.bg_stroke = egui::Stroke::new(1.0, pal.flat_border);
            w.active.fg_stroke = egui::Stroke::new(1.0, pal.ink);
        }
        style.visuals.selection.bg_fill = pal.accent.gamma_multiply(0.35);
        style.visuals.selection.stroke = egui::Stroke::new(1.0, pal.accent);

        // 正文 13px、按钮 12px：原版工具页就是这个字号
        for (text_style, size) in [
            (egui::TextStyle::Body, 13.0_f32),
            (egui::TextStyle::Button, 12.0),
            (egui::TextStyle::Small, 11.0),
            (egui::TextStyle::Monospace, 13.0),
        ] {
            if let Some(font) = style.text_styles.get_mut(&text_style) {
                font.size = size;
            }
        }

        style.spacing.item_spacing = egui::vec2(10.0, 8.0);
        style.spacing.button_padding = egui::vec2(10.0, 6.0);
        style.spacing.interact_size.y = 26.0;
        ctx.set_style(style);
    }

    fn persist(&self) {
        let mut s = config::load();
        s.recent = self.recent.clone();
        s.searches = self.searches.clone();
        s.dark = Some(self.dark);
        s.hidden = config::hidden_list();
        s.cat_order = self.cat_order.clone();
        config::save(&s);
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
            "colorpick" => {
                self.remember(id);
                self.hub.start_pick(ctx);
            }
            "fakelock" => {
                self.remember(id);
                self.hub.start_fake_lock(ctx);
            }
            // 原版文字雨是底部工具栏的开关按钮，不进“最近使用”
            "matrix" => self.hub.start_rain(ctx),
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
                let cats: Vec<Cat> = {
                    let mut v: Vec<Cat> = Vec::new();
                    for n in &self.cat_order {
                        if let Some(c) = Cat::ALL.iter().find(|c| c.name() == n.as_str()) {
                            if !v.contains(c) {
                                v.push(*c);
                            }
                        }
                    }
                    for c in Cat::ALL {
                        if !v.contains(&c) {
                            v.push(c);
                        }
                    }
                    v
                };
                for cat in cats {
                    let list: Vec<&Meta> = catalog::listed()
                        .filter(|m| m.cat == cat && !crate::config::is_hidden(m.id) && catalog::matches(m, &self.search))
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
                .filter(|m| !crate::config::is_hidden(m.id) && catalog::matches(m, &self.search))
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
        let is_tabbed = tabbed(id);
        if is_tabbed {
            self.page_tabs
                .entry(id)
                .or_insert_with(|| PageTabs::new("JSON"));
        }

        let mut back = false;
        let mut act: Option<TabAct> = None;
        let mut rename_done: Option<String> = None;

        // 整页留白照原版 QVBoxLayout(15, 15, 15, 10)，控件间距 10
        egui::Frame::none()
            .inner_margin(egui::Margin {
                left: 14.0,
                right: 14.0,
                top: 12.0,
                bottom: 10.0,
            })
            .show(ui, |ui| {
                ui.set_width(ui.available_width());
                ui.spacing_mut().item_spacing = egui::vec2(8.0, 8.0);

                // ---- 标题行 ----
                ui.horizontal(|ui| {
                    if theme::bar_button(ui, &pal, "← 返回").clicked() {
                        back = true;
                    }
                    ui.add_space(4.0);
                    ui.label(
                        egui::RichText::new(catalog::name_of(id))
                            .size(15.0)
                            .strong()
                            .color(pal.ink),
                    );
                    if let Some(meta) = catalog::find(id) {
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                let _ = meta;
                            },
                        );
                    }
                });

                // ---- 内容区：1px 边框 + 6 圆角（原版 QTabWidget::pane）----
                let strip_h = if is_tabbed { 32.0 } else { 0.0 };
                // 内容区高度 = 剩余高度 - 标签条 - 间距 - 内容区自身的内边距(上下各 10)
                let body_h = (ui.available_height() - strip_h - 8.0 - 20.0).max(140.0);
                let body_h = body_h - 2.0;
                theme::set_body_height(body_h - 20.0);

                egui::Frame::none()
                    .fill(pal.card)
                    .stroke(egui::Stroke::new(1.0, pal.pane))
                    .rounding(egui::Rounding::same(6.0))
                    .inner_margin(egui::Margin::same(10.0))
                    .show(ui, |ui| {
                        ui.set_width(ui.available_width());
                        ui.set_min_height(body_h);
                        ui.set_max_height(body_h);
                        egui::ScrollArea::vertical()
                            .id_salt(("tool-body", id))
                            .auto_shrink([false, false])
                            .show(ui, |ui| {
                                ui.set_width(ui.available_width());
                                if is_tabbed {
                                    if let Some(set) = self.page_tabs.get_mut(id) {
                                        let i = set.active.min(set.tabs.len() - 1);
                                        set.tabs[i].hub.show(id, ui, ctx);
                                    }
                                } else {
                                    self.hub.show(id, ui, ctx);
                                }
                            });
                    });

                // ---- 底部标签条 ----
                if is_tabbed {
                    ui.add_space(6.0);
                    if let Some(set) = self.page_tabs.get_mut(id) {
                        ui.horizontal(|ui| {
                            ui.spacing_mut().item_spacing.x = 3.0;
                            let n = set.tabs.len();
                            for i in 0..n {
                                let title = set.tabs[i].title.clone();
                                let active = i == set.active;
                                let renaming_here =
                                    matches!(&self.renaming, Some((rid, ri, _)) if *rid == id && *ri == i);
                                if renaming_here {
                                    if let Some((_, _, buf)) = self.renaming.as_mut() {
                                        let resp = ui.add(
                                            egui::TextEdit::singleline(buf).desired_width(96.0),
                                        );
                                        resp.request_focus();
                                        let enter =
                                            ui.input(|k| k.key_pressed(egui::Key::Enter));
                                        let esc =
                                            ui.input(|k| k.key_pressed(egui::Key::Escape));
                                        if enter || resp.lost_focus() {
                                            rename_done = Some(buf.clone());
                                        } else if esc {
                                            rename_done = Some(String::new());
                                        }
                                    }
                                } else {
                                    let (resp, closed) = theme::page_tab(
                                        ui,
                                        &pal,
                                        &title,
                                        active,
                                        n > 1,
                                    );
                                    if resp.clicked() && !closed {
                                        act = Some(TabAct::Switch(i));
                                    }
                                    // 双击标签就地改名（原版行为）
                                    if resp.double_clicked() {
                                        self.renaming = Some((id, i, title.clone()));
                                    }
                                    if closed {
                                        act = Some(TabAct::Close(i));
                                    }
                                }
                            }
                            ui.add_space(2.0);
                            if theme::bar_button(ui, &pal, "＋").clicked() {
                                act = Some(TabAct::Add);
                            }
                        });
                    }
                }
            });

        if back {
            self.route = Route::Home;
        }

        // 标签操作集中处理，避免上面拿着的可变借用
        if let Some((rid, ri, _)) = self.renaming.clone() {
            if let Some(name) = rename_done {
                if let Some(set) = self.page_tabs.get_mut(rid) {
                    if !name.trim().is_empty() {
                        if let Some(t) = set.tabs.get_mut(ri) {
                            t.title = name.trim().to_owned();
                        }
                    }
                }
                self.renaming = None;
            }
        }

        if let (Some(a), true) = (act, is_tabbed) {
            if let Some(set) = self.page_tabs.get_mut(id) {
                match a {
                    TabAct::Switch(i) => set.active = i,
                    TabAct::Add => {
                        let title = set.next_title("JSON");
                        set.tabs.push(PageTab {
                            title,
                            hub: tools::Hub::default(),
                        });
                        set.active = set.tabs.len() - 1;
                    }
                    TabAct::Close(i) => {
                        if set.tabs.len() > 1 {
                            set.tabs.remove(i);
                            if set.active >= set.tabs.len() {
                                set.active = set.tabs.len() - 1;
                            }
                        }
                    }
                }
            }
        }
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
        let pal = Pal::of(self.dark);
        let mut open = true;
        let frame = egui::Frame::window(&ctx.style())
            .fill(pal.card)
            .rounding(10.0)
            .inner_margin(egui::Margin::symmetric(20.0, 16.0));
        egui::Window::new("设置")
            .title_bar(false)
            .collapsible(false)
            .resizable(false)
            .frame(frame)
            .fixed_size([620.0, 558.0])
            .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
            .show(ctx, |ui| {
                ui.horizontal(|ui| {
                    ui.label(
                        egui::RichText::new("设置")
                            .size(20.0)
                            .strong()
                            .color(pal.title),
                    );
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui
                            .add(
                                egui::Button::new(egui::RichText::new("×").size(18.0))
                                    .frame(false),
                            )
                            .clicked()
                        {
                            open = false;
                        }
                    });
                });
                ui.add_space(8.0);
                ui.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 4.0;
                    for (i, name) in ["通用", "快捷键", "文字识别", "对象存储"].iter().enumerate() {
                        if theme::tab(ui, &pal, name, self.set_tab == i).clicked() {
                            self.set_tab = i;
                        }
                    }
                });
                ui.add_space(2.0);
                ui.separator();
                ui.add_space(10.0);

                // 固定内容区高度：四个页签高度不一样，但窗口高度不能跟着跳
                const PAGE_H: f32 = 475.0;
                let page_w = ui.available_width();
                let y0 = ui.cursor().min.y;
                ui.allocate_ui_with_layout(
                    egui::vec2(page_w, PAGE_H),
                    egui::Layout::top_down(egui::Align::Min),
                    |ui| match self.set_tab {
                        0 => self.set_general(ui, ctx),
                        1 => self.set_hotkeys(ui),
                        2 => self.set_ocr(ui),
                        _ => self.set_s3(ui),
                    },
                );
                // allocate_ui 只按内容实际高度占位，这里把不足的高度补齐，保证切页签窗口不跳
                let used = ui.cursor().min.y - y0;
                if used < PAGE_H {
                    ui.add_space(PAGE_H - used);
                }
            });

        if !open {
            self.show_settings = false;
        }
        if self.sort_open {
            self.sort_window(ctx);
        }
    }

    fn group_title(ui: &mut egui::Ui, text: &str) {
        ui.label(
            egui::RichText::new(text)
                .size(13.0)
                .strong()
                .color(egui::Color32::from_rgb(0x20, 0x21, 0x24)),
        );
    }

    /// 一行：左边一段灰字说明，右边靠右一个小按钮
    fn row_hint_button(ui: &mut egui::Ui, pal: &Pal, hint: &str, btn: &str) -> bool {
        let mut hit = false;
        let w = ui.available_width();
        ui.allocate_ui_with_layout(
            egui::vec2(w, 30.0),
            egui::Layout::left_to_right(egui::Align::Center),
            |ui| {
                ui.label(
                    egui::RichText::new(hint)
                        .size(12.0)
                        .color(egui::Color32::from_rgb(0x5F, 0x63, 0x68)),
                );
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if theme::flat_button(ui, pal, btn).clicked() {
                        hit = true;
                    }
                });
            },
        );
        hit
    }

    /// 一行：左边等宽路径，右边「打开」
    fn row_path_button(ui: &mut egui::Ui, pal: &Pal, path: &str, btn: &str) -> bool {
        let mut hit = false;
        let w = ui.available_width();
        ui.allocate_ui_with_layout(
            egui::vec2(w, 30.0),
            egui::Layout::left_to_right(egui::Align::Center),
            |ui| {
                ui.label(
                    egui::RichText::new(path)
                        .size(12.0)
                        .monospace()
                        .color(egui::Color32::from_rgb(0x3C, 0x40, 0x43)),
                );
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if theme::flat_button(ui, pal, btn).clicked() {
                        hit = true;
                    }
                });
            },
        );
        hit
    }

    // ---------------- 通用 ----------------

    fn set_general(&mut self, ui: &mut egui::Ui, _ctx: &egui::Context) {
        let pal = Pal::of(self.dark);
        const REPO: &str = "https://github.com/FantasyEngineer/personal_tool";

        Self::group_title(ui, "开机自启");
        ui.add_space(4.0);
        let mut auto = self.autostart;
        if ui.checkbox(&mut auto, "开机自动启动工具箱").changed() {
            set_autostart(auto);
            self.autostart = autostart_on();
        }
        widgets::hint(
            ui,
            if self.autostart {
                "已开启，下次登录生效"
            } else {
                "未开启"
            },
        );

        ui.add_space(14.0);
        Self::group_title(ui, "首页排序");
        ui.add_space(4.0);
        if Self::row_hint_button(ui, &pal, "调整大类与工具在首页的展示顺序", "打开") {
            self.sort_open = true;
        }

        ui.add_space(14.0);
        Self::group_title(ui, "缓存目录");
        ui.add_space(4.0);
        let cache = config::dir()
            .map(|p| p.display().to_string())
            .unwrap_or_else(|| "—".to_owned());
        if Self::row_path_button(ui, &pal, &cache, "打开") {
            if let Some(d) = config::dir() {
                let _ = std::fs::create_dir_all(&d);
                let _ = std::process::Command::new("explorer").arg(d).spawn();
            }
        }

        ui.add_space(14.0);
        Self::group_title(ui, "源码仓库");
        ui.add_space(4.0);
        if Self::row_path_button(ui, &pal, REPO, "打开") {
            let _ = std::process::Command::new("cmd")
                .args(["/C", "start", "", REPO])
                .spawn();
        }
    }

    // ---------------- 首页排序 ----------------

    fn sort_window(&mut self, ctx: &egui::Context) {
        let pal = Pal::of(self.dark);
        let mut open = true;
        let mut order = self.cat_order.clone();
        let mut moved: Option<(usize, isize)> = None;
        let frame = egui::Frame::window(&ctx.style())
            .fill(pal.card)
            .rounding(10.0)
            .inner_margin(egui::Margin::symmetric(20.0, 16.0));
        egui::Window::new("首页排序")
            .title_bar(false)
            .collapsible(false)
            .resizable(false)
            .frame(frame)
            .default_width(420.0)
            .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
            .show(ctx, |ui| {
                ui.horizontal(|ui| {
                    ui.label(
                        egui::RichText::new("首页排序")
                            .size(17.0)
                            .strong()
                            .color(pal.title),
                    );
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui
                            .add(
                                egui::Button::new(egui::RichText::new("×").size(18.0))
                                    .frame(false),
                            )
                            .clicked()
                        {
                            open = false;
                        }
                    });
                });
                ui.add_space(6.0);
                widgets::hint(ui, "用 ↑ ↓ 调整大类在首页的先后顺序");
                ui.add_space(6.0);
                let mut list: Vec<String> = order
                    .iter()
                    .filter(|n| Cat::ALL.iter().any(|c| c.name() == n.as_str()))
                    .cloned()
                    .collect();
                for cat in Cat::ALL {
                    if !list.iter().any(|n| n == cat.name()) {
                        list.push(cat.name().to_owned());
                    }
                }
                for i in 0..list.len() {
                    ui.horizontal(|ui| {
                        ui.label(egui::RichText::new(&list[i]).size(12.5));
                        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                            if ui
                                .add_enabled(
                                    i + 1 < list.len(),
                                    egui::Button::new(egui::RichText::new("↓").size(12.0))
                                        .min_size(egui::vec2(26.0, 22.0)),
                                )
                                .clicked()
                            {
                                moved = Some((i, 1));
                            }
                            if ui
                                .add_enabled(
                                    i > 0,
                                    egui::Button::new(egui::RichText::new("↑").size(12.0))
                                        .min_size(egui::vec2(26.0, 22.0)),
                                )
                                .clicked()
                            {
                                moved = Some((i, -1));
                            }
                        });
                    });
                }
                if let Some((i, d)) = moved {
                    let j = (i as isize + d) as usize;
                    list.swap(i, j);
                    self.cat_order = list.clone();
                    let mut s = config::load();
                    s.cat_order = list;
                    config::save(&s);
                }
                ui.add_space(8.0);
                ui.horizontal(|ui| {
                    if theme::flat_button(ui, &pal, "恢复默认").clicked() {
                        self.cat_order.clear();
                        let mut s = config::load();
                        s.cat_order.clear();
                        config::save(&s);
                    }
                    if theme::primary_button(ui, &pal, "完成", 80.0).clicked() {
                        self.sort_open = false;
                    }
                });
            });
        if !open {
            self.sort_open = false;
        }
    }

    // ---------------- 快捷键 ----------------

    fn key_label(key: egui::Key, mods: egui::Modifiers) -> Option<String> {
        use egui::Key::*;
        let name = match key {
            A => "A", B => "B", C => "C", D => "D", E => "E", F => "F", G => "G", H => "H",
            I => "I", J => "J", K => "K", L => "L", M => "M", N => "N", O => "O", P => "P",
            Q => "Q", R => "R", S => "S", T => "T", U => "U", V => "V", W => "W", X => "X",
            Y => "Y", Z => "Z",
            Num0 => "0", Num1 => "1", Num2 => "2", Num3 => "3", Num4 => "4",
            Num5 => "5", Num6 => "6", Num7 => "7", Num8 => "8", Num9 => "9",
            F1 => "F1", F2 => "F2", F3 => "F3", F4 => "F4", F5 => "F5", F6 => "F6",
            F7 => "F7", F8 => "F8", F9 => "F9", F10 => "F10", F11 => "F11", F12 => "F12",
            Space => "Space", Enter => "Enter", Tab => "Tab", Escape => "Esc",
            PrintScreen => "PrintScreen", _ => return None,
        };
        let mut parts: Vec<String> = Vec::new();
        if mods.ctrl {
            parts.push("Ctrl".to_owned());
        }
        if mods.alt {
            parts.push("Alt".to_owned());
        }
        if mods.shift {
            parts.push("Shift".to_owned());
        }
        if !parts.is_empty() || name.starts_with('F') {
            parts.push(name.to_owned());
            Some(parts.join("+"))
        } else {
            None
        }
    }

    fn set_hotkeys(&mut self, ui: &mut egui::Ui) {
        let pal = Pal::of(self.dark);

        // 正在录入：抓这一帧按下的键
        if let Some(idx) = self.hotkey_recording {
            let hit = ui.input(|i| {
                for ev in &i.events {
                    if let egui::Event::Key {
                        key,
                        pressed: true,
                        modifiers,
                        ..
                    } = ev
                    {
                        if let Some(label) = Self::key_label(*key, *modifiers) {
                            return Some(label);
                        }
                    }
                }
                None
            });
            if let Some(label) = hit {
                if idx < self.hotkey_edit.len() {
                    self.hotkey_edit[idx] = label;
                }
                self.hotkey_recording = None;
            } else if ui.input(|i| i.key_pressed(egui::Key::Escape)) {
                self.hotkey_recording = None;
            }
        }

        Self::group_title(ui, "全局快捷键");
        ui.add_space(2.0);
        widgets::hint(
            ui,
            "工具箱运行时，在其他应用中也可使用。点击右侧按键框，直接按下新的组合键。",
        );
        ui.add_space(6.0);
        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .max_height(268.0)
            .show(ui, |ui| {
        for (i, (action, name, desc)) in config::HOTKEY_ACTIONS.iter().enumerate() {
            let frame = egui::Frame::none()
                .fill(egui::Color32::from_rgb(0xF8, 0xFA, 0xFC))
                .stroke(egui::Stroke::new(1.0, egui::Color32::from_rgb(0xE8, 0xED, 0xF3)))
                .rounding(8.0)
                .inner_margin(egui::Margin::symmetric(12.0, 10.0));
            frame.show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.vertical(|ui| {
                        ui.label(egui::RichText::new(*name).size(13.0).strong());
                        ui.label(
                            egui::RichText::new(*desc)
                                .size(11.5)
                                .color(egui::Color32::from_rgb(0x5F, 0x63, 0x68)),
                        );
                    });
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if theme::flat_button(ui, &pal, "清除").clicked() {
                            self.hotkey_edit[i].clear();
                            self.hotkey_msg = format!("已清除 {name} 的绑定，记得保存");
                        }
                        let recording = self.hotkey_recording == Some(i);
                        let label = if recording {
                            "按下按键…".to_owned()
                        } else if self.hotkey_edit[i].is_empty() {
                            "未设置".to_owned()
                        } else {
                            self.hotkey_edit[i].clone()
                        };
                        let resp = ui.add_sized(
                            [180.0, 30.0],
                            egui::Button::new(
                                egui::RichText::new(label)
                                    .monospace()
                                    .size(12.0)
                                    .color(egui::Color32::from_rgb(0x20, 0x21, 0x24)),
                            )
                            .fill(egui::Color32::WHITE)
                            .stroke(egui::Stroke::new(
                                1.0,
                                egui::Color32::from_rgb(0xDA, 0xDF, 0xE6),
                            )),
                        );
                        if resp.clicked() {
                            self.hotkey_recording = Some(i);
                        }
                    });
                });
                let _ = action;
            });
            ui.add_space(6.0);
        }
            });

        ui.add_space(4.0);
        widgets::hint(
            ui,
            "组合键里 Meta 表示 Win 键；F1–F12 可以单独使用。点按键框后按下组合键即可录入，Esc 取消。",
        );
        widgets::hint(ui, "取色器内置按键：Win+Shift+C 取色，Esc 退出。");
        widgets::hint(ui, "截图框选后：Enter 复制、Ctrl+S 保存、Ctrl+T 贴到桌面、Esc 取消。");
        if !self.hotkey_msg.is_empty() {
            widgets::hint(ui, &self.hotkey_msg);
        }
        ui.add_space(8.0);
        ui.horizontal(|ui| {
            if theme::flat_button(ui, &pal, "恢复默认").clicked() {
                for (i, (a, _, _)) in config::HOTKEY_ACTIONS.iter().enumerate() {
                    self.hotkey_edit[i] = config::default_hotkey(a).to_owned();
                }
                self.hotkey_msg = "已恢复默认值，记得保存".to_owned();
            }
            if theme::primary_button(ui, &pal, "保存快捷键", 106.0).clicked() {
                let mut map = std::collections::BTreeMap::new();
                for (i, (a, _, _)) in config::HOTKEY_ACTIONS.iter().enumerate() {
                    map.insert((*a).to_owned(), self.hotkey_edit[i].clone());
                }
                let mut s = config::load();
                s.hotkeys = map.clone();
                config::save(&s);
                config::load_hotkeys(&map);
                self.hotkey_msg = "快捷键已保存".to_owned();
            }
        });
    }

    // ---------------- 文字识别 ----------------

    fn set_ocr(&mut self, ui: &mut egui::Ui) {
        let pal = Pal::of(self.dark);

        // 安装线程的回执
        if let Some(rx) = self.ocr_rx.take() {
            match rx.try_recv() {
                Ok(Ok(msg)) => {
                    self.ocr_msg = msg;
                    self.ocr_installing = false;
                }
                Ok(Err(e)) => {
                    self.ocr_msg = e;
                    self.ocr_installing = false;
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => {
                    self.ocr_rx = Some(rx);
                    ui.ctx()
                        .request_repaint_after(std::time::Duration::from_millis(200));
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.ocr_installing = false;
                    self.ocr_msg = "安装线程异常结束".to_owned();
                }
            }
        }

        Self::group_title(ui, "识别引擎");
        ui.add_space(4.0);
        widgets::hint(
            ui,
            "截图识别只使用下面选中的那一个引擎：不自动降级，也不会在识别过程中下载任何东西。\n选中的引擎缺少运行库或接口参数时，识别会直接报错并提示回到这里处理。",
        );
        ui.add_space(4.0);

        ui.radio_value(
            &mut self.ocr_mode,
            0,
            "本地：系统 OCR（本机自带，免下载；中文识别需系统已装中文语言包）",
        );
        ui.radio_value(
            &mut self.ocr_mode,
            1,
            "本地：RapidOCR 离线引擎（需先下载运行库，约 100 MB）",
        );

        // RapidOCR 状态行 + 下载引擎
        ui.horizontal(|ui| {
            ui.add_space(24.0);
            let ready = crate::tools::rapidocr::ready();
            let state = if ready {
                format!("已就绪：{}", crate::tools::rapidocr::location_hint())
            } else if self.ocr_installing {
                "正在安装运行库…".to_owned()
            } else {
                "未安装运行库".to_owned()
            };
            ui.add_sized(
                [ui.available_width() - 96.0, 26.0],
                egui::Label::new(egui::RichText::new(state).size(12.0).color(pal.muted))
                    .truncate(),
            );
            ui.add_enabled_ui(!self.ocr_installing && !ready, |ui| {
                if ui
                    .add_sized([88.0, 26.0], egui::Button::new(egui::RichText::new("下载引擎").size(12.0)))
                    .clicked()
                {
                    self.ocr_installing = true;
                    self.ocr_msg = "开始安装运行库…".to_owned();
                    let (tx, rx) = std::sync::mpsc::channel();
                    self.ocr_rx = Some(rx);
                    std::thread::spawn(move || {
                        let mut report = |msg: &str| {
                            let _ = msg;
                        };
                        let res = crate::tools::rapidocr::install(&mut report);
                        let _ = tx.send(res);
                    });
                }
            });
            if self.ocr_installing {
                ui.spinner();
            }
        });

        ui.radio_value(
            &mut self.ocr_mode,
            2,
            "大模型识别（需填写接口地址 / API Key / 模型，按调用计费）",
        );

        ui.horizontal(|ui| {
            ui.add_space(24.0);
            ui.label(egui::RichText::new("接口地址").size(12.0));
            theme::field(ui, &pal, &mut self.ocr_base, 300.0, "https://api.openai.com/v1");
        });
        ui.horizontal(|ui| {
            ui.add_space(24.0);
            ui.label(egui::RichText::new("API Key").size(12.0));
            theme::pass_field(ui, &pal, &mut self.ocr_key, 300.0, "sk-…");
        });
        ui.horizontal(|ui| {
            ui.add_space(24.0);
            ui.label(egui::RichText::new("模型").size(12.0));
            theme::field(ui, &pal, &mut self.ocr_model, 300.0, "gpt-4o-mini");
        });

        ui.add_space(8.0);
        Self::group_title(ui, "识别结果");
        ui.add_space(4.0);
        let using = match self.ocr_mode {
            1 => {
                if crate::tools::rapidocr::ready() {
                    "当前使用：RapidOCR 离线引擎（PP-OCRv6）"
                } else {
                    "当前使用：RapidOCR（缺少运行库，识别会报错）"
                }
            }
            2 => "当前使用：大模型接口（本版未接入，识别会走系统 OCR）",
            _ => "当前使用：系统 OCR（Windows.Media.Ocr）",
        };
        widgets::hint(ui, using);
        if !self.ocr_msg.is_empty() {
            widgets::hint(ui, &self.ocr_msg);
        }

        ui.add_space(10.0);
        ui.allocate_ui_with_layout(
            egui::vec2(ui.available_width(), 32.0),
            egui::Layout::right_to_left(egui::Align::Center),
            |ui| {
            if theme::primary_button(ui, &pal, "保存识别设置", 112.0).clicked() {
                let mut s = config::load();
                s.ocr_mode = Some(
                    match self.ocr_mode {
                        1 => "rapidocr",
                        2 => "llm",
                        _ => "system",
                    }
                    .to_owned(),
                );
                s.ocr_base_url = Some(self.ocr_base.clone());
                s.ocr_api_key = Some(self.ocr_key.clone());
                s.ocr_model = Some(self.ocr_model.clone());
                config::save(&s);
                self.ocr_msg = "识别设置已保存".to_owned();
            }
            },
        );
    }

    // ---------------- 对象存储 ----------------

    fn set_s3(&mut self, ui: &mut egui::Ui) {
        let pal = Pal::of(self.dark);
        widgets::hint(
            ui,
            "S3 / MinIO 对象存储接入。配置保存在缓存目录的 s3.json，密钥为明文，注意不要外传。",
        );
        ui.add_space(8.0);

        let mut row = |ui: &mut egui::Ui, label: &str, val: &mut String, w: f32, ph: &str| {
            ui.horizontal(|ui| {
                ui.add_sized(
                    [80.0, 24.0],
                    egui::Label::new(egui::RichText::new(label).size(12.0)),
                );
                theme::field(ui, &pal, val, w, ph);
            });
        };
        row(ui, "Endpoint", &mut self.hub.s3.conf.endpoint, 400.0, "http://192.168.1.12:9000");
        row(ui, "Region", &mut self.hub.s3.conf.region, 400.0, "us-east-1");
        row(ui, "Access Key", &mut self.hub.s3.conf.access, 400.0, "AKIA…");
        ui.horizontal(|ui| {
            ui.add_sized(
                [80.0, 24.0],
                egui::Label::new(egui::RichText::new("Secret Key").size(12.0)),
            );
            theme::pass_field(ui, &pal, &mut self.hub.s3.conf.secret, 400.0, "");
        });
        row(ui, "Bucket", &mut self.hub.s3.conf.bucket, 400.0, "my-bucket");

        ui.add_space(6.0);
        let mut path_style = true;
        let mut verify = true;
        ui.checkbox(&mut path_style, "使用 path-style 地址（MinIO 建议勾选）");
        ui.checkbox(&mut verify, "校验 HTTPS 证书");

        if !self.s3_msg.is_empty() {
            widgets::hint(ui, &self.s3_msg);
        }
        ui.add_space(10.0);
        ui.horizontal(|ui| {
            if theme::flat_button(ui, &pal, "测试连接").clicked() {
                self.s3_msg = test_s3(&self.hub.s3.conf.endpoint);
            }
            if theme::primary_button(ui, &pal, "浏览对象", 88.0).clicked() {
                self.hub.s3.save();
                self.show_settings = false;
                self.open("s3");
            }
            if theme::primary_button(ui, &pal, "保存", 88.0).clicked() {
                self.hub.s3.save();
                self.s3_msg = "已保存到 s3.json".to_owned();
            }
        });
    }
}

/// 只是探一下 endpoint 的端口通不通
fn test_s3(endpoint: &str) -> String {
    let ep = endpoint.trim();
    if ep.is_empty() {
        return "先填 endpoint".to_owned();
    }
    let host = ep
        .trim_start_matches("http://")
        .trim_start_matches("https://")
        .trim_end_matches('/');
    let host = host.split('/').next().unwrap_or(host);
    let addr = if host.contains(':') {
        host.to_owned()
    } else if ep.starts_with("https") {
        format!("{host}:443")
    } else {
        format!("{host}:80")
    };
    match std::net::TcpStream::connect_timeout(
        &match addr.parse() {
            Ok(a) => a,
            Err(e) => return format!("地址解析失败：{e}"),
        },
        std::time::Duration::from_secs(3),
    ) {
        Ok(_) => format!("{addr} 连接成功"),
        Err(e) => format!("{addr} 连接失败：{e}"),
    }
}

impl eframe::App for App {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        // 单页里的 panic（数据异常、索引越界等）只记日志，不让整个程序消失
        let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| self.frame_ui(ctx)));
        if res.is_err() {
            let n = PANIC_COUNT.fetch_add(1, std::sync::atomic::Ordering::Relaxed) + 1;
            if n > 8 {
                crate::platform::exit_now(1);
            }
            ctx.request_repaint();
        }
    }
}

static PANIC_COUNT: std::sync::atomic::AtomicU32 = std::sync::atomic::AtomicU32::new(0);

impl App {
    fn frame_ui(&mut self, ctx: &egui::Context) {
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
        self.hub.tick_overlays(ctx);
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
                crate::tray::TrayEvent::Rain => {
                    if self.hub.rain_active() {
                        self.hub.stop_rain();
                        crate::platform::show_own_window();
                    } else {
                        self.hub.start_rain(ctx);
                    }
                }
                crate::tray::TrayEvent::Lock => {
                    if self.hub.lock_active() {
                        self.hub.stop_lock();
                        crate::platform::show_own_window();
                    } else {
                        self.hub.start_fake_lock(ctx);
                    }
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