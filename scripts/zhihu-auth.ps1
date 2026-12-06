# 在本机安全地设置知乎 Access Secret。
# Secret 通过 Read-Host -AsSecureString 读取，不显示、不写入 shell 历史或本仓库。
# 官方 CLI 会把凭证写入 Windows 安全凭证库（Credential Manager）。
#
# 用法：
#   .\scripts\zhihu-auth.ps1              # 首次设置；已配置时只显示状态
#   .\scripts\zhihu-auth.ps1 -Verify      # 已配置则直接验证；未配置则先设置再验证
#   .\scripts\zhihu-auth.ps1 -Reset       # 强制替换已有 Secret
#   .\scripts\zhihu-auth.ps1 -Reset -Verify

[CmdletBinding()]
param(
    [switch]$Verify,
    [switch]$Reset
)

$ErrorActionPreference = "Stop"
$cli = Join-Path $env:LOCALAPPDATA "ZhihuCLI\current\zhihu-cli.exe"

if (-not (Test-Path $cli -PathType Leaf)) {
    Write-Error "未找到 zhihu-cli。请先运行安装脚本：$env:USERPROFILE\.config\opencode\skills\zhihu\scripts\setup.ps1"
    exit 1
}

$authStatus = $null
try {
    $authStatus = & $cli auth status 2>$null | ConvertFrom-Json
}
catch {
    $authStatus = $null
}
$authConfigured = $false
$masked = ""
if ($authStatus) {
    $authConfigured = ($authStatus.keychain -eq "available") -or ($authStatus.environment_set -eq $true)
    $masked = [string]$authStatus.masked
}

if ($authConfigured -and -not $Reset) {
    Write-Host "检测到已配置的知乎凭证（$masked），跳过 Secret 输入。" -ForegroundColor Green
    Write-Host "如需替换为新的 Secret，请使用：.\scripts\zhihu-auth.ps1 -Reset"
}
else {
    Write-Host "即将设置知乎 Access Secret。" -ForegroundColor Cyan
    Write-Host "输入内容不会显示，也不会写入本仓库或 PowerShell 历史。"
    Write-Host "请只在你自己确认的知乎开放平台页面获取 Secret，不要粘贴到聊天、截图或代码中。"
    Write-Host ""

    $secure = Read-Host "Access Secret" -AsSecureString
    if ($secure.Length -eq 0) {
        Write-Error "Secret 为空，已取消。"
        exit 1
    }

    $bstr = [IntPtr]::Zero
    $plain = $null
    try {
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
        if ([string]::IsNullOrWhiteSpace($plain)) {
            throw "Secret 为空。"
        }

        $plain | & $cli auth set --secret-stdin
        $setExitCode = $LASTEXITCODE
        if ($setExitCode -ne 0) {
            # 官方 CLI 可能已经写入凭据但返回验证错误；先安全地复查一次，
            # 避免把已经可用的凭证误判为失败。复查仍失败才报错。
            Write-Warning "auth set 返回失败（退出码 $setExitCode），正在复查凭证是否实际可用…"
            & $cli auth status --verify
            if ($LASTEXITCODE -ne 0) {
                throw "zhihu-cli 凭证验证失败；请确认 Access Secret 正确、未过期，并检查系统时间。"
            }
            Write-Host "复查通过：凭证已可用。" -ForegroundColor Yellow
        }
        else {
            Write-Host "凭证已写入系统安全凭证库。" -ForegroundColor Green
        }
    }
    finally {
        if ($bstr -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        }
        $plain = $null
        $secure = $null
    }
}

Write-Host ""
& $cli auth status

if ($Verify) {
    Write-Host ""
    Write-Host "接下来会在线验证凭证并读取一条本人内容用于验收，可能消耗少量开放 API 额度。" -ForegroundColor Yellow
    $confirm = Read-Host "输入 YES 继续，其他任意内容取消"
    if ($confirm -ne "YES") {
        Write-Host "已取消在线验证。"
        exit 0
    }

    & $cli auth status --verify
    if ($LASTEXITCODE -ne 0) {
        Write-Error "在线验证失败，退出码 $LASTEXITCODE。"
        exit $LASTEXITCODE
    }

    $contentRaw = & $cli me contents --type all --limit 1 2>$null
    $contentExit = $LASTEXITCODE
    if ($contentExit -ne 0) {
        Write-Error "最小内容读取失败，退出码 $contentExit。"
        exit $contentExit
    }

    $itemCount = 0
    try {
        $content = $contentRaw | ConvertFrom-Json
        if ($content.Data.Items) {
            $itemCount = @($content.Data.Items).Count
        }
    }
    catch {
        # 只报告命令成功；不在终端展开标题、摘要或正文。
    }
    Write-Host "本人内容读取成功：$itemCount 条（标题和摘要不在此处展开）。" -ForegroundColor Green
    Write-Host ""
    Write-Host "初始化验证完成。" -ForegroundColor Green
}
else {
    Write-Host ""
    Write-Host "如需在线验证，请重新运行：.\scripts\zhihu-auth.ps1 -Verify"
}
