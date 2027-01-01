# Reconstruit Cartouche sans internet, avec ce que contient ce dossier. Suivre LISEZ-MOI.txt.
param([string]$Travail = "C:\cartouche", [string]$Sources = "")
$ErrorActionPreference = 'Stop'
$ici = $PSScriptRoot; $outils = Join-Path $ici 'outils'
function Etape($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Juste($t) { if ($LASTEXITCODE -ne 0) { throw $t } }
if (-not $Sources) { $Sources = (Get-ChildItem $ici -Filter 'Sources du logiciel *.zip' | Sort-Object Name | Select-Object -Last 1).FullName }
$version = [regex]::Match($Sources, '(\d+\.\d+\.\d+)').Value
Etape "Sources : $Sources"
$app = Join-Path $Travail "logiciel-$version"
if (Test-Path $app) { throw "$app existe deja : renommez-le ou supprimez-le, puis relancez." }
New-Item -ItemType Directory -Force $app | Out-Null
Expand-Archive -LiteralPath $Sources -DestinationPath $app
Etape 'Flutter'
if (-not (Test-Path "$Travail\flutter\bin\flutter.bat")) { tar -xf (Get-ChildItem $outils -Filter 'flutter_windows_*.zip' | Select-Object -Last 1).FullName -C $Travail; Juste 'Flutter non decompresse' }
$env:PATH = "$Travail\flutter\bin;$outils;$env:PATH"
$env:PUB_CACHE = "$Travail\paquets"
git config --global --add safe.directory ("$Travail\flutter".Replace('\', '/'))
flutter --disable-analytics | Out-Null
Etape 'Paquets Dart'
# Ceux du logiciel, et ceux de l'outil Flutter, fournis avec lui
$p = @(Get-ChildItem "$outils\paquets", "$Travail\flutter\.pub-preload-cache" -Filter *.tar.gz -Force | ForEach-Object FullName)
# Par petits lots : une ligne de commande a une longueur limite
for ($i = 0; $i -lt $p.Count; $i += 30) { dart pub cache preload @($p[$i..([Math]::Min($i + 29, $p.Count - 1))]); Juste 'Paquets non ranges' }
Push-Location $app
Etape 'Projet Windows'
flutter create --offline --platforms=windows --org fr.soustitres --project-name sous_titres_interactifs .; Juste 'flutter create'
if (Test-Path branding\app_icon.ico) { Copy-Item branding\app_icon.ico windows\runner\resources\app_icon.ico -Force }
function Change($f, $paires) { $c = Get-Content $f -Raw; foreach ($x in $paires) { $c = $c -replace $x[0], $x[1] }; Set-Content $f $c -Encoding utf8 }
Change 'windows\runner\main.cpp' @(@('L"sous_titres_interactifs"', 'L"Cartouche"'), @('Win32Window::Size size\(\d+, \d+\)', 'Win32Window::Size size(1360, 860)'))
Change 'windows\CMakeLists.txt' @(, @('set\(BINARY_NAME "sous_titres_interactifs"\)', 'set(BINARY_NAME "Cartouche")'))
Change 'windows\runner\Runner.rc' @(@('"FileDescription", "sous_titres_interactifs"', '"FileDescription", "Cartouche"'), @('"OriginalFilename", "sous_titres_interactifs.exe"', '"OriginalFilename", "Cartouche.exe"'))
Etape 'Moteur video et composants, deja la'
New-Item -ItemType Directory -Force build\windows\x64 | Out-Null
Copy-Item "$outils\mpv-dev-x86_64-*.7z", "$outils\ANGLE.7z" build\windows\x64\
Set-Content nuget.config "<?xml version=`"1.0`" encoding=`"utf-8`"?><configuration><packageSources><clear /><add key=`"ici`" value=`"$outils\nuget`" /></packageSources></configuration>" -Encoding utf8
Etape 'Compilation'
flutter pub get --offline; Juste 'pub get'
flutter build windows --release --no-pub --dart-define=APP_VERSION=$version; Juste 'Compilation'
$sortie = 'build\windows\x64\runner\Release'
if (Test-Path tools\asr_helper) {
  Etape 'Programme de transcription'
  Push-Location tools\asr_helper; dart pub get --offline; Juste 'pub get'; $exe = "$app\$sortie\sous_titres_asr.exe"; dart compile exe bin\sous_titres_asr.dart -o $exe; Juste 'Transcription'; Pop-Location
  # Application fenetree : aucune console ne s'ouvre
  $b = [IO.File]::ReadAllBytes($exe); $pe = [BitConverter]::ToInt32($b, 0x3C); $b[$pe + 92] = 2; $b[$pe + 93] = 0; [IO.File]::WriteAllBytes($exe, $b)
}
if (Test-Path "$outils\libmp3lame.dll") { Copy-Item "$outils\libmp3lame.dll", "$outils\LAME-LICENCE.txt" $sortie }
if (Test-Path assets\LICENCES.txt) { Copy-Item assets\LICENCES.txt $sortie; Copy-Item assets\licences "$sortie\Licences" -Recurse }
if (Test-Path installer\setup.iss) {
  Etape 'Installateur'
  $iscc = "$Travail\inno\ISCC.exe"
  if (-not (Test-Path $iscc)) { Start-Process (Get-ChildItem $outils -Filter 'innosetup-*.exe' | Select-Object -Last 1).FullName "/VERYSILENT /CURRENTUSER /NOICONS /DIR=`"$Travail\inno`"" -Wait }
  $mo = [math]::Round((Get-ChildItem $sortie -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
  & $iscc "/DAppVersion=$version" "/DSizeLight=$mo" "/DSizeHeavy=$($mo + 43)" installer\setup.iss; Juste 'Installateur'
}
Pop-Location
Write-Host "`nFini. Programme : $app\$sortie\Cartouche.exe ; installateur : $app\installer\Output" -ForegroundColor Green
