//! 配置：环境变量、Git、镜像源、SSH 密钥与主机、首页显示开关。
//!
//! 页签顺序照原版：环境变量 / 进程内变量 / Git 配置 / 镜像源 / SSH 密钥 / SSH 主机 / 显示开关。

use crate::ui::{theme, widgets};
use egui::{RichText, Ui};
use std::path::PathBuf;

fn home() -> PathBuf {
    std::env::var_os("USERPROFILE")
        .or_else(|| std::env::var_os("HOME"))
        .map(PathBuf::from)
        .unwrap_or_default()
}

fn run(prog: &str, args: &[&str]) -> String {
    match std::process::Command::new(prog).args(args).output() {
        Ok(o) => {
            let mut s = String::from_utf8_lossy(&o.stdout).to_string();
            if s.trim().is_empty() {
                s = String::from_utf8_lossy(&o.stderr).to_string();
            }
            s.trim_end().to_owned()
        }
        Err(e) => format!("执行 {prog} 失败：{e}"),
    }
}

/// reg query HKCU\Environment → [(名称, 值)]
fn read_user_env() -> Vec<(String, String)> {
    let out = run("reg", &["query", "HKCU\\Environment"]);
    let mut list = Vec::new();
    for line in out.lines().skip(1) {
        let t = line.trim();
        if t.is_empty() {
            continue;
        }
        // 形如 "    JAVA_HOME    REG_SZ    C:\Program Files\Java\jdk1.8.0_191"
        // 值里可能带空格，所以按 "    REG_" 切，而不是按空白切
        let Some(pos) = t.find("    REG_") else {
            continue;
        };
        let name = t[..pos].trim().to_owned();
        let rest = &t[pos + 4..];
        let value = match rest.find("    ") {
            Some(p) => rest[p..].trim().to_owned(),
            None => String::new(),
        };
        list.push((name, value));
    }
    list.sort_by(|a, b| a.0.to_lowercase().cmp(&b.0.to_lowercase()));
    list
}

fn read_proc_env() -> Vec<(String, String)> {
    let mut list: Vec<(String, String)> = std::env::vars().collect();
    list.sort_by(|a, b| a.0.to_lowercase().cmp(&b.0.to_lowercase()));
    list
}

fn read_git() -> String {
    let out = run("git", &["config", "--global", "--list"]);
    if out.is_empty() {
        "（没有读到全局 Git 配置，检查是否装了 git）".to_owned()
    } else {
        out
    }
}

fn pip_ini() -> PathBuf {
    let mut p = std::env::var_os("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(home);
    p.push("pip");
    p.push("pip.ini");
    p
}

fn npmrc() -> PathBuf {
    let mut p = home();
    p.push(".npmrc");
    p
}

fn read_mirrors() -> String {
    let mut s = String::new();
    let p = pip_ini();
    s.push_str(&format!("pip 配置（{}）\n", p.display()));
    let pip = std::fs::read_to_string(&p).unwrap_or_default();
    if pip.trim().is_empty() {
        s.push_str("（无，使用默认 PyPI）");
    } else {
        s.push_str(pip.trim());
    }
    s.push_str("\n\n");
    let n = npmrc();
    s.push_str(&format!("npm 配置（{}）\n", n.display()));
    let npm = std::fs::read_to_string(&n).unwrap_or_default();
    if npm.trim().is_empty() {
        s.push_str("（无，使用默认 registry）");
    } else {
        s.push_str(npm.trim());
    }
    s
}

fn ssh_dir() -> PathBuf {
    let mut p = home();
    p.push(".ssh");
    p
}

fn read_ssh_keys() -> Vec<(String, String)> {
    let mut list = Vec::new();
    if let Ok(rd) = std::fs::read_dir(ssh_dir()) {
        for e in rd.flatten() {
            let name = e.file_name().to_string_lossy().to_string();
            if name.ends_with(".pub") {
                let body = std::fs::read_to_string(e.path()).unwrap_or_default();
                list.push((name, body.trim().to_owned()));
            }
        }
    }
    list.sort_by(|a, b| a.0.cmp(&b.0));
    list
}

/// 解析 ~/.ssh/config 里的每个 Host 块
fn read_ssh_hosts() -> Vec<(String, String)> {
    let mut p = ssh_dir();
    p.push("config");
    let Ok(text) = std::fs::read_to_string(p) else {
        return Vec::new();
    };
    let mut out: Vec<(String, String)> = Vec::new();
    for line in text.lines() {
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            continue;
        }
        let mut it = t.splitn(2, char::is_whitespace);
        let key = it.next().unwrap_or("").to_lowercase();
        let val = it.next().unwrap_or("").trim().to_owned();
        match key.as_str() {
            "host" => out.push((val, String::new())),
            "hostname" | "user" | "port" | "identityfile" | "proxyjump" => {
                if let Some(last) = out.last_mut() {
                    if !last.1.contains(&format!("{key}=")) {
                        last.1.push_str(&format!("{key}={val}  "));
                    }
                }
            }
            _ => {}
        }
    }
    out
}

pub struct ConfigTool {
    tab: usize,
    loaded: bool,
    env_user: Vec<(String, String)>,
    env_proc: Vec<(String, String)>,
    env_filter: String,
    env_name: String,
    env_value: String,
    git: String,
    mirrors: String,
    ssh_keys: Vec<(String, String)>,
    ssh_sel: usize,
    ssh_hosts: Vec<(String, String)>,
    msg: String,
    msg_ok: bool,
}

impl Default for ConfigTool {
    fn default() -> Self {
        Self {
            tab: 0,
            loaded: false,
            env_user: Vec::new(),
            env_proc: Vec::new(),
            env_filter: String::new(),
            env_name: String::new(),
            env_value: String::new(),
            git: String::new(),
            mirrors: String::new(),
            ssh_keys: Vec::new(),
            ssh_sel: 0,
            ssh_hosts: Vec::new(),
            msg: String::new(),
            msg_ok: true,
        }
    }
}

impl ConfigTool {
    fn reload(&mut self) {
        self.env_user = read_user_env();
        self.env_proc = read_proc_env();
        self.git = read_git();
        self.mirrors = read_mirrors();
        self.ssh_keys = read_ssh_keys();
        self.ssh_hosts = read_ssh_hosts();
        self.loaded = true;
    }

    fn save_env(&mut self, name: &str, value: &str) {
        if name.trim().is_empty() {
            self.msg = "变量名不能为空".to_owned();
            self.msg_ok = false;
            return;
        }
        let out = run(
            "reg",
            &[
                "add",
                "HKCU\\Environment",
                "/v",
                name.trim(),
                "/t",
                "REG_SZ",
                "/d",
                value,
                "/f",
            ],
        );
        self.msg_ok = !out.to_lowercase().contains("错误") && !out.contains("ERROR");
        self.msg = if self.msg_ok {
            format!("已写入 {name}，新开的程序才会读到")
        } else {
            out
        };
        self.env_user = read_user_env();
    }

    fn del_env(&mut self, name: &str) {
        let out = run("reg", &["delete", "HKCU\\Environment", "/v", name, "/f"]);
        self.msg_ok = !out.to_lowercase().contains("错误") && !out.contains("ERROR");
        self.msg = if self.msg_ok {
            format!("已删除 {name}")
        } else {
            out
        };
        self.env_user = read_user_env();
    }

    fn set_mirror(&mut self, kind: &str, url: &str) {
        let (path, body) = if kind == "pip" {
            (
                pip_ini(),
                if url.is_empty() {
                    String::new()
                } else {
                    format!("[global]\nindex-url = {url}\n")
                },
            )
        } else {
            (
                npmrc(),
                if url.is_empty() {
                    String::new()
                } else {
                    format!("registry={url}\n")
                },
            )
        };
        if let Some(dir) = path.parent() {
            let _ = std::fs::create_dir_all(dir);
        }
        match std::fs::write(&path, body) {
            Ok(()) => {
                self.msg_ok = true;
                self.msg = format!(
                    "{} 已{}",
                    if kind == "pip" { "pip" } else { "npm" },
                    if url.is_empty() { "恢复官方源" } else { "切换到镜像源" }
                );
            }
            Err(e) => {
                self.msg_ok = false;
                self.msg = format!("写入 {} 失败：{e}", path.display());
            }
        }
        self.mirrors = read_mirrors();
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = theme::Pal::of(false);
        if !self.loaded {
            self.reload();
        }
        let body_h = (theme::body_height() - 52.0).max(160.0);
        ui.allocate_ui(egui::vec2(ui.available_width(), body_h), |ui| {
            match self.tab {
                0 => self.env_user_ui(ui, body_h),
                1 => self.env_proc_ui(ui, body_h),
                2 => self.git_ui(ui, body_h),
                3 => self.mirror_ui(ui, body_h),
                4 => self.ssh_keys_ui(ui, body_h),
                5 => self.ssh_hosts_ui(ui, body_h),
                _ => self.visibility_ui(ui, body_h),
            };
        });
        if !self.msg.is_empty() {
            ui.add_space(4.0);
            widgets::status(ui, self.msg_ok, &self.msg.clone());
        }
        let mut idx = self.tab;
        theme::bottom_tabs(
            ui,
            &pal,
            &[
                "环境变量",
                "进程内变量",
                "Git 配置",
                "镜像源",
                "SSH 密钥",
                "SSH 主机",
                "显示开关",
            ],
            &mut idx,
        );
        self.tab = idx;
    }

    fn mono_box(ui: &mut Ui, text: &str, h: f32) {
        egui::Frame::none()
            .stroke(egui::Stroke::new(1.0, egui::Color32::from_rgb(0xD0, 0xD0, 0xD0)))
            .rounding(egui::Rounding::same(4.0))
            .inner_margin(egui::Margin::same(6.0))
            .show(ui, |ui| {
                ui.set_width(ui.available_width());
                egui::ScrollArea::vertical()
                    .id_salt("cfg-mono")
                    .auto_shrink([false, false])
                    .max_height(h)
                    .show(ui, |ui| {
                        ui.add(
                            egui::TextEdit::multiline(&mut text.to_owned())
                                .font(egui::TextStyle::Monospace)
                                .desired_width(f32::INFINITY)
                                .interactive(false),
                        );
                    });
            });
    }

    fn env_user_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("用户环境变量").size(12.5).strong());
            if ui.button("刷新").clicked() {
                self.env_user = read_user_env();
            }
            if ui.button("打开系统设置").clicked() {
                let _ = std::process::Command::new("rundll32")
                    .args(["sysdm.cpl,EditEnvironmentVariables"])
                    .spawn();
            }
        });
        ui.add_space(6.0);
        let mut del: Option<String> = None;
        let mut use_row: Option<(String, String)> = None;
        let row_h = (h - 96.0).max(90.0);
        egui::Frame::none()
            .stroke(egui::Stroke::new(1.0, egui::Color32::from_rgb(0xD0, 0xD0, 0xD0)))
            .rounding(egui::Rounding::same(4.0))
            .inner_margin(egui::Margin::same(4.0))
            .show(ui, |ui| {
                ui.set_width(ui.available_width());
                egui::ScrollArea::vertical()
                    .id_salt("cfg-env")
                    .auto_shrink([false, false])
                    .max_height(row_h)
                    .show(ui, |ui| {
                        for (name, value) in &self.env_user {
                            ui.horizontal(|ui| {
                                if ui
                                    .add_sized(
                                        [150.0, 22.0],
                                        egui::Button::new(
                                            RichText::new(name).size(12.5).monospace(),
                                        )
                                        .frame(false),
                                    )
                                    .on_hover_text("点一下填到下面编辑")
                                    .clicked()
                                {
                                    use_row = Some((name.clone(), value.clone()));
                                }
                                let avail = (ui.available_width() - 80.0).max(80.0);
                                ui.add_sized(
                                    [avail, 20.0],
                                    egui::Label::new(
                                        RichText::new(if value.is_empty() { "（空）" } else { value })
                                            .size(12.0)
                                            .color(egui::Color32::from_rgb(0x66, 0x66, 0x66)),
                                    )
                                    .truncate(),
                                );
                                ui.with_layout(
                                    egui::Layout::right_to_left(egui::Align::Center),
                                    |ui| {
                                        if ui
                                            .add(egui::Button::new("删除").frame(false))
                                            .clicked()
                                        {
                                            del = Some(name.clone());
                                        }
                                    },
                                );
                            });
                        }
                    });
            });
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            ui.label("名称");
            theme::field(ui, &theme::Pal::of(false), &mut self.env_name, 160.0, "如 JAVA_HOME");
            ui.label("值");
            theme::field(ui, &theme::Pal::of(false), &mut self.env_value, 260.0, "路径或内容");
            if theme::primary_button(ui, &theme::Pal::of(false), "保存", 64.0).clicked() {
                let (n, v) = (self.env_name.clone(), self.env_value.clone());
                self.save_env(&n, &v);
            }
            if theme::flat_button(ui, &theme::Pal::of(false), "清空输入").clicked() {
                self.env_name.clear();
                self.env_value.clear();
            }
        });
        if let Some((n, v)) = use_row {
            self.env_name = n;
            self.env_value = v;
        }
        if let Some(n) = del {
            self.del_env(&n);
        }
    }

    fn env_proc_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("进程内变量（只读）").size(12.5).strong());
            theme::field(ui, &theme::Pal::of(false), &mut self.env_filter, 220.0, "筛变量名或值");
            if ui.button("刷新").clicked() {
                self.env_proc = read_proc_env();
            }
        });
        ui.add_space(6.0);
        let mut text = String::new();
        let q = self.env_filter.trim().to_lowercase();
        for (k, v) in &self.env_proc {
            if q.is_empty()
                || k.to_lowercase().contains(&q)
                || v.to_lowercase().contains(&q)
            {
                text.push_str(&format!("{k}={v}\n"));
            }
        }
        Self::mono_box(ui, &text, (h - 40.0).max(80.0));
    }

    fn git_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("Git 全局配置").size(12.5).strong());
            if ui.button("刷新").clicked() {
                self.git = read_git();
            }
            widgets::copy(ui, &self.git);
            if ui.button("打开 .gitconfig").clicked() {
                let mut p = home();
                p.push(".gitconfig");
                let _ = std::process::Command::new("notepad").arg(p).spawn();
            }
        });
        ui.add_space(6.0);
        Self::mono_box(ui, &self.git.clone(), (h - 40.0).max(80.0));
    }

    fn mirror_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("镜像源").size(12.5).strong());
            if ui.button("刷新").clicked() {
                self.mirrors = read_mirrors();
            }
        });
        ui.add_space(4.0);
        ui.horizontal(|ui| {
            ui.label(RichText::new("pip").size(12.5));
            if theme::flat_button(ui, &theme::Pal::of(false), "清华 TUNA").clicked() {
                self.set_mirror("pip", "https://pypi.tuna.tsinghua.edu.cn/simple");
            }
            if theme::flat_button(ui, &theme::Pal::of(false), "阿里云").clicked() {
                self.set_mirror("pip", "https://mirrors.aliyun.com/pypi/simple/");
            }
            if theme::flat_button(ui, &theme::Pal::of(false), "官方").clicked() {
                self.set_mirror("pip", "");
            }
        });
        ui.horizontal(|ui| {
            ui.label(RichText::new("npm").size(12.5));
            if theme::flat_button(ui, &theme::Pal::of(false), "npmmirror").clicked() {
                self.set_mirror("npm", "https://registry.npmmirror.com");
            }
            if theme::flat_button(ui, &theme::Pal::of(false), "官方").clicked() {
                self.set_mirror("npm", "");
            }
        });
        ui.add_space(6.0);
        Self::mono_box(ui, &self.mirrors.clone(), (h - 90.0).max(80.0));
    }

    fn ssh_keys_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("SSH 公钥").size(12.5).strong());
            if ui.button("刷新").clicked() {
                self.ssh_keys = read_ssh_keys();
            }
            if ui.button("打开 .ssh 目录").clicked() {
                let _ = std::process::Command::new("explorer").arg(ssh_dir()).spawn();
            }
        });
        ui.add_space(4.0);
        if self.ssh_keys.is_empty() {
            widgets::hint(ui, "~/.ssh 下没有 .pub 公钥文件");
            return;
        }
        self.ssh_sel = self.ssh_sel.min(self.ssh_keys.len() - 1);
        let mut sel = self.ssh_sel;
        ui.horizontal_wrapped(|ui| {
            for (i, (name, _)) in self.ssh_keys.iter().enumerate() {
                if theme::mode_button(ui, &theme::Pal::of(false), name, sel == i, 0.0).clicked() {
                    sel = i;
                }
            }
        });
        self.ssh_sel = sel;
        let body = self.ssh_keys[sel].1.clone();
        ui.horizontal(|ui| {
            widgets::copy(ui, &body);
        });
        Self::mono_box(ui, &body, (h - 90.0).max(80.0));
    }

    fn ssh_hosts_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("SSH 主机").size(12.5).strong());
            if ui.button("刷新").clicked() {
                self.ssh_hosts = read_ssh_hosts();
            }
            if ui.button("编辑 config").clicked() {
                let mut p = ssh_dir();
                p.push("config");
                let _ = std::process::Command::new("notepad").arg(p).spawn();
            }
        });
        ui.add_space(4.0);
        let mut text = String::new();
        if self.ssh_hosts.is_empty() {
            text.push_str("（~/.ssh/config 里没有 Host 配置）");
        }
        for (host, detail) in &self.ssh_hosts {
            text.push_str(&format!("{host:<22}{detail}\n"));
        }
        Self::mono_box(ui, &text, (h - 44.0).max(80.0));
    }

    fn visibility_ui(&mut self, ui: &mut Ui, h: f32) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("首页显示开关").size(12.5).strong());
            widgets::hint(ui, "取消勾选后首页不再显示这个按钮，搜索仍能找到");
        });
        ui.add_space(4.0);
        egui::ScrollArea::vertical()
            .id_salt("cfg-vis")
            .auto_shrink([false, false])
            .max_height((h - 34.0).max(80.0))
            .show(ui, |ui| {
                for cat in crate::catalog::Cat::ALL {
                    ui.label(
                        RichText::new(cat.name())
                            .size(12.0)
                            .strong()
                            .color(egui::Color32::from_rgb(0x33, 0x33, 0x33)),
                    );
                    ui.horizontal_wrapped(|ui| {
                        for meta in crate::catalog::TOOLS
                            .iter()
                            .filter(|m| m.cat == cat && !m.hidden)
                        {
                            let mut on = !crate::config::is_hidden(meta.id);
                            if ui.checkbox(&mut on, meta.name).changed() {
                                crate::config::set_hidden(meta.id, !on);
                            }
                        }
                    });
                    ui.add_space(6.0);
                }
            });
    }
}