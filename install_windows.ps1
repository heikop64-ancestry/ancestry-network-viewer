$ErrorActionPreference = 'Stop'
# Qt's native plugin loader can fail above Windows' traditional path limit.
# Use the existing short name, without moving the program or its environment.
Add-Type @'
using System.Runtime.InteropServices;
using System.Text;
public static class AncestryWindowsPath {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern uint GetShortPathName(string path, StringBuilder buffer, uint size);
}
'@
$pathBuffer = New-Object Text.StringBuilder 32768
$pathLength = [AncestryWindowsPath]::GetShortPathName($PSScriptRoot, $pathBuffer, $pathBuffer.Capacity)
$programRoot = if ($pathLength -gt 0 -and $pathLength -lt $pathBuffer.Capacity) { $pathBuffer.ToString() } else { $PSScriptRoot }
$qtPluginPath = Join-Path $programRoot '.venv\Lib\site-packages\PySide6\plugins\platforms\qoffscreen.dll'
if ($qtPluginPath.Length -ge 260) {
    Write-Host 'Der Programmordner liegt zu tief verschachtelt. Bitte die gesamte ZIP-Datei in einen kurzen Ordner entpacken, z. B. C:\AhnenNetz, und dort erneut installieren.' -ForegroundColor Red
    exit 1
}
Set-Location -LiteralPath $programRoot
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$work = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$venv = Join-Path $programRoot '.venv\Scripts\python.exe'

function Get-PackageFile($url, $file, $hash) {
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash) {
        throw "Die SHA256-Pruefsumme stimmt nicht: $file"
    }
}

try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Ein 64-Bit-Windows wird benoetigt.' }
    New-Item -ItemType Directory -Path $work | Out-Null
    if (-not (Test-Path -LiteralPath $venv)) {
        $python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
        if (-not (Test-Path -LiteralPath $python) -and (Get-Command py.exe -ErrorAction SilentlyContinue)) {
            $ErrorActionPreference = 'Continue'
            $found = & py.exe -3.12 -c 'import sys; assert sys.maxsize > 2**32; print(sys.executable)' 2>$null
            $pyExit = $LASTEXITCODE
            $ErrorActionPreference = 'Stop'
            if ($pyExit -eq 0 -and $found) { $python = $found }
        }
        if (-not (Test-Path -LiteralPath $python)) {
            Write-Host 'Installiere Python 3.12 fuer dieses Benutzerkonto ...'
            $exe = Join-Path $work python.exe
            Get-PackageFile 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' $exe '67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB'
            $proc = Start-Process $exe -ArgumentList '/quiet InstallAllUsers=0 Include_launcher=0 Include_test=0 PrependPath=0' -WindowStyle Hidden -Wait -PassThru
            if ($proc.ExitCode -ne 0) { throw "Python-Installation: Fehler $($proc.ExitCode)" }
        }
        & $python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Python-Umgebung konnte nicht eingerichtet werden.' }
    }

    $dot = Join-Path $programRoot '.tools\graphviz\bin\dot.exe'
    if (-not (Test-Path -LiteralPath $dot)) {
        $dot = Join-Path $env:ProgramFiles 'Graphviz\bin\dot.exe'
        if (-not (Test-Path -LiteralPath $dot)) {
            $installed = Get-Command dot.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($installed) { $dot = $installed.Source }
            else {
                Write-Host 'Lade Graphviz fuer den Programmordner ...'
                $url = 'https://gitlab.com/api/v4/projects/4207231/packages/generic/graphviz-releases/16.1.2/windows_10_cmake_Release_Graphviz-16.1.2-win64.zip'
                $checksum = (Invoke-WebRequest -UseBasicParsing -Uri "$url.sha256").RawContentStream
                $reader = New-Object IO.StreamReader($checksum)
                $digest = [regex]::Match($reader.ReadToEnd(), '(?i)\b[0-9a-f]{64}\b').Value
                if (-not $digest) { throw 'Graphviz-Pruefsumme konnte nicht gelesen werden.' }
                $archive = Join-Path $work graphviz.zip
                Get-PackageFile $url $archive $digest
                $stage = Join-Path $work extracted
                Expand-Archive -LiteralPath $archive -DestinationPath $stage
                $binary = Get-ChildItem -LiteralPath $stage -Recurse -Filter dot.exe | Where-Object { $_.Directory.Name -eq 'bin' } | Select-Object -First 1
                if (-not $binary) { throw 'dot.exe fehlt im Graphviz-Paket.' }
                New-Item -ItemType Directory -Path '.tools' -Force | Out-Null
                Move-Item -LiteralPath $binary.Directory.Parent.FullName -Destination '.tools\graphviz'
                $dot = Join-Path $programRoot '.tools\graphviz\bin\dot.exe'
            }
        }
    }
    $env:PATH = (Split-Path -Parent $dot) + ';' + $env:PATH
    Write-Host 'Richte die Programmoberflaeche ein ...'
    & $venv -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'PySide6 konnte nicht installiert werden.' }
    # Qt and the Graphviz Windows binaries use the Microsoft C++ runtime.
    $systemDir = if ([Environment]::Is64BitProcess) { "$env:SystemRoot\System32" } else { "$env:SystemRoot\Sysnative" }
    if (-not (Test-Path "$systemDir\msvcp140.dll") -or -not (Test-Path "$systemDir\vcruntime140_1.dll")) {
        Write-Host 'Installiere Microsoft Visual C++ Runtime (Windows kann nach Administratorrechten fragen) ...'
        $runtime = Join-Path $work vc_redist.x64.exe
        Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile $runtime
        $signature = Get-AuthenticodeSignature -LiteralPath $runtime
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(?:,|$)') {
            throw 'Die Microsoft-Signatur der Laufzeitbibliothek konnte nicht bestaetigt werden.'
        }
        $proc = Start-Process $runtime -Verb RunAs -ArgumentList '/install /quiet /norestart' -WindowStyle Hidden -Wait -PassThru
        if ($proc.ExitCode -eq 3010) { throw 'Bitte Windows neu starten und install_windows.bat erneut ausfuehren.' }
        if ($proc.ExitCode -ne 0) { throw "Microsoft-Laufzeitbibliothek: Fehler $($proc.ExitCode)" }
    }
    $env:QT_QPA_PLATFORM = 'offscreen'
    & $venv -c 'import ctypes; ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000); import main; app = main.QApplication([])'
    if ($LASTEXITCODE -ne 0) { throw 'Die Programmoberflaeche konnte nicht initialisiert werden.' }
    $graph = 'digraph { a -> b }' | & $dot -Tjson
    if ($LASTEXITCODE -ne 0 -or -not (($graph -join [Environment]::NewLine | ConvertFrom-Json).objects)) {
        throw 'Graphviz konnte das Probelayout nicht erstellen.'
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    if (Test-Path -LiteralPath $work) {
        $resolved = (Resolve-Path -LiteralPath $work).Path
        if ((Split-Path -Parent $resolved) -eq ([IO.Path]::GetTempPath()).TrimEnd('\') -and
            (Split-Path -Leaf $resolved) -match '^[0-9a-f-]{36}$') {
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
}
