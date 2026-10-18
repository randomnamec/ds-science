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
& (Join-Path $PSScriptRoot '../../packages/dsh-science-workbench/bin/windows/install-workbench.ps1') @PSBoundParameters
exit $LASTEXITCODE
