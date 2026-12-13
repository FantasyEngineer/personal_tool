//! RapidOCR 离线引擎：ONNX Runtime（运行时动态加载）+ PP-OCRv6 det / rec。
//!
//! exe 里不带任何模型和 dll：运行时优先用本程序目录下的 `ocr\`，
//! 其次复用原版 Python 工具箱已下载的 `~\.personal_toolbox\ocr-runtime\<版本>\`。
//! 只有字符集（93 KB）内置进 exe。

use crate::platform::Shot;
use image::{imageops::FilterType, RgbImage};
use ort::session::builder::GraphOptimizationLevel;
use ort::session::Session;
use ort::value::Tensor;
use std::path::PathBuf;
use std::sync::{Mutex, OnceLock};

/// rec 模型的字符集：第 0 类是 blank，末尾补一个空格
const CHARSET_RAW: &str = include_str!("../../assets/ocr_charset.txt");

const DET_LIMIT: f32 = 736.0;
const DET_MAX: f32 = 2000.0;
const DET_THRESH: f32 = 0.3;
const BOX_THRESH: f32 = 0.5;
const UNCLIP: f32 = 1.6;
const TEXT_SCORE: f32 = 0.5;
const REC_H: usize = 48;
const REC_BATCH: usize = 6;

pub struct Paths {
    pub dir: PathBuf,
    pub dll: PathBuf,
    pub det: PathBuf,
    pub rec: PathBuf,
}

struct Engine {
    det: Session,
    rec: Session,
    chars: Vec<String>,
}

static ENGINE: OnceLock<Mutex<Option<Engine>>> = OnceLock::new();

fn slot() -> &'static Mutex<Option<Engine>> {
    ENGINE.get_or_init(|| Mutex::new(None))
}

fn home() -> Option<PathBuf> {
    std::env::var_os("USERPROFILE")
        .or_else(|| std::env::var_os("HOME"))
        .map(PathBuf::from)
}

fn models_in(dir: &std::path::Path) -> Option<(PathBuf, PathBuf)> {
    let det = ["PP-OCRv6_det_small.onnx", "det.onnx", "ch_PP-OCRv4_det_infer.onnx"]
        .iter()
        .map(|n| dir.join(n))
        .find(|p| p.is_file())?;
    let rec = ["PP-OCRv6_rec_small.onnx", "rec.onnx", "ch_PP-OCRv4_rec_infer.onnx"]
        .iter()
        .map(|n| dir.join(n))
        .find(|p| p.is_file())?;
    Some((det, rec))
}

/// 原版 Python 工具箱留下的运行时目录（新的在前）
fn python_dirs() -> Vec<PathBuf> {
    let Some(home) = home() else { return Vec::new() };
    let root = home.join(".personal_toolbox").join("ocr-runtime");
    let mut dirs: Vec<PathBuf> = std::fs::read_dir(&root)
        .map(|rd| {
            rd.flatten()
                .map(|e| e.path())
                .filter(|p| p.is_dir())
                .collect()
        })
        .unwrap_or_default();
    dirs.sort();
    dirs.reverse();
    dirs
}

/// 找一份可用的推理运行库 + 模型
pub fn locate() -> Option<Paths> {
    // 1) 本程序自己的目录（下载引擎后放这里）
    if let Some(base) = crate::config::dir() {
        let own = base.join("ocr");
        if let Some((det, rec)) = models_in(&own) {
            let dll = own.join("onnxruntime.dll");
            if dll.is_file() {
                return Some(Paths { dir: own, dll, det, rec });
            }
        }
    }

    // 2) 原版 Python 工具箱的运行时目录
    for d in python_dirs() {
        let dll = d.join("onnxruntime").join("capi").join("onnxruntime.dll");
        if !dll.is_file() {
            continue;
        }
        if let Some((det, rec)) = models_in(&d.join("rapidocr").join("models")) {
            return Some(Paths { dir: d, dll, det, rec });
        }
    }
    None
}

/// 是否已经具备离线引擎（不加载模型，只查文件）
pub fn ready() -> bool {
    locate().is_some()
}

/// 给设置页显示的运行库位置
pub fn location_hint() -> String {
    match locate() {
        Some(p) => p.dir.display().to_string(),
        None => "未找到，运行时目录：%APPDATA%\\ToolboxRS\\ocr".to_owned(),
    }
}

fn charset() -> Vec<String> {
    let mut v = Vec::with_capacity(18712);
    v.push(String::new()); // blank
    for line in CHARSET_RAW.split('\n') {
        v.push(line.trim_end_matches('\r').to_owned());
    }
    v.push(" ".to_owned());
    v
}

impl Engine {
    fn load(p: &Paths) -> Result<Self, String> {
        // 动态加载 onnxruntime.dll，路径必须在建会话之前给
        ort::init_from(p.dll.to_string_lossy().to_string())
            .with_name("toolbox-rs")
            .commit()
            .map_err(|e| format!("加载 onnxruntime 失败：{e}"))?;

        let threads = std::thread::available_parallelism()
            .map(|n| n.get())
            .unwrap_or(4)
            .clamp(2, 8);
        let det = Session::builder()
            .and_then(|b| b.with_optimization_level(GraphOptimizationLevel::Level3))
            .and_then(|b| b.with_intra_threads(threads))
            .and_then(|b| b.commit_from_file(&p.det))
            .map_err(|e| format!("加载检测模型失败：{e}"))?;
        let rec = Session::builder()
            .and_then(|b| b.with_optimization_level(GraphOptimizationLevel::Level3))
            .and_then(|b| b.with_intra_threads(threads))
            .and_then(|b| b.commit_from_file(&p.rec))
            .map_err(|e| format!("加载识别模型失败：{e}"))?;

        Ok(Self { det, rec, chars: charset() })
    }

    // ---------------- 检测 ----------------

    fn detect(&mut self, img: &RgbImage) -> Result<Vec<Rect>, String> {
        let (iw, ih) = (img.width() as f32, img.height() as f32);
        let (min_side, max_side) = (iw.min(ih), iw.max(ih));
        let mut scale = if min_side < DET_LIMIT { DET_LIMIT / min_side } else { 1.0 };
        if max_side * scale > DET_MAX {
            scale = DET_MAX / max_side;
        }
        // cv2.resize 后按 32 取整：这是 DB 网络的硬要求，取整方式跟参考实现一致
        let (nw, nh) = (
            (((iw * scale).round() as u32).div_ceil(32) * 32).max(32),
            (((ih * scale).round() as u32).div_ceil(32) * 32).max(32),
        );
        let small = image::imageops::resize(img, nw, nh, FilterType::Triangle);
        let (pw, ph) = (nw, nh);
        let mut data = vec![0f32; (pw * ph * 3) as usize];
        let plane = (pw * ph) as usize;
        for y in 0..ph {
            for x in 0..pw {
                let i = (y * pw + x) as usize;
                let px = small.get_pixel(x, y);
                let (c0, c2) = (px[2], px[0]); // BGR：跟 cv2.imread 送进模型的通道一致
                data[i] = (c0 as f32 - 127.5) / 127.5;
                data[i + plane] = (px[1] as f32 - 127.5) / 127.5;
                data[i + plane * 2] = (c2 as f32 - 127.5) / 127.5;
            }
        }

        let input = Tensor::from_array(([1usize, 3, ph as usize, pw as usize], data))
            .map_err(|e| e.to_string())?;
        let outputs = self
            .det
            .run(ort::inputs!["x" => input])
            .map_err(|e| format!("检测推理失败：{e}"))?;
        let (shape, prob) = outputs[0]
            .try_extract_tensor::<f32>()
            .map_err(|e| e.to_string())?;
        if shape.len() != 4 {
            return Err("检测输出维度异常".to_owned());
        }
        let (oh, ow) = (shape[2] as usize, shape[3] as usize);
        // 概率图尺寸与输入不一致时按比例换算
        let (rx, ry) = (pw as f32 / ow as f32, ph as f32 / oh as f32);

        let boxes = db_boxes(prob, ow, oh);
        let sx = nw as f32 / iw;
        let sy = nh as f32 / ih;
        let mut out = Vec::new();
        for b in boxes {
            // 换回原图坐标；补边区域的结果直接丢掉
            let x0 = (b.x0 * rx / sx).max(0.0);
            let y0 = (b.y0 * ry / sy).max(0.0);
            let x1 = (b.x1 * rx / sx).min(iw);
            let y1 = (b.y1 * ry / sy).min(ih);
            if x1 - x0 < 3.0 || y1 - y0 < 3.0 {
                continue;
            }
            out.push(Rect { x0, y0, x1, y1, score: b.score });
        }
        Ok(out)
    }

    // ---------------- 识别 ----------------

    /// 返回 (框下标, 文本, 置信度)；置信度低于 text_score 的丢在 run_items 里
    fn recognize_boxes(
        &mut self,
        img: &RgbImage,
        boxes: &[Rect],
    ) -> Result<Vec<(usize, String, f32)>, String> {
        let mut lines = Vec::new();
        for (ci, chunk) in boxes.chunks(REC_BATCH).enumerate() {
            let base_idx = ci * REC_BATCH;
            let mut crops: Vec<RgbImage> = Vec::new();
            let mut keep: Vec<usize> = Vec::new();
            for (bi, b) in chunk.iter().enumerate() {
                let x0 = b.x0.floor().max(0.0) as u32;
                let y0 = b.y0.floor().max(0.0) as u32;
                let x1 = (b.x1.ceil() as u32).min(img.width());
                let y1 = (b.y1.ceil() as u32).min(img.height());
                if x1 <= x0 + 1 || y1 <= y0 + 1 {
                    continue;
                }
                let crop = image::imageops::crop_imm(img, x0, y0, x1 - x0, y1 - y0).to_image();
                let w = ((crop.width() as f32) * REC_H as f32 / crop.height() as f32).round() as u32;
                let w = w.clamp(8, 2400);
                crops.push(image::imageops::resize(&crop, w, REC_H as u32, FilterType::Triangle));

                keep.push(base_idx + bi);
            }
            if crops.is_empty() {
                continue;
            }
            let batch = crops.len();
            // 参考实现按 48*max_wh_ratio 补宽，且至少 320，短行也给足上下文
            let max_w = crops.iter().map(|c| c.width() as usize).max().unwrap_or(8);
            let max_w = max_w.div_ceil(8) * 8;
            let mut data = vec![0f32; batch * 3 * REC_H * max_w];
            for (n, c) in crops.iter().enumerate() {
                let cw = c.width() as usize;
                for y in 0..REC_H {
                    for x in 0..cw {
                        let p = c.get_pixel(x as u32, y as u32);
                        for ch in 0..3 {
                            let src = 2 - ch; // BGR
                            let off = n * 3 * REC_H * max_w + ch * REC_H * max_w + y * max_w + x;
                            data[off] = (p[src] as f32 - 127.5) / 127.5;
                        }
                    }
                }
            }
            let input = Tensor::from_array(([batch, 3, REC_H, max_w], data))
                .map_err(|e| e.to_string())?;
            let outputs = self
                .rec
                .run(ort::inputs!["x" => input])
                .map_err(|e| format!("识别推理失败：{e}"))?;
            let (shape, prob) = outputs[0]
                .try_extract_tensor::<f32>()
                .map_err(|e| e.to_string())?;
            if shape.len() != 3 {
                return Err("识别输出维度异常".to_owned());
            }
            let (steps, classes) = (shape[1] as usize, shape[2] as usize);
            for n in 0..batch {
                let mut text = String::new();
                let mut last = usize::MAX;
                let (mut conf_sum, mut conf_n) = (0f32, 0usize);
                for t in 0..steps {
                    let base = (n * steps + t) * classes;
                    let row = &prob[base..base + classes];
                    let (mut best, mut best_i) = (0f32, 0usize);
                    for (i, v) in row.iter().enumerate() {
                        if *v > best {
                            best = *v;
                            best_i = i;
                        }
                    }
                    if best_i != 0 && best_i != last {
                        if let Some(ch) = self.chars.get(best_i) {
                            text.push_str(ch);
                            conf_sum += best;
                            conf_n += 1;
                        }
                    }
                    last = best_i;
                }
                let text = text.trim().to_owned();
                if text.is_empty() || conf_n == 0 {
                    continue;
                }
                let idx = *keep.get(n).unwrap_or(&base_idx);
                lines.push((idx, text, conf_sum / conf_n as f32));
            }
        }
        Ok(lines)
    }

    /// 识别并按 text_score 过滤，返回按阅读顺序排好的 (文本, 框)
    fn run_items(&mut self, img: &RgbImage) -> Result<Vec<(String, Rect)>, String> {
        let boxes = self.detect(img)?;
        let boxes = group_lines(boxes);
        if boxes.is_empty() {
            return Ok(Vec::new());
        }
        let lines = self.recognize_boxes(img, &boxes)?;
        let mut out = Vec::new();
        for (i, text, score) in lines {
            if score < TEXT_SCORE {
                continue;
            }
            if let Some(b) = boxes.get(i) {
                out.push((text, b.clone()));
            }
        }
        Ok(out)
    }

    fn run(&mut self, img: &RgbImage) -> Result<String, String> {
        let items = self.run_items(img)?;
        Ok(items
            .into_iter()
            .map(|(t, _)| t)
            .collect::<Vec<_>>()
            .join("\n"))
    }
}

#[derive(Clone)]
struct Rect {
    x0: f32,
    y0: f32,
    x1: f32,
    y1: f32,
    score: f32,
}

/// DB 概率图 → 文本框：膨胀 + 连通域 + 外扩（unclip）+ 均值过滤
fn db_boxes(prob: &[f32], w: usize, h: usize) -> Vec<Rect> {
    // 参考实现的 use_dilation：先把二值图用 2x2 核膨胀一次，细笔画和紧凑排版不容易断
    let mut mask = vec![false; w * h];
    for i in 0..w * h {
        if prob[i] > DET_THRESH {
            mask[i] = true;
        }
    }
    let mut dilated = mask.clone();
    for y in 0..h {
        for x in 0..w {
            if !mask[y * w + x] {
                continue;
            }
            if x + 1 < w {
                dilated[y * w + x + 1] = true;
            }
            if y + 1 < h {
                dilated[(y + 1) * w + x] = true;
            }
            if x + 1 < w && y + 1 < h {
                dilated[(y + 1) * w + x + 1] = true;
            }
        }
    }

    let mut seen = vec![false; w * h];
    let mut out = Vec::new();
    let mut stack: Vec<usize> = Vec::new();

    for start in 0..w * h {
        if seen[start] || !dilated[start] {
            continue;
        }
        stack.clear();
        stack.push(start);
        seen[start] = true;
        let (mut min_x, mut max_x, mut min_y, mut max_y) = (w, 0usize, h, 0usize);
        let (mut sum, mut count) = (0f32, 0usize);
        while let Some(p) = stack.pop() {
            let (x, y) = (p % w, p / w);
            min_x = min_x.min(x);
            max_x = max_x.max(x);
            min_y = min_y.min(y);
            max_y = max_y.max(y);
            sum += prob[p];
            count += 1;
            for dy in -1i32..=1 {
                for dx in -1i32..=1 {
                    let (nx, ny) = (x as i32 + dx, y as i32 + dy);
                    if nx < 0 || ny < 0 || nx >= w as i32 || ny >= h as i32 {
                        continue;
                    }
                    let np = ny as usize * w + nx as usize;
                    if !seen[np] && dilated[np] {
                        seen[np] = true;
                        stack.push(np);
                    }
                }
            }
        }
        if count < 9 {
            continue;
        }
        let score = sum / count as f32;
        if score < BOX_THRESH {
            continue;
        }
        let (bw, bh) = ((max_x - min_x) as f32, (max_y - min_y) as f32);
        if bw < 3.0 || bh < 3.0 {
            continue;
        }
        let d = (bw * bh) * UNCLIP / (2.0 * (bw + bh));
        out.push(Rect {
            x0: min_x as f32 - d,
            y0: min_y as f32 - d,
            x1: max_x as f32 + d,
            y1: max_y as f32 + d,
            score,
        });
    }

    // 从上到下、从左到右，避免乱序
    out.sort_by(|a, b| {
        let ay = (a.y0 + a.y1) / 2.0;
        let by = (b.y0 + b.y1) / 2.0;
        ay.partial_cmp(&by)
            .unwrap_or(std::cmp::Ordering::Equal)
            .then(a.x0.partial_cmp(&b.x0).unwrap_or(std::cmp::Ordering::Equal))
    });
    out
}

/// 同一行的框并到一起（按纵坐标重叠判断），行内按 x 排序
fn group_lines(mut boxes: Vec<Rect>) -> Vec<Rect> {
    boxes.sort_by(|a, b| a.y0.partial_cmp(&b.y0).unwrap_or(std::cmp::Ordering::Equal));
    let mut rows: Vec<Vec<Rect>> = Vec::new();
    for b in boxes {
        let cy = (b.y0 + b.y1) / 2.0;
        let bh = b.y1 - b.y0;
        let mut placed = false;
        for row in rows.iter_mut() {
            let r = &row[0];
            let rcy = (r.y0 + r.y1) / 2.0;
            let rh = r.y1 - r.y0;
            if (cy - rcy).abs() < 0.5 * (bh + rh).min(bh.max(rh)) {
                row.push(b.clone());
                placed = true;
                break;
            }
        }
        if !placed {
            rows.push(vec![b]);
        }
    }
    let mut out = Vec::new();
    for mut row in rows {
        row.sort_by(|a, b| a.x0.partial_cmp(&b.x0).unwrap_or(std::cmp::Ordering::Equal));
        out.extend(row);
    }
    out
}

// ---------------- 对外接口 ----------------

fn shoot_to_rgb(shot: &Shot) -> RgbImage {
    let mut img = RgbImage::new(shot.w as u32, shot.h as u32);
    for y in 0..shot.h {
        for x in 0..shot.w {
            let i = (y * shot.w + x) * 4;
            img.put_pixel(
                x as u32,
                y as u32,
                image::Rgb([shot.px[i], shot.px[i + 1], shot.px[i + 2]]),
            );
        }
    }
    img
}

/// 识别一张图并返回每个文本行的框（图像像素坐标）。截图界面用它画词框、拖选。
pub fn recognize_words(shot: &Shot) -> Result<(String, Vec<(String, (f32, f32, f32, f32))>), String> {
    if shot.is_empty() {
        return Err("空图像".to_owned());
    }
    let img = shoot_to_rgb(shot);
    let paths = locate().ok_or_else(|| {
        "未找到 RapidOCR 运行库：请在「设置 → 文字识别」里点「下载引擎」，或改用系统 OCR".to_owned()
    })?;
    let mut guard = slot().lock().map_err(|_| "OCR 引擎状态异常".to_owned())?;
    if guard.is_none() {
        *guard = Some(Engine::load(&paths)?);
    }
    let eng = guard.as_mut().unwrap();
    let items = eng.run_items(&img)?;
    let text = items
        .iter()
        .map(|(t, _)| t.as_str())
        .collect::<Vec<_>>()
        .join("\n");
    let words = items
        .into_iter()
        .map(|(t, b)| {
            (
                t,
                (
                    b.x0.max(0.0),
                    b.y0.max(0.0),
                    (b.x1 - b.x0).max(1.0),
                    (b.y1 - b.y0).max(1.0),
                ),
            )
        })
        .collect();
    Ok((text, words))
}

/// 识别一张图。长图按 1600px 切条，条与条之间留 60px 重叠后去重。
pub fn recognize(shot: &Shot) -> Result<String, String> {
    if shot.is_empty() {
        return Err("空图像".to_owned());
    }
    let img = shoot_to_rgb(shot);
    let paths = locate().ok_or_else(|| {
        "未找到 RapidOCR 运行库：请在「设置 → 文字识别」里点「下载引擎」，或改用系统 OCR".to_owned()
    })?;

    let mut guard = slot().lock().map_err(|_| "OCR 引擎状态异常".to_owned())?;
    if guard.is_none() {
        *guard = Some(Engine::load(&paths)?);
    }
    let eng = guard.as_mut().unwrap();

    const BAND: u32 = 1600;
    if img.height() <= BAND * 2 {
        return eng.run(&img);
    }
    let mut out: Vec<String> = Vec::new();
    let mut y = 0u32;
    while y < img.height() {
        let h = BAND.min(img.height() - y);
        let band = image::imageops::crop_imm(&img, 0, y, img.width(), h).to_image();
        let text = eng.run(&band)?;
        for line in text.lines() {
            if out.last().map(|l| l != line).unwrap_or(true) {
                out.push(line.to_owned());
            }
        }
        if h < BAND {
            break;
        }
        y += BAND;
    }
    Ok(out.join("\n"))
}
// ---------------- 引擎下载 / 安装 ----------------

const RUNTIME_URL: &str =
    "https://pub-6df008c7dbb144a0bb95061716d54ce4.r2.dev/releases/v1.0.70/ocr-runtime-windows-312.zip";

fn find_named(dir: &std::path::Path, name: &str, depth: usize) -> Option<PathBuf> {
    if depth > 4 {
        return None;
    }
    let rd = std::fs::read_dir(dir).ok()?;
    for entry in rd.flatten() {
        let p = entry.path();
        if p.is_file() && p.file_name().map(|n| n == name).unwrap_or(false) {
            return Some(p);
        }
    }
    for entry in std::fs::read_dir(dir).ok()?.flatten() {
        let p = entry.path();
        if p.is_dir() {
            if let Some(hit) = find_named(&p, name, depth + 1) {
                return Some(hit);
            }
        }
    }
    None
}

/// 装好离线引擎：优先复用本机已有的 Python 运行时，否则下载压缩包只取 dll + 三个模型
pub fn install(report: &mut dyn FnMut(&str)) -> Result<String, String> {
    let base = crate::config::dir().ok_or_else(|| "找不到配置目录".to_owned())?;
    let dst = base.join("ocr");
    std::fs::create_dir_all(&dst).map_err(|e| e.to_string())?;

    // 1) 本机已经有 Python 版运行库，直接复制（不联网）
    for src in python_dirs() {
        let dll = src.join("onnxruntime").join("capi").join("onnxruntime.dll");
        if !dll.is_file() {
            continue;
        }
        let Some((det, rec)) = models_in(&src.join("rapidocr").join("models")) else {
            continue;
        };
        report("正在复用本机已下载的运行库…");
        std::fs::copy(&dll, dst.join("onnxruntime.dll")).map_err(|e| e.to_string())?;
        for m in [det, rec] {
            let name = m.file_name().map(|n| n.to_owned()).unwrap_or_default();
            std::fs::copy(&m, dst.join(name)).map_err(|e| e.to_string())?;
        }
        return Ok(format!("引擎已就绪：{}", dst.display()));
    }

    // 2) 老老实实下载（约 96 MB），只留需要的文件
    report("正在下载运行库（约 96 MB，请稍候）…");
    let zip = std::env::temp_dir().join("toolbox-ocr-runtime.zip");
    let _ = std::fs::remove_file(&zip);
    let st = std::process::Command::new("curl.exe")
        .args(["-L", "--fail", "--max-time", "1800", "-o"])
        .arg(&zip)
        .arg(RUNTIME_URL)
        .status()
        .map_err(|e| format!("调用 curl 失败：{e}"))?;
    if !st.success() {
        return Err("下载失败，请检查网络后重试".to_owned());
    }

    report("正在解压…");
    let ex = std::env::temp_dir().join("toolbox-ocr-runtime");
    let _ = std::fs::remove_dir_all(&ex);
    std::fs::create_dir_all(&ex).map_err(|e| e.to_string())?;
    let st = std::process::Command::new("tar.exe")
        .arg("-xf")
        .arg(&zip)
        .arg("-C")
        .arg(&ex)
        .status()
        .map_err(|e| format!("解压失败：{e}"))?;
    if !st.success() {
        return Err("压缩包解压失败".to_owned());
    }

    let dll = find_named(&ex, "onnxruntime.dll", 0)
        .ok_or_else(|| "压缩包里没有 onnxruntime.dll".to_owned())?;
    std::fs::copy(&dll, dst.join("onnxruntime.dll")).map_err(|e| e.to_string())?;
    for name in ["PP-OCRv6_det_small.onnx", "PP-OCRv6_rec_small.onnx"] {
        let m = find_named(&ex, name, 0).ok_or_else(|| format!("压缩包里没有 {name}"))?;
        std::fs::copy(&m, dst.join(name)).map_err(|e| e.to_string())?;
    }
    let _ = std::fs::remove_dir_all(&ex);
    let _ = std::fs::remove_file(&zip);

    Ok(format!("引擎已安装：{}", dst.display()))
}
