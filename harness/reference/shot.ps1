param([int]$id,[string]$out)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class U{[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();[DllImport("user32.dll")]public static extern bool GetClientRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool ClientToScreen(IntPtr h,ref P p);[DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();public struct R{public int l,t,r,b;}public struct P{public int x,y;}}
"@
[void][U]::SetProcessDPIAware()
$h=(Get-Process -Id $id).MainWindowHandle
if ([U]::GetForegroundWindow() -ne $h) { 'game not in front, no screenshot taken'; exit }
$r=New-Object U+R; [void][U]::GetClientRect($h,[ref]$r); $p=New-Object U+P; [void][U]::ClientToScreen($h,[ref]$p)
$b=New-Object Drawing.Bitmap $r.r,$r.b; $g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($p.x,$p.y,0,0,$b.Size)
$s=New-Object Drawing.Bitmap $b,([int]($r.r/2)),([int]($r.b/2)); $s.Save($out); "saved $($r.r)x$($r.b)"
$t=0; for($y=20;$y -lt $s.Height*0.85;$y+=40){for($x=20;$x -lt $s.Width;$x+=40){$c=$s.GetPixel($x,$y);$t+=$c.R+$c.G+$c.B}}
if ($t -eq 0) { 'BLACK SCREEN: the display may be off, do not use this run' }
