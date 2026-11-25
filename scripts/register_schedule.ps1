# Đăng ký Windows Task Scheduler để tự bật hệ thống, KHÔNG cần mở VS Code.
#   powershell -ExecutionPolicy Bypass -File scripts\register_schedule.ps1               # mặc định: khi đăng nhập
#   powershell -ExecutionPolicy Bypass -File scripts\register_schedule.ps1 -WakeAt0830   # thêm: 08:30 thứ 2–6, đánh thức máy
#   powershell -ExecutionPolicy Bypass -File scripts\register_schedule.ps1 -Remove       # gỡ
#
# Task "Foreign Flow Radar - bat phien" chạy scripts\start.ps1 khi đăng nhập Windows: bật Docker, tác vụ ngày tự
# chạy bù số cuối ngày còn thiếu. Máy bật lúc nào cũng được (17/11/2026: dữ liệu trong phiên là tuỳ chọn).
# -WakeAt0830 (cách cũ): thêm lịch 08:30 thứ 2–6 đánh thức máy + giữ máy thức tới 15:10 để ghi trọn phiên; chỉ đánh
# thức được khi cắm sạc (wake timer khi chạy pin thường bị tắt). Nhật ký: data\start.log.
# Không cần quyền admin: task chạy dưới tài khoản hiện tại, chỉ khi đã đăng nhập.
param([switch]$Remove, [switch]$WakeAt0830)

$name = "Foreign Flow Radar - bat phien"
$root = Split-Path $PSScriptRoot -Parent

if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Đã gỡ task '$name'."
    exit 0
}

$start = Join-Path $root "scripts\start.ps1"
$log = Join-Path $root "data\start.log"
New-Item -ItemType Directory -Force (Join-Path $root "data") | Out-Null

$keep = if ($WakeAt0830) { " -KeepAwake" } else { "" }
$action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $root -Argument (
    "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command " +
    "`"& '$start'$keep *> '$log'`"")
$triggers = @((New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"))
if ($WakeAt0830) {
    $triggers += New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At "08:30"
}
$settings = New-ScheduledTaskSettingsSet -WakeToRun:$WakeAt0830 -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings `
    -Principal $principal -Description "Bật Docker + bộ ghi phiên Foreign Flow Radar ($root)" -Force | Out-Null

$info = Get-ScheduledTaskInfo -TaskName $name
Write-Host "Đã đăng ký task '$name'. Lần chạy tới: $($info.NextRunTime)"
