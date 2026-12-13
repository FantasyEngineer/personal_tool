//! 本机配置：最近使用、主题、首页隐藏项。只写用户目录，不碰注册表。

use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use std::sync::{Mutex, OnceLock};

#[derive(Serialize, Deserialize, Default, Clone)]
pub struct Settings {
    #[serde(default)]
    pub recent: Vec<String>,
    #[serde(default)]
    pub searches: Vec<String>,
    #[serde(default)]
    pub dark: Option<bool>,
    /// 首页不显示的工具 id（配置 → 显示开关）
    #[serde(default)]
    pub hidden: Vec<String>,
    /// 首页大类顺序（存分类 id）
    #[serde(default)]
    pub cat_order: Vec<String>,
    /// 全局快捷键：action → "Ctrl+Alt+S"
    #[serde(default)]
    pub hotkeys: std::collections::BTreeMap<String, String>,
    /// 文字识别引擎：system / rapidocr / llm
    #[serde(default)]
    pub ocr_mode: Option<String>,
    #[serde(default)]
    pub ocr_base_url: Option<String>,
    #[serde(default)]
    pub ocr_api_key: Option<String>,
    #[serde(default)]
    pub ocr_model: Option<String>,
}

/// 快捷键动作（顺序即界面顺序），与原版 SHORTCUT_ACTIONS 一致
pub const HOTKEY_ACTIONS: [(&str, &str, &str); 7] = [
    ("rain", "文字雨", "开启 / 关闭桌面文字雨，自动联动防黑屏"),
    ("lock", "模拟锁屏", "开启 / 关闭模拟锁屏，挡住桌面同时保持系统不休眠"),
    ("capture", "截图", "像素取色与本地 OCR，框选后调整与标注，直接复制、保存或贴图"),
    ("capture_copy", "截图直复制", "框选完成后直接复制，不弹出预览"),
    ("long_capture", "长截图", "框选区域后自动滚动，逐帧拼接成一张长图"),
    ("paste_image", "贴图", "把剪贴板中的图片固定到桌面"),
    ("toggle_pins", "显示/隐藏贴图", "统一隐藏或显示全部桌面贴图"),
];

pub fn default_hotkey(action: &str) -> &'static str {
    match action {
        "rain" => "Ctrl+Alt+R",
        "lock" => "Ctrl+Alt+M",
        "capture" => "Ctrl+Alt+S",
        "capture_copy" => "Ctrl+Alt+Shift+S",
        "long_capture" => "Ctrl+Alt+L",
        "paste_image" => "Ctrl+Alt+V",
        "toggle_pins" => "Ctrl+Alt+H",
        _ => "",
    }
}

/// 进程内的快捷键绑定，托盘热键扫描每帧读它
fn hotkey_cell() -> &'static Mutex<std::collections::BTreeMap<String, String>> {
    static CELL: OnceLock<Mutex<std::collections::BTreeMap<String, String>>> = OnceLock::new();
    CELL.get_or_init(|| Mutex::new(std::collections::BTreeMap::new()))
}

pub fn load_hotkeys(map: &std::collections::BTreeMap<String, String>) {
    if let Ok(mut cell) = hotkey_cell().lock() {
        *cell = map.clone();
    }
}

pub fn hotkey_of(action: &str) -> String {
    let fallback = default_hotkey(action).to_owned();
    hotkey_cell()
        .lock()
        .ok()
        .and_then(|c| c.get(action).cloned())
        .filter(|s| !s.is_empty())
        .unwrap_or(fallback)
}

/// 进程内的「首页隐藏」集合，首页每帧读它，配置页改它。
fn hidden_cell() -> &'static Mutex<Vec<String>> {
    static CELL: OnceLock<Mutex<Vec<String>>> = OnceLock::new();
    CELL.get_or_init(|| Mutex::new(Vec::new()))
}

pub fn load_hidden(list: &[String]) {
    if let Ok(mut cell) = hidden_cell().lock() {
        *cell = list.to_vec();
    }
}

pub fn hidden_list() -> Vec<String> {
    hidden_cell().lock().map(|c| c.clone()).unwrap_or_default()
}

pub fn is_hidden(id: &str) -> bool {
    hidden_cell()
        .lock()
        .map(|c| c.iter().any(|x| x == id))
        .unwrap_or(false)
}

/// 改一条并落盘（顺带保住磁盘上的最近使用 / 搜索记录）
pub fn set_hidden(id: &str, hidden: bool) {
    if let Ok(mut cell) = hidden_cell().lock() {
        cell.retain(|x| x != id);
        if hidden {
            cell.push(id.to_owned());
        }
        let snapshot = cell.clone();
        drop(cell);
        let mut s = load();
        s.hidden = snapshot;
        save(&s);
    }
}

pub fn dir() -> Option<PathBuf> {
    let base = if cfg!(windows) {
        std::env::var_os("APPDATA").map(PathBuf::from)
    } else if cfg!(target_os = "macos") {
        std::env::var_os("HOME").map(|h| {
            let mut p = PathBuf::from(h);
            p.push("Library");
            p.push("Application Support");
            p
        })
    } else {
        std::env::var_os("XDG_CONFIG_HOME")
            .map(PathBuf::from)
            .or_else(|| {
                std::env::var_os("HOME").map(|h| {
                    let mut p = PathBuf::from(h);
                    p.push(".config");
                    p
                })
            })
    }?;
    Some(base.join("ToolboxRS"))
}

fn file() -> Option<PathBuf> {
    dir().map(|d| d.join("settings.json"))
}

pub fn load() -> Settings {
    let Some(path) = file() else {
        return Settings::default();
    };
    let Ok(text) = std::fs::read_to_string(path) else {
        return Settings::default();
    };
    serde_json::from_str(&text).unwrap_or_default()
}

pub fn save(settings: &Settings) {
    let Some(path) = file() else { return };
    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    if let Ok(text) = serde_json::to_string_pretty(settings) {
        let _ = std::fs::write(path, text);
    }
}