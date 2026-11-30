[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$catalogPath = Join-Path $repoRoot "machine-readable\catalog.yaml"
$sourcesPath = Join-Path $repoRoot "machine-readable\sources.yaml"
$skillBundlePath = Join-Path $repoRoot "agent-config\codex\skills\engineering-handbook\bundle.json"
$errors = New-Object System.Collections.Generic.List[string]
$requiredSourceFields = @(
    'id', 'title', 'tier', 'kind', 'url', 'canonical_language', 'applies_to',
    'status', 'last_verified', 'review_due', 'volatility', 'reuse'
)
$knownSourceFields = $requiredSourceFields + @('license', 'revision', 'version')

function Add-IntegrityError {
    param([Parameter(Mandatory = $true)][string]$Message)
    $errors.Add($Message)
}

function Normalize-Scalar {
    param([AllowNull()][string]$Value)
    if ($null -eq $Value) { return $null }
    $normalized = $Value.Trim()
    if (($normalized.StartsWith('"') -and $normalized.EndsWith('"')) -or
        ($normalized.StartsWith("'") -and $normalized.EndsWith("'"))) {
        if ($normalized.Length -ge 2) {
            return $normalized.Substring(1, $normalized.Length - 2)
        }
    }
    return $normalized
}

function Read-SimpleRegistryItems {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$RootKey
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Registry not found: $Path"
    }

    $bytes = [IO.File]::ReadAllBytes($Path)
    $prefix = [BitConverter]::ToString($bytes, 0, [Math]::Min($bytes.Length, 4))
    if ($prefix -match '^(FF-FE|FE-FF|00-00-FE-FF)') {
        # Preserve the existing UTF-16 and UTF-32 BOM handling for native callers.
        $reader = [IO.StreamReader]::new([IO.MemoryStream]::new($bytes))
        try { $text = $reader.ReadToEnd() } finally { $reader.Dispose() }
    }
    else {
        $offset = if ($prefix.StartsWith('EF-BB-BF')) { 3 } else { 0 }
        try {
            $text = [Text.UTF8Encoding]::new($false, $true).GetString($bytes, $offset, $bytes.Length - $offset)
        }
        catch [Text.DecoderFallbackException] {
            throw "Invalid UTF-8 in registry: $Path"
        }
    }
    $lines = $text -split '\r\n|\r|\n'
    $rootPattern = '^' + [regex]::Escape($RootKey) + ':\s*$'
    if ($RootKey -ceq 'documents') { $rootPattern = '^documents:' }
    $rootMatches = @($lines -match $rootPattern)
    if ($rootMatches.Count -eq 0) {
        throw "Registry root '$RootKey' not found: $Path"
    }
    if ($RootKey -ceq 'sources' -and $rootMatches.Count -gt 1) {
        Add-IntegrityError "duplicate source registry root: $RootKey"
    }

    $items = @()
    $current = $null
    $duplicateSourceFields = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)

    $catalogHeaders = @{}
    $rowsClosed = $false
    $lineNumber = 0
    foreach ($line in $lines) {
        $lineNumber++
        if ($RootKey -ceq 'documents' -and $line -match '^(version|documents):(.*)$') {
            $key = $Matches[1].ToLowerInvariant()
            $value = $Matches[2]
            if ($catalogHeaders.ContainsKey($key)) { throw "duplicate catalog header $key at line $lineNumber" }
            if ($key -eq 'documents') {
                if ($items.Count -or $null -ne $current) { throw "catalog documents header follows records at line $lineNumber" }
                $value = ($value -split '[ \t]+#', 2)[0].Trim()
                if ($value -and $value -notmatch '^\[[ \t]*\]$') { throw "unsupported catalog documents value at line $lineNumber" }
                $rowsClosed = [bool]$value
            }
            else {
                $rowsClosed = $catalogHeaders.ContainsKey('documents') -or $null -ne $current
            }
            $catalogHeaders[$key] = $true
            if ($null -ne $current) {
                $items += $current
                $current = $null
            }
            continue
        }
        if ($RootKey -ceq 'documents' -and $null -eq $current -and $line -match '^\s{4}(kind|path|status|applies_to):') {
            throw "catalog field outside documents at line $lineNumber"
        }
        if ($line -match '^\s{2}- id:\s*(.+?)\s*$') {
            if ($rowsClosed) { throw "catalog record outside documents at line $lineNumber" }
            if ($null -ne $current) {
                $items += $current
            }
            $current = @{}
            $current['id'] = Normalize-Scalar $Matches[1]
            $duplicateSourceFields.Clear()
            continue
        }

        if ($null -ne $current -and $line -match '^\s{4}([A-Za-z0-9_-]+):\s*(.*?)\s*$') {
            $key = $Matches[1]
            $value = $Matches[2]
            if ($RootKey -ceq 'sources') {
                $knownKey = $key.ToLowerInvariant()
                if ($knownKey -ceq 'volatility') {
                    # A comment after a plain or quoted category is outside the scalar.
                    $value = $value -creplace '^((["'']?)[a-z]+\2)[ \t]+#.*$', '$1'
                }
                if ($knownKey -ceq 'url') {
                    $value = $value -creplace '^(#.*|(["''])\s*\2[ \t]+#.*)$', ''
                }
                if ($knownSourceFields -ccontains $knownKey -and $current.ContainsKey($key)) {
                    if ($duplicateSourceFields.Add($knownKey)) {
                        Add-IntegrityError ("duplicate-source-field:{0}:{1}" -f $current['id'], $knownKey)
                    }
                    # The sequence entry owns the ID for subsequent reference diagnostics.
                    if ($knownKey -ceq 'id') { continue }
                }
            }
            $current[$key] = Normalize-Scalar $value
        }
    }

    if ($null -ne $current) {
        $items += $current
    }

    return @($items)
}

function Test-CatalogPathSpelling {
    param([string]$Root, [string]$RelativePath)
    $parent = $Root
    foreach ($part in $RelativePath.Split('/')) {
        if ($part -eq '..' -or $part.Contains('\')) { return $false }
        $found = $false
        foreach ($entry in [IO.Directory]::EnumerateFileSystemEntries($parent, $part)) {
            if ([string]::Equals([IO.Path]::GetFileName($entry), $part, [StringComparison]::Ordinal)) {
                $found = $true
                break
            }
        }
        if (-not $found) { return $false }
        $parent = [IO.Path]::Combine($parent, $part)
    }
    return $true
}

function Get-FrontMatter {
    param([Parameter(Mandatory = $true)][string]$Path)

    $lines = @(Get-Content -LiteralPath $Path)
    if ($lines.Count -lt 3 -or $lines[0].Trim() -ne '---') {
        return $null
    }

    $values = @{}
    $keys = @{}
    $seenIdentity = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $duplicateIdentity = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $closed = $false

    for ($i = 1; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line.Trim() -eq '---') {
            $closed = $true
            break
        }

        if ($line -match '^([A-Za-z0-9_-]+):\s*(.*?)\s*$') {
            $key = $Matches[1]
            if (@('id', 'kind', 'status') -ccontains $key -and -not $seenIdentity.Add($key)) {
                [void]$duplicateIdentity.Add($key)
            }
            $keys[$key] = $true
            $values[$key] = Normalize-Scalar $Matches[2]
        }
    }

    if (-not $closed) {
        Add-IntegrityError ("unterminated-frontmatter:{0}" -f $Path)
        return $null
    }

    return [pscustomobject]@{
        Keys = $keys
        Values = $values
        DuplicateIdentity = $duplicateIdentity
    }
}

function Get-DeclaredSourceReferences {
    param([string]$Content)

    $front = [regex]::Match($Content, '\A---[^\S\r\n]*\r?\n(?<body>.*?)\r?\n---(?:[^\S\r\n]*(?:\r?\n|\z))', 'Singleline')
    $declarations = [regex]::Matches($front.Groups['body'].Value,
        '^sources:[ \t]*(?<value>[^\r\n]*)(?<items>(?:\r?\n[ \t]*-[ \t]+[^\r\n]+)*)', 'Multiline')
    if ($declarations.Count -ne 1) {
        return @{ Valid = ($declarations.Count -eq 0); Ids = @() }
    }
    $value = $declarations[0].Groups['value'].Value.Trim()
    $items = $declarations[0].Groups['items'].Value
    if ($items) {
        if ($value) { return @{ Valid = $false; Ids = @() } }
        $members = [regex]::Matches($items, '^[ \t]*-[ \t]+([^\r\n]+)', 'Multiline') |
            ForEach-Object { $_.Groups[1].Value }
    }
    elseif ($value.StartsWith('[') -and $value.EndsWith(']')) {
        $inner = $value.Substring(1, $value.Length - 2).Trim()
        $members = @()
        if ($inner) {
            if ($inner.EndsWith(',')) { $inner = $inner.Substring(0, $inner.Length - 1) }
            $members = $inner.Split(',')
        }
    }
    elseif ($value) {
        $members = @($value)
    }
    else {
        return @{ Valid = $false; Ids = @() }
    }

    $ids = @()
    foreach ($member in $members) {
        $reference = Normalize-Scalar $member
        if ($reference -notmatch '^[^\s\x22\x27\[\]{},:]+$') {
            return @{ Valid = $false; Ids = @() }
        }
        $ids += $reference
    }
    return @{ Valid = $true; Ids = $ids }
}

function Test-RequiredFields {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Item,
        [Parameter(Mandatory = $true)][string[]]$Fields,
        [Parameter(Mandatory = $true)][string]$Label
    )

    foreach ($field in $Fields) {
        if (-not $Item.ContainsKey($field) -or [string]::IsNullOrWhiteSpace([string]$Item[$field])) {
            Add-IntegrityError ("missing-field:{0}:{1}" -f $Label, $field)
        }
    }
}

function Test-ReviewDates {
    param(
        [hashtable]$Fields,
        [string]$Subject,
        [string]$Id,
        [switch]$SkipBlank
    )

    $reviewDates = @{}
    foreach ($field in @('last_verified', 'review_due')) {
        if (-not $Fields.ContainsKey($field)) { continue }
        $value = [string]$Fields[$field]
        if ($SkipBlank -and [string]::IsNullOrWhiteSpace($value)) { continue }
        $parsed = [datetime]::MinValue
        if ([datetime]::TryParseExact($value, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture,
                [System.Globalization.DateTimeStyles]::None, [ref]$parsed)) {
            $reviewDates[$field] = $parsed
        }
        else {
            Add-IntegrityError ("invalid-{0}-date:{1}:{2}" -f $Subject, $Id, $field)
        }
    }
    if ($reviewDates.ContainsKey('last_verified') -and $reviewDates.ContainsKey('review_due') -and
        $reviewDates['review_due'] -lt $reviewDates['last_verified']) {
        Add-IntegrityError ("{0}-review-precedes-verification:{1}" -f $Subject, $Id)
    }
}

try {
    $catalogItems = @(Read-SimpleRegistryItems -Path $catalogPath -RootKey 'documents')
    $sourceItems = @(Read-SimpleRegistryItems -Path $sourcesPath -RootKey 'sources')
}
catch {
    Write-Error $_
    exit 1
}

$governedKinds = @('governance', 'policy', 'standard', 'pattern', 'playbook', 'reference')
$governedStatuses = @('active', 'deprecated', 'proposed', 'superseded', 'retired', 'archived', 'draft')
$catalogIds = @{}
$catalogPaths = @{}
$wrongSpelling = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
$sourceIds = @{}

foreach ($item in $catalogItems) {
    Test-RequiredFields -Item $item -Fields @('id', 'kind', 'path', 'status', 'applies_to') -Label 'catalog'

    $id = [string]$item['id']
    $path = [string]$item['path']

    if ($governedKinds -ccontains $item['kind'] -and $item['status'] -and $governedStatuses -cnotcontains $item['status']) {
        Add-IntegrityError ("invalid-governed-catalog-status:{0}:{1}" -f $id, $item['status'])
    }

    if ($catalogIds.ContainsKey($id)) {
        Add-IntegrityError ("duplicate-catalog-id:{0}" -f $id)
    }
    else {
        $catalogIds[$id] = $true
    }

    if ($catalogPaths.ContainsKey($path)) {
        Add-IntegrityError ("duplicate-catalog-path:{0}" -f $path)
    }
    else {
        $catalogPaths[$path] = $true
    }

    # The portable catalog uses slash-separated file paths without redundant components.
    if ($path -match '(^|/)\./|/\.$|//|/$') {
        Add-IntegrityError ("noncanonical-catalog-path:{0}:{1}" -f $id, $path)
        continue
    }

    $fullPath = Join-Path $repoRoot ($path.Replace('/', [System.IO.Path]::DirectorySeparatorChar))
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
        Add-IntegrityError ("missing-catalog-path:{0}:{1}" -f $id, $path)
        continue
    }
    if (-not (Test-CatalogPathSpelling -Root $repoRoot -RelativePath $path)) {
        [void]$wrongSpelling.Add($path)
        Add-IntegrityError ("catalog-path-spelling-mismatch:{0}:{1}" -f $id, $path)
        continue
    }

    if ([System.IO.Path]::GetExtension($fullPath) -ieq '.md') {
        $frontMatter = Get-FrontMatter -Path $fullPath
        $kind = [string]$item['kind']
        $requiresNormativeMetadata = $governedKinds -contains $kind
        $isDecision = $kind -eq 'decision' -or $path.StartsWith('decisions/', [StringComparison]::Ordinal)

        if ($isDecision -and $kind -cne 'decision') {
            Add-IntegrityError ("catalog-kind-mismatch:{0}:{1}:decision" -f $id, $kind)
        }
        if ($requiresNormativeMetadata -or $isDecision) {
            if ($null -eq $frontMatter) {
                Add-IntegrityError ("missing-frontmatter:{0}:{1}" -f $id, $path)
            }
            else {
                $requiredKeys = @('status')
                if ($requiresNormativeMetadata) {
                    $requiredKeys = @('id', 'kind', 'status', 'owner', 'version', 'applies_to', 'sources', 'last_verified', 'review_due')
                }
                foreach ($requiredKey in $requiredKeys) {
                    if (-not $frontMatter.Keys.ContainsKey($requiredKey)) {
                        Add-IntegrityError ("missing-frontmatter-field:{0}:{1}" -f $id, $requiredKey)
                    }
                }

                foreach ($key in @('id', 'kind', 'status')) {
                    if ($frontMatter.DuplicateIdentity.Contains($key)) {
                        Add-IntegrityError ("duplicate-frontmatter-identity:{0}:{1}" -f $id, $key)
                    }
                }

                if ($requiresNormativeMetadata -and $item['status'] -ceq 'active') {
                    Test-ReviewDates -Fields $frontMatter.Values -Subject document -Id $id
                }

                if ($frontMatter.Values.ContainsKey('id') -and $frontMatter.Values['id'] -ne $id) {
                    Add-IntegrityError ("frontmatter-id-mismatch:{0}:{1}" -f $id, $frontMatter.Values['id'])
                }
                if ($frontMatter.Values.ContainsKey('kind') -and $frontMatter.Values['kind'] -ne $kind) {
                    Add-IntegrityError ("frontmatter-kind-mismatch:{0}:{1}:{2}" -f $id, $frontMatter.Values['kind'], $kind)
                }
                if ($frontMatter.Values.ContainsKey('status') -and $frontMatter.Values['status'] -ne $item['status']) {
                    Add-IntegrityError ("frontmatter-status-mismatch:{0}:{1}:{2}" -f $id, $frontMatter.Values['status'], $item['status'])
                }
            }
        }
    }
}

foreach ($item in $sourceItems) {
    Test-RequiredFields -Item $item -Fields $requiredSourceFields -Label 'source'

    $id = [string]$item['id']
    if ($sourceIds.ContainsKey($id)) {
        Add-IntegrityError ("duplicate-source-id:{0}" -f $id)
    }
    else {
        $sourceIds[$id] = $true
    }

    $tier = if ($item.ContainsKey('tier')) { [string]$item['tier'] } else { $null }
    if ($null -ne $tier -and @('A', 'B', 'C', 'D') -notcontains $tier) {
        Add-IntegrityError ("invalid-source-tier:{0}:{1}" -f $id, $tier)
    }
    $volatility = [string]$item['volatility']
    if (-not [string]::IsNullOrWhiteSpace($volatility) -and $volatility -cnotmatch '^(high|medium|low)$') {
        Add-IntegrityError ("invalid-source-volatility:{0}" -f $id)
    }

    Test-ReviewDates -Fields $item -Subject source -Id $id -SkipBlank
}

$declaredSourceIds = [Collections.Generic.HashSet[string]]::new([string[]]@($sourceIds.Keys), [StringComparer]::Ordinal)
$sourceBearingKinds = @('governance', 'policy', 'standard', 'pattern', 'playbook', 'reference', 'decision')
foreach ($item in $catalogItems) {
    if ($sourceBearingKinds -notcontains [string]$item['kind']) {
        continue
    }

    $path = [string]$item['path']
    if ($wrongSpelling.Contains($path) -or [System.IO.Path]::GetExtension($path) -ine '.md') {
        continue
    }

    $fullPath = Join-Path $repoRoot ($path.Replace('/', [System.IO.Path]::DirectorySeparatorChar))
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
        continue
    }

    [string]$content = Get-Content -LiteralPath $fullPath -Raw
    $reported = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($match in [regex]::Matches($content, '\bsrc-[a-z0-9][a-z0-9-]*\b')) {
        if (-not $sourceIds.ContainsKey($match.Value)) {
            Add-IntegrityError ("unknown-source-id:{0}:{1}" -f $item['id'], $match.Value)
            [void]$reported.Add($match.Value)
        }
    }
    $declared = Get-DeclaredSourceReferences -Content $content
    if (-not $declared.Valid) {
        Add-IntegrityError ("invalid-source-references:{0}" -f $item['id'])
    }
    foreach ($sourceId in $declared.Ids) {
        if (-not $declaredSourceIds.Contains($sourceId) -and $reported.Add($sourceId)) {
            Add-IntegrityError ("unknown-source-id:{0}:{1}" -f $item['id'], $sourceId)
        }
    }
}

if (-not (Test-Path -LiteralPath $skillBundlePath -PathType Leaf)) {
    Add-IntegrityError "missing-skill-bundle:agent-config/codex/skills/engineering-handbook/bundle.json"
}
else {
    try {
        $jsonParameters = @{ InputObject = (Get-Content -LiteralPath $skillBundlePath -Raw) }
        # Keep a one-element array distinguishable from the object it contains.
        if ((Get-Command ConvertFrom-Json).Parameters.ContainsKey('NoEnumerate')) {
            $jsonParameters.NoEnumerate = $true
        }
        $bundle = ConvertFrom-Json @jsonParameters
        if ($null -eq $bundle -or $bundle.GetType() -ne [System.Management.Automation.PSCustomObject]) {
            Add-IntegrityError "invalid-skill-bundle-root:expected-object"
        }
        else {
            $version = $bundle.schema_version
            if (($version -isnot [int] -and $version -isnot [long]) -or $version -ne 1 -or
                $bundle.skill_name -isnot [string] -or
                -not [string]::Equals($bundle.skill_name, 'engineering-handbook', [StringComparison]::Ordinal)) {
                Add-IntegrityError "invalid-skill-bundle-header"
            }

            $includes = $bundle.include
            if ($includes -isnot [array]) {
                Add-IntegrityError "invalid-skill-bundle-include:expected-array"
                $includes = @()
            }
            foreach ($entry in $includes) {
                if ($entry -isnot [string]) {
                    Add-IntegrityError "invalid-skill-bundle-include:expected-string"
                    continue
                }
                $entryPath = $entry
                if ($entryPath -eq '' -or $entryPath.Contains('\') -or
                    ($entryPath -ne '.' -and $entryPath -match '(?:^|/)\.(?:/|$)|//|/$')) {
                    Add-IntegrityError ("noncanonical-skill-bundle-include:{0}" -f $entryPath)
                    continue
                }
                $candidate = Join-Path $repoRoot ($entryPath.Replace('/', [System.IO.Path]::DirectorySeparatorChar))
                if (-not (Test-Path -LiteralPath $candidate)) {
                    Add-IntegrityError ("missing-skill-bundle-include:{0}" -f $entryPath)
                }
            }
        }
    }
    catch {
        Add-IntegrityError ("invalid-skill-bundle-json:{0}" -f $_.Exception.Message)
    }
}

if ($errors.Count -gt 0) {
    foreach ($message in $errors) {
        Write-Output "ERROR $message"
    }
    Write-Output ("FAIL handbook-integrity errors={0}" -f $errors.Count)
    exit 1
}

Write-Output ("PASS handbook-integrity catalog={0} sources={1}" -f $catalogItems.Count, $sourceItems.Count)
exit 0
