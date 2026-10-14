param(
  [Parameter(Mandatory = $true)]
  [string]$BundleTarPath,

  [Parameter(Mandatory = $false)]
  [string]$ExtractDir
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
  param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath,
    [Parameter(Mandatory = $false)]
    [string[]]$Arguments
  )

  $cmd = $FilePath
  if ($Arguments) {
    $cmd = $FilePath + " " + ($Arguments -join " ")
  }
  Write-Host ("[restore] RUN: " + $cmd)

  $sw = [System.Diagnostics.Stopwatch]::StartNew()
  & $FilePath @Arguments
  $exit = $LASTEXITCODE
  $sw.Stop()

  if ($exit -ne 0) {
    throw "Command failed ($exit) after $($sw.Elapsed.ToString()): $cmd"
  }

  Write-Host ("[restore] OK  (" + $sw.Elapsed.ToString() + ")")
}

function Import-DotEnv {
  param(
    [Parameter(Mandatory = $true)]
    [string]$Path
  )

  if (-not (Test-Path -LiteralPath $Path)) {
    throw "Missing .env file: $Path"
  }

  Get-Content -LiteralPath $Path | ForEach-Object {
    $line = $_.Trim()
    if ($line.Length -eq 0) { return }
    if ($line.StartsWith("#")) { return }
    $parts = $line.Split("=", 2)
    if ($parts.Count -ne 2) { return }
    $key = $parts[0].Trim()
    $val = $parts[1]
    if ($key.Length -eq 0) { return }
    [System.Environment]::SetEnvironmentVariable($key, $val, "Process")
  }
}

if (-not (Test-Path -LiteralPath $BundleTarPath)) {
  throw "Bundle tar not found: $BundleTarPath"
}

if (-not $ExtractDir -or $ExtractDir.Trim().Length -eq 0) {
  $ExtractDir = Join-Path $PSScriptRoot ("bundle-extract-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
}

New-Item -ItemType Directory -Force -Path $ExtractDir | Out-Null

Write-Host ("[restore] Extracting bundle tar to: " + $ExtractDir)
Invoke-Checked -FilePath "tar" -Arguments @("-xf", $BundleTarPath, "-C", $ExtractDir)

$composeDir = Join-Path $ExtractDir "compose"
$envPath = Join-Path $composeDir ".env"
Import-DotEnv -Path $envPath

$projectName = $env:COMPOSE_PROJECT_NAME
if (-not $projectName) {
  $projectName = "kdaptpredict"
}

$imagesTar = Join-Path $ExtractDir "images\images.tar"
if (-not (Test-Path -LiteralPath $imagesTar)) {
  Write-Host ("[restore] ERROR: Expected images tar not found at: " + $imagesTar)
  Write-Host "[restore] This usually means you restored an older/incomplete bundle tar (one that did not include exported images)."
  Write-Host ("[restore] Bundle tar used: " + (Resolve-Path -LiteralPath $BundleTarPath).Path)
  $bundleDir = Split-Path -Parent (Resolve-Path -LiteralPath $BundleTarPath).Path
  Write-Host ("[restore] Available bundle tars in: " + $bundleDir)
  Get-ChildItem -LiteralPath $bundleDir -Filter "kdaptpredict-bundle-*.tar" -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("  - " + $_.Name + " (" + $_.Length + " bytes)") }
  Write-Host "[restore] Extracted top-level entries:"
  Get-ChildItem -LiteralPath $ExtractDir -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("  - " + $_.Name) }
  throw "Missing images tar: $imagesTar"
}
$imagesTarInfo = Get-Item -LiteralPath $imagesTar
Write-Host ("[restore] Found images tar: " + $imagesTarInfo.FullName)
Write-Host ("[restore] images.tar size: " + $imagesTarInfo.Length + " bytes")
Write-Host "[restore] Validating docker-save archive structure..."
Invoke-Checked -FilePath "tar" -Arguments @("-tf", $imagesTar, "manifest.json")
Write-Host "[restore] Loading Docker images (this can take a while and may be quiet on Windows)..."
Invoke-Checked -FilePath "docker" -Arguments @("load", "-i", $imagesTar)

Write-Host "[restore] Verifying images were loaded..."
Invoke-Checked -FilePath "docker" -Arguments @("image", "ls", "--format", "{{.Repository}}:{{.Tag}} {{.ID}}")

$volData = "${projectName}_data"
$volPg = "${projectName}_kdapt_pgdata"

Invoke-Checked -FilePath "docker" -Arguments @("volume", "create", $volData)
Invoke-Checked -FilePath "docker" -Arguments @("volume", "create", $volPg)

$volBackupsDir = Join-Path $ExtractDir "volume-backups"
$volDataTar = Join-Path $volBackupsDir "data.tar"
$volPgTar = Join-Path $volBackupsDir "kdapt_pgdata.tar"

if (-not (Test-Path -LiteralPath $volDataTar)) {
  throw "Missing volume backup: $volDataTar"
}
if (-not (Test-Path -LiteralPath $volPgTar)) {
  throw "Missing volume backup: $volPgTar"
}

Write-Host "[restore] Restoring named volumes..."
Invoke-Checked -FilePath "docker" -Arguments @("run", "--rm", "-v", "${volData}:/volume", "-v", "${volBackupsDir}:/backup", "alpine:3.19", "sh", "-c", "rm -rf /volume/* && cd /volume && tar -xf /backup/data.tar")
Invoke-Checked -FilePath "docker" -Arguments @("run", "--rm", "-v", "${volPg}:/volume", "-v", "${volBackupsDir}:/backup", "alpine:3.19", "sh", "-c", "rm -rf /volume/* && cd /volume && tar -xf /backup/kdapt_pgdata.tar")

Write-Host "Starting compose..."
Invoke-Checked -FilePath "docker" -Arguments @("compose", "--project-name", $projectName, "--env-file", $envPath, "-f", (Join-Path $composeDir "docker-compose.yaml"), "up", "-d")

Write-Host "Bundle restored and services started."
Write-Host ("Extracted to: " + $ExtractDir)
