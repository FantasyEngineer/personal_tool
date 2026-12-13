//! 工具集合：每个工具一个文件，`Hub` 负责按 id 分发。

pub mod adb;
pub mod chmod;
pub mod cheatsheet;
pub mod codec;
pub mod color;
pub mod config;
pub mod crypto;
pub mod cron;
pub mod dataformat;
pub mod datetime;
pub mod diffx;
pub mod divmod;
pub mod generator;
pub mod hash;
pub mod imageproc;
pub mod json;
pub mod loan;
pub mod lockscreen;
pub mod matrix;
pub mod net;
pub mod number;
pub mod ocr;
pub mod fakelock;
pub mod picker;
pub mod pin;
pub mod process;
pub mod rapidocr;
pub mod regex_tool;
pub mod reminder;
pub mod s3;
pub mod screenshot;
pub mod text;
pub mod unit;
pub mod updater;

pub struct Hub {
    json: json::JsonTool,
    hash: hash::HashTool,
    codec: codec::CodecTool,
    regex: regex_tool::RegexTool,
    crypto: crypto::CryptoTool,
    generator: generator::GeneratorTool,
    text: text::TextTool,
    datetime: datetime::DatetimeTool,
    cron: cron::CronTool,
    color: color::ColorTool,
    process: process::ProcessTool,
    net: net::NetTool,
    chmod: chmod::ChmodTool,
    number: number::NumberTool,
    unit: unit::UnitTool,
    loan: loan::LoanTool,
    divmod: divmod::DivmodTool,
    shot: screenshot::ShotTool,
    ocr: ocr::OcrTool,
    dataformat: dataformat::DataFormatTool,
    diff: diffx::DiffTool,
    cheat: cheatsheet::CheatTool,
    adb: adb::AdbTool,
    lock: lockscreen::LockTool,
    matrix: matrix::MatrixTool,
    image: imageproc::ImageTool,
    reminder: reminder::ReminderTool,
    pub s3: s3::S3Tool,
    update: updater::UpdateTool,
    cfg: config::ConfigTool,
    picker: picker::PickerTool,
    flock: fakelock::FakeLock,
}

impl Default for Hub {
    fn default() -> Self {
        Self {
            json: Default::default(),
            hash: Default::default(),
            codec: Default::default(),
            regex: Default::default(),
            crypto: Default::default(),
            generator: Default::default(),
            text: Default::default(),
            datetime: Default::default(),
            cron: Default::default(),
            color: Default::default(),
            process: Default::default(),
            net: Default::default(),
            chmod: Default::default(),
            number: Default::default(),
            unit: Default::default(),
            loan: Default::default(),
            divmod: Default::default(),
            shot: Default::default(),
            ocr: Default::default(),
            dataformat: Default::default(),
            diff: Default::default(),
            cheat: Default::default(),
            adb: Default::default(),
            lock: Default::default(),
            matrix: Default::default(),
            image: Default::default(),
            reminder: Default::default(),
            s3: Default::default(),
            update: Default::default(),
            cfg: Default::default(),
            picker: Default::default(),
            flock: Default::default(),
        }
    }
}

impl Hub {
    pub fn show(&mut self, id: &str, ui: &mut egui::Ui, ctx: &egui::Context) {
        match id {
            "json" => self.json.ui(ui),
            "hash" => self.hash.ui(ui),
            "codec" => self.codec.ui(ui),
            "regex" => self.regex.ui(ui),
            "crypto" => self.crypto.ui(ui),
            "generator" => self.generator.ui(ui),
            "text" => self.text.ui(ui),
            "datetime" => self.datetime.ui(ui),
            "cron" => self.cron.ui(ui),
            "color" => self.color.ui(ui),
            "process" => self.process.ui(ui, ctx),
            "net" => self.net.ui(ui, ctx),
            "chmod" => self.chmod.ui(ui),
            "number" => self.number.ui(ui),
            "unit" => self.unit.ui(ui),
            "loan" => self.loan.ui(ui),
            "divmod" => self.divmod.ui(ui),
            "screenshot" => self.shot.ui(ui, ctx),
            "ocr" => self.ocr.ui(ui, ctx),
            "dataformat" => self.dataformat.ui(ui),
            "diff" => self.diff.ui(ui),
            "cheatsheet" => self.cheat.ui(ui),
            "adb" => self.adb.ui(ui),
            "lockscreen" => self.lock.ui(ui),
            "matrix" => self.matrix.ui(ui, ctx),
            "image" => self.image.ui(ui),
            "reminder" => self.reminder.ui(ui),
            "s3" => self.s3.ui(ui),
            "update" => self.update.ui(ui),
            "config" => self.cfg.ui(ui),
            "colorpick" => self.picker.ui(ui, ctx),
            "fakelock" => self.flock.ui(ui, ctx),
            "longshot" => {
                let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
                crate::ui::widgets::hint(
                    ui,
                    "点下面按钮开始：框出要长截的区域，松手后自动滚动并拼接成一张长图。",
                );
                ui.add_space(10.0);
                if crate::ui::theme::primary_button(ui, &pal, "开始长截图", 120.0).clicked() {
                    self.shot.start_long_shot(ctx);
                }
            }
            _ => {
                ui.label("这个工具还没迁移过来");
            }
        }
    }

    /// 取色器：铺满全屏的放大镜取色
    pub fn start_pick(&mut self, ctx: &egui::Context) {
        self.picker.start(ctx);
    }

    /// 模拟锁屏：铺满全屏、点两下解锁
    pub fn start_fake_lock(&mut self, ctx: &egui::Context) {
        self.flock.start(ctx);
    }

    /// 取色器 / 模拟锁屏正在铺满全屏：外壳这时只画遮罩，别画首页
    pub fn overlay_active(&self) -> bool {
        self.picker.active() || self.flock.active()
    }

    /// 取色器 / 模拟锁屏的每帧驱动（它们自己画全屏遮罩）
    pub fn tick_overlays(&mut self, ctx: &egui::Context) {
        self.picker.tick(ctx);
        self.flock.tick(ctx);
        self.matrix.tick(ctx);
    }

    /// 文字雨：全屏代码雨覆盖层
    pub fn start_rain(&mut self, ctx: &egui::Context) {
        self.matrix.start(ctx);
    }

    /// 文字雨是否正在铺满
    pub fn rain_active(&self) -> bool {
        self.matrix.active()
    }

    /// 热键再按一次：关掉文字雨
    pub fn stop_rain(&mut self) {
        self.matrix.stop();
    }

    /// 模拟锁屏是否正在铺满
    pub fn lock_active(&self) -> bool {
        self.flock.active()
    }

    /// 热键再按一次：关掉模拟锁屏
    pub fn stop_lock(&mut self) {
        self.flock.stop();
    }

    /// 全局热键 / 托盘菜单直达：直接拉起截图遮罩
    pub fn start_shot(&mut self, ctx: &egui::Context) {
        self.shot.start_capture(ctx);
    }

    /// Ctrl+Alt+Shift+S：框完直接进剪贴板
    pub fn start_shot_copy(&mut self, ctx: &egui::Context) {
        self.shot.start_capture_copy(ctx);
    }

    /// Ctrl+Alt+V：把剪贴板里的图片贴到桌面
    pub fn paste_image(&mut self, ctx: &egui::Context) {
        if let Ok(s) = crate::platform::clipboard_image() {
            if let Some(buf) = image::RgbaImage::from_raw(s.w as u32, s.h as u32, s.px.clone()) {
                pin::request(ctx, "剪贴板贴图".to_owned(), &image::DynamicImage::ImageRgba8(buf));
            }
        }
    }

    /// Ctrl+Alt+H：隐藏 / 显示全部贴图
    pub fn toggle_pins(&mut self, _ctx: &egui::Context) {
        let now = pin::hidden_all();
        pin::set_hidden_all(!now);
    }

    /// 每帧驱动截图模块：取结果、铺遮罩。截图不在页面上，所以由外壳调用。
    pub fn tick(&mut self, ctx: &egui::Context) {
        self.shot.tick(ctx);
    }

    /// 长截图结束后要弹给用户看的提示
    pub fn take_toast(&mut self) -> Option<String> {
        self.shot.toast.take()
    }

    /// 长截图入口：拉起遮罩，框选后自动滚动拼接
    pub fn start_long_shot(&mut self, ctx: &egui::Context) {
        self.shot.start_long_shot(ctx);
    }

    /// 每帧检查提醒事项，到点返回要弹的内容
    pub fn poll_reminder(&mut self, ctx: &egui::Context) -> Option<String> {
        self.reminder.poll(ctx)
    }

    pub fn snooze_reminder(&mut self, minutes: i64) {
        self.reminder.snooze(minutes);
    }
}