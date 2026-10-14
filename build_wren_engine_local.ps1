param(
  [switch]$SkipTests,
  [string]$Version
)

$ErrorActionPreference = "Stop"

Write-Host "=== Building Wren Engine locally (host build) ==="

# Paths
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$legacy = Join-Path $root "wren-engine\wren-engine-47ca29ebba291100ba5d70ce1790f9887eaed7a0\wren-core-legacy"
$dockerDir = Join-Path $legacy "docker"

# 1) Determine version and build the JAR with mvnw (has full .git context)
Push-Location $legacy
try {
  $skip = "-DskipTests"
  if (-not $SkipTests) { $skip = "" }

  # Check for Maven wrapper (Windows needs mvnw.cmd, not mvnw shell script)
  $mvnwCmd = Join-Path $legacy "mvnw.cmd"
  $hasMvnWrapper = Test-Path $mvnwCmd

  # Resolve version if not provided
  if (-not $Version) {
    Write-Host "Resolving project version..."
    if ($hasMvnWrapper) {
      $Version = & $mvnwCmd -q help:evaluate -Dexpression=project.version -DforceStdout 2>$null
    } else {
      # Use system Maven
      $Version = mvn -q help:evaluate -Dexpression=project.version -DforceStdout 2>$null
    }
    if (-not $Version -or "$Version".Trim() -eq "") {
      # Fallback: read from pom.xml
      $pomPath = Join-Path $legacy "pom.xml"
      if (Test-Path $pomPath) {
        $pom = [xml](Get-Content $pomPath)
        $Version = $pom.project.version
      }
    }
    if (-not $Version -or "$Version".Trim() -eq "") { throw "Unable to resolve project.version. Pass -Version <x.y.z> explicitly." }
  }
  Write-Host "Version: $Version"

  Write-Host "Packaging wren-server (this compiles your local changes)..."
  if ($hasMvnWrapper) {
    & $mvnwCmd -q -B -U clean package -pl wren-server -am $skip
  } else {
    Write-Host "Note: mvnw.cmd not found, using system Maven"
    mvn -q -B -U clean package -pl wren-server -am $skip
  }
}
finally {
  Pop-Location
}

# 2) Prepare temp build context (jar + entrypoint.sh)
$temp = New-Item -ItemType Directory -Path ([System.IO.Path]::GetTempPath()) -Name ("wren-build-" + [System.Guid]::NewGuid().ToString("N"))

# Locate the built jar, prefer *-executable.jar, fallback to any wren-server-*.jar
$targetDir = Join-Path $legacy "wren-server\target"
if (-not (Test-Path $targetDir)) { throw "Build output directory not found: $targetDir" }
$jarFile = Get-ChildItem $targetDir -Filter "wren-server-*-executable.jar" -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
if (-not $jarFile) {
  $jarFile = Get-ChildItem $targetDir -Filter "wren-server-*.jar" -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
}
if (-not $jarFile) { throw "Could not locate built jar in $targetDir. Ensure the build succeeded." }

$entrypoint = Join-Path $dockerDir "entrypoint.sh"

Copy-Item $jarFile.FullName (Join-Path $temp.FullName $jarFile.Name) -Force
Copy-Item $entrypoint (Join-Path $temp.FullName "entrypoint.sh") -Force
$dockerfile = Join-Path $dockerDir "Dockerfile"
$tag = "wren-engine-debug:local"

Write-Host "Building Docker image: $tag"
& docker build `
  --no-cache `
  --file $dockerfile `
  --build-arg ("WREN_VERSION=" + $Version) `
  --tag $tag `
  $($temp.FullName)

# 4) Cleanup temp context
Remove-Item -Recurse -Force $temp.FullName

Write-Host "=== Done. Built image: $tag ==="
Write-Host "Next: cd .\docker ; docker-compose down ; docker-compose up -d"
