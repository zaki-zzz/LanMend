# Read the actual Windows version resource without starting the executable.
param([Parameter(Mandatory)][string]$Executable)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Executable
$info = $file.VersionInfo
$version = (Get-Content -LiteralPath "$PSScriptRoot/../VERSION" -Raw).Trim()
$expected = $version.Replace('-beta.', '.')
$numeric = $info.FileMajorPart, $info.FileMinorPart, $info.FileBuildPart, $info.FilePrivatePart
$product = $info.ProductMajorPart, $info.ProductMinorPart, $info.ProductBuildPart, $info.ProductPrivatePart
if ($file.Name -cne 'LanMend.exe' -or $info.OriginalFilename -cne $file.Name -or
    $info.ProductName -cne 'LanMend' -or $info.FileVersion -cne $version -or
    $info.ProductVersion -cne $version -or ($numeric -join '.') -ne $expected -or
    ($product -join '.') -ne $expected -or !$info.IsPreRelease) {
    throw 'LanMend VERSIONINFO mismatch'
}
$info | Select-Object OriginalFilename, ProductName, FileVersion, ProductVersion, IsPreRelease
