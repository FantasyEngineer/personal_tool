//! 托盘图标 + 全局热键。
//!
//! 托盘用 tray-icon（Windows 上自建隐藏窗口，和 winit 的消息循环共用线程）。
//! 菜单事件用 `MenuEvent::set_event_handler` 回调接收——不依赖 egui 帧循环，
//! 这样主窗口收进托盘、界面上没有帧的时候，点菜单也能立刻响应。
//!
//! 全局热键不注册系统热键，后台线程轮询 GetAsyncKeyState，Ctrl+Alt+S 触发截图。

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum TrayEvent {
    Open,
    Shot,
    /// 框完直接复制到剪贴板
    ShotCopy,
    /// 滚动长截图
    LongShot,
    /// 贴剪贴板里的图片
    PasteImage,
    /// 隐藏 / 显示全部贴图
    TogglePins,
    Quit,
}

fn pending() -> &'static Mutex<Vec<TrayEvent>> {
    static Q: OnceLock<Mutex<Vec<TrayEvent>>> = OnceLock::new();
    Q.get_or_init(|| Mutex::new(Vec::new()))
}

fn wake() -> &'static Mutex<Option<egui::Context>> {
    static W: OnceLock<Mutex<Option<egui::Context>>> = OnceLock::new();
    W.get_or_init(|| Mutex::new(None))
}

pub fn push(ev: TrayEvent) {
    if std::env::var("TOOLBOX_LOG").is_ok() {
        use std::io::Write;
        if let Ok(mut f) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(std::env::temp_dir().join("tb-tray.log"))
        {
            let _ = writeln!(f, "push {:?}", ev);
        }
    }
    if let Ok(mut q) = pending().lock() {
        if q.len() < 16 {
            q.push(ev);
        }
    }
    // 窗口可能收在托盘里、完全没有帧在跑，先把窗口叫回来，帧循环才会重新转起来
    match ev {
        TrayEvent::Open
        | TrayEvent::Shot
        | TrayEvent::ShotCopy
        | TrayEvent::LongShot
        | TrayEvent::Quit => crate::platform::show_own_window(),
        TrayEvent::PasteImage | TrayEvent::TogglePins => {}
    }
    // 再主动叫醒一帧去消费事件
    if let Some(ctx) = wake().lock().ok().and_then(|g| g.clone()) {
        ctx.request_repaint();
    }
}

#[cfg(windows)]
pub struct Tray {
    _icon: tray_icon::TrayIcon,
}

#[cfg(windows)]
pub fn init(ctx: &egui::Context) -> Option<Tray> {
    use tray_icon::menu::{Menu, MenuEvent, MenuItem, PredefinedMenuItem};
    use tray_icon::{Icon, TrayIconBuilder};

    if let Ok(mut w) = wake().lock() {
        *w = Some(ctx.clone());
    }

    let menu = Menu::new();
    let open = MenuItem::with_id("open", "显示主窗口", true, None);
    let shot = MenuItem::with_id("shot", "截图（Ctrl+Alt+S）", true, None);
    let quit = MenuItem::with_id("quit", "退出", true, None);
    menu.append(&open).ok()?;
    menu.append(&shot).ok()?;
    menu.append(&PredefinedMenuItem::separator()).ok()?;
    menu.append(&quit).ok()?;

    // 回调驱动：任何菜单点击都先把事件放进队列再叫醒界面
    MenuEvent::set_event_handler(Some(|ev: MenuEvent| {
        match ev.id.0.as_str() {
            "open" => push(TrayEvent::Open),
            "shot" => push(TrayEvent::Shot),
            "quit" => push(TrayEvent::Quit),
            _ => {}
        }
    }));

    let icon = Icon::from_rgba(app_icon_rgba(), 32, 32).ok()?;
    let tray = TrayIconBuilder::new()
        .with_menu(Box::new(menu))
        // 左键不弹菜单：原版是左键单击直接显示主窗口，右键才出菜单
        .with_menu_on_left_click(false)
        .with_tooltip("系统工具箱")
        .with_icon(icon)
        .build()
        .ok()?;

    // 左键单击图标 = 显示主窗口
    {
        use tray_icon::{MouseButton, MouseButtonState, TrayIconEvent};
        TrayIconEvent::set_event_handler(Some(move |ev: TrayIconEvent| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = ev
            {
                push(TrayEvent::Open);
            }
        }));
    }

    Some(Tray { _icon: tray })
}

/// 32×32 图标：深蓝底 + 白色「T」，程序内生成，不依赖外部资源文件
#[cfg(windows)]
fn app_icon_rgba() -> Vec<u8> {
    let n = 32usize;
    let mut px = vec![0u8; n * n * 4];
    for y in 0..n {
        for x in 0..n {
            let i = (y * n + x) * 4;
            // 圆角方形
            let edge = 2.5f32;
            let dx = (x as f32 + 0.5 - 16.0).abs();
            let dy = (y as f32 + 0.5 - 16.0).abs();
            let inside = dx < 16.0 - edge || dy < 16.0 - edge;
            if !inside {
                px[i + 3] = 0;
                continue;
            }
            let t = y as f32 / n as f32;
            px[i] = (26.0 + 40.0 * t) as u8; // R
            px[i + 1] = (86.0 + 70.0 * t) as u8; // G
            px[i + 2] = (170.0 + 60.0 * t) as u8; // B
            px[i + 3] = 255;
            // 白色 T：横杠 y 8..12, x 6..26；竖杠 x 14..18, y 12..25
            let bar_h = (8..12).contains(&y) && (6..26).contains(&x);
            let bar_v = (12..25).contains(&y) && (14..18).contains(&x);
            if bar_h || bar_v {
                px[i] = 245;
                px[i + 1] = 248;
                px[i + 2] = 252;
            }
        }
    }
    px
}

/// 取一个待处理事件（每帧调一次即可）
pub fn poll() -> Option<TrayEvent> {
    let mut q = pending().lock().ok()?;
    if q.is_empty() {
        None
    } else {
        Some(q.remove(0))
    }
}

#[cfg(not(windows))]
pub struct Tray;

#[cfg(not(windows))]
pub fn init(_ctx: &egui::Context) -> Option<Tray> {
    None
}

#[cfg(not(windows))]
pub fn poll() -> Option<TrayEvent> {
    None
}

fn hot_down() -> &'static AtomicBool {
    static D: AtomicBool = AtomicBool::new(false);
    &D
}

/// Ctrl+Alt+S：截屏（与原版默认快捷键一致）
pub fn hotkey_down() -> bool {
    crate::platform::key_down(0x11) && crate::platform::key_down(0x12) && crate::platform::key_down(0x53)
}

/// 扫一遍全局热键，返回这一帧新按下的那个组合（边沿触发，按住不连发）。
///
/// 组合与原版 default_shortcuts() 对齐：
/// Ctrl+Alt+S 截图 / Ctrl+Alt+Shift+S 框完直接复制 / Ctrl+Alt+L 长截图 /
/// Ctrl+Alt+V 贴剪贴板图 / Ctrl+Alt+H 隐藏或显示全部贴图。
pub fn hotkey_scan() -> Option<TrayEvent> {
    let ctrl = crate::platform::key_down(0x11);
    let alt = crate::platform::key_down(0x12);
    let shift = crate::platform::key_down(0x10);
    let hit = |vk: i32| ctrl && alt && crate::platform::key_down(vk);

    let cur = if !(ctrl && alt) {
        None
    } else if hit(0x53) {
        // S 带 Shift 是「框完直接复制」，两个组合必须分开判
        Some(if shift {
            TrayEvent::ShotCopy
        } else {
            TrayEvent::Shot
        })
    } else if hit(0x4C) {
        Some(TrayEvent::LongShot)
    } else if hit(0x56) {
        Some(TrayEvent::PasteImage)
    } else if hit(0x48) {
        Some(TrayEvent::TogglePins)
    } else {
        None
    };

    // 记住上一次的组合：只有从「没按」或「另一个组合」切过来才算一次新的按下
    let mut last = last_hot().lock().unwrap();
    let prev = *last;
    *last = cur;
    if cur.is_some() && cur != prev {
        cur
    } else {
        None
    }
}

fn last_hot() -> &'static Mutex<Option<TrayEvent>> {
    static L: OnceLock<Mutex<Option<TrayEvent>>> = OnceLock::new();
    L.get_or_init(|| Mutex::new(None))
}

/// 让编译器别把 hot_down 当成死代码（保留给以后做「按住连发」）
pub fn hot_latch(down: bool) -> bool {
    let prev = hot_down().swap(down, Ordering::Relaxed);
    down && !prev
}