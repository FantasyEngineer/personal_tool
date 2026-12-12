# 一键构建（Windows / x86_64-pc-windows-gnu）
# 本机用 gnu 工具链（没装 MSVC），需要 mingw 的 as/ld/dlltool 在 PATH 里。
param([switch]$Debug)

$ErrorActionPreference = "Stop"
$env:Path = "$env:USERPROFILE\.cargo\bin;C:\Users\hou\qoder\.mingw-bin\mingw64\bin;$env:Path"

Set-Location $PSScriptRoot
if ($Debug) {
    cargo build
    $exe = ".\target\debug\toolbox-rs.exe"
} else {
    cargo build --release
    $exe = ".\target\release\toolbox-rs.exe"
}

if (Test-Path $exe) {
    $mb = (Get-Item $exe).Length / 1MB
    Write-Host ("OK -> {0}  ({1:N1} MB)" -f (Resolve-Path $exe), $mb) -ForegroundColor Green
} else {
    Write-Host "构建失败：找不到 $exe" -ForegroundColor Red
    exit 1
}