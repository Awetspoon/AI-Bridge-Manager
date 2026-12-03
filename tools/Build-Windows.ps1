param(
    [Parameter(Mandatory=$true)][string]$Python,
    [string]$OutputDirectory = (Join-Path $env:LOCALAPPDATA 'AI Bridge Manager Build')
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$output = [System.IO.Path]::GetFullPath($OutputDirectory)
if ($output.StartsWith($repo + '\', [System.StringComparison]::OrdinalIgnoreCase) -or $output -eq $repo) {
    throw 'Build output must be outside the source repository.'
}
New-Item -ItemType Directory -Path $output -Force | Out-Null
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYINSTALLER_CONFIG_DIR = Join-Path $output 'cache'
$env:TEMP = Join-Path $output 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
Push-Location $repo
try {
    & $Python -m PyInstaller --noconfirm --workpath (Join-Path $output 'work') --distpath (Join-Path $output 'dist') packaging/manager.spec
    if ($LASTEXITCODE -ne 0) { throw 'Windows packaging failed.' }
    $bundle = Join-Path $output 'dist\AI Bridge Manager'
    Copy-Item -LiteralPath (Join-Path $repo 'tools\Install-Windows.ps1') -Destination (Join-Path $bundle 'Install.ps1')
    Copy-Item -LiteralPath (Join-Path $repo 'docs\DESKTOP_APP.md') -Destination (Join-Path $bundle 'README.md')
    Copy-Item -LiteralPath (Join-Path $repo 'LICENSE') -Destination (Join-Path $bundle 'LICENSE')
    $entries = @()
    foreach($file in @(Get-ChildItem -LiteralPath $bundle -File -Recurse)) {
        $relative = $file.FullName.Substring($bundle.Length + 1).Replace('\','/')
        if($relative -ne 'release-manifest.json') {
            $entries += @{path=$relative;sha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant();bytes=$file.Length}
        }
    }
    $commit = & git rev-parse HEAD
    @{version='0.4.0';source_commit=$commit;files=$entries} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $bundle 'release-manifest.json') -Encoding utf8
    $zip = Join-Path $output 'AI-Bridge-Manager-0.4.0-Windows.zip'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    if(Test-Path -LiteralPath $zip){Remove-Item -LiteralPath $zip}
    [System.IO.Compression.ZipFile]::CreateFromDirectory($bundle,$zip)
    $hash=(Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    [System.IO.File]::WriteAllText($zip+'.sha256',$hash+'  '+[System.IO.Path]::GetFileName($zip)+"`n")
    Write-Output $bundle
    Write-Output $zip
} finally {
    Pop-Location
}
