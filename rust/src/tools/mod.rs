//! 工具集合：每个工具一个文件，`Hub` 负责按 id 分发。

pub mod adb;
pub mod chmod;
pub mod cheatsheet;
pub mod codec;
pub mod color;
pub mod crypto;
pub mod cron;
pub mod dataformat;
pub mod datetime;
pub mod diffx;
pub mod divmod;
pub mod generator;
pub mod hash;
pub mod json;
pub mod loan;
pub mod lockscreen;
pub mod matrix;
pub mod net;
pub mod number;
pub mod ocr;
pub mod process;
pub mod regex_tool;
pub mod screenshot;
pub mod text;
pub mod unit;

pub struct Hub {
    json: json::JsonTool,
    hash: hash::HashTool,
    codec: codec::CodecTool,
    regex: regex_tool::RegexTool,
    crypto: crypto::CryptoTool,
    generator: generator::GeneratorTool,
    text: text::TextTool,
    datetime: datetime::DatetimeTool,
    cron: cron::CronTool,
    color: color::ColorTool,
    process: process::ProcessTool,
    net: net::NetTool,
    chmod: chmod::ChmodTool,
    number: number::NumberTool,
    unit: unit::UnitTool,
    loan: loan::LoanTool,
    divmod: divmod::DivmodTool,
    shot: screenshot::ShotTool,
    ocr: ocr::OcrTool,
    dataformat: dataformat::DataFormatTool,
    diff: diffx::DiffTool,
    cheat: cheatsheet::CheatTool,
    adb: adb::AdbTool,
    lock: lockscreen::LockTool,
    matrix: matrix::MatrixTool,
}

impl Default for Hub {
    fn default() -> Self {
        Self {
            json: Default::default(),
            hash: Default::default(),
            codec: Default::default(),
            regex: Default::default(),
            crypto: Default::default(),
            generator: Default::default(),
            text: Default::default(),
            datetime: Default::default(),
            cron: Default::default(),
            color: Default::default(),
            process: Default::default(),
            net: Default::default(),
            chmod: Default::default(),
            number: Default::default(),
            unit: Default::default(),
            loan: Default::default(),
            divmod: Default::default(),
            shot: Default::default(),
            ocr: Default::default(),
            dataformat: Default::default(),
            diff: Default::default(),
            cheat: Default::default(),
            adb: Default::default(),
            lock: Default::default(),
            matrix: Default::default(),
        }
    }
}

impl Hub {
    pub fn show(&mut self, id: &str, ui: &mut egui::Ui, ctx: &egui::Context) {
        match id {
            "json" => self.json.ui(ui),
            "hash" => self.hash.ui(ui),
            "codec" => self.codec.ui(ui),
            "regex" => self.regex.ui(ui),
            "crypto" => self.crypto.ui(ui),
            "generator" => self.generator.ui(ui),
            "text" => self.text.ui(ui),
            "datetime" => self.datetime.ui(ui),
            "cron" => self.cron.ui(ui),
            "color" => self.color.ui(ui),
            "process" => self.process.ui(ui, ctx),
            "net" => self.net.ui(ui, ctx),
            "chmod" => self.chmod.ui(ui),
            "number" => self.number.ui(ui),
            "unit" => self.unit.ui(ui),
            "loan" => self.loan.ui(ui),
            "divmod" => self.divmod.ui(ui),
            "screenshot" => self.shot.ui(ui, ctx),
            "ocr" => self.ocr.ui(ui, ctx),
            "dataformat" => self.dataformat.ui(ui),
            "diff" => self.diff.ui(ui),
            "cheatsheet" => self.cheat.ui(ui),
            "adb" => self.adb.ui(ui),
            "lockscreen" => self.lock.ui(ui),
            "matrix" => self.matrix.ui(ui),
            _ => {
                ui.label("这个工具还没迁移过来");
            }
        }
    }
}