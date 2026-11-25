# Giữ Windows không tự ngủ/ngủ đông trong giờ giao dịch để bộ ghi WebSocket (Docker) không bị dừng giữa phiên.
# KHÔNG đổi cài đặt nguồn: chỉ báo "đang bận" qua SetThreadExecutionState; thoát lúc -Until thì mọi thứ như cũ.
# Không chặn được: gập máy, bấm nút nguồn, hết pin, tắt máy. Chạy pin thì nên cắm sạc.
#
# Giữ cả MÀN HÌNH sáng (ES_DISPLAY_REQUIRED): máy này dùng Modern Standby, màn hình tự tắt là cả máy vào standby,
# Docker bị treo. 13/11/2026 chỉ có ES_SYSTEM_REQUIRED vẫn mất 11:41–12:51 và 14:32–14:42. Có thể giảm độ sáng.
#
#   powershell -ExecutionPolicy Bypass -File scripts\keep_awake.ps1                 # tới 15:10 hôm nay
#   powershell -ExecutionPolicy Bypass -File scripts\keep_awake.ps1 -Until 15:30
param([string]$Until = "15:10")

Add-Type -Namespace Win32 -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")]
public static extern uint SetThreadExecutionState(uint esFlags);
'@
$ES_CONTINUOUS = [uint32]"0x80000000"
$ES_SYSTEM_REQUIRED = [uint32]"0x00000001"
$ES_DISPLAY_REQUIRED = [uint32]"0x00000002"

$end = [datetime]::ParseExact($Until, "HH:mm", $null)
$log = Join-Path $PSScriptRoot "..\data\raw\keep_awake.log"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
"$(Get-Date -Format s) giữ máy thức tới $($end.ToString('HH:mm'))" | Add-Content $log -Encoding utf8
try {
    while ((Get-Date) -lt $end) {
        [void][Win32.Power]::SetThreadExecutionState($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED -bor $ES_DISPLAY_REQUIRED)
        Start-Sleep -Seconds 60
    }
} finally {
    [void][Win32.Power]::SetThreadExecutionState($ES_CONTINUOUS)  # trả lại bình thường
    "$(Get-Date -Format s) kết thúc" | Add-Content $log -Encoding utf8
}
