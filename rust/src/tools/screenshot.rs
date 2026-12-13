//! 截图贴图（对齐原 PyQt 版 CaptureOverlay 的界面）：
//! 全屏遮罩 → 拖框选区 → 白色圆角工具条（12 个图标按钮 + 调色板 + 线宽）
//! → 224×254 像素放大镜（HEX/RGB、坐标、网格）→ 顶部深色提示条。
//!
//! 快捷键与原版一致：Enter/Ctrl+C 复制、Ctrl+S 保存、Ctrl+T 贴图、Ctrl+O 识别、
//! Ctrl+Z / Ctrl+Shift+Z 撤销重做、X 切换 HEX/RGB、C 复制颜色并退出、Esc 取消、
//! 方向键微调选区（Shift 步进 10）。

use crate::platform::{self, Shot};
use crate::tools::pin;
use crate::ui::widgets;
use egui::{Color32, Pos2, Rect, Sense, Stroke, Ui, Vec2};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

// 原版配色
const BLUE: Color32 = Color32::from_rgb(0x26, 0x84, 0xFF);
const INK: Color32 = Color32::from_rgb(0x34, 0x40, 0x54);
const HINT_BG: Color32 = Color32::from_rgb(0x20, 0x2B, 0x3D);
const PANEL_BORDER: Color32 = Color32::from_rgb(0xD9, 0xE0, 0xEA);
const SOFT_BORDER: Color32 = Color32::from_rgb(0xCB, 0xD5, 0xE1);
const HOVER_BG: Color32 = Color32::from_rgb(0xED, 0xF4, 0xFF);
const CHECKED_BG: Color32 = Color32::from_rgb(0xDC, 0xEB, 0xFF);
const SUBTLE: Color32 = Color32::from_rgb(0x69, 0x73, 0x86);

const PALETTE: [Color32; 6] = [
    Color32::from_rgb(0xF4, 0x43, 0x36),
    Color32::from_rgb(0xFF, 0xB0, 0x20),
    Color32::from_rgb(0x27, 0xAE, 0x60),
    Color32::from_rgb(0x26, 0x84, 0xFF),
    Color32::from_rgb(0xFF, 0xFF, 0xFF),
    Color32::from_rgb(0x20, 0x2B, 0x3D),
];
const WIDTHS: [f32; 3] = [2.0, 4.0, 6.0];

const LOUPE_SRC: i32 = 15;
const LOUPE_ZOOM: f32 = 10.0;
const LOUPE_W: f32 = 224.0;
const LOUPE_H: f32 = 254.0;

fn cover_tick() -> &'static Mutex<u32> {
    static T: OnceLock<Mutex<u32>> = OnceLock::new();
    T.get_or_init(|| Mutex::new(0))
}

fn shot_slot() -> &'static Mutex<Option<Result<Shot, String>>> {
    static SLOT: OnceLock<Mutex<Option<Result<Shot, String>>>> = OnceLock::new();
    SLOT.get_or_init(|| Mutex::new(None))
}

/// OCR 结果：整段文字 + 每个词在屏幕坐标下的包围盒（用于框选复制）
type OcrHit = Result<(String, Vec<(String, egui::Rect)>), String>;

fn ocr_slot() -> &'static Mutex<Option<OcrHit>> {
    static SLOT: OnceLock<Mutex<Option<OcrHit>>> = OnceLock::new();
    SLOT.get_or_init(|| Mutex::new(None))
}

fn norm_rect(r: Rect) -> Rect {
    Rect::from_min_max(
        egui::pos2(r.min.x.min(r.max.x), r.min.y.min(r.max.y)),
        egui::pos2(r.min.x.max(r.max.x), r.min.y.max(r.max.y)),
    )
}

/// 词之间拼接：只有相邻两个都是英文单词字母时才补空格，中文和数字直接相连
fn join_words(ws: &[&str]) -> String {
    let mut out = String::new();
    for w in ws {
        if let (Some(a), Some(b)) = (out.chars().last(), w.chars().next()) {
            if a.is_ascii_alphabetic() && b.is_ascii_alphabetic() {
                out.push(' ');
            }
        }
        out.push_str(w);
    }
    out
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Tool {
    Select,
    Rect,
    Arrow,
    Pen,
    Text,
}

impl Tool {
    fn need_palette(self) -> bool {
        self != Tool::Select
    }
}

#[derive(Clone)]
struct Anno {
    tool: Tool,
    pts: Vec<Pos2>,
    color: Color32,
    width: f32,
    text: String,
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Drag {
    None,
    New(Pos2),
    Move(Pos2, Rect),
    Resize(usize, Pos2, Rect),
    Draw,
}

enum Msg {
    Shot(Shot),
    ShotErr(String),
    Ocr(String),
}

pub struct ShotTool {
    shot: Option<Shot>,
    tex: Option<egui::TextureHandle>,
    ver: u64,

    live: bool,
    busy: bool,
    /// true=抓完就弹遮罩（区域截图）；false=只回主页预览（长截图）
    want_overlay: bool,
    /// 长截图模式：拉起遮罩等框选，松手即自动滚动拼接
    pending_scroll: bool,
    /// 框选完成，下一帧启动滚动
    scroll_ready: bool,
    /// 框选松手后直接复制并关掉遮罩（Ctrl+Alt+Shift+S 那条路）
    auto_copy: bool,
    /// 框选完成、等下一帧执行「复制 + 关遮罩」
    copy_ready: bool,
    /// 记一份 ctx：end_drag 不在 UI 闭包里，撤遮罩时要用
    pending_ctx: Option<egui::Context>,

    sel: Option<Rect>,
    tool: Tool,
    color: Color32,
    width: f32,
    annos: Vec<Anno>,
    redo: Vec<Anno>,
    cur: Option<Anno>,
    drag: Drag,
    editing: Option<(Pos2, String)>,
    show_rgb: bool,
    ocr_status: Option<String>,
    ocr_busy: bool,
    /// OCR 识别出的词（文字、屏幕坐标包围盒），非空时进入"拖选文字"状态
    ocr_words: Vec<(String, Rect)>,
    /// 拖选文字的框
    ocr_sel: Option<Rect>,

    bar_cur: Rect,
    covered: bool,
    cover_tries: u8,
    park_frames: u8,
    capture_at: Option<std::time::Instant>,

    last: Option<Shot>,
    last_tex: Option<egui::TextureHandle>,
    page_ocr: String,

    msg: String,
    msg_ok: bool,
    /// 需要弹给用户看的提示（长截图保存路径之类）
    pub toast: Option<String>,
    prev_size: Option<Vec2>,
    autostarted: bool,
    steps: usize,
    notches: i32,
}

impl Default for ShotTool {
    fn default() -> Self {
        Self {
            shot: None,
            tex: None,
            ver: 0,
            live: false,
            busy: false,
            want_overlay: false,
            pending_scroll: false,
            scroll_ready: false,
            auto_copy: false,
            copy_ready: false,
            pending_ctx: None,
            sel: None,
            tool: Tool::Select,
            color: PALETTE[0],
            width: 2.0,
            annos: Vec::new(),
            redo: Vec::new(),
            cur: None,
            drag: Drag::None,
            editing: None,
            show_rgb: false,
            ocr_status: None,
            ocr_busy: false,
            ocr_words: Vec::new(),
            ocr_sel: None,
            bar_cur: Rect::NOTHING,
            covered: false,
            cover_tries: 0,
            park_frames: 0,
            capture_at: None,
            last: None,
            last_tex: None,
            page_ocr: String::new(),
            msg: "点「开始截图」：屏幕变暗后拖框选区，Enter 复制、Esc 取消".to_owned(),
            msg_ok: true,
            toast: None,
            prev_size: None,
            autostarted: false,
            steps: 10,
            notches: -3,
        }
    }
}

impl ShotTool {
    // ---------------- 抓屏 ----------------

    fn poll(&mut self, ctx: &egui::Context) {
        if let Some(res) = shot_slot().lock().unwrap().take() {
            self.busy = false;
            self.capture_at = None;
            match res {
                Ok(shot) => {
                    let (w, h) = (shot.w, shot.h);
                    self.shot = Some(shot);
                    self.tex = None;
                    self.sel = None;
                    self.annos.clear();
                    self.redo.clear();
                    self.cur = None;
                    self.ocr_status = None;
                    self.editing = None;
                    self.ver += 1;
                    let overlay = self.want_overlay;
                    self.live = overlay;
                    self.covered = false;
                    self.cover_tries = 0;
                    self.park_frames = 0;
                    self.msg = if overlay {
                        format!("{w} × {h}")
                    } else {
                        format!("长截图完成：{w} × {h}")
                    };
                    self.msg_ok = true;
                    if !overlay {
                        // 长截图不走遮罩，窗口这时还是全屏的，收尾要还原窗口
                        let mut note = format!("长截图完成：{w} × {h}");
                        if let Some(img) = self.compose() {
                            if let Some(path) = save_long_shot(&img) {
                                note = format!(
                                    "长截图已保存\n{}\n{w} × {h}",
                                    path.display()
                                );
                            }
                        }
                        if let Some(img) = self.to_image() {
                            pin::request(ctx, "长截图".to_owned(), &img);
                        }
                        self.close_overlay(ctx, &format!("长截图完成：{w} × {h}"));
                        self.toast = Some(note);
                    }
                }
                Err(e) => {
                    self.msg = e.clone();
                    self.msg_ok = false;
                    self.live = false;
                    self.toast = Some(format!("长截图失败：{e}"));
                    self.close_overlay(ctx, &format!("长截图失败：{e}"));
                }
            }
            ctx.request_repaint();
        }
        if let Some(res) = ocr_slot().lock().unwrap().take() {
            self.ocr_busy = false;
            match res {
                Ok((text, words)) => {
                    self.page_ocr = text;
                    self.ocr_words = words;
                    // 中文之间不补空格，按词拼成整段
                    let joined = self.ocr_text(&[]);
                    let n = joined.chars().count();
                    self.ocr_sel = None;
                    if self.ocr_words.is_empty() {
                        ctx.copy_text(joined);
                        self.ocr_status =
                            Some(format!("识别到 {n} 个字符 · 已复制到剪贴板 · Esc 返回调整"));
                    } else {
                        // 先整段放进剪贴板，随后拖选哪段就换成哪段
                        ctx.copy_text(joined);
                        self.ocr_status = Some(format!(
                            "识别到 {n} 个字符 · 已全选复制 · 拖动可只复制框住的字 · Esc 返回调整"
                        ));
                    }
                    self.msg_ok = true;
                }
                Err(e) => {
                    self.page_ocr = e.clone();
                    self.ocr_status = Some(e);
                    self.msg_ok = false;
                }
            }
            ctx.request_repaint();
        }
    }

    /// 每帧驱动：取抓屏 / OCR 结果，并在截图进行中铺出全屏遮罩。
    /// 截图不再挂在某个页面上，改由应用外壳每帧调用。
    pub fn tick(&mut self, ctx: &egui::Context) {
        self.poll(ctx);
        // 兜底：抓屏线程万一没回来，主窗口还停在屏幕外，用户会以为程序没了。
        if let Some(t) = self.capture_at {
            if t.elapsed() > Duration::from_secs(4) {
                self.capture_at = None;
                self.busy = false;
                self.live = false;
                self.close_overlay(ctx, "抓屏超时，窗口已恢复");
            }
        }
        // Ctrl+Alt+Shift+S：框选松手后的下一帧在这里真正复制并撤遮罩
        if self.copy_ready {
            self.copy_ready = false;
            self.auto_copy = false;
            self.do_copy();
            dbg(&format!("autocopy done: {}", self.msg));
            let m = self.msg.clone();
            self.toast = Some(m.clone());
            self.close_overlay(ctx, &m);
        }
        if std::env::var("TOOLBOX_LOG").is_ok() {
            use std::io::Write;
            if let Ok(mut f) = std::fs::OpenOptions::new()
                .create(true)
                .append(true)
                .open(std::env::temp_dir().join("tb-tick.log"))
            {
                let _ = writeln!(
                    f,
                    "live={} busy={} shot={} want={} sized={:?}",
                    self.live,
                    self.busy,
                    self.shot.is_some(),
                    self.want_overlay,
                    ctx.screen_rect().size()
                );
            }
        }
        if self.live && self.shot.is_some() {
            self.overlay(ctx);
        }
    }

    pub fn start_capture(&mut self, ctx: &egui::Context) {
        if self.busy {
            return;
        }
        self.busy = true;
        self.capture_at = Some(std::time::Instant::now());
        self.want_overlay = true;
        self.pending_scroll = false;
        self.auto_copy = false;
        self.pending_ctx = Some(ctx.clone());
        if self.prev_size.is_none() {
            self.prev_size = Some(ctx.screen_rect().size());
        }
        self.msg = "正在抓屏…".to_owned();
        // 不最小化：最小化/还原会走 DWM 的滑动动画，用户能明显看到"窗口飞走又飞回来"。
        // 改成把窗口瞬间挪到屏幕外（SWP_NOACTIVATE，无动画），抓完再直接摆成全屏遮罩。
        platform::park_own_window();
        std::thread::spawn(|| {
            std::thread::sleep(Duration::from_millis(90));
            let res = platform::capture_full();
            *shot_slot().lock().unwrap() = Some(res);
        });
    }

    pub fn start_long_shot(&mut self, ctx: &egui::Context) {
        if self.busy {
            return;
        }
        self.scroll_ready = false;
        self.auto_copy = false;
        self.start_capture(ctx);
        self.pending_scroll = true;
        self.msg = "框出要长截的区域，松手后自动滚动拼接".to_owned();
        self.msg_ok = true;
    }

    /// 框选后直接复制到剪贴板，不弹工具条（对应原版 Ctrl+Alt+Shift+S）
    pub fn start_capture_copy(&mut self, ctx: &egui::Context) {
        if self.busy {
            return;
        }
        self.start_capture(ctx);
        self.auto_copy = true;
        self.msg = "框选后直接复制到剪贴板".to_owned();
        self.msg_ok = true;
    }

    fn start_scroll(&mut self, ctx: &egui::Context, delay_secs: u64) {
        let Some((sx, sy, sw, sh)) = self.sel_px() else {
            self.msg = "先截一次图并框出要长截的区域，再回来点开始".to_owned();
            self.msg_ok = false;
            return;
        };
        let (vx, vy, _, _) = platform::virtual_rect();
        let rect = (vx + sx, vy + sy, sw, sh);
        let steps = self.steps.clamp(1, 60);
        let notches = self.notches;
        // 遮罩必须撤掉，否则滚轮事件全被它吃掉，目标窗口一动不动
        self.live = false;
        self.drag = Drag::None;
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        platform::minimize_own_window();
        self.msg = format!("{delay_secs} 秒后开始滚动拼接…");
        self.msg_ok = true;
        self.busy = true;
        self.want_overlay = false;
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(delay_secs.max(1)));
            let res = platform::capture_scrolling(rect, steps, notches, |_, _| {});
            *shot_slot().lock().unwrap() = Some(res);
            std::thread::sleep(Duration::from_millis(60));
            platform::restore_own_window();
        });
    }

    /// 把主窗口撑成整屏无边框置顶（窗口刚恢复时命令可能被丢掉，所以每帧自校正）
    fn cover(&mut self, ctx: &egui::Context) {
        let ppp = ctx.pixels_per_point().max(0.5);
        let (vx, vy, vw, vh) = platform::virtual_rect();
        // 比屏幕少 1px：整块贴满显示器会让窗口进入系统"全屏直通"，
        // 此时窗口合成被绕过，截图/录屏都会拿到旧帧，露 1px 边即可避开。
        let want = egui::vec2(vw as f32 / ppp - 1.0, vh as f32 / ppp - 1.0);
        let off = (ctx.screen_rect().size() - want).length() > 3.0;
        if !self.covered || off {
            if self.cover_tries < 6 {
                self.cover_tries += 1;
                ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(false));
                ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(
                    egui::WindowLevel::AlwaysOnTop,
                ));
                ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(
                    vx as f32, vy as f32,
                )));
                ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(want));
            }
            ctx.request_repaint();
        } else {
            self.covered = true;
        }

        // 窗口此刻还在屏幕外：先在屏幕上"看不见"的地方把尺寸调好、把遮罩画满两帧，
        // 再把它搬回屏幕。这样用户看到的第一帧就是压暗后的画面，
        // 不会出现"首页被拉大成全屏"再变暗的过渡帧。
        if let Some((x, _, _, _)) = platform::own_window_rect() {
            if x <= -30000 {
                if !off {
                    self.park_frames += 1;
                    if self.park_frames >= 2 {
                        platform::own_window_fullscreen(vx, vy, vw, vh);
                    }
                }
                ctx.request_repaint();
            }
        }
    }
    fn close_overlay(&mut self, ctx: &egui::Context, action: &str) {
        dbg(&format!("close_overlay: {action}"));
        if action != "已取消截图" {
            self.remember();
        }
        self.live = false;
        self.drag = Drag::None;
        self.pending_scroll = false;
        self.scroll_ready = false;
        self.cur = None;
        self.editing = None;
        self.ocr_status = None;
        self.ocr_busy = false;
        ctx.send_viewport_cmd(egui::ViewportCommand::Decorations(true));
        ctx.send_viewport_cmd(egui::ViewportCommand::WindowLevel(egui::WindowLevel::Normal));
        let back = self.prev_size.unwrap_or(egui::vec2(1000.0, 720.0));
        ctx.send_viewport_cmd(egui::ViewportCommand::OuterPosition(egui::pos2(120.0, 90.0)));
        ctx.send_viewport_cmd(egui::ViewportCommand::InnerSize(back));
        ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
        // 长截图那条路是 Win32 直接最小化 / 恢复的，egui 记的窗口尺寸会和真实窗口脱节，
        // 光发 ViewportCommand 收不回来，这里再用 Win32 把窗口摆回普通大小。
        let ppp = ctx.pixels_per_point().max(0.5);
        platform::own_window_normal(
            120,
            90,
            (back.x * ppp).round() as i32,
            (back.y * ppp).round() as i32,
        );
        self.covered = false;
        self.cover_tries = 0;
        self.prev_size = None;
        self.msg = action.to_owned();
        self.msg_ok = true;
    }

    fn remember(&mut self) {
        if let Some(img) = self.compose() {
            self.last_tex = None;
            self.last = Some(img);
        }
    }

    // ---------------- 合成 ----------------

    fn sel_px(&self) -> Option<(i32, i32, i32, i32)> {
        let sel = self.sel?;
        let ppp = 1.0;
        let x = (sel.min.x * ppp).round() as i32;
        let y = (sel.min.y * ppp).round() as i32;
        let w = (sel.width() * ppp).round() as i32;
        let h = (sel.height() * ppp).round() as i32;
        if w < 4 || h < 4 {
            return None;
        }
        Some((x, y, w, h))
    }

    fn compose(&self) -> Option<Shot> {
        let shot = self.shot.as_ref()?;
        let (x, y, w, h) = self
            .sel_px()
            .unwrap_or((0, 0, shot.w as i32, shot.h as i32));
        let mut out = shot.crop(x, y, w, h);
        for a in &self.annos {
            draw_anno(&mut out, a, (x as f32, y as f32), 1.0);
        }
        Some(out)
    }

    fn to_image(&self) -> Option<image::DynamicImage> {
        let s = self.compose()?;
        let buf = image::RgbaImage::from_raw(s.w as u32, s.h as u32, s.px.clone())?;
        Some(image::DynamicImage::ImageRgba8(buf))
    }

    fn do_copy(&mut self) {
        let Some(img) = self.compose() else { return };
        match platform::copy_shot(&img) {
            Ok(()) => {
                self.msg = format!("已复制 {} × {} 到剪贴板", img.w, img.h);
                self.msg_ok = true;
            }
            Err(e) => {
                self.msg = e;
                self.msg_ok = false;
            }
        }
    }

    fn do_save(&mut self) {
        let Some(img) = self.compose() else { return };
        let name = format!("shot-{}.png", chrono::Local::now().format("%Y%m%d-%H%M%S"));
        if let Some(path) = rfd::FileDialog::new()
            .add_filter("PNG 图片", &["png"])
            .set_file_name(&name)
            .save_file()
        {
            match platform::save_png(&img, &path) {
                Ok(()) => {
                    self.msg = format!("已保存：{}", path.display());
                    self.msg_ok = true;
                }
                Err(e) => {
                    self.msg = e;
                    self.msg_ok = false;
                }
            }
        }
    }

    fn do_pin(&mut self, ctx: &egui::Context) {
        let Some(img) = self.to_image() else { return };
        pin::request(ctx, "桌面贴图".to_owned(), &img);
    }

    fn do_ocr(&mut self, ctx: &egui::Context) {
        let Some(img) = self.compose() else { return };
        let png = match platform::encode_png(&img) {
            Ok(p) => p,
            Err(e) => {
                self.ocr_status = Some(format!("编码失败：{e}"));
                return;
            }
        };
        // 词框是相对选区像素的，换算成屏幕坐标要加上选区左上角
        let (ox, oy) = match self.sel {
            Some(s) => (s.min.x, s.min.y),
            None => (0.0, 0.0),
        };
        // 词框坐标来自"选区裁剪图"的物理像素，除以 ppp 得到屏幕点
        let scale = ctx.pixels_per_point().max(0.5);
        let use_rapid = crate::config::load().ocr_mode.as_deref() == Some("rapidocr")
            && crate::tools::rapidocr::ready();
        self.ocr_busy = true;
        self.ocr_words.clear();
        self.ocr_sel = None;
        self.ocr_status = Some("正在识别所选区域文字… · Esc 取消".to_owned());
        std::thread::spawn(move || {
            let picked: Result<(String, Vec<(String, (f32, f32, f32, f32))>), String> = if use_rapid {
                crate::tools::rapidocr::recognize_words(&img)
            } else {
                platform::ocr_png_words(&png, "zh-Hans").map(|(text, words)| {
                    let v = words
                        .into_iter()
                        .map(|w| (w.text, (w.x, w.y, w.w, w.h)))
                        .collect();
                    (text, v)
                })
            };
            let res = match picked {
                Ok((text, words)) => {
                    let mapped = words
                        .into_iter()
                        .map(|(t, (x, y, w, h))| {
                            let r = egui::Rect::from_min_size(
                                egui::pos2(ox + x / scale, oy + y / scale),
                                egui::vec2(w / scale, h / scale),
                            );
                            (t, r)
                        })
                        .collect::<Vec<_>>();
                    Ok((text, mapped))
                }
                Err(e) => Err(format!("识别失败：{e}")),
            };
            *ocr_slot().lock().unwrap() = Some(res);
        });
    }

    /// 拖框命中的词下标（按词中心是否落在框里判断，顺序即阅读顺序）
    fn ocr_picked(&self) -> Vec<usize> {
        let Some(r) = self.ocr_sel else {
            return Vec::new();
        };
        let r = norm_rect(r);
        self.ocr_words
            .iter()
            .enumerate()
            .filter(|(_, (_, w))| {
                let c = w.center();
                c.x >= r.min.x && c.x <= r.max.x && c.y >= r.min.y && c.y <= r.max.y
            })
            .map(|(i, _)| i)
            .collect()
    }

    /// 取词拼成文本：中文之间不加空格，西文之间加空格
    fn ocr_text(&self, picked: &[usize]) -> String {
        // 同一行的词直接拼，换行处补 \n：识别结果按行读，别糊成一长条
        let idxs: Vec<usize> = if picked.is_empty() {
            (0..self.ocr_words.len()).collect()
        } else {
            picked.to_vec()
        };
        let mut out = String::new();
        let mut prev: Option<Rect> = None;
        for i in idxs {
            let Some((t, r)) = self.ocr_words.get(i) else {
                continue;
            };
            if let Some(p) = prev {
                let overlap = r.min.y.max(p.min.y) < r.max.y.min(p.max.y) - r.height() * 0.3;
                if overlap {
                    if r.min.x - p.max.x > r.height() * 1.2 {
                        // 同一行但中间隔着一大块（左栏/右栏），用制表符分开
                        out.push('\t');
                    } else if let (Some(a), Some(b)) = (out.chars().last(), t.chars().next()) {
                        if a.is_ascii_alphanumeric() && b.is_ascii_alphanumeric() {
                            out.push(' ');
                        }
                    }
                } else {
                    out.push('\n');
                }
            }
            out.push_str(t);
            prev = Some(*r);
        }
        out
    }

    fn copy_ocr_pick(&mut self) {
        let picked = self.ocr_picked();
        let text = self.ocr_text(&picked);
        let n = text.chars().count();
        if n == 0 {
            self.ocr_status = Some("框里没有识别到文字 · 换个范围再框".to_owned());
            return;
        }
        crate::platform::set_clipboard_text(&text);
        self.ocr_status = Some(format!(
            "已复制 {} 个字 · 可继续拖动改选 · Enter 复制全部 · Esc 返回调整",
            n
        ));
    }

    // ---------------- 遮罩层 ----------------

    fn overlay(&mut self, ctx: &egui::Context) {
        // 长截图：用户框完选区松手，这里接手自动滚动拼接
        if self.scroll_ready {
            self.scroll_ready = false;
            self.pending_scroll = false;
            self.start_scroll(ctx, 1);
            return;
        }
        self.cover(ctx);
        let Some(shot) = self.shot.take() else { return };
        let ppp = ctx.pixels_per_point().max(0.5);
        let screen = ctx.screen_rect();
        if self.tex.is_none() {
            self.tex = Some(ctx.load_texture(
                format!("shot-overlay-{}", self.ver),
                shot.color_image(),
                egui::TextureOptions::NEAREST,
            ));
        }
        let tex_id = self.tex.as_ref().map(|t| t.id());
        ctx.request_repaint_after(std::time::Duration::from_millis(16));

        let bar = self.bar_rect(screen);
        self.bar_cur = bar;
        let bar_hit = if bar == Rect::NOTHING { bar } else { bar.expand(4.0) };
        let mut action: Option<&'static str> = None;
        let mut close = false;

        egui::Area::new(egui::Id::new("shot-overlay"))
            .order(egui::Order::Foreground)
            .fixed_pos(screen.min)
            .show(ctx, |ui| {
                ui.set_clip_rect(screen);
                let (rect, resp) = ui.allocate_exact_size(screen.size(), Sense::click_and_drag());
                let p = ui.painter_at(rect);
                let octx = ui.ctx().clone();
                let pointer = octx.input(|i| i.pointer.hover_pos());
                let over_bar = pointer.map(|q| bar_hit.contains(q)).unwrap_or(false);

                // 底图 + 压暗（原版 alpha 105）
                if let Some(tid) = tex_id {
                    p.image(
                        tid,
                        rect,
                        Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0)),
                        Color32::WHITE,
                    );
                }
                let dim = Color32::from_black_alpha(105);
                match self.sel {
                    Some(sel) => {
                        for hole in [
                            Rect::from_min_max(rect.min, egui::pos2(rect.max.x, sel.min.y)),
                            Rect::from_min_max(egui::pos2(rect.min.x, sel.max.y), rect.max),
                            Rect::from_min_max(
                                egui::pos2(rect.min.x, sel.min.y),
                                egui::pos2(sel.min.x, sel.max.y),
                            ),
                            Rect::from_min_max(
                                egui::pos2(sel.max.x, sel.min.y),
                                egui::pos2(rect.max.x, sel.max.y),
                            ),
                        ] {
                            p.rect_filled(hole, 0.0, dim);
                        }
                    }
                    None => { p.rect_filled(rect, 0.0, dim); }
                }

                // 标注（限制在选区内）
                let pa = match self.sel {
                    Some(sel) => p.with_clip_rect(sel),
                    None => p.clone(),
                };
                for a in &self.annos {
                    paint_anno(&pa, a);
                }
                if let Some(a) = &self.cur {
                    paint_anno(&pa, a);
                }
                if let Some((pos, text)) = &self.editing {
                    p.text(
                        *pos,
                        egui::Align2::LEFT_BOTTOM,
                        if text.is_empty() { "输入文字…" } else { text },
                        egui::FontId::proportional(16.0),
                        self.color,
                    );
                }

                // OCR 词框高亮：拖选到的深一点
                if !self.ocr_words.is_empty() {
                    let picked = self.ocr_picked();
                    for (i, (_, wr)) in self.ocr_words.iter().enumerate() {
                        let on = picked.contains(&i);
                        let c = if on {
                            Color32::from_rgba_unmultiplied(0, 120, 215, 150)
                        } else {
                            Color32::from_rgba_unmultiplied(38, 132, 255, 34)
                        };
                        p.rect_filled(*wr, 1.0, c);
                    }
                    if let Some(r) = self.ocr_sel {
                        let r = norm_rect(r);
                        p.rect_stroke(r, 0.0, Stroke::new(1.0_f32, Color32::WHITE));
                    }
                }

                // 选区边框 + 8 个手柄
                if let Some(sel) = self.sel {
                    p.rect_stroke(sel, 0.0, Stroke::new(1.0_f32, BLUE));
                    if self.tool == Tool::Select && !self.ocr_busy && self.ocr_words.is_empty() {
                        for (_, pt) in handles(sel) {
                            let hr = Rect::from_center_size(pt, egui::vec2(6.0, 6.0));
                            p.rect_filled(hr, 0.0, Color32::WHITE);
                            p.rect_stroke(hr, 0.0, Stroke::new(1.0_f32, BLUE));
                        }
                    }
                }

                // 顶部提示条
                let hint = match &self.ocr_status {
                    Some(s) => s.clone(),
                    None if self.ocr_busy => "正在识别所选区域文字 · Esc 取消".to_owned(),
                    None => match self.sel {
                        Some(sel) => format!(
                            "{} × {} px · 拖动调整 · Enter 复制 · Ctrl+O 识别文字 · Ctrl+T 贴图",
                            (sel.width() * ppp).round(),
                            (sel.height() * ppp).round()
                        ),
                        None if self.pending_scroll => {
                            "拖动框出要长截的区域 · 松手后自动滚动拼接 · Esc 取消".to_owned()
                        }
                        None if self.auto_copy => "拖动框选 · 松手后直接复制到剪贴板".to_owned(),
                        None => "拖动框选 · C 复制颜色 · X 切换 · Esc 取消".to_owned(),
                    },
                };
                let font = egui::FontId::proportional(13.0);
                let tw = p
                    .layout_no_wrap(hint.clone(), font.clone(), Color32::WHITE)
                    .size()
                    .x;
                let hint_rect = Rect::from_min_size(
                    egui::pos2(rect.min.x + 16.0, rect.min.y + 16.0),
                    egui::vec2(tw + 24.0, 30.0),
                );
                p.rect_filled(hint_rect, 0.0, HINT_BG);
                p.text(
                    hint_rect.center(),
                    egui::Align2::CENTER_CENTER,
                    hint,
                    font,
                    Color32::WHITE,
                );

                // 放大镜（工具条盖住时不画）
                if !self.ocr_busy && self.tool == Tool::Select && !over_bar {
                    if let Some(q) = pointer {
                        if rect.contains(q) {
                            self.paint_loupe(&p, &shot, &screen, q);
                        }
                    }
                }

                // 工具条
                if let Some(sel) = self.sel {
                    action = self.toolbar(ui, &p, bar, sel);
                }

                // 右键：有选区先清选区，没选区直接关
                if resp.secondary_clicked() && !over_bar {
                    if self.sel.is_some() {
                        self.sel = None;
                        self.annos.clear();
                        self.redo.clear();
                        self.ocr_status = None;
                        self.ocr_words.clear();
                        self.ocr_sel = None;
                        self.tool = Tool::Select;
                    } else {
                        close = true;
                    }
                }

                // ---- 鼠标 ----
                let hit_px = pointer.map(|q| to_shot(p_to_px(q, ppp), &shot, ppp));
                let ocr_mode = !self.ocr_words.is_empty();
                if resp.drag_started() && !over_bar {
                    if let Some(q) = resp.interact_pointer_pos() {
                        if ocr_mode {
                            // 用真实按下点做起点，避免丢头几个像素
                            let start = octx.input(|i| i.pointer.press_origin()).unwrap_or(q);
                            self.ocr_sel = Some(Rect::from_min_max(start, q));
                        } else {
                            self.begin_drag(q, hit_px);
                        }
                    }
                }
                if resp.dragged() && !over_bar {
                    if let Some(q) = resp.interact_pointer_pos() {
                        if ocr_mode {
                            let start = self.ocr_sel.map(|r| r.min).unwrap_or(q);
                            self.ocr_sel = Some(Rect::from_min_max(start, q));
                        } else {
                            self.update_drag(q, &screen);
                        }
                    }
                }
                if resp.drag_stopped() {
                    dbg("drag_stopped");
                    if ocr_mode {
                        if self.ocr_sel.is_some() {
                            self.copy_ocr_pick();
                        }
                    } else {
                        self.end_drag();
                    }
                }

                // ---- 键盘 ----
                action = action.or_else(|| self.keys(&octx));
                if octx.input(|i| i.key_pressed(egui::Key::Escape)) {
                    match &self.editing {
                        Some(_) => self.editing = None,
                        None if !self.ocr_words.is_empty() => {
                            self.ocr_words.clear();
                            self.ocr_sel = None;
                            self.ocr_status = None;
                        }
                        None if self.ocr_status.take().is_some() => {}
                        None => close = true,
                    }
                }
                if octx.input(|i| i.viewport().close_requested()) {
                    close = true;
                }
            });

        self.shot = Some(shot);

        if let Some(act) = action {
            match act {
                "copy" => {
                    self.do_copy();
                    let m = self.msg.clone();
                    self.close_overlay(ctx, &m);
                }
                "save" => {
                    self.do_save();
                    let m = self.msg.clone();
                    self.close_overlay(ctx, &m);
                }
                "pin" => {
                    self.do_pin(ctx);
                    self.close_overlay(ctx, "已贴到桌面最上层（双击关闭）");
                }
                "ocr" => self.do_ocr(ctx),
                other => self.close_overlay(ctx, other),
            }
        } else if close {
            self.close_overlay(ctx, "已取消截图");
        }
    }

    fn begin_drag(&mut self, q: Pos2, hit_px: Option<Pos2>) {
        let _ = hit_px;
        // 点在工具条上：交给按钮，不动选区
        if self.bar_cur != Rect::NOTHING && self.bar_cur.expand(4.0).contains(q) {
            return;
        }
        // 文字工具：点选区里就开输入框
        if self.tool == Tool::Text {
            if let Some(sel) = self.sel {
                if sel.contains(q) {
                    let txt = self.editing.take().map(|(_, t)| t).unwrap_or_default();
                    if !txt.is_empty() {
                        self.annos.push(Anno {
                            tool: Tool::Text,
                            pts: vec![q],
                            color: self.color,
                            width: self.width,
                            text: txt,
                        });
                    }
                    self.editing = Some((q, String::new()));
                    return;
                }
            }
        }
        // 绘图工具在选区里画
        if self.tool.need_palette() {
            if let Some(sel) = self.sel {
                if sel.contains(q) {
                    self.cur = Some(Anno {
                        tool: self.tool,
                        pts: vec![q],
                        color: self.color,
                        width: self.width,
                        text: String::new(),
                    });
                    self.drag = Drag::Draw;
                    return;
                }
            }
        }
        // 手柄调整
        if let Some(sel) = self.sel {
            if self.tool == Tool::Select {
                for (idx, pt) in handles(sel) {
                    if (pt - q).length() <= 6.0 {
                        self.drag = Drag::Resize(idx, q, sel);
                        return;
                    }
                }
                if sel.contains(q) {
                    self.drag = Drag::Move(q, sel);
                    return;
                }
            }
        }
        // 只剩「移动/调整选区」工具才允许重新框选，绘图工具绝不重选区
        if self.tool != Tool::Select {
            return;
        }
        self.sel = Some(Rect::from_min_size(q, Vec2::ZERO));
        self.annos.clear();
        self.redo.clear();
        self.ocr_status = None;
        self.drag = Drag::New(q);
    }

    fn update_drag(&mut self, q: Pos2, screen: &Rect) {
        let q = egui::pos2(q.x.clamp(screen.min.x, screen.max.x), q.y.clamp(screen.min.y, screen.max.y));
        match self.drag {
            Drag::New(start) => {
                self.sel = Some(Rect::from_two_pos(start, q));
            }
            Drag::Move(start, sel0) => {
                let d = q - start;
                let mut r = sel0.translate(d);
                r = r.translate(clamp_shift(r, *screen));
                self.sel = Some(r);
            }
            Drag::Resize(idx, start, sel0) => {
                let d = q - start;
                let mut min = sel0.min;
                let mut max = sel0.max;
                // 0=TL 1=T 2=TR 3=R 4=BR 5=B 6=BL 7=L
                if matches!(idx, 0 | 6 | 7) {
                    min.x = (sel0.min.x + d.x).min(max.x - 4.0);
                }
                if matches!(idx, 2 | 3 | 4) {
                    max.x = (sel0.max.x + d.x).max(min.x + 4.0);
                }
                if matches!(idx, 0 | 1 | 2) {
                    min.y = (sel0.min.y + d.y).min(max.y - 4.0);
                }
                if matches!(idx, 4 | 5 | 6) {
                    max.y = (sel0.max.y + d.y).max(min.y + 4.0);
                }
                self.sel = Some(Rect::from_min_max(min, max));
            }
            Drag::Draw => {
                if let Some(cur) = self.cur.as_mut() {
                    cur.pts.push(q);
                }
            }
            Drag::None => {}
        }
    }

    fn end_drag(&mut self) {
        if let Drag::Draw = self.drag {
            if let Some(cur) = self.cur.take() {
                if cur.pts.len() > 1 {
                    self.annos.push(cur);
                    self.redo.clear();
                }
            }
        }
        if let Drag::New(_) = self.drag {
            if let Some(sel) = self.sel {
                if sel.width() < 4.0 || sel.height() < 4.0 {
                    self.sel = None;
                } else if self.pending_scroll {
                    // 长截图：框完松手就进入自动滚动
                    self.scroll_ready = true;
                } else if self.auto_copy {
                    // 框完直接复制：不在拖拽回调里做（那时 shot 可能还没就位），
                    // 只立个标记，下一帧 tick 里统一处理
                    self.copy_ready = true;
                }
            }
        }
        self.drag = Drag::None;
    }

    fn keys(&mut self, ctx: &egui::Context) -> Option<&'static str> {
        if self.editing.is_some() {
            return None;
        }
        let (ctrl, shift) = ctx.input(|i| (i.modifiers.ctrl, i.modifiers.shift));
        let key = |k: egui::Key| ctx.input(|i| i.key_pressed(k));
        // 识别完文字后：Ctrl+C / Enter 复制框住的字（没框就整段）
        let ocr_mode = !self.ocr_words.is_empty();
        if ocr_mode && ((ctrl && key(egui::Key::C)) || key(egui::Key::Enter)) {
            let picked = self.ocr_picked();
            let text = self.ocr_text(&picked);
            if !text.is_empty() {
                ctx.copy_text(text.clone());
                self.ocr_status = Some(format!(
                    "已复制 {} 个字 · 可继续拖动改选 · Esc 返回调整",
                    text.chars().count()
                ));
            }
            return None;
        }
        if ctrl && key(egui::Key::C) {
            return Some("copy");
        }
        if ctrl && key(egui::Key::S) {
            return Some("save");
        }
        if ctrl && key(egui::Key::T) {
            return Some("pin");
        }
        if ctrl && key(egui::Key::O) {
            return Some("ocr");
        }
        if ctrl && key(egui::Key::Z) {
            if shift {
                if let Some(a) = self.redo.pop() {
                    self.annos.push(a);
                }
            } else if let Some(a) = self.annos.pop() {
                self.redo.push(a);
            }
            return None;
        }
        if key(egui::Key::Enter) && self.sel.is_some() {
            return Some("copy");
        }
        if !ctrl && key(egui::Key::X) {
            self.show_rgb = !self.show_rgb;
        }
        if !ctrl && key(egui::Key::C) {
            if let Some(px) = self.hover_pixel(ctx) {
                if let Some(shot) = &self.shot {
                    let c = sample(shot, px.0, px.1);
                    ctx.copy_text(if self.show_rgb {
                        format!("rgb({}, {}, {})", c[0], c[1], c[2])
                    } else {
                        format!("#{:02X}{:02X}{:02X}", c[0], c[1], c[2])
                    });
                }
            }
            return Some("已复制颜色并退出");
        }
        // 方向键微调
        let step = if shift { 10.0 } else { 1.0 };
        let (mut dx, mut dy) = (0.0, 0.0);
        if key(egui::Key::ArrowLeft) {
            dx = -step;
        }
        if key(egui::Key::ArrowRight) {
            dx = step;
        }
        if key(egui::Key::ArrowUp) {
            dy = -step;
        }
        if key(egui::Key::ArrowDown) {
            dy = step;
        }
        if dx != 0.0 || dy != 0.0 {
            if let Some(sel) = self.sel {
                let screen = ctx.screen_rect();
                let mut r = sel.translate(egui::vec2(dx, dy));
                r = r.translate(clamp_shift(r, screen));
                self.sel = Some(r);
            }
        }
        None
    }

    fn hover_pixel(&self, ctx: &egui::Context) -> Option<(i32, i32)> {
        let shot = self.shot.as_ref()?;
        let ppp = ctx.pixels_per_point().max(0.5);
        let q = ctx.input(|i| i.pointer.hover_pos())?;
        let px = to_shot(p_to_px(q, ppp), shot, ppp);
        Some((px.x as i32, px.y as i32))
    }

    // ---------------- 放大镜 ----------------

    fn loupe_rect(&self, screen: &Rect, q: Pos2, bar: Option<Rect>) -> Rect {
        let mut x = q.x + 24.0;
        let mut y = q.y + 24.0;
        if x + LOUPE_W > screen.max.x - 8.0 {
            x = q.x - LOUPE_W - 24.0;
        }
        if y + LOUPE_H > screen.max.y - 8.0 {
            y = q.y - LOUPE_H - 24.0;
        }
        x = x.clamp(screen.min.x + 8.0, (screen.max.x - LOUPE_W - 8.0).max(screen.min.x + 8.0));
        y = y.clamp(screen.min.y + 8.0, (screen.max.y - LOUPE_H - 8.0).max(screen.min.y + 8.0));
        let mut r = Rect::from_min_size(egui::pos2(x, y), egui::vec2(LOUPE_W, LOUPE_H));
        if let Some(b) = bar {
            if r.intersects(b) {
                let above = b.min.y - LOUPE_H - 8.0;
                let below = b.max.y + 8.0;
                if above >= screen.min.y + 8.0 {
                    r = r.translate(egui::vec2(0.0, above - r.min.y));
                } else if below + LOUPE_H <= screen.max.y - 8.0 {
                    r = r.translate(egui::vec2(0.0, below - r.min.y));
                }
            }
        }
        r
    }

    fn paint_loupe(&self, p: &egui::Painter, shot: &Shot, screen: &Rect, q: Pos2) {
        let b = self.bar_rect(*screen);
        let bar_opt = if b == Rect::NOTHING { None } else { Some(b) };
        let box_rect = self.loupe_rect(screen, q, bar_opt);
        p.rect_filled(box_rect, 6.0, Color32::WHITE);
        p.rect_stroke(box_rect, 6.0, Stroke::new(1.0_f32, SOFT_BORDER));

        let ppp = 1.0_f32;
        let cx = (q.x * ppp) as i32;
        let cy = (q.y * ppp) as i32;
        let cell = LOUPE_ZOOM;
        let size = LOUPE_SRC as f32 * cell;
        let grid = Rect::from_min_size(
            egui::pos2(
                box_rect.min.x + ((LOUPE_W - size) / 2.0).max(0.0),
                box_rect.min.y + 8.0,
            ),
            egui::vec2(size, size),
        );
        let half = LOUPE_SRC / 2;
        for dy in 0..LOUPE_SRC {
            for dx in 0..LOUPE_SRC {
                let c = sample(shot, cx - half + dx, cy - half + dy);
                let cr = Rect::from_min_size(
                    grid.min + egui::vec2(dx as f32 * cell, dy as f32 * cell),
                    egui::vec2(cell, cell),
                );
                p.rect_filled(
                    cr,
                    0.0,
                    Color32::from_rgb(c[0], c[1], c[2]),
                );
            }
        }
        let gridline = Color32::from_rgba_unmultiplied(255, 255, 255, 60);
        for i in 1..LOUPE_SRC {
            let x = grid.min.x + i as f32 * cell;
            p.line_segment([egui::pos2(x, grid.min.y), egui::pos2(x, grid.max.y)], Stroke::new(1.0_f32, gridline));
            let y = grid.min.y + i as f32 * cell;
            p.line_segment([egui::pos2(grid.min.x, y), egui::pos2(grid.max.x, y)], Stroke::new(1.0_f32, gridline));
        }
        let center = Rect::from_min_size(
            grid.min + egui::vec2(half as f32 * cell, half as f32 * cell),
            egui::vec2(cell, cell),
        );
        p.rect_stroke(center.expand(1.0), 0.0, Stroke::new(1.0_f32, Color32::BLACK));
        p.rect_stroke(center, 0.0, Stroke::new(1.0_f32, Color32::WHITE));
        p.rect_stroke(grid, 0.0, Stroke::new(1.0_f32, SOFT_BORDER));

        let c = sample(shot, cx, cy);
        let color = Color32::from_rgb(c[0], c[1], c[2]);
        let swatch = Rect::from_min_size(
            egui::pos2(box_rect.min.x + 12.0, box_rect.min.y + 172.0),
            egui::vec2(28.0, 32.0),
        );
        p.rect_filled(swatch, 3.0, color);
        p.rect_stroke(swatch, 3.0, Stroke::new(1.0_f32, SOFT_BORDER));
        let hex = format!("#{:02X}{:02X}{:02X}", c[0], c[1], c[2]);
        let rgb = format!("rgb({}, {}, {})", c[0], c[1], c[2]);
        let (main, other) = if self.show_rgb { (rgb, hex) } else { (hex, rgb) };
        p.text(
            egui::pos2(box_rect.min.x + 50.0, box_rect.min.y + 176.0),
            egui::Align2::LEFT_TOP,
            main,
            egui::FontId::proportional(13.0),
            HINT_BG,
        );
        p.text(
            egui::pos2(box_rect.min.x + 50.0, box_rect.min.y + 194.0),
            egui::Align2::LEFT_TOP,
            other,
            egui::FontId::proportional(12.0),
            SUBTLE,
        );
        let (vx, vy, _, _) = platform::virtual_rect();
        p.text(
            egui::pos2(box_rect.min.x + 12.0, box_rect.min.y + 214.0),
            egui::Align2::LEFT_TOP,
            format!("X: {}   Y: {}", vx + cx, vy + cy),
            egui::FontId::proportional(11.0),
            SUBTLE,
        );
        p.text(
            egui::pos2(box_rect.min.x + 12.0, box_rect.min.y + 232.0),
            egui::Align2::LEFT_TOP,
            format!(
                "C 复制{}并退出 · X 切换",
                if self.show_rgb { "RGB" } else { "HEX" }
            ),
            egui::FontId::proportional(11.0),
            SUBTLE,
        );
    }

    // ---------------- 工具条 ----------------

    fn bar_size(&self) -> Vec2 {
        // 12 个 30px 按钮 + 间距 2 + 两条分隔线 + 内边距 6
        let w = 12.0 * 30.0 + 11.0 * 2.0 + 2.0 * 8.0 + 12.0;
        let h = if self.tool.need_palette() { 66.0 } else { 42.0 };
        egui::vec2(w, h)
    }

    fn bar_rect(&self, screen: Rect) -> Rect {
        let Some(sel) = self.sel else {
            return Rect::NOTHING;
        };
        let size = self.bar_size();
        let mut x = sel.max.x - size.x;
        x = x.min(screen.max.x - size.x - 8.0).max(screen.min.x + 8.0);
        let mut y = sel.max.y + 12.0;
        if y + size.y > screen.max.y - 8.0 {
            y = sel.min.y - size.y - 12.0;
        }
        y = y.max(screen.min.y + 8.0).min(screen.max.y - size.y - 8.0);
        Rect::from_min_size(egui::pos2(x, y), size)
    }

    /// 画工具条并处理点击；返回要执行的动作
    fn toolbar(
        &mut self,
        ui: &mut Ui,
        p: &egui::Painter,
        bar: Rect,
        sel: Rect,
    ) -> Option<&'static str> {
        let _ = sel;
        if bar == Rect::NOTHING {
            return None;
        }
        let mut action = None;
        p.rect_filled(bar, 6.0, Color32::WHITE);
        p.rect_stroke(bar, 6.0, Stroke::new(1.0_f32, PANEL_BORDER));

        let names = [
            "select", "rectangle", "arrow", "pen", "text", "undo", "redo", "ocr", "save", "pin",
            "copy", "cancel",
        ];
        let mut x = bar.min.x + 6.0;
        let y = bar.min.y + 6.0;
        for (i, name) in names.iter().enumerate() {
            let btn = Rect::from_min_size(egui::pos2(x, y), egui::vec2(30.0, 30.0));
            let id = egui::Id::new(("shot-btn", name));
            let resp = ui.interact(btn, id, Sense::click());
            let checked = match *name {
                "select" => self.tool == Tool::Select,
                "rectangle" => self.tool == Tool::Rect,
                "arrow" => self.tool == Tool::Arrow,
                "pen" => self.tool == Tool::Pen,
                "text" => self.tool == Tool::Text,
                _ => false,
            };
            let enabled = match *name {
                "undo" => !self.annos.is_empty(),
                "redo" => !self.redo.is_empty(),
                _ => !self.ocr_busy || *name == "cancel",
            };
            if checked {
                p.rect_filled(btn, 4.0, CHECKED_BG);
            } else if resp.hovered() {
                p.rect_filled(btn, 4.0, HOVER_BG);
            }
            let ink = if !enabled {
                Color32::from_gray(180)
            } else if matches!(*name, "pin" | "copy") {
                BLUE
            } else {
                INK
            };
            draw_icon(p, icon_rect(btn), name, ink);
            if resp.clicked() && enabled {
                match *name {
                    "select" => self.tool = Tool::Select,
                    "rectangle" => self.tool = Tool::Rect,
                    "arrow" => self.tool = Tool::Arrow,
                    "pen" => self.tool = Tool::Pen,
                    "text" => self.tool = Tool::Text,
                    "undo" => {
                        if let Some(a) = self.annos.pop() {
                            self.redo.push(a);
                        }
                    }
                    "redo" => {
                        if let Some(a) = self.redo.pop() {
                            self.annos.push(a);
                        }
                    }
                    "ocr" => action = Some("ocr"),
                    "save" => action = Some("save"),
                    "pin" => action = Some("pin"),
                    "copy" => action = Some("copy"),
                    "cancel" => action = Some("已取消截图"),
                    _ => {}
                }
            }
            resp.on_hover_text(tooltip(name));
            x += 30.0 + 2.0;
            if *name == "text" || *name == "redo" {
                let line_x = x + 3.0;
                p.line_segment(
                    [
                        egui::pos2(line_x, bar.min.y + 9.0),
                        egui::pos2(line_x, bar.min.y + 33.0),
                    ],
                    Stroke::new(1.0_f32, Color32::from_rgb(0xE3, 0xE8, 0xEF)),
                );
                x += 8.0;
            }
            let _ = i;
        }

        // 调色板 + 线宽（只在绘图工具下显示，原版如此）
        if self.tool.need_palette() {
            let row_y = bar.min.y + 42.0;
            let mut cx = bar.min.x + 8.0;
            for (i, c) in PALETTE.iter().enumerate() {
                let dot = Rect::from_center_size(
                    egui::pos2(cx + 9.0, row_y + 9.0),
                    egui::vec2(18.0, 18.0),
                );
                let resp = ui.interact(dot, egui::Id::new(("shot-color", i)), Sense::click());
                p.rect_filled(dot, 9.0, *c);
                let border = if self.color == *c {
                    Stroke::new(2.0_f32, BLUE)
                } else {
                    Stroke::new(1.0_f32, SOFT_BORDER)
                };
                p.rect_stroke(dot, 9.0, border);
                if resp.clicked() {
                    self.color = *c;
                }
                resp.on_hover_text(format!(
                    "#{:02X}{:02X}{:02X}",
                    c.r(),
                    c.g(),
                    c.b()
                ));
                cx += 18.0 + 7.0;
            }
            cx += 10.0;
            for (i, w) in WIDTHS.iter().enumerate() {
                let b = Rect::from_min_size(egui::pos2(cx, row_y - 2.0), egui::vec2(24.0, 22.0));
                let resp = ui.interact(b, egui::Id::new(("shot-width", i)), Sense::click());
                if self.width == *w {
                    p.rect_filled(b, 4.0, CHECKED_BG);
                } else if resp.hovered() {
                    p.rect_filled(b, 4.0, HOVER_BG);
                }
                p.circle_filled(b.center(), w / 2.0 + 1.0, INK);
                if resp.clicked() {
                    self.width = *w;
                }
                resp.on_hover_text(format!("{w} px"));
                cx += 24.0 + 2.0;
            }
        }

        // 状态行（OCR 提示）：画在工具条下方的一小条深色胶囊上，别再重涂工具条本体，
        // 否则会把图标整片盖成一块白板。
        if let Some(status) = self.ocr_status.clone() {
            let font = egui::FontId::proportional(12.5);
            let tw = p
                .layout_no_wrap(status.clone(), font.clone(), Color32::WHITE)
                .size()
                .x;
            let pill = Rect::from_min_size(
                egui::pos2(bar.min.x + 2.0, bar.max.y + 6.0),
                egui::vec2(tw + 16.0, 22.0),
            );
            p.rect_filled(pill, 4.0, HINT_BG);
            p.text(
                pill.center(),
                egui::Align2::CENTER_CENTER,
                status,
                font,
                Color32::WHITE,
            );
        }
        action
    }

    // ---------------- 主页面 ----------------

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);
        if !self.autostarted {
            self.autostarted = true;
            if std::env::var("TOOLBOX_SHOT").is_ok() && !self.busy {
                self.start_capture(ctx);
            }
        }

        widgets::hint(
            ui,
            "区域截屏：屏幕变暗后拖框选区，工具条可标注 / 取色 / 识别文字 / 贴到桌面",
        );
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            if ui
                .add_enabled(!self.busy, egui::Button::new("开始截图"))
                .clicked()
            {
                self.start_capture(ctx);
            }
            widgets::hint(ui, "Enter 复制 · Ctrl+S 保存 · Ctrl+T 贴图 · Ctrl+O 识别 · Esc 取消");
            if self.busy {
                ui.spinner();
            }
        });
        ui.add_space(4.0);
        widgets::status(ui, self.msg_ok, &self.msg);

        ui.horizontal(|ui| {
            if ui.button("贴剪贴板图片").clicked() {
                match platform::clipboard_image() {
                    Ok(shot) => {
                        match image::RgbaImage::from_raw(
                            shot.w as u32,
                            shot.h as u32,
                            shot.px.clone(),
                        ) {
                            Some(buf) => {
                                let img = image::DynamicImage::ImageRgba8(buf);
                                pin::request(ctx, "桌面贴图".to_owned(), &img);
                                self.msg = "已把剪贴板图片贴到最上层".to_owned();
                                self.msg_ok = true;
                            }
                            None => {
                                self.msg = "剪贴板图片解析失败".to_owned();
                                self.msg_ok = false;
                            }
                        }
                    }
                    Err(e) => {
                        self.msg = e;
                        self.msg_ok = false;
                    }
                }
            }
            if ui.button("隐藏全部贴图").clicked() {
                pin::set_hidden_all(true);
            }
            if ui.button("显示全部贴图").clicked() {
                pin::set_hidden_all(false);
            }
            widgets::hint(ui, "贴图窗口滚轮缩放 · Ctrl+滚轮调透明度 · 拖拽移动 · 双击/Esc 隐藏 · Delete 关闭");
        });

        // 遮罩由应用外壳每帧 tick 驱动（截图不再是页面）
    }
}

// ---------------- 工具函数 ----------------

/// 长图落到「图片\系统工具箱」下，返回实际路径
fn save_long_shot(shot: &Shot) -> Option<std::path::PathBuf> {
    let base = if cfg!(windows) {
        std::env::var_os("USERPROFILE").map(std::path::PathBuf::from)
    } else {
        std::env::var_os("HOME").map(std::path::PathBuf::from)
    }?;
    let dir = base.join("Pictures").join("系统工具箱");
    let _ = std::fs::create_dir_all(&dir);
    let name = format!("长截图-{}.png", chrono::Local::now().format("%Y%m%d-%H%M%S"));
    let path = dir.join(name);
    platform::save_png(shot, &path).ok()?;
    Some(path)
}

/// 临时诊断日志（TOOLBOX_LOG=1 时写 %TEMP%\tb-run.log）
fn dbg(s: &str) {
    if std::env::var("TOOLBOX_LOG").is_err() {
        return;
    }
    use std::io::Write;
    if let Ok(mut f) = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(std::env::temp_dir().join("tb-run.log"))
    {
        let _ = writeln!(f, "{s}");
    }
}

fn p_to_px(p: Pos2, ppp: f32) -> Pos2 {
    egui::pos2(p.x * ppp, p.y * ppp)
}

fn to_shot(p: Pos2, shot: &Shot, _ppp: f32) -> Pos2 {
    egui::pos2(
        p.x.clamp(0.0, shot.w as f32 - 1.0),
        p.y.clamp(0.0, shot.h as f32 - 1.0),
    )
}

fn clamp_shift(r: Rect, screen: Rect) -> Vec2 {
    let mut dx = 0.0;
    let mut dy = 0.0;
    if r.min.x < screen.min.x {
        dx = screen.min.x - r.min.x;
    }
    if r.max.x > screen.max.x {
        dx = screen.max.x - r.max.x;
    }
    if r.min.y < screen.min.y {
        dy = screen.min.y - r.min.y;
    }
    if r.max.y > screen.max.y {
        dy = screen.max.y - r.max.y;
    }
    egui::vec2(dx, dy)
}

fn handles(sel: Rect) -> [(usize, Pos2); 8] {
    let c = sel.center();
    [
        (0, sel.min),
        (1, egui::pos2(c.x, sel.min.y)),
        (2, sel.max),
        (3, egui::pos2(sel.max.x, c.y)),
        (4, egui::pos2(c.x, sel.max.y)),
        (5, sel.max),
        (6, egui::pos2(sel.min.x, sel.max.y)),
        (7, sel.min),
    ]
    .map(|(i, p)| {
        let p = match i {
            2 => sel.max,
            5 => egui::pos2(c.x, sel.max.y),
            6 => egui::pos2(sel.min.x, sel.max.y),
            _ => p,
        };
        (i, p)
    })
}

fn icon_rect(btn: Rect) -> Rect {
    Rect::from_center_size(btn.center(), egui::vec2(20.0, 20.0))
}

fn tooltip(name: &str) -> &'static str {
    match name {
        "select" => "移动 / 调整选区",
        "rectangle" => "矩形",
        "arrow" => "箭头",
        "pen" => "画笔",
        "text" => "文字 · 点选区直接输入",
        "undo" => "撤销 · Ctrl+Z",
        "redo" => "重做 · Ctrl+Shift+Z",
        "ocr" => "识别文字 · Ctrl+O",
        "save" => "保存 PNG · Ctrl+S",
        "pin" => "贴到桌面 · Ctrl+T · 不改剪贴板",
        "copy" => "复制并完成 · Enter / Ctrl+C",
        _ => "取消 · Esc",
    }
}

fn draw_icon(p: &egui::Painter, r: Rect, name: &str, color: Color32) {
    let s = Stroke::new(1.6_f32, color);
    let u = |x: f32, y: f32| -> Pos2 { egui::pos2(r.min.x + x, r.min.y + y) };
    match name {
        "select" => {
            p.add(egui::Shape::convex_polygon(
                vec![u(4.0, 2.0), u(15.0, 11.0), u(10.0, 12.0), u(8.0, 17.0)],
                Color32::TRANSPARENT,
                Stroke::new(1.6_f32, color),
            ));
        }
        "rectangle" => {
            p.rect_stroke(
                Rect::from_min_max(u(3.0, 4.0), u(17.0, 16.0)),
                0.0,
                s,
            );
        }
        "arrow" => {
            p.line_segment([u(3.0, 16.0), u(16.0, 3.0)], s);
            p.line_segment([u(9.0, 3.0), u(16.0, 3.0)], s);
            p.line_segment([u(16.0, 3.0), u(16.0, 10.0)], s);
        }
        "pen" => {
            let pts: Vec<Pos2> = (0..=16)
                .map(|i| {
                    let t = i as f32 / 16.0;
                    let x = 2.0 + t * 16.0;
                    let y = 8.0 + (t * std::f32::consts::TAU).sin() * 5.0;
                    u(x, y)
                })
                .collect();
            p.add(egui::Shape::line(pts, s));
        }
        "text" => {
            p.line_segment([u(3.0, 4.0), u(17.0, 4.0)], s);
            p.line_segment([u(10.0, 4.0), u(10.0, 17.0)], s);
            p.line_segment([u(6.0, 17.0), u(14.0, 17.0)], s);
        }
        "undo" | "redo" => {
            let flip = |x: f32| if name == "redo" { 20.0 - x } else { x };
            p.line_segment([u(flip(3.0), 4.0), u(flip(3.0), 10.0)], s);
            p.line_segment([u(flip(3.0), 10.0), u(flip(9.0), 10.0)], s);
            p.circle_stroke(u(flip(10.5), 11.0), 5.5, s);
        }
        "ocr" => {
            for (a, b) in [
                (u(2.0, 6.0), u(2.0, 2.0)),
                (u(2.0, 2.0), u(6.0, 2.0)),
                (u(14.0, 2.0), u(18.0, 2.0)),
                (u(18.0, 2.0), u(18.0, 6.0)),
                (u(2.0, 14.0), u(2.0, 18.0)),
                (u(2.0, 18.0), u(6.0, 18.0)),
                (u(14.0, 18.0), u(18.0, 18.0)),
                (u(18.0, 18.0), u(18.0, 14.0)),
            ] {
                p.line_segment([a, b], s);
            }
            p.text(u(10.0, 10.0), egui::Align2::CENTER_CENTER, "A", egui::FontId::proportional(9.0), color);
        }
        "save" => {
            p.rect_stroke(Rect::from_min_max(u(3.0, 3.0), u(17.0, 17.0)), 0.0, s);
            p.rect_stroke(Rect::from_min_max(u(6.0, 3.0), u(14.0, 8.0)), 0.0, s);
            p.rect_stroke(Rect::from_min_max(u(6.0, 12.0), u(14.0, 17.0)), 0.0, s);
        }
        "pin" => {
            p.line_segment([u(6.0, 3.0), u(14.0, 3.0)], s);
            p.line_segment([u(7.0, 3.0), u(7.0, 8.0)], s);
            p.line_segment([u(13.0, 3.0), u(13.0, 8.0)], s);
            p.add(egui::Shape::convex_polygon(
                vec![u(7.0, 8.0), u(4.0, 12.0), u(16.0, 12.0), u(13.0, 8.0)],
                Color32::TRANSPARENT,
                Stroke::new(1.6_f32, color),
            ));
            p.line_segment([u(10.0, 12.0), u(10.0, 18.0)], s);
        }
        "copy" => {
            p.rect_stroke(Rect::from_min_max(u(3.0, 3.0), u(13.0, 14.0)), 0.0, s);
            p.rect_stroke(Rect::from_min_max(u(7.0, 7.0), u(17.0, 18.0)), 0.0, s);
        }
        _ => {
            p.line_segment([u(5.0, 5.0), u(15.0, 15.0)], s);
            p.line_segment([u(5.0, 15.0), u(15.0, 5.0)], s);
        }
    }
}

fn paint_anno(p: &egui::Painter, a: &Anno) {
    let stroke = Stroke::new(a.width, a.color);
    match a.tool {
        Tool::Rect => {
            if let (Some(f), Some(l)) = (a.pts.first(), a.pts.last()) {
                p.rect_stroke(Rect::from_two_pos(*f, *l), 0.0, stroke);
            }
        }
        Tool::Arrow => {
            if a.pts.len() >= 2 {
                let f = a.pts[0];
                let l = *a.pts.last().unwrap();
                p.line_segment([f, l], stroke);
                arrow_head(p, f, l, stroke);
            }
        }
        Tool::Pen => {
            if a.pts.len() >= 2 {
                p.add(egui::Shape::line(a.pts.clone(), stroke));
            }
        }
        Tool::Text => {
            if let Some(pos) = a.pts.first() {
                p.text(
                    *pos,
                    egui::Align2::LEFT_BOTTOM,
                    &a.text,
                    egui::FontId::proportional(16.0),
                    a.color,
                );
            }
        }
        Tool::Select => {}
    }
}

fn arrow_head(p: &egui::Painter, from: Pos2, to: Pos2, stroke: Stroke) {
    let v = to - from;
    let len = v.length().max(0.01);
    let dir = v / len;
    let size = 12.0;
    for a in [2.5_f32, -2.5] {
        let rot = egui::vec2(
            dir.x * a.cos() - dir.y * a.sin(),
            dir.x * a.sin() + dir.y * a.cos(),
        ) * size;
        p.line_segment([to, to + rot], stroke);
    }
}

fn sample(shot: &Shot, x: i32, y: i32) -> [u8; 3] {
    let x = x.clamp(0, shot.w as i32 - 1) as usize;
    let y = y.clamp(0, shot.h as i32 - 1) as usize;
    let i = (y * shot.w + x) * 4;
    [shot.px[i], shot.px[i + 1], shot.px[i + 2]]
}

/// 把标注画进像素缓冲（保存 / 复制 / 贴图用），origin 是选区左上角
fn draw_anno(img: &mut Shot, a: &Anno, origin: (f32, f32), scale: f32) {
    let (ox, oy) = origin;
    let put_col = [a.color.r(), a.color.g(), a.color.b(), 255];
    let thick = ((a.width * scale) / 2.0).round().max(1.0) as i32;
    let to = |p: Pos2| -> (i32, i32) {
        (
            ((p.x - ox) * scale) as i32,
            ((p.y - oy) * scale) as i32,
        )
    };
    match a.tool {
        Tool::Rect => {
            if let (Some(f), Some(l)) = (a.pts.first(), a.pts.last()) {
                let (x0, y0) = to(*f);
                let (x1, y1) = to(*l);
                let (lx, rx) = (x0.min(x1), x0.max(x1));
                let (ty, by) = (y0.min(y1), y0.max(y1));
                line(img, lx, ty, rx, ty, put_col, thick);
                line(img, lx, by, rx, by, put_col, thick);
                line(img, lx, ty, lx, by, put_col, thick);
                line(img, rx, ty, rx, by, put_col, thick);
            }
        }
        Tool::Arrow => {
            if a.pts.len() >= 2 {
                let (x0, y0) = to(a.pts[0]);
                let (x1, y1) = to(*a.pts.last().unwrap());
                line(img, x0, y0, x1, y1, put_col, thick);
                let dx = (x1 - x0) as f32;
                let dy = (y1 - y0) as f32;
                let len = (dx * dx + dy * dy).sqrt().max(1.0);
                let (ux, uy) = (dx / len, dy / len);
                for s in [2.5_f32, -2.5] {
                    let (c, si) = (s.cos(), s.sin());
                    let hx = ((ux * c - uy * si) * 12.0 * scale) as i32;
                    let hy = ((ux * si + uy * c) * 12.0 * scale) as i32;
                    line(img, x1, y1, x1 + hx, y1 + hy, put_col, thick);
                }
            }
        }
        Tool::Pen => {
            for w in a.pts.windows(2) {
                let (x0, y0) = to(w[0]);
                let (x1, y1) = to(w[1]);
                line(img, x0, y0, x1, y1, put_col, thick);
            }
        }
        Tool::Text => {
            if let Some(pos) = a.pts.first() {
                draw_text(img, &a.text, to(*pos), put_col, (16.0 * scale) as u8);
            }
        }
        Tool::Select => {}
    }
}

/// 极简 5×7 点阵字体，够画数字、字母和常见符号（像素烘焙用）
fn draw_text(img: &mut Shot, text: &str, at: (i32, i32), col: [u8; 4], px: u8) {
    let scale = (px as f32 / 7.0).round().max(1.0) as i32;
    let mut x = at.0;
    let y = at.1 - 7 * scale;
    for ch in text.chars() {
        if ch == ' ' {
            x += 4 * scale;
            continue;
        }
        let glyph = glyph(ch);
        for (row, bits) in glyph.iter().enumerate() {
            for c in 0..5 {
                if bits & (1 << (4 - c)) != 0 {
                    for sy in 0..scale {
                        for sx in 0..scale {
                            put(
                                img,
                                x + c as i32 * scale + sx,
                                y + row as i32 * scale + sy,
                                col,
                            );
                        }
                    }
                }
            }
        }
        x += 6 * scale;
    }
}

fn glyph(ch: char) -> [u8; 7] {
    match ch.to_ascii_uppercase() {
        '0' => [0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E],
        '1' => [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
        '2' => [0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F],
        '3' => [0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E],
        '4' => [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
        '5' => [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
        '6' => [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
        '7' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
        '8' => [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
        '9' => [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
        'A' => [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'B' => [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
        'C' => [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
        'D' => [0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E],
        'E' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
        'F' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
        'G' => [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
        'H' => [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'I' => [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
        'K' => [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
        'L' => [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
        'M' => [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
        'N' => [0x11, 0x19, 0x19, 0x15, 0x15, 0x13, 0x13],
        'O' => [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'P' => [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
        'R' => [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
        'S' => [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
        'T' => [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
        'U' => [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'V' => [0x11, 0x11, 0x11, 0x11, 0x0A, 0x0A, 0x04],
        'W' => [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11],
        'X' => [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
        'Y' => [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
        'Z' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
        '.' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C],
        '-' => [0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00],
        '_' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F],
        ':' => [0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00],
        '!' => [0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04],
        '?' => [0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04],
        '/' => [0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10],
        _ => [0x1F, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1F],
    }
}

fn line(img: &mut Shot, x0: i32, y0: i32, x1: i32, y1: i32, col: [u8; 4], thick: i32) {
    let (mut x, mut y) = (x0, y0);
    let dx = (x1 - x0).abs();
    let dy = -(y1 - y0).abs();
    let sx = if x0 < x1 { 1 } else { -1 };
    let sy = if y0 < y1 { 1 } else { -1 };
    let mut err = dx + dy;
    loop {
        for oy in -thick..=thick {
            for ox in -thick..=thick {
                put(img, x + ox, y + oy, col);
            }
        }
        if x == x1 && y == y1 {
            break;
        }
        let e2 = 2 * err;
        if e2 >= dy {
            err += dy;
            x += sx;
        }
        if e2 <= dx {
            err += dx;
            y += sy;
        }
    }
}

fn put(img: &mut Shot, x: i32, y: i32, col: [u8; 4]) {
    if x < 0 || y < 0 || x >= img.w as i32 || y >= img.h as i32 {
        return;
    }
    let i = (y as usize * img.w + x as usize) * 4;
    img.px[i] = col[0];
    img.px[i + 1] = col[1];
    img.px[i + 2] = col[2];
    img.px[i + 3] = col[3];
}