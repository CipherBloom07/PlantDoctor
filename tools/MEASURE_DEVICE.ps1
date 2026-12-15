param([string]$Serial="",[int]$Runs=5,[switch]$ConfirmStop,[string]$Out="mundawise-device-performance.json")
$ErrorActionPreference="Stop"
if (-not $ConfirmStop) { throw "Pass -ConfirmStop to allow force-stopping MundaWise only. Save your work first." }
if ($Runs -lt 3 -or $Runs -gt 20) { throw "Use 3 to 20 runs." }
if (-not (Get-Command adb -ErrorAction SilentlyContinue)) { throw "ADB_NOT_FOUND" }
$target=@()
if ($Serial) { $target=@("-s",$Serial) }
function Run-Adb([string[]]$ArgsList) {
    $result = & adb @target @ArgsList 2>&1
    if ($LASTEXITCODE -ne 0) { throw "ADB_COMMAND_FAILED: $($result -join ' ')" }
    return ($result -join "`n")
}
$pkg="zw.farmhandy.plantdoctor.dev"
$component="$pkg/zw.farmhandy.plantdoctor.MainActivity"
$null=Run-Adb @("shell","pm","path",$pkg)
$sdk=(Run-Adb @("shell","getprop","ro.build.version.sdk")).Trim()
$model=(Run-Adb @("shell","getprop","ro.product.model")).Trim()
$ram=(Run-Adb @("shell","cat","/proc/meminfo") -split "`n" | Select-String "^MemTotal:").Line
$samples=@()
for($i=1;$i -le $Runs;$i++){
    $null=Run-Adb @("shell","am","force-stop",$pkg)
    $launch=Run-Adb @("shell","am","start","-W","-n",$component)
    if($launch -notmatch "Status:\s*ok" -or $launch -notmatch "TotalTime:\s*(\d+)"){throw "STARTUP_TIMING_UNAVAILABLE: $launch"}
    $ms=[int]$Matches[1]
    Start-Sleep -Milliseconds 700
    $memory=Run-Adb @("shell","dumpsys","meminfo",$pkg)
    $pss=$null
    if($memory -match "TOTAL PSS:\s*(\d+)"){ $pss=[int]$Matches[1] }
    elseif($memory -match "(?m)^\s*TOTAL\s+(\d+)"){ $pss=[int]$Matches[1] }
    $samples+= [pscustomobject]@{run=$i;launch_ms=$ms;home_pss_kib=$pss}
}
$sorted=@($samples.launch_ms | Sort-Object)
$median=if($Runs%2){$sorted[[int][Math]::Floor($Runs/2)]}else{($sorted[$Runs/2-1]+$sorted[$Runs/2])/2}
$report=[ordered]@{device_model=$model;android_api=$sdk;device_memory=$ram;samples=$samples;median_launch_ms=$median;all_launch_under_4000_ms=(@($samples | Where-Object {$_.launch_ms -ge 4000}).Count -eq 0);scope="Debug cold process launch; home-screen PSS snapshot only. Not peak diagnosis memory or inference.";production_ready=$false}
$report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Out -Encoding UTF8
$report | ConvertTo-Json -Depth 5
