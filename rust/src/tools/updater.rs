//! 应用内更新：按多个源挨个试读 version.json，和本地版本比对，给出下载入口。
//!
//! 只做「有没有新版 + 更新说明 + 打开发布页」，不自动下载替换 exe。
//! 单源不稳：国内访问 gitee 的 raw 文件经常 TLS 握手后被 RST，所以照原版一样做
//! 四源回退（Gitee 接口 / GitHub 接口 / GitHub 原文 / Gitee 原文）。

use crate::ui::widgets;
use base64::Engine;
use egui::Ui;
use std::process::Command;

/// Gitee / GitHub 的 contents 接口都会返回 base64 信封，原文地址才是裸 JSON。
const ENDPOINTS: &[(&str, &str)] = &[
    (
        "Gitee 接口",
        "https://gitee.com/api/v5/repos/jimmy_hou/personal_tool/contents/version.json?ref=main",
    ),
    (
        "GitHub 接口",
        "https://api.github.com/repos/FantasyEngineer/personal_tool/contents/version.json?ref=main",
    ),
    (
        "GitHub 原文",
        "https://raw.githubusercontent.com/FantasyEngineer/personal_tool/main/version.json",
    ),
    (
        "Gitee 原文",
        "https://gitee.com/jimmy_hou/personal_tool/raw/main/version.json",
    ),
];

const RELEASE_URL: &str = "https://github.com/FantasyEngineer/personal_tool/releases/latest";

pub struct Remote {
    pub version: String,
    pub notes: String,
}

/// 拉远端 version.json。底部栏和更新页共用，阻塞到 curl 返回。
pub fn fetch_remote() -> Result<Remote, String> {
    let mut failures: Vec<String> = Vec::new();
    for (name, url) in ENDPOINTS {
        match fetch_one(url) {
            Ok(r) => return Ok(r),
            Err(e) => failures.push(format!("- {name}：{e}")),
        }
    }
    Err(format!(
        "所有更新源都连不上（多半是网络或代理拦了这些地址）：\n{}",
        failures.join("\n")
    ))
}

fn fetch_one(url: &str) -> Result<Remote, String> {
    let out = Command::new("curl.exe")
        .args(["-sS", "-L", "-m", "10", "-A", "Toolbox/", url])
        .output()
        .map_err(|e| format!("调不到 curl.exe：{e}"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr).trim().to_owned();
        return Err(if err.is_empty() {
            "请求失败".to_owned()
        } else {
            err
        });
    }
    let text = String::from_utf8_lossy(&out.stdout).to_string();
    if text.len() > 1024 * 1024 {
        return Err("更新信息超出大小限制".to_owned());
    }
    parse_version(&text)
}

/// version.json 可能是裸 JSON，也可能是 contents 接口的 base64 信封。
fn parse_version(text: &str) -> Result<Remote, String> {
    let val: serde_json::Value =
        serde_json::from_str(text).map_err(|e| format!("返回的不是 JSON：{e}"))?;

    let val = if val.get("encoding").and_then(|v| v.as_str()) == Some("base64") {
        let content = val
            .get("content")
            .and_then(|v| v.as_str())
            .ok_or_else(|| "信封里没有 content".to_owned())?;
        let bytes = base64::engine::general_purpose::STANDARD
            .decode(content.split_whitespace().collect::<String>())
            .map_err(|e| format!("base64 解不开：{e}"))?;
        let inner = String::from_utf8(bytes).map_err(|e| format!("信封不是 UTF-8：{e}"))?;
        serde_json::from_str(&inner).map_err(|e| format!("信封内容不是 JSON：{e}"))?
    } else {
        val
    };

    let version = val
        .get("version")
        .and_then(|v| v.as_str())
        .filter(|s| !s.trim().is_empty())
        .ok_or_else(|| "没读到 version 字段".to_owned())?
        .to_owned();
    let notes = val
        .get("changelog")
        .or_else(|| val.get("notes"))
        .or_else(|| val.get("desc"))
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_owned();
    Ok(Remote { version, notes })
}

pub fn local_version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

/// 远端版本是否比本地新
pub fn is_newer(remote: &str, local: &str) -> bool {
    newer(remote, local)
}

pub fn open_release_page() {
    let _ = Command::new("cmd")
        .args(["/C", "start", "", RELEASE_URL])
        .spawn();
}

pub struct UpdateTool {
    current: String,
    latest: String,
    notes: String,
    msg: String,
    ok: bool,
    checked: bool,
}

impl Default for UpdateTool {
    fn default() -> Self {
        Self {
            current: env!("CARGO_PKG_VERSION").to_owned(),
            latest: String::new(),
            notes: String::new(),
            msg: "点「检查更新」拉一次 version.json".to_owned(),
            ok: true,
            checked: false,
        }
    }
}

impl UpdateTool {
    fn check(&mut self) {
        let remote = match fetch_remote() {
            Ok(r) => r,
            Err(e) => {
                self.ok = false;
                self.msg = e;
                return;
            }
        };
        self.latest = remote.version;
        self.notes = remote.notes;
        self.checked = true;

        if newer(&self.latest, &self.current) {
            self.ok = true;
            self.msg = format!("有新版本 {}（本地 {}）", self.latest, self.current);
        } else {
            self.ok = true;
            self.msg = format!("已是最新（{}）", self.current);
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(8.0);
        widgets::kv(ui, "本地版本", &self.current);
        if self.checked {
            widgets::kv(ui, "远端版本", &self.latest);
        }
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            if ui.button("检查更新").clicked() {
                self.check();
            }
            if ui.button("打开发布页").clicked() {
                open_release_page();
            }
        });
        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);

        if !self.notes.is_empty() {
            ui.add_space(8.0);
            widgets::section(ui, "更新说明");
            let mut view = self.notes.clone();
            egui::ScrollArea::vertical()
                .id_salt("upd-notes")
                .max_height(260.0)
                .show(ui, |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut view)
                            .desired_rows(8)
                            .desired_width(f32::INFINITY)
                            .interactive(false),
                    );
                });
        }
    }
}

/// 简易版本比较：1.0.70 > 1.0.9
fn newer(remote: &str, local: &str) -> bool {
    let parse = |s: &str| -> Vec<u32> {
        s.trim()
            .trim_start_matches('v')
            .split(['.', '-', '+'])
            .map(|p| p.trim().parse::<u32>().unwrap_or(0))
            .collect()
    };
    let a = parse(remote);
    let b = parse(local);
    for i in 0..a.len().max(b.len()) {
        let x = *a.get(i).unwrap_or(&0);
        let y = *b.get(i).unwrap_or(&0);
        if x != y {
            return x > y;
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::newer;

    #[test]
    fn compare() {
        assert!(newer("1.0.70", "1.0.9"));
        assert!(!newer("1.0.9", "1.0.70"));
        assert!(!newer("1.0.70", "1.0.70"));
        assert!(newer("v1.1", "1.0.70"));
    }
}
