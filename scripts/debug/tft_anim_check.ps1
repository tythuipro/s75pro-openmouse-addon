Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class W55 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, int d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
}
'@
Add-Type -AssemblyName System.Drawing
function Rect { $p = Get-Process openmouse-gpui | Select-Object -First 1; $r = New-Object W55+RECT; [W55]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null; return $r }
function Shot($name) { $r = Rect; $w=$r.Right-$r.Left; $h=$r.Bottom-$r.Top; $bmp = New-Object System.Drawing.Bitmap($w,$h); $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r.Left,$r.Top,0,0,$bmp.Size); $bmp.Save("$env:TEMP\$name.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose() }
function Click($x,$y,$wait=2) { $r = Rect; [W55]::SetCursorPos($r.Left+$x, $r.Top+$y) | Out-Null; [W55]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero); [W55]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero); Start-Sleep -Seconds $wait }
$p = Get-Process openmouse-gpui | Select-Object -First 1
[W55]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
Start-Sleep -Seconds 1
$r0 = Rect
[W55]::SetWindowPos($p.MainWindowHandle, [IntPtr]::new(-1), $r0.Left, $r0.Top, 0, 0, 0x0041) | Out-Null
Click 1028 641 3
Click 1055 147 3
$r = Rect
[W55]::SetCursorPos($r.Left+1100, $r.Top+400) | Out-Null
1..4 | ForEach-Object { [W55]::mouse_event(0x0800,0,0,-480,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200 }
Start-Sleep -Seconds 2
Shot "om-tft-anim1"
Start-Sleep -Seconds 2
Shot "om-tft-anim2"
Write-Output done
