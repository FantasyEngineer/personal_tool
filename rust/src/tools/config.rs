//! 配置：环境变量、进程内变量、Git、镜像源、SSH 密钥、SSH 主机、显示开关。
//!
//! 布局照原版 ConfigWindow 每个标签页来：顶部按钮行（右侧灰色“保存位置”）、
//! 整行搜索框、带边框列表、底部状态行。

use crate::ui::{theme, widgets};
use egui::{Color32, RichText, Ui};
use std::path::PathBuf;

// ---------------------------------------------------------------- 基础工具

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

fn run_status(prog: &str, args: &[&str]) -> (bool, String) {
    match std::process::Command::new(prog).args(args).output() {
        Ok(o) => {
            let ok = o.status.success();
            let mut s = String::from_utf8_lossy(&o.stdout).to_string();
            if s.trim().is_empty() {
                s = String::from_utf8_lossy(&o.stderr).to_string();
            }
            (ok, s.trim().to_owned())
        }
        Err(e) => (false, format!("执行 {prog} 失败：{e}")),
    }
}

fn gray(ui: &mut Ui, text: &str) {
    ui.label(
        RichText::new(text)
            .size(11.0)
            .color(Color32::from_rgb(0x99, 0x99, 0x99)),
    );
}

fn status_line(ui: &mut Ui, ok: Option<bool>, text: &str) {
    let color = match ok {
        Some(true) => Color32::from_rgb(0x18, 0x80, 0x38),
        Some(false) => Color32::from_rgb(0xD9, 0x30, 0x25),
        None => Color32::from_rgb(0x99, 0x99, 0x99),
    };
    ui.label(RichText::new(text).size(12.0).color(color));
}

/// 带边框的列表：返回 (单击, 双击)
fn list_box(
    ui: &mut Ui,
    pal: &theme::Pal,
    id: &str,
    width: f32,
    height: f32,
    empty: &str,
    items: &[String],
    sel: &mut Option<usize>,
) -> (Option<usize>, Option<usize>) {
    let mut click = None;
    let mut double = None;
    let w = width;
    egui::Frame::none()
        .fill(Color32::from_rgb(0xFA, 0xFA, 0xFA))
        .stroke(egui::Stroke::new(1.0, pal.flat_border))
        .rounding(egui::Rounding::same(6.0))
        .inner_margin(egui::Margin::same(4.0))
        .show(ui, |ui| {
            ui.set_width((w - 10.0).max(100.0));
            egui::ScrollArea::vertical()
                .id_salt(id)
                .auto_shrink([false, false])
                .max_height(height)
                .show(ui, |ui| {
                    ui.spacing_mut().item_spacing.y = 1.0;
                    if items.is_empty() {
                        ui.add_space(6.0);
                        gray(ui, empty);
                        return;
                    }
                    for (i, text) in items.iter().enumerate() {
                        let row_w = ui.available_width();
                        let (rect, resp) = ui.allocate_exact_size(
                            egui::vec2(row_w, 22.0),
                            egui::Sense::click(),
                        );
                        let selected = *sel == Some(i);
                        if selected {
                            ui.painter().rect_filled(
                                rect,
                                3.0,
                                Color32::from_rgb(0xE8, 0xF0, 0xFE),
                            );
                        } else if resp.hovered() {
                            ui.painter().rect_filled(
                                rect,
                                3.0,
                                Color32::from_rgb(0xF1, 0xF5, 0xFB),
                            );
                        }
                        let color = if selected {
                            Color32::from_rgb(0x1A, 0x73, 0xE8)
                        } else {
                            Color32::from_rgb(0x33, 0x33, 0x33)
                        };
                        ui.painter().text(
                            rect.left_center() + egui::vec2(8.0, 0.0),
                            egui::Align2::LEFT_CENTER,
                            text,
                            egui::FontId::monospace(12.0),
                            color,
                        );
                        if resp.clicked() {
                            *sel = Some(i);
                            click = Some(i);
                        }
                        if resp.double_clicked() {
                            *sel = Some(i);
                            double = Some(i);
                        }
                    }
                });
        });
    (click, double)
}

// ---------------------------------------------------------------- 环境变量

fn read_user_env() -> Vec<(String, String)> {
    let out = run("reg", &["query", "HKCU\\Environment"]);
    let mut list = Vec::new();
    for line in out.lines().skip(1) {
        let t = line.trim();
        if t.is_empty() {
            continue;
        }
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

fn valid_env_name(name: &str) -> bool {
    !name.is_empty()
        && !name.chars().next().map(|c| c.is_ascii_digit()).unwrap_or(true)
        && name
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '_')
}

// ---------------------------------------------------------------- Git

fn git_global_path() -> PathBuf {
    let mut p = home();
    p.push(".gitconfig");
    p
}

fn read_git() -> (bool, Vec<(String, String)>) {
    let (ok, out) = run_status("git", &["config", "--global", "--list"]);
    if !ok {
        return (false, Vec::new());
    }
    let mut list = Vec::new();
    for line in out.lines() {
        if let Some(p) = line.find('=') {
            list.push((line[..p].trim().to_owned(), line[p + 1..].trim().to_owned()));
        }
    }
    (true, list)
}

// ---------------------------------------------------------------- 镜像源

struct MirrorRow {
    name: &'static str,
    options: Vec<(&'static str, Option<&'static str>)>,
    current: Option<String>,
    path: PathBuf,
    note: &'static str,
    err: Option<String>,
}

fn npmrc() -> PathBuf {
    let mut p = home();
    p.push(".npmrc");
    p
}

fn pip_conf() -> PathBuf {
    let mut p = std::env::var_os("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(home);
    p.push("pip");
    p.push("pip.ini");
    p
}

fn go_env() -> PathBuf {
    let mut p = std::env::var_os("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(home);
    p.push("go");
    p.push("env");
    p
}

fn maven_settings() -> PathBuf {
    let mut p = home();
    p.push(".m2");
    p.push("settings.xml");
    p
}

fn docker_daemon() -> PathBuf {
    let mut p = home();
    p.push(".docker");
    p.push("daemon.json");
    p
}

/// 读 ini 里某一节的某个键（无节传 None）
fn ini_get(path: &PathBuf, section: Option<&str>, key: &str) -> Option<String> {
    let text = std::fs::read_to_string(path).ok()?;
    let mut cur = String::new();
    for line in text.lines() {
        let t = line.trim();
        if t.starts_with('[') && t.ends_with(']') {
            cur = t[1..t.len() - 1].trim().to_lowercase();
            continue;
        }
        if let Some(p) = t.find('=') {
            let in_section = match section {
                None => true,
                Some(s) => cur == s.to_lowercase(),
            };
            if in_section && t[..p].trim().eq_ignore_ascii_case(key) {
                return Some(t[p + 1..].trim().to_owned());
            }
        }
    }
    None
}

fn ini_set(path: &PathBuf, section: Option<&str>, key: &str, value: Option<&str>) {
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let mut out: Vec<String> = Vec::new();
    let mut cur = String::new();
    let mut done = false;
    let mut section_seen = section.is_none();
    for line in text.lines() {
        let t = line.trim();
        if t.starts_with('[') && t.ends_with(']') {
            cur = t[1..t.len() - 1].trim().to_lowercase();
            if let Some(s) = section {
                if cur == s.to_lowercase() {
                    section_seen = true;
                }
            }
            out.push(line.to_owned());
            continue;
        }
        let in_section = match section {
            None => true,
            Some(s) => cur == s.to_lowercase(),
        };
        if let Some(p) = t.find('=') {
            if in_section && !done && t[..p].trim().eq_ignore_ascii_case(key) {
                done = true;
                if let Some(v) = value {
                    out.push(format!("{key}={v}"));
                }
                continue;
            }
        }
        out.push(line.to_owned());
    }
    if !done {
        if let Some(v) = value {
            if !section_seen {
                if let Some(s) = section {
                    out.push(format!("[{s}]"));
                }
            }
            out.push(format!("{key}={v}"));
        }
    }
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    let mut body = out.join("\n");
    if !body.is_empty() && !body.ends_with('\n') {
        body.push('\n');
    }
    let _ = std::fs::write(path, body);
}

fn backup(path: &PathBuf) {
    if path.is_file() {
        let mut bak = path.clone().into_os_string();
        bak.push(".bak");
        let _ = std::fs::copy(path, PathBuf::from(bak));
    }
}

fn maven_get() -> Option<String> {
    let text = std::fs::read_to_string(maven_settings()).ok()?;
    let low = text.to_lowercase();
    let pos = low.find("<mirror")?;
    let end = low[pos..].find("</mirror>")? + pos;
    let block = &text[pos..end];
    let urls = block.find("<url>")? + 5;
    let urle = block[urls..].find("</url>")? + urls;
    Some(block[urls..urle].trim().to_owned())
}

fn maven_set(url: Option<&str>) -> Result<(), String> {
    let path = maven_settings();
    let text = std::fs::read_to_string(&path).unwrap_or_default();
    let block = match url {
        Some(u) => format!(
            "<mirror>\n      <id>toolbox-mirror</id>\n      <mirrorOf>central</mirrorOf>\n      <name>personal_toolbox mirror</name>\n      <url>{u}</url>\n    </mirror>"
        ),
        None => String::new(),
    };
    backup(&path);
    if text.trim().is_empty() {
        if let Some(dir) = path.parent() {
            let _ = std::fs::create_dir_all(dir);
        }
        let doc = format!(
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<settings>\n  <mirrors>\n    {block}\n  </mirrors>\n</settings>\n"
        );
        return std::fs::write(&path, doc).map_err(|e| e.to_string());
    }
    let low = text.to_lowercase();
    if let Some(pos) = low.find("<mirrors") {
        let open_end = low[pos..].find('>').map(|p| p + pos + 1).unwrap_or(pos);
        match low[open_end..].find("</mirrors>") {
            Some(rel) => {
                let close = open_end + rel;
                let new = format!("{}\n    {block}\n  {}", &text[..open_end], &text[close..]);
                return std::fs::write(&path, new).map_err(|e| e.to_string());
            }
            None => return Err("settings.xml 的 <mirrors> 没有闭合，请手动修正".to_owned()),
        }
    }
    if let Some(pos) = low.rfind("</settings>") {
        let new = format!(
            "{}  <mirrors>\n    {block}\n  </mirrors>\n{}",
            &text[..pos],
            &text[pos..]
        );
        return std::fs::write(&path, new).map_err(|e| e.to_string());
    }
    Err("settings.xml 缺少 <settings> 根节点，请手动修正".to_owned())
}

fn docker_get() -> Option<String> {
    let text = std::fs::read_to_string(docker_daemon()).ok()?;
    let v: serde_json::Value = serde_json::from_str(&text).ok()?;
    v.get("registry-mirrors")?
        .as_array()?
        .first()?
        .as_str()
        .map(|s| s.to_owned())
}

fn docker_set(url: Option<&str>) -> Result<(), String> {
    let path = docker_daemon();
    let text = std::fs::read_to_string(&path).unwrap_or_else(|_| "{}".to_owned());
    let mut v: serde_json::Value = serde_json::from_str(&text)
        .map_err(|e| format!("daemon.json 不是合法 JSON：{e}"))?;
    let obj = v
        .as_object_mut()
        .ok_or_else(|| "daemon.json 顶层不是对象".to_owned())?;
    match url {
        Some(u) => {
            obj.insert(
                "registry-mirrors".to_owned(),
                serde_json::json!([u]),
            );
        }
        None => {
            obj.remove("registry-mirrors");
        }
    }
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    backup(&path);
    std::fs::write(
        &path,
        serde_json::to_string_pretty(&v).unwrap_or_else(|_| "{}".to_owned()) + "\n",
    )
    .map_err(|e| e.to_string())
}

fn mirror_rows() -> Vec<MirrorRow> {
    let mut rows = Vec::new();
    let npm_path = npmrc();
    rows.push(MirrorRow {
        name: "npm / yarn",
        options: vec![
            ("官方", Some("https://registry.npmjs.org/")),
            ("淘宝 npmmirror", Some("https://registry.npmmirror.com")),
            ("腾讯云", Some("https://mirrors.cloud.tencent.com/npm/")),
        ],
        current: ini_get(&npm_path, None, "registry"),
        path: npm_path,
        note: "yarn 也读这个 .npmrc",
        err: None,
    });
    let pip_path = pip_conf();
    rows.push(MirrorRow {
        name: "pip",
        options: vec![
            ("官方默认", None),
            ("清华", Some("https://pypi.tuna.tsinghua.edu.cn/simple")),
            ("阿里云", Some("https://mirrors.aliyun.com/pypi/simple/")),
            ("腾讯云", Some("https://mirrors.cloud.tencent.com/pypi/simple")),
        ],
        current: ini_get(&pip_path, Some("global"), "index-url"),
        path: pip_path,
        note: "等价于 pip config set global.index-url",
        err: None,
    });
    let go_path = go_env();
    rows.push(MirrorRow {
        name: "Go modules",
        options: vec![
            ("官方", Some("https://proxy.golang.org,direct")),
            ("goproxy.cn", Some("https://goproxy.cn,direct")),
            (
                "阿里云",
                Some("https://mirrors.aliyun.com/goproxy/,direct"),
            ),
        ],
        current: ini_get(&go_path, None, "GOPROXY"),
        path: go_path,
        note: "等价于 go env -w GOPROXY，新开的终端立刻生效",
        err: None,
    });
    let maven_path = maven_settings();
    let maven_cur = maven_get();
    rows.push(MirrorRow {
        name: "Maven central",
        options: vec![
            ("官方（不设镜像）", None),
            ("阿里云", Some("https://maven.aliyun.com/repository/public")),
            (
                "华为云",
                Some("https://repo.huaweicloud.com/repository/maven/"),
            ),
        ],
        current: maven_cur,
        path: maven_path,
        note: "只改 central 的镜像；已有自定义 mirrors 时不覆盖",
        err: None,
    });
    let docker_path = docker_daemon();
    let docker_err = std::fs::read_to_string(&docker_path)
        .ok()
        .and_then(|t| serde_json::from_str::<serde_json::Value>(&t).err())
        .map(|e| format!("读取失败：{e}"));
    rows.push(MirrorRow {
        name: "Docker Hub",
        options: vec![
            ("官方（不设镜像）", None),
            ("DaoCloud 公共加速", Some("https://docker.m.daocloud.io")),
            (
                "清华",
                Some("https://docker.mirrors.tuna.tsinghua.edu.cn"),
            ),
        ],
        current: docker_get(),
        path: docker_path,
        note: "改完需要重启 Docker 才生效",
        err: docker_err,
    });
    rows
}

// ---------------------------------------------------------------- SSH

fn ssh_dir() -> PathBuf {
    let mut p = home();
    p.push(".ssh");
    p
}

fn ssh_config() -> PathBuf {
    let mut p = ssh_dir();
    p.push("config");
    p
}

fn find_ssh_pubkey() -> Option<(PathBuf, String)> {
    for name in ["id_ed25519.pub", "id_rsa.pub", "id_ecdsa.pub"] {
        let mut p = ssh_dir();
        p.push(name);
        if let Ok(t) = std::fs::read_to_string(&p) {
            let t = t.trim().to_owned();
            if !t.is_empty() {
                return Some((p, t));
            }
        }
    }
    None
}

struct SshBlock {
    host: Vec<String>,
    opts: Vec<(String, String)>,
}

fn parse_ssh(text: &str) -> (Vec<String>, Vec<SshBlock>) {
    let mut preamble: Vec<String> = Vec::new();
    let mut blocks: Vec<SshBlock> = Vec::new();
    for line in text.lines() {
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            if blocks.is_empty() {
                preamble.push(line.to_owned());
            } else if let Some(b) = blocks.last_mut() {
                b.opts.push(("#".to_owned(), t.to_owned()));
            }
            continue;
        }
        let mut it = t.splitn(2, char::is_whitespace);
        let key = it.next().unwrap_or("").to_owned();
        let val = it.next().unwrap_or("").trim().to_owned();
        if key.eq_ignore_ascii_case("Host") {
            blocks.push(SshBlock {
                host: val.split_whitespace().map(|s| s.to_owned()).collect(),
                opts: Vec::new(),
            });
        } else if let Some(b) = blocks.last_mut() {
            b.opts.push((key, val));
        } else {
            preamble.push(line.to_owned());
        }
    }
    (preamble, blocks)
}

fn ssh_summary(b: &SshBlock) -> String {
    let mut parts = Vec::new();
    for (k, v) in &b.opts {
        if k.starts_with('#') {
            continue;
        }
        let low = k.to_lowercase();
        if ["hostname", "user", "port", "proxyjump"].contains(&low.as_str()) {
            parts.push(if low == "hostname" {
                v.clone()
            } else {
                format!("{k}={v}")
            });
        }
    }
    parts.join("  ")
}

// ---------------------------------------------------------------- 显示开关

struct VisRow {
    label: &'static str,
    value_name: &'static str,
    on: u32,
    off: u32,
    note: &'static str,
}

const VIS_ROWS: [VisRow; 3] = [
    VisRow {
        label: "显示隐藏文件",
        value_name: "Hidden",
        on: 1,
        off: 2,
        note: "Windows 存注册表 HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced\\Hidden",
    },
    VisRow {
        label: "显示文件扩展名",
        value_name: "HideFileExt",
        on: 0,
        off: 1,
        note: "扩展名打开后一眼看出 report.pdf.exe",
    },
    VisRow {
        label: "显示受保护的系统文件",
        value_name: "ShowSuperHidden",
        on: 1,
        off: 0,
        note: "仅 Windows：bootmgr、pagefile.sys 这类",
    },
];

const ADV_KEY: &str = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced";

fn vis_read(row: &VisRow) -> Option<u32> {
    let out = run("reg", &["query", ADV_KEY, "/v", row.value_name]);
    for line in out.lines() {
        if line.contains("REG_DWORD") {
            if let Some(p) = line.find("0x") {
                if let Ok(v) = u32::from_str_radix(line[p + 2..].trim(), 16) {
                    return Some(v);
                }
            }
        }
    }
    None
}

fn vis_write(row: &VisRow, on: bool) -> (bool, String) {
    let v = if on { row.on } else { row.off };
    let (ok, out) = run_status(
        "reg",
        &[
            "add",
            ADV_KEY,
            "/v",
            row.value_name,
            "/t",
            "REG_DWORD",
            "/d",
            &v.to_string(),
            "/f",
        ],
    );
    if ok {
        (
            true,
            "已写入注册表，资源管理器若没立刻变化，重开一个窗口即可。".to_owned(),
        )
    } else {
        (false, out)
    }
}

// ---------------------------------------------------------------- 弹窗

enum Dlg {
    Env {
        title: &'static str,
        name: String,
        value: String,
        edit: bool,
    },
    EnvDel {
        name: String,
    },
    GitIdentity {
        name: String,
        email: String,
    },
    GitKey {
        key: String,
        value: String,
        edit: bool,
    },
    MirrorCustom {
        index: usize,
        url: String,
    },
}

// ---------------------------------------------------------------- 主体

pub struct ConfigTool {
    tab: usize,
    loaded: bool,
    dlg: Option<Dlg>,

    env_user: Vec<(String, String)>,
    env_filter: String,
    env_sel: Option<usize>,
    env_status: (Option<bool>, String),

    proc_filter: String,

    git: Vec<(String, String)>,
    git_filter: String,
    git_sel: Option<usize>,
    git_status: (Option<bool>, String),
    git_missing: bool,

    mirrors: Vec<MirrorRow>,
    mirror_status: (Option<bool>, String),

    ssh_pub: Option<(PathBuf, String)>,
    ssh_status: (Option<bool>, String),

    ssh_hosts: Vec<SshBlock>,
    ssh_preamble: Vec<String>,
    ssh_sel: Option<usize>,
    ssh_fields: [String; 6],
    ssh_extras: String,
    host_status: (Option<bool>, String),

    vis_msg: (Option<bool>, String),
}

impl Default for ConfigTool {
    fn default() -> Self {
        Self {
            tab: 0,
            loaded: false,
            dlg: None,
            env_user: Vec::new(),
            env_filter: String::new(),
            env_sel: None,
            env_status: (None, "双击条目可直接修改。".to_owned()),
            proc_filter: String::new(),
            git: Vec::new(),
            git_filter: String::new(),
            git_sel: None,
            git_status: (None, String::new()),
            git_missing: false,
            mirrors: Vec::new(),
            mirror_status: (None, String::new()),
            ssh_pub: None,
            ssh_status: (None, String::new()),
            ssh_hosts: Vec::new(),
            ssh_preamble: Vec::new(),
            ssh_sel: None,
            ssh_fields: Default::default(),
            ssh_extras: String::new(),
            host_status: (None, String::new()),
            vis_msg: (
                None,
                "勾选即生效，写入的都是当前用户的设置，不需要管理员权限。".to_owned(),
            ),
        }
    }
}

impl ConfigTool {
    fn reload(&mut self) {
        self.env_user = read_user_env();
        let (ok, list) = read_git();
        self.git_missing = !ok;
        self.git = list;
        self.mirrors = mirror_rows();
        self.ssh_pub = find_ssh_pubkey();
        self.reload_ssh_hosts();
        self.loaded = true;
    }

    fn reload_ssh_hosts(&mut self) {
        let text = std::fs::read_to_string(ssh_config()).unwrap_or_default();
        let (pre, blocks) = parse_ssh(&text);
        self.ssh_preamble = pre;
        self.ssh_hosts = blocks;
        if self.ssh_hosts.is_empty() {
            self.ssh_sel = None;
            self.new_host_form();
        } else {
            self.ssh_sel = Some(0);
            self.load_host_form(0);
        }
    }

    fn new_host_form(&mut self) {
        self.ssh_fields = Default::default();
        self.ssh_extras.clear();
    }

    fn load_host_form(&mut self, idx: usize) {
        let Some(b) = self.ssh_hosts.get(idx) else {
            return;
        };
        let mut f: [String; 6] = Default::default();
        f[0] = b.host.join(" ");
        let mut extras = Vec::new();
        for (k, v) in &b.opts {
            if k.starts_with('#') {
                if !v.is_empty() {
                    extras.push(v.clone());
                }
                continue;
            }
            let low = k.to_lowercase();
            let slot = match low.as_str() {
                "hostname" => Some(1),
                "user" => Some(2),
                "port" => Some(3),
                "identityfile" => Some(4),
                "proxyjump" => Some(5),
                _ => None,
            };
            match slot {
                Some(i) => f[i] = v.clone(),
                None => extras.push(format!("{k} {v}")),
            }
        }
        self.ssh_fields = f;
        self.ssh_extras = extras.join("\n");
    }

    fn save_host(&mut self) {
        let aliases: Vec<String> = self.ssh_fields[0]
            .split_whitespace()
            .map(|s| s.to_owned())
            .collect();
        if aliases.is_empty() {
            self.host_status = (Some(false), "别名不能为空，例如 prod。".to_owned());
            return;
        }
        if self.ssh_fields[3].trim().is_empty() == false && !self.ssh_fields[3].trim().chars().all(|c| c.is_ascii_digit())
        {
            self.host_status = (Some(false), "端口只能是数字。".to_owned());
            return;
        }
        if self.ssh_fields[1].trim().is_empty()
            && !aliases.iter().any(|a| a.contains('.') || a.contains('*'))
        {
            self.host_status = (
                Some(false),
                "别名不是域名或通配符时必须填 HostName。".to_owned(),
            );
            return;
        }
        let mut opts: Vec<(String, String)> = Vec::new();
        let map = [
            ("HostName", 1usize),
            ("User", 2),
            ("Port", 3),
            ("IdentityFile", 4),
            ("ProxyJump", 5),
        ];
        for (key, i) in map {
            let v = self.ssh_fields[i].trim();
            if !v.is_empty() {
                opts.push((key.to_owned(), v.to_owned()));
            }
        }
        for line in self.ssh_extras.lines() {
            let t = line.trim();
            if t.is_empty() || t.starts_with('#') {
                continue;
            }
            let mut it = t.splitn(2, char::is_whitespace);
            let k = it.next().unwrap_or("").to_owned();
            let v = it.next().unwrap_or("").trim().to_owned();
            if !k.is_empty() {
                opts.push((k, v));
            }
        }
        let block = SshBlock {
            host: aliases,
            opts,
        };
        if let Some(i) = self.ssh_sel {
            if i < self.ssh_hosts.len() {
                self.ssh_hosts[i] = block;
            } else {
                self.ssh_hosts.push(block);
            }
        } else {
            self.ssh_hosts.push(block);
        }
        self.write_ssh();
    }

    fn write_ssh(&mut self) {
        let mut out = String::new();
        for line in &self.ssh_preamble {
            out.push_str(line);
            out.push('\n');
        }
        for b in &self.ssh_hosts {
            out.push_str(&format!("Host {}\n", b.host.join(" ")));
            for (k, v) in &b.opts {
                if k.starts_with('#') {
                    out.push_str(&format!("    {v}\n"));
                } else {
                    out.push_str(&format!("    {k} {v}\n"));
                }
            }
            out.push('\n');
        }
        let path = ssh_config();
        if let Some(dir) = path.parent() {
            let _ = std::fs::create_dir_all(dir);
        }
        match std::fs::write(&path, out) {
            Ok(()) => {
                self.host_status = (Some(true), format!("已保存 {}", path.display()));
                let sel = self.ssh_sel;
                self.reload_ssh_hosts();
                if let Some(i) = sel {
                    self.ssh_sel = Some(i.min(self.ssh_hosts.len().saturating_sub(1)));
                }
            }
            Err(e) => self.host_status = (Some(false), format!("保存失败：{e}")),
        }
    }

    fn delete_host(&mut self) {
        let Some(i) = self.ssh_sel else {
            self.host_status = (Some(false), "请先选中一个 Host。".to_owned());
            return;
        };
        if i >= self.ssh_hosts.len() {
            return;
        }
        let name = self.ssh_hosts[i].host.join(" ");
        self.ssh_hosts.remove(i);
        self.write_ssh();
        self.host_status = (Some(true), format!("已删除 Host {name}"));
    }

    fn apply_mirror(&mut self, idx: usize, url: Option<&'static str>) {
        let Some(row) = self.mirrors.get(idx) else {
            return;
        };
        let path = row.path.clone();
        let name = row.name;
        let res = match name {
            "npm / yarn" => {
                backup(&path);
                ini_set(&path, None, "registry", url);
                Ok(())
            }
            "pip" => {
                backup(&path);
                ini_set(&path, Some("global"), "index-url", url);
                Ok(())
            }
            "Go modules" => {
                backup(&path);
                ini_set(&path, None, "GOPROXY", url);
                Ok(())
            }
            "Maven central" => maven_set(url),
            _ => docker_set(url),
        };
        self.mirrors = mirror_rows();
        match res {
            Ok(()) => {
                self.mirror_status = match url {
                    Some(u) => (Some(true), format!("已切换 {name} → {u}")),
                    None => (
                        Some(true),
                        format!("已清除 {name} 的镜像覆盖，恢复官方默认"),
                    ),
                };
            }
            Err(e) => self.mirror_status = (Some(false), format!("{name}: {e}")),
        }
    }

    fn set_identity(&mut self, name: &str, email: &str) {
        if name.trim().is_empty() {
            self.git_status = (Some(false), "用户名不能为空。".to_owned());
            return;
        }
        let (ok1, out1) = run_status("git", &["config", "--global", "user.name", name.trim()]);
        let (ok2, out2) = run_status("git", &["config", "--global", "user.email", email.trim()]);
        if ok1 && ok2 {
            self.git_status = (
                Some(true),
                format!("已设置 user.name={} user.email={}", name.trim(), email.trim()),
            );
        } else {
            self.git_status = (Some(false), format!("{out1}{out2}"));
        }
        let (_, list) = read_git();
        self.git = list;
    }

    fn set_git_key(&mut self, key: &str, value: &str) {
        if key.trim().is_empty() {
            self.git_status = (Some(false), "配置项不能为空，例如 user.name。".to_owned());
            return;
        }
        let (ok, out) = run_status(
            "git",
            &["config", "--global", key.trim(), value.trim()],
        );
        if ok {
            self.git_status = (
                Some(true),
                format!("已写入 {} = {}", key.trim(), value.trim()),
            );
        } else {
            self.git_status = (Some(false), out);
        }
        let (_, list) = read_git();
        self.git = list;
    }

    fn delete_git_key(&mut self, key: &str) {
        let (ok, out) = run_status("git", &["config", "--global", "--unset", key]);
        if ok {
            self.git_status = (Some(true), format!("已删除 {key}"));
        } else {
            self.git_status = (Some(false), out);
        }
        let (_, list) = read_git();
        self.git = list;
        self.git_sel = None;
    }

    fn save_env(&mut self, name: &str, value: &str) {
        let name = name.trim();
        if !valid_env_name(name) {
            self.env_status = (
                Some(false),
                "变量名只能由字母、数字、下划线组成，且不能以数字开头。".to_owned(),
            );
            return;
        }
        if value.contains('\n') {
            self.env_status = (Some(false), "变量值不能包含换行。".to_owned());
            return;
        }
        let (ok, out) = run_status(
            "reg",
            &[
                "add",
                "HKCU\\Environment",
                "/v",
                name,
                "/t",
                "REG_SZ",
                "/d",
                value,
                "/f",
            ],
        );
        if ok {
            self.env_status = (
                Some(true),
                format!("已保存 {name} = {value}（HKEY_CURRENT_USER\\Environment）"),
            );
            self.env_user = read_user_env();
        } else {
            self.env_status = (Some(false), format!("保存失败：{out}"));
        }
    }

    fn delete_env(&mut self, name: &str) {
        let (ok, out) = run_status("reg", &["delete", "HKCU\\Environment", "/v", name, "/f"]);
        if ok {
            self.env_user = read_user_env();
            self.env_status = (Some(true), format!("已删除 {name}。"));
        } else {
            self.env_status = (Some(false), format!("删除失败：{out}"));
        }
    }

    // ------------------------------------------------------------ 界面

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = theme::Pal::of(ui.visuals().dark_mode);
        if !self.loaded {
            self.reload();
        }
        let body_h = (theme::body_height() - 52.0).max(160.0);
        ui.allocate_ui(egui::vec2(ui.available_width(), body_h), |ui| {
            match self.tab {
                0 => self.env_user_ui(ui, &pal, body_h),
                1 => self.env_proc_ui(ui, &pal, body_h),
                2 => self.git_ui(ui, &pal, body_h),
                3 => self.mirror_ui(ui, &pal, body_h),
                4 => self.ssh_keys_ui(ui, &pal, body_h),
                5 => self.ssh_hosts_ui(ui, &pal, body_h),
                _ => self.visibility_ui(ui, &pal, body_h),
            };
        });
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
        self.dialog_ui(ui.ctx());
    }

    fn env_user_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        let mut act: Option<&'static str> = None;
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if theme::primary_button(ui, pal, "添加", 72.0).clicked() {
                act = Some("add");
            }
            if theme::flat_button(ui, pal, "修改").clicked() {
                act = Some("edit");
            }
            if theme::flat_button(ui, pal, "删除").clicked() {
                act = Some("del");
            }
            if theme::flat_button(ui, pal, "终端查看").clicked() {
                act = Some("term");
            }
            if theme::flat_button(ui, pal, "刷新").clicked() {
                act = Some("refresh");
            }
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                gray(ui, "保存位置: HKEY_CURRENT_USER\\Environment");
            });
        });
        ui.add_space(6.0);
        theme::field(ui, pal, &mut self.env_filter, ui.available_width(), "搜索变量名或值...");
        ui.add_space(4.0);

        let q = self.env_filter.trim().to_lowercase();
        let items: Vec<String> = self
            .env_user
            .iter()
            .filter(|(k, v)| {
                q.is_empty() || k.to_lowercase().contains(&q) || v.to_lowercase().contains(&q)
            })
            .map(|(k, v)| format!("{k} = {v}"))
            .collect();
        let (_, double) = list_box(
            ui,
            pal,
            "cfg-env",
            ui.available_width(),
            (h - 128.0).max(120.0),
            "无匹配变量",
            &items,
            &mut self.env_sel,
        );
        if double.is_some() {
            act = Some("edit");
        }
        ui.add_space(4.0);
        status_line(ui, self.env_status.0, &self.env_status.1);

        let name_of = |sel: Option<usize>| -> Option<(String, String)> {
            let idx = sel?;
            self.env_user
                .iter()
                .find(|(k, v)| {
                    let target = format!("{k} = {v}");
                    items.get(idx) == Some(&target)
                })
                .cloned()
        };

        match act {
            Some("add") => {
                self.dlg = Some(Dlg::Env {
                    title: "添加环境变量",
                    name: String::new(),
                    value: String::new(),
                    edit: false,
                });
            }
            Some("edit") => match name_of(self.env_sel) {
                Some((k, v)) => {
                    self.dlg = Some(Dlg::Env {
                        title: "修改变量值",
                        name: k,
                        value: v,
                        edit: true,
                    })
                }
                None => self.env_status = (Some(false), "请先选中一个变量。".to_owned()),
            },
            Some("del") => match name_of(self.env_sel) {
                Some((k, _)) => self.dlg = Some(Dlg::EnvDel { name: k }),
                None => self.env_status = (Some(false), "请先选中一个变量。".to_owned()),
            },
            Some("term") => match name_of(self.env_sel) {
                Some((k, _)) => {
                    let (ok, _) = run_status(
                        "cmd",
                        &["/c", "start", "cmd", "/k", &format!("echo %{k}%")],
                    );
                    self.env_status = if ok {
                        (Some(true), format!("已在新终端中展示 {k}。"))
                    } else {
                        (Some(false), "打开终端失败。".to_owned())
                    };
                }
                None => self.env_status = (Some(false), "请先选中一个变量。".to_owned()),
            },
            Some("refresh") => {
                self.env_user = read_user_env();
                self.env_status = (None, "已刷新。".to_owned());
            }
            _ => {}
        }
    }

    fn env_proc_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        self.env_proc_ui_impl(ui, pal, h);
    }

    fn env_proc_ui_impl(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        theme::field(
            ui,
            pal,
            &mut self.proc_filter,
            ui.available_width(),
            "搜索变量名或值...",
        );
        ui.add_space(6.0);
        let q = self.proc_filter.trim().to_lowercase();
        let mut text = String::new();
        for (k, v) in read_proc_env() {
            if q.is_empty() || k.to_lowercase().contains(&q) || v.to_lowercase().contains(&q) {
                text.push_str(&format!("{k} = {v}\n"));
            }
        }
        if text.is_empty() {
            text.push_str("无匹配变量");
        }
        let mut view = text;
        let w = ui.available_width();
        egui::Frame::none()
            .fill(Color32::from_rgb(0xFA, 0xFA, 0xFA))
            .stroke(egui::Stroke::new(1.0, pal.flat_border))
            .rounding(egui::Rounding::same(4.0))
            .inner_margin(egui::Margin::same(8.0))
            .show(ui, |ui| {
                egui::ScrollArea::vertical()
                    .id_salt("cfg-proc")
                    .auto_shrink([false, false])
                    .max_height((h - 62.0).max(80.0))
                    .show(ui, |ui| {
                        ui.add(
                            egui::TextEdit::multiline(&mut view)
                                .font(egui::TextStyle::Monospace)
                                .desired_width(f32::INFINITY)
                                .frame(false)
                                .interactive(false),
                        );
                    });
            });
        let _ = w;
    }

    fn git_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        let mut act: Option<&'static str> = None;
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if theme::primary_button(ui, pal, "设置身份", 84.0).clicked() {
                act = Some("identity");
            }
            if theme::flat_button(ui, pal, "添加配置项").clicked() {
                act = Some("add");
            }
            if theme::flat_button(ui, pal, "删除选中").clicked() {
                act = Some("del");
            }
            if theme::flat_button(ui, pal, "刷新").clicked() {
                act = Some("refresh");
            }
            if theme::flat_button(ui, pal, "下载 Git").clicked() {
                act = Some("download");
            }
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                gray(ui, &format!("保存位置: {}", git_global_path().display()));
            });
        });
        ui.add_space(6.0);
        theme::field(ui, pal, &mut self.git_filter, ui.available_width(), "搜索配置项或值...");
        ui.add_space(4.0);

        let q = self.git_filter.trim().to_lowercase();
        let items: Vec<String> = self
            .git
            .iter()
            .filter(|(k, v)| q.is_empty() || k.to_lowercase().contains(&q) || v.to_lowercase().contains(&q))
            .map(|(k, v)| format!("{k} = {v}"))
            .collect();
        let (_, double) = list_box(
            ui,
            pal,
            "cfg-git",
            ui.available_width(),
            (h - 128.0).max(120.0),
            "全局配置中没有匹配项",
            &items,
            &mut self.git_sel,
        );
        if double.is_some() {
            act = Some("edit");
        }
        ui.add_space(4.0);
        if self.git_missing {
            status_line(ui, Some(false), "没有读到全局 Git 配置，检查是否装了 git");
        } else if !self.git_status.1.is_empty() {
            status_line(ui, self.git_status.0, &self.git_status.1);
        } else {
            status_line(
                ui,
                None,
                &format!("共 {} 项配置。双击条目可直接修改。", self.git.len()),
            );
        }

        let selected = self
            .git_sel
            .and_then(|i| items.get(i).cloned())
            .and_then(|line| line.split_once(" = ").map(|(k, v)| (k.to_owned(), v.to_owned())));

        match act {
            Some("identity") => {
                let cur_name = self
                    .git
                    .iter()
                    .find(|(k, _)| k == "user.name")
                    .map(|(_, v)| v.clone())
                    .unwrap_or_default();
                let cur_mail = self
                    .git
                    .iter()
                    .find(|(k, _)| k == "user.email")
                    .map(|(_, v)| v.clone())
                    .unwrap_or_default();
                self.dlg = Some(Dlg::GitIdentity {
                    name: cur_name,
                    email: cur_mail,
                });
            }
            Some("add") => {
                self.dlg = Some(Dlg::GitKey {
                    key: String::new(),
                    value: String::new(),
                    edit: false,
                })
            }
            Some("edit") => match selected {
                Some((k, v)) => {
                    self.dlg = Some(Dlg::GitKey {
                        key: k,
                        value: v,
                        edit: true,
                    })
                }
                None => self.git_status = (Some(false), "请先选中一项配置。".to_owned()),
            },
            Some("del") => match selected {
                Some((k, _)) => self.delete_git_key(&k),
                None => self.git_status = (Some(false), "请先选中一项配置。".to_owned()),
            },
            Some("refresh") => {
                let (ok, list) = read_git();
                self.git_missing = !ok;
                self.git = list;
                self.git_status = (None, String::new());
            }
            Some("download") => {
                let _ = std::process::Command::new("cmd")
                    .args(["/c", "start", "", "https://git-scm.com/downloads"])
                    .spawn();
            }
            _ => {}
        }
    }

    fn mirror_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        let mut refresh = false;
        ui.horizontal(|ui| {
            if theme::flat_button(ui, pal, "刷新").clicked() {
                refresh = true;
            }
            ui.add_space(6.0);
            gray(ui, "选择即写入对应配置文件，原文件备份为同名 .bak");
        });
        if refresh {
            self.mirrors = mirror_rows();
        }
        ui.add_space(10.0);

        let mut apply: Option<(usize, Option<&'static str>)> = None;
        let mut custom: Option<usize> = None;
        let mut reveal: Option<PathBuf> = None;
        for (i, row) in self.mirrors.iter().enumerate() {
            ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 10.0;
                ui.allocate_ui(egui::vec2(96.0, 26.0), |ui| {
                    ui.label(RichText::new(row.name).size(12.5).strong());
                });
                let mut label = row
                    .current
                    .clone()
                    .map(|_| ())
                    .map(|_| {
                        row.options
                            .iter()
                            .find(|(_, u)| u.map(|s| s.to_owned()) == row.current)
                            .map(|(l, _)| *l)
                            .unwrap_or("自定义…")
                    })
                    .unwrap_or_else(|| {
                        row.options
                            .first()
                            .map(|(l, _)| *l)
                            .unwrap_or("官方")
                    });
                if row.current.is_none() {
                    label = row.options.first().map(|(l, _)| *l).unwrap_or("官方");
                }
                let mut pick: Option<Option<&'static str>> = None;
                egui::ComboBox::from_id_salt(("cfg-mirror", i))
                    .width(230.0)
                    .selected_text(RichText::new(label).size(12.0))
                    .show_ui(ui, |ui| {
                        for (l, u) in &row.options {
                            let active = match (u, row.current.as_deref()) {
                                (None, None) => true,
                                (Some(a), Some(b)) => a == &b,
                                _ => false,
                            };
                            if ui.selectable_label(active, RichText::new(*l).size(12.0)).clicked() {
                                pick = Some(*u);
                            }
                        }
                        if ui
                            .selectable_label(false, RichText::new("自定义…").size(12.0))
                            .clicked()
                        {
                            custom = Some(i);
                        }
                    });
                if let Some(u) = pick {
                    apply = Some((i, u));
                }
                let shown = match (&row.err, &row.current) {
                    (Some(e), _) => e.clone(),
                    (None, Some(u)) => format!("{u}  ·  {}", row.path.display()),
                    (None, None) => format!("未设置（用官方默认）  ·  {}", row.path.display()),
                };
                let color = if row.err.is_some() {
                    Color32::from_rgb(0xD9, 0x30, 0x25)
                } else {
                    Color32::from_rgb(0x66, 0x66, 0x66)
                };
                ui.add(
                    egui::Label::new(
                        RichText::new(shown)
                            .size(11.0)
                            .monospace()
                            .color(color),
                    )
                    .truncate(),
                );
                if theme::flat_button(ui, pal, "打开").clicked() {
                    reveal = Some(row.path.clone());
                }
                ui.add(
                    egui::Label::new(
                        RichText::new(row.note)
                            .size(10.0)
                            .color(Color32::from_rgb(0xAA, 0xAA, 0xAA)),
                    )
                    .truncate(),
                );
            });
            ui.add_space(6.0);
        }

        ui.add_space(6.0);
        if !self.mirror_status.1.is_empty() {
            status_line(ui, self.mirror_status.0, &self.mirror_status.1);
        }
        let _ = h;

        if let Some((i, u)) = apply {
            self.apply_mirror(i, u);
        }
        if let Some(i) = custom {
            let cur = self
                .mirrors
                .get(i)
                .and_then(|r| r.current.clone())
                .unwrap_or_default();
            self.dlg = Some(Dlg::MirrorCustom { index: i, url: cur });
        }
        if let Some(path) = reveal {
            let dir = if path.is_dir() {
                path
            } else {
                path.parent().map(|p| p.to_path_buf()).unwrap_or(path)
            };
            let _ = std::process::Command::new("explorer").arg(dir).spawn();
        }
    }

    fn ssh_keys_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        let mut act: Option<&'static str> = None;
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if theme::primary_button(ui, pal, "生成密钥", 70.0).clicked() {
                act = Some("gen");
            }
            if theme::flat_button(ui, pal, "打开目录").clicked() {
                act = Some("dir");
            }
            if theme::flat_button(ui, pal, "刷新").clicked() {
                act = Some("refresh");
            }
            if theme::flat_button(ui, pal, "复制").clicked() {
                act = Some("copy");
            }
        });
        ui.add_space(8.0);

        let body = self
            .ssh_pub
            .as_ref()
            .map(|(_, t)| t.clone())
            .unwrap_or_default();
        let mut view = body.clone();
        let w = ui.available_width();
        egui::Frame::none()
            .fill(Color32::from_rgb(0xFA, 0xFA, 0xFA))
            .stroke(egui::Stroke::new(1.0, pal.flat_border))
            .rounding(egui::Rounding::same(4.0))
            .inner_margin(egui::Margin::same(8.0))
            .show(ui, |ui| {
                ui.set_width((w - 18.0).max(200.0));
                egui::ScrollArea::vertical()
                    .id_salt("cfg-sshpub")
                    .auto_shrink([false, false])
                    .max_height((h - 96.0).max(80.0))
                    .show(ui, |ui| {
                        ui.add(
                            egui::TextEdit::multiline(&mut view)
                                .font(egui::TextStyle::Monospace)
                                .desired_width(f32::INFINITY)
                                .frame(false)
                                .interactive(false),
                        );
                    });
            });
        ui.add_space(4.0);

        match act {
            Some("gen") => {
                if self.ssh_pub.is_some() {
                    self.ssh_status = (
                        Some(true),
                        format!(
                            "已存在公钥：{}",
                            self.ssh_pub.as_ref().map(|(p, _)| p.display().to_string()).unwrap_or_default()
                        ),
                    );
                } else {
                    let host = std::env::var("COMPUTERNAME").unwrap_or_else(|_| "localhost".to_owned());
                    let user = std::env::var("USERNAME").unwrap_or_else(|_| "user".to_owned());
                    let mut path = ssh_dir();
                    let _ = std::fs::create_dir_all(&path);
                    path.push("id_ed25519");
                    let (ok, out) = run_status(
                        "ssh-keygen",
                        &[
                            "-t",
                            "ed25519",
                            "-N",
                            "",
                            "-C",
                            &format!("{user}@{host}"),
                            "-f",
                            &path.display().to_string(),
                        ],
                    );
                    if ok {
                        self.ssh_pub = find_ssh_pubkey();
                        self.ssh_status = (
                            Some(true),
                            format!(
                                "已生成密钥：{}",
                                self.ssh_pub
                                    .as_ref()
                                    .map(|(p, _)| p.display().to_string())
                                    .unwrap_or_default()
                            ),
                        );
                    } else {
                        self.ssh_status = (Some(false), format!("生成失败：{out}"));
                    }
                }
            }
            Some("dir") => {
                let _ = std::process::Command::new("explorer").arg(ssh_dir()).spawn();
                self.ssh_status = (
                    Some(true),
                    format!("已打开目录：{}", ssh_dir().display()),
                );
            }
            Some("refresh") => {
                self.ssh_pub = find_ssh_pubkey();
                self.ssh_status = (None, String::new());
            }
            Some("copy") => {
                if body.is_empty() {
                    self.ssh_status = (Some(false), "没有可复制的公钥".to_owned());
                } else {
                    ui.ctx().copy_text(body);
                    self.ssh_status = (Some(true), "已复制到剪贴板".to_owned());
                }
            }
            _ => {}
        }

        if !self.ssh_status.1.is_empty() {
            status_line(ui, self.ssh_status.0, &self.ssh_status.1);
        } else if let Some((p, _)) = &self.ssh_pub {
            status_line(ui, Some(true), &format!("公钥文件：{}", p.display()));
        } else {
            status_line(
                ui,
                Some(false),
                "未找到公钥，点击「生成密钥」创建",
            );
        }
    }

    fn ssh_hosts_ui(&mut self, ui: &mut Ui, pal: &theme::Pal, h: f32) {
        let mut act: Option<&'static str> = None;
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if theme::primary_button(ui, pal, "添加主机", 76.0).clicked() {
                act = Some("new");
            }
            if theme::primary_button(ui, pal, "保存", 60.0).clicked() {
                act = Some("save");
            }
            if theme::flat_button(ui, pal, "删除").clicked() {
                act = Some("del");
            }
            if theme::flat_button(ui, pal, "复制 ssh 命令").clicked() {
                act = Some("copy");
            }
            if theme::flat_button(ui, pal, "打开目录").clicked() {
                act = Some("dir");
            }
            if theme::flat_button(ui, pal, "刷新").clicked() {
                act = Some("refresh");
            }
        });
        ui.add_space(4.0);
        ui.label(
            RichText::new(ssh_config().display().to_string())
                .size(11.0)
                .monospace()
                .color(Color32::from_rgb(0x99, 0x99, 0x99)),
        );
        ui.add_space(4.0);

        let items: Vec<String> = self
            .ssh_hosts
            .iter()
            .map(|b| {
                let s = ssh_summary(b);
                if s.is_empty() {
                    b.host.join(" ")
                } else {
                    format!("{}\n{}", b.host.join(" "), s)
                }
            })
            .map(|s| s.replace('\n', "  "))
            .collect();

        ui.horizontal_top(|ui| {
            let mut sel = self.ssh_sel;
            let (click, _) = list_box(
                ui,
                pal,
                "cfg-sshhost",
                210.0,
                (h - 108.0).max(120.0),
                "还没有 Host 条目",
                &items,
                &mut sel,
            );
            if click.is_some() && sel != self.ssh_sel {
                self.ssh_sel = sel;
                if let Some(i) = sel {
                    self.load_host_form(i);
                }
            }
            ui.add_space(8.0);
            ui.vertical(|ui| {
                ui.set_width(ui.available_width());
                let labels = [
                    "别名:",
                    "主机地址:",
                    "用户名:",
                    "端口:",
                    "密钥文件:",
                    "跳转主机:",
                ];
                let hints = [
                    "prod，可空格写多个别名",
                    "10.0.0.8 或 example.com",
                    "deploy",
                    "22",
                    "~/.ssh/id_ed25519",
                    "prod",
                ];
                egui::Grid::new("cfg-ssh-form")
                    .num_columns(3)
                    .spacing([8.0, 8.0])
                    .show(ui, |ui| {
                        for i in 0..6 {
                            ui.label(RichText::new(labels[i]).size(12.0).color(Color32::from_rgb(0x33, 0x33, 0x33)));
                            theme::field(
                                ui,
                                pal,
                                &mut self.ssh_fields[i],
                                420.0,
                                hints[i],
                            );
                            if i == 4 {
                                if theme::flat_button(ui, pal, "浏览…").clicked() {
                                    if let Some(p) = rfd::FileDialog::new()
                                        .set_directory(ssh_dir())
                                        .pick_file()
                                    {
                                        self.ssh_fields[4] = p.display().to_string();
                                    }
                                }
                            } else {
                                ui.label("");
                            }
                            ui.end_row();
                        }
                        ui.label(RichText::new("其他选项:").size(12.0).color(Color32::from_rgb(0x33, 0x33, 0x33)));
                        ui.vertical(|ui| {
                            let w: f32 = 432.0;
                            egui::Frame::none()
                                .stroke(egui::Stroke::new(1.0, pal.flat_border))
                                .rounding(egui::Rounding::same(4.0))
                                .inner_margin(egui::Margin::same(6.0))
                                .show(ui, |ui| {
                                    ui.add_sized(
                                        egui::vec2((w - 16.0).max(120.0), 60.0),
                                        egui::TextEdit::multiline(&mut self.ssh_extras)
                                            .font(egui::TextStyle::Monospace)
                                            .desired_width(f32::INFINITY)
                                            .hint_text("每行一条，如 ForwardAgent yes"),
                                    );
                                });
                        });
                        ui.label("");
                        ui.end_row();
                    });
            });
        });

        ui.add_space(4.0);
        match act {
            Some("new") => {
                self.ssh_sel = None;
                self.new_host_form();
                self.host_status = (Some(false), "填写别名和地址后点「保存」。".to_owned());
            }
            Some("save") => self.save_host(),
            Some("del") => self.delete_host(),
            Some("copy") => {
                let cmd = self
                    .ssh_sel
                    .and_then(|i| self.ssh_hosts.get(i))
                    .and_then(|b| b.host.first())
                    .map(|h| format!("ssh {h}"))
                    .unwrap_or_default();
                if cmd.is_empty() {
                    self.host_status = (Some(false), "请先选中一个 Host。".to_owned());
                } else {
                    ui.ctx().copy_text(cmd.clone());
                    self.host_status = (Some(true), format!("已复制：{cmd}"));
                }
            }
            Some("dir") => {
                let _ = std::process::Command::new("explorer").arg(ssh_dir()).spawn();
            }
            Some("refresh") => {
                self.reload_ssh_hosts();
                self.host_status = (
                    None,
                    format!("共 {} 个 Host 条目。", self.ssh_hosts.len()),
                );
            }
            _ => {}
        }

        if !self.host_status.1.is_empty() {
            status_line(ui, self.host_status.0, &self.host_status.1);
        } else if self.ssh_hosts.is_empty() {
            status_line(
                ui,
                None,
                &format!("还没有 {}，点「添加主机」创建。", ssh_config().display()),
            );
        } else {
            status_line(ui, None, &format!("共 {} 个 Host 条目。", self.ssh_hosts.len()));
        }
    }

    fn visibility_ui(&mut self, ui: &mut Ui, _pal: &theme::Pal, _h: f32) {
        let mut pending: Option<(usize, bool)> = None;
        for (i, row) in VIS_ROWS.iter().enumerate() {
            let state = vis_read(row);
            let mut checked = state == Some(row.on);
            let label = if state.is_none() {
                format!("{}（未设置，用系统默认）", row.label)
            } else {
                row.label.to_owned()
            };
            if ui
                .checkbox(&mut checked, RichText::new(label).size(12.5))
                .changed()
            {
                pending = Some((i, checked));
            }
            let stored = match state {
                None => "未设置（用系统默认）",
                Some(v) if v == row.on => "已显示",
                Some(_) => "已隐藏",
            };
            ui.label(
                RichText::new(format!("{stored} · {}", row.note))
                    .size(11.0)
                    .color(Color32::from_rgb(0xAA, 0xAA, 0xAA)),
            );
            ui.add_space(8.0);
        }
        ui.add_space(10.0);
        if let Some((i, on)) = pending {
            let (ok, msg) = vis_write(&VIS_ROWS[i], on);
            self.vis_msg = (
                Some(ok),
                format!(
                    "{}：{}（{msg}）",
                    VIS_ROWS[i].label,
                    if on { "显示" } else { "隐藏" }
                ),
            );
        }
        status_line(ui, self.vis_msg.0, &self.vis_msg.1);
    }

    // ------------------------------------------------------------ 弹窗绘制

    fn dialog_ui(&mut self, ctx: &egui::Context) {
        let pal = theme::Pal::of(ctx.style().visuals.dark_mode);
        let mut close: Option<bool> = None;
        let Some(dlg) = &mut self.dlg else {
            return;
        };
        match dlg {
            Dlg::Env {
                title,
                name,
                value,
                edit,
            } => {
                let mut open = true;
                egui::Window::new(*title)
                    .collapsible(false)
                    .resizable(false)
                    .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
                    .open(&mut open)
                    .show(ctx, |ui| {
                        ui.set_width(320.0);
                        if !*edit {
                            ui.label(RichText::new("变量名 (如 MY_TOOL):").size(12.0));
                            theme::field(ui, &pal, name, 300.0, "MY_TOOL");
                            ui.add_space(6.0);
                        }
                        ui.label(RichText::new(format!("{name} 的值:")).size(12.0));
                        theme::field(ui, &pal, value, 300.0, "值");
                        ui.add_space(10.0);
                        ui.horizontal(|ui| {
                            if theme::primary_button(ui, &pal, "确定", 68.0).clicked() {
                                close = Some(true);
                            }
                            if theme::flat_button(ui, &pal, "取消").clicked() {
                                close = Some(false);
                            }
                        });
                    });
                if !open {
                    close = Some(false);
                }
                if close == Some(true) {
                    let (n, v) = (name.clone(), value.clone());
                    self.dlg = None;
                    self.save_env(&n, &v);
                } else if close == Some(false) {
                    self.dlg = None;
                }
            }
            Dlg::EnvDel { name } => {
                let mut open = true;
                let n = name.clone();
                egui::Window::new("删除确认")
                    .collapsible(false)
                    .resizable(false)
                    .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
                    .open(&mut open)
                    .show(ctx, |ui| {
                        ui.set_width(320.0);
                        ui.label(
                            RichText::new(format!(
                                "从用户环境变量中删除 {n}？\n已打开的程序不会立即感知，需要重启。"
                            ))
                            .size(12.0),
                        );
                        ui.add_space(10.0);
                        ui.horizontal(|ui| {
                            if theme::primary_button(ui, &pal, "删除", 68.0).clicked() {
                                close = Some(true);
                            }
                            if theme::flat_button(ui, &pal, "取消").clicked() {
                                close = Some(false);
                            }
                        });
                    });
                if !open {
                    close = Some(false);
                }
                if close == Some(true) {
                    self.dlg = None;
                    self.delete_env(&n);
                } else if close == Some(false) {
                    self.dlg = None;
                }
            }
            Dlg::GitIdentity { name, email } => {
                let mut open = true;
                egui::Window::new("设置 Git 身份")
                    .collapsible(false)
                    .resizable(false)
                    .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
                    .open(&mut open)
                    .show(ctx, |ui| {
                        ui.set_width(340.0);
                        ui.label(RichText::new("用户名 (user.name)").size(12.0));
                        theme::field(ui, &pal, name, 320.0, "如 Zhang San");
                        ui.add_space(6.0);
                        ui.label(RichText::new("邮箱 (user.email)").size(12.0));
                        theme::field(ui, &pal, email, 320.0, "如 zhangsan@example.com");
                        ui.add_space(10.0);
                        ui.horizontal(|ui| {
                            if theme::primary_button(ui, &pal, "确定", 68.0).clicked() {
                                close = Some(true);
                            }
                            if theme::flat_button(ui, &pal, "取消").clicked() {
                                close = Some(false);
                            }
                        });
                    });
                if !open {
                    close = Some(false);
                }
                if close == Some(true) {
                    let (n, e) = (name.clone(), email.clone());
                    self.dlg = None;
                    self.set_identity(&n, &e);
                } else if close == Some(false) {
                    self.dlg = None;
                }
            }
            Dlg::GitKey { key, value, edit } => {
                let mut open = true;
                let title = if *edit { "修改配置项" } else { "添加配置项" };
                egui::Window::new(title)
                    .collapsible(false)
                    .resizable(false)
                    .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
                    .open(&mut open)
                    .show(ctx, |ui| {
                        ui.set_width(320.0);
                        ui.label(RichText::new("配置项 (如 user.name):").size(12.0));
                        ui.add_enabled_ui(!*edit, |ui| {
                            theme::field(ui, &pal, key, 300.0, "user.name");
                        });
                        ui.add_space(6.0);
                        ui.label(RichText::new("值:").size(12.0));
                        theme::field(ui, &pal, value, 300.0, "值");
                        ui.add_space(10.0);
                        ui.horizontal(|ui| {
                            if theme::primary_button(ui, &pal, "确定", 68.0).clicked() {
                                close = Some(true);
                            }
                            if theme::flat_button(ui, &pal, "取消").clicked() {
                                close = Some(false);
                            }
                        });
                    });
                if !open {
                    close = Some(false);
                }
                if close == Some(true) {
                    let (k, v) = (key.clone(), value.clone());
                    self.dlg = None;
                    self.set_git_key(&k, &v);
                } else if close == Some(false) {
                    self.dlg = None;
                }
            }
            Dlg::MirrorCustom { index, url } => {
                let mut open = true;
                let idx = *index;
                let name = self
                    .mirrors
                    .get(idx)
                    .map(|r| r.name.to_owned())
                    .unwrap_or_default();
                egui::Window::new("自定义镜像地址")
                    .collapsible(false)
                    .resizable(false)
                    .anchor(egui::Align2::CENTER_CENTER, [0.0, 0.0])
                    .open(&mut open)
                    .show(ctx, |ui| {
                        ui.set_width(340.0);
                        ui.label(
                            RichText::new(format!("{name} 的镜像 URL（留空＝去掉覆盖）:"))
                                .size(12.0),
                        );
                        theme::field(ui, &pal, url, 320.0, "https://...");
                        ui.add_space(10.0);
                        ui.horizontal(|ui| {
                            if theme::primary_button(ui, &pal, "确定", 68.0).clicked() {
                                close = Some(true);
                            }
                            if theme::flat_button(ui, &pal, "取消").clicked() {
                                close = Some(false);
                            }
                        });
                    });
                if !open {
                    close = Some(false);
                }
                if close == Some(true) {
                    let u = url.trim().to_owned();
                    self.dlg = None;
                    // 自定义地址不在预设表里，直接写值
                    let res = {
                        let row = self.mirrors.get(idx);
                        match row.map(|r| r.name) {
                            Some("npm / yarn") => {
                                let p = npmrc();
                                backup(&p);
                                ini_set(&p, None, "registry", if u.is_empty() { None } else { Some(&u) });
                                Ok(())
                            }
                            Some("pip") => {
                                let p = pip_conf();
                                backup(&p);
                                ini_set(&p, Some("global"), "index-url", if u.is_empty() { None } else { Some(&u) });
                                Ok(())
                            }
                            Some("Go modules") => {
                                let p = go_env();
                                backup(&p);
                                ini_set(&p, None, "GOPROXY", if u.is_empty() { None } else { Some(&u) });
                                Ok(())
                            }
                            Some("Maven central") => maven_set(if u.is_empty() { None } else { Some(&u) }),
                            _ => docker_set(if u.is_empty() { None } else { Some(&u) }),
                        }
                    };
                    self.mirrors = mirror_rows();
                    self.mirror_status = match res {
                        Ok(()) => (
                            Some(true),
                            if u.is_empty() {
                                "已清除镜像覆盖，恢复官方默认".to_owned()
                            } else {
                                format!("已切换 → {u}")
                            },
                        ),
                        Err(e) => (Some(false), e),
                    };
                } else if close == Some(false) {
                    self.dlg = None;
                }
            }
        }
        let _ = widgets::hint;
    }
}