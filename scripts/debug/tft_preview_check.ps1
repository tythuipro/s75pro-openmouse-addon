Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class W54 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, int d, UIntPtr e);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
}
'@
Add-Type -AssemblyName System.Drawing
function Rect { $p = Get-Process openmouse-gpui | Select-Object -First 1; $r = New-Object W54+RECT; [W54]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null; return $r }
function Shot($name) { $r = Rect; $w=$r.Right-$r.Left; $h=$r.Bottom-$r.Top; $bmp = New-Object System.Drawing.Bitmap($w,$h); $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r.Left,$r.Top,0,0,$bmp.Size); $bmp.Save("$env:TEMP\$name.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose() }
function Click($x,$y,$wait=2) { $r = Rect; [W54]::SetCursorPos($r.Left+$x, $r.Top+$y) | Out-Null; [W54]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero); [W54]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero); Start-Sleep -Seconds $wait }
Click 1055 147 3
$r = Rect
[W54]::SetCursorPos($r.Left+1100, $r.Top+400) | Out-Null
1..4 | ForEach-Object { [W54]::mouse_event(0x0800,0,0,-480,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200 }
Start-Sleep -Seconds 1
Shot "om-tft-prev1"
Start-Sleep -Seconds 2
Shot "om-tft-prev2"
Write-Output done
