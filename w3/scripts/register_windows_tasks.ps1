param(
    [switch]$DryRun,
    [switch]$Unregister
)

# Optional Windows Task Scheduler registration for the daily 09:30 / 17:30 reminders.
# This script is NOT run by the W3 demo. It only creates tasks that call run_w3.ps1 remind.
# Run from a normal PowerShell for the current user. If access is denied, use an elevated
# PowerShell for this one-time registration.

$ErrorActionPreference = 'Stop'
$wrapper = Join-Path $PSScriptRoot 'run_w3.ps1'
if (-not (Test-Path -LiteralPath $wrapper)) { throw "未找到启动脚本：$wrapper" }

$tasks = @(
    @{ Name = 'FeedbackLoop-W3-0930'; At = '09:30' },
    @{ Name = 'FeedbackLoop-W3-1730'; At = '17:30' }
)

if ($Unregister) {
    foreach ($t in $tasks) {
        if ($DryRun) {
            Write-Output "[DryRun] Unregister-ScheduledTask -TaskName '$($t.Name)'"
        } else {
            Unregister-ScheduledTask -TaskName $t.Name -Confirm:$false -ErrorAction SilentlyContinue
            Write-Output "已移除（若存在）：$($t.Name)"
        }
    }
    exit 0
}

foreach ($t in $tasks) {
    $argument = "-NoProfile -ExecutionPolicy Bypass -File `"$wrapper`" remind"
    if ($DryRun) {
        Write-Output "[DryRun] 每日 $($t.At) 创建计划任务 $($t.Name)：powershell.exe $argument"
        continue
    }
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argument
    $trigger = New-ScheduledTaskTrigger -Daily -At $t.At
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $t.Name -Action $action -Trigger $trigger -Settings $settings `
        -Description 'FeedbackLoop W3：提醒待处理 / 处理中的反馈（读取 w3/.env）' -Force | Out-Null
    Write-Output "已注册：$($t.Name)（每日 $($t.At)）"
}
Write-Output '提示：任务使用 w3/.env（或系统环境变量）。注册后先手动运行一次 remind 核查配置。'
