# W4 - exclusivity gate for the P2-A run on the department computer.
#
# Rewritten on 2 December 2026 for the control standard of 1 December 2026 (section 4) and the tooling review of
# 26 November 2026. The 24 November script had six defects; each is repaired here and named in the receipt:
#   TOOL-28  the window is no longer a fixed 24-hour look-back. It starts at the last hardware-error event of the boot
#            itself, that event is listed as disclosed history, anything after it fails, and the strict 24-hour count is
#            reported beside it so the receipt carries both readings.
#   TOOL-29  per-process GPU memory is read from the GPU performance counters instead of nvidia-smi's [N/A]; a second
#            Ollama process or a listener on the historical port 11434 is a finding; unreadable counters are a finding.
#   TOOL-30  an established connection to the research port is a finding, and local clients are taken from connections
#            whose remote port is the research port - not from the server's own listening socket.
#   TOOL-31  both worklist models are accepted as research models; empty rows are filtered.
#   TOOL-32  only "no matching events" counts as an empty result; every other query error is a finding.
#   TOOL-33  the receipt is always written, without a byte-order mark, and cites the boot it belongs to.
#
# Usage: powershell -ExecutionPolicy Bypass -File W4-exclusivity-gate.ps1 [-Port 11500] [-Phase qualification] [-Out receipt.json]
# Exit code 0 = PASS, 1 = FAIL. A FAIL means the run does not start.

param(
    [int]$Port = 11500,
    [string]$Phase = 'qualification',
    [string]$Out = '',
    [string[]]$ResearchModel = @('llama3.1:8b', 'qwen2.5-coder:7b-instruct'),
    [int]$HistoricalPort = 11434,
    [int]$BootWindowSeconds = 180,
    [int]$ThresholdMiB = 256
)

$ErrorActionPreference = 'Stop'
$findings = New-Object System.Collections.Generic.List[string]
$history = New-Object System.Collections.Generic.List[object]
$now = Get-Date

function Add-Finding([string]$text) { $script:findings.Add($text) | Out-Null }

# --- events -------------------------------------------------------------------------------------------------------
function Get-Events([string]$logName, [int]$id, [string]$provider, [datetime]$since) {
    $filter = @{ LogName = $logName; Id = $id; StartTime = $since }
    if ($provider) { $filter['ProviderName'] = $provider }
    try {
        $events = @(Get-WinEvent -FilterHashtable $filter -ErrorAction Stop)
        return @{ Ok = $true; Events = $events; Error = $null }
    } catch {
        # TOOL-32: only "no matching events" is an empty result. Anything else is a finding, never a silent zero.
        $message = $_.Exception.Message
        if ($message -match 'No events were found that match the specified selection criteria') {
            return @{ Ok = $true; Events = @(); Error = $null }
        }
        return @{ Ok = $false; Events = @(); Error = $message }
    }
}

$os = Get-CimInstance Win32_OperatingSystem
$bootTime = $os.LastBootUpTime

# The boot's own hardware-error events, and the instant the check window starts.
$bootFrom = $bootTime.AddSeconds(-5)
$bootNv = Get-Events 'System' 153 'nvlddmkm' $bootFrom
$bootWhea = Get-Events 'System' 17 'Microsoft-Windows-WHEA-Logger' $bootFrom
foreach ($r in @($bootNv, $bootWhea)) {
    if (-not $r.Ok) { Add-Finding "event query failed: $($r.Error)" }
}
$bootEvents = @()
foreach ($e in @($bootNv.Events) + @($bootWhea.Events)) {
    if ($e.TimeCreated -le $bootTime.AddSeconds($BootWindowSeconds)) { $bootEvents += $e }
}
$windowStart = $bootTime
if ($bootEvents.Count -gt 0) {
    $windowStart = ($bootEvents | Sort-Object TimeCreated | Select-Object -Last 1).TimeCreated
    foreach ($e in $bootEvents) {
        $history.Add(@{ time = $e.TimeCreated.ToString('o'); id = $e.Id; provider = $e.ProviderName; note = 'logged during the boot itself; disclosed history, not counted as a failure' })
    }
}

$afterNv = Get-Events 'System' 153 'nvlddmkm' $windowStart
$afterWhea = Get-Events 'System' 17 'Microsoft-Windows-WHEA-Logger' $windowStart
foreach ($r in @($afterNv, $afterWhea)) {
    if (-not $r.Ok) { Add-Finding "event query failed: $($r.Error)" }
}
$after = @(@($afterNv.Events) + @($afterWhea.Events) | Where-Object { $_.TimeCreated -gt $windowStart })
if ($after.Count -gt 0) { Add-Finding ("$($after.Count) hardware error event(s) after the window start $($windowStart.ToString('o'))") }

# Strict reading, reported beside the window reading and unchanged from 24 November.
$strictFrom = $now.AddHours(-24)
$strictNv = Get-Events 'System' 153 'nvlddmkm' $strictFrom
$strictWhea = Get-Events 'System' 17 'Microsoft-Windows-WHEA-Logger' $strictFrom
foreach ($r in @($strictNv, $strictWhea)) {
    if (-not $r.Ok) { Add-Finding "strict-window event query failed: $($r.Error)" }
}
$strictCount = @($strictNv.Events).Count + @($strictWhea.Events).Count

# --- GPU ----------------------------------------------------------------------------------------------------------
$gpu = @()
try {
    $smi = & nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv,noheader 2>$null
    foreach ($line in @($smi)) {
        $parts = $line -split ',\s*'
        if ($parts.Count -ge 4) {
            $gpu += @{ name = $parts[0]; driver = $parts[1]; memoryTotal = $parts[2]; memoryUsed = $parts[3] }
        }
    }
} catch { Add-Finding "nvidia-smi failed: $($_.Exception.Message)" }
if ($gpu.Count -eq 0) { Add-Finding 'no GPU reported by nvidia-smi' }

$compute = @()
try {
    $rows = & nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader 2>$null
    foreach ($line in @($rows)) {
        if (-not $line) { continue }
        $parts = $line -split ',\s*'
        if ($parts.Count -lt 2) { continue }
        $compute += @{ pid = [int]$parts[0]; process = $parts[1]; memoryMiB = $null }
    }
} catch { Add-Finding "nvidia-smi compute-apps query failed: $($_.Exception.Message)" }

# TOOL-29: nvidia-smi reports [N/A] for per-process memory under the Windows display driver model, so it is read from
# the GPU performance counters instead. A counter set that cannot be read is a finding, not a zero.
$countersRead = $false
try {
    $perProc = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory -ErrorAction Stop)
    $countersRead = $true
    $byPid = @{}
    foreach ($c in $perProc) {
        if ($c.Name -match '^pid_(\d+)') {
            $pidValue = [int]$Matches[1]
            $bytes = 0
            foreach ($property in $c.CimInstanceProperties) {
                if ($property.Name -like 'DedicatedUsage*' -or $property.Name -like 'LocalUsage*' -or $property.Name -like 'SharedUsage*') {
                    $bytes += [int64]$property.Value
                }
            }
            if ($byPid.ContainsKey($pidValue)) { $byPid[$pidValue] += $bytes } else { $byPid[$pidValue] = $bytes }
        }
    }
    foreach ($row in $compute) {
        if ($byPid.ContainsKey($row.pid)) { $row.memoryMiB = [math]::Round($byPid[$row.pid] / 1MB, 1) }
    }
} catch {
    Add-Finding "GPU process counters could not be read ($($_.Exception.Message)); per-process GPU memory is unknown"
}

# A desktop process holds a few MiB of graphics memory as a matter of course; a compute consumer holds hundreds. Only
# processes above the threshold are findings, and a process whose size could not be read is a finding, because the gate
# cannot then tell a browser tab from a second training job.
$researchProcesses = @($compute | Where-Object { $_.process -match 'ollama' })
$small = @()
$compositor = @()
foreach ($row in $compute) {
    if ($row.process -match 'ollama') { continue }
    # dwm is the desktop compositor. It holds graphics memory in proportion to what is on screen, cannot be closed, and
    # does no compute, so it is excluded by name and listed in the receipt instead of being counted as a co-tenant.
    if ($row.process -match '\\dwm\.exe$') { $compositor += $row; continue }
    if ($null -eq $row.memoryMiB) {
        Add-Finding "a process holds a GPU context and its memory could not be read: pid $($row.pid) $($row.process)"
        continue
    }
    if ($row.memoryMiB -ge $ThresholdMiB) {
        Add-Finding "another process holds $($row.memoryMiB) MiB of GPU memory: pid $($row.pid) $($row.process)"
    } else {
        $small += $row
    }
}

# --- service and connections --------------------------------------------------------------------------------------
$listeners = @()
try {
    $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { $_.LocalPort -in @($Port, $HistoricalPort) })
} catch { Add-Finding "listening-port query failed: $($_.Exception.Message)" }

$onResearch = @($listeners | Where-Object { $_.LocalPort -eq $Port })
if ($onResearch.Count -eq 0) { Add-Finding "nothing is listening on the research port $Port" }

$onHistorical = @($listeners | Where-Object { $_.LocalPort -eq $HistoricalPort })
if ($onHistorical.Count -gt 0) { Add-Finding "something is listening on the historical port $HistoricalPort (the plan requires it to be free)" }

# TOOL-30: an established connection to the research port is a client, whichever way the socket is recorded.
$established = @()
try {
    $all = @(Get-NetTCPConnection -State Established -ErrorAction Stop)
    $established = @($all | Where-Object { $_.LocalPort -eq $Port -or $_.RemotePort -eq $Port })
} catch { Add-Finding "established-connection query failed: $($_.Exception.Message)" }
$clients = @($established | Where-Object { $_.RemotePort -eq $Port })
if ($clients.Count -gt 0) {
    foreach ($c in $clients) {
        $owner = try { (Get-Process -Id $c.OwningProcess -ErrorAction Stop).ProcessName } catch { "pid $($c.OwningProcess)" }
        Add-Finding "a client is already connected to port $Port ($owner, pid $($c.OwningProcess))"
    }
}

$resident = @()
try {
    $ps = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/ps" -TimeoutSec 10 -ErrorAction Stop
    $resident = @($ps.models | Where-Object { $_.name -or $_.model } | ForEach-Object { if ($_.name) { $_.name } else { $_.model } })
} catch {
    Add-Finding "the service on port $Port did not answer /api/ps ($($_.Exception.Message))"
}
foreach ($name in $resident) {
    if ($ResearchModel -notcontains $name) { Add-Finding "a non-research model is resident: $name" }
}

$serviceVersion = $null
try { $serviceVersion = (Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/version" -TimeoutSec 10).version } catch { Add-Finding "the service did not answer /api/version ($($_.Exception.Message))" }

# --- receipt ------------------------------------------------------------------------------------------------------
$verdict = if ($findings.Count -eq 0) { 'PASS' } else { 'FAIL' }
$receipt = [hashtable]::new()
$receipt['schema'] = 'aijade.p2-a.exclusivity-gate.v2'
# The script is identified by its own hash: two receipts of the same schema are not the same check, and the one taken
# before the compositor exclusion must stay distinguishable from the one after it.
$receipt['gateScript'] = [hashtable]@{ path = $PSCommandPath; sha256 = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant() }
$receipt['generatedAt'] = $now.ToString('o')
$receipt['phase'] = $Phase
$receipt['port'] = $Port
$receipt['host'] = $env:COMPUTERNAME
$receipt['verdict'] = $verdict
$receipt['findings'] = @($findings | ForEach-Object { $_ })
$afterRows = New-Object System.Collections.ArrayList
foreach ($e in $after) {
    if ($null -eq $e) { continue }
    [void]$afterRows.Add(@{ time = $e.TimeCreated.ToString('o'); id = $e.Id; provider = $e.ProviderName })
}
$window = [hashtable]::new()
$window['rule'] = 'TOOL-28: the window starts at the last hardware-error event of the boot itself; that event is disclosed history; anything after it fails'
$window['bootTime'] = $bootTime.ToString('o')
$window['windowStart'] = $windowStart.ToString('o')
$window['bootWindowSeconds'] = $BootWindowSeconds
$window['eventsAfterWindow'] = @($afterRows)
$strict = [hashtable]::new()
$strict['rule'] = 'the 24 November reading, unchanged: any nvlddmkm 153 or WHEA 17 in the last 24 hours fails'
$strict['from'] = $strictFrom.ToString('o')
$strict['count'] = $strictCount
$strict['nvlddmkm153'] = @($strictNv.Events).Count
$strict['whea17'] = @($strictWhea.Events).Count
$window['strict24h'] = $strict
$window['history'] = @($history | ForEach-Object { $_ })
$receipt['window'] = $window
$gpuBlock = [hashtable]::new()
$gpuBlock['devices'] = @($gpu | ForEach-Object { $_ })
$gpuBlock['computeApps'] = @($compute | ForEach-Object { $_ })
$gpuBlock['perProcessCountersRead'] = $countersRead
$gpuBlock['researchProcesses'] = @($researchProcesses | ForEach-Object { $_ })
$gpuBlock['thresholdMiB'] = $ThresholdMiB
$gpuBlock['compositorExcluded'] = @($compositor | ForEach-Object { $_ })
$gpuBlock['belowThreshold'] = @($small | ForEach-Object { $_ })
$receipt['gpu'] = $gpuBlock
$listenerRows = New-Object System.Collections.ArrayList
foreach ($l in $listeners) { if ($null -ne $l) { [void]$listenerRows.Add(@{ port = $l.LocalPort; pid = $l.OwningProcess }) } }
$clientRows = New-Object System.Collections.ArrayList
foreach ($c in $clients) { if ($null -ne $c) { [void]$clientRows.Add(@{ pid = $c.OwningProcess; remotePort = $c.RemotePort }) } }
$service = [hashtable]::new()
$service['version'] = $serviceVersion
$service['residentModels'] = @($resident | ForEach-Object { $_ })
$service['listeners'] = @($listenerRows)
$service['establishedClients'] = @($clientRows)
$receipt['service'] = $service
$receipt['repairs'] = @('TOOL-28', 'TOOL-29', 'TOOL-30', 'TOOL-31', 'TOOL-32', 'TOOL-33')

$json = $receipt | ConvertTo-Json -Depth 8
if (-not $Out) {
    $folder = Join-Path $PSScriptRoot 'receipts'
    if (-not (Test-Path $folder)) { New-Item -ItemType Directory -Path $folder | Out-Null }
    $Out = Join-Path $folder ("W4-{0}-{1}.json" -f $Phase, $now.ToString('yyyyMMdd-HHmmss'))
}
# TOOL-33: always written, UTF-8 without a byte-order mark, whether the verdict is PASS or FAIL.
[System.IO.File]::WriteAllText($Out, $json + "`n", (New-Object System.Text.UTF8Encoding($false)))

$sha = (Get-FileHash -Algorithm SHA256 -Path $Out).Hash.ToLower()
Write-Output "verdict  $verdict"
Write-Output "receipt  $Out"
Write-Output "sha256   $sha"
if ($findings.Count -gt 0) {
    Write-Output 'findings'
    foreach ($f in $findings) { Write-Output "  - $f" }
}
Write-Output ("strict 24h: {0} event(s) (nvlddmkm153 {1}, whea17 {2}); window start {3}" -f $strictCount, @($strictNv.Events).Count, @($strictWhea.Events).Count, $windowStart.ToString('o'))
if ($verdict -eq 'PASS') { exit 0 } else { exit 1 }

