param(
  [Parameter(Mandatory = $false)]
  [string]$OutputTarPath,

  [Parameter(Mandatory = $false)]
  [string]$SourceProjectName
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
  param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath,
    [Parameter(Mandatory = $false)]
    [string[]]$Arguments
  )

  & $FilePath @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Command failed ($LASTEXITCODE): $FilePath $($Arguments -join ' ')"
  }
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

$repoRoot = Split-Path -Parent $PSScriptRoot
$dockerEnvPath = Join-Path $repoRoot "docker\.env"
Import-DotEnv -Path $dockerEnvPath

$projectName = $env:COMPOSE_PROJECT_NAME
if (-not $projectName) {
  $projectName = "kdaptpredict"
}

if (-not $SourceProjectName -or $SourceProjectName.Trim().Length -eq 0) {
  $SourceProjectName = $projectName
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$distDir = Join-Path $PSScriptRoot ("dist-" + $timestamp)
$composeDir = Join-Path $distDir "compose"
$imagesDir = Join-Path $distDir "images"
$volumeBackupsDir = Join-Path $distDir "volume-backups"

New-Item -ItemType Directory -Force -Path $composeDir | Out-Null
New-Item -ItemType Directory -Force -Path $imagesDir | Out-Null
New-Item -ItemType Directory -Force -Path $volumeBackupsDir | Out-Null

Copy-Item -LiteralPath (Join-Path $PSScriptRoot "compose\docker-compose.yaml") -Destination (Join-Path $composeDir "docker-compose.yaml") -Force
Copy-Item -LiteralPath (Join-Path $repoRoot "docker\.env") -Destination (Join-Path $composeDir ".env") -Force
Copy-Item -LiteralPath (Join-Path $repoRoot "docker\config.yaml") -Destination (Join-Path $composeDir "config.yaml") -Force

Copy-Item -LiteralPath (Join-Path $repoRoot "prompts") -Destination (Join-Path $distDir "prompts") -Recurse -Force
Copy-Item -LiteralPath (Join-Path $repoRoot "prompt-logs") -Destination (Join-Path $distDir "prompt-logs") -Recurse -Force
Copy-Item -LiteralPath (Join-Path $repoRoot "data") -Destination (Join-Path $distDir "data") -Recurse -Force
New-Item -ItemType Directory -Force -Path (Join-Path $distDir "local-storage") | Out-Null

$bootstrapVersion = $env:WREN_BOOTSTRAP_VERSION
if (-not $bootstrapVersion) {
  throw "WREN_BOOTSTRAP_VERSION is not set in docker/.env"
}

$images = @(
  "wren-engine:local",
  "wren-engine-ibis:local",
  "wren-ai-service:local",
  "kdapt-prediction-service:local",
  "wren-ui:local",
  "prompt-edit:local",
  ("ghcr.io/canner/wren-bootstrap:" + $bootstrapVersion),
  "qdrant/qdrant:v1.11.0",
  "postgres:14-alpine",
  "alpine:3.19"
)

$imagesTar = Join-Path $imagesDir "images.tar"
foreach ($img in $images) {
  Invoke-Checked -FilePath "docker" -Arguments @("image", "inspect", "--format", "{{.Id}}", $img)
}
Invoke-Checked -FilePath "docker" -Arguments (@("save", "-o", $imagesTar) + $images)
if (-not (Test-Path -LiteralPath $imagesTar)) {
  throw "images.tar was not created at $imagesTar"
}

$imagesTarSize = (Get-Item -LiteralPath $imagesTar).Length
if ($imagesTarSize -le 0) {
  throw "images.tar is empty at $imagesTar"
}

$volData = "${SourceProjectName}_data"
$volPg = "${SourceProjectName}_kdapt_pgdata"

$volDataTar = Join-Path $volumeBackupsDir "data.tar"
$volPgTar = Join-Path $volumeBackupsDir "kdapt_pgdata.tar"

Invoke-Checked -FilePath "docker" -Arguments @("volume", "inspect", "--format", "{{.Name}}", $volData)
Invoke-Checked -FilePath "docker" -Arguments @("volume", "inspect", "--format", "{{.Name}}", $volPg)

Invoke-Checked -FilePath "docker" -Arguments @("run", "--rm", "-v", "${volData}:/volume", "-v", "${volumeBackupsDir}:/backup", "alpine:3.19", "sh", "-c", "cd /volume && tar -cf /backup/data.tar .")
Invoke-Checked -FilePath "docker" -Arguments @("run", "--rm", "-v", "${volPg}:/volume", "-v", "${volumeBackupsDir}:/backup", "alpine:3.19", "sh", "-c", "cd /volume && tar -cf /backup/kdapt_pgdata.tar .")

if (-not $OutputTarPath -or $OutputTarPath.Trim().Length -eq 0) {
  $OutputTarPath = Join-Path $PSScriptRoot ("kdaptpredict-bundle-" + $timestamp + ".tar")
}

$OutputTarPath = (Resolve-Path -LiteralPath (Split-Path -Parent $OutputTarPath)).Path + "\" + (Split-Path -Leaf $OutputTarPath)

Invoke-Checked -FilePath "tar" -Arguments @("-cf", $OutputTarPath, "-C", $distDir, ".")

Write-Host $OutputTarPath
