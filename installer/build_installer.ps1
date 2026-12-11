# 一键构建：PyInstaller 打包 -> NSIS 生成安装包
# 用法（在项目根目录）：powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1
# 说明：每次构建写入 build_tmp\Voltix-<时间戳>，不会改动 dist 里已有的产物。

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

$version = (Select-String -Path 'voltix\__init__.py' -Pattern '__version__\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "==> Voltix $version" -ForegroundColor Cyan

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$buildRoot = Join-Path $root 'build_tmp'
New-Item -ItemType Directory -Force -Path $buildRoot | Out-Null
$distPath = Join-Path $buildRoot "Voltix-$stamp"
$workPath = Join-Path $buildRoot "work-$stamp"

# 0. 找到装有 PySide6 / winrt / hidapi 的 Python（本机可能装了多个版本）
function Test-PyDeps([string]$exe) {
  $prev = $ErrorActionPreference
  $ok = $false
  $ErrorActionPreference = 'SilentlyContinue'
  try {
    & $exe -c "import PySide6, winrt, hid" 2>&1 | Out-Null
    $ok = ($LASTEXITCODE -eq 0)
  } finally {
    $ErrorActionPreference = $prev
  }
  return $ok
}

$py = $env:VOLTIX_PYTHON
if ($py -and (Test-Path $py)) {
  if (-not (Test-PyDeps $py)) { throw "VOLTIX_PYTHON 指向的 Python 缺少 PySide6 / winrt / hidapi" }
} else {
  $py = $null
  $cands = @()
  $cands += Get-Command python -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source }
  foreach ($dir in @("$env:LOCALAPPDATA\Programs\Python", "$env:USERPROFILE\.workbuddy\binaries\python\versions", 'C:\Python313', 'C:\Python312')) {
    if (-not (Test-Path $dir)) { continue }
    $cands += Join-Path $dir 'python.exe'
    Get-ChildItem -Path $dir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
      $cands += Join-Path $_.FullName 'python.exe'
    }
  }
  foreach ($cand in ($cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique)) {
    if (Test-PyDeps $cand) { $py = $cand; break }
  }
  if (-not $py) { throw "没有找到装有 PySide6 / winrt / hidapi 的 Python，请先运行 安装依赖.bat，或设置环境变量 VOLTIX_PYTHON 指向该解释器" }
}
Write-Host "==> Python: $py" -ForegroundColor DarkGray

# 关掉可能占用文件的旧进程
Get-Process -Name 'Voltix' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 600

# 1. 依赖
& $py -m pip install --quiet --disable-pip-version-check pyinstaller
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 安装失败" }

# 2. 打包主程序（输出到独立目录，避免覆盖或删除已有 dist）
Write-Host "==> 打包主程序" -ForegroundColor Cyan
$iconPath = Join-Path $root 'assets\voltix.ico'

# 2.1 生成 exe 版本资源，让「属性 → 详细信息」里能看到产品名与版本
$parts = ($version -split '\.') + @('0', '0', '0', '0')
$v1, $v2, $v3, $v4 = [int]$parts[0], [int]$parts[1], [int]$parts[2], [int]$parts[3]
$verFile = Join-Path $buildRoot 'version_info.txt'
$verBody = @"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($v1, $v2, $v3, $v4),
    prodvers=($v1, $v2, $v3, $v4),
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404B0', [
        StringStruct('CompanyName', 'Voltix'),
        StringStruct('FileDescription', 'Voltix 外设电量管家'),
        StringStruct('FileVersion', '${version}.0'),
        StringStruct('InternalName', 'Voltix'),
        StringStruct('LegalCopyright', 'Copyright (C) 2026 Voltix'),
        StringStruct('OriginalFilename', 'Voltix.exe'),
        StringStruct('ProductName', 'Voltix 外设电量管家'),
        StringStruct('ProductVersion', '${version}.0')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"@
[IO.File]::WriteAllText($verFile, $verBody, [Text.UTF8Encoding]::new($false))

$pyiArgs = @(
  '--noconfirm', '--clean', '--windowed', '--onedir', '--name', 'Voltix',
  '--icon', $iconPath,
  '--version-file', $verFile,
  '--collect-all', 'winrt',
  '--hidden-import', 'hid',
  '--exclude-module', 'PySide6.QtQml',
  '--exclude-module', 'PySide6.QtQuick',
  '--exclude-module', 'PySide6.Qt3DCore',
  '--exclude-module', 'PySide6.QtWebEngineCore',
  '--distpath', $distPath,
  '--workpath', $workPath,
  '--specpath', $buildRoot,
  'run.pyw'
)
& $py -m PyInstaller @pyiArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败" }
$appDir = Join-Path $distPath 'Voltix'
if (-not (Test-Path (Join-Path $appDir 'Voltix.exe'))) { throw "没有找到 $appDir\Voltix.exe" }

# 3. 生成安装向导侧边图，并给 NSIS 脚本补 UTF-8 BOM（NSIS 只有见到 BOM 才按 UTF-8 解析中文）
& $py 'installer\make_wizard_bmp.py'
if ($LASTEXITCODE -ne 0) { throw "生成安装向导位图失败" }
foreach ($f in @('installer\LICENSE.txt', 'installer\Voltix.nsi')) {
  $full = (Resolve-Path $f).Path
  $text = [IO.File]::ReadAllText($full, [Text.UTF8Encoding]::new($false))
  [IO.File]::WriteAllText($full, $text, [Text.UTF8Encoding]::new($true))
}

# 4. 编译安装包（NSIS 不会自动创建输出目录）
New-Item -ItemType Directory -Force -Path (Join-Path $root 'dist') | Out-Null
$makensis = 'C:\Program Files (x86)\NSIS\makensis.exe'
if (-not (Test-Path $makensis)) { $makensis = (Get-Command makensis.exe -ErrorAction Stop).Source }
Write-Host "==> 生成安装包" -ForegroundColor Cyan
$distArg = '/DDIST_DIR="' + $appDir + '"'
& $makensis "/DAPP_VERSION=$version" $distArg 'installer\Voltix.nsi'
if ($LASTEXITCODE -ne 0) { throw "NSIS 编译失败" }

$setup = "dist\Voltix-Setup-$version.exe"
if (-not (Test-Path $setup)) { throw "没有找到 $setup" }
$size = [math]::Round((Get-Item $setup).Length / 1MB, 1)
Write-Host ""
Write-Host "==> 完成：$setup ($size MB)" -ForegroundColor Green
