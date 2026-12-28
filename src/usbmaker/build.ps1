# Builds "Cherrystone USB Maker.exe" with the C# compiler that comes with Windows (.NET Framework 4).
# Nothing to install. Output: out\Cherrystone-USB-Maker.exe
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$brand = Join-Path $here '..\cherrystone\branding'
$out = Join-Path $here 'out'
New-Item -ItemType Directory -Force $out | Out-Null
$fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
if (-not (Test-Path "$fw\csc.exe")) { $fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319' }

# icon: PNG-in-ICO, made from the branding PNGs
python (Join-Path $here 'make-icon.py') $brand (Join-Path $out 'cherrystone.ico')

$res = @("/resource:$out\cherrystone.ico,cherrystone.ico")
foreach ($f in 'happy','thinking','excited','love','cool','sad') {
  $res += "/resource:$brand\stony\stony-$f.png,stony-$f.png"
}
& "$fw\csc.exe" /nologo /target:winexe /platform:anycpu /optimize+ /out:"$out\Cherrystone-USB-Maker.exe" `
  /win32manifest:"$here\app.manifest" /win32icon:"$out\cherrystone.ico" `
  /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Management.dll /r:System.Web.Extensions.dll /r:System.Core.dll /r:Microsoft.CSharp.dll `
  @res "$here\Engine.cs" "$here\Disc.cs" "$here\Ui.cs"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Get-Item "$out\Cherrystone-USB-Maker.exe" | Select-Object Name, Length
