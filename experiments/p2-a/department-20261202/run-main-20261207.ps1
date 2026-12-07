# The two main runs of P2-A, each behind its own gate receipt.
#
# The control standard requires a gate receipt no older than fifteen minutes at the start of the main run, and it
# requires that for the same port. Two templates are two runs, so the gate is taken again before the second one rather
# than reused: a receipt that is three hours old would not satisfy the rule it exists for.
#
# Before each run the model is unloaded, so that the run's first call is the first call after a load (section 6 item 4
# withdrew the discarded warm-up; --no-warmup is passed for the same reason).
param(
    [string]$Repo = 'F:\AIJADE\.research\worktrees\p2a-live2d',
    [int]$Port = 11500,
    [string]$Model = 'llama3.1:8b',
    [string]$Bank = 'F:\AIJADE\.research\cache\aijade-p2a-executable-20261111\bank-02\manifest.json',
    [string]$Commit = '0d272c1',
    [string[]]$Templates = @('A', 'B')
)
$ErrorActionPreference = 'Stop'
$env:PATH = 'C:\Users\user\.dotnet;' + $env:PATH
$env:AIJADE_GIT_COMMIT = $Commit
Set-Location $Repo
$exe = 'tools\Aijade.Rqc\bin\Release\net10.0\Aijade.Rqc.dll'
$gate = Join-Path $Repo 'experiments\p2-a\department-20261202\W4-exclusivity-gate.ps1'

foreach ($template in $Templates) {
    # 1. the gate, taken now
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $receipt = Join-Path $Repo "experiments\p2-a\department-20261202\receipts\W4-main-run-$template-$stamp.json"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $gate -Port $Port -Phase "main-run-$template" -Out $receipt
    $verdict = (Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json).verdict
    if ($verdict -ne 'PASS') {
        "[main-run-$template] gate $verdict; the run is not started"
        continue
    }
    $hash = (Get-FileHash -LiteralPath $receipt -Algorithm SHA256).Hash.ToLowerInvariant()
    "[main-run-$template] gate PASS $hash at $(Get-Date -Format 'o')"

    # 2. the card is emptied so the run begins on a load
    $body = @{ model = $Model; keep_alive = 0 } | ConvertTo-Json
    try { Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/generate" -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 120 -DisableKeepAlive | Out-Null } catch { }
    Start-Sleep -Seconds 3

    # 3. the run
    $started = Get-Date
    & dotnet $exe --backend ollama --model $Model --trials 49 --rounds 5 --tasks 12 --seed 42 --timeout-ms 3600000 `
        --ollama-base-url "http://127.0.0.1:$Port" --out "experiments\p2-a\main-run\template$template" `
        --save-candidates --max-reply-tokens 4096 --num-ctx 4096 --public-bank $Bank `
        --task-ids "experiments\p2-a\selection\selected-tasks.txt" --verify-template $template --no-warmup
    "[main-run-$template] runner exit=$LASTEXITCODE after $([int]((Get-Date) - $started).TotalMinutes) minutes"
}

"all requested templates done at $(Get-Date -Format 'o')"
