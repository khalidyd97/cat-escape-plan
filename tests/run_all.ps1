# Runs every automatic test at the same time and shows the results.
# Usage:  powershell -ExecutionPolicy Bypass -File tests\run_all.ps1
param([string]$Godot = "$env:USERPROFILE\tools\Godot\Godot_v4.7.2-stable_win64_console.exe")
$project = Split-Path $PSScriptRoot
$jobs = @(@("rules", "--script tests/rules_test.gd"), @("menus", "--fixed-fps 60 --script tests/flow.gd -- menus"))
foreach ($seed in 7, 8, 9) { $jobs += , @("long$seed", "--fixed-fps 60 --script tests/flow.gd -- long $seed 2300") }
# 180 random tracks of 6 km: 120 with a decision every 0.1 s, 60 with every 0.2 s
for ($i = 0; $i -lt 9; $i++) { $ticks = if ($i -lt 6) { 12 } else { 24 }; $jobs += , @("fair$i", "--script tests/fairness.gd -- $($i * 1000 + 1) 20 6000 $ticks") }
$out = Join-Path ([IO.Path]::GetTempPath()) ("cat_tests_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory $out | Out-Null
$running = foreach ($j in $jobs) {
	$p = Start-Process $Godot -ArgumentList "--headless --path `"$project`" $($j[1])" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$out\$($j[0]).txt" -RedirectStandardError "$out\$($j[0]).err"
	$null = $p.Handle
	[pscustomobject]@{ Name = $j[0]; Process = $p }
}
$bad = 0
foreach ($r in $running) {
	if (-not $r.Process.WaitForExit(120000)) { $r.Process.Kill(); "TIMEOUT $($r.Name)"; $bad++; continue }
	Get-Content "$out\$($r.Name).txt" | Where-Object { $_ -match "PASS|FAIL|IMPOSSIBLE|seed" }
	$errors = Get-Content "$out\$($r.Name).err" | Where-Object { $_ -match "SCRIPT ERROR|Parse Error" }
	if ($errors) { $errors | Select-Object -First 5 }
	if ($r.Process.ExitCode -ne 0 -or $errors) { $bad++ }
}
Remove-Item -Recurse -Force $out
if ($bad) { "$bad test groups FAILED"; exit 1 } else { "All $($jobs.Count) test groups passed"; exit 0 }
