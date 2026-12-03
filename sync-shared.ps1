# 把 shared/ 里的公共文件拷进三个 Skill 的 references/
# 用法（PowerShell）：在 datawhale-skills 目录下运行 .\sync-shared.ps1
$root = $PSScriptRoot
$skills = @("datawhale-learning-navigation", "datawhale-community-events", "datawhale-contribution")
foreach ($s in $skills) {
    $dest = Join-Path $root "$s\references"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Copy-Item (Join-Path $root "shared\*.md") $dest -Force
    Write-Host "已同步到 $s"
}
