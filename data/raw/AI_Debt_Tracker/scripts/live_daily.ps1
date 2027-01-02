# The daily live job (DESIGN.md §7.6): start Ollama if it is not running, run `live.py daily`, stop the Ollama it started.
#
# Every machine-specific path comes from this project's gitignored .env (AI_DEBT_DATA, UV_PROJECT_ENVIRONMENT,
# OLLAMA_MODELS), so the script holds none. Output goes to $AI_DEBT_DATA/logs/live_daily_<date>.log.
# An Ollama that was already running is used and left running; only a process this script started is stopped.
# If the running Ollama does not have the project's model (for example the Ollama desktop app, which uses its own
# model directory), the job starts the project's own Ollama on a second port (OLLAMA_JOB_PORT in .env, default 11435)
# and points live.py at it through OLLAMA_HOST, which config.py reads; v2's frozen files are not touched.
#
# From week 12 the job runs v2 from its frozen copy outside the repository (AI_DEBT_V2_DIR in .env, made by
# scripts/v2_copy.py), so v3's changes here cannot stop it; the day's docs/live.md is copied back into this repository.
# Without AI_DEBT_V2_DIR it runs from this repository, as before.
#
# Run by hand:     powershell -NoProfile -ExecutionPolicy Bypass -File scripts\live_daily.ps1
# Scheduled:       Windows Task Scheduler, task "AI Debt Tracker daily" (see README, "The daily job")

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

# --- .env (KEY=VALUE; '#' comments; placeholders like <...> ignored)
$envFile = Join-Path $Root ".env"
$cfg = @{}
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile) {
        $t = $line.Trim()
        if (-not $t -or $t.StartsWith("#") -or -not $t.Contains("=")) { continue }
        $k, $v = $t.Split("=", 2)
        $v = $v.Trim()
        if ($v -and -not $v.StartsWith("<")) { $cfg[$k.Trim()] = $v }
    }
}
foreach ($k in "AI_DEBT_DATA", "UV_PROJECT_ENVIRONMENT", "OLLAMA_MODELS") {
    if (-not $cfg.ContainsKey($k)) { throw "$k is not set in .env" }
}
$python = Join-Path $cfg["UV_PROJECT_ENVIRONMENT"] "Scripts\python.exe"
$RunRoot = $Root
if ($cfg.ContainsKey("AI_DEBT_V2_DIR")) {
    $RunRoot = $cfg["AI_DEBT_V2_DIR"]
    if (-not (Test-Path (Join-Path $RunRoot "copy_manifest.json"))) { throw "AI_DEBT_V2_DIR has no v2 copy (run scripts\v2_copy.py make)" }
}
$logDir = Join-Path $cfg["AI_DEBT_DATA"] "logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ("live_daily_{0}.log" -f (Get-Date -Format "yyyy-MM-dd"))

function Write-Log($msg) {
    $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-ddTHH:mm:ss"), $msg
    Add-Content -Path $log -Value $line -Encoding utf8
}

function Test-Ollama($port) {
    try { Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/tags" -TimeoutSec 5 } catch { $null }
}

function Test-Model($tags) { [bool]($tags.models | Where-Object { $_.name -eq "qwen3:4b" }) }

function Start-ProjectOllama($port) {
    $env:OLLAMA_MODELS = $cfg["OLLAMA_MODELS"]
    $env:OLLAMA_NUM_PARALLEL = "1"
    $env:OLLAMA_HOST = "127.0.0.1:$port"
    $p = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru
    Write-Log "started Ollama on port $port (process $($p.Id))"
    $t = $null
    for ($i = 0; $i -lt 30 -and $null -eq $t; $i++) { Start-Sleep -Seconds 2; $t = Test-Ollama $port }
    if ($null -eq $t) { throw "Ollama did not answer on port $port within 60 s" }
    return @($p, $t)
}

Write-Log "start"
$started = $null
try {
    $port = 11434
    $tags = Test-Ollama $port
    if ($null -eq $tags) {
        $started, $tags = Start-ProjectOllama $port
    } elseif (Test-Model $tags) {
        Write-Log "Ollama already running with qwen3:4b; using it and leaving it running"
    } else {
        $port = if ($cfg.ContainsKey("OLLAMA_JOB_PORT")) { [int]$cfg["OLLAMA_JOB_PORT"] } else { 11435 }
        Write-Log "an Ollama without qwen3:4b is running on 11434 (left alone); using the project's own on port $port"
        $tags = Test-Ollama $port
        if ($null -eq $tags) { $started, $tags = Start-ProjectOllama $port }
    }
    if (-not (Test-Model $tags)) {
        throw "the Ollama on port $port has no qwen3:4b (is it using the project's model directory?)"
    }
    $env:OLLAMA_HOST = "http://127.0.0.1:$port"

    $env:PYTHONPATH = "src;scripts"
    $env:PYTHONIOENCODING = "utf-8"
    # Python's output and errors go to files beside the log, then into it (PowerShell 5.1 turns a program's stderr into errors)
    $out = "$log.out"; $err = "$log.err"
    if ($RunRoot -ne $Root) { Write-Log "running v2 from its frozen copy (AI_DEBT_V2_DIR)" }
    $proc = Start-Process -FilePath $python -ArgumentList "-u", "scripts\live.py", "daily", "4" -WorkingDirectory $RunRoot `
        -RedirectStandardOutput $out -RedirectStandardError $err -NoNewWindow -Wait -PassThru
    $code = $proc.ExitCode
    foreach ($f in $out, $err) {
        if (Test-Path $f) { Get-Content $f -Encoding utf8 | Add-Content -Path $log -Encoding utf8; Remove-Item $f }
    }
    Write-Log "live.py daily exited with $code"
    if ($RunRoot -ne $Root) {
        Copy-Item (Join-Path $RunRoot "docs\live.md") (Join-Path $Root "docs\live.md") -Force
        Write-Log "copied docs\live.md from the copy into the repository"
    }
} catch {
    Write-Log "failed: $($_.Exception.Message)"
    $code = 1
} finally {
    if ($null -ne $started) {
        # `ollama serve` runs the model in a child runner: list the children first, then stop them and the server
        $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($started.Id)" -ErrorAction SilentlyContinue)
        foreach ($c in $children) { Stop-Process -Id $c.ProcessId -ErrorAction SilentlyContinue }
        Stop-Process -Id $started.Id -ErrorAction SilentlyContinue
        Write-Log "stopped the Ollama this job started"
    }
    Write-Log "end"
}
exit $code
