$pyw = "$PSScriptRoot\Windows\.venv\Scripts\pythonw.exe"
if (-not (Test-Path $pyw)) { $pyw = "$PSScriptRoot\Windows\.venv\Scripts\python.exe" }
$desktop = [Environment]::GetFolderPath("Desktop")
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut("$desktop\Notype.lnk")
$s.TargetPath = $pyw
$s.Arguments = "Windows\app.py"
$s.WorkingDirectory = $PSScriptRoot
$s.Save()
Write-Host "Notype desktop shortcut created!"
