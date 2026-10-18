[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$Profile = 'web',
    [string]$Package,
    [ValidateSet('Native','WSL2')]
    [string]$Runtime,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$')]
    [string]$Distribution = 'Ubuntu-24.04',
    [ValidatePattern('^[a-z_][a-z0-9_-]{0,31}$')]
    [string]$LinuxUser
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
if ($Runtime) {
    $dshDirectory = if ($env:DSH_HOME) { $env:DSH_HOME } else { Join-Path $env:USERPROFILE '.dsh' }
    $preferenceDirectory = Join-Path $dshDirectory 'science-windows'
    New-Item -ItemType Directory -Force $preferenceDirectory | Out-Null
    @{ runtime=$Runtime; distribution=$Distribution; user=$LinuxUser } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $preferenceDirectory "$Profile.json") -Encoding UTF8
}
Write-Host 'Installed. Close the running DSH instance, then run start-workbench.ps1.'
Write-Host 'Choose Windows native or WSL2 Ubuntu 24.04 LTS in the workspace Computing environment selector. Existing project choices are retained.'
