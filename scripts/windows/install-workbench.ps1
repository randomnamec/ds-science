[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$Profile = 'web',
    [string]$Package
)
$ErrorActionPreference = 'Stop'
$dsh = Get-Command dsh.cmd, dsh.exe, dsh -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$dsh) { throw 'Install DSH 0.2.1-rc.2 and Node.js 24 or later, then reopen this terminal.' }
if (!$Package) {
    $Package = 'git+https://github.com/randomnamec/ds-science.git#main'
} elseif (!(Test-Path -LiteralPath $Package -PathType Leaf)) {
    throw "Package does not exist: $Package"
} else {
    $Package = (Resolve-Path -LiteralPath $Package).Path
}
& $dsh.Source plugin --profile $Profile add $Package
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Write-Host 'Installed. Close the running DSH instance, then run start-workbench.ps1.'
