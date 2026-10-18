[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$Profile = 'web',
    [string]$HostAddress,
    [ValidateRange(0,65535)]
    [int]$Port = 0,
    [switch]$NoOpen
)
$ErrorActionPreference = 'Stop'
$dsh = Get-Command dsh.cmd, dsh.exe, dsh -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$dsh) { throw 'DSH is not installed or is missing from PATH. Install DSH 0.2.1-rc.2, then reopen this terminal.' }
$launch = @('--profile', $Profile)
if ($HostAddress) { $launch += @('--host', $HostAddress) }
if ($Port) { $launch += @('--port', "$Port") }
if ($NoOpen) { $launch += '--no-open' }
& $dsh.Source @launch
exit $LASTEXITCODE
