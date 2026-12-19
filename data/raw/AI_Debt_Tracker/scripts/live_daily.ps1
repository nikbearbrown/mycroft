# The daily live job (DESIGN.md §7.6): start Ollama if it is not running, run `live.py daily`, stop the Ollama it started.
#
# Every machine-specific path comes from this project's gitignored .env (AI_DEBT_DATA, UV_PROJECT_ENVIRONMENT,
# OLLAMA_MODELS), so the script holds none. Output goes to $AI_DEBT_DATA/logs/live_daily_<date>.log.
# An Ollama that was already running is used and left running; only a process this script started is stopped.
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
$logDir = Join-Path $cfg["AI_DEBT_DATA"] "logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ("live_daily_{0}.log" -f (Get-Date -Format "yyyy-MM-dd"))

function Write-Log($msg) {
    $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-ddTHH:mm:ss"), $msg
    Add-Content -Path $log -Value $line -Encoding utf8
}

function Test-Ollama {
    try { Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 5 } catch { $null }
}

Write-Log "start"
$started = $null
try {
    $tags = Test-Ollama
    if ($null -eq $tags) {
        $env:OLLAMA_MODELS = $cfg["OLLAMA_MODELS"]
        $env:OLLAMA_NUM_PARALLEL = "1"
        $started = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru
        Write-Log "started Ollama (process $($started.Id))"
        for ($i = 0; $i -lt 30 -and $null -eq $tags; $i++) { Start-Sleep -Seconds 2; $tags = Test-Ollama }
        if ($null -eq $tags) { throw "Ollama did not answer within 60 s" }
    } else {
        Write-Log "Ollama already running; using it and leaving it running"
    }
    if (-not ($tags.models | Where-Object { $_.name -eq "qwen3:4b" })) {
        throw "the running Ollama has no qwen3:4b (is it using the project's model directory?)"
    }

    $env:PYTHONPATH = "src;scripts"
    $env:PYTHONIOENCODING = "utf-8"
    # Python's output and errors go to files beside the log, then into it (PowerShell 5.1 turns a program's stderr into errors)
    $out = "$log.out"; $err = "$log.err"
    $proc = Start-Process -FilePath $python -ArgumentList "-u", "scripts\live.py", "daily", "4" -WorkingDirectory $Root `
        -RedirectStandardOutput $out -RedirectStandardError $err -NoNewWindow -Wait -PassThru
    $code = $proc.ExitCode
    foreach ($f in $out, $err) {
        if (Test-Path $f) { Get-Content $f -Encoding utf8 | Add-Content -Path $log -Encoding utf8; Remove-Item $f }
    }
    Write-Log "live.py daily exited with $code"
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
