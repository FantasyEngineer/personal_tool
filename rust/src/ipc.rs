//! 单实例 + 进程间命令。
//!
//! 用本地回环端口当锁：第一个实例占住端口并监听，后面再启动的实例把命令
//! （show / quit）发过去，然后自己退出。这样托盘里不会堆出一排同名图标。

use std::io::{BufRead, BufReader, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::mpsc::{channel, Receiver};
use std::sync::{Mutex, OnceLock};

/// 只绑回环地址，不对外网开放
const PORT: u16 = 50413;

fn tx() -> &'static OnceLock<std::sync::mpsc::Sender<String>> {
    static S: OnceLock<std::sync::mpsc::Sender<String>> = OnceLock::new();
    &S
}

fn rx() -> &'static OnceLock<Mutex<Receiver<String>>> {
    static R: OnceLock<Mutex<Receiver<String>>> = OnceLock::new();
    &R
}

fn wake() -> &'static Mutex<Option<egui::Context>> {
    static W: OnceLock<Mutex<Option<egui::Context>>> = OnceLock::new();
    W.get_or_init(|| Mutex::new(None))
}

pub fn set_ctx(ctx: &egui::Context) {
    if let Ok(mut w) = wake().lock() {
        *w = Some(ctx.clone());
    }
}

/// 抢主实例位置：拿到端口就是主实例，返回 true；端口被占说明已经有一个在跑。
pub fn claim() -> bool {
    let listener = match TcpListener::bind(("127.0.0.1", PORT)) {
        Ok(l) => l,
        Err(_) => return false,
    };

    let (sender, receiver) = channel::<String>();
    let _ = tx().set(sender);
    let _ = rx().set(Mutex::new(receiver));

    std::thread::spawn(move || {
        for conn in listener.incoming().flatten() {
            let mut line = String::new();
            let mut reader = BufReader::new(&conn);
            if reader.read_line(&mut line).is_ok() {
                let cmd = line.trim().to_owned();
                if cmd.is_empty() {
                    continue;
                }
                if let Some(s) = tx().get() {
                    let _ = s.send(cmd);
                }
                // 立刻叫醒一帧去处理，别等下一次鼠标事件
                if let Some(ctx) = wake().lock().ok().and_then(|g| g.clone()) {
                    ctx.request_repaint();
                }
            }
        }
    });

    true
}

/// 给已经运行的实例发一条命令（show / quit）
pub fn send(cmd: &str) {
    if let Ok(mut s) = TcpStream::connect(("127.0.0.1", PORT)) {
        let _ = s.write_all(format!("{cmd}\n").as_bytes());
        let _ = s.flush();
    }
}

/// 取一条待处理命令（每帧调一次）
pub fn poll() -> Option<String> {
    let cell = rx().get()?;
    let guard = cell.lock().ok()?;
    guard.try_recv().ok()
}