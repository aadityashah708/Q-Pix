param([int]$Handle = 0)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

if ($Handle -eq 0) {
    $p = Get-Process | Where-Object { $_.ProcessName -match 'WhatsApp|msedgewebview2' -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if (-not $p) { write-output "No WhatsApp window found."; exit 1 }
    $Handle = $p.MainWindowHandle
}
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$Handle)
if (-not $root) { write-output "no window"; exit 1 }

$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$queue = New-Object System.Collections.Queue
$queue.Enqueue($root)
$depth = @{ $root = 0 }
while ($queue.Count -gt 0) {
    $el = $queue.Dequeue()
    $d = $depth[$el]
    try {
        $name = $el.Current.Name
        $type = $el.Current.ControlType.ProgrammaticName -replace "ControlType\.", ""
        if ($name -and $name.Trim()) {
            $pad = "  " * [Math]::Min($d, 12)
            write-output ("{0}[{1}] {2}" -f $pad, $type, $name)
        }
    } catch {}
    if ($d -ge 25) { continue }
    foreach ($child in $el.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)) {
        $queue.Enqueue($child)
        $depth[$child] = $d + 1
    }
}
