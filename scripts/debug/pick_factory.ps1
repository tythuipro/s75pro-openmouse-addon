Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public class W49 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, int d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumCb cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumCb cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  public delegate bool EnumCb(IntPtr h, IntPtr l);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
}
'@
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
function Rect { $p = Get-Process openmouse-gpui | Select-Object -First 1; $r = New-Object W49+RECT; [W49]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null; return $r }
function Shot($name) { $r = Rect; $w=$r.Right-$r.Left; $h=$r.Bottom-$r.Top; $bmp = New-Object System.Drawing.Bitmap($w,$h); $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($r.Left,$r.Top,0,0,$bmp.Size); $bmp.Save("$env:TEMP\$name.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose() }
function Click($x,$y,$wait=2) { $r = Rect; [W49]::SetCursorPos($r.Left+$x, $r.Top+$y) | Out-Null; [W49]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero); [W49]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero); Start-Sleep -Seconds $wait }
$p = Get-Process openmouse-gpui | Select-Object -First 1
[W49]::ShowWindow($p.MainWindowHandle, 9) | Out-Null
Start-Sleep -Seconds 1
$r0 = Rect
Write-Output "rect $($r0.Left),$($r0.Top)"
[W49]::SetWindowPos($p.MainWindowHandle, [IntPtr]::new(-1), $r0.Left, $r0.Top, 0, 0, 0x0041) | Out-Null
[W49]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Seconds 1
Click 1028 641 3
Click 1055 147 3
$r = Rect
[W49]::SetCursorPos($r.Left+1100, $r.Top+400) | Out-Null
1..4 | ForEach-Object { [W49]::mouse_event(0x0800,0,0,-480,[UIntPtr]::Zero); Start-Sleep -Milliseconds 200 }
Start-Sleep -Seconds 1
Shot "om-adv10"
Click 1365 282 3
$appPid = $p.Id
$dlg = [IntPtr]::Zero
$cb = [W49+EnumCb]{ param($h,$l) $c=New-Object System.Text.StringBuilder 64; [W49]::GetClassName($h,$c,64)|Out-Null; $pid2=[uint32]0; [W49]::GetWindowThreadProcessId($h,[ref]$pid2)|Out-Null; if ($c.ToString() -eq "#32770" -and $pid2 -eq $appPid) { $script:dlg=$h; return $false }; return $true }
[W49]::EnumWindows($cb,[IntPtr]::Zero)|Out-Null
Write-Output "dialog=$dlg"
if ($dlg -ne [IntPtr]::Zero) {
  $found=[IntPtr]::Zero
  $cb2 = [W49+EnumCb]{ param($h,$l) $cls=New-Object System.Text.StringBuilder 256; [W49]::GetClassName($h,$cls,256)|Out-Null; if ($cls.ToString() -eq "ComboBox") { $script:found=$h; return $false }; return $true }
  [W49]::EnumChildWindows($dlg,$cb2,[IntPtr]::Zero)|Out-Null
  [W49]::SetForegroundWindow($dlg)|Out-Null
  Start-Sleep -Seconds 1
  $dr = New-Object W49+RECT
  [W49]::GetWindowRect($found,[ref]$dr)|Out-Null
  $mx = ($dr.Left+$dr.Right)/2; $my = ($dr.Top+$dr.Bottom)/2
  [W49]::SetCursorPos($mx, $my)|Out-Null
  [W49]::mouse_event(0x0002,0,0,0,[UIntPtr]::Zero); [W49]::mouse_event(0x0004,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Seconds 1
  Set-Clipboard "C:\Program Files (x86)\S75Pro\gif\S75Pro\0.gif"
  [System.Windows.Forms.SendKeys]::SendWait("^v")
  Start-Sleep -Seconds 1
  [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
  Start-Sleep -Seconds 3
}
Shot "om-factory-picked6"
Write-Output done
