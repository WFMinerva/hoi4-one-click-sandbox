# Deploy a verified local archive. This script never edits the launcher database.
# Default: install side by side and leave the active list and all saves untouched.
# -EnableOnlyThisMod is explicitly opt-in (e.g. a disposable regression profile).
param(
    [string]$ParadoxRoot = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Paradox Interactive\Hearts of Iron IV'),
    [ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSHA256,
    [switch]$EnableOnlyThisMod
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$root = (Resolve-Path -LiteralPath $ParadoxRoot).Path
if (-not (Test-Path -LiteralPath $root -PathType Container)) { throw "Invalid profile: $root" }
$stem = 'OCS_one_click_sandbox_start_v2_0'
$modRoot = Join-Path $root 'mod'
$backups = Join-Path $root 'OCS-local-backups'
$load = Join-Path $root 'dlc_load.json'
$utf8 = [System.Text.UTF8Encoding]::new($false)

function Assert-OCSLocalPath([string]$PathToCheck, [string]$ParentPath) {
    $full = [IO.Path]::GetFullPath($PathToCheck)
    if ([IO.Path]::GetDirectoryName($full) -ne $ParentPath) { throw "Unexpected parent: $full" }
    if (Test-Path -LiteralPath $full) {
        $actual = Get-Item -LiteralPath $full -Force
        if (($actual.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $actual.FullName -ne $full) { throw "Link or redirected path: $full" }
    }
}

# Building here also runs the static gate and checks the archive manifest.
$oldUTF8 = $env:PYTHONUTF8
try {
    $env:PYTHONUTF8 = '1'
    & python -B (Join-Path $PSScriptRoot 'build_release.py')
    if ($LASTEXITCODE -ne 0) { throw 'Build or validation failed' }
} finally { $env:PYTHONUTF8 = $oldUTF8 }

$text = [IO.File]::ReadAllText((Join-Path $repo 'descriptor.mod'))
$version = [regex]::Match($text, '(?m)^version\s*=\s*"([0-9A-Za-z.-]+)"').Groups[1].Value
if (!$version) { throw 'Missing version in descriptor.mod' }
$zip = @(Get-ChildItem -LiteralPath (Join-Path $repo 'dist') -File -Filter "*_v$($version)_*.zip")
if ($zip.Count -ne 1) { throw "Expected exactly one v$version build" }
$builtHash = (Get-FileHash -LiteralPath $zip[0].FullName -Algorithm SHA256).Hash
if ($ExpectedSHA256 -and $builtHash -ne $ExpectedSHA256) {
    throw "Refusing a different build. Expected $ExpectedSHA256, got $builtHash"
}
foreach ($dir in @($modRoot, $backups)) {
    Assert-OCSLocalPath $dir $root
    if (!(Test-Path -LiteralPath $dir)) { [void][IO.Directory]::CreateDirectory($dir) }
}
$session = Join-Path $backups ((Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8))
Assert-OCSLocalPath $session $backups
[void][IO.Directory]::CreateDirectory($session)
$stage = Join-Path $session 'archive'
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($zip[0].FullName, $stage)
$items = @($stem, "$stem.mod")
foreach ($name in $items) {
    Assert-OCSLocalPath (Join-Path $modRoot $name) $modRoot
    Assert-OCSLocalPath (Join-Path $stage $name) $stage
    Assert-OCSLocalPath (Join-Path $session $name) $session
}
$reg = Join-Path $modRoot "$stem.mod"
if (Test-Path -LiteralPath $reg) {
    $existing = [IO.File]::ReadAllText($reg)
    $target = [regex]::Match($existing, '(?m)^\s*path\s*=\s*"([^"]+)"').Groups[1].Value
    if (!$target -or [IO.Path]::GetFullPath((Join-Path $root ("mod/" + $stem))) -ne $(
        if ([IO.Path]::IsPathRooted($target)) { [IO.Path]::GetFullPath($target) }
        else { [IO.Path]::GetFullPath((Join-Path $root $target)) }
    )) { throw "Existing registry points to a different mod: $target" }
}
if ($EnableOnlyThisMod) {
    Assert-OCSLocalPath $load $root
    if (Test-Path -LiteralPath $load) {
        Copy-Item -LiteralPath $load -Destination $session
        $config = [IO.File]::ReadAllText($load) | ConvertFrom-Json
    } else { $config = [pscustomobject]@{ disabled_dlcs = @(); enabled_mods = @() } }
    $config | Add-Member -NotePropertyName enabled_mods -NotePropertyValue @("mod/$stem.mod") -Force
    $newConfig = $config | ConvertTo-Json -Compress -Depth 32
}
$old = @()
$installed = @()
try {
    foreach ($name in $items) {
        $dest = Join-Path $modRoot $name
        if (Test-Path -LiteralPath $dest) {
            Move-Item -LiteralPath $dest -Destination $session
            $old += $name
        }
        Move-Item -LiteralPath (Join-Path $stage $name) -Destination $modRoot
        $installed += $name
    }
    $rows = Import-Csv -LiteralPath (Join-Path $stage 'MANIFEST_SHA256.csv') -Encoding UTF8
    foreach ($row in $rows) {
        if ($row.path.StartsWith("$stem/") -or $row.path -eq "$stem.mod") {
            $expected = Join-Path $modRoot $row.path
            if ((Get-FileHash -LiteralPath $expected -Algorithm SHA256).Hash -ne $row.sha256) {
                throw "Installed hash mismatch: $expected"
            }
        }
    }
    if ($EnableOnlyThisMod) { [IO.File]::WriteAllText($load, $newConfig, $utf8) }
} catch {
    foreach ($name in $installed) {
        Move-Item -LiteralPath (Join-Path $modRoot $name) -Destination $stage
    }
    foreach ($name in $old) {
        Move-Item -LiteralPath (Join-Path $session $name) -Destination $modRoot
    }
    if ($EnableOnlyThisMod -and (Test-Path -LiteralPath (Join-Path $session 'dlc_load.json'))) {
        Copy-Item -LiteralPath (Join-Path $session 'dlc_load.json') -Destination $load -Force
    }
    throw
}
Write-Output "DEPLOYED v$version $reg"
Write-Output "SHA256 $builtHash"
Write-Output "Backup and install manifest: $session"
Write-Output "Changed active list: $($EnableOnlyThisMod.IsPresent)"
