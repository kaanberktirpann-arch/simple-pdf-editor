# PDF Düzenleyici - kurulum / setup
# Kur.bat tarafından çalıştırılır. Program kullanıcının kendi klasörüne kopyalanır,
# yönetici (admin) yetkisi gerekmez. Yazılar Windows'un diline göre Türkçe ya da İngilizce.
# Geliştiren: Kaan Tırpan
param(
    [string]$Hedef = "$env:LOCALAPPDATA\Programs\PDF Duzenleyici",
    [string]$Masaustu = [Environment]::GetFolderPath('Desktop'),
    [string]$SendTo = "$env:APPDATA\Microsoft\Windows\SendTo",
    [string]$Kayit = 'Software\Classes',   # HKCU altında; testler başka yer verir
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

    # "Birlikte aç" listesi: sadece listeye eklenir, varsayılan PDF programı DEĞİŞMEZ.
    # Eklenemezse kurulum yine tamamdır. (kaldir.ps1 bu kayıtları siler)
    try {
        $kok = [Microsoft.Win32.Registry]::CurrentUser
        foreach ($ad in 'Applications\PDFDuzenleyici.exe', 'PDFDuzenleyici.pdf') {
            $k = $kok.CreateSubKey("$Kayit\$ad\shell\open\command")
            $k.SetValue('', "`"$Exe`" `"%1`""); $k.Close()
            $k = $kok.CreateSubKey("$Kayit\$ad\shell\open")
            $k.SetValue('FriendlyAppName', 'PDF Düzenleyici'); $k.Close()
            $k = $kok.CreateSubKey("$Kayit\$ad\DefaultIcon")
            $k.SetValue('', "$Exe,0"); $k.Close()
        }
        $k = $kok.CreateSubKey("$Kayit\Applications\PDFDuzenleyici.exe")
        $k.SetValue('FriendlyAppName', 'PDF Düzenleyici'); $k.Close()
        $k = $kok.CreateSubKey("$Kayit\Applications\PDFDuzenleyici.exe\SupportedTypes")
        $k.SetValue('.pdf', ''); $k.Close()
        $k = $kok.CreateSubKey("$Kayit\PDFDuzenleyici.pdf")
        $k.SetValue('', 'PDF'); $k.Close()
        $k = $kok.CreateSubKey("$Kayit\.pdf\OpenWithProgids")
        $k.SetValue('PDFDuzenleyici.pdf', ''); $k.Close()
        # Windows'a haber ver (yoksa liste oturum açılana kadar yenilenmeyebilir)
        Add-Type -Namespace PDFDuz -Name Kabuk -MemberDefinition '[DllImport("shell32.dll")] public static extern void SHChangeNotify(int e, uint f, System.IntPtr a, System.IntPtr b);'
        [PDFDuz.Kabuk]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
    } catch {
        Write-Host (M "  ('Birlikte aç' listesine eklenemedi; program yine de çalışır.)" `
                      "  (Could not be added to the 'Open with' list; the program still works.)") -ForegroundColor Yellow
    }

    Write-Host ""
    Write-Host (M "  KURULUM TAMAM." "  SETUP COMPLETE.") -ForegroundColor Green
    Write-Host ""
    Write-Host (M "  Nasıl kullanılır:" "  How to use it:")
    Write-Host (M "   - Masaüstündeki 'PDF Düzenleyici' simgesine çift tıkla, PDF'i pencereye sürükle, ya da" `
                  "   - Double-click the 'PDF Düzenleyici' icon on the desktop and drag a PDF into the window, or")
    Write-Host (M "   - PDF'i 'PDF Düzenleyici' simgesinin üstüne sürükle, ya da" `
                  "   - Drag a PDF onto the 'PDF Düzenleyici' icon, or")
    Write-Host (M "   - PDF'e sağ tık > Birlikte aç > PDF Düzenleyici" `
                  "   - Right-click a PDF > Open with > PDF Düzenleyici")
    Write-Host (M "     (varsayılan PDF programınız değişmez)" `
                  "     (your default PDF program does not change)")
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
