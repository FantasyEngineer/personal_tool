use crate::ui::widgets;
use egui::{RichText, Ui};
use md5::{Digest, Md5};
use sha1::Sha1;
use sha2::{Sha256, Sha512};
use std::io::Read;
use std::path::PathBuf;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Algo {
    Md5,
    Sha1,
    Sha256,
    Sha512,
}

impl Algo {
    fn all() -> [Algo; 4] {
        [Algo::Md5, Algo::Sha1, Algo::Sha256, Algo::Sha512]
    }
    fn name(self) -> &'static str {
        match self {
            Algo::Md5 => "MD5",
            Algo::Sha1 => "SHA1",
            Algo::Sha256 => "SHA256",
            Algo::Sha512 => "SHA512",
        }
    }
    fn of_bytes(self, data: &[u8]) -> String {
        match self {
            Algo::Md5 => hex_of(Md5::digest(data)),
            Algo::Sha1 => hex_of(Sha1::digest(data)),
            Algo::Sha256 => hex_of(Sha256::digest(data)),
            Algo::Sha512 => hex_of(Sha512::digest(data)),
        }
    }
    fn of_file(self, path: &PathBuf) -> std::io::Result<String> {
        let mut file = std::fs::File::open(path)?;
        let mut buf = vec![0u8; 64 * 1024];

        macro_rules! run {
            ($t:ty) => {{
                let mut hasher = <$t>::new();
                loop {
                    let n = file.read(&mut buf)?;
                    if n == 0 {
                        break;
                    }
                    hasher.update(&buf[..n]);
                }
                hex_of(hasher.finalize())
            }};
        }

        Ok(match self {
            Algo::Md5 => run!(Md5),
            Algo::Sha1 => run!(Sha1),
            Algo::Sha256 => run!(Sha256),
            Algo::Sha512 => run!(Sha512),
        })
    }
}

fn hex_of(bytes: impl AsRef<[u8]>) -> String {
    hex::encode(bytes.as_ref())
}

#[derive(Default)]
pub struct HashTool {
    text: String,
    file: Option<PathBuf>,
    algo: Option<Algo>,
    results: Vec<(String, String)>,
    note: Option<String>,
    /// false=文本哈希 true=文件哈希（原版顶部两个模式按钮）
    file_mode: bool,
}

impl HashTool {
    fn current(&self) -> Algo {
        self.algo.unwrap_or(Algo::Sha256)
    }

    fn hash_text(&mut self) {
        let algo = self.current();
        self.results.clear();
        if self.text.is_empty() {
            self.note = Some("先输入文本".to_owned());
            return;
        }
        self.results
            .push((algo.name().to_owned(), algo.of_bytes(self.text.as_bytes())));
        self.note = None;
    }

    fn hash_all_text(&mut self) {
        self.results.clear();
        if self.text.is_empty() {
            self.note = Some("先输入文本".to_owned());
            return;
        }
        for algo in Algo::all() {
            self.results
                .push((algo.name().to_owned(), algo.of_bytes(self.text.as_bytes())));
        }
        self.note = None;
    }

    fn hash_file(&mut self) {
        let Some(path) = self.file.clone() else {
            self.note = Some("先选择文件".to_owned());
            return;
        };
        self.results.clear();
        for algo in Algo::all() {
            match algo.of_file(&path) {
                Ok(v) => self.results.push((algo.name().to_owned(), v)),
                Err(e) => {
                    self.note = Some(format!("读取失败：{e}"));
                    return;
                }
            }
        }
        self.note = Some(format!(
            "文件：{}（{}）",
            path.display(),
            size_text(path.metadata().map(|m| m.len()).unwrap_or(0))
        ));
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);

        // 顶部：文本哈希 / 文件哈希 两个模式按钮（原版 90×30、选中蓝底白字）
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if crate::ui::theme::mode_button(ui, &pal, "文本哈希", !self.file_mode, 90.0).clicked()
            {
                self.file_mode = false;
            }
            if crate::ui::theme::mode_button(ui, &pal, "文件哈希", self.file_mode, 90.0).clicked()
            {
                self.file_mode = true;
            }
        });
        ui.add_space(6.0);

        if !self.file_mode {
            // ---- 文本模式：输入内容 → 大输入框 → 居中「计算哈希」----
            ui.label(RichText::new("输入内容").size(12.0).strong().color(pal.ink));
            ui.add_space(4.0);
            let edit_h = (ui.available_height() - 210.0).max(120.0);
            egui::Frame::none()
                .stroke(egui::Stroke::new(1.0, pal.flat_border))
                .rounding(egui::Rounding::same(4.0))
                .inner_margin(egui::Margin::same(6.0))
                .show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    ui.set_min_height(edit_h);
                    ui.add(
                        egui::TextEdit::multiline(&mut self.text)
                            .font(egui::TextStyle::Monospace)
                            .desired_width(f32::INFINITY)
                            .desired_rows(8),
                    );
                });
            ui.add_space(6.0);
            ui.vertical_centered(|ui| {
                if crate::ui::theme::primary_button(ui, &pal, "计算哈希", 100.0).clicked() {
                    self.hash_all_text();
                }
            });
            ui.add_space(10.0);
            ui.label(
                RichText::new("计算结果")
                    .size(12.0)
                    .strong()
                    .color(pal.ink),
            );
            ui.add_space(4.0);
            let mut text = if self.results.is_empty() {
                String::new()
            } else {
                self.results
                    .iter()
                    .map(|(n, v)| format!("{n}: {v}"))
                    .collect::<Vec<_>>()
                    .join("\n")
            };
            egui::Frame::none()
                .fill(if ui.visuals().dark_mode {
                    egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                } else {
                    egui::Color32::from_rgb(0xFA, 0xFA, 0xFA)
                })
                .stroke(egui::Stroke::new(1.0, pal.flat_border))
                .rounding(egui::Rounding::same(4.0))
                .inner_margin(egui::Margin::same(6.0))
                .show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    ui.set_min_height(150.0);
                    egui::ScrollArea::vertical()
                        .id_salt("hash-res")
                        .auto_shrink([false, false])
                        .max_height(150.0)
                        .show(ui, |ui| {
                            ui.add(
                                egui::TextEdit::multiline(&mut text)
                                    .font(egui::TextStyle::Monospace)
                                    .desired_width(f32::INFINITY)
                                    .interactive(false),
                            );
                        });
                });
        } else {
            // ---- 文件模式：拖拽区 + 居中「选择文件」----
            ui.label(RichText::new("选择文件").size(12.0).strong().color(pal.ink));
            ui.add_space(4.0);
            let drop_h = (ui.available_height() - 200.0).max(110.0);
            egui::Frame::none()
                .fill(if ui.visuals().dark_mode {
                    egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                } else {
                    egui::Color32::from_rgb(0xFA, 0xFA, 0xFA)
                })
                .stroke(egui::Stroke::new(1.0, egui::Color32::from_gray(0xB0)))
                .rounding(egui::Rounding::same(6.0))
                .inner_margin(egui::Margin::same(6.0))
                .show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    ui.set_min_height(drop_h);
                    ui.centered_and_justified(|ui| {
                        let text = match &self.file {
                            Some(p) => p
                                .file_name()
                                .map(|s| s.to_string_lossy().to_string())
                                .unwrap_or_else(|| p.display().to_string()),
                            None => "将文件拖到此处，或点击下方选择文件".to_owned(),
                        };
                        ui.label(RichText::new(text).size(13.0).color(pal.muted));
                    });
                });
            ui.add_space(6.0);
            ui.vertical_centered(|ui| {
                if crate::ui::theme::primary_button(ui, &pal, "选择文件", 100.0).clicked() {
                    if let Some(path) = rfd::FileDialog::new().pick_file() {
                        self.file = Some(path);
                        self.hash_file();
                    }
                }
            });
            ui.add_space(10.0);
            ui.label(
                RichText::new("计算结果")
                    .size(12.0)
                    .strong()
                    .color(pal.ink),
            );
            ui.add_space(4.0);
            let mut text = match (&self.note, self.results.is_empty()) {
                (Some(n), _) if n.starts_with("读取失败") => n.clone(),
                (Some(n), false) => {
                    let mut s = n.clone();
                    for (name, value) in &self.results {
                        s.push_str(&format!("\n{name}: {value}"));
                    }
                    s
                }
                _ => String::new(),
            };
            egui::Frame::none()
                .fill(if ui.visuals().dark_mode {
                    egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                } else {
                    egui::Color32::from_rgb(0xFA, 0xFA, 0xFA)
                })
                .stroke(egui::Stroke::new(1.0, pal.flat_border))
                .rounding(egui::Rounding::same(4.0))
                .inner_margin(egui::Margin::same(6.0))
                .show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    ui.set_min_height(150.0);
                    egui::ScrollArea::vertical()
                        .id_salt("hash-file-res")
                        .auto_shrink([false, false])
                        .max_height(150.0)
                        .show(ui, |ui| {
                            ui.add(
                                egui::TextEdit::multiline(&mut text)
                                    .font(egui::TextStyle::Monospace)
                                    .desired_width(f32::INFINITY)
                                    .interactive(false),
                            );
                        });
                });
        }
    }
}

fn size_text(bytes: u64) -> String {
    const UNITS: [&str; 5] = ["B", "KB", "MB", "GB", "TB"];
    let mut value = bytes as f64;
    let mut unit = 0;
    while value >= 1024.0 && unit + 1 < UNITS.len() {
        value /= 1024.0;
        unit += 1;
    }
    if unit == 0 {
        format!("{bytes} B")
    } else {
        format!("{value:.2} {}", UNITS[unit])
    }
}