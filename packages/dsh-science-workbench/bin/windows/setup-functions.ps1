# Shared by the guide and read-only diagnostics (Windows PowerShell 5.1+).
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
function Read-SetupAnswer([string]$Prompt) {
    if ([Console]::IsInputRedirected) {
        Write-Host ($Prompt + ': ')
        $answer = [Console]::ReadLine()
        if ($null -eq $answer) { throw 'Input closed. Reopen the guide to continue.' }
        return $answer
    }
    return Read-Host $Prompt
}
function Find-SetupCommand([string[]]$Names) {
    $found = Get-Command $Names -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch '\\Microsoft\\WindowsApps\\python' } | Select-Object -First 1
    if ($found) { return $found.Source }
    return $null
}
function New-SetupRTemporary {
    # R rejects a TEMP path containing spaces. Use the same Windows Temp base as jobs.
    $directory = Join-Path (Join-Path $env:SystemRoot 'Temp') ('science-setup-' + [guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $directory)
    return $directory
}
function Update-SetupPath([string]$PreferInstalled) {
    $directories = @($env:PATH, [Environment]::GetEnvironmentVariable('Path','Machine'), [Environment]::GetEnvironmentVariable('Path','User')) -join ';'
    $candidates = @((Join-Path $env:APPDATA 'npm'), (Join-Path $env:ProgramFiles 'nodejs'))
    foreach ($key in @('HKCU:\Software\Python\PythonCore\3.12\InstallPath','HKLM:\Software\Python\PythonCore\3.12\InstallPath','HKCU:\Software\R-core\R','HKLM:\Software\R-core\R')) {
        if (Test-Path $key) {
            $entry = Get-ItemProperty $key
            if ($entry.InstallPath) { $candidates += Join-Path $entry.InstallPath 'bin' }
            if ($entry.'(default)') { $candidates += $entry.'(default)' }
        }
    }
    foreach ($base in @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), (Join-Path $env:ProgramFiles 'R'))) {
        if (Test-Path -LiteralPath $base) {
            foreach ($directory in Get-ChildItem -LiteralPath $base -Directory | Sort-Object Name -Descending) {
                $candidates += $directory.FullName
                $candidates += Join-Path $directory.FullName 'bin'
            }
        }
    }
    $env:PATH = (@($directories -split ';') + @($candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Container }) | Select-Object -Unique) -join ';'
    $preferred = @($candidates | Where-Object {
        ($PreferInstalled -eq 'node' -and (Test-Path -LiteralPath (Join-Path $_ 'node.exe'))) -or
        ($PreferInstalled -eq 'python' -and $_ -match '(?i)python3?12' -and (Test-Path -LiteralPath (Join-Path $_ 'python.exe')))
    } | Select-Object -Unique)
    if ($preferred.Count) { $env:PATH = ($preferred -join ';') + ';' + $env:PATH }
}
function Invoke-SetupProbe([string]$File, [string[]]$Arguments, [string]$InputText, [int]$Timeout = 40) {
    Write-Verbose "Detecting $File $($Arguments[0])"
    if (!$File) { return @{code=127;text='Not installed'} }
    # Resolve npm shims to their actual JS entrypoints, avoiding cmd.exe quoting.
    if ($File -match '\.(cmd|ps1)$') {
        $entry = switch ([IO.Path]::GetFileNameWithoutExtension($File)) {
            'dsh' { 'node_modules\@deepseek-ai\dsh\lib\bin.js' }
            'pnpm' { 'node_modules\pnpm\bin\pnpm.cjs' }
            default { $null }
        }
        $script = if ($entry) { Join-Path (Split-Path $File) $entry }
        # npm's local .bin layout differs from global installs.
        if ($entry -and !(Test-Path -LiteralPath $script)) { $script = Join-Path (Split-Path (Split-Path $File)) ($entry -replace '^node_modules\\','') }
        if (!$script -or !(Test-Path -LiteralPath $script)) { return @{code=127;text='Command shim could not be resolved'} }
        $File = Find-SetupCommand @('node.exe')
        if (!$File) { return @{code=127;text='Node.js is required'} }
        $Arguments = @($script) + $Arguments
    }
    # CommandLineToArgvW quoting, including trailing backslashes and literal quotes.
    $quoted = foreach ($argument in $Arguments) {
        # wsl.exe parses its own options; quoting a simple option makes it a Linux command.
        if ($argument -and $argument -notmatch '[\s"]') { $argument }
        else { '"' + ([regex]::Replace([regex]::Replace($argument, '(\\*)"', '$1$1\"'), '(\\+)$', '$1$1')) + '"' }
    }
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $File
    $info.Arguments = $quoted -join ' '
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.RedirectStandardInput = $true
    $info.StandardOutputEncoding = [Text.Encoding]::UTF8
    $info.StandardErrorEncoding = [Text.Encoding]::UTF8
    $rTemporary = $null
    if ([IO.Path]::GetFileName($File) -ieq 'Rscript.exe') {
        # Match the workbench's native R environment rather than a caller's custom library.
        foreach ($key in @('R_LIBS','R_LIBS_USER','R_LIBS_SITE','R_HOME','R_ENVIRON','R_ENVIRON_USER','R_PROFILE','R_PROFILE_USER')) { $info.EnvironmentVariables.Remove($key) }
        $rTemporary = New-SetupRTemporary
        foreach ($key in @('TEMP','TMP','TMPDIR')) { $info.EnvironmentVariables[$key] = $rTemporary }
    }
    $process = New-Object Diagnostics.Process
    $process.StartInfo = $info
    try {
        [void]$process.Start()
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if ($InputText) { $process.StandardInput.Write($InputText) }
        $process.StandardInput.Close()
        if (!$process.WaitForExit($Timeout * 1000)) { $process.Kill(); return @{code=124;text='Detection timed out. Finish Ubuntu first-run setup, then retry.'} }
        # A WSL child can retain a redirected pipe after wsl.exe has exited.
        if (!$stdout.Wait(3000) -or !$stderr.Wait(3000)) { return @{code=124;text='Detection output did not close. Reopen Ubuntu and retry.'} }
        Write-Verbose "Detected $File (exit $($process.ExitCode))"
        $output = $stdout.Result
        if ($process.ExitCode -ne 0) { $output += $stderr.Result }
        return @{code=$process.ExitCode;text=$output;error=$stderr.Result}
    } catch { return @{code=127;text=$_.Exception.Message} }
    finally {
        $process.Dispose()
        if ($rTemporary) { Remove-Item -LiteralPath $rTemporary -Recurse -Force -ErrorAction SilentlyContinue }
    }
}
function New-SetupCheck($Id, $Title, [bool]$OK, $Detail, $Action, $URL) {
    return [pscustomobject]@{id=$Id;title=$Title;ok=$OK;detail=[string]$Detail;action=$Action;url=$URL}
}
function Invoke-SetupRProbe([string]$File, [string]$Code) {
    if (!$File) { return @{code=127;text='R is not installed'} }
    $script = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName() + '.R')
    try {
        [IO.File]::WriteAllText($script, $Code)
        $result = Invoke-SetupProbe $File @('--vanilla',$script)
        if ($result.code -ne 0) { $result.text += $result.error }
        return $result
    } finally { Remove-Item -LiteralPath $script -ErrorAction SilentlyContinue }
}
function Get-SetupDistributions {
    $result = Invoke-SetupProbe (Join-Path $env:SystemRoot 'System32\wsl.exe') @('--list','--quiet')
    # wsl.exe emits UTF-16LE; valid distribution names are ASCII.
    $text = $result.text -replace "`0", '' -replace '^[\uFEFF\uFFFD]+', ''
    if ($result.code -ne 0) { return @() }
    return @($text -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_ -cmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$' })
}
function Get-UbuntuSetupReport([string]$Distribution, [string]$LinuxUser) {
    $arguments = @('--distribution',$Distribution)
    if ($LinuxUser) { $arguments += @('--user',$LinuxUser) }
    $arguments += @('--exec','/bin/sh','-s')
    $script = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'check-wsl-ubuntu.sh')) -replace "`r`n", "`n"
    $result = Invoke-SetupProbe (Join-Path $env:SystemRoot 'System32\wsl.exe') $arguments $script 90
    $values = @{}
    if ($result.code -eq 0) {
        foreach ($line in $result.text -split '\r?\n') {
            $parts = $line -split "`t",2
            if ($parts.Count -eq 2) { $values[$parts[0]] = $parts[1] }
        }
    }
    return @{code=$result.code;values=$values;error=($result.text + $result.error).Trim()}
}
function Get-WorkbenchSetupReport([string]$Runtime, [string]$Distribution, [string]$LinuxUser, [bool]$NeedsGit) {
    $checks = @(); $installed = @(); $linux = @{}
    $result = Invoke-SetupProbe (Find-SetupCommand @('node.exe')) @('--version')
    $checks += New-SetupCheck node 'Node.js 24+' ($result.code -eq 0 -and $result.text -match '^v(2[4-9]|[3-9][0-9])\.') $result.text node 'https://nodejs.org/en/download'
    foreach ($item in @(@('pnpm','pnpm 11','11.7.0','https://pnpm.io/installation'), @('dsh','DSH 0.2.1-rc.2','0.2.1-rc.2','https://www.npmjs.com/package/@deepseek-ai/dsh'))) {
        $result = Invoke-SetupProbe (Find-SetupCommand @("$($item[0]).cmd","$($item[0]).exe",$item[0])) @('--version')
        $ok = if ($item[0] -eq 'pnpm') { $result.text.Trim() -match '^11\.' } else { $result.text.Trim() -eq $item[2] }
        $checks += New-SetupCheck $item[0] $item[1] ($result.code -eq 0 -and $ok) $result.text $item[0] $item[3]
    }
    if ($NeedsGit) {
        $result = Invoke-SetupProbe (Find-SetupCommand @('git.exe')) @('--version')
        $checks += New-SetupCheck git 'Git (GitHub installation)' ($result.code -eq 0) $result.text git 'https://git-scm.com/downloads/win'
    }
    $python = Find-SetupCommand @('python.exe')
    $result = Invoke-SetupProbe $python @('-I','-c','import sys,packaging; assert sys.version_info >= (3,12); print(sys.executable)')
    $checks += New-SetupCheck python 'Windows Python 3.12+ and packaging' ($result.code -eq 0) $result.text python 'https://www.python.org/downloads/windows/'
    if ($Runtime -eq 'Native') {
        $result = Invoke-SetupProbe $python @('-I','-c','import numpy,scipy,matplotlib,sklearn; print("NumPy, SciPy, Matplotlib, scikit-learn")')
        $checks += New-SetupCheck pythonPlot 'Python analysis and plotting' ($result.code -eq 0) $result.text pythonPlot 'https://pypi.org/'
        $r = Find-SetupCommand @('Rscript.exe')
        $result = Invoke-SetupRProbe $r 'cat(as.character(getRversion()))'
        $checks += New-SetupCheck r 'R' ($result.code -eq 0) $result.text r 'https://cran.r-project.org/bin/windows/base/'
        $result = Invoke-SetupRProbe $r 'p<-c("jsonlite","ggplot2","shiny","httpuv","curl");missing<-p[!vapply(p,requireNamespace,logical(1),quietly=TRUE)];if(length(missing))stop(paste("Missing R packages:",paste(missing,collapse=", ")));cat(paste(p,collapse=", "))'
        $checks += New-SetupCheck rPlot 'R analysis and interactive plotting' ($result.code -eq 0) $result.text rPlot 'https://cran.r-project.org/'
    } else {
        $installed = @(Get-SetupDistributions)
        $present = $installed -ccontains $Distribution
        $checks += New-SetupCheck ubuntu 'WSL2 / Ubuntu 24.04 LTS' $present ($installed -join ', ') ubuntu 'https://learn.microsoft.com/en-us/windows/wsl/install'
        if ($present) {
            $probe = Get-UbuntuSetupReport $Distribution $LinuxUser
            $linux = $probe.values
            $checks += New-SetupCheck ubuntuProbe 'Open Ubuntu' ($probe.code -eq 0 -and !!$linux.os) $probe.error openUbuntu 'https://learn.microsoft.com/en-us/windows/wsl/setup/environment'
            if ($linux.os) {
                $checks += New-SetupCheck ubuntuVersion 'Ubuntu 24.04 LTS' ($linux.os -eq 'ubuntu:24.04') $linux.os ubuntu 'https://learn.microsoft.com/en-us/windows/wsl/install'
                $checks += New-SetupCheck wsl2 'WSL2 kernel' ($linux.kernel -match '(?i)microsoft.*wsl2') $linux.kernel wsl2 'https://learn.microsoft.com/en-us/windows/wsl/basic-commands'
                $checks += New-SetupCheck user 'Ordinary Linux user' ($linux.uid -match '^\d+$' -and [int]$linux.uid -ge 1000 -and [int]$linux.uid -lt 65534) $linux.user user 'https://learn.microsoft.com/en-us/windows/wsl/setup/environment'
                $checks += New-SetupCheck ubuntuPackages 'Ubuntu Python, R and plotting packages' (!$linux.packages -and $linux.python -eq 'ok' -and $linux.r -eq 'ok') $linux.packages prepare 'https://packages.ubuntu.com/noble/'
                $checks += New-SetupCheck ubuntuServices 'systemd, user services and resource limits' ($linux.init -eq 'systemd' -and $linux.services -eq 'ok' -and $linux.linger -eq 'ok' -and $linux.cpu -eq 'ok' -and $linux.memory -eq 'ok') ("init={0}; services={1}; linger={2}; cpu={3}; memory={4}" -f $linux.init,$linux.services,$linux.linger,$linux.cpu,$linux.memory) prepare 'https://learn.microsoft.com/en-us/windows/wsl/systemd'
                $checks += New-SetupCheck ubuntuIsolation 'Bubblewrap file and network isolation' ($linux.isolation -eq 'ok') $linux.isolation prepare 'https://packages.ubuntu.com/noble/bubblewrap'
            }
        }
    }
    return [pscustomobject]@{schema='science-windows-setup/1';runtime=$Runtime;distribution=$Distribution;user=$LinuxUser;ready=(@($checks | Where-Object { !$_.ok }).Count -eq 0);checks=$checks;linux=$linux;distributions=$installed}
}
function Show-WorkbenchSetupReport($Report) {
    Write-Host "`nEnvironment: $($Report.runtime) $(if ($Report.runtime -eq 'WSL2') {$Report.distribution})"
    foreach ($check in $Report.checks) {
        $mark = if ($check.ok) { 'OK' } else { 'NEEDS SETUP' }
        Write-Host "[$mark] $($check.title)"
        if (!$check.ok) { Write-Host "  $($check.detail.Trim())`n  $($check.url)" }
    }
}
function Invoke-WorkbenchSetupAction([string]$Action, [string]$Distribution, [string]$LinuxUser) {
    $wingetIds = @{node='OpenJS.NodeJS.LTS';python='Python.Python.3.12';r='RProject.R';git='Git.Git'}
    $links = @{node='https://nodejs.org/en/download';python='https://www.python.org/downloads/windows/';r='https://cran.r-project.org/bin/windows/base/';git='https://git-scm.com/downloads/win'}
    if ($wingetIds.ContainsKey($Action)) {
        $winget = Find-SetupCommand @('winget.exe')
        if ($winget) {
            & $winget install --exact --id $wingetIds[$Action] --source winget
            if ($LASTEXITCODE -ne 0) { Write-Host "Installer exited with $LASTEXITCODE. Retry or open $($links[$Action])." }
        } else { Start-Process $links[$Action] }
        Update-SetupPath $Action
        if ($Action -eq 'python') {
            $python = Find-SetupCommand @('python.exe')
            if ($python) { & $python -m pip install packaging }
        }
        return
    }
    switch ($Action) {
        'pnpm' { & (Find-SetupCommand @('npm.cmd','npm.exe')) install --global pnpm@11.7.0 }
        'dsh' { & (Find-SetupCommand @('npm.cmd','npm.exe')) install --global '@deepseek-ai/dsh@0.2.1-rc.2' }
        'pythonPlot' { & (Find-SetupCommand @('python.exe')) -m pip install packaging numpy scipy matplotlib scikit-learn }
        'rPlot' {
            $script = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName() + '.R')
            $r = Find-SetupCommand @('Rscript.exe')
            $saved = @{}
            $temporary = $null
            try {
                foreach ($key in @('R_LIBS','R_LIBS_USER','R_LIBS_SITE','R_HOME','R_ENVIRON','R_ENVIRON_USER','R_PROFILE','R_PROFILE_USER','TEMP','TMP','TMPDIR')) {
                    $saved[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
                    [Environment]::SetEnvironmentVariable($key,$null,'Process')
                }
                $temporary = New-SetupRTemporary
                foreach ($key in @('TEMP','TMP','TMPDIR')) { [Environment]::SetEnvironmentVariable($key,$temporary,'Process') }
                [IO.File]::WriteAllText($script, 'lib<-path.expand(Sys.getenv("R_LIBS_USER"));dir.create(lib,recursive=TRUE,showWarnings=FALSE);.libPaths(c(lib,.libPaths()));install.packages(c("jsonlite","ggplot2","shiny","httpuv","curl"),lib=lib,repos="https://cloud.r-project.org")')
                & $r --vanilla $script
            } finally {
                foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key,$saved[$key],'Process') }
                if ($temporary) { Remove-Item -LiteralPath $temporary -Recurse -Force -ErrorAction SilentlyContinue }
                Remove-Item -LiteralPath $script -ErrorAction SilentlyContinue
            }
        }
        'ubuntu' {
            Start-Process (Join-Path $env:SystemRoot 'System32\wsl.exe') -Verb RunAs -ArgumentList @('--install','-d','Ubuntu-24.04','--no-launch') -Wait
            Write-Host 'If Windows requests a reboot, reboot and reopen this guide. Then open Ubuntu once to create your account.'
        }
        'openUbuntu' { & (Join-Path $env:SystemRoot 'System32\wsl.exe') --distribution $Distribution }
        'wsl2' { Write-Host "Back up Ubuntu data before converting. Run: wsl --set-version $Distribution 2"; Start-Process 'https://learn.microsoft.com/en-us/windows/wsl/basic-commands#set-wsl-version-to-1-or-2' }
        'user' {
            Write-Host 'Create an Ubuntu account with sudo access for dependency installation.'
            $name = Read-SetupAnswer 'New Ubuntu username (lowercase letters, digits, underscore or dash)'
            if ($name -notmatch '^[a-z_][a-z0-9_-]{0,31}$' -or $name -eq 'root') { throw 'Invalid ordinary username.' }
            & (Join-Path $env:SystemRoot 'System32\wsl.exe') --distribution $Distribution --user root --exec /usr/sbin/adduser $name
            if ($LASTEXITCODE -ne 0) { throw 'Ubuntu user creation did not complete.' }
            & (Join-Path $env:SystemRoot 'System32\wsl.exe') --distribution $Distribution --user root --exec /usr/sbin/usermod --append --groups sudo $name
            if ($LASTEXITCODE -ne 0) { throw 'Could not enable sudo for the new Ubuntu account.' }
        }
        'prepare' {
            $arguments = @('--distribution',$Distribution)
            if ($LinuxUser) { $arguments += @('--user',$LinuxUser) }
            # Keep stdin attached for sudo password prompts; stage fixed code privately.
            $content = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'setup-wsl-ubuntu.sh')) -replace "`r`n", "`n"
            $result = Invoke-SetupProbe (Join-Path $env:SystemRoot 'System32\wsl.exe') ($arguments + @('--exec','/usr/bin/mktemp','/tmp/science-setup.XXXXXXXX'))
            $temporary = $result.text.Trim()
            if ($result.code -ne 0 -or $temporary -notmatch '^/tmp/science-setup\.[A-Za-z0-9]+$') { throw 'Could not prepare Ubuntu setup script.' }
            try {
                $copy = Invoke-SetupProbe (Join-Path $env:SystemRoot 'System32\wsl.exe') ($arguments + @('--exec','/bin/dd',"of=$temporary",'status=none')) $content
                if ($copy.code -ne 0) { throw 'Could not copy Ubuntu setup script.' }
                & (Join-Path $env:SystemRoot 'System32\wsl.exe') @arguments --exec /bin/bash $temporary
                if ($LASTEXITCODE -eq 10) { Write-Host "systemd is configured. Close Ubuntu tasks, run 'wsl --terminate $Distribution', then reopen this guide." }
                elseif ($LASTEXITCODE -ne 0) { Write-Host 'Ubuntu setup did not finish. Review the error and retry.' }
            } finally { & (Join-Path $env:SystemRoot 'System32\wsl.exe') @arguments --exec /bin/rm -f -- $temporary }
        }
    }
    Update-SetupPath
}
