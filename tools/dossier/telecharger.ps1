# Télécharge ce qui manque dans Catalogue.csv et range chaque fichier à sa place. Relançable : rien n'est refait, rien n'est écrasé.
param([string]$Catalogue = "Catalogue.csv", [double]$Reste = 3, [double]$Max = 0)
$ErrorActionPreference = "Continue"
$base = Split-Path -Parent $PSScriptRoot
$tmp = Join-Path $PSScriptRoot "telechargements"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$rows = Import-Csv -LiteralPath (Join-Path $base $Catalogue) -Delimiter ';' -Encoding UTF8
$todo = @(foreach ($r in $rows) {
  $v = @($r.PSObject.Properties | ForEach-Object { $_.Value })
  $dest = Join-Path $base (($v[0] + '\' + $v[1] + '\' + $v[2]).Replace('/', '\'))
  $size = [long]$v[4]
  if ($Max -gt 0 -and $size -gt $Max) { continue }
  if (-not (Test-Path -LiteralPath $dest)) {
    $id = ([BitConverter]::ToString([Security.Cryptography.MD5]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($v[5])))).Replace('-', '').ToLower() + '.part'
    [pscustomobject]@{ Dest = $dest; Size = $size; Url = $v[5]; Part = $id; Name = $v[1] + '\' + $v[2] }
  }
})
if ($todo.Count -eq 0) { Write-Host "Tout est là."; exit 0 }
$need = ($todo | Measure-Object -Property Size -Sum).Sum
$drive = New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($base))
$free = $drive.AvailableFreeSpace
Write-Host ("{0} fichiers à prendre, {1:N1} Go. Place libre : {2:N1} Go." -f $todo.Count, ($need / 1e9), ($free / 1e9))
if ($free - $need -lt $Reste * 1e9) { Write-Host ("Pas assez de place : il doit rester au moins {0} Go libres après. Rien n'est téléchargé." -f $Reste); exit 2 }
Push-Location $tmp
function Ranger($x) {
  $p = Join-Path $tmp $x.Part
  if (-not (Test-Path -LiteralPath $p)) { return $false }
  $n = (Get-Item -LiteralPath $p).Length
  # Taille exacte pour nos publications, approchée pour les autres
  if ($x.Url -like '*LaSerpiente*') { if ($n -ne $x.Size) { return $false } } elseif ($n -lt $x.Size * 0.98) { return $false }
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $x.Dest) | Out-Null
  Move-Item -LiteralPath $p -Destination $x.Dest
  return $true
}
# Les petits fichiers, huit à la fois
$small = @($todo | Where-Object { $_.Size -lt 20000000 })
for ($i = 0; $i -lt $small.Count; $i += 80) {
  $lot = @($small[$i..([Math]::Min($i + 79, $small.Count - 1))])
  $cfg = ($lot | ForEach-Object { 'url = "' + $_.Url + '"' + "`n" + 'output = "' + $_.Part + '"' }) -join "`n"
  [IO.File]::WriteAllText((Join-Path $tmp "liste.txt"), $cfg, (New-Object Text.UTF8Encoding $false))
  & curl.exe -sS -L --fail --retry 5 --parallel --parallel-max 8 -K liste.txt
  foreach ($x in $lot) { [void](Ranger $x) }
  Write-Host ("Petits fichiers : {0} sur {1}" -f [Math]::Min($i + 80, $small.Count), $small.Count)
}
# Les gros, un par un, repris là où ils se sont arrêtés
$k = 0; $big = @($todo | Where-Object { $_.Size -ge 20000000 })
foreach ($x in $big) {
  $k++; Write-Host ("[{0}/{1}] {2} ({3:N0} Mo)" -f $k, $big.Count, $x.Name, ($x.Size / 1e6))
  if (-not (Ranger $x)) {
    & curl.exe -L --fail --retry 5 -C - -o $x.Part $x.Url
    if (-not (Ranger $x)) { Write-Host "  pas fini : relance ce programme" }
  }
}
Pop-Location
$left = @($todo | Where-Object { -not (Test-Path -LiteralPath $_.Dest) }).Count
if ($left -eq 0) { Write-Host "Tout est là." } else { Write-Host ("Il manque encore {0} fichier(s) : relance ce programme." -f $left); exit 1 }
