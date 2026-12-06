# PowerShell script to check payment error logs
# Usage: .\check_payment_logs.ps1

$logDir = "d:\Github_Repos\TicketFlow\logs"

Write-Host "=" -NoNewline -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "PAYMENT ERROR LOG CHECKER" -ForegroundColor Yellow
Write-Host "=" -NoNewline -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host ""

# Check if logs directory exists
if (-not (Test-Path $logDir)) {
    Write-Host "⚠️  Logs directory not found: $logDir" -ForegroundColor Red
    Write-Host "Logs are only shown in the terminal where Django is running." -ForegroundColor Yellow
    exit
}

# Check error log
$errorLog = "$logDir\errors.log"
if (Test-Path $errorLog) {
    Write-Host "📋 Recent Payment Errors (from errors.log):" -ForegroundColor Green
    Write-Host "-" * 60
    Get-Content $errorLog -Tail 100 | Select-String -Pattern "payment|Razorpay|reconcil" -Context 2,2
    Write-Host ""
} else {
    Write-Host "No errors.log file found." -ForegroundColor Yellow
}

# Check main log
$mainLog = "$logDir\ticketflow.log"
if (Test-Path $mainLog) {
    Write-Host "📋 Recent Payment Activity (from ticketflow.log):" -ForegroundColor Green
    Write-Host "-" * 60
    Get-Content $mainLog -Tail 200 | Select-String -Pattern "payment.*booking|Razorpay|create.*order" -Context 1,1 | Select-Object -Last 20
    Write-Host ""
} else {
    Write-Host "No ticketflow.log file found." -ForegroundColor Yellow
}

Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host "✅ Log check complete!" -ForegroundColor Green
Write-Host ""
Write-Host "💡 Tips:" -ForegroundColor Yellow
Write-Host "  - Look for 'ERROR' or 'Razorpay' in the output above"
Write-Host "  - Check the terminal where Django is running for real-time logs"
Write-Host "  - Run: Get-Content logs\errors.log -Tail 50 -Wait"
Write-Host "    to watch errors in real-time"
