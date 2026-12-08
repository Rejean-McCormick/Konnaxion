#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$Repo = (Split-Path -Parent $PSScriptRoot),
    [string]$Python = '',
    [ValidateSet('All','Backend','Frontend','Contracts')]
    [string]$Suite = 'All'
)
$ErrorActionPreference = 'Stop'
if (-not $Python) {
    $candidate = Join-Path $Repo 'backend\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $candidate)) { throw 'Konnaxion .venv absent; specify -Python explicitly' }
    $Python = $candidate
}
function Assert-Native([string]$Action) {
    if ($LASTEXITCODE -ne 0) { throw "$Action failed ($LASTEXITCODE)" }
}
if ($Suite -in @('All','Frontend','Contracts')) {
    Push-Location (Join-Path $Repo 'frontend')
    try {
        if (-not (Test-Path -LiteralPath 'node_modules/typescript/bin/tsc')) {
            throw 'Dependances frontend absentes: preparer le frontend avec la procedure Konnaxion habituelle. Aucun install automatique.'
        }
        if ($Suite -in @('All','Frontend')) {
            node scripts/test-ekoh-personal.cjs
            Assert-Native 'tests de serialisation frontend'
            node scripts/check-i18n.mjs
            Assert-Native 'i18n et navigation'
            node node_modules/typescript/bin/tsc --noEmit --incremental false -p tsconfig.typecheck.json
            Assert-Native 'TypeScript frontend complet (configuration typecheck)'
        }
        if ($Suite -in @('All','Contracts')) {
            & $Python scripts/check-ekoh-personal-contracts.py
            Assert-Native 'contrats frontend vers backend'
        }
    } finally { Pop-Location }
}
if ($Suite -notin @('All','Backend')) {
    Write-Host "EkoH qualification suite $Suite completed."
    return
}
Push-Location (Join-Path $Repo 'backend')
try {
    & $Python -c "import sys, rdflib; from jsonschema import Draft202012Validator, FormatChecker; import importlib.metadata as m; print(sys.executable); print('RDFLib',rdflib.__version__,'jsonschema',m.version('jsonschema')); assert rdflib.__version__ == '7.5.0'"
    Assert-Native 'RDFLib et jsonschema Draft 2020-12 requis dans le venv'
    & $Python -m unittest konnaxion.ekoh.tests.test_esco_source konnaxion.ekoh.tests.test_esco_projection konnaxion.ekoh.tests.test_esco_cache konnaxion.ekoh.tests.test_esco_domains konnaxion.ekoh.tests.test_esco_indirect konnaxion.ekoh.tests.test_etf_context konnaxion.ekoh.tests.test_esco_enrichment konnaxion.ekoh.tests.test_evidence_preview konnaxion.ekoh.tests.test_source_contracts konnaxion.ekoh.tests.test_experience_input konnaxion.ekoh.tests.test_competence_input konnaxion.ekoh.tests.test_consent_input konnaxion.ekoh.tests.test_expertise_lens konnaxion.ekoh.tests.test_discovery_query -v
    Assert-Native 'tests hors SQL'
    & $Python (Join-Path $Repo 'scripts/check_worlds_ownership.py')
    Assert-Native 'Worlds ownership'
    & $Python -c 'import django, psycopg; print(django.get_version(), psycopg.__version__)'
    Assert-Native 'Django et psycopg requis dans le Python choisi'
    # Reject nonlocal Docker endpoints before any container operation. The
    # local named pipe is the expected Windows Docker Desktop transport.
    if ($env:DOCKER_HOST -and $env:DOCKER_HOST -notmatch '^(npipe:////\./pipe/|unix:///)') {
        throw 'DOCKER_HOST is not a local socket/named pipe; refusing qualification.'
    }
    $dockerContext = docker context show
    Assert-Native 'docker context show'
    $dockerEndpoint = docker context inspect $dockerContext --format '{{.Endpoints.docker.Host}}'
    Assert-Native 'docker context inspect'
    if ($dockerEndpoint -notmatch '^(npipe:////\./pipe/|unix:///)') {
        throw 'Docker context is not local; refusing qualification.'
    }
    $settings = 'konnaxion.ekoh.catalog.qualification_settings' 
    $name = 'ekoh-diag-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
    $password = [guid]::NewGuid().ToString('N')
    $oldPort = $env:EKOH_TEST_PG_PORT
    $oldPassword = $env:EKOH_TEST_PG_PASSWORD
    $oldPgOptions = $env:PGOPTIONS
    $started = $false
    Write-Host "Disposable PostgreSQL container: $name"
    try {
        # Only this disposable container; no host database, no DATABASE_URL.
        docker --context $dockerContext run --rm -d --name $name --label 'koa.diag.ekoh=1' -p '127.0.0.1::5432' -e "POSTGRES_PASSWORD=$password" -e 'POSTGRES_DB=ekoh_lot02' postgres:16 | Out-Null
        Assert-Native 'docker run postgres:16'
        $started = $true
        $binding = docker --context $dockerContext port $name '5432/tcp'
        Assert-Native 'docker port'
        if ($binding -notmatch '^127\.0\.0\.1:(\d+)$') { throw "Unexpected binding: $binding" }
        $env:EKOH_TEST_PG_PORT = $Matches[1]
        $env:EKOH_TEST_PG_PASSWORD = $password
        $ready = $false
        foreach ($i in 1..60) {
            docker --context $dockerContext exec $name pg_isready -h 127.0.0.1 -U postgres -d ekoh_lot02 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) { $ready = $true; break }
            Start-Sleep -Seconds 1
        }
        if (-not $ready) { throw 'Disposable PostgreSQL not ready' }
        & $Python -m django check "--settings=$settings"
        Assert-Native 'Django check catalogue'
        & $Python -m django makemigrations --check --dry-run "--settings=$settings"
        Assert-Native 'migration consistency'
        & $Python -m django test konnaxion.ekoh.catalog.tests konnaxion.ekoh.catalog.test_source_contracts_sql --noinput "--settings=$settings" -v 2
        Assert-Native 'PostgreSQL fixture tests'
        Write-Host 'Qualification : dossier, consentements, Expertise Lens, recherche et contexte UI, migrations et deux schemas Worlds de test...'
        $dossierSettings = 'konnaxion.ekoh.tests.dossier_qualification_settings'
        $env:PGOPTIONS = '-c statement_timeout=180000'
        & $Python -m django check "--settings=$dossierSettings"
        Assert-Native 'Django check dossier'
        & $Python -m django makemigrations ekoh --check --dry-run "--settings=$dossierSettings"
        Assert-Native 'migration consistency dossier'
        & $Python -m django test konnaxion.ekoh.tests.test_experience_dossier_sql --noinput "--settings=$dossierSettings" -v 2
        Assert-Native 'Private dossier fixture tests'
        Write-Host 'Qualification GC3b : sessions Django, CSRF, middleware Worlds, deux releases provisionnees et frontiere Smart Vote...'
        $httpSettings = 'konnaxion.ekoh.tests.http_qualification_settings'
        & $Python -m django check "--settings=$httpSettings"
        Assert-Native 'Django check HTTP fixture'
        & $Python -m django test konnaxion.ekoh.tests.test_ekoh_http --noinput "--settings=$httpSettings" -v 2
        Assert-Native 'HTTP session, World integration and physical clone isolation tests'
        Write-Host 'Qualification PostgreSQL terminee (base jetable uniquement; aucun import RDF ni migration reelle).'  -ForegroundColor Green
    } finally {
        $cleanupFailed = $false
        if ($started) {
            docker --context $dockerContext rm -f $name | Out-Null
            $cleanupFailed = ($LASTEXITCODE -ne 0)
        }
        if ($null -eq $oldPgOptions) { Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue } else { $env:PGOPTIONS = $oldPgOptions }
        if ($null -eq $oldPort) { Remove-Item Env:EKOH_TEST_PG_PORT -ErrorAction SilentlyContinue } else { $env:EKOH_TEST_PG_PORT = $oldPort }
        if ($null -eq $oldPassword) { Remove-Item Env:EKOH_TEST_PG_PASSWORD -ErrorAction SilentlyContinue } else { $env:EKOH_TEST_PG_PASSWORD = $oldPassword }
        if ($cleanupFailed) { throw "Disposable PostgreSQL cleanup failed: $name" }
    }
} finally { Pop-Location }

Write-Host "EkoH qualification suite $Suite completed."
