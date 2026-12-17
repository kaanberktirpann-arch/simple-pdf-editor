# PDF Düzenleyici - kaldırma / uninstall
# Yazılar Windows'un diline göre Türkçe ya da İngilizce.
# Geliştiren: Kaan Tırpan
param(
    [string]$Hedef = "$env:LOCALAPPDATA\Programs\PDF Duzenleyici",
    [string]$Masaustu = [Environment]::GetFolderPath('Desktop'),
    [string]$SendTo = "$env:APPDATA\Microsoft\Windows\SendTo",
    [string]$Ayarlar = "$env:LOCALAPPDATA\PDF Duzenleyici",
    [switch]$Sormadan,          # testler için: soru sormaz
    [switch]$AyarlariSil        # -Sormadan ile: kayıtlı imza ve ayarlar da silinsin
)
$Turkce = (Get-UICulture).Name -like 'tr*'
function M([string]$tr, [string]$en) { if ($Turkce) { $tr } else { $en } }

# Yalnızca bu klasörden çalışan program (başka yerden açılmış kopyalara dokunulmaz)
function Acik-Program {
    Get-Process PDFDuzenleyici -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path -like "$Hedef\*" }
}

Write-Host ""
Write-Host (M "  PDF DÜZENLEYİCİ - KALDIRMA" "  PDF EDITOR - UNINSTALL") -ForegroundColor Cyan
Write-Host ""

# Program açıksa kaydedilmemiş işi kaybetmemek için önce sor
while (Acik-Program) {
    if ($Sormadan) { Acik-Program | Stop-Process -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500; break }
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

# Kayıtlı imza ve ayarlar: sorulmadan silinmez (yeniden kurulunca lazım olabilir)
$ayarSil = $false
if (Test-Path $Ayarlar) {
    if ($Sormadan) {
        $ayarSil = [bool]$AyarlariSil
    } else {
        Write-Host (M "  Kayıtlı imzanız ve program ayarlarınız da silinsin mi?  (E = evet, Enter = hayır, kalsın)" `
                      "  Also delete your saved signature and program settings?  (Y = yes, Enter = no, keep them)")
        $c = Read-Host " "
        $ayarSil = $c -match '^\s*[eEyY]'
    }
}

foreach ($lnk in @((Join-Path $Masaustu 'PDF Düzenleyici.lnk'), (Join-Path $SendTo 'PDF Düzenleyici.lnk'))) {
    if (Test-Path $lnk) {
        # sadece bu programın kısayolunu sil
        $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
        if ($s.TargetPath -like "*PDFDuzenleyici.exe") { Remove-Item $lnk -Force }
    }
}
if (Test-Path $Hedef) { Remove-Item $Hedef -Recurse -Force -ErrorAction SilentlyContinue }
if ($ayarSil -and (Test-Path $Ayarlar)) { Remove-Item $Ayarlar -Recurse -Force -ErrorAction SilentlyContinue }

Write-Host ""
if (Test-Path $Hedef) {
    Write-Host (M "  Bazı dosyalar silinemedi. Bilgisayarı yeniden başlatıp tekrar dene." `
                  "  Some files could not be deleted. Restart the computer and try again.") -ForegroundColor Yellow
} else {
    Write-Host (M "  PDF Düzenleyici kaldırıldı." "  PDF Editor has been uninstalled.") -ForegroundColor Green
    Write-Host (M "  (Düzenleyip kaydettiğin PDF'ler yerinde duruyor.)" "  (The PDFs you edited and saved are still where you saved them.)")
    if ((Test-Path $Ayarlar) -and -not $ayarSil) {
        Write-Host (M "  Kayıtlı imzan ve ayarların duruyor; yeniden kurarsan kaldığı yerden devam eder." `
                      "  Your saved signature and settings were kept; they will be used again if you reinstall.")
    }
}
