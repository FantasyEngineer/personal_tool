//! 应用内更新：读 gitee 仓库里的 version.json，和本地版本比对，给出下载入口。
//!
//! 不自动下载替换，只做「有没有新版 + 更新说明 + 打开发布页」。

use crate::ui::widgets;
use egui::Ui;
use std::process::Command;

const VERSION_URL: &str = "https://gitee.com/jimmy_hou/personal_tool/raw/main/version.json";
const RELEASE_URL: &str = "https://gitee.com/jimmy_hou/personal_tool/releases";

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
        let out = Command::new("curl.exe")
            .args(["-sS", "-L", "-m", "12", VERSION_URL])
            .output();
        let text = match out {
            Ok(o) if o.status.success() => String::from_utf8_lossy(&o.stdout).to_string(),
            Ok(o) => {
                self.ok = false;
                self.msg = format!("请求失败：{}", String::from_utf8_lossy(&o.stderr).trim());
                return;
            }
            Err(e) => {
                self.ok = false;
                self.msg = format!("调不到 curl.exe：{e}");
                return;
            }
        };

        let val: serde_json::Value = match serde_json::from_str(&text) {
            Ok(v) => v,
            Err(e) => {
                self.ok = false;
                self.msg = format!("返回的不是 JSON：{e}");
                return;
            }
        };

        self.latest = val
            .get("version")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_owned();
        self.notes = val
            .get("changelog")
            .or_else(|| val.get("notes"))
            .or_else(|| val.get("desc"))
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_owned();
        self.checked = true;

        if self.latest.is_empty() {
            self.ok = false;
            self.msg = "没读到 version 字段".to_owned();
            return;
        }
        if newer(&self.latest, &self.current) {
            self.ok = true;
            self.msg = format!("有新版本 {}（本地 {}）", self.latest, self.current);
        } else {
            self.ok = true;
            self.msg = format!("已是最新（{}）", self.current);
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        widgets::hint(
            ui,
            "只检查版本号并给下载入口，不会自己替换 exe；发布由你说一声再动",
        );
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
                let _ = Command::new("cmd")
                    .args(["/C", "start", "", RELEASE_URL])
                    .spawn();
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