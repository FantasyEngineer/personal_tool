//! 对象存储（S3 / MinIO）：列桶、浏览目录、上传、下载、复制直链、删除。
//!
//! 签名自己按 SigV4 算（hmac-sha256），HTTP 走系统自带 curl.exe，不额外引第三方 HTTP 栈。
//! 配置与密钥只写本机 `%APPDATA%\ToolboxRS\s3.json`。

use crate::config;
use crate::ui::widgets;
use egui::Ui;
use hmac::{Hmac, Mac};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};

#[derive(Serialize, Deserialize, Clone)]
pub struct S3Conf {
    pub endpoint: String,
    pub region: String,
    pub access: String,
    pub secret: String,
    pub bucket: String,
    /// 直链前缀，留空则用 endpoint/bucket
    #[serde(default)]
    pub public_base: String,
}

impl Default for S3Conf {
    fn default() -> Self {
        Self {
            endpoint: String::new(),
            region: "us-east-1".to_owned(),
            access: String::new(),
            secret: String::new(),
            bucket: String::new(),
            public_base: String::new(),
        }
    }
}

fn conf_path() -> Option<PathBuf> {
    config::dir().map(|d| d.join("s3.json"))
}

pub struct S3Tool {
    pub conf: S3Conf,
    buckets: Vec<String>,
    dirs: Vec<String>,
    files: Vec<(String, u64)>,
    prefix: String,
    msg: String,
    ok: bool,
    busy: bool,
    last_url: String,
    show_secret: bool,
    expanded: bool,
}

impl Default for S3Tool {
    fn default() -> Self {
        let mut me = Self {
            conf: S3Conf::default(),
            buckets: Vec::new(),
            dirs: Vec::new(),
            files: Vec::new(),
            prefix: String::new(),
            msg: "先填 endpoint / 密钥，再点连接".to_owned(),
            ok: true,
            busy: false,
            last_url: String::new(),
            show_secret: false,
            expanded: true,
        };
        me.load();
        me
    }
}

impl S3Tool {
    fn load(&mut self) {
        let Some(p) = conf_path() else { return };
        if let Ok(text) = std::fs::read_to_string(p) {
            if let Ok(c) = serde_json::from_str::<S3Conf>(&text) {
                self.conf = c;
            }
        }
    }

    pub fn save(&mut self) {
        let Some(p) = conf_path() else { return };
        if let Some(parent) = p.parent() {
            let _ = std::fs::create_dir_all(parent);
        }
        match serde_json::to_string_pretty(&self.conf) {
            Ok(t) => {
                let _ = std::fs::write(p, t);
                self.ok = true;
                self.msg = "配置已保存到本机".to_owned();
            }
            Err(e) => {
                self.ok = false;
                self.msg = format!("保存失败：{e}");
            }
        }
    }

    fn ready(&mut self) -> bool {
        if self.conf.endpoint.trim().is_empty()
            || self.conf.access.trim().is_empty()
            || self.conf.secret.trim().is_empty()
        {
            self.ok = false;
            self.msg = "endpoint / access key / secret key 都要填".to_owned();
            return false;
        }
        true
    }

    fn connect(&mut self) {
        if !self.ready() {
            return;
        }
        self.busy = true;
        let xml = request(&self.conf, "GET", "/", &[], None, None);
        self.busy = false;
        match xml {
            Ok(body) => {
                let text = String::from_utf8_lossy(&body).to_string();
                self.buckets = tags(&text, "Name");
                self.buckets.sort();
                self.buckets.dedup();
                if self.conf.bucket.is_empty() {
                    if let Some(b) = self.buckets.first() {
                        self.conf.bucket = b.clone();
                    }
                }
                self.msg = format!("连接成功，{} 个桶", self.buckets.len());
                self.ok = true;
                if !self.conf.bucket.is_empty() {
                    self.list();
                }
            }
            Err(e) => {
                self.ok = false;
                self.msg = e;
            }
        }
    }

    fn list(&mut self) {
        if !self.ready() || self.conf.bucket.trim().is_empty() {
            return;
        }
        let bucket = self.conf.bucket.trim().to_owned();
        let q = vec![
            ("list-type".to_string(), "2".to_string()),
            ("delimiter".to_string(), "/".to_string()),
            ("prefix".to_string(), self.prefix.clone()),
        ];
        self.busy = true;
        let res = request(&self.conf, "GET", &format!("/{bucket}"), &q, None, None);
        self.busy = false;
        match res {
            Ok(body) => {
                let text = String::from_utf8_lossy(&body).to_string();
                self.dirs = prefixes(&text);
                self.files = objects(&text)
                    .into_iter()
                    .filter(|(k, _)| k != &self.prefix)
                    .collect();
                self.msg = format!(
                    "{} 个目录 / {} 个文件{}",
                    self.dirs.len(),
                    self.files.len(),
                    if self.prefix.is_empty() {
                        String::new()
                    } else {
                        format!("（{}）", self.prefix)
                    }
                );
                self.ok = true;
            }
            Err(e) => {
                self.ok = false;
                self.msg = e;
            }
        }
    }

    fn upload(&mut self) {
        if !self.ready() || self.conf.bucket.is_empty() {
            return;
        }
        let Some(paths) = rfd::FileDialog::new().pick_files() else {
            return;
        };
        let bucket = self.conf.bucket.trim().to_owned();
        let mut done = 0;
        let mut err = String::new();
        self.busy = true;
        for p in paths {
            let name = p
                .file_name()
                .map(|s| s.to_string_lossy().to_string())
                .unwrap_or_default();
            let key = format!("{}{}", self.prefix, name);
            let uri = format!("/{bucket}/{}", encode_path(&key));
            match request(&self.conf, "PUT", &uri, &[], Some(&p), None) {
                Ok(_) => done += 1,
                Err(e) => err = format!("{} 失败：{e}", name),
            }
        }
        self.busy = false;
        self.msg = if err.is_empty() {
            format!("上传完成 {done} 个")
        } else {
            err
        };
        self.ok = self.msg.starts_with("上传完成");
        self.list();
    }

    fn download(&mut self, key: &str) {
        let bucket = self.conf.bucket.trim().to_owned();
        let name = key.rsplit('/').next().unwrap_or("file").to_owned();
        let Some(target) = rfd::FileDialog::new().set_file_name(&name).save_file() else {
            return;
        };
        let uri = format!("/{bucket}/{}", encode_path(key));
        self.busy = true;
        let res = request(&self.conf, "GET", &uri, &[], None, Some(&target));
        self.busy = false;
        match res {
            Ok(_) => {
                self.ok = true;
                self.msg = format!("已下载到 {}", target.display());
            }
            Err(e) => {
                self.ok = false;
                self.msg = e;
            }
        }
    }

    fn delete(&mut self, key: &str) {
        let bucket = self.conf.bucket.trim().to_owned();
        let uri = format!("/{bucket}/{}", encode_path(key));
        match request(&self.conf, "DELETE", &uri, &[], None, None) {
            Ok(_) => {
                self.ok = true;
                self.msg = format!("已删除 {key}");
                self.list();
            }
            Err(e) => {
                self.ok = false;
                self.msg = e;
            }
        }
    }

    fn url_of(&self, key: &str) -> String {
        let base = if self.conf.public_base.trim().is_empty() {
            format!(
                "{}/{}",
                self.conf.endpoint.trim().trim_end_matches('/'),
                self.conf.bucket.trim()
            )
        } else {
            self.conf.public_base.trim().trim_end_matches('/').to_owned()
        };
        format!("{base}/{}", encode_path(key))
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        egui::CollapsingHeader::new("连接配置")
            .default_open(self.expanded)
            .show(ui, |ui| {
                egui::Grid::new("s3-conf")
                    .num_columns(2)
                    .spacing([8.0, 6.0])
                    .show(ui, |ui| {
                        ui.label("Endpoint");
                        ui.add(
                            egui::TextEdit::singleline(&mut self.conf.endpoint)
                                .hint_text("https://minio.example.com")
                                .desired_width(360.0),
                        );
                        ui.end_row();

                        ui.label("Region");
                        ui.add(
                            egui::TextEdit::singleline(&mut self.conf.region)
                                .desired_width(160.0),
                        );
                        ui.end_row();

                        ui.label("Access Key");
                        ui.add(
                            egui::TextEdit::singleline(&mut self.conf.access)
                                .desired_width(360.0),
                        );
                        ui.end_row();

                        ui.label("Secret Key");
                        ui.horizontal(|ui| {
                            ui.add(
                                egui::TextEdit::singleline(&mut self.conf.secret)
                                    .password(!self.show_secret)
                                    .desired_width(360.0),
                            );
                            ui.checkbox(&mut self.show_secret, "显示");
                        });
                        ui.end_row();

                        ui.label("Bucket");
                        ui.add(
                            egui::TextEdit::singleline(&mut self.conf.bucket)
                                .desired_width(220.0),
                        );
                        ui.end_row();

                        ui.label("直链前缀");
                        ui.add(
                            egui::TextEdit::singleline(&mut self.conf.public_base)
                                .hint_text("留空 = endpoint/bucket")
                                .desired_width(360.0),
                        );
                        ui.end_row();
                    });

                ui.horizontal(|ui| {
                    if ui.button("保存配置").clicked() {
                        self.save();
                    }
                    if ui.button("连接 / 刷新桶").clicked() {
                        self.connect();
                    }
                    if ui.button("列当前桶").clicked() {
                        self.list();
                    }
                });
            });

        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);
        if self.busy {
            ui.horizontal(|ui| {
                ui.spinner();
                widgets::hint(ui, "请求中…");
            });
        }

        if !self.buckets.is_empty() {
            ui.add_space(6.0);
            ui.horizontal_wrapped(|ui| {
                widgets::hint(ui, "桶：");
                let mut pick: Option<String> = None;
                for b in &self.buckets {
                    if ui
                        .selectable_label(self.conf.bucket == *b, b)
                        .clicked()
                    {
                        pick = Some(b.clone());
                    }
                }
                if let Some(b) = pick {
                    self.conf.bucket = b;
                    self.prefix.clear();
                    self.list();
                }
            });
        }

        if self.conf.bucket.is_empty() {
            return;
        }

        ui.add_space(8.0);
        ui.horizontal(|ui| {
            widgets::hint(ui, &format!("/{}/{}", self.conf.bucket, self.prefix));
            if !self.prefix.is_empty() {
                if ui.small_button("↑ 上一层").clicked() {
                    let mut p = self.prefix.trim_end_matches('/').to_owned();
                    if let Some(i) = p.rfind('/') {
                        p.truncate(i + 1);
                    } else {
                        p.clear();
                    }
                    self.prefix = p;
                    self.list();
                }
            }
            if ui.button("刷新").clicked() {
                self.list();
            }
            if ui.button("上传文件").clicked() {
                self.upload();
            }
        });

        ui.add_space(4.0);
        egui::ScrollArea::vertical()
            .id_salt("s3-list")
            .max_height(380.0)
            .auto_shrink([false, false])
            .show(ui, |ui| {
                let mut enter: Option<String> = None;
                for d in &self.dirs {
                    let name = d
                        .strip_prefix(&self.prefix)
                        .unwrap_or(d)
                        .trim_end_matches('/');
                    if ui
                        .add(egui::Button::new(format!("📁 {name}/")).frame(false))
                        .clicked()
                    {
                        enter = Some(d.clone());
                    }
                }
                if let Some(p) = enter {
                    self.prefix = p;
                    self.list();
                }

                let mut action: Option<(u8, String)> = None;
                for (key, size) in &self.files {
                    let name = key.strip_prefix(&self.prefix).unwrap_or(key);
                    ui.horizontal(|ui| {
                        ui.add_sized(
                            [300.0, 18.0],
                            egui::Label::new(egui::RichText::new(name).size(12.5)),
                        );
                        widgets::hint(ui, &human(*size));
                        if ui.small_button("下载").clicked() {
                            action = Some((0, key.clone()));
                        }
                        if ui.small_button("直链").clicked() {
                            action = Some((1, key.clone()));
                        }
                        if ui.small_button("删除").clicked() {
                            action = Some((2, key.clone()));
                        }
                    });
                }
                if let Some((kind, key)) = action {
                    match kind {
                        0 => self.download(&key),
                        1 => {
                            self.last_url = self.url_of(&key);
                            ui.ctx().copy_text(self.last_url.clone());
                            self.ok = true;
                            self.msg = format!("直链已复制：{}", self.last_url);
                        }
                        _ => self.delete(&key),
                    }
                }
            });

        if !self.last_url.is_empty() {
            ui.add_space(4.0);
            widgets::kv(ui, "直链", &self.last_url);
        }
    }
}

// ---------------- SigV4 + curl ----------------

fn sha256_hex(data: &[u8]) -> String {
    let mut h = Sha256::new();
    h.update(data);
    hex::encode(h.finalize())
}

fn hmac(key: &[u8], data: &str) -> Vec<u8> {
    let mut m = <Hmac<Sha256> as Mac>::new_from_slice(key).expect("hmac key");
    m.update(data.as_bytes());
    m.finalize().into_bytes().to_vec()
}

fn encode_path(path: &str) -> String {
    path.split('/')
        .map(|seg| uri_encode(seg))
        .collect::<Vec<_>>()
        .join("/")
}

fn uri_encode(s: &str) -> String {
    let mut out = String::new();
    for b in s.as_bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(*b as char)
            }
            _ => out.push_str(&format!("%{b:02X}")),
        }
    }
    out
}

fn host_of(endpoint: &str) -> String {
    endpoint
        .trim()
        .trim_end_matches('/')
        .trim_start_matches("https://")
        .trim_start_matches("http://")
        .to_string()
}

/// 发一次签名请求；返回响应体（下载时响应体写进 out_file）
fn request(
    conf: &S3Conf,
    method: &str,
    path: &str,
    query: &[(String, String)],
    upload: Option<&Path>,
    out: Option<&Path>,
) -> Result<Vec<u8>, String> {
    let host = host_of(&conf.endpoint);
    if host.is_empty() {
        return Err("endpoint 没填".into());
    }
    let mut q: Vec<(String, String)> = query.to_vec();
    q.sort_by(|a, b| a.0.cmp(&b.0));
    let canon_query = q
        .iter()
        .map(|(k, v)| format!("{}={}", uri_encode(k), uri_encode(v)))
        .collect::<Vec<_>>()
        .join("&");

    let now = chrono::Utc::now();
    let amz_date = now.format("%Y%m%dT%H%M%SZ").to_string();
    let date = now.format("%Y%m%d").to_string();
    let payload_hash = "UNSIGNED-PAYLOAD";
    let canonical_headers = format!(
        "host:{host}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n"
    );
    let signed_headers = "host;x-amz-content-sha256;x-amz-date";
    let canonical_request = format!(
        "{method}\n{path}\n{canon_query}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    );
    let scope = format!("{date}/{}/s3/aws4_request", conf.region.trim());
    let string_to_sign = format!(
        "AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{}",
        sha256_hex(canonical_request.as_bytes())
    );
    let k_date = hmac(format!("AWS4{}", conf.secret.trim()).as_bytes(), &date);
    let k_region = hmac(&k_date, conf.region.trim());
    let k_service = hmac(&k_region, "s3");
    let k_signing = hmac(&k_service, "aws4_request");
    let signature = hex::encode(hmac(&k_signing, &string_to_sign));
    let auth = format!(
        "AWS4-HMAC-SHA256 Credential={}/{}, SignedHeaders={}, Signature={}",
        conf.access.trim(),
        scope,
        signed_headers,
        signature
    );

    let mut url = format!(
        "{}{}",
        conf.endpoint.trim().trim_end_matches('/'),
        path
    );
    if !canon_query.is_empty() {
        url.push('?');
        url.push_str(&canon_query);
    }

    let mut cmd = std::process::Command::new("curl.exe");
    cmd.arg("-sS")
        .arg("-m")
        .arg("120")
        .arg("-X")
        .arg(method)
        .arg("-H")
        .arg(format!("x-amz-content-sha256: {payload_hash}"))
        .arg("-H")
        .arg(format!("x-amz-date: {amz_date}"))
        .arg("-H")
        .arg(format!("Authorization: {auth}"))
        .arg("-w")
        .arg("\n%{http_code}");
    if let Some(f) = upload {
        cmd.arg("--upload-file").arg(f);
    }
    if let Some(o) = out {
        cmd.arg("-o").arg(o);
    }
    cmd.arg(&url);

    let output = cmd
        .output()
        .map_err(|e| format!("调不到 curl.exe：{e}"))?;
    let mut text = String::from_utf8_lossy(&output.stdout).to_string();
    let code = text
        .rsplit('\n')
        .next()
        .and_then(|s| s.trim().parse::<u16>().ok())
        .unwrap_or(0);
    if let Some(i) = text.rfind('\n') {
        text.truncate(i);
    }
    let stderr = String::from_utf8_lossy(&output.stderr);
    if code == 0 {
        return Err(format!("curl 失败：{stderr}{text}"));
    }
    if !(200..300).contains(&code) {
        let detail = if text.trim().is_empty() {
            stderr.to_string()
        } else {
            text
        };
        return Err(format!("HTTP {code}：{}", first_line(&detail)));
    }
    Ok(output.stdout)
}

fn first_line(s: &str) -> String {
    let line = s.lines().next().unwrap_or("").trim().to_owned();
    if line.is_empty() {
        "无响应内容".to_owned()
    } else {
        line.chars().take(200).collect()
    }
}

// ---------------- 极简 XML 取值 ----------------

fn unescape(s: &str) -> String {
    s.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", "\"")
        .replace("&apos;", "'")
        .replace("&amp;", "&")
}

fn tags(xml: &str, tag: &str) -> Vec<String> {
    let open = format!("<{tag}>");
    let close = format!("</{tag}>");
    let mut out = Vec::new();
    let mut rest = xml;
    while let Some(i) = rest.find(&open) {
        let after = &rest[i + open.len()..];
        let Some(j) = after.find(&close) else { break };
        out.push(unescape(&after[..j]));
        rest = &after[j + close.len()..];
    }
    out
}

fn blocks(xml: &str, tag: &str) -> Vec<String> {
    let open = format!("<{tag}>");
    let close = format!("</{tag}>");
    let mut out = Vec::new();
    let mut rest = xml;
    while let Some(i) = rest.find(&open) {
        let after = &rest[i + open.len()..];
        let Some(j) = after.find(&close) else { break };
        out.push(after[..j].to_owned());
        rest = &after[j + close.len()..];
    }
    out
}

fn prefixes(xml: &str) -> Vec<String> {
    blocks(xml, "CommonPrefixes")
        .into_iter()
        .flat_map(|b| tags(&b, "Prefix"))
        .collect()
}

fn objects(xml: &str) -> Vec<(String, u64)> {
    let keys = tags(xml, "Key");
    let sizes = tags(xml, "Size");
    keys.into_iter()
        .enumerate()
        .map(|(i, k)| {
            let size = sizes
                .get(i)
                .and_then(|s| s.trim().parse::<u64>().ok())
                .unwrap_or(0);
            (k, size)
        })
        .collect()
}

fn human(n: u64) -> String {
    if n >= 1024 * 1024 {
        format!("{:.1} MB", n as f64 / (1024.0 * 1024.0))
    } else if n >= 1024 {
        format!("{:.1} KB", n as f64 / 1024.0)
    } else {
        format!("{n} B")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_request_matches_aws_doc() {
        // AWS 文档里的 GET Object 示例，规范化请求的 sha256 应为 7344ae5b…
        let canon = "GET\n/test.txt\n\nhost:examplebucket.s3.amazonaws.com\nrange:bytes=0-9\nx-amz-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\nx-amz-date:20130524T000000Z\n\nhost;range;x-amz-content-sha256;x-amz-date\ne3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
        assert_eq!(
            sha256_hex(canon.as_bytes()),
            "7344ae5b7ee6c3e7e6b0fe0640412a37625d1fbfff95c48bbb2dc43964946972"
        );
    }

    #[test]
    fn signature_matches_aws_test_suite() {
        // aws-sig-v4-test-suite / get-vanilla 的官方期望签名
        let canon = "GET\n/\n\nhost:example.amazonaws.com\nx-amz-date:20150830T123600Z\n\nhost;x-amz-date\ne3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
        let sts = format!(
            "AWS4-HMAC-SHA256\n20150830T123600Z\n20150830/us-east-1/service/aws4_request\n{}",
            sha256_hex(canon.as_bytes())
        );
        let k = hmac(b"AWS4wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY", "20150830");
        let k = hmac(&k, "us-east-1");
        let k = hmac(&k, "service");
        let k = hmac(&k, "aws4_request");
        assert_eq!(
            hex::encode(hmac(&k, &sts)),
            "5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31"
        );
    }

    #[test]
    fn encode_path_keeps_slashes() {
        assert_eq!(encode_path("a/b c.png"), "a/b%20c.png");
    }

    #[test]
    fn parse_listing() {
        let xml = r#"<ListBucketResult><Name>b</Name><Prefix></Prefix>
        <CommonPrefixes><Prefix>img/</Prefix></CommonPrefixes>
        <Contents><Key>a.txt</Key><Size>12</Size></Contents></ListBucketResult>"#;
        assert_eq!(prefixes(xml), vec!["img/".to_string()]);
        assert_eq!(objects(xml), vec![("a.txt".to_string(), 12u64)]);
    }
}
