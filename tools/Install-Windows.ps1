param([string]$Destination = (Join-Path $env:USERPROFILE 'Apps\AI Bridge Manager'))
$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$target = [System.IO.Path]::GetFullPath($Destination)
$manifest = Get-Content -LiteralPath (Join-Path $source 'release-manifest.json') -Raw | ConvertFrom-Json
foreach($entry in $manifest.files) {
    $file = [System.IO.Path]::GetFullPath((Join-Path $source $entry.path))
    if(-not $file.StartsWith($source+'\',[System.StringComparison]::OrdinalIgnoreCase)){throw 'Release path escapes the package.'}
    if((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.sha256){throw 'Release integrity check failed.'}
}
New-Item -ItemType Directory -Path $target -Force | Out-Null
foreach($entry in $manifest.files) {
    $file = Join-Path $source $entry.path
    $copy = [System.IO.Path]::GetFullPath((Join-Path $target $entry.path))
    if(-not $copy.StartsWith($target+'\',[System.StringComparison]::OrdinalIgnoreCase)){throw 'Install path escapes the target.'}
    New-Item -ItemType Directory -Path (Split-Path -Parent $copy) -Force | Out-Null
    Copy-Item -LiteralPath $file -Destination $copy -Force
    if((Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash -ne $entry.sha256){throw 'Installed file verification failed.'}
}
Copy-Item -LiteralPath (Join-Path $source 'release-manifest.json') -Destination (Join-Path $target 'release-manifest.json') -Force
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop 'AI Bridge Manager.lnk'
if(Test-Path -LiteralPath $shortcutPath) {
    $backup = Join-Path $env:USERPROFILE '.ai-bridge-manager\installation-backup'
    New-Item -ItemType Directory -Path $backup -Force | Out-Null
    if(-not(Test-Path -LiteralPath (Join-Path $backup 'AI Bridge Manager previous.lnk'))) {
        Copy-Item -LiteralPath $shortcutPath -Destination (Join-Path $backup 'AI Bridge Manager previous.lnk')
    }
}
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $target 'AI Bridge Manager.exe'
$shortcut.WorkingDirectory = $target
$shortcut.Description = 'Manage your own local app bridges'
$shortcut.IconLocation = $shortcut.TargetPath
$shortcut.Save()
Write-Output "Installed and verified: $target"
Write-Output "Desktop shortcut: $shortcutPath"
