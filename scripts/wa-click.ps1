param([string]$ButtonName = "Chats")
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$scriptRoot = $PSScriptRoot
$projectRoot = Resolve-Path (Join-Path $scriptRoot "..")

$p = Get-Process | Where-Object { $_.ProcessName -eq 'msedgewebview2' -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { write-output "No WhatsApp WebView2 window found. Open WhatsApp Desktop first."; exit 1 }
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$p.MainWindowHandle)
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
        if ($name -eq $ButtonName -and $type -eq "Button") {
            $pattern = $el.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
            $pattern.Invoke()
            write-output "CLICKED $ButtonName"
            exit 0
        }
    } catch {}
    if ($d -ge 20) { continue }
    foreach ($child in $el.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)) {
        $queue.Enqueue($child)
        $depth[$child] = $d + 1
    }
}
write-output "NOT FOUND $ButtonName"
