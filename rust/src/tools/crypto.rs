use crate::ui::widgets;
use aes_gcm::aead::Aead;
use aes_gcm::{Aes256Gcm, Key, KeyInit, Nonce};
use base64::engine::general_purpose::{STANDARD, URL_SAFE_NO_PAD};
use base64::Engine;
use chrono::{Local, TimeZone};
use egui::{RichText, Ui};
use hmac::{Hmac, Mac};
use rand::rngs::OsRng;
use rand::RngCore;
use sha2::Sha256;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Tab {
    Jwt,
    Aes,
    Hmac,
    Password,
}

#[derive(Default)]
pub struct CryptoTool {
    tab: Option<Tab>,

    jwt_input: String,
    jwt_secret: String,
    jwt_result: String,
    jwt_error: Option<String>,

    aes_input: String,
    aes_password: String,
    aes_result: String,
    aes_error: Option<String>,

    mac_key: String,
    mac_msg: String,
    mac_result: String,

    pwd_password: String,
    pwd_salt: String,
    pwd_rounds: String,
    pwd_result: String,
}

impl CryptoTool {
    fn tab(&self) -> Tab {
        self.tab.unwrap_or(Tab::Jwt)
    }

    fn decode_jwt(&mut self) {
        self.jwt_error = None;
        self.jwt_result.clear();
        let parts: Vec<&str> = self.jwt_input.trim().split('.').collect();
        if parts.len() < 2 {
            self.jwt_error = Some("不是合法的 JWT（至少要有 header.payload）".to_owned());
            return;
        }

        let header = decode_segment(parts[0]);
        let payload = decode_segment(parts[1]);

        let mut out = String::new();
        match header {
            Ok(bytes) => match serde_json::from_slice::<serde_json::Value>(&bytes) {
                Ok(v) => out.push_str(&format!(
                    "Header:\n{}\n\n",
                    serde_json::to_string_pretty(&v).unwrap_or_default()
                )),
                Err(_) => out.push_str("Header: 解析失败\n\n"),
            },
            Err(e) => {
                self.jwt_error = Some(format!("Header 段解码失败：{e}"));
                return;
            }
        }

        match payload {
            Ok(bytes) => match serde_json::from_slice::<serde_json::Value>(&bytes) {
                Ok(v) => {
                    out.push_str(&format!(
                        "Payload:\n{}\n\n",
                        serde_json::to_string_pretty(&v).unwrap_or_default()
                    ));
                    for key in ["iat", "nbf", "exp"] {
                        if let Some(ts) = v.get(key).and_then(|x| x.as_i64()) {
                            let when = match Local.timestamp_opt(ts, 0).single() {
                                Some(dt) => dt.format("%Y-%m-%d %H:%M:%S").to_string(),
                                None => ts.to_string(),
                            };
                            let tag = match key {
                                "exp" => {
                                    let expired = ts < Local::now().timestamp();
                                    if expired { "（已过期）" } else { "（仍有效）" }
                                }
                                _ => "",
                            };
                            out.push_str(&format!("{key} = {ts}  →  {when} {tag}\n"));
                        }
                    }
                    if let Some(aud) = v.get("aud") {
                        out.push_str(&format!("aud = {aud}\n"));
                    }
                    if let Some(iss) = v.get("iss") {
                        out.push_str(&format!("iss = {iss}\n"));
                    }
                }
                Err(_) => out.push_str("Payload: 解析失败\n"),
            },
            Err(e) => {
                self.jwt_error = Some(format!("Payload 段解码失败：{e}"));
                return;
            }
        }

        if parts.len() >= 3 && !self.jwt_secret.trim().is_empty() {
            let signing_input = format!("{}.{}", parts[0], parts[1]);
            let mut mac = match <Hmac<Sha256> as Mac>::new_from_slice(self.jwt_secret.as_bytes()) {
                Ok(m) => m,
                Err(e) => {
                    self.jwt_error = Some(e.to_string());
                    return;
                }
            };
            mac.update(signing_input.as_bytes());
            let expected = mac.finalize().into_bytes();
            match decode_segment(parts[2]) {
                Ok(sig) if sig == expected.as_slice() => {
                    out.push_str("\n签名：HS256 校验通过 ✓\n")
                }
                Ok(_) => out.push_str("\n签名：HS256 校验不通过 ✗\n"),
                Err(_) => out.push_str("\n签名：无法解码签名段\n"),
            }
        } else if parts.len() >= 3 {
            out.push_str("\n（填写 Secret 可校验 HS256 签名）\n");
        }

        self.jwt_result = out;
    }

    fn aes_encrypt(&mut self) {
        self.aes_error = None;
        self.aes_result.clear();
        if self.aes_password.is_empty() {
            self.aes_error = Some("先填口令".to_owned());
            return;
        }
        let mut salt = [0u8; 16];
        let mut nonce_bytes = [0u8; 12];
        let mut rng = OsRng;
        rng.fill_bytes(&mut salt);
        rng.fill_bytes(&mut nonce_bytes);

        let key = derive_key(&self.aes_password, &salt, 100_000);
        let cipher = Aes256Gcm::new(Key::<Aes256Gcm>::from_slice(&key));
        let nonce = Nonce::from_slice(&nonce_bytes);
        match cipher.encrypt(nonce, self.aes_input.as_bytes()) {
            Ok(ct) => {
                self.aes_result = format!(
                    "v1.{}.{}.{}",
                    STANDARD.encode(salt),
                    STANDARD.encode(nonce_bytes),
                    STANDARD.encode(ct)
                );
            }
            Err(e) => self.aes_error = Some(format!("加密失败：{e}")),
        }
    }

    fn aes_decrypt(&mut self) {
        self.aes_error = None;
        let text = self.aes_input.trim().to_owned();
        self.aes_result.clear();
        let parts: Vec<&str> = text.split('.').collect();
        if parts.len() != 4 || parts[0] != "v1" {
            self.aes_error = Some("格式应为 v1.<salt>.<nonce>.<密文>".to_owned());
            return;
        }
        let (Ok(salt), Ok(nonce_bytes), Ok(ct)) = (
            STANDARD.decode(parts[1]),
            STANDARD.decode(parts[2]),
            STANDARD.decode(parts[3]),
        ) else {
            self.aes_error = Some("Base64 段解码失败".to_owned());
            return;
        };
        if nonce_bytes.len() != 12 {
            self.aes_error = Some("nonce 长度不对".to_owned());
            return;
        }
        let key = derive_key(&self.aes_password, &salt, 100_000);
        let cipher = Aes256Gcm::new(Key::<Aes256Gcm>::from_slice(&key));
        let nonce = Nonce::from_slice(&nonce_bytes);
        match cipher.decrypt(nonce, ct.as_slice()) {
            Ok(plain) => match String::from_utf8(plain) {
                Ok(s) => self.aes_result = s,
                Err(_) => self.aes_error = Some("解密成功但不是 UTF-8 文本".to_owned()),
            },
            Err(_) => self.aes_error = Some("解密失败：口令不对或数据被改动".to_owned()),
        }
    }

    fn hmac(&mut self) {
        self.mac_result.clear();
        let mut mac = match <Hmac<Sha256> as Mac>::new_from_slice(self.mac_key.as_bytes()) {
            Ok(m) => m,
            Err(e) => {
                self.mac_result = format!("错误：{e}");
                return;
            }
        };
        mac.update(self.mac_msg.as_bytes());
        self.mac_result = hex::encode(mac.finalize().into_bytes());
    }

    fn derive_password(&mut self) {
        let rounds: u32 = self.pwd_rounds.trim().parse().unwrap_or(100_000);
        let salt = if self.pwd_salt.is_empty() {
            "toolbox-static-salt".to_owned()
        } else {
            self.pwd_salt.clone()
        };
        let mut out = [0u8; 32];
        pbkdf2::pbkdf2_hmac::<Sha256>(
            self.pwd_password.as_bytes(),
            salt.as_bytes(),
            rounds.max(1),
            &mut out,
        );
        self.pwd_result = format!(
            "PBKDF2-SHA256 · {} 轮\nsalt = {}\nkey = {}",
            rounds.max(1),
            salt,
            hex::encode(out)
        );
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let mut idx = match self.tab() {
            Tab::Jwt => 0,
            Tab::Aes => 1,
            Tab::Hmac => 2,
            Tab::Password => 3,
        };
        let tab = match idx {
            1 => Tab::Aes,
            2 => Tab::Hmac,
            3 => Tab::Password,
            _ => Tab::Jwt,
        };

        match tab {
            Tab::Jwt => self.jwt_ui(ui),
            Tab::Aes => self.aes_ui(ui),
            Tab::Hmac => self.hmac_ui(ui),
            Tab::Password => self.password_ui(ui),
        }

        crate::ui::theme::bottom_tabs(
            ui,
            &pal,
            &["JWT", "AES", "HMAC", "口令哈希"],
            &mut idx,
        );
        self.tab = Some(match idx {
            1 => Tab::Aes,
            2 => Tab::Hmac,
            3 => Tab::Password,
            _ => Tab::Jwt,
        });
    }

    fn jwt_ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);
        ui.label(RichText::new("Token").size(13.0));
        widgets::mono_area(ui, "jwt-in", &mut self.jwt_input, 4);

        ui.horizontal(|ui| {
            let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        ui.label(RichText::new("Secret").size(13.0));
            crate::ui::theme::field(ui, &pal, &mut self.jwt_secret, 260.0, "可选，用于校验签名");
            if crate::ui::theme::primary_button(ui, &pal, "解析", 70.0).clicked() {
                self.decode_jwt();
            }
        });

        if let Some(err) = &self.jwt_error {
            ui.add_space(4.0);
            widgets::status(ui, false, err);
        }
        if !self.jwt_result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.jwt_result.clone(), 12);
        }
    }

    fn aes_ui(&mut self, ui: &mut Ui) {
        ui.label(RichText::new("明文 / 密文").size(13.0));
        widgets::mono_area(ui, "aes-in", &mut self.aes_input, 5);

        ui.horizontal(|ui| {
            ui.label(RichText::new("口令").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.aes_password)
                    .password(true)
                    .desired_width(260.0),
            );
            if ui.button("加密").clicked() {
                self.aes_encrypt();
            }
            if ui.button("解密").clicked() {
                self.aes_decrypt();
            }
        });

        if let Some(err) = &self.aes_error {
            ui.add_space(4.0);
            widgets::status(ui, false, err);
        }
        if !self.aes_result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.aes_result.clone(), 5);
        }
    }

    fn hmac_ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            ui.label(RichText::new("Key").size(13.0));
            ui.add(egui::TextEdit::singleline(&mut self.mac_key).desired_width(300.0));
        });
        ui.label(RichText::new("消息").size(13.0));
        widgets::mono_area(ui, "mac-msg", &mut self.mac_msg, 4);
        if ui.button("计算").clicked() {
            self.hmac();
        }
        if !self.mac_result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.mac_result.clone(), 2);
        }
    }

    fn password_ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);
        ui.horizontal(|ui| {
            ui.label(RichText::new("口令").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.pwd_password)
                    .password(true)
                    .desired_width(240.0),
            );
        });
        ui.horizontal(|ui| {
            ui.label(RichText::new("Salt").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.pwd_salt)
                    .desired_width(240.0)
                    .hint_text("留空用固定 salt"),
            );
        });
        ui.horizontal(|ui| {
            ui.label(RichText::new("轮数").size(13.0));
            ui.add(
                egui::TextEdit::singleline(&mut self.pwd_rounds)
                    .desired_width(120.0)
                    .hint_text("100000"),
            );
            if ui.button("派生").clicked() {
                self.derive_password();
            }
        });
        if !self.pwd_result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.pwd_result.clone(), 4);
        }
    }
}

fn decode_segment(segment: &str) -> Result<Vec<u8>, String> {
    let cleaned = segment.trim_end_matches('=');
    URL_SAFE_NO_PAD
        .decode(cleaned.as_bytes())
        .or_else(|_| STANDARD.decode(cleaned.as_bytes()))
        .map_err(|e| e.to_string())
}

fn derive_key(password: &str, salt: &[u8], rounds: u32) -> [u8; 32] {
    let mut key = [0u8; 32];
    pbkdf2::pbkdf2_hmac::<Sha256>(password.as_bytes(), salt, rounds, &mut key);
    key
}
