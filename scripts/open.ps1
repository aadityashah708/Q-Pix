param([Parameter(Mandatory = $true)][string]$Target)
Start-Process $Target
Write-Output "Opened: $Target"