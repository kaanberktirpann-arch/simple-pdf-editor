# PDF Düzenleyici - kaldırma
# Geliştiren: Kaan Tırpan
param(
    [string]$Hedef = "$env:LOCALAPPDATA\Programs\PDF Duzenleyici",
    [string]$Masaustu = [Environment]::GetFolderPath('Desktop'),
    [string]$SendTo = "$env:APPDATA\Microsoft\Windows\SendTo",
    [string]$Ayarlar = "$env:LOCALAPPDATA\PDF Duzenleyici"
)
Write-Host ""
Write-Host "  PDF DÜZENLEYİCİ - KALDIRMA" -ForegroundColor Cyan
Write-Host ""
Get-Process PDFDuzenleyici -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
foreach ($lnk in @((Join-Path $Masaustu 'PDF Düzenleyici.lnk'), (Join-Path $SendTo 'PDF Düzenleyici.lnk'))) {
    if (Test-Path $lnk) {
        # sadece bu programın kısayolunu sil
        $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
        if ($s.TargetPath -like "*PDFDuzenleyici.exe") { Remove-Item $lnk -Force }
    }
}
if (Test-Path $Hedef) { Remove-Item $Hedef -Recurse -Force -ErrorAction SilentlyContinue }
if (Test-Path $Ayarlar) { Remove-Item $Ayarlar -Recurse -Force -ErrorAction SilentlyContinue }
if (Test-Path $Hedef) {
    Write-Host "  Bazı dosyalar silinemedi. Bilgisayarı yeniden başlatıp tekrar dene." -ForegroundColor Yellow
} else {
    Write-Host "  PDF Düzenleyici kaldırıldı." -ForegroundColor Green
    Write-Host "  (Düzenleyip kaydettiğin PDF'ler yerinde duruyor.)"
}
