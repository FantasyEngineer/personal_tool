use crate::ui::widgets;
use egui::Ui;
use std::process::Command;
use std::sync::mpsc::{channel, Receiver};
use std::time::Duration;

pub struct AdbTool {
    adb: String,
    wireless: String,
    shell: String,
    output: String,
    running: bool,
    rx: Option<Receiver<String>>,
}

impl Default for AdbTool {
    fn default() -> Self {
        Self {
            adb: "adb".to_owned(),
            wireless: "192.168.1.20:5555".to_owned(),
            shell: "dumpsys battery".to_owned(),
            output: "点上面的按钮开始；没装 adb 或没开 USB 调试会直接报错\n".to_owned(),
            running: false,
            rx: None,
        }
    }
}

impl AdbTool {
    fn start(&mut self, ctx: &egui::Context, args: Vec<String>, label: String) {
        if self.running {
            return;
        }
        let exe = self.adb.trim().to_owned();
        if exe.is_empty() {
            self.output = "adb 可执行文件路径不能为空".to_owned();
            return;
        }
        self.output = format!("正在执行：{label} …\n");
        self.running = true;

        let (tx, rx) = channel();
        self.rx = Some(rx);
        let ctx = ctx.clone();
        std::thread::spawn(move || {
            let text = run(&exe, &args);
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
            Err(std::sync::mpsc::TryRecvError::Disconnected) => self.running = false,
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let ctx = ui.ctx().clone();
        self.poll(&ctx);

        widgets::hint(ui, "调用本机 adb，常见调试动作一键跑；路径不对就先填 adb.exe 的绝对路径");
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.label("adb：");
            ui.add(
                egui::TextEdit::singleline(&mut self.adb)
                    .desired_width(300.0)
                    .hint_text("adb 或 C:\\platform-tools\\adb.exe"),
            );
        });
        ui.add_space(4.0);

        ui.horizontal_wrapped(|ui| {
            if ui.button("设备列表").clicked() {
                self.start(&ctx, vec!["devices".into(), "-l".into()], "adb devices -l".into());
            }
            if ui.button("版本").clicked() {
                self.start(&ctx, vec!["version".into()], "adb version".into());
            }
            if ui.button("第三方应用").clicked() {
                self.start(
                    &ctx,
                    vec!["shell".into(), "pm".into(), "list".into(), "packages".into(), "-3".into()],
                    "adb shell pm list packages -3".into(),
                );
            }
            if ui.button("电池信息").clicked() {
                self.start(
                    &ctx,
                    vec!["shell".into(), "dumpsys".into(), "battery".into()],
                    "adb shell dumpsys battery".into(),
                );
            }
            if ui.button("当前 Activity").clicked() {
                self.start(
                    &ctx,
                    vec![
                        "shell".into(),
                        "dumpsys".into(),
                        "activity".into(),
                        "activities".into(),
                    ],
                    "adb shell dumpsys activity activities".into(),
                );
            }
            if ui.button("分辨率/密度").clicked() {
                self.start(
                    &ctx,
                    vec!["shell".into(), "wm".into(), "size".into()],
                    "adb shell wm size".into(),
                );
            }
        });

        ui.add_space(8.0);
        widgets::section(ui, "自定义 shell 命令");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.shell)
                    .desired_width(380.0)
                    .hint_text("如 pm clear com.example.app"),
            );
            if ui.button("执行").clicked() {
                let cmd = self.shell.trim().to_owned();
                if cmd.is_empty() {
                    self.output = "命令为空".to_owned();
                } else {
                    // 交给 adb shell 单条执行，避免自己再拆参数
                    let args = vec!["shell".to_string(), cmd.clone()];
                    self.start(&ctx, args, format!("adb shell {cmd}"));
                }
            }
        });

        ui.add_space(8.0);
        widgets::section(ui, "无线调试");
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.wireless)
                    .desired_width(220.0)
                    .hint_text("ip:端口"),
            );
            if ui.button("连接").clicked() {
                let addr = self.wireless.trim().to_owned();
                if addr.is_empty() {
                    self.output = "先填 ip:端口".to_owned();
                } else {
                    self.start(&ctx, vec!["connect".into(), addr.clone()], format!("adb connect {addr}"));
                }
            }
            if ui.button("断开").clicked() {
                let addr = self.wireless.trim().to_owned();
                self.start(&ctx, vec!["disconnect".into(), addr.clone()], format!("adb disconnect {addr}"));
            }
            if ui.button("切到 tcpip 5555").clicked() {
                self.start(
                    &ctx,
                    vec!["tcpip".into(), "5555".into()],
                    "adb tcpip 5555".into(),
                );
            }
        });

        ui.add_space(8.0);
        if self.running {
            ui.horizontal(|ui| {
                ui.spinner();
                widgets::hint(ui, "执行中…");
            });
        }
        widgets::output(ui, &self.output, 14);
    }
}

fn run(exe: &str, args: &[String]) -> String {
    let out = Command::new(exe).args(args).output();
    match out {
        Ok(o) => {
            let mut s = String::new();
            s.push_str(&String::from_utf8_lossy(&o.stdout));
            let err = String::from_utf8_lossy(&o.stderr);
            if !err.trim().is_empty() {
                s.push_str("\n--- stderr ---\n");
                s.push_str(&err);
            }
            if s.trim().is_empty() {
                s = format!("（无输出，退出码 {}）", o.status.code().unwrap_or(-1));
            }
            s
        }
        Err(e) => format!("启动 adb 失败：{e}\n请确认已安装 platform-tools，或把 adb 路径填成绝对路径。"),
    }
}