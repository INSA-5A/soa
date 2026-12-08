param([switch]$Configurer)

$ErrorActionPreference = 'Stop'
$services = @(
    @{ Nom = 'ms_discovery'; Port = 8761; Route = '/eureka/apps' }
    @{ Nom = 'client'; Port = 8081; Route = '/client/exists/0'; Code = '010' }
    @{ Nom = 'article'; Port = 8083; Route = '/article/0'; Code = '012' }
    @{ Nom = 'order'; Port = 8082; Route = '/order'; Code = '011' }
)

$racine = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $racine 'ms_discovery/mvnw.cmd'))) {
    $racine = Join-Path $racine 'soa'
}

$stockage = Join-Path $env:LOCALAPPDATA 'SOA'
$fichierSecrets = Join-Path $stockage 'mysql-secrets.xml'
$dossierLogs = Join-Path $stockage ("logs/{0:yyyyMMdd-HHmmss}-{1}" -f (Get-Date), $PID)
$processusLances = @{}

function Utiliser-Java {
    $candidats = @($env:JAVA_HOME)
    $javac = Get-Command javac.exe -ErrorAction SilentlyContinue
    if ($javac) {
        $candidats += Split-Path -Parent (Split-Path -Parent $javac.Source)
    }
    $jdkLocal = Join-Path $env:TEMP 'soa-stock-verification-tools'
    $candidats += (Get-ChildItem -LiteralPath $jdkLocal -Directory -Filter 'jdk-*' -ErrorAction SilentlyContinue).FullName

    foreach ($jdk in $candidats) {
        if ($jdk -and (Test-Path -LiteralPath (Join-Path $jdk 'bin/javac.exe'))) {
            $version = & (Join-Path $jdk 'bin/javac.exe') -version
            if ($version -match '^javac 21(?:\.|$)') {
                $env:JAVA_HOME = $jdk
                $env:Path = "$(Join-Path $jdk 'bin');$env:Path"
                return
            }
        }
    }
    throw 'JDK 21 introuvable. Configure JAVA_HOME ou ajoute javac au PATH.'
}

function Lire-Secrets($modules) {
    $secrets = @{}
    if (Test-Path -LiteralPath $fichierSecrets) {
        $secrets = Import-Clixml -LiteralPath $fichierSecrets
    }

    $champs = [ordered]@{
        BDD_URL = 'Hote MySQL (sans protocole ni port)'
        BDD_PORT = 'Port MySQL'
    }
    foreach ($module in $modules) {
        $prefixe = "BDD_$($module.Code)"
        $champs["${prefixe}_DATABASE"] = "Base MySQL pour $($module.Nom)"
        $champs["${prefixe}_USERNAME"] = "Identifiant MySQL pour $($module.Nom)"
        $champs["${prefixe}_KEY"] = "Mot de passe MySQL pour $($module.Nom)"
    }

    $modifie = $false
    foreach ($nom in $champs.Keys) {
        if ($secrets.ContainsKey($nom) -and -not $Configurer) {
            continue
        }
        $valeurEnv = [Environment]::GetEnvironmentVariable($nom)
        if ($valeurEnv -and -not $Configurer) {
            $secrets[$nom] = ConvertTo-SecureString $valeurEnv -AsPlainText -Force
            $modifie = $true
            continue
        }

        $invite = $champs[$nom]
        if ($secrets.ContainsKey($nom)) {
            $invite += ' (Entree pour conserver)'
        }
        do {
            if ($nom.EndsWith('_KEY')) {
                $valeur = Read-Host $invite -AsSecureString
            }
            else {
                $texte = (Read-Host $invite).Trim()
                $valeur = if ($texte) { ConvertTo-SecureString $texte -AsPlainText -Force }
            }
        } while (-not $valeur.Length -and -not $secrets.ContainsKey($nom))
        if ($valeur.Length) {
            $secrets[$nom] = $valeur
            $modifie = $true
        }
    }
    if ($modifie) {
        New-Item -ItemType Directory -Force -Path $stockage | Out-Null
        $secrets | Export-Clixml -LiteralPath $fichierSecrets
    }
    return $secrets
}

function Test-ServiceDisponible($service) {
    try {
        $url = "http://127.0.0.1:$($service.Port)$($service.Route)"
        $reponse = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 2
        return $reponse.StatusCode -eq 200
    }
    catch {
        return $false
    }
}

function Demarrer-Module($service, $secrets) {
    if (Test-ServiceDisponible $service) {
        Write-Host "$($service.Nom) est deja disponible sur le port $($service.Port)."
        return
    }
    if (Get-NetTCPConnection -LocalPort $service.Port -State Listen -ErrorAction SilentlyContinue) {
        throw "Le port $($service.Port) est occupe. Le service $($service.Nom) ne repond pas."
    }
    $repertoire = Join-Path $racine $service.Nom
    if (-not (Test-Path -LiteralPath (Join-Path $repertoire 'mvnw.cmd'))) {
        throw "Maven Wrapper introuvable dans $repertoire."
    }

    $environnementAvant = @{}
    try {
        if ($service.Code) {
            $prefixe = "BDD_$($service.Code)"
            foreach ($nom in @('BDD_URL', 'BDD_PORT', "${prefixe}_DATABASE", "${prefixe}_USERNAME", "${prefixe}_KEY")) {
                $environnementAvant[$nom] = [Environment]::GetEnvironmentVariable($nom)
                $valeur = [pscredential]::new('SOA', $secrets[$nom]).GetNetworkCredential().Password
                [Environment]::SetEnvironmentVariable($nom, $valeur)
            }
        }
        $processusLances[$service.Nom] = Start-Process -FilePath $env:ComSpec -WindowStyle Hidden -PassThru `
            -WorkingDirectory $repertoire -ArgumentList '/d /c call .\mvnw.cmd spring-boot:run' `
            -RedirectStandardOutput (Join-Path $dossierLogs "$($service.Nom).log") `
            -RedirectStandardError (Join-Path $dossierLogs "$($service.Nom)-erreurs.log")
    }
    finally {
        foreach ($nom in $environnementAvant.Keys) {
            [Environment]::SetEnvironmentVariable($nom, $environnementAvant[$nom])
        }
    }
    Write-Host "$($service.Nom) en cours de demarrage sur le port $($service.Port)."
}

function Attendre-Disponibilite($test, $description) {
    $limite = (Get-Date).AddMinutes(3)
    while ((Get-Date) -lt $limite) {
        foreach ($nom in $processusLances.Keys) {
            if ($processusLances[$nom].HasExited) {
                throw "$nom s'est arrete. Consulte $dossierLogs."
            }
        }
        if (& $test) {
            return
        }
        Start-Sleep -Seconds 1
    }
    throw "Delai de demarrage depasse pour $description. Consulte $dossierLogs."
}

function Test-ServicesEnregistres {
    try {
        $registre = Invoke-RestMethod -Uri 'http://127.0.0.1:8761/eureka/apps' -TimeoutSec 2 `
            -Headers @{ Accept = 'application/json' }
        $disponibles = @($registre.applications.application | Where-Object { $_.instance.status -contains 'UP' })
        return ('CLIENT' -in $disponibles.name -and 'ARTICLE' -in $disponibles.name -and 'ORDER' -in $disponibles.name)
    }
    catch {
        return $false
    }
}

try {
    $metier = @($services | Where-Object { $_.Code })
    if ($Configurer) {
        $null = Lire-Secrets $metier
        Write-Host 'Configuration locale enregistree.'
        exit 0
    }

    Utiliser-Java
    $aDemarrer = @($metier | Where-Object { -not (Test-ServiceDisponible $_) })
    $secrets = if ($aDemarrer.Count) { Lire-Secrets $aDemarrer }
    New-Item -ItemType Directory -Force -Path $dossierLogs | Out-Null
    Write-Host "Journaux dans $dossierLogs"

    $discovery = $services[0]
    Demarrer-Module $discovery $null
    Attendre-Disponibilite { Test-ServiceDisponible $discovery } 'Eureka'
    foreach ($service in $aDemarrer) {
        Demarrer-Module $service $secrets
    }
    foreach ($service in $metier) {
        Attendre-Disponibilite { Test-ServiceDisponible $service } $service.Nom
    }
    Attendre-Disponibilite { Test-ServicesEnregistres } "l'enregistrement dans Eureka"

    Start-Process -FilePath (Join-Path $PSScriptRoot 'Lancer SOA.cmd') -WindowStyle Hidden
    [void](Read-Host 'Interface ouverte. Appuie sur Entree pour arreter les services lances ici')
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
finally {
    foreach ($service in @($services[3], $services[2], $services[1], $services[0])) {
        $processus = $processusLances[$service.Nom]
        if ($processus -and -not $processus.HasExited) {
            & taskkill.exe /PID $processus.Id /T /F 2>$null | Out-Null
        }
    }
}
