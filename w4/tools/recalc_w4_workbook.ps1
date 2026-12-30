# Recalculate the W4 workbook through Excel COM and copy it back.
# ASCII-only source because Windows PowerShell 5.1 needs a BOM for UTF-8 literals.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$resultDir = Join-Path $root 'w4\results'
$src = (Get-ChildItem -LiteralPath $resultDir -Filter 'W4_*.xlsx' | Select-Object -First 1).FullName
if (-not $src) { throw 'W4 workbook not found' }
$tmp = Join-Path $env:TEMP 'w4_eval_recalc.xlsx'
Copy-Item -LiteralPath $src -Destination $tmp -Force
$excel = $null
$wb = $null
try {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $wb = $excel.Workbooks.Open($tmp)
    $wb.Application.CalculateFull()
    $wb.Save()
    $wb.Close($true)
    $wb = $null
    $excel.Quit()
    $excel = $null
} finally {
    if ($wb) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($excel) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel) }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
Copy-Item -LiteralPath $tmp -Destination $src -Force
Remove-Item -LiteralPath $tmp -Force
Write-Output "RECALCULATED $src"
