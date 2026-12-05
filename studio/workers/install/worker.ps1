# Studio worker installer for Windows 10/11. Served by the controller at /install/worker.ps1.
# Normal use: download install-studio-worker.cmd from the dashboard (Workers > Add a worker) and double-click it.
# Or in PowerShell:
#   & ([scriptblock]::Create((irm http://<controller>:8765/install/worker.ps1))) -Server http://<controller>:8765 -Join <token>
# Remove:   same command with -Uninstall
#
# What it does (per user, no administrator rights needed except for the tool installs that winget may ask for):
#  1. finds Python 3.10+ (installs Python 3.12 with winget when missing)
#  2. installs the tools tasks need when missing: Git (for bash), FFmpeg, Node.js LTS (skip with -NoTools)
#  3. makes %LOCALAPPDATA%\StudioWorker with its own Python venv and the one-file agent studio_worker.py
#  4. joins the controller with the one-time join token (the PC gets its own worker token)
#  5. adds a scheduled task "StudioWorker" that starts the agent hidden at log-on and restarts it if it stops
# The controller then sends the code and task files by itself. No repository, no project files on this PC.
param(
    [string]$Server,
    [string]$Join,
    [string]$Name = $env:COMPUTERNAME,
    [switch]$Uninstall,
    [switch]$NoTools
)
# Continue, not Stop: Windows PowerShell 5.1 turns stderr lines of programs (pip, winget) into terminating errors
# under Stop. Each step checks its own result instead.
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072  # TLS 1.2 for https tunnel addresses
$Dir = Join-Path $env:LOCALAPPDATA 'StudioWorker'
$TaskName = 'StudioWorker'
function Say($m) { Write-Host "[studio] $m" -ForegroundColor Cyan }
function Warn($m) { Write-Host "[studio] $m" -ForegroundColor Yellow }

function Stop-Agent {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    }
    Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*studio_worker.py*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

if ($Uninstall) {
    Stop-Agent
    if (Test-Path $Dir) { Remove-Item $Dir -Recurse -Force }
    Say "Removed. Also remove this worker in the dashboard (Workers > Revoke)."
    return
}
if (-not $Server -or -not $Join) { throw "Use -Server http://<controller>:8765 -Join <join token> (dashboard > Workers > Add a worker)" }
$Server = $Server.TrimEnd('/')
if (-not $Name) { $Name = $env:COMPUTERNAME }

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Test-Python($exe, $pre) {
    try {
        $out = & $exe @pre -c "import sys;print(int(sys.version_info>=(3,10)))"
        return ($LASTEXITCODE -eq 0 -and "$out".Trim() -eq '1')
    } catch { return $false }
}
function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) { if (Test-Python 'py' @('-3')) { return ,@('py', '-3') } }
    foreach ($c in @('python', "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe")) {
        if ((Get-Command $c -ErrorAction SilentlyContinue) -and -not ("$((Get-Command $c).Source)" -like '*WindowsApps*')) {
            if (Test-Python $c @()) { return ,@($c) }
        }
    }
    return $null
}
function Winget-Install($id) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Warn "winget not found: install $id by hand"; return }
    Say "installing $id"
    winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements --scope user | Out-Null
    if ($LASTEXITCODE -ne 0) { winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements | Out-Null }
    Refresh-Path
}

Say "1/5 Python"
$py = Find-Python
if (-not $py) { Winget-Install 'Python.Python.3.12'; $py = Find-Python }
if (-not $py) { throw "Python 3.10+ not found. Install it from python.org, then run this again." }

if (-not $NoTools) {
    Say "2/5 tools (Git for bash, FFmpeg, Node.js)"
    if (-not (Test-Path 'C:\Program Files\Git\bin\bash.exe') -and -not (Get-Command bash -ErrorAction SilentlyContinue)) { Winget-Install 'Git.Git' }
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Winget-Install 'Gyan.FFmpeg' }
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Winget-Install 'OpenJS.NodeJS.LTS' }
} else { Say "2/5 tools skipped" }

Say "3/5 agent in $Dir"
Stop-Agent
New-Item -ItemType Directory -Force -Path $Dir -ErrorAction Stop | Out-Null
$venv = Join-Path $Dir 'venv'
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    $exe = $py[0]; $pre = @($py | Select-Object -Skip 1)
    & $exe @pre -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "could not create the Python venv" }
}
$vpy = "$venv\Scripts\python.exe"; $vpyw = "$venv\Scripts\pythonw.exe"
& $vpy -m pip install -q --disable-pip-version-check --upgrade pip psutil | Out-Null
Invoke-WebRequest -UseBasicParsing "$Server/install/agent.py" -OutFile "$Dir\studio_worker.py" -ErrorAction Stop
$envFile = Join-Path $Dir 'worker.env'
if (-not (Test-Path $envFile)) {
    @(
        '# API keys this PC may use (KEY=VALUE). Restart the agent after a change: schtasks /End /TN StudioWorker & schtasks /Run /TN StudioWorker',
        '# Only the keys a task kind needs are passed to that task.',
        '# GEMINI_API_KEY=',
        '# PIXABAY_API_KEY=',
        '# PEXELS_API_KEY=',
        '# YOUTUBE_CLIENT_ID=',
        '# YOUTUBE_CLIENT_SECRET=',
        '# YOUTUBE_REFRESH_TOKEN=',
        '# STUDIO_MAX_TASKS=1',
        '# STUDIO_OUT=C:/yt-out'
    ) | Set-Content -Encoding ASCII $envFile
}

Say "4/5 joining $Server as $Name"
& $vpy "$Dir\studio_worker.py" --home $Dir enroll --server $Server --join $Join --name $Name
if ($LASTEXITCODE -ne 0) { throw "joining failed (token used or expired? make a new one in the dashboard)" }

Say "5/5 start at log-on"
$action = New-ScheduledTaskAction -Execute $vpyw -Argument "`"$Dir\studio_worker.py`" --home `"$Dir`" run --log `"$Dir\worker.log`"" -WorkingDirectory $Dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force -ErrorAction Stop | Out-Null
Start-ScheduledTask -TaskName $TaskName

Start-Sleep -Seconds 5
Say "Done. The worker runs in the background and starts again at every log-on."
Say "Log:      $Dir\worker.log"
Say "API keys: $Dir\worker.env"
Say "Remove:   run the same command with -Uninstall"
if (Test-Path "$Dir\worker.log") { Get-Content "$Dir\worker.log" -Tail 5 }
