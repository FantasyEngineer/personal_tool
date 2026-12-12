use crate::ui::widgets;
use egui::{RichText, Ui};
use std::sync::mpsc::{channel, Receiver};
use std::time::Duration;

#[derive(Clone, Copy, Default)]
enum Action {
    #[default]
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
    action: Action,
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
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);

        let mut action = self.action;
        ui.horizontal(|ui| {
            ui.label(RichText::new("目标").size(12.0).color(pal.ink));
            crate::ui::theme::field(
                ui,
                &pal,
                &mut self.target,
                280.0,
                "www.baidu.com / 192.168.1.1",
            );
            ui.add_enabled_ui(!self.running, |ui| {
                if crate::ui::theme::primary_button(ui, &pal, "开始", 70.0).clicked() {
                    self.start(ctx, action);
                }
            });
            if crate::ui::theme::flat_button(ui, &pal, "清空").clicked() {
                self.output.clear();
            }
            if self.running {
                ui.spinner();
                ui.label(RichText::new("执行中…").size(12.0).color(pal.muted));
            }
        });

        ui.add_space(8.0);
        if !self.output.is_empty() {
            let mut view = self.output.clone();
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
        } else {
            widgets::hint(ui, "输出会显示在这里");
        }

        // 底部子工具标签：Ping / 路由追踪 / DNS（原版在 South 方向）
        let mut idx = match self.action {
            Action::Ping => 0,
            Action::Trace => 1,
            Action::Dns => 2,
        };
        crate::ui::theme::bottom_tabs(ui, &pal, &["Ping", "路由追踪", "DNS"], &mut idx);
        self.action = match idx {
            1 => Action::Trace,
            2 => Action::Dns,
            _ => Action::Ping,
        };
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
