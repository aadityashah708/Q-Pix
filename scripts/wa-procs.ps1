Get-Process | Where-Object { $_.ProcessName -match 'WhatsApp|msedgewebview2' -and $_.MainWindowHandle -ne 0 } |
    Select-Object Id, ProcessName, MainWindowTitle, MainWindowHandle | Format-List
