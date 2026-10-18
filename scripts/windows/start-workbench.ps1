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
& (Join-Path $PSScriptRoot '../../packages/dsh-science-workbench/bin/windows/start-workbench.ps1') @PSBoundParameters
exit $LASTEXITCODE
