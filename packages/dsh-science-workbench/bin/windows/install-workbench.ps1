[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Profile = 'web',
    [string]$Package,
    [ValidateSet('Native','WSL2')][string]$Runtime,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$')][string]$Distribution = 'Ubuntu-24.04',
    [ValidatePattern('^[a-z_][a-z0-9_-]{0,31}$')][string]$LinuxUser,
    [switch]$CheckOnly,
    [switch]$Json,
    [switch]$NonInteractive
)
$ErrorActionPreference = 'Stop'
if ($LinuxUser -eq 'root') { throw 'Choose an ordinary Linux user.' }
if ($Json -and !$CheckOnly) { throw '-Json requires -CheckOnly.' }
if ($Package -and !(Test-Path -LiteralPath $Package -PathType Leaf)) { throw "Package does not exist: $Package" }
. (Join-Path $PSScriptRoot 'setup-functions.ps1')
Update-SetupPath
$dshDirectory = if ($env:DSH_HOME) { $env:DSH_HOME } else { Join-Path $env:USERPROFILE '.dsh' }
$preferenceDirectory = Join-Path $dshDirectory 'science-windows'
$preference = Join-Path $preferenceDirectory "$Profile.json"
$interactive = !$NonInteractive -and !$CheckOnly
if (!$Runtime) {
    $Runtime = 'Native'
    if ($interactive) {
        Write-Host 'Science Workbench - Windows setup'
        Write-Host '1. Windows native: PowerShell, Windows Python/R and plotting'
        Write-Host '2. WSL2: Windows interface, Ubuntu 24.04 LTS computation and plotting'
        do { $choice = Read-SetupAnswer 'Choose 1 or 2 [1]' } while ($choice -notin @('','1','2'))
        if ($choice -eq '2') { $Runtime = 'WSL2' }
    }
}
if ($interactive -and $Runtime -eq 'WSL2') {
    $installed = @(Get-SetupDistributions)
    if ($installed.Count) {
        Write-Host "Installed distributions: $($installed -join ', ')"
        if (!$PSBoundParameters.ContainsKey('Distribution') -and $installed -cnotcontains $Distribution) {
            foreach ($name in $installed | Where-Object { $_ -match '^Ubuntu' }) {
                $probe = Get-UbuntuSetupReport $name $LinuxUser
                if ($probe.values.os -eq 'ubuntu:24.04') { $Distribution = $name; break }
            }
        }
        Write-Host "Selected: $Distribution"
        if ($installed.Count -gt 1) {
            $chosen = Read-SetupAnswer "Ubuntu 24.04 distribution name [$Distribution]"
            if ($chosen) {
                if ($chosen -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$') { throw 'Invalid distribution name.' }
                $Distribution = $chosen
            }
        }
    }
}
while ($true) {
    $report = Get-WorkbenchSetupReport $Runtime $Distribution $LinuxUser (!$Package)
    if ($interactive -and $Runtime -eq 'WSL2' -and !$LinuxUser -and $report.linux.uid -eq '0' -and $report.linux.users) {
        $users = @($report.linux.users -split ',' | Where-Object { $_ -match '^[a-z_][a-z0-9_-]{0,31}$' })
        if ($users.Count -eq 1) { $LinuxUser = $users[0]; continue }
        Write-Host "Ordinary Ubuntu users: $($users -join ', ')"
        $chosen = Read-SetupAnswer 'Choose an existing username'
        if ($users -ccontains $chosen) { $LinuxUser = $chosen; continue }
    }
    if ($Json) { $report | ConvertTo-Json -Depth 8 } else { Show-WorkbenchSetupReport $report }
    if ($CheckOnly) { if ($report.ready) { exit 0 }; exit 2 }
    if ($report.ready) { break }
    if (!$interactive) { Write-Host 'Environment is not ready. Reopen without -NonInteractive for installation choices.'; exit 2 }
    $actions = @($report.checks | Where-Object { !$_.ok } | Select-Object -ExpandProperty action -Unique)
    Write-Host "`nChoose an item to install or configure (installers may ask for confirmation or a password):"
    for ($index=0; $index -lt $actions.Count; $index++) {
        $item = $report.checks | Where-Object { $_.action -eq $actions[$index] } | Select-Object -First 1
        Write-Host "$($index+1). $($item.title)"
    }
    Write-Host 'R. Detect again   Q. Exit and continue later'
    $answer = Read-SetupAnswer 'Selection'
    if ($answer -eq 'q') { exit 2 }
    $number = 0
    if ([int]::TryParse($answer,[ref]$number) -and $number -ge 1 -and $number -le $actions.Count) {
        try { Invoke-WorkbenchSetupAction $actions[$number-1] $Distribution $LinuxUser }
        catch { Write-Host $_.Exception.Message }
    }
}
if ($interactive -and (Read-SetupAnswer "Ready. Install Science Workbench into profile '$Profile'? [Y/n]") -eq 'n') { exit 2 }
$dsh = Find-SetupCommand @('dsh.cmd','dsh.exe','dsh')
$source = if ($Package) { (Resolve-Path -LiteralPath $Package).Path } else { 'git+https://github.com/randomnamec/ds-science.git#main' }
& $dsh plugin --profile $Profile add $source
if ($LASTEXITCODE) { exit $LASTEXITCODE }
# Persist only after both preflight and plugin installation succeed.
$directories = @('python.exe','Rscript.exe','node.exe','dsh.cmd','pnpm.cmd' | ForEach-Object {
    $path = Find-SetupCommand @($_)
    if ($path) { Split-Path $path }
} | Select-Object -Unique)
New-Item -ItemType Directory -Force $preferenceDirectory | Out-Null
@{runtime=$Runtime;distribution=$Distribution;user=$LinuxUser;executableDirectories=$directories} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $preference -Encoding UTF8
Write-Host 'Installed. Close the running DSH instance, then double-click start-workbench.cmd.'
Write-Host 'The selection is the default for new projects. Existing project choices are retained.'
