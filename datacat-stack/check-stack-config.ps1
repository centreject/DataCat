# Windows PowerShell 5.1 / PowerShell 7. 컨테이너를 실행하거나 실제 키를 읽지 않는다.
$ErrorActionPreference = 'Stop'

function Assert-Stack($Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Get-StackConfig {
    param([string[]]$Files, [string[]]$Profiles = @(), [string]$EnvFile = 'empty.env', [string]$Project = '')
    $composeArgs = @('compose', '--env-file', (Join-Path $stackTemp $EnvFile))
    if ($Project) { $composeArgs += @('-p', $Project) }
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

function Assert-RealModel($Config, [string]$Zone = '[]', [string]$Profile = 'lite', [string]$Build = 'unknown') {
    Assert-Stack ($Config.services.model.build.context -match '[/\\]model-service$') '실제 모델 빌드 경로 오류.'
    Assert-Stack ($Config.services.model.build.dockerfile -eq 'Dockerfile') '모의 모델 Dockerfile이 남아 있습니다.'
    Assert-Stack ($Config.services.model.image -eq 'datacat/week10-model-real:local') '실제 모델 이미지 설정 오류.'
    Assert-Stack ($Config.services.model.environment.MODEL_PROFILE -eq $Profile) '실제 모델 프로필 전달 오류.'
    Assert-Stack ($Config.services.model.environment.PACKAGE_ZONE -ceq $Zone) '문 앞 구역 JSON 전달 오류.'
    Assert-Stack ($Config.services.model.build.args.BUILD_COMMIT -eq $Build) '모델 빌드 커밋 전달 오류.'
    $gpu = @($Config.services.model.deploy.resources.reservations.devices)
    Assert-Stack ($gpu.Count -eq 1 -and $gpu[0].driver -eq 'nvidia' -and $gpu[0].count -eq 1 -and $gpu[0].capabilities -contains 'gpu') 'NVIDIA GPU 예약 설정 오류.'
    $weights = @($Config.services.model.volumes | Where-Object { $_.target -eq '/models' })
    Assert-Stack ($weights.Count -eq 1 -and $weights[0].type -eq 'volume' -and $weights[0].source -eq 'model-weights' -and -not $weights[0].read_only) '모델 가중치·평소 사진 정보 저장 볼륨 오류.'
    Assert-Stack ($Config.volumes.'model-weights'.name -eq ($Config.name + '_model-weights')) '모델 볼륨 프로젝트 이름 오류.'
    Assert-Stack ($Config.services.api.environment.MODEL_SERVICE_URL -eq 'http://model:8000') 'Spring의 모델 주소 오류.'
    Assert-Stack ($Config.services.api.depends_on.model.condition -eq 'service_healthy') 'Spring의 모델 준비 대기 설정 오류.'
}

function Assert-WebTunnel($Config) {
    Assert-Stack ($Config.services.app -and $Config.services.tunnel) '웹 앱 또는 터널 누락.'
    Assert-Stack ($Config.services.app.depends_on.api.condition -eq 'service_healthy') '웹 앱의 Spring 연결 설정 오류.'
    Assert-Stack ($Config.services.tunnel.environment.TUNNEL_TOKEN -eq $env:CF_TUNNEL_TOKEN) '터널 환경변수 오류.'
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
        # PowerShell 7.5+의 .NET 호출에 $null을 넘기면 빈 값이 남을 수 있다.
        # 빈 환경변수도 --env-file보다 우선하므로 provider로 키 자체를 삭제한다.
        Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        Assert-Stack (-not (Test-Path -LiteralPath "Env:$name")) "검사용 환경변수 초기화 실패: $name"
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
    Write-Host 'PASS 1/13: PR #33 mock tunnel key wiring and empty default'

    $server = Get-StackConfig -Files @('docker-compose.server.yml')
    Assert-Spring $server 'datacat-week9' '18080'
    Assert-Stack ($server.services.api.environment.FCM_ENABLED -eq 'false') '기본 FCM 설정 오류.'
    Write-Host 'PASS 2/13: canonical Spring configuration and existing volume names'

    $serverFcm = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-fcm.yml')
    Assert-Spring $serverFcm 'datacat-week9' '18080'
    Assert-Fcm $serverFcm
    Write-Host 'PASS 3/13: canonical Spring + FCM and snapshot mounts'

    $app = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-app.yml') -Profiles @('tunnel')
    Assert-Spring $app 'datacat-week9' '18080'
    Assert-Stack ($app.services.app -and $app.services.tunnel) '웹 앱 또는 터널 누락.'
    Assert-Stack ($app.services.app.depends_on.api.condition -eq 'service_healthy') '웹 앱의 Spring 연결 설정 오류.'
    Assert-Stack ($app.services.tunnel.environment.TUNNEL_TOKEN -eq $env:CF_TUNNEL_TOKEN) '터널 환경변수 오류.'
    Write-Host 'PASS 4/13: canonical Spring + web app + tunnel configuration'

    $appFcm = Get-StackConfig -Files @('docker-compose.server.yml', 'docker-compose.server-app.yml', 'docker-compose.server-fcm.yml') -Profiles @('tunnel')
    Assert-Spring $appFcm 'datacat-week9' '18080'
    Assert-Fcm $appFcm
    Write-Host 'PASS 5/13: canonical Spring + web app + tunnel + FCM configuration'

    $legacy = Get-StackConfig -Files @('docker-compose.yml', 'docker-compose.spring.yml') -Profiles @('backend')
    Assert-Spring $legacy 'datacat' '8080'
    Assert-Stack ($legacy.services.api.build.dockerfile -eq 'Dockerfile') '기존 구성의 공용 Dockerfile 참조 오류.'
    Assert-Stack ($legacy.services.api.healthcheck.test[1] -eq 'curl' -and ($legacy.services.api.healthcheck.test -join ' ') -match '/api/v1/events') '기존 구성의 HTTP healthcheck 오류.'
    Assert-Stack ($legacy.services.api.environment.FCM_ENABLED -eq 'false') '기존 구성의 기본 FCM 설정 오류.'
    Write-Host 'PASS 6/13: legacy compatibility, shared Dockerfile and HTTP healthcheck'

    $legacyFcm = Get-StackConfig -Files @('docker-compose.yml', 'docker-compose.spring.yml', 'docker-compose.server-fcm.yml') -Profiles @('backend', 'tunnel')
    Assert-Spring $legacyFcm 'datacat' '8080'
    Assert-Fcm $legacyFcm
    Write-Host 'PASS 7/13: legacy compatibility + FCM and snapshot mounts'

    $realFiles = @('docker-compose.server.yml', 'docker-compose.server-real.yml')
    $real = Get-StackConfig -Files $realFiles
    Assert-Spring $real 'datacat-week9' '18080'
    Assert-RealModel $real
    Assert-Stack ($real.services.api.environment.FCM_ENABLED -eq 'false') '실제 모델 구성의 기본 FCM 설정 오류.'
    Write-Host 'PASS 8/13: real model defaults, GPU and persistent model volume'

    $realFcm = Get-StackConfig -Files ($realFiles + @('docker-compose.server-fcm.yml'))
    Assert-Spring $realFcm 'datacat-week9' '18080'
    Assert-RealModel $realFcm
    Assert-Fcm $realFcm
    Write-Host 'PASS 9/13: real model + FCM'

    $realApp = Get-StackConfig -Files ($realFiles + @('docker-compose.server-app.yml')) -Profiles @('tunnel')
    Assert-Spring $realApp 'datacat-week9' '18080'
    Assert-RealModel $realApp
    Assert-WebTunnel $realApp
    Write-Host 'PASS 10/13: real model + web app + tunnel'

    $realAppFcm = Get-StackConfig -Files ($realFiles + @('docker-compose.server-app.yml', 'docker-compose.server-fcm.yml')) -Profiles @('tunnel')
    Assert-Spring $realAppFcm 'datacat-week9' '18080'
    Assert-RealModel $realAppFcm
    Assert-Fcm $realAppFcm
    Assert-WebTunnel $realAppFcm
    Write-Host 'PASS 11/13: real model + web app + tunnel + FCM'

    # 실제 .env를 읽지 않고, 공백 포함 JSON·프로필·커밋·프로젝트 이름 전달을 확인한다.
    $sampleZone = '[[0.1, 0.8], [0.5, 0.8], [0.5, 1.0], [0.1, 1.0]]'
    $sampleEnv = "DATACAT_MODEL_PACKAGE_ZONE='$sampleZone'`nDATACAT_MODEL_PROFILE=full`nDATACAT_MODEL_BUILD_COMMIT=config-check-build`n"
    [System.IO.File]::WriteAllText((Join-Path $stackTemp 'real-model.env'), $sampleEnv, [System.Text.UTF8Encoding]::new($false))
    $configuredReal = Get-StackConfig -Files $realFiles -EnvFile 'real-model.env' -Project 'datacat-week10-real'
    Assert-Spring $configuredReal 'datacat-week10-real' '18080'
    Assert-RealModel $configuredReal -Zone $sampleZone -Profile 'full' -Build 'config-check-build'
    Write-Host 'PASS 12/13: .env zone/profile/build values and explicit project volumes'

    [System.IO.File]::WriteAllText((Join-Path $stackTemp 'blank-model.env'), "DATACAT_MODEL_PACKAGE_ZONE=`nDATACAT_MODEL_PROFILE=`nDATACAT_MODEL_BUILD_COMMIT=`n")
    $blankReal = Get-StackConfig -Files $realFiles -EnvFile 'blank-model.env'
    Assert-RealModel $blankReal
    Write-Host 'PASS 13/13: blank model settings fall back to safe defaults'
    Write-Host 'All Compose configuration checks passed. No containers or volumes were changed.'
}
finally {
    foreach ($name in $savedEnvironment.Keys) {
        if ($null -eq $savedEnvironment[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        }
        else {
            Set-Item -LiteralPath "Env:$name" -Value $savedEnvironment[$name]
        }
    }
    if (Test-Path -LiteralPath $stackTemp) { Remove-Item -LiteralPath $stackTemp -Recurse -Force }
}
