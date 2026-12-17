# PDF Düzenleyici - kurulum / setup
# Kur.bat tarafından çalıştırılır. Program kullanıcının kendi klasörüne kopyalanır,
# yönetici (admin) yetkisi gerekmez. Yazılar Windows'un diline göre Türkçe ya da İngilizce.
# Geliştiren: Kaan Tırpan
param(
    [string]$Hedef = "$env:LOCALAPPDATA\Programs\PDF Duzenleyici",
    [string]$Masaustu = [Environment]::GetFolderPath('Desktop'),
    [string]$SendTo = "$env:APPDATA\Microsoft\Windows\SendTo",
    [switch]$Sormadan          # testler için: soru sormaz, açık programı kapatır
)
$ErrorActionPreference = 'Stop'
$Kaynak = $PSScriptRoot
$Exe = Join-Path $Hedef 'PDFDuzenleyici.exe'
$Turkce = (Get-UICulture).Name -like 'tr*'
function M([string]$tr, [string]$en) { if ($Turkce) { $tr } else { $en } }

# Yalnızca bu klasörden çalışan program (başka yerden açılmış kopyalara dokunulmaz)
function Acik-Program {
    Get-Process PDFDuzenleyici -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path -like "$Hedef\*" }
}

Write-Host ""
Write-Host (M "  PDF DÜZENLEYİCİ - KURULUM" "  PDF EDITOR - SETUP") -ForegroundColor Cyan
Write-Host (M "  Geliştiren: Kaan Tırpan" "  Developed by Kaan Tırpan")
Write-Host ""

try {
    # Güncelleme: program açıksa kaydedilmemiş işi kaybetmemek için önce sor
    while (Acik-Program) {
        if ($Sormadan) { Acik-Program | Stop-Process -Force; Start-Sleep -Milliseconds 500; break }
        Write-Host (M "  Program şu an açık. Kaydetmediğiniz bir değişiklik varsa kaydedip programı kapatın," `
                      "  The program is open. If you have unsaved changes, save them and close the program,") -ForegroundColor Yellow
        Write-Host (M "  sonra Enter'a basın.  (Kaydetmeden kapatmak için K yazıp Enter'a basın.)" `
                      "  then press Enter.  (To close it without saving, type C and press Enter.)") -ForegroundColor Yellow
        $c = Read-Host " "
        if ($c -match '^\s*[kKcC]\s*$') {
            Acik-Program | Stop-Process -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 500
        }
    }

    Write-Host (M "  Program kopyalanıyor..." "  Copying the program...")
    New-Item -ItemType Directory -Force $Hedef | Out-Null
    $null = robocopy $Kaynak $Hedef /MIR /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw (M "Dosyalar kopyalanamadı (robocopy kodu $LASTEXITCODE)." "Files could not be copied (robocopy code $LASTEXITCODE).") }
    if (-not (Test-Path $Exe)) { throw (M "PDFDuzenleyici.exe bulunamadı. Klasör eksik kopyalanmış olabilir." "PDFDuzenleyici.exe not found. The folder may be incomplete.") }

    Write-Host (M "  Kısayollar oluşturuluyor..." "  Creating shortcuts...")
    $ws = New-Object -ComObject WScript.Shell
    foreach ($lnk in @((Join-Path $Masaustu 'PDF Düzenleyici.lnk'), (Join-Path $SendTo 'PDF Düzenleyici.lnk'))) {
        New-Item -ItemType Directory -Force (Split-Path $lnk) | Out-Null
        $s = $ws.CreateShortcut($lnk)
        $s.TargetPath = $Exe
        $s.WorkingDirectory = $Hedef
        $s.IconLocation = "$Exe,0"
        $s.Description = 'PDF düzenleme / PDF editor - Kaan Tırpan'
        $s.Save()
    }

    Write-Host ""
    Write-Host (M "  KURULUM TAMAM." "  SETUP COMPLETE.") -ForegroundColor Green
    Write-Host ""
    Write-Host (M "  Nasıl kullanılır:" "  How to use it:")
    Write-Host (M "   - Masaüstündeki 'PDF Düzenleyici' simgesine çift tıkla, PDF'i pencereye sürükle, ya da" `
                  "   - Double-click the 'PDF Düzenleyici' icon on the desktop and drag a PDF into the window, or")
    Write-Host (M "   - PDF'i 'PDF Düzenleyici' simgesinin üstüne sürükle, ya da" `
                  "   - Drag a PDF onto the 'PDF Düzenleyici' icon, or")
    Write-Host (M "   - PDF'e sağ tık > Gönder > PDF Düzenleyici" `
                  "   - Right-click a PDF > Send to > PDF Düzenleyici")
    Write-Host (M "     (Windows 11'de önce 'Daha fazla seçenek göster')" `
                  "     (on Windows 11, first 'Show more options')")
    Write-Host ""
    Write-Host (M "  Programın dili sağ üstteki dil düğmesinden değiştirilir (Türkçe / English)." `
                  "  The program's language can be changed with the language button at the top right.")
    exit 0
}
catch {
    Write-Host ""
    Write-Host ((M "  KURULUM YAPILAMADI: " "  SETUP FAILED: ") + $_.Exception.Message) -ForegroundColor Red
    Write-Host (M "  Bu ekranın fotoğrafını çekip bildirin: " "  Please take a photo of this screen and report it: ") `
        -NoNewline
    Write-Host "github.com/kaanberktirpann-arch/simple-pdf-editor/issues"
    exit 1
}
