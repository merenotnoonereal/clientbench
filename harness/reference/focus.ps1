param([int]$id)
Add-Type @"
using System;using System.Runtime.InteropServices;
public class F{[DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();[DllImport("user32.dll")]public static extern bool ShowWindow(IntPtr h,int c);}
"@
for ($i=0; $i -lt 60; $i++) { $h=(Get-Process -Id $id -ErrorAction SilentlyContinue).MainWindowHandle; if ($h -and $h -ne 0) { break }; Start-Sleep 1 }
for ($i=0; $i -lt 15; $i++) {
  if ([F]::GetForegroundWindow() -eq $h) { "in front"; exit }
  [void][F]::SetForegroundWindow($h); Start-Sleep -Milliseconds 400
  if ([F]::GetForegroundWindow() -ne $h) { [void][F]::ShowWindow($h,6); Start-Sleep -Milliseconds 400; [void][F]::ShowWindow($h,9); [void][F]::SetForegroundWindow($h) }
  Start-Sleep 1
}
"could not bring the game to the front"
