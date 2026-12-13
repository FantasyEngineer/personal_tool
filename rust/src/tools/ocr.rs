use crate::platform::{self, Shot};
use crate::ui::widgets;
use egui::Ui;
use std::sync::mpsc::{channel, Receiver};
use std::time::{Duration, Instant};

/// 后台任务：直接给图片字节，或者进入「悬停选窗口」模式
enum Job {
    Bytes { label: String, bytes: Vec<u8> },
    Hover,
    FullScreen,
}

type Done = (String, u128, Option<Shot>, String);

pub struct OcrTool {
    lang: usize,
    text: String,
    msg: String,
    msg_ok: bool,
    busy: bool,
    rx: Option<Receiver<Result<Done, String>>>,
    source: String,
    preview: Option<egui::TextureHandle>,
    ver: u64,
    hover_secs: f32,
}

const LANGS: &[(&str, &str)] = &[
    ("跟随系统", ""),
    ("中文简体", "zh-Hans"),
    ("中文繁体", "zh-Hant"),
    ("英语", "en-US"),
    ("日语", "ja-JP"),
];

impl Default for OcrTool {
    fn default() -> Self {
        Self {
            lang: 0,
            text: String::new(),
            msg: "点「悬停识别」→ 窗口最小化 → 鼠标移到目标窗口上停一下，自动截取并识别".to_owned(),
            msg_ok: true,
            busy: false,
            rx: None,
            source: String::new(),
            preview: None,
            ver: 0,
            hover_secs: 1.0,
        }
    }
}

impl OcrTool {
    fn start(&mut self, ctx: &egui::Context, job: Job) {
        let lang = LANGS[self.lang].1.to_owned();
        let hover_secs = self.hover_secs;
        // 识别引擎按设置来：system / rapidocr / llm（llm 暂未接入，走系统）
        let mode = crate::config::load().ocr_mode.unwrap_or_else(|| "system".to_owned());
        self.busy = true;
        self.text.clear();
        self.source.clear();
        self.msg = match job {
            Job::Hover => "已最小化：把鼠标移到要识别的窗口上，停住或单击一下".to_owned(),
            Job::FullScreen => "整屏截取中…".to_owned(),
            Job::Bytes { .. } => "识别中…".to_owned(),
        };
        self.msg_ok = true;

        // 除了选文件，其余都要先把自己藏起来，别挡住要识别的窗口
        if !matches!(job, Job::Bytes { .. }) {
            ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(true));
        }

        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx2 = ctx.clone();

        std::thread::spawn(move || {
            let res = (|| -> Result<Done, String> {
                let started = Instant::now();
                let (shot, label) = match job {
                    Job::Bytes { label, bytes } => {
                        if mode == "rapidocr" {
                            let shot = bytes_to_shot(&bytes)?;
                            let text = crate::tools::rapidocr::recognize(&shot)?;
                            return Ok((text, started.elapsed().as_millis(), Some(shot), label));
                        }
                        let text = platform::ocr_png(&bytes, &lang)?;
                        return Ok((text, started.elapsed().as_millis(), None, label));
                    }
                    Job::FullScreen => {
                        std::thread::sleep(Duration::from_millis(600));
                        (platform::capture_full()?, "整屏".to_owned())
                    }
                    Job::Hover => {
                        std::thread::sleep(Duration::from_millis(450));
                        let hwnd = wait_for_window(hover_secs)?;
                        let title = platform::window_title(hwnd);
                        (platform::capture_window(hwnd)?, title)
                    }
                };

                let text = if mode == "rapidocr" {
                    crate::tools::rapidocr::recognize(&shot)?
                } else {
                    recognize_shot(&shot, &lang)?
                };
                Ok((text, started.elapsed().as_millis(), Some(shot), label))
            })();

            // 窗口最小化时 UI 线程不会跑，这里直接把它叫回来
            platform::restore_own_window();
            let _ = tx.send(res);
            ctx2.request_repaint();
        });
    }

    fn poll(&mut self, ctx: &egui::Context) {
        let Some(rx) = self.rx.take() else { return };
        match rx.try_recv() {
            Ok(Ok((text, ms, shot, label))) => {
                self.text = if text.trim().is_empty() {
                    "（这张图里没识别出文字）".to_owned()
                } else {
                    text
                };
                self.msg = format!(
                    "{} 行 / {} 字，用时 {ms} ms",
                    self.text.lines().count(),
                    self.text.chars().count()
                );
                self.msg_ok = true;
                self.source = label;
                self.busy = false;
                if let Some(shot) = shot {
                    self.ver += 1;
                    self.preview = Some(ctx.load_texture(
                        format!("ocr-{}", self.ver),
                        shot.color_image(),
                        egui::TextureOptions::LINEAR,
                    ));
                }
                ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            }
            Ok(Err(e)) => {
                self.msg = e;
                self.msg_ok = false;
                self.busy = false;
                ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            }
            Err(std::sync::mpsc::TryRecvError::Empty) => {
                self.rx = Some(rx);
                ctx.request_repaint_after(Duration::from_millis(150));
            }
            Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                self.msg = "识别线程异常结束".to_owned();
                self.msg_ok = false;
                self.busy = false;
                ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
            }
        }
    }

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);

        widgets::hint(
            ui,
            &format!(
                "当前引擎：{}（在「设置 → 文字识别」里切换）；识别窗口时会自动最小化本程序，鼠标停在哪个窗口就截哪个",
                engine_name()
            ),
        );
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            egui::ComboBox::from_id_salt("ocr-lang")
                .selected_text(LANGS[self.lang].0)
                .width(100.0)
                .show_ui(ui, |ui| {
                    for (i, (name, _)) in LANGS.iter().enumerate() {
                        ui.selectable_value(&mut self.lang, i, *name);
                    }
                });

            ui.add_enabled_ui(!self.busy, |ui| {
                if ui
                    .button("悬停识别")
                    .on_hover_text("鼠标移到哪个窗口，就识别哪个窗口")
                    .clicked()
                {
                    self.start(ctx, Job::Hover);
                }
                if ui.button("整屏识别").clicked() {
                    self.start(ctx, Job::FullScreen);
                }
                if ui.button("选图片…").clicked() {
                    if let Some(path) = rfd::FileDialog::new()
                        .add_filter("图片", &["png", "jpg", "jpeg", "bmp", "tif", "tiff", "gif"])
                        .pick_file()
                    {
                        match std::fs::read(&path) {
                            Ok(bytes) => {
                                let name = path
                                    .file_name()
                                    .map(|s| s.to_string_lossy().to_string())
                                    .unwrap_or_else(|| "图片".to_owned());
                                self.start(ctx, Job::Bytes { label: name, bytes });
                            }
                            Err(e) => {
                                self.msg = format!("读文件失败：{e}");
                                self.msg_ok = false;
                            }
                        }
                    }
                }
            });
            if self.busy {
                ui.spinner();
            }
            if ui.button("清空").clicked() {
                self.text.clear();
                self.source.clear();
                self.preview = None;
            }
        });

        ui.horizontal(|ui| {
            ui.label("悬停判定");
            ui.add(
                egui::DragValue::new(&mut self.hover_secs)
                    .range(0.3..=3.0)
                    .speed(0.1)
                    .suffix(" 秒"),
            );
            widgets::hint(
                ui,
                "鼠标停在同一个窗口超过这个时间就自动抓；单击可立即抓，Esc 取消",
            );
        });

        ui.add_space(6.0);
        widgets::status(ui, self.msg_ok, &self.msg);
        if !self.source.is_empty() {
            widgets::hint(ui, &format!("来源窗口：{}", self.source));
        }

        if let Some(tex) = &self.preview {
            ui.add_space(6.0);
            let size = tex.size_vec2();
            let max_w = ui.available_width().min(520.0);
            let scale = (max_w / size.x).min(200.0 / size.y).min(1.0);
            ui.image((tex.id(), size * scale));
        }

        ui.add_space(6.0);
        widgets::output(ui, &self.text, 18);
    }
}

/// 对一张图做 OCR：宽了先等比缩小（系统引擎上限 2600px），
/// 高了就切条分别识别再拼起来——长截图用得上，且不会因为整体缩小而糊掉。
fn recognize_shot(shot: &Shot, lang: &str) -> Result<String, String> {
    let mut img = shot.clone();
    if img.w > 2600 {
        img = img.scale_to_max(2600);
    }
    if img.h <= 2600 {
        let png = platform::encode_png(&img)?;
        return platform::ocr_png(&png, lang);
    }

    let band = 2400;
    let mut out = String::new();
    let mut y = 0usize;
    while y < img.h {
        let h = band.min(img.h - y);
        let slice = img.crop(0, y as i32, img.w as i32, h as i32);
        let png = platform::encode_png(&slice)?;
        // 单条失败不影响整体
        if let Ok(text) = platform::ocr_png(&png, lang) {
            let t = text.trim_end();
            if !t.is_empty() {
                out.push_str(t);
                out.push('\n');
            }
        }
        y += h;
    }
    Ok(out.trim_end().to_string())
}

/// 等鼠标在某个窗口上停住（或单击一下），返回那个窗口句柄。
fn wait_for_window(hover_secs: f32) -> Result<isize, String> {
    let deadline = Instant::now() + Duration::from_secs(30);
    let mut anchor: Option<(isize, Instant)> = None;
    let mut last_pos = platform::cursor_pos();
    let mut last_click = false;

    while Instant::now() < deadline {
        if platform::key_down(0x1B) {
            // VK_ESCAPE
            return Err("已取消".to_owned());
        }
        let now = Instant::now();
        let pos = platform::cursor_pos();
        let moved = (pos.0 - last_pos.0).abs() + (pos.1 - last_pos.1).abs() > 3;
        last_pos = pos;

        let click = platform::key_down(0x01); // VK_LBUTTON
        let clicked = click && !last_click;
        last_click = click;

        match platform::cursor_hwnd() {
            Some(hwnd) => match anchor {
                Some((h, since)) if h == hwnd => {
                    // 鼠标没动、还是同一个窗口，才开始计时
                    if clicked || now.duration_since(since).as_secs_f32() >= hover_secs {
                        return Ok(hwnd);
                    }
                }
                _ => anchor = Some((hwnd, now)),
            },
            None => anchor = None,
        }

        // 鼠标一动就重新计时，避免路过窗口被误抓
        if moved {
            if let Some((h, _)) = anchor {
                anchor = Some((h, now));
            }
        }

        std::thread::sleep(Duration::from_millis(50));
    }
    Err("等了 30 秒没有选到窗口".to_owned())
}
/// 当前设置的引擎名字（给界面显示用）
fn engine_name() -> &'static str {
    let mode = crate::config::load().ocr_mode.unwrap_or_else(|| "system".to_owned());
    match mode.as_str() {
        "rapidocr" => "RapidOCR 离线引擎",
        "llm" => "大模型接口（未接入，临时用系统 OCR）",
        _ => "Windows 自带 OCR",
    }
}

/// 选图片识别时，把 PNG/JPG 字节解成统一的 RGBA 位图
fn bytes_to_shot(bytes: &[u8]) -> Result<Shot, String> {
    let img = image::load_from_memory(bytes)
        .map_err(|e| format!("图片解码失败：{e}"))?
        .to_rgba8();
    Ok(Shot {
        w: img.width() as usize,
        h: img.height() as usize,
        px: img.into_raw(),
    })
}
