param(
  [string]$TaskName = "EV-Live-Connector-Hourly",
  [string]$BatPath = "",
  [int]$IntervalMinutes = 15
)

if (-not $BatPath) {
  $BatPath = Join-Path $PSScriptRoot "run_extract_live.bat"
}

if (-not (Test-Path $BatPath)) {
  throw "Batch file not found: $BatPath"
}

$action = New-ScheduledTaskAction -Execute $BatPath -WorkingDirectory (Split-Path $BatPath -Parent)

# Runs at :05, then every IntervalMinutes (default 15 -> :05, :20, :35, :50).
$offsets = @(5)
while ($offsets[-1] + $IntervalMinutes -lt 60) {
  $offsets += $offsets[-1] + $IntervalMinutes
}

$now = Get-Date
$hourStart = $now.Date.AddHours($now.Hour)
$start = $null
foreach ($offset in $offsets) {
  $candidate = $hourStart.AddMinutes($offset)
  if ($now -lt $candidate) {
    $start = $candidate
    break
  }
}
if (-not $start) {
  $start = $hourStart.AddHours(1).AddMinutes($offsets[0])
}

$trigger = New-ScheduledTaskTrigger -Once -At $start `
  -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) `
  -RepetitionDuration (New-TimeSpan -Days 9999)

$settings = New-ScheduledTaskSettingsSet `
  -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries `
  -StartWhenAvailable `
  -MultipleInstances IgnoreNew `
  -RestartCount 3 `
  -RestartInterval (New-TimeSpan -Minutes 5) `
  -ExecutionTimeLimit (New-TimeSpan -Minutes ([Math]::Max($IntervalMinutes - 1, 10))) `
  -WakeToRun

Register-ScheduledTask `
  -TaskName $TaskName `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Description "TDX live connector extraction every $IntervalMinutes minutes" `
  -Force | Out-Null

Enable-ScheduledTask -TaskName $TaskName | Out-Null
Write-Output "Registered task: $TaskName (every $IntervalMinutes minutes)"
Write-Output "Batch: $BatPath"
Get-ScheduledTaskInfo -TaskName $TaskName | Select-Object LastRunTime, LastTaskResult, NextRunTime | Format-List
