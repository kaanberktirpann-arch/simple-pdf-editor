# PDF Düzenleyici - kurulum
# Kur.bat tarafından çalıştırılır. Program kullanıcının kendi klasörüne kopyalanır,
# yönetici (admin) yetkisi gerekmez.
# Geliştiren: Kaan Tırpan
param(
    [string]$Hedef = "$env:LOCALAPPDATA\Programs\PDF Duzenleyici",
    [string]$Masaustu = [Environment]::GetFolderPath('Desktop'),
    [string]$SendTo = "$env:APPDATA\Microsoft\Windows\SendTo"
)
$ErrorActionPreference = 'Stop'
$Kaynak = $PSScriptRoot
$Exe = Join-Path $Hedef 'PDFDuzenleyici.exe'

Write-Host ""
Write-Host "  PDF DÜZENLEYİCİ - KURULUM" -ForegroundColor Cyan
Write-Host "  Geliştiren: Kaan Tırpan"
Write-Host ""

try {
    # Açık bir eski sürüm varsa kapat (güncelleme için)
    Get-Process PDFDuzenleyici -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500

    Write-Host "  Program kopyalanıyor..."
    New-Item -ItemType Directory -Force $Hedef | Out-Null
    $null = robocopy $Kaynak $Hedef /MIR /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "Dosyalar kopyalanamadı (robocopy kodu $LASTEXITCODE)." }
    if (-not (Test-Path $Exe)) { throw "PDFDuzenleyici.exe bulunamadı. Klasör eksik kopyalanmış olabilir." }

    Write-Host "  Kısayollar oluşturuluyor..."
    $ws = New-Object -ComObject WScript.Shell
    foreach ($lnk in @((Join-Path $Masaustu 'PDF Düzenleyici.lnk'), (Join-Path $SendTo 'PDF Düzenleyici.lnk'))) {
        New-Item -ItemType Directory -Force (Split-Path $lnk) | Out-Null
        $s = $ws.CreateShortcut($lnk)
        $s.TargetPath = $Exe
        $s.WorkingDirectory = $Hedef
        $s.IconLocation = "$Exe,0"
        $s.Description = 'PDF düzenleme - Geliştiren: Kaan Tırpan'
        $s.Save()
    }

    Write-Host ""
    Write-Host "  KURULUM TAMAM." -ForegroundColor Green
    Write-Host ""
    Write-Host "  Nasıl kullanılır:"
    Write-Host "   - Masaüstündeki 'PDF Düzenleyici' simgesine çift tıkla, PDF'i pencereye sürükle, ya da"
    Write-Host "   - PDF'i 'PDF Düzenleyici' simgesinin üstüne sürükle, ya da"
    Write-Host "   - PDF'e sağ tık > Gönder > PDF Düzenleyici"
    Write-Host "     (Windows 11'de önce 'Daha fazla seçenek göster')"
    exit 0
}
catch {
    Write-Host ""
    Write-Host "  KURULUM YAPILAMADI: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "  Bu ekranın fotoğrafını çekip bildirin: github.com/kaanberktirpann-arch/simple-pdf-editor/issues"
    exit 1
}
