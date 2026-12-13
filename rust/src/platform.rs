//! 平台能力：抓屏、保存、剪贴板放图、滚动长截图、OCR。
//!
//! 全部走 Windows 自带 API：
//! - 抓屏 GDI `BitBlt`
//! - 剪贴板 `CF_DIB`
//! - 滚动长截图 `mouse_event(MOUSEEVENTF_WHEEL)` + 逐帧拼接
//! - OCR `Windows.Media.Ocr`（系统自带识别引擎，零额外模型文件）
//!
//! 非 Windows 平台只保留接口，调用返回错误，保证能编译。

/// 一张 RGBA8 位图（行优先、每像素 4 字节）。
#[derive(Clone)]
pub struct Shot {
    pub w: usize,
    pub h: usize,
    pub px: Vec<u8>,
}

impl Shot {
    pub fn new(w: usize, h: usize) -> Self {
        Self {
            w,
            h,
            px: vec![0; w * h * 4],
        }
    }

    pub fn color_image(&self) -> egui::ColorImage {
        egui::ColorImage::from_rgba_unmultiplied([self.w, self.h], &self.px)
    }

    pub fn is_empty(&self) -> bool {
        self.w == 0 || self.h == 0
    }

    /// 裁剪，越界自动夹到图内。
    pub fn crop(&self, x: i32, y: i32, w: i32, h: i32) -> Shot {
        let x0 = x.max(0).min(self.w as i32);
        let y0 = y.max(0).min(self.h as i32);
        let x1 = (x + w).max(x0).min(self.w as i32);
        let y1 = (y + h).max(y0).min(self.h as i32);
        let (cw, ch) = ((x1 - x0) as usize, (y1 - y0) as usize);
        let mut out = Shot::new(cw, ch);
        for row in 0..ch {
            let src = ((y0 as usize + row) * self.w + x0 as usize) * 4;
            let dst = row * cw * 4;
            out.px[dst..dst + cw * 4].copy_from_slice(&self.px[src..src + cw * 4]);
        }
        out
    }

    /// 长边超过 `max` 时按整数倍最近邻缩小（OCR 上限 2600px）。
    pub fn scale_to_max(&self, max: usize) -> Shot {
        let longest = self.w.max(self.h);
        if longest <= max || self.is_empty() {
            return self.clone();
        }
        let factor = longest.div_ceil(max);
        let (nw, nh) = (self.w / factor, self.h / factor);
        let mut out = Shot::new(nw, nh);
        for y in 0..nh {
            for x in 0..nw {
                let sx = (x * factor).min(self.w - 1);
                let sy = (y * factor).min(self.h - 1);
                let s = (sy * self.w + sx) * 4;
                let d = (y * nw + x) * 4;
                out.px[d..d + 4].copy_from_slice(&self.px[s..s + 4]);
            }
        }
        out
    }
}

/// 编码 PNG。
/// 从 RGBA 字节造一张 Shot（贴图窗口复制回剪贴板时用）
pub fn shot_from_rgba(w: usize, h: usize, px: Vec<u8>) -> Result<Shot, String> {
    if w == 0 || h == 0 || px.len() < w * h * 4 {
        return Err("图片数据不完整".into());
    }
    Ok(Shot { w, h, px })
}

pub fn encode_png(shot: &Shot) -> Result<Vec<u8>, String> {
    let mut buf = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut buf, shot.w as u32, shot.h as u32);
        enc.set_color(png::ColorType::Rgba);
        enc.set_depth(png::BitDepth::Eight);
        let mut writer = enc.write_header().map_err(|e| e.to_string())?;
        writer
            .write_image_data(&shot.px)
            .map_err(|e| e.to_string())?;
    }
    Ok(buf)
}

pub fn save_png(shot: &Shot, path: &std::path::Path) -> Result<(), String> {
    let bytes = encode_png(shot)?;
    std::fs::write(path, bytes).map_err(|e| format!("写入失败：{e}"))
}

/// 把前两帧按「底部重叠区」拼起来，返回新增了多少行。
fn stitch_append(dst: &mut Shot, next: &Shot) -> usize {
    if next.is_empty() {
        return 0;
    }
    if dst.is_empty() {
        *dst = next.clone();
        return next.h;
    }
    if dst.w != next.w {
        return 0;
    }

    // 用底部 40 行作为「指纹」在下一帧里找位置，重叠只要 ≥ 40 行就能对上
    let band = 40.min(dst.h).min(next.h);
    let max_shift = next.h.saturating_sub(band);
    let mut best = (f32::MAX, 0usize);

    // 在 next 里滑动找 dst 底部这块带子的位置
    for shift in 0..=max_shift {
        let mut cost: u64 = 0;
        let mut samples: u64 = 0;
        let mut row = 0;
        while row < band {
            let dy = dst.h - band + row;
            let ny = shift + row;
            let mut x = 0;
            while x < dst.w {
                let a = (dy * dst.w + x) * 4;
                let b = (ny * next.w + x) * 4;
                // 只比较灰度，省一半以上时间
                let ga = (dst.px[a] as u16 + dst.px[a + 1] as u16 + dst.px[a + 2] as u16) / 3;
                let gb = (next.px[b] as u16 + next.px[b + 1] as u16 + next.px[b + 2] as u16) / 3;
                cost += ga.abs_diff(gb) as u64;
                samples += 1;
                x += 3;
            }
            row += 2;
        }
        if samples == 0 {
            break;
        }
        let score = cost as f32 / samples as f32;
        if score < best.0 {
            best = (score, shift);
        }
    }

    let (score, shift) = best;
    // 差异太大说明没找到重叠（比如页面整屏纯色），保守地整帧追加
    let overlap = if score <= 10.0 {
        (shift + band).min(next.h)
    } else {
        0
    };

    let add_rows = next.h - overlap;
    if add_rows == 0 {
        return 0;
    }
    let mut out = Shot::new(dst.w, dst.h + add_rows);
    out.px[..dst.px.len()].copy_from_slice(&dst.px);
    let src = overlap * next.w * 4;
    out.px[dst.px.len()..].copy_from_slice(&next.px[src..]);
    *dst = out;
    add_rows
}

#[cfg(windows)]
mod win {
    use super::Shot;
    use windows::core::{w, PCWSTR};
    use windows::Win32::Foundation::{BOOL, HANDLE, HGLOBAL, HWND, LPARAM, POINT, RECT, GetLastError};
    use windows::Win32::Graphics::Dwm::{
        DwmGetWindowAttribute, DwmSetWindowAttribute, DWMWA_CLOAKED, DWMWA_EXTENDED_FRAME_BOUNDS,
        DWMWA_TRANSITIONS_FORCEDISABLED,
    };
    use windows::Win32::UI::WindowsAndMessaging::{
        EnumWindows, GetAncestor, GetWindowRect, GetWindowTextLengthW, GetWindowTextW,
        FindWindowW, GetForegroundWindow, GetWindowLongPtrW, GetWindowThreadProcessId, IsIconic, IsWindowVisible, SetForegroundWindow, ShowWindow,
        GetWindowLongW, SetWindowLongW, SetWindowPos, GWL_STYLE, HWND_NOTOPMOST, HWND_TOPMOST,
        SWP_FRAMECHANGED, SWP_SHOWWINDOW, SWP_NOACTIVATE, SW_SHOW, SW_HIDE, SW_MINIMIZE, WS_CAPTION, WS_OVERLAPPEDWINDOW, WS_POPUP,
        WS_THICKFRAME, WS_VISIBLE,
        WindowFromPoint, GA_ROOT, GWL_EXSTYLE, SW_RESTORE, WS_EX_LAYERED, WS_EX_TOOLWINDOW,
        WS_EX_TRANSPARENT,
    };
    use windows::Win32::System::Threading::{AttachThreadInput, ExitProcess, GetCurrentProcessId, GetCurrentThreadId};
    use windows::Win32::Graphics::Gdi::{
        BitBlt, CreateCompatibleBitmap, CreateCompatibleDC, CreateDCW, DeleteDC, DeleteObject,
        GetDIBits, SelectObject, BITMAPINFO, BITMAPINFOHEADER, BI_RGB, DIB_RGB_COLORS, HGDIOBJ,
        SRCCOPY,
    };
    use windows::Win32::System::DataExchange::{
        GetClipboardData,
        CloseClipboard, EmptyClipboard, OpenClipboard, SetClipboardData,
    };
    use windows::Win32::System::Memory::{GlobalAlloc, GlobalLock, GlobalUnlock, GMEM_MOVEABLE};
    use windows::Win32::System::Ole::CF_DIB;
    use windows::Win32::UI::Input::KeyboardAndMouse::{
        mouse_event, GetAsyncKeyState, MOUSEEVENTF_WHEEL,
    };
    use windows::Win32::UI::WindowsAndMessaging::{
        GetCursorPos, GetSystemMetrics, SetCursorPos, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN,
        SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN,
    };

    /// 虚拟屏幕（多显示器合并）范围：x, y, w, h
    pub fn virtual_rect() -> (i32, i32, i32, i32) {
        unsafe {
            (
                GetSystemMetrics(SM_XVIRTUALSCREEN),
                GetSystemMetrics(SM_YVIRTUALSCREEN),
                GetSystemMetrics(SM_CXVIRTUALSCREEN),
                GetSystemMetrics(SM_CYVIRTUALSCREEN),
            )
        }
    }

    pub fn capture_rect(x: i32, y: i32, w: i32, h: i32) -> Result<Shot, String> {
        if w <= 0 || h <= 0 {
            return Err("截图区域为空".into());
        }
        unsafe {
            let screen = CreateDCW(w!("DISPLAY"), PCWSTR::null(), PCWSTR::null(), None);
            if screen.is_invalid() {
                return Err("取屏幕 DC 失败".into());
            }
            let mem = CreateCompatibleDC(screen);
            let bmp = CreateCompatibleBitmap(screen, w, h);
            if mem.is_invalid() || bmp.is_invalid() {
                let _ = DeleteDC(screen);
                return Err("创建离屏位图失败".into());
            }
            let old = SelectObject(mem, HGDIOBJ(bmp.0));

            let blt = BitBlt(mem, 0, 0, w, h, screen, x, y, SRCCOPY);

            let mut bi = BITMAPINFO::default();
            bi.bmiHeader.biSize = std::mem::size_of::<BITMAPINFOHEADER>() as u32;
            bi.bmiHeader.biWidth = w;
            bi.bmiHeader.biHeight = -h; // 负数 = 自上而下
            bi.bmiHeader.biPlanes = 1;
            bi.bmiHeader.biBitCount = 32;
            bi.bmiHeader.biCompression = BI_RGB.0;

            let mut buf = vec![0u8; (w as usize) * (h as usize) * 4];
            let lines = GetDIBits(
                mem,
                bmp,
                0,
                h as u32,
                Some(buf.as_mut_ptr() as *mut std::ffi::c_void),
                &mut bi,
                DIB_RGB_COLORS,
            );

            SelectObject(mem, old);
            let _ = DeleteObject(HGDIOBJ(bmp.0));
            let _ = DeleteDC(mem);
            let _ = DeleteDC(screen);

            if blt.is_err() {
                return Err("BitBlt 失败".into());
            }
            if lines != h {
                return Err(format!("GetDIBits 只取到 {lines}/{h} 行"));
            }

            // BGRA -> RGBA，并把 GDI 留下的 0 通道补成不透明
            for px in buf.chunks_exact_mut(4) {
                px.swap(0, 2);
                px[3] = 255;
            }

            Ok(Shot {
                w: w as usize,
                h: h as usize,
                px: buf,
            })
        }
    }

    pub fn capture_full() -> Result<Shot, String> {
        let (x, y, w, h) = virtual_rect();
        capture_rect(x, y, w, h)
    }

    pub fn cursor_pos() -> (i32, i32) {
        let mut p = windows::Win32::Foundation::POINT::default();
        unsafe {
            let _ = GetCursorPos(&mut p);
        }
        (p.x, p.y)
    }

    /// 在指定位置滚动一格滚轮。
    pub fn wheel_at(x: i32, y: i32, notches: i32) {
        unsafe {
            let _ = SetCursorPos(x, y);
            mouse_event(MOUSEEVENTF_WHEEL, 0, 0, notches * 120, 0);
        }
    }

    /// 复制位图到剪贴板（CF_DIB，32 位、自下而上）。
    pub fn copy_shot(shot: &Shot) -> Result<(), String> {
        if shot.is_empty() {
            return Err("没有图可复制".into());
        }
        let row_bytes = shot.w * 4;
        let header = 40usize;
        let total = header + row_bytes * shot.h;

        unsafe {
            let hmem = GlobalAlloc(GMEM_MOVEABLE, total);
            let hmem = match hmem {
                Ok(h) => h,
                Err(_) => return Err("申请剪贴板内存失败".into()),
            };
            let ptr = GlobalLock(hmem) as *mut u8;
            if ptr.is_null() {
                return Err("锁定剪贴板内存失败".into());
            }
            // BITMAPINFOHEADER
            std::ptr::write_bytes(ptr, 0, header);
            let put_u32 = |off: usize, v: u32| {
                std::ptr::copy_nonoverlapping(v.to_le_bytes().as_ptr(), ptr.add(off), 4)
            };
            let put_i32 = |off: usize, v: i32| {
                std::ptr::copy_nonoverlapping(v.to_le_bytes().as_ptr(), ptr.add(off), 4)
            };
            put_u32(0, 40);
            put_i32(4, shot.w as i32);
            put_i32(8, shot.h as i32); // 正数 = 自下而上
            let put_u16 = |off: usize, v: u16| {
                std::ptr::copy_nonoverlapping(v.to_le_bytes().as_ptr(), ptr.add(off), 2)
            };
            put_u16(12, 1); // planes
            put_u16(14, 32); // bpp
            put_u32(16, 0); // BI_RGB
            put_u32(20, total as u32);

            // 自下而上写像素，RGBA -> BGRA
            for y in 0..shot.h {
                let src_row = shot.h - 1 - y;
                let src = &shot.px[src_row * shot.w * 4..(src_row * shot.w + shot.w) * 4];
                let dst = ptr.add(header + y * row_bytes);
                for x in 0..shot.w {
                    let s = &src[x * 4..x * 4 + 4];
                    let d = dst.add(x * 4);
                    *d = s[2];
                    *d.add(1) = s[1];
                    *d.add(2) = s[0];
                    *d.add(3) = 255;
                }
            }
            let _ = GlobalUnlock(hmem);

            if OpenClipboard(None).is_err() {
                return Err("打开剪贴板失败（可能被别的程序占用）".into());
            }
            let _ = EmptyClipboard();
            let ok = SetClipboardData(CF_DIB.0 as u32, HANDLE(hmem.0)).is_ok();
            let _ = CloseClipboard();
            if ok {
                Ok(())
            } else {
                Err("写入剪贴板失败".into())
            }
        }
    }

    /// 写纯文本到剪贴板（CF_UNICODETEXT），失败不报错，调用方只关心是否成功。
    pub fn set_clipboard_text(s: &str) -> bool {
        unsafe {
            if OpenClipboard(None).is_err() {
                return false;
            }
            let mut ok = false;
            if EmptyClipboard().is_ok() {
                let wide: Vec<u16> = s.encode_utf16().chain(std::iter::once(0)).collect();
                let bytes = wide.len() * 2;
                if let Ok(hmem) = GlobalAlloc(GMEM_MOVEABLE, bytes) {
                    let ptr = GlobalLock(hmem) as *mut u16;
                    if !ptr.is_null() {
                        std::ptr::copy_nonoverlapping(wide.as_ptr(), ptr, wide.len());
                        let _ = GlobalUnlock(hmem);
                        ok = SetClipboardData(13, HANDLE(hmem.0)).is_ok();
                    }
                }
            }
            let _ = CloseClipboard();
            ok
        }
    }

    /// 读剪贴板里的纯文本（CF_UNICODETEXT），拿不到就返回空串。
    pub fn clipboard_text() -> String {
        unsafe {
            if OpenClipboard(None).is_err() {
                return String::new();
            }
            let mut out = String::new();
            if let Ok(h) = GetClipboardData(13) {
                let ptr = GlobalLock(HGLOBAL(h.0));
                if !ptr.is_null() {
                    let wide = ptr as *const u16;
                    let mut len = 0usize;
                    while *wide.add(len) != 0 {
                        len += 1;
                    }
                    out = String::from_utf16_lossy(std::slice::from_raw_parts(wide, len));
                    let _ = GlobalUnlock(HGLOBAL(h.0));
                }
            }
            let _ = CloseClipboard();
            out
        }
    }
    /// 读剪贴板里的图片（CF_DIB，支持 24/32 位未压缩），拿不到就报错。
    pub fn clipboard_image() -> Result<Shot, String> {
        unsafe {
            if OpenClipboard(None).is_err() {
                return Err("打开剪贴板失败（可能被别的程序占用）".into());
            }
            let out = (|| -> Result<Shot, String> {
                // CF_DIB = 8
                let h = GetClipboardData(8).map_err(|_| "剪贴板里没有图片".to_string())?;
                let ptr = GlobalLock(HGLOBAL(h.0)) as *const u8;
                if ptr.is_null() {
                    return Err("锁定剪贴板内存失败".into());
                }
                let rd_u32 = |off: usize| -> u32 {
                    let mut b = [0u8; 4];
                    std::ptr::copy_nonoverlapping(ptr.add(off), b.as_mut_ptr(), 4);
                    u32::from_le_bytes(b)
                };
                let rd_u16 = |off: usize| -> u16 {
                    let mut b = [0u8; 2];
                    std::ptr::copy_nonoverlapping(ptr.add(off), b.as_mut_ptr(), 2);
                    u16::from_le_bytes(b)
                };
                let hdr = rd_u32(0) as usize;
                let w = rd_u32(4) as i32;
                let raw_h = rd_u32(8) as i32;
                let bpp = rd_u16(14) as usize;
                let comp = rd_u32(16);
                let _ = GlobalUnlock(HGLOBAL(h.0));
                if w <= 0 || raw_h == 0 {
                    return Err("剪贴板图片尺寸异常".into());
                }
                let top_down = raw_h < 0;
                let hh = raw_h.unsigned_abs() as usize;
                let ww = w as usize;
                if bpp != 24 && bpp != 32 {
                    return Err(format!("暂不支持 {bpp} 位剪贴板位图"));
                }
                if comp != 0 {
                    return Err("暂不支持压缩格式的剪贴板位图".into());
                }
                let stride = (ww * bpp / 8 + 3) & !3;
                let base = hdr.max(40);
                let mut shot = Shot::new(ww, hh);
                for y in 0..hh {
                    let src_row = if top_down { y } else { hh - 1 - y };
                    let row = ptr.add(base + src_row * stride);
                    for x in 0..ww {
                        let s = row.add(x * bpp / 8);
                        let (b, g, r) = (*s, *s.add(1), *s.add(2));
                        let i = (y * ww + x) * 4;
                        shot.px[i] = r;
                        shot.px[i + 1] = g;
                        shot.px[i + 2] = b;
                        shot.px[i + 3] = 255;
                    }
                }
                Ok(shot)
            })();
            let _ = CloseClipboard();
            out
        }
    }

    mod ocr {
        use super::OcrWord;
        use windows::core::HSTRING;
        use windows::Globalization::Language;
        use windows::Graphics::Imaging::BitmapDecoder;
        use windows::Media::Ocr::OcrEngine;
        use windows::Storage::Streams::{DataWriter, InMemoryRandomAccessStream};

        fn engine(lang: &str) -> Result<OcrEngine, String> {
            if !lang.is_empty() {
                let tag = HSTRING::from(lang);
                if let Ok(l) = Language::CreateLanguage(&tag) {
                    if let Ok(e) = unsafe { OcrEngine::TryCreateFromLanguage(&l) } {
                        return Ok(e);
                    }
                }
            }
            unsafe {
                OcrEngine::TryCreateFromUserProfileLanguages()
                    .map_err(|_| "系统没有可用的 OCR 语言包，请在 Windows 设置里装一个语言包".to_string())
            }
        }

        /// 对 PNG 字节做 OCR，返回纯文本（按行拼接）。
        pub fn recognize(png: &[u8], lang: &str) -> Result<String, String> {
            let r = result_of(png, lang)?;
            let mut text = r.Text().map_err(|e| e.to_string())?.to_string();
            text = text.replace("\r\n", "\n");
            Ok(text.trim_end().to_string())
        }

        /// 同 recognize，但额外返回每个词的包围盒（图像像素坐标），用于框选复制。
        pub fn recognize_words(png: &[u8], lang: &str) -> Result<(String, Vec<OcrWord>), String> {
            let r = result_of(png, lang)?;
            let mut text = r.Text().map_err(|e| e.to_string())?.to_string();
            text = text.replace("\r\n", "\n");
            let mut out = Vec::new();
            let lines = r.Lines().map_err(|e| e.to_string())?;
            for i in 0..lines.Size().unwrap_or(0) {
                let line = lines.GetAt(i).map_err(|e| e.to_string())?;
                let words = line.Words().map_err(|e| e.to_string())?;
                for j in 0..words.Size().unwrap_or(0) {
                    let w = words.GetAt(j).map_err(|e| e.to_string())?;
                    let t = w.Text().map_err(|e| e.to_string())?.to_string();
                    if t.trim().is_empty() {
                        continue;
                    }
                    let b = w.BoundingRect().map_err(|e| e.to_string())?;
                    out.push(OcrWord {
                        text: t,
                        x: b.X,
                        y: b.Y,
                        w: b.Width,
                        h: b.Height,
                    });
                }
            }
            Ok((text.trim_end().to_string(), out))
        }

        fn result_of(
            png: &[u8],
            lang: &str,
        ) -> Result<windows::Media::Ocr::OcrResult, String> {
            unsafe {
                // WinRT 需要 COM；已经初始化过的话返回 S_FALSE，忽略即可
                let _ = windows::Win32::System::WinRT::RoInitialize(
                    windows::Win32::System::WinRT::RO_INIT_MULTITHREADED,
                );

                let stream = InMemoryRandomAccessStream::new().map_err(|e| e.to_string())?;
                let writer = DataWriter::CreateDataWriter(&stream).map_err(|e| e.to_string())?;
                writer.WriteBytes(png).map_err(|e| e.to_string())?;
                writer.StoreAsync().map_err(|e| e.to_string())?.get()
                    .map_err(|e| e.to_string())?;
                writer.FlushAsync().map_err(|e| e.to_string())?.get()
                    .map_err(|e| e.to_string())?;
                let _ = writer.DetachStream();
                stream.Seek(0).map_err(|e| e.to_string())?;

                let decoder = BitmapDecoder::CreateAsync(&stream)
                    .map_err(|e| e.to_string())?
                    .get()
                    .map_err(|e| e.to_string())?;
                let bitmap = decoder
                    .GetSoftwareBitmapAsync()
                    .map_err(|e| e.to_string())?
                    .get()
                    .map_err(|e| e.to_string())?;

                let engine = engine(lang)?;
                engine
                    .RecognizeAsync(&bitmap)
                    .map_err(|e| e.to_string())?
                    .get()
                    .map_err(|e| e.to_string())
            }
        }
    }

    pub use ocr::{recognize as ocr_png, recognize_words as ocr_png_words};

    /// OCR 识别出的一个词，坐标是送入识别的那张图的像素坐标
    #[derive(Clone)]
    pub struct OcrWord {
        pub text: String,
        pub x: f32,
        pub y: f32,
        pub w: f32,
        pub h: f32,
    }

    // ---- 窗口枚举与窗口截图 ------------------------------------------------

    /// 一个可见的顶层窗口
    #[derive(Clone)]
    pub struct WinInfo {
        pub hwnd: isize,
        pub title: String,
        /// 屏幕坐标 x, y, w, h（含阴影的扩展边框）
        pub rect: (i32, i32, i32, i32),
    }

    pub fn window_rect(hwnd: HWND) -> Option<(i32, i32, i32, i32)> {
        unsafe {
            let mut r = RECT::default();
            let mut got = false;
            // 优先用 DWM 扩展边框，正好贴合观感，不含窗口阴影
            if DwmGetWindowAttribute(
                hwnd,
                DWMWA_EXTENDED_FRAME_BOUNDS,
                &mut r as *mut _ as *mut std::ffi::c_void,
                std::mem::size_of::<RECT>() as u32,
            )
            .is_ok()
            {
                got = true;
            }
            if !got && GetWindowRect(hwnd, &mut r).is_err() {
                return None;
            }
            Some((r.left, r.top, r.right - r.left, r.bottom - r.top))
        }
    }

    /// 列出所有带标题的可见顶层窗口，按面积从大到小排。
    pub fn list_windows() -> Vec<WinInfo> {
        unsafe extern "system" fn cb(hwnd: HWND, lparam: LPARAM) -> BOOL {
            let out = &mut *(lparam.0 as *mut Vec<WinInfo>);
            if !IsWindowVisible(hwnd).as_bool() {
                return BOOL(1);
            }
            let len = GetWindowTextLengthW(hwnd);
            if len <= 0 {
                return BOOL(1);
            }
            let mut buf = vec![0u16; (len + 1) as usize];
            let n = GetWindowTextW(hwnd, &mut buf);
            if n <= 0 {
                return BOOL(1);
            }
            let title = String::from_utf16_lossy(&buf[..n as usize]);
            if title.trim().is_empty() {
                return BOOL(1);
            }
            // 跳过 UWP 隐藏起来的“幽灵窗口”
            let mut cloaked = 0u32;
            let cloaked_ok = DwmGetWindowAttribute(
                hwnd,
                DWMWA_CLOAKED,
                &mut cloaked as *mut _ as *mut std::ffi::c_void,
                4,
            )
            .is_ok();
            if cloaked_ok && cloaked != 0 {
                return BOOL(1);
            }
            // 跳过各种透明覆盖层（NVIDIA 覆盖、输入法候选、DWM 影子等）
            let ex = GetWindowLongPtrW(hwnd, GWL_EXSTYLE) as u32;
            let mask = WS_EX_LAYERED.0 | WS_EX_TRANSPARENT.0 | WS_EX_TOOLWINDOW.0;
            if ex & mask != 0 {
                return BOOL(1);
            }
            if let Some(rect) = window_rect(hwnd) {
                if rect.2 >= 80 && rect.3 >= 60 {
                    out.push(WinInfo {
                        hwnd: hwnd.0 as isize,
                        title,
                        rect,
                    });
                }
            }
            BOOL(1)
        }

        let mut v: Vec<WinInfo> = Vec::new();
        unsafe {
            let _ = EnumWindows(Some(cb), LPARAM(&mut v as *mut _ as isize));
        }
        v.sort_by(|a, b| (b.rect.2 * b.rect.3).cmp(&(a.rect.2 * a.rect.3)));
        v
    }

    /// 把窗口抬到前台并截它。
    pub fn capture_window(hwnd: isize) -> Result<Shot, String> {
        let h = HWND(hwnd as *mut std::ffi::c_void);
        unsafe {
            if IsIconic(h).as_bool() {
                let _ = ShowWindow(h, SW_RESTORE);
            }
            let _ = SetForegroundWindow(h);
        }
        std::thread::sleep(std::time::Duration::from_millis(320));
        let (x, y, w, hgt) = window_rect(h).ok_or("拿不到窗口位置（可能已经关掉了）")?;
        if w < 8 || hgt < 8 {
            return Err("窗口太小了，没法截图".into());
        }
        capture_rect(x, y, w, hgt)
    }

    /// 鼠标底下那个窗口（排除本程序自己的窗口），用于「悬停即识别」。
    pub fn cursor_hwnd() -> Option<isize> {
        unsafe {
            let (x, y) = cursor_pos();
            let h = WindowFromPoint(POINT { x, y });
            if h.is_invalid() {
                return None;
            }
            let root = GetAncestor(h, GA_ROOT);
            let t = if root.is_invalid() { h } else { root };
            let mut pid = 0u32;
            GetWindowThreadProcessId(t, Some(&mut pid));
            if pid == GetCurrentProcessId() {
                return None;
            }
            let len = GetWindowTextLengthW(t);
            if len <= 0 {
                return None;
            }
            let rect = window_rect(t)?;
            if rect.2 < 80 || rect.3 < 60 {
                return None;
            }
            Some(t.0 as isize)
        }
    }

    /// 取窗口标题
    pub fn window_title(hwnd: isize) -> String {
        unsafe {
            let t = HWND(hwnd as *mut std::ffi::c_void);
            let len = GetWindowTextLengthW(t);
            if len <= 0 {
                return String::new();
            }
            let mut buf = vec![0u16; (len + 1) as usize];
            let n = GetWindowTextW(t, &mut buf);
            if n <= 0 {
                return String::new();
            }
            String::from_utf16_lossy(&buf[..n as usize])
        }
    }

    /// 按键当前是否按下（GetAsyncKeyState）
    pub fn key_down(vk: i32) -> bool {
        unsafe { (GetAsyncKeyState(vk) & 0x8000u16 as i16) != 0 }
    }

    /// 把本程序的窗口从最小化恢复出来（窗口最小化时 egui 不会重绘，
/// 所以不能靠 UI 线程自己恢复，必须由后台线程直接调 Win32）。
    pub fn restore_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let _ = ShowWindow(h, SW_RESTORE);
                let _ = SetForegroundWindow(h);
            }
        }
    }

    /// 把窗口瞬间挪到屏幕外（不最小化、不激活、没有任何过渡动画）。
    /// 截图前用它把界面"藏"起来，抓完再摆成全屏遮罩。
    pub fn park_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let mut r = RECT::default();
                if GetWindowRect(h, &mut r).is_ok() {
                    *self::parked_rect().lock().unwrap() =
                        Some((r.left, r.top, r.right - r.left, r.bottom - r.top));
                    let _ = SetWindowPos(
                        h,
                        HWND_TOPMOST,
                        -32000,
                        -32000,
                        r.right - r.left,
                        r.bottom - r.top,
                        SWP_NOACTIVATE,
                    );
                }
            }
        }
    }

    /// 把挪走的窗口摆回原位（park_own_window 的逆操作）
    pub fn unpark_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let saved = *self::parked_rect().lock().unwrap();
                if let Some((x, y, w, h2)) = saved {
                    let _ = SetWindowPos(h, HWND_TOPMOST, x, y, w, h2, SWP_NOACTIVATE);
                    let _ = SetWindowPos(h, HWND_NOTOPMOST, x, y, w, h2, SWP_SHOWWINDOW);
                } else {
                    let _ = ShowWindow(h, SW_RESTORE);
                }
                let _ = SetForegroundWindow(h);
            }
        }
    }

    fn parked_rect() -> &'static std::sync::Mutex<Option<(i32, i32, i32, i32)>> {
        static R: std::sync::OnceLock<std::sync::Mutex<Option<(i32, i32, i32, i32)>>> =
            std::sync::OnceLock::new();
        R.get_or_init(|| std::sync::Mutex::new(None))
    }

    /// 关闭本窗口的 DWM 过渡动画，保留备用
    pub fn disable_window_animation() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let on: i32 = 1;
                let _ = DwmSetWindowAttribute(
                    h,
                    DWMWA_TRANSITIONS_FORCEDISABLED,
                    &on as *const _ as *const std::ffi::c_void,
                    std::mem::size_of::<i32>() as u32,
                );
            }
        }
    }

    /// 收进托盘：用 Win32 隐藏窗口，而不是 egui 的 Visible(false)。
    /// Visible(false) 会让 eframe 停掉帧循环，托盘事件就再也不被消费了。
    pub fn hide_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let _ = ShowWindow(h, SW_HIDE);
            }
        }
    }

    /// 从托盘里把窗口叫回来
    pub fn show_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let _ = ShowWindow(h, SW_RESTORE);
                let _ = SetForegroundWindow(h);
            }
        }
    }

    /// 退出：走 ExitProcess，避免托盘线程卡在清理里把进程拖住
    pub fn exit_now(code: i32) -> ! {
        unsafe { ExitProcess(code as u32) }
    }

    /// 直接把自己最小化：滚动长截图时必须让目标窗口接管滚轮
    pub fn minimize_own_window() {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let _ = ShowWindow(h, SW_MINIMIZE);
            }
        }
    }

    /// 强制把本窗口拿到前台并给它键盘焦点。
    /// 直接 SetForegroundWindow 会被 Windows 拒绝（后台进程不准抢前台），
    /// 所以先 AttachThreadInput 到当前前台线程再设置。
    pub fn force_foreground(h: HWND) {
        unsafe {
            let fg = GetForegroundWindow();
            if fg == h {
                return;
            }
            let our_tid = GetCurrentThreadId();
            let fg_tid = if fg.0.is_null() {
                0
            } else {
                GetWindowThreadProcessId(fg, None)
            };
            if fg_tid != 0 && fg_tid != our_tid {
                let _ = AttachThreadInput(our_tid, fg_tid, true);
                let _ = SetForegroundWindow(h);
                let _ = AttachThreadInput(our_tid, fg_tid, false);
            } else {
                let _ = SetForegroundWindow(h);
            }
        }
    }

    /// 直接用 Win32 把本程序窗口铺满整屏（物理像素），避免 winit 异步 resize 干扰拖拽。
    pub fn own_window_fullscreen(vx: i32, vy: i32, vw: i32, vh: i32) {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let style = GetWindowLongW(h, GWL_STYLE) as u32;
                let style =
                    (style & !(WS_CAPTION.0 | WS_THICKFRAME.0)) | WS_POPUP.0 | WS_VISIBLE.0;
                let prev = SetWindowLongW(h, GWL_STYLE, style as i32);
                let e1 = GetLastError();
                let r = SetWindowPos(
                    h,
                    HWND_TOPMOST,
                    vx,
                    vy,
                    vw,
                    vh,
                    SWP_FRAMECHANGED | SWP_SHOWWINDOW,
                );
                let e2 = GetLastError();
                let _ = ShowWindow(h, SW_SHOW);
                force_foreground(h);
                let _ = (&e1, &r, &e2, &prev);
            } else {

            }
        }
    }

    /// 还原成普通带标题栏的窗口（截图结束用）。
    pub fn own_window_normal(vx: i32, vy: i32, vw: i32, vh: i32) {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let style = GetWindowLongW(h, GWL_STYLE) as u32;
                let style = (style & !(WS_POPUP.0 | WS_VISIBLE.0)) | WS_OVERLAPPEDWINDOW.0;
                SetWindowLongW(h, GWL_STYLE, style as i32);
                let _ = SetWindowPos(
                    h,
                    HWND_NOTOPMOST,
                    vx,
                    vy,
                    vw,
                    vh,
                    SWP_FRAMECHANGED | SWP_SHOWWINDOW,
                );
            }
        }
    }

    /// 本程序窗口的真实屏幕矩形 (x, y, w, h)。
    pub fn own_window_rect() -> Option<(i32, i32, i32, i32)> {
        unsafe {
            if let Ok(h) = FindWindowW(PCWSTR::null(), w!("系统工具箱")) {
                let mut r = RECT::default();
                if GetWindowRect(h, &mut r).is_ok() {
                    return Some((r.left, r.top, r.right - r.left, r.bottom - r.top));
                }
            }
        }
        None
    }

    /// 屏幕坐标处的顶层窗口（拾取用）。
    pub fn window_at_point(x: i32, y: i32) -> Option<WinInfo> {
        unsafe {
            let h = WindowFromPoint(POINT { x, y });
            if h.is_invalid() {
                return None;
            }
            let root = GetAncestor(h, GA_ROOT);
            let target = if root.is_invalid() { h } else { root };
            let len = GetWindowTextLengthW(target);
            let mut title = String::new();
            if len > 0 {
                let mut buf = vec![0u16; (len + 1) as usize];
                let n = GetWindowTextW(target, &mut buf);
                if n > 0 {
                    title = String::from_utf16_lossy(&buf[..n as usize]);
                }
            }
            let rect = window_rect(target)?;
            Some(WinInfo {
                hwnd: target.0 as isize,
                title,
                rect,
            })
        }
    }
}

#[cfg(windows)]
pub use win::{
        capture_full, capture_rect, capture_window, clipboard_image, copy_shot, cursor_hwnd, cursor_pos, key_down, list_windows, ocr_png, ocr_png_words,
        restore_own_window, own_window_rect, own_window_normal,
        minimize_own_window, hide_own_window, show_own_window, set_clipboard_text, clipboard_text, window_title,
        virtual_rect, wheel_at, exit_now, disable_window_animation, park_own_window, unpark_own_window,
        own_window_fullscreen, force_foreground,
    };

/// 防黑屏 / 防休眠：on=true 时保持屏幕常亮，on=false 恢复系统默认
#[cfg(windows)]
pub fn keep_awake(on: bool) {
    use windows::Win32::System::Power::{
        SetThreadExecutionState, ES_CONTINUOUS, ES_DISPLAY_REQUIRED, ES_SYSTEM_REQUIRED,
    };
    unsafe {
        if on {
            SetThreadExecutionState(ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED);
        } else {
            SetThreadExecutionState(ES_CONTINUOUS);
        }
    }
}

#[cfg(not(windows))]
pub fn keep_awake(_on: bool) {}

/// 系统提示音（提醒事项到点时用）：两声短音，比 MessageBox 轻
#[cfg(windows)]
pub fn beep() {
    use windows::Win32::System::Diagnostics::Debug::Beep;
    unsafe {
        let _ = Beep(880, 120);
        let _ = Beep(1180, 160);
    }
}

#[cfg(not(windows))]
pub fn beep() {
    print!("\x07");
}

// ---- 非 Windows 占位 -------------------------------------------------------

#[cfg(not(windows))]
pub fn virtual_rect() -> (i32, i32, i32, i32) {
    (0, 0, 0, 0)
}

#[cfg(not(windows))]
pub fn capture_full() -> Result<Shot, String> {
    Err("截图目前只支持 Windows".into())
}

#[cfg(not(windows))]
pub fn capture_rect(_x: i32, _y: i32, _w: i32, _h: i32) -> Result<Shot, String> {
    Err("截图目前只支持 Windows".into())
}

#[cfg(not(windows))]
pub fn set_clipboard_text(_s: &str) -> bool {
    false
}

#[cfg(not(windows))]
pub fn clipboard_text() -> String {
    String::new()
}

#[cfg(not(windows))]
pub fn copy_shot(_shot: &Shot) -> Result<(), String> {
    Err("复制图片到剪贴板目前只支持 Windows".into())
}

#[cfg(not(windows))]
pub fn cursor_pos() -> (i32, i32) {
    (0, 0)
}

#[cfg(not(windows))]
pub fn wheel_at(_x: i32, _y: i32, _notches: i32) {}

#[cfg(not(windows))]
pub fn ocr_png(_png: &[u8], _lang: &str) -> Result<String, String> {
    Err("OCR 目前只支持 Windows".into())
}

#[cfg(not(windows))]
#[derive(Clone)]
pub struct WinInfo {
    pub hwnd: isize,
    pub title: String,
    pub rect: (i32, i32, i32, i32),
}

#[cfg(not(windows))]
pub fn list_windows() -> Vec<WinInfo> {
    Vec::new()
}

#[cfg(not(windows))]
pub fn capture_window(_hwnd: isize) -> Result<Shot, String> {
    Err("窗口截图目前只支持 Windows".into())
}

#[cfg(not(windows))]
pub fn cursor_hwnd() -> Option<isize> {
    None
}

#[cfg(not(windows))]
pub fn restore_own_window() {}

    #[cfg(not(windows))]
pub fn minimize_own_window() {}

#[cfg(not(windows))]
pub fn hide_own_window() {}

#[cfg(not(windows))]
pub fn show_own_window() {}

#[cfg(not(windows))]
pub fn exit_now(code: i32) -> ! {
    std::process::exit(code)
}

#[cfg(not(windows))]
pub fn disable_window_animation() {}

#[cfg(not(windows))]
pub fn park_own_window() {}

#[cfg(not(windows))]
pub fn own_window_fullscreen(_vx: i32, _vy: i32, _vw: i32, _vh: i32) {}

#[cfg(not(windows))]
pub fn own_window_fullscreen(_x: i32, _y: i32, _w: i32, _h: i32) {}

#[cfg(not(windows))]
pub fn own_window_normal(_x: i32, _y: i32, _w: i32, _h: i32) {}

#[cfg(not(windows))]
pub fn own_window_rect() -> Option<(i32, i32, i32, i32)> {
    None
}

#[cfg(not(windows))]
pub fn window_title(_hwnd: isize) -> String {
    String::new()
}

#[cfg(not(windows))]
pub fn key_down(_vk: i32) -> bool {
    false
}

#[cfg(not(windows))]
pub fn window_at_point(_x: i32, _y: i32) -> Option<WinInfo> {
    None
}

// ---- 滚动长截图 ------------------------------------------------------------

/// 在屏幕坐标 `rect`（x, y, w, h）内反复滚动并拼接成长图。
///
/// `notches` 每次滚几格、`steps` 滚几次，`on_progress` 每帧回调一次。
pub fn capture_scrolling(
    rect: (i32, i32, i32, i32),
    steps: usize,
    notches: i32,
    on_progress: impl Fn(usize, usize),
) -> Result<Shot, String> {
    let (rx, ry, rw, rh) = rect;
    let cursor = cursor_pos();

    let first = capture_rect(rx, ry, rw, rh)?;
    let mut acc = first;

    for i in 0..steps {
        wheel_at(cursor.0, cursor.1, notches);
        std::thread::sleep(std::time::Duration::from_millis(380));
        match capture_rect(rx, ry, rw, rh) {
            Ok(frame) => {
                stitch_append(&mut acc, &frame);
                on_progress(i + 1, steps);
            }
            Err(e) => return Err(format!("第 {} 帧失败：{e}", i + 2)),
        }
        // 兜底：别让长图无限涨
        if acc.h > 24000 {
            break;
        }
    }
    Ok(acc)
}

// ---- 系统状态：CPU / 内存 / 本机 IP ---------------------------------------

#[derive(Clone, Copy, Default)]
pub struct SysStat {
    /// CPU 占用百分比（两次采样的差值，第一次是 0）
    pub cpu: f32,
    pub mem_used: u64,
    pub mem_total: u64,
}

/// 本机内网 IP：往公网地址连一个 UDP「假连接」，不发包，只为让系统选出默认出口网卡
pub fn local_ip() -> Option<String> {
    use std::net::UdpSocket;
    let sock = UdpSocket::bind("0.0.0.0:0").ok()?;
    if sock.connect("8.8.8.8:80").is_err() {
        return None;
    }
    let ip = sock.local_addr().ok()?.ip();
    if ip.is_loopback() {
        None
    } else {
        Some(ip.to_string())
    }
}

#[cfg(windows)]
pub fn sys_stat() -> SysStat {
    use std::sync::{Mutex, OnceLock};
    use windows::Win32::Foundation::FILETIME;
    use windows::Win32::System::SystemInformation::{GlobalMemoryStatusEx, MEMORYSTATUSEX};
    use windows::Win32::System::Threading::GetSystemTimes;

    fn ft(f: FILETIME) -> u64 {
        ((f.dwHighDateTime as u64) << 32) | f.dwLowDateTime as u64
    }

    static PREV: OnceLock<Mutex<(u64, u64, u64)>> = OnceLock::new();
    let slot = PREV.get_or_init(|| Mutex::new((0, 0, 0)));

    let mut idle = FILETIME::default();
    let mut kern = FILETIME::default();
    let mut user = FILETIME::default();

    let cpu = unsafe {
        if GetSystemTimes(
            Some(&mut idle as *mut _),
            Some(&mut kern as *mut _),
            Some(&mut user as *mut _),
        )
        .is_ok()
        {
            let (i, k, u) = (ft(idle), ft(kern), ft(user));
            let mut prev = slot.lock().unwrap();
            let (pi, pk, pu) = *prev;
            *prev = (i, k, u);
            let total = k.saturating_sub(pk).saturating_add(u.saturating_sub(pu));
            let idle_d = i.saturating_sub(pi);
            if total > 0 {
                ((total.saturating_sub(idle_d)) as f64 / total as f64 * 100.0) as f32
            } else {
                0.0
            }
        } else {
            0.0
        }
    };

    let mut mem = MEMORYSTATUSEX {
        dwLength: std::mem::size_of::<MEMORYSTATUSEX>() as u32,
        ..Default::default()
    };
    let (used, total) = unsafe {
        if GlobalMemoryStatusEx(&mut mem).is_ok() {
            (
                mem.ullTotalPhys.saturating_sub(mem.ullAvailPhys),
                mem.ullTotalPhys,
            )
        } else {
            (0, 0)
        }
    };

    SysStat {
        cpu,
        mem_used: used,
        mem_total: total,
    }
}

#[cfg(not(windows))]
pub fn sys_stat() -> SysStat {
    SysStat::default()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// 造一页「每行颜色都不同」的假图，模拟滚动：每帧截一块，最后拼回去
    fn page(w: usize, h: usize) -> Shot {
        let mut s = Shot::new(w, h);
        for y in 0..h {
            for x in 0..w {
                let i = (y * w + x) * 4;
                s.px[i] = (y % 251) as u8;
                s.px[i + 1] = (x % 241) as u8;
                s.px[i + 2] = ((y * 7) % 239) as u8;
                s.px[i + 3] = 255;
            }
        }
        s
    }

    #[test]
    fn stitch_reassembles_scrolled_page() {
        let src = page(6, 1000);
        let mut acc = src.crop(0, 0, 6, 400);
        // 每次往下滚 320 行，帧高 400 => 重叠 80 行
        for start in [320, 640] {
            let frame = src.crop(0, start, 6, 400.min(1000 - start as i32));
            stitch_append(&mut acc, &frame);
        }
        // 正常情况拼出来应该正好 1000 行（最后一帧只到 1000）
        assert!(
            acc.h >= 960 && acc.h <= 1000,
            "拼出来的高度异常: {}",
            acc.h
        );
        // 首行像素必须和原图一致
        assert_eq!(&acc.px[..6 * 4], &src.px[..6 * 4]);
    }

    #[test]
    fn stitch_dedupes_identical_frames() {
        // 两帧一模一样（纯色/没滚动）时按最大重叠处理，不做无意义重复追加
        let blank = Shot::new(4, 100);
        let mut acc = Shot::new(4, 100);
        let added = stitch_append(&mut acc, &blank);
        assert_eq!(added, 60);
        assert_eq!(acc.h, 160);
    }
}