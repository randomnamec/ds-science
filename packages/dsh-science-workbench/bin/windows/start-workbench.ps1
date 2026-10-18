[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$Profile = 'web',
    [string]$HostAddress,
    [ValidateRange(0,65535)]
    [int]$Port = 0,
    [switch]$NoOpen,
    [ValidateSet('Native','WSL2')]
    [string]$Runtime,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$')]
    [string]$Distribution = 'Ubuntu-24.04',
    [ValidatePattern('^(?:[a-z_][a-z0-9_-]{0,31})?$')]
    [string]$LinuxUser
)
$ErrorActionPreference = 'Stop'
$dshDirectory = if ($env:DSH_HOME) { $env:DSH_HOME } else { Join-Path $env:USERPROFILE '.dsh' }
$preference = Join-Path (Join-Path $dshDirectory 'science-windows') "$Profile.json"
if (Test-Path -LiteralPath $preference -PathType Leaf) {
    $saved = Get-Content -LiteralPath $preference -Raw | ConvertFrom-Json
    $directories = @($saved.executableDirectories | Where-Object { $_ -and [IO.Path]::IsPathRooted($_) -and (Test-Path -LiteralPath $_ -PathType Container) })
    if ($directories.Count) { $env:PATH = ($directories -join ';') + ';' + $env:PATH }
}
$dsh = Get-Command dsh.cmd, dsh.exe, dsh -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$dsh) { throw 'DSH is missing. Double-click install-workbench.cmd to detect and install dependencies.' }
if (!$Runtime -and (Test-Path -LiteralPath $preference -PathType Leaf)) {
    $Runtime = $saved.runtime
    $Distribution = $saved.distribution
    $LinuxUser = $saved.user
}
if ($Runtime) {
    if ($Runtime -notin @('Native','WSL2')) { throw 'Invalid saved runtime.' }
    if ($Distribution -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$') { throw 'Invalid saved WSL distribution.' }
    if ($LinuxUser -and ($LinuxUser -eq 'root' -or $LinuxUser -notmatch '^[a-z_][a-z0-9_-]{0,31}$')) { throw 'Choose an ordinary Linux user.' }
    $env:SCIENCE_WINDOWS_RUNTIME = $Runtime
    $env:SCIENCE_WSL_DISTRIBUTION = $Distribution
    $env:SCIENCE_WSL_USER = $LinuxUser
}
$launch = @('--profile', $Profile)
if ($HostAddress) { $launch += @('--host', $HostAddress) }
if ($Port) { $launch += @('--port', "$Port") }
if ($NoOpen) { $launch += '--no-open' }
& $dsh.Source @launch
exit $LASTEXITCODE
