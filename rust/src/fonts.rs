//! 中文字体：egui 自带字体没有汉字，启动时从系统里找一个中文字体装进去。
//!
//! egui 0.29 的 `FontData` 带 face index，可以直接吃 TTC 字体集合（取第 0 个 face），
//! 所以 Windows 上优先用微软雅黑，其次等线、黑体。

use std::path::PathBuf;

pub fn install(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::default();

    if let Some((key, data)) = load_cjk() {
        fonts
            .font_data
            .insert(key.clone(), egui::FontData::from_owned(data));
        for family in [egui::FontFamily::Proportional, egui::FontFamily::Monospace] {
            fonts
                .families
                .entry(family)
                .or_default()
                .insert(0, key.clone());
        }
    }

    ctx.set_fonts(fonts);
}

fn load_cjk() -> Option<(String, Vec<u8>)> {
    for path in candidate_paths() {
        let Ok(bytes) = std::fs::read(&path) else {
            continue;
        };
        // 太小的文件肯定不是字体，避免把报错文件塞进去
        if bytes.len() < 100 * 1024 {
            continue;
        }
        let name = path
            .file_name()
            .map(|n| n.to_string_lossy().to_string())
            .unwrap_or_else(|| "cjk".to_owned());
        return Some((format!("cjk-{name}"), bytes));
    }
    None
}

fn candidate_paths() -> Vec<PathBuf> {
    if cfg!(windows) {
        let dir = std::env::var_os("SystemRoot")
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("C:\\Windows"))
            .join("Fonts");
        [
            "msyh.ttc",    // 微软雅黑
            "Deng.ttf",    // 等线
            "simhei.ttf",  // 黑体
            "msyh.ttf",    // 微软雅黑（旧版系统）
            "simkai.ttf",  // 楷体
            "simsun.ttc",  // 宋体
        ]
        .iter()
        .map(|n| dir.join(n))
        .collect()
    } else if cfg!(target_os = "macos") {
        [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/Library/Fonts/Arial Unicode.ttf",
        ]
        .iter()
        .map(PathBuf::from)
        .collect()
    } else {
        [
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
        ]
        .iter()
        .map(PathBuf::from)
        .collect()
    }
}