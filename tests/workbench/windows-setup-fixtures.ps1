$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/../../scripts/windows/setup-functions.ps1"
# Only this fixture replaces process results. Real probes run separately in Windows/WSL CI.
function Find-SetupCommand([string[]]$Names) { return $Names[0] }
$script:state = 'ready'
function Invoke-SetupProbe([string]$File, [string[]]$Arguments, [string]$InputText, [int]$Timeout=40) {
    $text = ''
    $code = 0
    if ($script:state -eq 'missing') { return @{code=127;text='missing';error=''} }
    switch -Regex ($File) {
        'node.exe$' { $text='v24.0.0' }
        'pnpm.cmd$' { $text='11.7.0' }
        'dsh.cmd$' { $text=if($script:state -eq 'wrongDsh'){'0.2.1-rc.2'}else{'0.2.1-rc.3'} }
        'wsl.exe$' {
            if ($Arguments[0] -eq '--list') { $text="U`0b`0u`0n`0t`0u`0-`02`04`0.`00`04`0`r`0`n`0" }
            else {
                $text="os`tubuntu:24.04`nkernel`t6.6-microsoft-standard-WSL2`nuid`t1000`nuser`tscience`nusers`tscience`npackages`t`npython`tok`nr`tok`ninit`tsystemd`nservices`tok`nlinger`tok`ncpu`tok`nmemory`tok`nisolation`tok`n"
                if ($script:state -eq 'root') { $text=$text.Replace("uid`t1000","uid`t0") }
                if ($script:state -eq 'wrongUbuntu') { $text=$text.Replace('ubuntu:24.04','ubuntu:22.04') }
                if ($script:state -eq 'wsl1') { $text=$text.Replace('microsoft-standard-WSL2','Microsoft') }
                if ($script:state -eq 'unprepared') { $text=$text.Replace("packages`t`n","packages`tpython3-matplotlib`n").Replace("init`tsystemd","init`tinit").Replace("isolation`tok","isolation`tmissing") }
            }
        }
        default { $text='ready' }
    }
    return @{code=$code;text=$text;error=''}
}
function Assert($Value, $Message) { if (!$Value) { throw $Message } }
$r = Get-WorkbenchSetupReport Native Ubuntu-24.04 '' $true
Assert $r.ready 'Complete native fixture should be ready'
$script:state='missing'
$r = Get-WorkbenchSetupReport Native Ubuntu-24.04 '' $true
Assert (!$r.ready) 'Missing native tools should block'
Assert (@($r.checks | Where-Object { !$_.ok -and $_.url -and $_.action }).Count -eq 8) 'Every missing dependency needs an entry point'
$script:state='wrongDsh'
$r = Get-WorkbenchSetupReport Native Ubuntu-24.04 '' $false
Assert (!$r.ready -and !($r.checks | Where-Object id -eq dsh).ok) 'DSH compatibility must be checked'
foreach ($state in @('ready','root','wrongUbuntu','wsl1','unprepared')) {
    $script:state=$state
    $r = Get-WorkbenchSetupReport WSL2 Ubuntu-24.04 '' $false
    Assert ($r.distributions -contains 'Ubuntu-24.04') 'Decode WSL UTF-16LE output'
    Assert ($r.ready -eq ($state -eq 'ready')) "Wrong readiness for $state"
}
'SETUP_FIXTURES_PASS'
