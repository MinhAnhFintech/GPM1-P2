# Bật Foreign Flow Radar: chạy tự động khi mở thư mục dự án trong VS Code (.vscode/tasks.json), hoặc chạy tay:
#   powershell -ExecutionPolicy Bypass -File scripts\start.ps1
#
# 1. Mở Docker Desktop nếu đang tắt, chờ sẵn sàng (tối đa 3 phút).
# 2. docker compose up -d --no-recreate: CHỈ bật dịch vụ đang tắt, KHÔNG khởi động lại bộ ghi đang chạy
#    (khởi động lại giữa phiên sẽ mất vài giây dữ liệu). Sau khi sửa code: docker compose up -d --build.
# 3. Chỉ khi có -KeepAwake: ngày thường trước 15:10 giữ máy không tự ngủ (scripts\keep_awake.ps1).
# 4. In trạng thái hệ thống. Tác vụ ngày (`daily`) tự chạy bù số cuối ngày còn thiếu ngay khi container lên.
param([switch]$KeepAwake)
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Test-Docker {
    docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

if (-not (Test-Docker)) {
    $exe = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $exe)) {
        Write-Host "Không tìm thấy Docker Desktop ($exe). Cài Docker Desktop rồi chạy lại." -ForegroundColor Red
        exit 1
    }
    Write-Host "Đang mở Docker Desktop..."
    Start-Process $exe
    $deadline = (Get-Date).AddMinutes(3)
    while (-not (Test-Docker)) {
        if ((Get-Date) -gt $deadline) {
            Write-Host "Docker chưa sẵn sàng sau 3 phút. Mở Docker Desktop thủ công rồi chạy lại." -ForegroundColor Red
            exit 1
        }
        Start-Sleep -Seconds 5
    }
}
Write-Host "Docker: sẵn sàng"

if (-not (Test-Path (Join-Path $root ".env"))) {
    Write-Host "Thiếu file .env: copy .env.example .env rồi điền SSI_API_KEY, SSI_API_SECRET." -ForegroundColor Red
    exit 1
}
docker compose up -d --no-recreate 2>&1 | Where-Object { $_ -match "Started|Created|Error|error" } | ForEach-Object { "  $_" }

# Giữ máy thức tới 15:10 chỉ khi được yêu cầu (-KeepAwake): dữ liệu trong phiên là tuỳ chọn (17/11/2026), không bắt
# máy phải thức cả phiên (giữ màn hình sáng làm hao pin nhanh). Muốn ghi trọn phiên hôm nay:
#   powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -KeepAwake
$now = Get-Date
$tradingDay = @("Saturday", "Sunday") -notcontains $now.DayOfWeek.ToString()
if ($KeepAwake -and $tradingDay -and $now.TimeOfDay -lt [TimeSpan]"15:10") {
    $running = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
        Where-Object { $_.CommandLine -like "*keep_awake.ps1*" }
    if ($running) {
        Write-Host "Giữ máy thức: đang chạy (tới 15:10)"
    } else {
        Start-Process powershell.exe -WindowStyle Hidden -ArgumentList @(
            "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
            "-File", (Join-Path $root "scripts\keep_awake.ps1"))
        Write-Host "Giữ máy thức: đã bật tới 15:10 (nhớ cắm sạc, không gập máy)"
    }
}

$health = $null
for ($i = 0; $i -lt 6 -and -not $health; $i++) {
    try { $health = Invoke-RestMethod "http://localhost:8001/health" -TimeoutSec 10 } catch { Start-Sleep -Seconds 5 }
}
if ($health) {
    $ws = if (-not $health.ws_connected) { "chưa kết nối (tuỳ chọn; xem: docker compose logs recorder)" }
          elseif ($health.room_stale) { "kết nối nhưng không nhận bản tin (tuỳ chọn)" }
          else { "đã kết nối (trong giờ khớp lệnh sẽ ghi mỗi phút)" }
    $daily = if ($health.daily_stale) { "đang chạy bù tới phiên $($health.expected_daily_date)" } else { "đủ" }
    Write-Host "Số cuối ngày mới nhất: $($health.last_daily_date) ($daily) · bộ ghi trong phiên: $ws · trạng thái: $($health.status)"
} else {
    Write-Host "API chưa phản hồi, có thể đang khởi động. Kiểm tra: docker compose ps" -ForegroundColor Yellow
}
Write-Host "Dashboard: http://localhost:8502"
