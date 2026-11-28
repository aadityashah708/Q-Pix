param(
    [string]$Csv = (Join-Path $PSScriptRoot "../leads/sample-leads.csv"),
    [int]$Start = 1,
    [int]$Count = 1,
    [int]$DelayMin = 25,
    [int]$DelayMax = 45,
    [switch]$Confirm
)
Add-Type -AssemblyName System.Windows.Forms
$ErrorActionPreference = "Stop"
$scriptRoot = $PSScriptRoot
$projectRoot = Resolve-Path (Join-Path $scriptRoot "..")
$log = Join-Path $projectRoot "leads/sent-log.txt"
$shots = Join-Path $projectRoot "shots"

# Safety: require explicit confirmation for bulk sends
if (-not $Confirm) {
    write-output ""
    write-output "=== WhatsApp Send (DRY RUN / Confirmation required) ==="
    write-output "CSV: $Csv"
    write-output "Targets: $Start..$Count"
    write-output ""
    write-output "WARNING: This automates WhatsApp Desktop and sends real messages to real phone numbers."
    write-output "Only use with consented recipients. WhatsApp may ban accounts for bulk unsolicited messaging."
    write-output ""
    write-output "To actually send, re-run with -Confirm switch."
    write-output "Example: .\whatsapp-send.ps1 -Start 1 -Count 5 -Confirm"
    write-output ""
    exit 0
}

$rows = Import-Csv $Csv
if (-not $rows) { write-output "No rows found in CSV."; exit 1 }
$end = $Start + $Count - 1
if ($end -gt $rows.Count) { $end = $rows.Count }

write-output ""
write-output "=== WhatsApp send session: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
write-output "Targets: $Start..$end of $($rows.Count)"
write-output "Pacing: $DelayMin-$DelayMax s between sends"
write-output ""

for ($i = $Start - 1; $i -lt $end; $i++) {
    $r = $rows[$i]
    $num = ($r.Phone -replace "[^0-9]", "")
    if ($num.Length -eq 10) { $num = "1$num" }
    $msg = $r.Draft_Message
    $entry = "$((Get-Date -Format 'HH:mm:ss')) | $($r.Business) | $num"
    try {
        # Focus WhatsApp window
        $proc = Get-Process | Where-Object { $_.MainWindowTitle -like "*WhatsApp*" -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
        if (-not $proc) { throw "WhatsApp window not found. Open WhatsApp Desktop and log in." }
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class FocusEx {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
"@
        [FocusEx]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
        Start-Sleep -Milliseconds 600

        # New chat
        [System.Windows.Forms.SendKeys]::SendWait("^n")
        Start-Sleep -Milliseconds 1500

        # Type phone number
        Set-Clipboard -Value $num
        Start-Sleep -Milliseconds 200
        [System.Windows.Forms.SendKeys]::SendWait("^v")
        Start-Sleep -Milliseconds 500
        [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
        Start-Sleep -Milliseconds 2500

        # Compose message
        Set-Clipboard -Value $msg
        Start-Sleep -Milliseconds 200
        [System.Windows.Forms.SendKeys]::SendWait("^v")
        Start-Sleep -Milliseconds 500
        [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
        Start-Sleep -Milliseconds 1500

        # Audit evidence screenshot
        & (Join-Path $scriptRoot "screenshot.ps1") (Join-Path $shots "wa_send_$($i+1).png") *> $null
        write-output "SENT    $entry"
        Add-Content -Path $log -Value "SENT    $entry"
    } catch {
        write-output "FAILED  $entry  :: $($_.Exception.Message)"
        Add-Content -Path $log -Value "FAILED  $entry  :: $($_.Exception.Message)"
        Start-Sleep -Seconds 10
    }
    Start-Sleep -Milliseconds 500
    if ($i -lt $end - 1) {
        $sleep = Get-Random -Minimum $DelayMin -Maximum $DelayMax
        write-output "waiting ${sleep}s before next..."
        Start-Sleep -Seconds $sleep
    }
}
write-output ""
write-output "=== done ==="
