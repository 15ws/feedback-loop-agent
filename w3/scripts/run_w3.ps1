param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CliArgs
)

# FeedbackLoop W3 CLI launcher.
# Example:
#   .\w3\scripts\run_w3.ps1 status
#   .\w3\scripts\run_w3.ps1 run --dataset eval --now 2026-12-19T09:00:00+08:00

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $projectRoot

$python = $env:W3_PYTHON
if (-not $python) {
    $python = 'python'
}
if (-not (Get-Command $python -ErrorAction SilentlyContinue) -and -not (Test-Path -LiteralPath $python)) {
    throw "找不到 Python：$python。请设置 W3_PYTHON 指向 Python 3.10+。"
}

$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& $python -X utf8 -m w3.feedback_ops.cli @CliArgs
exit $LASTEXITCODE
