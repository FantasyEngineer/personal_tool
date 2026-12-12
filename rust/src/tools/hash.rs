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
        widgets::hint(ui, "文本哈希即时计算；文件哈希按 64KB 分块读取，大文件也只占很少内存");
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.label(RichText::new("算法").size(13.0));
            let mut algo = self.current();
            for a in Algo::all() {
                ui.radio_value(&mut algo, a, a.name());
            }
            self.algo = Some(algo);
        });

        ui.add_space(6.0);
        ui.label(RichText::new("文本").size(13.0));
        widgets::mono_area(ui, "hash-in", &mut self.text, 4);
        ui.horizontal(|ui| {
            if ui.button("计算").clicked() {
                self.hash_text();
            }
            if ui.button("全部算法").clicked() {
                self.hash_all_text();
            }
            if ui.button("清空").clicked() {
                *self = Self::default();
            }
        });

        ui.add_space(10.0);
        ui.label(RichText::new("文件").size(13.0));
        ui.horizontal(|ui| {
            if ui.button("选择文件…").clicked() {
                if let Some(path) = rfd::FileDialog::new().pick_file() {
                    self.file = Some(path);
                }
            }
            if ui.button("计算文件哈希").clicked() {
                self.hash_file();
            }
            match &self.file {
                Some(p) => {
                    ui.label(RichText::new(p.display().to_string()).size(12.0));
                }
                None => widgets::hint(ui, "未选择文件"),
            }
        });

        if let Some(note) = &self.note {
            ui.add_space(6.0);
            widgets::hint(ui, note);
        }

        if !self.results.is_empty() {
            ui.add_space(8.0);
            widgets::section(ui, "结果");
            for (name, value) in &self.results {
                widgets::kv(ui, name, value);
            }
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