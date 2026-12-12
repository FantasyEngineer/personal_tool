//! 托盘图标 + 全局热键。
//!
//! 托盘用 tray-icon（Windows 上自建 message-only 窗口，和 winit 的消息循环共用线程）。
//! 全局热键不注册系统热键，后台线程轮询 GetAsyncKeyState，Ctrl+Alt+S 触发截图。

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum TrayEvent {
    Open,
    Shot,
    Quit,
}

#[cfg(windows)]
pub struct Tray {
    _icon: tray_icon::TrayIcon,
    open_id: tray_icon::menu::MenuId,
    shot_id: tray_icon::menu::MenuId,
    quit_id: tray_icon::menu::MenuId,
}

#[cfg(windows)]
pub fn init() -> Option<Tray> {
    use tray_icon::menu::{Menu, MenuItem};
    use tray_icon::{Icon, TrayIconBuilder};

    let menu = Menu::new();
    let open = MenuItem::new("打开主界面", true, None);
    let shot = MenuItem::new("截图（Ctrl+Alt+S）", true, None);
    let quit = MenuItem::new("退出", true, None);
    menu.append(&open).ok()?;
    menu.append(&shot).ok()?;
    menu.append(&tray_icon::menu::PredefinedMenuItem::separator()).ok()?;
    menu.append(&quit).ok()?;

    let icon = Icon::from_rgba(app_icon_rgba(), 32, 32).ok()?;
    let tray = TrayIconBuilder::new()
        .with_menu(Box::new(menu))
        .with_tooltip("系统工具箱")
        .with_icon(icon)
        .build()
        .ok()?;

    Some(Tray {
        _icon: tray,
        open_id: open.id().clone(),
        shot_id: shot.id().clone(),
        quit_id: quit.id().clone(),
    })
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

#[cfg(windows)]
pub fn poll(tray: &Tray) -> Option<TrayEvent> {
    use tray_icon::menu::MenuEvent;
    use tray_icon::TrayIconEvent;

    if let Ok(ev) = MenuEvent::receiver().try_recv() {
        if ev.id == tray.open_id {
            return Some(TrayEvent::Open);
        }
        if ev.id == tray.shot_id {
            return Some(TrayEvent::Shot);
        }
        if ev.id == tray.quit_id {
            return Some(TrayEvent::Quit);
        }
    }
    if let Ok(ev) = TrayIconEvent::receiver().try_recv() {
        if matches!(ev, TrayIconEvent::Click { button: tray_icon::MouseButton::Left, button_state: tray_icon::MouseButtonState::Up, .. })
        {
            return Some(TrayEvent::Open);
        }
    }
    None
}

#[cfg(not(windows))]
pub struct Tray;

#[cfg(not(windows))]
pub fn init() -> Option<Tray> {
    None
}

#[cfg(not(windows))]
pub fn poll(_tray: &Tray) -> Option<TrayEvent> {
    None
}

/// Ctrl+Alt+S：截屏（与原版默认快捷键一致）
pub fn hotkey_down() -> bool {
    crate::platform::key_down(0x11) && crate::platform::key_down(0x12) && crate::platform::key_down(0x53)
}