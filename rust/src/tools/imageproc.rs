//! 图片处理：Base64 互转、格式转换、缩放压缩。全部本地完成，不上传。

use crate::ui::widgets;
use egui::Ui;
use image::{DynamicImage, GenericImageView};
use std::path::PathBuf;

#[derive(Clone, Copy, PartialEq)]
enum Fmt {
    Png,
    Jpeg,
    Bmp,
}

impl Fmt {
    fn ext(self) -> &'static str {
        match self {
            Fmt::Png => "png",
            Fmt::Jpeg => "jpg",
            Fmt::Bmp => "bmp",
        }
    }
    fn label(self) -> &'static str {
        match self {
            Fmt::Png => "PNG",
            Fmt::Jpeg => "JPG",
            Fmt::Bmp => "BMP",
        }
    }
    fn image_format(self) -> image::ImageFormat {
        match self {
            Fmt::Png => image::ImageFormat::Png,
            Fmt::Jpeg => image::ImageFormat::Jpeg,
            Fmt::Bmp => image::ImageFormat::Bmp,
        }
    }
}

#[derive(Clone, Copy, PartialEq)]
enum ScaleMode {
    None,
    Width,
    Height,
    LongEdge,
    Percent,
}

pub struct ImageTool {
    src: Option<PathBuf>,
    img: Option<DynamicImage>,
    tex: Option<egui::TextureHandle>,
    info: String,
    out: String,
    b64_in: String,
    fmt: Fmt,
    quality: u8,
    mode: ScaleMode,
    target: u32,
    percent: u32,
    msg: String,
    ok: bool,
}

impl Default for ImageTool {
    fn default() -> Self {
        Self {
            src: None,
            img: None,
            tex: None,
            info: "还没选图片".to_owned(),
            out: String::new(),
            b64_in: String::new(),
            fmt: Fmt::Png,
            quality: 82,
            mode: ScaleMode::None,
            target: 1200,
            percent: 50,
            msg: "支持 PNG / JPG / BMP / WEBP / GIF（取首帧）".to_owned(),
            ok: true,
        }
    }
}

impl ImageTool {
    fn load(&mut self, ctx: &egui::Context, path: PathBuf) {
        match image::open(&path) {
            Ok(img) => {
                let (w, h) = img.dimensions();
                let bytes = std::fs::metadata(&path).map(|m| m.len()).unwrap_or(0);
                self.info = format!("{w} × {h} · {}", human(bytes));
                self.src = Some(path);
                self.tex = Some(make_tex(ctx, &img));
                self.img = Some(img);
                self.msg = "已载入，可以转格式 / 缩放 / 转 Base64".to_owned();
                self.ok = true;
            }
            Err(e) => {
                self.msg = format!("打开失败：{e}");
                self.ok = false;
            }
        }
    }

    fn pick(&mut self, ctx: &egui::Context) {
        if let Some(path) = rfd::FileDialog::new()
            .add_filter("图片", &["png", "jpg", "jpeg", "bmp", "webp", "gif"])
            .pick_file()
        {
            self.load(ctx, path);
        }
    }

    /// 按当前设置算出目标尺寸
    fn target_size(&self, (w, h): (u32, u32)) -> (u32, u32) {
        let keep = |nw: u32, nh: u32| (nw.max(1), nh.max(1));
        match self.mode {
            ScaleMode::None => (w, h),
            ScaleMode::Width => {
                let nw = self.target.max(1);
                keep(nw, ((h as f64) * nw as f64 / w as f64).round() as u32)
            }
            ScaleMode::Height => {
                let nh = self.target.max(1);
                keep(((w as f64) * nh as f64 / h as f64).round() as u32, nh)
            }
            ScaleMode::LongEdge => {
                let long = self.target.max(1);
                if w >= h {
                    keep(long, ((h as f64) * long as f64 / w as f64).round() as u32)
                } else {
                    keep(((w as f64) * long as f64 / h as f64).round() as u32, long)
                }
            }
            ScaleMode::Percent => {
                let p = self.percent.clamp(1, 400) as f64 / 100.0;
                keep((w as f64 * p).round() as u32, (h as f64 * p).round() as u32)
            }
        }
    }

    fn process(&mut self) -> Option<(DynamicImage, (u32, u32))> {
        let img = self.img.as_ref()?;
        let (tw, th) = self.target_size(img.dimensions());
        let out = if (tw, th) == img.dimensions() {
            img.clone()
        } else {
            img.resize_exact(tw, th, image::imageops::FilterType::Lanczos3)
        };
        Some((out, (tw, th)))
    }

    fn save_as(&mut self) {
        let Some((img, (tw, th))) = self.process() else {
            self.msg = "先选一张图片".to_owned();
            self.ok = false;
            return;
        };
        let stem = self
            .src
            .as_ref()
            .and_then(|p| p.file_stem().map(|s| s.to_string_lossy().to_string()))
            .unwrap_or_else(|| "image".to_owned());
        let default_name = format!("{stem}-out.{}", self.fmt.ext());
        let mut dlg = rfd::FileDialog::new().set_file_name(&default_name);
        dlg = dlg.add_filter(self.fmt.label(), &[self.fmt.ext()]);
        let Some(path) = dlg.save_file() else { return };

        match encode_to(&img, self.fmt, self.quality).and_then(|bytes| {
            std::fs::write(&path, &bytes)
                .map(|_| bytes.len())
                .map_err(|e| e.to_string())
        }) {
            Ok(size) => {
                self.msg = format!(
                    "已保存 {tw} × {th} · {} -> {}",
                    human(size as u64),
                    path.display()
                );
                self.ok = true;
                self.out = path.display().to_string();
            }
            Err(e) => {
                self.msg = format!("保存失败：{e}");
                self.ok = false;
            }
        }
    }

    fn to_base64(&mut self) {
        let Some(img) = self.img.as_ref() else {
            self.msg = "先选一张图片".to_owned();
            self.ok = false;
            return;
        };
        match encode_to(img, Fmt::Png, self.quality) {
            Ok(bytes) => {
                use base64::Engine as _;
                let b64 = base64::engine::general_purpose::STANDARD.encode(&bytes);
                self.out = format!("data:image/png;base64,{b64}");
                self.msg = format!("Base64 已生成，{}", human(self.out.len() as u64));
                self.ok = true;
            }
            Err(e) => {
                self.msg = format!("编码失败：{e}");
                self.ok = false;
            }
        }
    }

    fn from_base64(&mut self, ctx: &egui::Context) {
        let raw = self.b64_in.trim();
        if raw.is_empty() {
            self.msg = "把 base64 文本粘到下面再点还原".to_owned();
            self.ok = false;
            return;
        }
        use base64::Engine as _;
        let body = raw
            .split_once("base64,")
            .map(|(_, b)| b)
            .unwrap_or(raw)
            .chars()
            .filter(|c| !c.is_whitespace())
            .collect::<String>();
        let bytes = match base64::engine::general_purpose::STANDARD.decode(body.as_bytes()) {
            Ok(b) => b,
            Err(e) => {
                self.msg = format!("不是合法的 base64：{e}");
                self.ok = false;
                return;
            }
        };
        match image::load_from_memory(&bytes) {
            Ok(img) => {
                let Some(path) = rfd::FileDialog::new()
                    .set_file_name("base64-out.png")
                    .add_filter("PNG", &["png"])
                    .save_file()
                else {
                    return;
                };
                match encode_to(&img, Fmt::Png, self.quality)
                    .and_then(|b| std::fs::write(&path, b).map_err(|e| e.to_string()))
                {
                    Ok(()) => {
                        self.msg = format!("已还原并保存到 {}", path.display());
                        self.ok = true;
                        self.load(ctx, path);
                    }
                    Err(e) => {
                        self.msg = format!("保存失败：{e}");
                        self.ok = false;
                    }
                }
            }
            Err(e) => {
                self.msg = format!("解出来的不是图片：{e}");
                self.ok = false;
            }
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let ctx = ui.ctx().clone();
        widgets::hint(ui, "同目录生成新文件，原图不动；JPG 可调质量，PNG 无损");
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            if ui.button("选择图片").clicked() {
                self.pick(&ctx);
            }
            if let Some(p) = self.src.clone() {
                widgets::hint(ui, &p.display().to_string());
            }
            widgets::copy(ui, &self.info);
        });
        widgets::hint(ui, &self.info);

        if let Some(tex) = &self.tex {
            ui.add_space(6.0);
            let size = tex.size_vec2();
            let max_w = ui.available_width().min(760.0);
            let scale = (max_w / size.x).min(300.0 / size.y).min(1.0);
            ui.image((tex.id(), size * scale));
        }

        ui.add_space(10.0);
        widgets::section(ui, "输出设置");
        ui.horizontal(|ui| {
            ui.label("格式");
            for f in [Fmt::Png, Fmt::Jpeg, Fmt::Bmp] {
                ui.selectable_value(&mut self.fmt, f, f.label());
            }
            if self.fmt == Fmt::Jpeg {
                ui.add_space(8.0);
                ui.label("质量");
                ui.add(egui::Slider::new(&mut self.quality, 30..=100));
            }
        });
        ui.horizontal(|ui| {
            ui.label("缩放");
            ui.selectable_value(&mut self.mode, ScaleMode::None, "原尺寸");
            ui.selectable_value(&mut self.mode, ScaleMode::Width, "按宽");
            ui.selectable_value(&mut self.mode, ScaleMode::Height, "按高");
            ui.selectable_value(&mut self.mode, ScaleMode::LongEdge, "最长边");
            ui.selectable_value(&mut self.mode, ScaleMode::Percent, "百分比");
            match self.mode {
                ScaleMode::Width | ScaleMode::Height | ScaleMode::LongEdge => {
                    ui.add(egui::DragValue::new(&mut self.target).range(1..=10000).suffix(" px"));
                }
                ScaleMode::Percent => {
                    ui.add(egui::DragValue::new(&mut self.percent).range(1..=400).suffix(" %"));
                }
                ScaleMode::None => {}
            }
        });

        ui.add_space(6.0);
        ui.horizontal(|ui| {
            if ui.button("转换并保存").clicked() {
                self.save_as();
            }
            if ui.button("贴到最上层").clicked() {
                if let Some((img, _)) = self.process() {
                    if let Some(path) = &self.src {
                        let name = path
                            .file_name()
                            .map(|s| s.to_string_lossy().to_string())
                            .unwrap_or_else(|| "贴图".to_owned());
                        crate::tools::pin::request(&ctx, name, &img);
                    }
                } else {
                    self.msg = "先选一张图片".to_owned();
                    self.ok = false;
                }
            }
            if ui.button("生成 Base64").clicked() {
                self.to_base64();
            }
            if !self.out.is_empty() {
                widgets::copy(ui, &self.out);
            }
        });

        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);

        if !self.out.is_empty() {
            ui.add_space(6.0);
            let mut view = self.out.clone();
            egui::ScrollArea::vertical()
                .id_salt("img-b64")
                .max_height(120.0)
                .show(ui, |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut view)
                            .font(egui::TextStyle::Monospace)
                            .desired_rows(4)
                            .desired_width(f32::INFINITY)
                            .interactive(false),
                    );
                });
        }

        ui.add_space(10.0);
        widgets::section(ui, "Base64 还原成图片");
        ui.add(
            egui::TextEdit::multiline(&mut self.b64_in)
                .hint_text("粘贴 data:image/png;base64,... 或纯 base64")
                .desired_rows(3)
                .desired_width(f32::INFINITY),
        );
        if ui.button("还原并保存").clicked() {
            self.from_base64(&ctx);
        }
    }
}

fn make_tex(ctx: &egui::Context, img: &DynamicImage) -> egui::TextureHandle {
    let thumb = img.thumbnail(1200, 640);
    let rgba = thumb.to_rgba8();
    let size = [rgba.width() as usize, rgba.height() as usize];
    let color = egui::ColorImage::from_rgba_unmultiplied(size, rgba.as_raw());
    ctx.load_texture("img-preview", color, egui::TextureOptions::LINEAR)
}

fn encode_to(img: &DynamicImage, fmt: Fmt, quality: u8) -> Result<Vec<u8>, String> {
    let mut buf = Vec::new();
    match fmt {
        Fmt::Jpeg => {
            let rgb = img.to_rgb8();
            let (w, h) = (rgb.width(), rgb.height());
            let mut enc =
                image::codecs::jpeg::JpegEncoder::new_with_quality(&mut buf, quality.clamp(30, 100));
            enc.encode(rgb.as_raw(), w, h, image::ExtendedColorType::Rgb8)
                .map_err(|e| e.to_string())?;
        }
        _ => {
            img.write_to(&mut std::io::Cursor::new(&mut buf), fmt.image_format())
                .map_err(|e| e.to_string())?;
        }
    }
    Ok(buf)
}

fn human(n: u64) -> String {
    if n >= 1024 * 1024 {
        format!("{:.1} MB", n as f64 / (1024.0 * 1024.0))
    } else if n >= 1024 {
        format!("{:.1} KB", n as f64 / 1024.0)
    } else {
        format!("{n} B")
    }
}