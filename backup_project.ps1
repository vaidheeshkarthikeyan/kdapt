# ============================================================================
#  KDAPT NewCharts-AntD5 — source + config zip backup
#
#  Walks the project root and zips every file EXCEPT system-generated /
#  build / git / virtual-env paths. Output goes next to this script as:
#     NewCharts-AntD5_backup_<timestamp>.zip
#
#  Edit the three lists below to tune what's archived.
# ============================================================================

# ── Edit me ────────────────────────────────────────────────────────────────

# Exact path prefixes (relative to project root, '\' separator).
# Only matched at the top of the path — won't match nested copies.
$ExcludePrefixes = @(
  'prompt-logs',
  '.git',
  'data',                                 # mounted preview data, can be GBs
  'wren-ui\.next',
  'wren-ui\out',
  'wren-ui\coverage',
  'wren-ui\.turbo'
)

# Folder names that should be excluded WHEREVER they appear in the tree.
# These are the usual suspects for build output, caches, virtualenvs, etc.
$ExcludeFolderAnywhere = @(
  'node_modules',
  '__pycache__',
  '.venv',
  'venv',
  '.virtualenv',
  '.pytest_cache',
  '.mypy_cache',
  '.ruff_cache',
  '.cache',
  'target',                               # Maven build output
  '.gradle',
  'dist',                                 # generic build output
  '.next',                                # Next.js build output (any nested)
  '.turbo',
  '.parcel-cache',
  '.swc',
  '.eggs',
  '.tox'
)

# File-name globs that should never be archived (matched per-file).
$ExcludeFileGlobs = @(
  '*.pyc',
  '*.pyo',
  '*.class',
  '*.log',
  'npm-debug.log*',
  'yarn-debug.log*',
  'yarn-error.log*',
  'pnpm-debug.log*',
  'Thumbs.db',
  '.DS_Store',
  '*.swp',
  '*.tmp',
  '*.zip'                                  # don't re-archive prior backups
)

# ── End of edit zone ───────────────────────────────────────────────────────

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ts   = Get-Date -Format 'yyyyMMdd-HHmmss'
$zip  = Join-Path $root "NewCharts-AntD5_backup_$ts.zip"

Write-Host ''
Write-Host "  Project root : $root"
Write-Host "  Output zip   : $zip"
Write-Host "  Excludes     : $($ExcludePrefixes -join ', ')"
Write-Host "                 + folders anywhere: $($ExcludeFolderAnywhere -join ', ')"
Write-Host "                 + file globs: $($ExcludeFileGlobs -join ', ')"
Write-Host ''
Write-Host '  Working...'
Write-Host ''

if (Test-Path $zip) { Remove-Item $zip -Force }

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($zip, 'Create')

# Pre-build a HashSet of "anywhere" folder names for fast lookup.
$blockedFolders = New-Object System.Collections.Generic.HashSet[string](
  [System.StringComparer]::OrdinalIgnoreCase
)
foreach ($f in $ExcludeFolderAnywhere) { [void]$blockedFolders.Add($f) }

$count   = 0
$skipped = 0

try {
  Get-ChildItem -LiteralPath $root -Recurse -File -Force |
    Where-Object {
      $full = $_.FullName

      # Don't archive the zip itself.
      if ($full -ieq $zip) { return $false }

      # Top-level prefix match (relative path starts with one of them).
      $rel = $full.Substring($root.Length + 1)
      foreach ($pfx in $ExcludePrefixes) {
        if ($rel -ieq $pfx -or $rel -like ($pfx + '\*')) { return $false }
      }

      # Anywhere-folder match: split path components and reject if any
      # component is a blocked folder name.
      $parts = $rel -split '\\'
      for ($i = 0; $i -lt $parts.Length - 1; $i++) {
        if ($blockedFolders.Contains($parts[$i])) { return $false }
      }

      # File-glob match.
      $name = $_.Name
      foreach ($g in $ExcludeFileGlobs) {
        if ($name -like $g) { return $false }
      }

      $true
    } |
    ForEach-Object {
      $rel = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
      try {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
          $archive, $_.FullName, $rel,
          [System.IO.Compression.CompressionLevel]::Optimal
        ) | Out-Null
        $script:count++
        if ($script:count % 500 -eq 0) {
          Write-Host ("    {0,6} files added..." -f $script:count)
        }
      } catch {
        $script:skipped++
        Write-Warning "Skipped: $rel ($($_.Exception.Message))"
      }
    }
} finally {
  $archive.Dispose()
}

$sizeMb = [math]::Round((Get-Item $zip).Length / 1MB, 1)

Write-Host ''
Write-Host ("  Archived $count files ($sizeMb MB)") -ForegroundColor Green
if ($skipped -gt 0) {
  Write-Host ("  Skipped  $skipped files (see warnings above)") -ForegroundColor Yellow
}
Write-Host ("  Zip      $zip") -ForegroundColor Green
Write-Host ''
