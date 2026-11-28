param([Parameter(Mandatory = $true)][string]$TitleMatch)
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class FocusNative {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
"@
$proc = Get-Process | Where-Object { $_.MainWindowTitle -like "*$TitleMatch*" -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if ($proc) {
  [FocusNative]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
  Write-Output "Focused: $($proc.MainWindowTitle)"
} else {
  Write-Error "No window found matching: $TitleMatch"
  exit 1
}