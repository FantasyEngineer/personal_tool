#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod app;
mod catalog;
mod config;
mod fonts;
mod ipc;
mod platform;
mod tools;
mod tray;
mod ui;

fn main() -> eframe::Result<()> {
    // 隐藏的自检入口：toolbox-rs.exe --selftest
    // 抓一张全屏存到 %TEMP%，顺手跑一遍剪贴板和 OCR，把结果写进 tb-selftest.txt。
    if std::env::args().any(|a| a == "--selftest") {
        selftest();
        return Ok(());
    }

    // 命令行退出：toolbox-rs.exe --quit（给快捷方式 / 脚本用）
    if std::env::args().any(|a| a == "--quit") {
        ipc::send("quit");
        return Ok(());
    }

    // 单实例：已经有一个在跑，就把主窗口叫出来，然后自己悄悄退出，不新增托盘图标
    if !ipc::claim() {
        ipc::send("show");
        return Ok(());
    }

    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([1000.0, 720.0])
            .with_min_inner_size([780.0, 560.0])
            .with_position([120.0, 90.0])
            .with_title("系统工具箱"),
        ..Default::default()
    };

    eframe::run_native(
        "系统工具箱",
        options,
        Box::new(|cc| Ok(Box::new(app::App::new(cc)))),
    )
}

fn selftest() {
    use std::io::Write;

    let tmp = std::env::temp_dir();
    let mut report = String::new();

    let shot = platform::capture_full();
    match &shot {
        Ok(s) => {
            report.push_str(&format!("capture_full: OK {} x {}\n", s.w, s.h));
            let p = tmp.join("tb-shot.png");
            match platform::save_png(s, &p) {
                Ok(()) => report.push_str(&format!("save_png: OK -> {}\n", p.display())),
                Err(e) => report.push_str(&format!("save_png: FAIL {e}\n")),
            }
            let cropped = s.crop(0, 0, 400.min(s.w as i32), 200.min(s.h as i32));
            report.push_str(&format!("crop: OK {} x {}\n", cropped.w, cropped.h));
        }
        Err(e) => report.push_str(&format!("capture_full: FAIL {e}\n")),
    }

    if let Ok(s) = &shot {
        match platform::copy_shot(s) {
            Ok(()) => report.push_str("copy_shot: OK\n"),
            Err(e) => report.push_str(&format!("copy_shot: FAIL {e}\n")),
        }
        match platform::encode_png(s) {
            Ok(png) => {
                report.push_str(&format!("encode_png: OK {} bytes\n", png.len()));
                let started = std::time::Instant::now();
                match platform::ocr_png(&png, "zh-Hans") {
                    Ok(text) => {
                        report.push_str(&format!(
                            "ocr: OK {} chars in {:?}\n--- ocr text ---\n{}\n",
                            text.chars().count(),
                            started.elapsed(),
                            text
                        ));
                        let _ = std::fs::write(tmp.join("tb-ocr.txt"), &text);
                    }
                    Err(e) => report.push_str(&format!("ocr: FAIL {e}\n")),
                }
            }
            Err(e) => report.push_str(&format!("encode_png: FAIL {e}\n")),
        }
    }

    // 窗口识别：取面积最大的那个窗口，抓下来存图 + OCR
    let wins = platform::list_windows();
    report.push_str(&format!("list_windows: {} 个\n", wins.len()));
    if let Some(w) = wins.first() {
        report.push_str(&format!("window[0]: {:?} {:?}\n", w.title, w.rect));
        match platform::capture_window(w.hwnd) {
            Ok(s) => {
                report.push_str(&format!("capture_window: OK {} x {}\n", s.w, s.h));
                let _ = platform::save_png(&s, &tmp.join("tb-win.png"));
                if let Ok(png) = platform::encode_png(&s) {
                    let t0 = std::time::Instant::now();
                    match platform::ocr_png(&png, "zh-Hans") {
                        Ok(text) => report.push_str(&format!(
                            "window ocr: OK {} chars in {:?}\n",
                            text.chars().count(),
                            t0.elapsed()
                        )),
                        Err(e) => report.push_str(&format!("window ocr: FAIL {e}\n")),
                    }
                }
            }
            Err(e) => report.push_str(&format!("capture_window: FAIL {e}\n")),
        }
    }

    let path = tmp.join("tb-selftest.txt");
    if let Ok(mut f) = std::fs::File::create(&path) {
        let _ = f.write_all(report.as_bytes());
    }
    print!("{report}");
}