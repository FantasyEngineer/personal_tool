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