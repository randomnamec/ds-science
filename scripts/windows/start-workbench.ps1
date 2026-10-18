[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$Profile = 'web'
)
$ErrorActionPreference = 'Stop'
$dsh = Get-Command dsh.cmd, dsh.exe, dsh -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$dsh) { throw 'DSH is not installed or is missing from PATH. Install DSH 0.2.1-rc.2, then reopen this terminal.' }
& $dsh.Source --profile $Profile
exit $LASTEXITCODE
