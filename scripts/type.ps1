param([Parameter(Mandatory = $true)][string]$Text)
Add-Type -AssemblyName System.Windows.Forms
Set-Clipboard -Value $Text
Start-Sleep -Milliseconds 100
[System.Windows.Forms.SendKeys]::SendWait("^v")
Write-Output "typed into focused window"