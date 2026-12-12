use crate::ui::widgets;
use egui::Ui;
use std::sync::mpsc::{channel, Receiver};
use std::time::Duration;

#[derive(Clone, Copy)]
enum Action {
    Ping,
    Trace,
    Dns,
}

impl Action {
    fn label(self) -> &'static str {
        match self {
            Action::Ping => "Ping",
            Action::Trace => "路由追踪",
            Action::Dns => "DNS 查询",
        }
    }
}

#[derive(Default)]
pub struct NetTool {
    target: String,
    output: String,
    running: bool,
    rx: Option<Receiver<String>>,
}

impl NetTool {
    fn start(&mut self, ctx: &egui::Context, action: Action) {
        let target = self.target.trim().to_owned();
        if target.is_empty() {
            self.output = "先填目标地址，如 www.baidu.com 或 192.168.1.1".to_owned();
            return;
        }
        if target.contains(' ') || target.contains('&') || target.contains('|') {
            self.output = "目标地址里不能有空格或 shell 符号".to_owned();
            return;
        }

        self.output = format!("正在执行 {} {} …\n", action.label(), target);
        self.running = true;

        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx = ctx.clone();

        std::thread::spawn(move || {
            let text = run(action, &target);
            let _ = tx.send(text);
            ctx.request_repaint();
        });
    }

    fn poll(&mut self, ctx: &egui::Context) {
        let Some(rx) = self.rx.take() else { return };
        match rx.try_recv() {
            Ok(text) => {
                self.output = text;
                self.running = false;
            }
            Err(std::sync::mpsc::TryRecvError::Empty) => {
                self.rx = Some(rx);
                ctx.request_repaint_after(Duration::from_millis(150));
            }
            Err(std::sync::mpsc::TryRecvError::Disconnected) => {
                self.running = false;
            }
        }
    }

    pub fn ui(&mut self, ui: &mut Ui, ctx: &egui::Context) {
        self.poll(ctx);

        widgets::hint(
            ui,
            "调用系统自带的 ping / tracert / nslookup，输出直接显示（Windows 的 GBK 输出已转成 UTF-8）",
        );
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.target)
                    .desired_width(280.0)
                    .hint_text("www.baidu.com / 192.168.1.1"),
            );
            ui.add_enabled_ui(!self.running, |ui| {
                if ui.button("Ping").clicked() {
                    self.start(ctx, Action::Ping);
                }
                if ui.button("路由追踪").clicked() {
                    self.start(ctx, Action::Trace);
                }
                if ui.button("DNS 查询").clicked() {
                    self.start(ctx, Action::Dns);
                }
            });
            if self.running {
                ui.spinner();
                widgets::hint(ui, "执行中…");
            }
            if ui.button("清空").clicked() {
                self.output.clear();
            }
        });

        ui.add_space(8.0);
        if !self.output.is_empty() {
            let mut view = self.output.clone();
            egui::ScrollArea::vertical()
                .id_salt("net-out")
                .max_height(420.0)
                .show(ui, |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut view)
                            .font(egui::TextStyle::Monospace)
                            .desired_rows(18)
                            .desired_width(f32::INFINITY)
                            .interactive(false),
                    );
                });
        } else {
            widgets::hint(ui, "输出会显示在这里");
        }
    }
}

fn run(action: Action, target: &str) -> String {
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
        (Action::Dns, _) => {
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
