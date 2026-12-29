param(
    [string]$Url = "http://localhost:30080/api/info",
    [int]$Seconds = 60,
    [int]$Jobs = 6
)
Write-Host "Pornesc load test pe $Url timp de $Seconds secunde cu $Jobs job-uri paralele..."
$endTime = (Get-Date).AddSeconds($Seconds)
1..$Jobs | ForEach-Object {
    Start-Job -ScriptBlock {
        param($u, $end)
        while ((Get-Date) -lt $end) {
            try { Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 2 | Out-Null } catch {}
        }
    } -ArgumentList $Url, $endTime
} | Wait-Job | Receive-Job | Out-Null
Write-Host "Load test finalizat."