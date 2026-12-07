# After the reboot of 7 December 2026: re-qualify the device on the new boot and take the gate receipt.
#
# Why this exists: the first main run stopped at 15:54:05 on 2 December 2026 on an nvlddmkm 153, and that event sits
# after the window start of the 13:13 boot, so the gate can never pass on that boot again. The author chose to reboot
# rather than re-base the window, which makes the boot's own last hardware event the window start once more. The
# qualification taken on the 13:13 boot certifies that boot's window, so it is re-taken here.
#
# The main runs are NOT started here: each is about three hours and is started by hand so that it can be watched.
# The service must already be up on -Port; see the runbook in README section 10.
param(
    [string]$Repo = 'F:\AIJADE\.research\worktrees\p2a-live2d',
    [int]$Port = 11500,
    [string]$Model = 'llama3.1:8b',
    [string]$Bank = 'F:\AIJADE\.research\cache\aijade-p2a-executable-20261111\bank-02\manifest.json',
    [string]$Commit = ''
)
$ErrorActionPreference = 'Stop'
$env:PATH = 'C:\Users\user\.dotnet;' + $env:PATH
Set-Location $Repo
# git is not on this host's PATH, so the runner cannot read the commit itself and records "unknown"; it is pinned here
# instead, the same way the 2 December receipts were pinned.
if ($Commit) { $env:AIJADE_GIT_COMMIT = $Commit }
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$exe = 'tools\Aijade.Rqc\bin\Release\net10.0\Aijade.Rqc.dll'

# 1. the service must answer, and the card must be empty before the first load
# -DisableKeepAlive on every call: a pooled connection to the research port outlives the call and the gate counts an
# established connection to that port as a client, so the script would otherwise fail its own check.
$version = (Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/version" -TimeoutSec 10 -DisableKeepAlive).version
"service $version on port $Port"
$body = @{ model = $Model; keep_alive = 0 } | ConvertTo-Json
try { Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/generate" -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 120 -DisableKeepAlive | Out-Null } catch { }
Start-Sleep -Seconds 3
"resident after unload: " + (((Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/ps" -TimeoutSec 10 -DisableKeepAlive).models | Measure-Object).Count)

# 2. the qualification, once per verifier template, into fresh directories so the 2 December receipts stay untouched.
# --out is the parent: the command appends the configuration id, which is where the model's colon becomes a dash.
foreach ($template in @('A', 'B')) {
    $out = "experiments\p2-a\qualification\reboot-20261207"
    & dotnet $exe qualify --model $Model --verify-template $template --ollama-base-url "http://127.0.0.1:$Port" `
        --out $out --public-bank $Bank --num-ctx 4096 --max-reply-tokens 4096 --trials 30 --tasks 12 --seed 42
    "qualification $template exit=$LASTEXITCODE"
}

# 3. the gate, on the new boot
$receipt = "experiments\p2-a\department-20261202\receipts\W4-main-run-A-$stamp.json"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Repo 'experiments\p2-a\department-20261202\W4-exclusivity-gate.ps1') `
    -Port $Port -Phase main-run-A -Out (Join-Path $Repo $receipt)

# 4. what the record needs next
"receipts:"
Get-ChildItem "experiments\p2-a\qualification\reboot-20261207" -Recurse -Filter receipt.json | ForEach-Object {
    $h = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    "  $($_.FullName)  $h"
}
$h = (Get-FileHash (Join-Path $Repo $receipt) -Algorithm SHA256).Hash.ToLowerInvariant()
"  $receipt  $h"
