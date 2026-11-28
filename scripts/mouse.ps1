param([int]$X, [int]$Y, [string]$Action = "click")
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class MouseNative {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extra);
}
"@
[MouseNative]::SetCursorPos($X, $Y)
Start-Sleep -Milliseconds 150
switch ($Action.ToLower()) {
  "click"  { [MouseNative]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); [MouseNative]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero) }
  "right"  { [MouseNative]::mouse_event(8, 0, 0, 0, [UIntPtr]::Zero); [MouseNative]::mouse_event(16, 0, 0, 0, [UIntPtr]::Zero) }
  "double" { 1..2 | ForEach-Object { [MouseNative]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); [MouseNative]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero) } }
  default  { throw "Unknown action: $Action (use click, right, or double)" }
}
Write-Output "mouse $Action at ($X, $Y)"