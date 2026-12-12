use crate::ui::widgets;
use egui::{RichText, Ui};

#[derive(Clone)]
struct Proc {
    name: String,
    pid: u32,
    mem: String,
}

#[derive(Clone)]
struct Port {
    proto: String,
    local: String,
    pid: u32,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Tab {
    Processes,
    Ports,
}

#[derive(Default)]
pub struct ProcessTool {
    tab: Option<Tab>,
    procs: Vec<Proc>,
    ports: Vec<Port>,
    filter: String,
    status: String,
    confirm: Option<(u32, String)>,
    loaded: bool,
}

impl ProcessTool {
    fn tab(&self) -> Tab {
        self.tab.unwrap_or(Tab::Processes)
    }

    fn refresh(&mut self) {
        self.status.clear();
        self.procs.clear();
        self.ports.clear();

        if let Ok(out) = command("tasklist").args(["/FO", "CSV", "/NH"]).output() {
            let text = String::from_utf8_lossy(&out.stdout).to_string();
            for line in text.lines() {
                let fields = split_csv(line);
                if fields.len() < 5 {
                    continue;
                }
                if let Ok(pid) = fields[1].parse::<u32>() {
                    self.procs.push(Proc {
                        name: fields[0].clone(),
                        pid,
                        mem: fields[4].clone(),
                    });
                }
            }
        } else if let Ok(out) = command("ps").args(["-Ao", "pid,rss,comm"]).output() {
            let text = String::from_utf8_lossy(&out.stdout).to_string();
            for line in text.lines().skip(1) {
                let mut parts = line.split_whitespace();
                let (Some(pid), Some(rss)) = (parts.next(), parts.next()) else {
                    continue;
                };
                let name = parts.collect::<Vec<_>>().join(" ");
                if let Ok(pid) = pid.parse::<u32>() {
                    let kb = rss.parse::<u64>().unwrap_or(0);
                    self.procs.push(Proc {
                        name,
                        pid,
                        mem: format!("{:.1} MB", kb as f64 / 1024.0),
                    });
                }
            }
        }

        self.procs.sort_by(|a, b| a.name.to_lowercase().cmp(&b.name.to_lowercase()));
        self.status = format!("进程 {} 个", self.procs.len());
    }

    fn refresh_ports(&mut self) {
        self.ports.clear();
        if cfg!(windows) {
            if let Ok(out) = command("netstat").args(["-ano", "-p", "TCP"]).output() {
                let text = String::from_utf8_lossy(&out.stdout).to_string();
                for line in text.lines() {
                    let parts: Vec<&str> = line.split_whitespace().collect();
                    if parts.len() >= 5 && parts[0] == "TCP" && parts[3] == "LISTENING" {
                        if let Ok(pid) = parts[4].parse::<u32>() {
                            self.ports.push(Port {
                                proto: "TCP".to_owned(),
                                local: parts[1].to_owned(),
                                pid,
                            });
                        }
                    }
                }
            }
        } else if let Ok(out) = command("lsof")
            .args(["-nP", "-iTCP", "-sTCP:LISTEN"])
            .output()
        {
            let text = String::from_utf8_lossy(&out.stdout).to_string();
            for line in text.lines().skip(1) {
                let parts: Vec<&str> = line.split_whitespace().collect();
                if parts.len() >= 9 {
                    if let Ok(pid) = parts[1].parse::<u32>() {
                        self.ports.push(Port {
                            proto: "TCP".to_owned(),
                            local: parts[8].to_owned(),
                            pid,
                        });
                    }
                }
            }
        }

        self.ports.sort_by(|a, b| a.local.cmp(&b.local));
        self.status = format!("监听端口 {} 个", self.ports.len());
    }

    fn kill(&mut self, pid: u32) {
        let result = if cfg!(windows) {
            command("taskkill").args(["/PID", &pid.to_string(), "/F"]).output()
        } else {
            command("kill").args(["-9", &pid.to_string()]).output()
        };
        self.status = match result {
            Ok(out) if out.status.success() => format!("已结束进程 {pid}"),
            Ok(out) => format!(
                "结束失败：{}",
                String::from_utf8_lossy(&out.stderr).trim().to_string()
            ),
            Err(e) => format!("结束失败：{e}"),
        };
        self.refresh();
    }

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        if !self.loaded {
            self.loaded = true;
            self.refresh();
            self.refresh_ports();
        }

        let mut tab = self.tab();
        ui.horizontal(|ui| {
            ui.selectable_value(&mut tab, Tab::Processes, "进程");
            ui.selectable_value(&mut tab, Tab::Ports, "端口占用");
            self.tab = Some(tab);

            if ui.button("刷新").clicked() {
                match tab {
                    Tab::Processes => self.refresh(),
                    Tab::Ports => {
                        self.refresh();
                        self.refresh_ports();
                    }
                }
            }
            ui.add(
                egui::TextEdit::singleline(&mut self.filter)
                    .hint_text("过滤：进程名 / PID / 端口")
                    .desired_width(220.0),
            );
            if !self.status.is_empty() {
                widgets::hint(ui, &self.status);
            }
        });
        ui.separator();

        let filter = self.filter.trim().to_lowercase();

        // 先把要显示的行算好，避免在界面闭包里同时借用和修改 self
        let procs: Vec<Proc> = self
            .procs
            .iter()
            .filter(|p| {
                filter.is_empty()
                    || p.name.to_lowercase().contains(&filter)
                    || p.pid.to_string().contains(&filter)
            })
            .cloned()
            .collect();

        let mut ports: Vec<(String, String, u32, String)> = Vec::new();
        for port in &self.ports {
            if !filter.is_empty()
                && !port.local.to_lowercase().contains(&filter)
                && !port.pid.to_string().contains(&filter)
            {
                continue;
            }
            let name = self
                .procs
                .iter()
                .find(|p| p.pid == port.pid)
                .map(|p| p.name.clone())
                .unwrap_or_else(|| "—".to_owned());
            ports.push((port.proto.clone(), port.local.clone(), port.pid, name));
        }

        let mut kill_request: Option<(u32, String)> = None;

        egui::ScrollArea::vertical()
            .auto_shrink([false, false])
            .max_height(430.0)
            .show(ui, |ui| match tab {
                Tab::Processes => {
                    egui::Grid::new("proc-grid")
                        .num_columns(4)
                        .striped(true)
                        .spacing([14.0, 4.0])
                        .show(ui, |ui| {
                            ui.label(RichText::new("进程").size(12.0).strong());
                            ui.label(RichText::new("PID").size(12.0).strong());
                            ui.label(RichText::new("内存").size(12.0).strong());
                            ui.label(RichText::new("操作").size(12.0).strong());
                            ui.end_row();

                            for proc in &procs {
                                ui.label(RichText::new(&proc.name).size(13.0));
                                ui.label(RichText::new(proc.pid.to_string()).monospace().size(13.0));
                                ui.label(RichText::new(&proc.mem).size(12.0));
                                if ui.small_button("结束").clicked() {
                                    kill_request = Some((proc.pid, proc.name.clone()));
                                }
                                ui.end_row();
                            }
                        });
                }
                Tab::Ports => {
                    egui::Grid::new("port-grid")
                        .num_columns(4)
                        .striped(true)
                        .spacing([14.0, 4.0])
                        .show(ui, |ui| {
                            ui.label(RichText::new("协议").size(12.0).strong());
                            ui.label(RichText::new("本地地址").size(12.0).strong());
                            ui.label(RichText::new("PID").size(12.0).strong());
                            ui.label(RichText::new("进程").size(12.0).strong());
                            ui.end_row();

                            for (proto, local, pid, name) in &ports {
                                ui.label(RichText::new(proto).size(12.0));
                                ui.label(RichText::new(local).monospace().size(13.0));
                                ui.label(RichText::new(pid.to_string()).monospace().size(13.0));
                                ui.label(RichText::new(name).size(12.0));
                                ui.end_row();
                            }
                        });
                }
            });

        if let Some(request) = kill_request {
            self.confirm = Some(request);
        }

        if let Some((pid, name)) = self.confirm.clone() {
            let mut open = true;
            egui::Window::new("结束进程")
                .collapsible(false)
                .resizable(false)
                .open(&mut open)
                .show(ctx, |ui| {
                    ui.label(format!("确定要结束 {name}（PID {pid}）吗？"));
                    widgets::hint(ui, "强制结束，未保存的数据会丢");
                    ui.horizontal(|ui| {
                        if ui.button("确认结束").clicked() {
                            self.kill(pid);
                            self.confirm = None;
                        }
                        if ui.button("取消").clicked() {
                            self.confirm = None;
                        }
                    });
                });
            if !open {
                self.confirm = None;
            }
        }
    }
}

#[cfg(windows)]
fn command(program: &str) -> std::process::Command {
    use std::os::windows::process::CommandExt;
    let mut cmd = std::process::Command::new(program);
    cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    cmd
}

#[cfg(not(windows))]
fn command(program: &str) -> std::process::Command {
    std::process::Command::new(program)
}

fn split_csv(line: &str) -> Vec<String> {
    let mut fields = Vec::new();
    let mut current = String::new();
    let mut quoted = false;
    for ch in line.chars() {
        match ch {
            '"' => quoted = !quoted,
            ',' if !quoted => fields.push(std::mem::take(&mut current)),
            _ => current.push(ch),
        }
    }
    fields.push(current);
    fields
}