use crate::ui::widgets;
use egui::Ui;

struct Entry {
    cat: &'static str,
    title: &'static str,
    cmd: &'static str,
    note: &'static str,
}

const ENTRIES: &[Entry] = &[
    // Git
    Entry { cat: "Git", title: "撤销工作区修改", cmd: "git checkout -- <file>", note: "回到上次提交的状态" },
    Entry { cat: "Git", title: "撤销暂存", cmd: "git reset HEAD <file>", note: "只取消 add，不改文件内容" },
    Entry { cat: "Git", title: "改上一条提交信息", cmd: "git commit --amend -m \"新的说明\"", note: "还没推送时安全" },
    Entry { cat: "Git", title: "把提交挪到新分支", cmd: "git branch <new> && git reset --hard HEAD~1", note: "常用于把误提交拆出去" },
    Entry { cat: "Git", title: "查看某行谁改的", cmd: "git blame -L 10,20 <file>", note: "" },
    Entry { cat: "Git", title: "找回已删除分支", cmd: "git reflog | grep <branch>", note: "拿到 sha 后 git branch <name> <sha>" },
    Entry { cat: "Git", title: "比较分支差异文件", cmd: "git diff --stat main...HEAD", note: "" },
    Entry { cat: "Git", title: "只提交部分改动", cmd: "git add -p", note: "按 hunk 交互选择" },
    Entry { cat: "Git", title: "清理未跟踪文件", cmd: "git clean -fd", note: "先 git clean -nd 预览" },
    Entry { cat: "Git", title: "跨分支拿单个文件", cmd: "git checkout <branch> -- <path>", note: "" },
    Entry { cat: "Git", title: "统计代码量", cmd: "git ls-files | xargs wc -l | tail -1", note: "" },
    Entry { cat: "Git", title: "配置换行符", cmd: "git config core.autocrlf false", note: "Windows 跨平台协作常踩" },
    Entry { cat: "Git", title: "推送新分支", cmd: "git push -u origin <branch>", note: "-u 之后可直接 git push" },
    Entry { cat: "Git", title: "看某次提交改了什么", cmd: "git show --stat <sha>", note: "" },
    // Docker
    Entry { cat: "Docker", title: "进容器", cmd: "docker exec -it <id> sh", note: "有 bash 就用 bash" },
    Entry { cat: "Docker", title: "清理全部无用资源", cmd: "docker system prune -af --volumes", note: "会删未使用镜像/卷，慎用" },
    Entry { cat: "Docker", title: "看容器日志尾部", cmd: "docker logs -f --tail 200 <id>", note: "" },
    Entry { cat: "Docker", title: "查容器 IP", cmd: "docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' <id>", note: "" },
    Entry { cat: "Docker", title: "进容器网络排查", cmd: "docker run --rm -it --net container:<id> nicolaka/netshoot", note: "借用工具集" },
    Entry { cat: "Docker", title: "镜像瘦身看层", cmd: "docker history --no-trunc <image>", note: "" },
    Entry { cat: "Docker", title: "导出导入镜像", cmd: "docker save <img> -o a.tar && docker load -i a.tar", note: "离线搬运" },
    Entry { cat: "Docker", title: "看磁盘占用", cmd: "docker system df -v", note: "" },
    Entry { cat: "Docker", title: "重启全部容器", cmd: "docker restart $(docker ps -q)", note: "" },
    Entry { cat: "Docker", title: "构建指定平台", cmd: "docker buildx build --platform linux/amd64 -t <img> .", note: "M 芯片打 x86 镜像" },
    // K8s
    Entry { cat: "K8s", title: "进 Pod", cmd: "kubectl exec -it <pod> -n <ns> -- sh", note: "" },
    Entry { cat: "K8s", title: "看 Pod 最近事件", cmd: "kubectl describe pod <pod> -n <ns> | tail -30", note: "镜像拉取失败先看这里" },
    Entry { cat: "K8s", title: "重启 Deployment", cmd: "kubectl rollout restart deploy/<name> -n <ns>", note: "" },
    Entry { cat: "K8s", title: "回滚", cmd: "kubectl rollout undo deploy/<name> -n <ns>", note: "" },
    Entry { cat: "K8s", title: "端口转发", cmd: "kubectl port-forward svc/<name> 8080:80 -n <ns>", note: "" },
    Entry { cat: "K8s", title: "按标签删 Pod", cmd: "kubectl delete pod -l app=<app> -n <ns>", note: "让控制器重建" },
    Entry { cat: "K8s", title: "看容器内进程", cmd: "kubectl top pod -n <ns>", note: "需要 metrics-server" },
    Entry { cat: "K8s", title: "拷文件出来", cmd: "kubectl cp <ns>/<pod>:/path ./local", note: "" },
    Entry { cat: "K8s", title: "查所有异常 Pod", cmd: "kubectl get pod -A | grep -v -E 'Running|Completed'", note: "" },
    // Nginx
    Entry { cat: "Nginx", title: "测试配置", cmd: "nginx -t", note: "改完先测再 reload" },
    Entry { cat: "Nginx", title: "平滑重载", cmd: "nginx -s reload", note: "" },
    Entry { cat: "Nginx", title: "反代 WebSocket", cmd: "proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection \"upgrade\";", note: "放在 location 里" },
    Entry { cat: "Nginx", title: "反代保留真实 IP", cmd: "proxy_set_header X-Real-IP $remote_addr; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;", note: "" },
    Entry { cat: "Nginx", title: "大文件上传 413", cmd: "client_max_body_size 100m;", note: "" },
    Entry { cat: "Nginx", title: "看哪个 server 命中", cmd: "curl -I -H 'Host: example.com' http://127.0.0.1", note: "配合 error_log 排查" },
    Entry { cat: "Nginx", title: "屏蔽 favicon 日志", cmd: "location = /favicon.ico { access_log off; log_not_found off; }", note: "" },
    // Linux
    Entry { cat: "Linux", title: "查端口占用", cmd: "ss -lntp | grep :8080", note: "老系统用 netstat -lntp" },
    Entry { cat: "Linux", title: "看进程树", cmd: "ps -ef --forest | grep <name>", note: "" },
    Entry { cat: "Linux", title: "磁盘占用排序", cmd: "du -sh /* 2>/dev/null | sort -rh | head -20", note: "" },
    Entry { cat: "Linux", title: "找大文件", cmd: "find / -xdev -type f -size +500M 2>/dev/null", note: "" },
    Entry { cat: "Linux", title: "跟踪系统调用", cmd: "strace -f -p <pid> -e trace=network", note: "" },
    Entry { cat: "Linux", title: "实时看日志关键词", cmd: "tail -f app.log | grep --line-buffered ERROR", note: "少了 --line-buffered 会卡住" },
    Entry { cat: "Linux", title: "查谁在吃 CPU", cmd: "top -b -o %CPU | head -15", note: "" },
    Entry { cat: "Linux", title: "定时任务列表", cmd: "crontab -l", note: "" },
    Entry { cat: "Linux", title: "改时区", cmd: "timedatectl set-timezone Asia/Shanghai", note: "" },
    Entry { cat: "Linux", title: "解压 tar.gz 到指定目录", cmd: "tar -xzf a.tar.gz -C /opt", note: "" },
    Entry { cat: "Linux", title: "查内存条", cmd: "dmidecode -t memory | grep -E 'Size|Speed'", note: "需要 root" },
    Entry { cat: "Linux", title: "看开机启动项", cmd: "systemctl list-unit-files --state=enabled", note: "" },
    // MySQL
    Entry { cat: "MySQL", title: "看锁等待", cmd: "SELECT * FROM performance_schema.data_locks;", note: "8.0；5.7 用 innodb_locks" },
    Entry { cat: "MySQL", title: "看长事务", cmd: "SELECT * FROM information_schema.innodb_trx ORDER BY trx_started;", note: "" },
    Entry { cat: "MySQL", title: "导出表结构", cmd: "mysqldump -h host -u user -p --no-data db > schema.sql", note: "" },
    Entry { cat: "MySQL", title: "看正在执行的 SQL", cmd: "SELECT id,time,state,info FROM information_schema.processlist WHERE command<>'Sleep';", note: "" },
    Entry { cat: "MySQL", title: "看索引命中", cmd: "EXPLAIN ANALYZE SELECT ...", note: "8.0.18+" },
    Entry { cat: "MySQL", title: "修复自增", cmd: "ALTER TABLE t AUTO_INCREMENT = 1;", note: "先清空表" },
    Entry { cat: "MySQL", title: "看表大小", cmd: "SELECT table_name, ROUND(data_length/1024/1024,1) mb FROM information_schema.tables WHERE table_schema='db' ORDER BY data_length DESC;", note: "" },
    // Redis
    Entry { cat: "Redis", title: "看大 key", cmd: "redis-cli --bigkeys", note: "生产低峰执行" },
    Entry { cat: "Redis", title: "看慢日志", cmd: "redis-cli slowlog get 10", note: "" },
    Entry { cat: "Redis", title: "查 key 数量", cmd: "redis-cli dbsize", note: "" },
    Entry { cat: "Redis", title: "模糊删 key", cmd: "redis-cli --scan --pattern 'user:*' | xargs -L 100 redis-cli del", note: "别用 keys *" },
    Entry { cat: "Redis", title: "看内存分布", cmd: "redis-cli info memory", note: "" },
    // Java / 构建
    Entry { cat: "Java", title: "看线程栈", cmd: "jstack <pid> > stack.txt", note: "连打 3 次比对" },
    Entry { cat: "Java", title: "看堆对象", cmd: "jmap -histo:live <pid> | head -30", note: "" },
    Entry { cat: "Java", title: "导出堆", cmd: "jmap -dump:live,format=b,file=heap.hprof <pid>", note: "" },
    Entry { cat: "Java", title: "看 GC", cmd: "jstat -gcutil <pid> 1000 10", note: "" },
    Entry { cat: "Java", title: "Maven 跳过测试打包", cmd: "mvn -T 1C clean package -DskipTests", note: "" },
    Entry { cat: "Java", title: "看依赖树冲突", cmd: "mvn dependency:tree -Dincludes=org.slf4j", note: "" },
    Entry { cat: "Java", title: "Gradle 看依赖", cmd: "./gradlew dependencies --configuration runtimeClasspath", note: "" },
    Entry { cat: "Java", title: "查类从哪个 jar 来", cmd: "mvn dependency:tree -Dverbose | grep <artifactId>", note: "" },
    // 网络 / HTTP
    Entry { cat: "网络", title: "看响应头", cmd: "curl -I https://example.com", note: "" },
    Entry { cat: "网络", title: "带身体看全过程", cmd: "curl -v -X POST -d '{\"a\":1}' -H 'Content-Type: application/json' url", note: "" },
    Entry { cat: "网络", title: "忽略证书", cmd: "curl -k https://ip:port", note: "自签证书调试" },
    Entry { cat: "网络", title: "指定网卡/源 IP", cmd: "curl --interface 192.168.1.10 url", note: "" },
    Entry { cat: "网络", title: "查 DNS 解析路径", cmd: "nslookup -debug example.com", note: "" },
    Entry { cat: "网络", title: "测端口通不通", cmd: "Test-NetConnection host -Port 443", note: "PowerShell 版；Linux 用 nc -vz" },
    Entry { cat: "网络", title: "看路由", cmd: "tracert -d example.com", note: "" },
    // ADB
    Entry { cat: "ADB", title: "看设备", cmd: "adb devices -l", note: "" },
    Entry { cat: "ADB", title: "装 APK", cmd: "adb install -r app.apk", note: "-r 覆盖安装" },
    Entry { cat: "ADB", title: "截屏到电脑", cmd: "adb exec-out screencap -p > screen.png", note: "exec-out 避免换行破坏" },
    Entry { cat: "ADB", title: "录屏", cmd: "adb shell screenrecord /sdcard/a.mp4", note: "Ctrl+C 停止后 pull" },
    Entry { cat: "ADB", title: "看当前 Activity", cmd: "adb shell dumpsys activity activities | findstr mResumedActivity", note: "Linux 用 grep" },
    Entry { cat: "ADB", title: "无线连接", cmd: "adb connect 192.168.1.20:5555", note: "先 adb tcpip 5555" },
    Entry { cat: "ADB", title: "清应用数据", cmd: "adb shell pm clear <package>", note: "" },
    Entry { cat: "ADB", title: "抓日志到文件", cmd: "adb logcat -v time > log.txt", note: "" },
];

pub struct CheatTool {
    search: String,
    copied: String,
}

impl Default for CheatTool {
    fn default() -> Self {
        Self {
            search: String::new(),
            copied: String::new(),
        }
    }
}

impl CheatTool {
    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.search)
                    .hint_text("搜：git / docker / 锁 / 端口 / adb")
                    .desired_width(320.0),
            );
            if ui.button("清空").clicked() {
                self.search.clear();
            }
            if !self.copied.is_empty() {
                widgets::hint(ui, &format!("已复制：{}", self.copied));
            }
        });
        ui.add_space(6.0);

        let q = self.search.trim().to_lowercase();
        let hit = |e: &Entry| {
            q.is_empty()
                || e.title.to_lowercase().contains(&q)
                || e.cmd.to_lowercase().contains(&q)
                || e.cat.to_lowercase().contains(&q)
                || e.note.to_lowercase().contains(&q)
        };

        egui::ScrollArea::vertical()
            .id_salt("cheat-list")
            .auto_shrink([false, false])
            .show(ui, |ui| {
                let mut last_cat = "";
                for e in ENTRIES.iter().filter(|e| hit(e)) {
                    if e.cat != last_cat {
                        widgets::section(ui, e.cat);
                        last_cat = e.cat;
                    }
                    ui.horizontal(|ui| {
                        ui.add_sized(
                            [150.0, 18.0],
                            egui::Label::new(egui::RichText::new(e.title).size(12.0)),
                        );
                        let cmd_label = egui::RichText::new(e.cmd)
                            .monospace()
                            .size(12.5)
                            .color(ui.visuals().hyperlink_color);
                        if ui
                            .add(egui::Label::new(cmd_label).sense(egui::Sense::click()))
                            .on_hover_text(if e.note.is_empty() {
                                "点击复制"
                            } else {
                                e.note
                            })
                            .clicked()
                        {
                            ui.ctx().copy_text(e.cmd.to_owned());
                            self.copied = e.cmd.to_owned();
                        }
                    });
                    if !e.note.is_empty() {
                        ui.horizontal(|ui| {
                            ui.add_space(150.0);
                            ui.label(
                                egui::RichText::new(e.note)
                                    .size(11.0)
                                    .color(egui::Color32::from_gray(140)),
                            );
                        });
                    }
                }
            });
    }
}
