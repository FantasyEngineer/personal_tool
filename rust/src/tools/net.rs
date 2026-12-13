use crate::ui::widgets;
use egui::{RichText, Ui};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream, ToSocketAddrs};
use std::sync::mpsc::{channel, Receiver, Sender};
use std::time::{Duration, Instant};

#[derive(Clone, Copy, PartialEq, Eq, Default)]
enum Action {
    #[default]
    Ping,
    Trace,
    Dns,
    Port,
    Speed,
}

impl Action {
    fn label(self) -> &'static str {
        match self {
            Action::Ping => "Ping",
            Action::Trace => "路由追踪",
            Action::Dns => "DNS 查询",
            Action::Port => "端口扫描",
            Action::Speed => "测速",
        }
    }

    fn idx(self) -> usize {
        match self {
            Action::Ping => 0,
            Action::Trace => 1,
            Action::Dns => 2,
            Action::Port => 3,
            Action::Speed => 4,
        }
    }

    fn from_idx(i: usize) -> Self {
        match i {
            1 => Action::Trace,
            2 => Action::Dns,
            3 => Action::Port,
            4 => Action::Speed,
            _ => Action::Ping,
        }
    }
}

pub struct NetTool {
    action: Action,
    target: String,
    port_range: String,
    out: Vec<String>,
    running: bool,
    rx: Option<Receiver<(bool, String)>>,
    speed_status: String,
}

impl Default for NetTool {
    fn default() -> Self {
        Self {
            action: Action::Ping,
            target: String::new(),
            port_range: "1-1024".to_owned(),
            out: vec![String::new(); 5],
            running: false,
            rx: None,
            speed_status: "点击开始测速".to_owned(),
        }
    }
}

impl NetTool {
    fn start(&mut self, ctx: &egui::Context, action: Action) {
        if self.running {
            return;
        }
        let target = self.target.trim().to_owned();
        let range = self.port_range.trim().to_owned();

        if action != Action::Speed && target.is_empty() {
            self.out[action.idx()] = "先填目标地址，如 www.baidu.com 或 192.168.1.1".to_owned();
            return;
        }
        if target.contains(' ') || target.contains('&') || target.contains('|') {
            self.out[action.idx()] = "目标地址里不能有空格或 shell 符号".to_owned();
            return;
        }

        let ports = match action {
            Action::Port => match parse_range(&range) {
                Some(p) => p,
                None => {
                    self.out[action.idx()] = "端口范围格式错误，如: 1-1024".to_owned();
                    return;
                }
            },
            _ => (0, 0),
        };

        self.out[action.idx()] = match action {
            Action::Port => format!("正在扫描 {target} 的端口 {}-{}…\n", ports.0, ports.1),
            Action::Speed => "正在连接测速节点…".to_owned(),
            _ => format!("正在执行 {} {} …\n", action.label(), target),
        };
        if action == Action::Speed {
            self.speed_status = "正在连接测速节点…".to_owned();
        }
        self.running = true;

        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx = ctx.clone();
        std::thread::spawn(move || {
            let text = run(action, &target, ports, &tx);
            let _ = tx.send((true, text));
            ctx.request_repaint();
        });
    }

    fn poll(&mut self, ctx: &egui::Context) {
        let Some(rx) = self.rx.as_ref() else { return };
        loop {
            match rx.try_recv() {
                Ok((done, text)) => {
                    if done {
                        let kind = self.action;
                        self.rx = None;
                        self.running = false;
                        self.out[kind.idx()] = text.clone();
                        if kind == Action::Speed {
                            self.speed_status = if text.starts_with("错误") {
                                "测速失败".to_owned()
                            } else {
                                "测速完成".to_owned()
                            };
                        }
                        ctx.request_repaint();
                        break;
                    } else if self.action == Action::Speed {
                        self.speed_status = text;
                    }
                }
                Err(std::sync::mpsc::TryRecvError::Empty) => {
                    ctx.request_repaint_after(Duration::from_millis(150));
                    break;
                }
                Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                    self.rx = None;
                    self.running = false;
                    break;
                }
            }
        }
    }

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);

        match self.action {
            Action::Speed => self.speed_ui(ui, ctx, &pal),
            Action::Port => self.port_ui(ui, ctx, &pal),
            _ => self.common_ui(ui, ctx, &pal),
        }

        let mut idx = self.action.idx();
        crate::ui::theme::bottom_tabs(
            ui,
            &pal,
            &["Ping", "路由追踪", "DNS", "端口扫描", "测速"],
            &mut idx,
        );
        self.action = Action::from_idx(idx);
    }

    fn common_ui(&mut self, ui: &mut Ui, ctx: &egui::Context, pal: &crate::ui::theme::Pal) {
        let action = self.action;
        ui.horizontal(|ui| {
            ui.label(RichText::new("目标").size(12.0).color(pal.ink));
            crate::ui::theme::field(
                ui,
                pal,
                &mut self.target,
                280.0,
                "www.baidu.com / 192.168.1.1",
            );
            ui.add_enabled_ui(!self.running, |ui| {
                if crate::ui::theme::primary_button(ui, pal, "开始", 70.0).clicked() {
                    self.start(ctx, action);
                }
            });
            if crate::ui::theme::flat_button(ui, pal, "清空").clicked() {
                self.out[action.idx()].clear();
            }
            if self.running {
                ui.spinner();
                ui.label(RichText::new("执行中…").size(12.0).color(pal.muted));
            }
        });
        ui.add_space(8.0);
        self.output_area(ui, action.idx());
    }

    fn port_ui(&mut self, ui: &mut Ui, ctx: &egui::Context, pal: &crate::ui::theme::Pal) {
        let action = self.action;
        ui.horizontal(|ui| {
            ui.label(RichText::new("目标:").size(12.0).color(pal.ink));
            crate::ui::theme::field(ui, pal, &mut self.target, 240.0, "如: 192.168.1.1");
            ui.label(RichText::new("端口范围:").size(12.0).color(pal.ink));
            crate::ui::theme::field(ui, pal, &mut self.port_range, 100.0, "如: 1-1024");
            ui.add_enabled_ui(!self.running, |ui| {
                if crate::ui::theme::primary_button(ui, pal, "扫描", 60.0).clicked() {
                    self.start(ctx, action);
                }
            });
            if self.running {
                ui.spinner();
            }
        });
        ui.add_space(8.0);
        self.output_area(ui, action.idx());
    }

    fn speed_ui(&mut self, ui: &mut Ui, ctx: &egui::Context, pal: &crate::ui::theme::Pal) {
        let action = self.action;
        ui.add_space(10.0);
        ui.vertical_centered(|ui| {
            ui.label(RichText::new("网络测速").size(16.0).color(pal.ink));
            ui.add_space(16.0);
            ui.label(RichText::new(&self.speed_status).size(12.0).color(pal.muted));
            ui.add_space(8.0);
            let result = self.out[action.idx()].clone();
            if !result.is_empty() && !result.starts_with("错误") {
                for line in result.lines() {
                    ui.label(RichText::new(line).size(14.0).color(pal.accent));
                }
            } else if result.starts_with("错误") {
                ui.label(
                    RichText::new(result)
                        .size(12.0)
                        .color(egui::Color32::from_rgb(0xC5, 0x22, 0x1F)),
                );
            }
            ui.add_space(18.0);
            let text = if self.running { "正在测速…" } else { "开始测速" };
            ui.add_enabled_ui(!self.running, |ui| {
                if crate::ui::theme::primary_button(ui, pal, text, 120.0).clicked() {
                    self.start(ctx, action);
                }
            });
        });
    }

    fn output_area(&mut self, ui: &mut Ui, kind: usize) {
        if self.out[kind].is_empty() {
            widgets::hint(ui, "输出会显示在这里");
            return;
        }
        let mut view = self.out[kind].clone();
        egui::ScrollArea::vertical()
            .id_salt("net-out")
            .max_height(400.0)
            .auto_shrink([false, false])
            .show(ui, |ui| {
                ui.add(
                    egui::TextEdit::multiline(&mut view)
                        .font(egui::TextStyle::Monospace)
                        .desired_rows(18)
                        .desired_width(f32::INFINITY)
                        .interactive(false),
                );
            });
    }
}

fn parse_range(s: &str) -> Option<(u16, u16)> {
    let (a, b) = s.split_once('-')?;
    let start: u16 = a.trim().parse().ok()?;
    let end: u16 = b.trim().parse().ok()?;
    if start == 0 || end < start {
        return None;
    }
    Some((start, end))
}

fn run(action: Action, target: &str, ports: (u16, u16), tx: &Sender<(bool, String)>) -> String {
    match action {
        Action::Port => scan_ports(target, ports.0, ports.1),
        Action::Speed => speed_test(tx),
        _ => run_command(action, target),
    }
}

fn scan_ports(target: &str, start: u16, end: u16) -> String {
    let ip = match (target, 0u16).to_socket_addrs() {
        Ok(mut it) => match it.next() {
            Some(a) => a.ip(),
            None => return format!("目标: {target}\n解析不到 IP"),
        },
        Err(e) => return format!("目标: {target}\n解析失败: {e}"),
    };
    let list: Vec<u16> = (start..=end).collect();
    let workers = 48usize;
    let chunk = list.len().div_ceil(workers).max(1);
    let mut open: Vec<u16> = std::thread::scope(|s| {
        let mut handles = Vec::new();
        for part in list.chunks(chunk) {
            handles.push(s.spawn(move || {
                let mut found = Vec::new();
                for p in part {
                    let addr = SocketAddr::new(ip, *p);
                    if TcpStream::connect_timeout(&addr, Duration::from_millis(400)).is_ok() {
                        found.push(*p);
                    }
                }
                found
            }));
        }
        let mut all = Vec::new();
        for h in handles {
            if let Ok(v) = h.join() {
                all.extend(v);
            }
        }
        all
    });
    open.sort_unstable();
    if open.is_empty() {
        format!("目标: {target}\n未发现开放端口")
    } else {
        let mut out = format!("目标: {target}\n开放端口:\n");
        for p in open {
            out.push_str(&format!("  {p}\n"));
        }
        out
    }
}

fn speed_test(tx: &Sender<(bool, String)>) -> String {
    const SAMPLE: usize = 8 * 1024 * 1024;
    let urls = [
        "http://speed.cloudflare.com/__down?bytes=8388608",
        "http://speedtest.tele2.net/10MB.zip",
        "http://ipv4.download.thinkbroadband.com/10MB.zip",
    ];
    let mut last_err = String::new();
    for url in urls {
        match http_download(url, SAMPLE, tx) {
            Ok(text) => return text,
            Err(e) => last_err = e,
        }
    }
    format!("错误: {last_err}")
}

fn http_download(url: &str, sample: usize, tx: &Sender<(bool, String)>) -> Result<String, String> {
    let rest = url
        .strip_prefix("http://")
        .ok_or_else(|| "只支持 http 地址".to_owned())?;
    let (host, path) = match rest.split_once('/') {
        Some((h, p)) => (h, format!("/{p}")),
        None => (rest, "/".to_owned()),
    };
    let addr = (host, 80u16)
        .to_socket_addrs()
        .map_err(|e| format!("解析 {host} 失败: {e}"))?
        .next()
        .ok_or_else(|| format!("解析 {host} 失败"))?;
    let mut stream = TcpStream::connect_timeout(&addr, Duration::from_secs(10))
        .map_err(|e| format!("连接 {host} 失败: {e}"))?;
    let _ = stream.set_read_timeout(Some(Duration::from_secs(10)));
    let req = format!(
        "GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n"
    );
    stream
        .write_all(req.as_bytes())
        .map_err(|e| format!("发送请求失败: {e}"))?;

    let start = Instant::now();
    let mut buf = vec![0u8; 65536];
    let mut total = 0usize;
    let mut header_done = false;
    let mut last_report = Instant::now();
    loop {
        if total >= sample || start.elapsed() >= Duration::from_secs(20) {
            break;
        }
        let n = match stream.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => n,
            Err(e) => {
                if total == 0 {
                    return Err(format!("读取失败: {e}"));
                }
                break;
            }
        };
        if !header_done {
            match find_head_end(&buf[..n]) {
                Some(pos) => {
                    header_done = true;
                    total += n.saturating_sub(pos);
                }
                None => continue,
            }
        } else {
            total += n;
        }
        if last_report.elapsed() >= Duration::from_millis(500) {
            let mbps = mbps(total, start.elapsed().as_secs_f64());
            let _ = tx.send((
                false,
                format!("{mbps} Mbps（已下载 {:.1} MB）", total as f64 / 1048576.0),
            ));
            last_report = Instant::now();
        }
    }
    let secs = start.elapsed().as_secs_f64();
    if total == 0 || secs <= 0.0 {
        return Err("未收到数据".to_owned());
    }
    Ok(format!(
        "下载速度: {} Mbps\n({:.1} MB / {:.1} 秒)",
        mbps(total, secs),
        total as f64 / 1048576.0,
        secs
    ))
}

fn find_head_end(buf: &[u8]) -> Option<usize> {
    buf.windows(4)
        .position(|w| w == b"\r\n\r\n")
        .map(|p| p + 4)
}

fn mbps(bytes: usize, secs: f64) -> String {
    if secs <= 0.0 {
        "0.0".to_owned()
    } else {
        format!("{:.1}", (bytes as f64 / 1048576.0 * 8.0) / secs)
    }
}

fn run_command(action: Action, target: &str) -> String {
    let mut command = match (action, cfg!(windows)) {
        (Action::Ping, true) => {
            let mut c = std::process::Command::new("ping");
            c.args(["-n", "4", target]);
            c
        }
        (Action::Ping, false) => {
            let mut c = std::process::Command::new("ping");
            c.args(["-c", "4", target]);
            c
        }
        (Action::Trace, true) => {
            let mut c = std::process::Command::new("tracert");
            c.args(["-h", "15", "-w", "800", target]);
            c
        }
        (Action::Trace, false) => {
            let mut c = std::process::Command::new("traceroute");
            c.args(["-m", "15", target]);
            c
        }
        _ => {
            let mut c = std::process::Command::new("nslookup");
            c.arg(target);
            c
        }
    };

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000);
    }

    match command.output() {
        Ok(out) => {
            let mut text = String::new();
            if !out.stdout.is_empty() {
                text.push_str(&decode(&out.stdout));
            }
            if !out.stderr.is_empty() {
                text.push_str("\n[stderr]\n");
                text.push_str(&decode(&out.stderr));
            }
            if text.trim().is_empty() {
                text = format!("命令没有输出（退出码 {:?}）", out.status.code());
            }
            text
        }
        Err(e) => format!("执行失败：{e}"),
    }
}

fn decode(bytes: &[u8]) -> String {
    if cfg!(windows) {
        let (text, _, _) = encoding_rs::GBK.decode(bytes);
        text.into_owned()
    } else {
        String::from_utf8_lossy(bytes).into_owned()
    }
}