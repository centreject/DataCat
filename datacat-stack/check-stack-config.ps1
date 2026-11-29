# Windows PowerShell 5.1 / PowerShell 7. 컨테이너를 실행하거나 실제 키를 읽지 않는다.
$ErrorActionPreference = 'Stop'

function Assert-Stack($Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Get-StackConfig {
    param([string[]]$Files, [string[]]$Profiles = @())
    $composeArgs = @('compose', '--env-file', (Join-Path $stackTemp 'empty.env'))
    foreach ($file in $Files) { $composeArgs += @('-f', (Join-Path $PSScriptRoot $file)) }
    foreach ($profile in $Profiles) { $composeArgs += @('--profile', $profile) }
    $composeArgs += @('config', '--format', 'json')
    # Compose가 UTF-8 JSON 파일을 쓰게 하여 Windows 콘솔 인코딩을 거치지 않는다.
    $jsonPath = Join-Path $stackTemp 'compose-config.json'
    & docker @composeArgs --output $jsonPath
    if ($LASTEXITCODE -ne 0) { throw "Compose config 실패: $($Files -join ' + ')" }
    return (Get-Content -LiteralPath $jsonPath -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Assert-Spring($Config, [string]$Project, [string]$Port) {
    Assert-Stack ($Config.name -eq $Project) '기존 Compose 프로젝트 이름이 달라졌습니다.'
    Assert-Stack ($Config.services.api.build.context -match '[/\\]server$') 'Spring 빌드 경로 오류.'
    Assert-Stack (-not $Config.services.api.build.dockerfile_inline) '중복 inline Dockerfile이 남아 있습니다.'
    Assert-Stack (-not $Config.services.api.environment.SPRING_PROFILES_ACTIVE) '기본 dev 프로필이 켜졌습니다.'
    Assert-Stack ($Config.services.api.environment.TZ -eq 'Asia/Seoul') 'Spring 시간대 오류.'
    Assert-Stack (@($Config.services.api.ports | Where-Object { $_.published -eq $Port -and $_.target -eq 8080 }).Count -eq 1) 'Spring 공개 포트 오류.'
    Assert-Stack (@($Config.services.api.volumes | Where-Object { $_.source -eq 'spring-snapshots' -and $_.target -eq '/data/snapshots' }).Count -eq 1) '사진 볼륨 누락.'
    Assert-Stack ($Config.volumes.'db-data'.name -eq "${Project}_db-data") 'DB 볼륨 이름 변경.'
    Assert-Stack ($Config.volumes.'spring-snapshots'.name -eq "${Project}_spring-snapshots") '사진 볼륨 이름 변경.'
}

function Assert-Fcm($Config) {
    Assert-Stack ($Config.services.api.environment.FCM_ENABLED -eq 'true') 'FCM overlay가 적용되지 않았습니다.'
    $keyMounts = @($Config.services.api.volumes | Where-Object { $_.target -eq '/run/secrets/datacat-firebase.json' })
    Assert-Stack ($keyMounts.Count -eq 1 -and $keyMounts[0].read_only -eq $true -and $keyMounts[0].type -eq 'bind' -and -not $keyMounts[0].bind.create_host_path) 'FCM 키의 읽기 전용 마운트 오류.'
}

Get-Command docker -ErrorAction Stop | Out-Null
$composeFiles = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'docker-compose*.yml')
$composeText = ($composeFiles | ForEach-Object { Get-Content -LiteralPath $_.FullName -Raw }) -join "`n"
$variables = @('COMPOSE_FILE', 'COMPOSE_PROJECT_NAME', 'COMPOSE_PROFILES', 'COMPOSE_ENV_FILES', 'COMPOSE_DISABLE_ENV_FILE')
$variables += @([regex]::Matches($composeText, '\$\{([A-Za-z_][A-Za-z_0-9]*)') | ForEach-Object { $_.Groups[1].Value })
$variables = @($variables | Sort-Object -Unique)
$savedEnvironment = @{}
$stackTemp = Join-Path ([System.IO.Path]::GetTempPath()) ('datacat-compose-check-' + [guid]::NewGuid().ToString('N'))

try {
    foreach ($name in $variables) {
        $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    [System.IO.Directory]::CreateDirectory($stackTemp) | Out-Null
    [System.IO.File]::WriteAllText((Join-Path $stackTemp 'empty.env'), '')
    $fakeKey = Join-Path $stackTemp 'not-a-real-firebase-key.json'
    [System.IO.File]::WriteAllText($fakeKey, '{}')
    $env:DATACAT_TEST_FCM_KEY_FILE = $fakeKey
    $env:CF_TUNNEL_TOKEN = 'config-check-only-not-a-real-token'

    $mock = Get-StackConfig -Files @('docker-compose.yml')
    Assert-Stack ($mock.services.api.environment.PSObject.Properties.Name -contains 'MOCK_ADMIN_KEY') 'PR #33의 목업 터널 관리 키 설정이 누락되었습니다.'
    Assert-Stack (-not $mock.services.api.environment.MOCK_ADMIN_KEY) '목업 터널 관리 키의 기본값은 비어 있어야 합니다.'
    Assert-Stack ($mock.services.api.environment.PSObject.Properties.Name -notcontains 'MOCK_ADMIN_API_KEY') '이전 PR #32 관리 키 설정이 남아 있습니다.'
    Write-Host 'PASS 1/7: PR #33 mock tunnel key wiring and empty default'

    $server = Get-StackConfig -Files @('docker-compose.server.yml')
    Assert-Spring $server 'datacat-week9' '18080'
    Assert-Stack ($server.services.api.environment.FCM_ENABLED -eq 'false') '기본 FCM 설정 오류.'
    Write-Host 'PASS 2/7: canonical Spring configuration and existing volume names'

    $serverFcm = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-fcm.yml')
    Assert-Spring $serverFcm 'datacat-week9' '18080'
    Assert-Fcm $serverFcm
    Write-Host 'PASS 3/7: canonical Spring + FCM and snapshot mounts'

    $app = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-app.yml') -Profiles @('tunnel')
    Assert-Spring $app 'datacat-week9' '18080'
    Assert-Stack ($app.services.app -and $app.services.tunnel) '웹 앱 또는 터널 누락.'
    Assert-Stack ($app.services.app.depends_on.api.condition -eq 'service_healthy') '웹 앱의 Spring 연결 설정 오류.'
    Assert-Stack ($app.services.tunnel.environment.TUNNEL_TOKEN -eq $env:CF_TUNNEL_TOKEN) '터널 환경변수 오류.'
    Write-Host 'PASS 4/7: canonical Spring + web app + tunnel configuration'

    $appFcm = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-app.yml', 'docker-compose.server-fcm.yml') -Profiles @('tunnel')
    Assert-Spring $appFcm 'datacat-week9' '18080'
    Assert-Fcm $appFcm
    Write-Host 'PASS 5/7: canonical Spring + web app + tunnel + FCM configuration'

    $legacy = Get-StackConfig -Files @('docker-compose.yml', 'docker-compose.spring.yml') -Profiles @('backend')
    Assert-Spring $legacy 'datacat' '8080'
    Assert-Stack ($legacy.services.api.build.dockerfile -eq 'Dockerfile') '기존 구성의 공용 Dockerfile 참조 오류.'
    Assert-Stack ($legacy.services.api.healthcheck.test[1] -eq 'curl' -and ($legacy.services.api.healthcheck.test -join ' ') -match '/api/v1/events') '기존 구성의 HTTP healthcheck 오류.'
    Assert-Stack ($legacy.services.api.environment.FCM_ENABLED -eq 'false') '기존 구성의 기본 FCM 설정 오류.'
    Write-Host 'PASS 6/7: legacy compatibility, shared Dockerfile and HTTP healthcheck'

    $legacyFcm = Get-StackConfig -Files @('docker-compose.yml', 'docker-compose.spring.yml', 'docker-compose.server-fcm.yml') -Profiles @('backend', 'tunnel')
    Assert-Spring $legacyFcm 'datacat' '8080'
    Assert-Fcm $legacyFcm
    Write-Host 'PASS 7/7: legacy compatibility + FCM and snapshot mounts'
    Write-Host 'All Compose configuration checks passed. No containers or volumes were changed.'
}
finally {
    foreach ($name in $savedEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name], 'Process')
    }
    if (Test-Path -LiteralPath $stackTemp) { Remove-Item -LiteralPath $stackTemp -Recurse -Force }
}
