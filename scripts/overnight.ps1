<#
.SYNOPSIS
    Overnight benchmark steps. a-c (done 2026-12-16): large-v3-turbo on the clean demo set,
    then small and medium on the telephony condition. d and e: IndicConformer on clean and
    telephony audio.
    Each step resumes from the transcription cache; a failed step is logged and the next
    one still runs. Steps a and d, and c and e, now run the same configs (with IndicConformer).

.DESCRIPTION
    Steps, in order:
      a  whisper-large-v3-turbo on runs/kathbath-hindi-demo (configs/bench.yaml; the other
         Whisper models come back from the cache so the run folder holds all of them)
      b  whisper-small on runs/kathbath-hindi-telephony (configs/bench-telephony.yaml)
      c  whisper-medium on runs/kathbath-hindi-telephony (small comes back from the cache,
         so the folder ends with both)
      d  indicconformer-ctc and indicconformer-rnnt on runs/kathbath-hindi-demo
         (configs/bench.yaml; the five Whisper models come back from the cache, so the
         folder ends with all seven systems). Needs pip install -e ".[indic]" and Hugging
         Face access to the gated model.
      e  indicconformer-ctc and indicconformer-rnnt on runs/kathbath-hindi-telephony
         (configs/bench-telephony.yaml; whisper-small and -medium come back from the cache,
         so the folder ends with all four systems)
    After each step the HTML and Markdown reports are rendered.

    Logs: logs/overnight-<step>.log (git-ignored), with start and end time, exit code and
    clips done per system. Keeps Windows from sleeping while it runs.

.PARAMETER Limit
    Only the first N clips (0 = all 300). Use with -OutDir for a dry run.

.PARAMETER OutDir
    Where run folders go. Default "runs". Point a dry run somewhere else so the committed
    runs are not overwritten.

.PARAMETER Steps
    Which steps to run, e.g. -Steps a,c. Default: d, e (a-c are done).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\overnight.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\overnight.ps1 -Limit 5 -OutDir $env:TEMP\tuner-dry
#>
param(
    [int]$Limit = 0,
    [string]$OutDir = "runs",
    [string[]]$Steps = @("d", "e")
)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$tuner = Join-Path $root ".venv\Scripts\tuner.exe"
if (-not (Test-Path $tuner)) {
    Write-Host "error: $tuner not found; install with pip install -e "".[dev,whisper]"""
    exit 1
}
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logDir | Out-Null

# UTF-8 output (Devanagari in errors), and no buffering so the log fills as it goes.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"

# Ask Windows not to sleep while this script runs (cleared when the process exits).
Add-Type -Namespace Tuner -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
'@
$ES_CONTINUOUS = [uint32]"0x80000000"
$ES_SYSTEM_REQUIRED = [uint32]"0x00000001"
[void][Tuner.Power]::SetThreadExecutionState($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED)

$plan = [ordered]@{
    a = @{ Label = "large-v3-turbo, clean"; Config = "configs\bench.yaml";
           Run = "kathbath-hindi-demo"; Systems = @() }
    b = @{ Label = "whisper-small, telephony"; Config = "configs\bench-telephony.yaml";
           Run = "kathbath-hindi-telephony"; Systems = @("whisper-small") }
    c = @{ Label = "whisper-medium, telephony"; Config = "configs\bench-telephony.yaml";
           Run = "kathbath-hindi-telephony"; Systems = @() }
    d = @{ Label = "IndicConformer ctc + rnnt, clean"; Config = "configs\bench.yaml";
           Run = "kathbath-hindi-demo"; Systems = @() }
    e = @{ Label = "IndicConformer ctc + rnnt, telephony"; Config = "configs\bench-telephony.yaml";
           Run = "kathbath-hindi-telephony"; Systems = @() }
}

function Write-Log([string]$Path, [string]$Text) {
    Add-Content -Path $Path -Value $Text -Encoding utf8
    Write-Host $Text
}

function Get-ClipsDone([string]$Path) {
    # Last progress line per system, e.g. "  whisper-small: 300/300 (183 from cache)".
    $done = [ordered]@{}
    foreach ($line in Get-Content $Path -Encoding utf8) {
        if ($line -match '^\s+(\S+): (\d+/\d+ \(\d+ from cache\))$') { $done[$Matches[1]] = $Matches[2] }
    }
    if ($done.Count -eq 0) { return "none" }
    return ($done.GetEnumerator() | ForEach-Object { "$($_.Key) $($_.Value)" }) -join "; "
}

$summary = @()
foreach ($step in $Steps) {
    if (-not $plan.Contains($step)) {
        Write-Host "unknown step '$step' (use a, b, c, d or e); skipping"
        continue
    }
    $s = $plan[$step]
    $log = Join-Path $logDir "overnight-$step.log"
    Set-Content -Path $log -Value "" -Encoding utf8

    $benchArgs = @("bench", "--config", $s.Config, "--out-dir", $OutDir)
    foreach ($name in $s.Systems) { $benchArgs += @("--system", $name) }
    if ($Limit -gt 0) { $benchArgs += @("--limit", "$Limit") }
    $runDir = Join-Path $OutDir $s.Run

    $start = Get-Date
    Write-Log $log "=== step $step ($($s.Label)) start $($start.ToString('yyyy-MM-dd HH:mm:ss'))"
    Write-Log $log "command: tuner $($benchArgs -join ' ')"

    # cmd appends stdout and stderr to the log as they come, without PowerShell 5.1
    # turning stderr lines into errors.
    $quoted = ($benchArgs | ForEach-Object { "`"$_`"" }) -join " "
    cmd /s /c "`"`"$tuner`" $quoted >> `"$log`" 2>&1`""
    $code = $LASTEXITCODE

    if ($code -eq 0) {
        foreach ($fmt in "html", "md") {
            cmd /s /c "`"`"$tuner`" report `"$runDir`" --format $fmt >> `"$log`" 2>&1`""
            if ($LASTEXITCODE -ne 0) { $code = $LASTEXITCODE }
        }
    }

    $end = Get-Date
    $clips = Get-ClipsDone $log
    $status = if ($code -eq 0) { "ok" } else { "FAILED (exit $code)" }
    Write-Log $log "clips done: $clips"
    Write-Log $log ("=== step $step end $($end.ToString('yyyy-MM-dd HH:mm:ss')), " +
        "took $([int]($end - $start).TotalMinutes) min, $status")
    $summary += "step $step ($($s.Label)): $status; $clips"
}

[void][Tuner.Power]::SetThreadExecutionState($ES_CONTINUOUS)
Write-Host ""
Write-Host "Summary:"
$summary | ForEach-Object { Write-Host "  $_" }
