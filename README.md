# Simple PDF Editor

A free, open-source, no-frills PDF editor for Windows.

🇹🇷 Windows için ücretsiz, açık kaynaklı, sade bir PDF düzenleyici.

![Simple PDF Editor](docs/screenshots/01-main-window.png)

It was made so that changing a line of text in a PDF, signing it, stamping it or merging pages
doesn't require an expensive program or an online service.

🇹🇷 PDF'teki bir yazıyı değiştirmek, imza atmak, kaşe basmak ya da sayfaları birleştirmek için
pahalı bir programa veya internet sitesine gerek kalmasın diye yapıldı.

- **Works offline / İnternetsiz çalışır:** Your documents are never uploaded anywhere.<br>
  🇹🇷 Belgeleriniz hiçbir yere gönderilmez; her şey bilgisayarınızda yapılır.
- **The original PDF never changes / Orijinal PDF hiç değişmez:** Every save creates a new file.<br>
  🇹🇷 Her kayıt yeni bir dosya olarak yapılır.
- **Easy to install / Kurulumu kolay:** No Python, Office or administrator password needed.<br>
  🇹🇷 Python, Office ya da yönetici şifresi gerekmez.
- **English and Turkish / İngilizce ve Türkçe:** Language button at the top right.<br>
  🇹🇷 Dil düğmesi sağ üstte.

## Contents / İçindekiler

- [Features / Özellikler](#features--özellikler)
- [Download and install / Kurulum](#download-and-install--kurulum)
- [Usage / Kullanım](#usage--kullanım)
- [Saving / Kaydetme](#saving--kaydetme)
- [Privacy / Gizlilik](#privacy--gizlilik)
- [Known limitations / Bilinen sınırlar](#known-limitations--bilinen-sınırlar)
- [Running from source / Kaynak koddan çalıştırma](#running-from-source--kaynak-koddan-çalıştırma)
- [Bug reports and suggestions / Hata bildirme ve öneriler](#bug-reports-and-suggestions--hata-bildirme-ve-öneriler)
- [License / Lisans](#license--lisans)

> The documents in the screenshots are made-up examples.<br>
> 🇹🇷 Ekran görüntülerindeki belgeler örnek amaçlı uydurulmuştur.

## Features / Özellikler

### Text / Yazı

- **Edit text / Yazıyı değiştirme:** Click on a line and type the new text. The old text is
  covered and the new text is written in the same place; numbers such as prices stay right-aligned.<br>
  🇹🇷 Yazıya tıklayın, yenisini yazın. Eskisinin üstü kapatılır, yenisi aynı yere yazılır;
  fiyat gibi rakamlar sağa yaslanır.
- **Add text / Yazı ekleme:** Click anywhere and type; multiple lines, font size, color and bold.<br>
  🇹🇷 Sayfada bir yere tıklayıp yazın; birden çok satır, yazı boyutu, renk ve kalınlık seçilebilir.
- **Move text / Yazı taşıma:** Drag a piece of text or an image (logo, signature) to a new place.<br>
  🇹🇷 PDF'teki bir yazıyı ya da resmi (logo, imza) tutup başka bir yere sürükleyin.
- **Find / Replace / Bul / Değiştir:** Search, see the results in a list, replace if you want.
  Scanned pages are searched too (Windows' built-in text recognition).<br>
  🇹🇷 Arayın, bulunanları listede görün, isterseniz değiştirin. Taranmış sayfalarda da arar
  (Windows'un yerleşik yazı tanıması ile).

**Edit text:** the quantity and amount in a quotation were changed.<br>
🇹🇷 **Yazıyı değiştirme:** teklifteki miktar ve tutar değiştirildi.

![Edit text / Yazıyı değiştirme](docs/screenshots/02-edit-text.png)

**Find / Replace:** results are outlined on the page and listed.<br>
🇹🇷 **Bul / Değiştir:** bulunanlar sayfada çerçeveyle gösterilir ve listelenir.

![Find / Replace / Bul / Değiştir](docs/screenshots/08-search.png)

### Signatures and stamps / İmza ve kaşe

- **Draw a signature / İmza çizme:** Sign with your mouse in black or navy; it is placed with a
  transparent background. Your last signature is remembered as "My saved signature".<br>
  🇹🇷 Fareyle siyah ya da lacivert imza atın; saydam zeminli olarak sayfaya gelir.
  Son çizdiğiniz imza "Kayıtlı imzam" olarak hatırlanır.
- **Stamp / signature image / Kaşe / imza resmi:** Place your PNG or JPG stamp; crop its edges or
  make its white background transparent.<br>
  🇹🇷 PNG veya JPG kaşe resminizi basın; kenarlarını kırpabilir, beyaz zeminini saydam yapabilirsiniz.
- Added text, signatures and stamps stay editable until you save: move, resize, rotate, edit or
  delete them.<br>
  🇹🇷 Eklenen yazı, imza ve kaşeler kaydedene kadar serbesttir: taşıyın, büyütüp küçültün,
  çevirin, düzeltin ya da silin.

![Draw signature / İmza çizme](docs/screenshots/03-draw-signature.png)

**Signed and stamped page:** two signatures, a stamp and added dates.<br>
🇹🇷 **İmzalanmış ve kaşelenmiş sayfa:** iki imza, bir kaşe ve eklenen tarihler.

![Signature and stamp / İmza ve kaşe](docs/screenshots/04-signed-and-stamped.png)

### Markup / İşaretleme

- **Pen, highlighter and eraser.** 🇹🇷 Kalem, fosforlu kalem ve silgi.
- **Check mark, cross, date, rectangle, circle and arrow.**<br>
  🇹🇷 Tik, çarpı, tarih, dikdörtgen, daire ve ok.
- **Sticky notes** (shown on hover, not printed).<br>
  🇹🇷 Yapışkan not (üstüne gelince okunur, çıktıda görünmez).
- **Erase Area / Alanı sil:** Removes the text in a region and covers it with the paper color.
  With **Black out**, the region turns black and the text and image pixels under it are
  permanently removed (also on scanned pages).<br>
  🇹🇷 Bir bölgedeki yazıyı siler ve üstünü kâğıdın rengiyle kapatır. **Siyah ile karart**
  seçilirse orası siyah olur; altındaki yazı ve resim pikselleri kalıcı olarak silinir (taranmış
  sayfada da).

![Markup / İşaretleme](docs/screenshots/05-markup.png)

### Pages / Sayfalar

- **Merge, split, delete, rotate and reorder;** add other PDFs or JPG/PNG images; insert blank pages.<br>
  🇹🇷 Birleştirme, ayırma, silme, döndürme ve sıralama; başka PDF'leri ya da JPG/PNG resimleri
  ekleme; boş sayfa ekleme.
- **Page numbers / Sayfa numarası:** format, position, starting number, skip the cover page.<br>
  🇹🇷 Biçim, yer, ilk numara, kapak sayfasını atlama.
- **Watermark / Filigran:** text, color, strength, diagonal or horizontal; all or selected pages.<br>
  🇹🇷 Yazı, renk, koyuluk, çapraz ya da yatay; tüm ya da seçili sayfalar.
- **Fill in PDF forms.** 🇹🇷 PDF formlarını doldurma.

**Pages:** a second PDF was added, one page rotated, two pages selected.<br>
🇹🇷 **Sayfa işleri:** ikinci bir PDF eklendi, bir sayfa döndürüldü, iki sayfa seçili.

![Pages / Sayfalar](docs/screenshots/06-pages.png)

![Page numbers / Sayfa numarası](docs/screenshots/07-page-numbers.png)

### Other / Diğer

- **Print** (no Acrobat or other PDF program needed).<br>
  🇹🇷 Yazdırma (bilgisayarda Acrobat gibi bir program olması gerekmez).
- **Save pages as JPG images.** 🇹🇷 Sayfaları JPG resmi olarak kaydetme.
- **Open password-protected PDFs, and save with a password** (AES-256).<br>
  🇹🇷 Şifreli PDF'leri açma ve şifreyle kaydetme (AES-256).
- **Save searchable:** adds the recognised text of scanned pages as an invisible layer, so the
  copy can be searched and copied from in any program (uses Windows text recognition, offline).
  Turkish letters (ş, ğ, ı) are read correctly only if Windows has Turkish text recognition.<br>
  🇹🇷 **Aranabilir kaydet:** taranmış sayfaların tanınan yazısını görünmez olarak ekler; kopya
  her programda aranır, yazısı kopyalanır (Windows yazı tanıma, internetsiz). ş, ğ, ı gibi
  harfler ancak Windows'ta Türkçe yazı tanıma kuruluysa doğru okunur.
- **Save smaller:** recompresses images (light or strong) for e-mail and archiving.<br>
  🇹🇷 **Küçülterek kaydet:** resimleri yeniden sıkıştırır (hafif ya da güçlü); e-posta ve arşiv için.
- **Document properties:** see and clear the hidden author, title and program names.<br>
  🇹🇷 **Belge bilgileri:** gizli yazar, başlık ve program adlarını görme ve temizleme.
- **Undo / Redo** (Ctrl+Z / Ctrl+Y) for every step. 🇹🇷 Geri al / İleri al her adımda çalışır.
- **Recent files** (last 8), drag-and-drop to open.<br>
  🇹🇷 Son açılan 8 dosya, sürükle-bırak ile dosya açma.
- **Language / Dil:** Türkçe / English, switches without restarting.<br>
  🇹🇷 Program kapanmadan değişir.

![Language / Dil](docs/screenshots/09-language.png)

## Download and install / Kurulum

1. Download the latest **zip** from the
   [Releases](https://github.com/kaanberktirpann-arch/simple-pdf-editor/releases) page.<br>
   🇹🇷 [Releases](https://github.com/kaanberktirpann-arch/simple-pdf-editor/releases) sayfasından
   en son sürümün **zip** dosyasını indirin.
2. Right-click the zip and choose **"Extract All"** (running it from inside the zip will not work).<br>
   🇹🇷 Zip'e sağ tıklayıp **"Tümünü ayıkla"** deyin (zip'in içinden çalıştırırsanız kurulum olmaz).
3. Double-click **`Kur.bat`** in the extracted folder.<br>
   🇹🇷 Ayıklanan klasördeki **`Kur.bat`** dosyasına çift tıklayın.
4. When it says "KURULUM TAMAM" (installation complete), press any key. A shortcut appears on
   your desktop.<br>
   🇹🇷 "KURULUM TAMAM" yazınca bir tuşa basın. Masaüstünde program simgesi çıkar.

**If Windows says "Windows protected your PC":** this appears because the program does not have a
paid code-signing certificate. Click **"More info" → "Run anyway"**. The complete source code is on
this page for anyone to review.

🇹🇷 **Windows "Bilgisayarınız korundu" derse:** bu uyarı, programın ücretli bir dijital imza
sertifikası olmadığı için çıkar. **"Ek bilgi" → "Yine de çalıştır"** deyin. Programın kaynak
kodunun tamamı bu sayfadadır, isteyen inceleyebilir.

- **Requirements / Gerekenler:** Windows 10 or 11. No Python, Office or administrator password.<br>
  🇹🇷 Windows 10 veya 11. Python, Office ya da yönetici şifresi gerekmez.
- **Install folder / Kurulum klasörü:** `%LOCALAPPDATA%\Programs\PDF Duzenleyici`
- **Update / Güncelleme:** Run `Kur.bat` from the new version; it replaces the old one. If the program is open, it asks you to save and close it first.<br>
  🇹🇷 Yeni sürümün `Kur.bat` dosyasını çalıştırmanız yeterli; eskisinin üstüne yazar. Program açıksa önce kaydedip kapatmanızı ister.
- **Uninstall / Kaldırma:** Double-click `Kaldır.bat` in the folder. It asks whether to also delete your saved signature and settings.<br>
  🇹🇷 Klasördeki `Kaldır.bat` dosyasına çift tıklayın. Kayıtlı imza ve ayarların da silinip silinmeyeceğini sorar.

## Usage / Kullanım

Open a PDF in one of these ways:
- Start the program and drag the PDF into the window, or click **"Open PDF"**.
- Drag the PDF onto the program's desktop shortcut.
- Right-click the PDF → **Open with** → the program (your default PDF program does not change).
- Or right-click → **Send to** → the program (on Windows 11, first "Show more options").

🇹🇷 PDF'i şu yollardan biriyle açın:
- Programı açıp PDF'i pencereye sürükleyin ya da **"PDF Aç"** düğmesine basın.
- PDF'i masaüstündeki program simgesinin üstüne sürükleyin.
- PDF'e sağ tıklayın → **Birlikte aç** → program (varsayılan PDF programınız değişmez).
- Ya da sağ tık → **Gönder** → program (Windows 11'de önce "Daha fazla seçenek göster").

Pick a tool from the toolbar, then click or drag on the page. The blue bar always tells you what
the selected tool does. Page tools are in the list on the left; zoom is at the bottom right.
Right-clicking the page gives shortcuts too (add note, check mark, cross, today's date).
When the window is narrow, the buttons show only icons; hover to see their names.

🇹🇷 Üstteki araç çubuğundan aracı seçip sayfada tıklayın ya da sürükleyin. Mavi şeritte seçili
aracın ne yaptığı her zaman yazar. Sayfa işleri soldaki listede, yakınlaştırma sağ alttadır.
Sayfaya sağ tıklayınca da kısa yollar çıkar (not ekle, tik, çarpı, bugünün tarihi).
Pencere daralınca düğmelerde yalnızca simge kalır; üstüne gelince adı görünür.

## Saving / Kaydetme

- **Save** always asks where and under which name to save.<br>
  🇹🇷 **Kaydet**'e basınca her zaman nereye ve hangi adla kaydedileceği sorulur.
- **The original PDF never changes;** the program does not let you save over it.<br>
  🇹🇷 **Orijinal PDF hiçbir zaman değişmez;** program orijinalin üstüne kaydetmeye izin vermez.
- **Password-protected PDFs** ask for the password when opened; a copy saved with **Save** has
  no password. For a protected copy use **More Tools → Save with password**.<br>
  🇹🇷 **Şifreli PDF** açarken şifre sorulur; **Kaydet** ile kaydedilen kopya şifresiz olur.
  Şifreli kopya için **Özel Araçlar → Şifreyle kaydet**.
- **Save as JPG:** choose JPG as the file type in the save window; each page becomes an image.<br>
  🇹🇷 **JPG olarak kaydetme:** kaydetme penceresinde "Kayıt türü"nü JPG yapın; her sayfa ayrı resim olur.

## Privacy / Gizlilik

- The program **sends nothing to the internet**, needs no account and shows no ads.<br>
  🇹🇷 Program **internete hiçbir şey göndermez**, hesap ya da üyelik istemez, reklam içermez.
- Settings and your saved signature stay only on your computer (`%LOCALAPPDATA%\PDF Duzenleyici`).<br>
  🇹🇷 Ayarlar ve kayıtlı imzanız yalnızca kendi bilgisayarınızda durur.
- If an error happens, its cause is written to `hata.log` in the same folder. The log does not
  contain the PDF's content; only the file name, size, page count and the cause of the error.
  It is never sent anywhere automatically.<br>
  🇹🇷 Bir hata olursa nedeni aynı klasördeki `hata.log` dosyasına yazılır. Bu kayıtta PDF'in
  içeriği yoktur; yalnızca dosya adı, boyutu, sayfa sayısı ve hatanın nedeni vardır. Kayıt hiçbir
  yere kendiliğinden gitmez.

## Known limitations / Bilinen sınırlar

- **Edit text:** the font of the new text is similar to the original but may not be identical.
  Check the result on official documents.<br>
  🇹🇷 **Yazıyı değiştirme:** yeni yazının yazı tipi orijinale benzer ama birebir aynı olmayabilir.
  Resmî belgelerde son hâline bir göz atın.
- **Erase Area:** with **Cover with white**, images (scanned pages, logos) are only covered; the
  image itself stays in the PDF. To permanently remove confidential information, use
  **Black out**: the text, the image pixels and drawings fully inside the box are removed from
  the file. Letters only partly inside the box stay; draw the box a little larger.<br>
  🇹🇷 **Alanı sil:** **Beyaz ile kapat**'ta resimlerin (taranmış sayfa, logo) yalnızca üstü
  örtülür; resmin kendisi PDF'in içinde kalır. Gizli bilgiyi kalıcı olarak yok etmek için
  **Siyah ile karart**'ı kullanın: kutudaki yazı, resim pikselleri ve tamamen kutunun içindeki
  çizimler dosyadan silinir. Kutuya yarısından azı giren harfler kalır; kutuyu biraz geniş çizin.
- **Scanned PDFs:** the text is an image, so "Edit Text" cannot find it; start on an empty spot and
  draw a box to write new text over that area. Scanned pages can be searched, but the results
  cannot be replaced.<br>
  🇹🇷 **Taranmış PDF:** yazılar resim olduğu için "Yazıyı değiştir" yazıyı bulamaz; boş bir yerden
  başlayıp kutu çizerek o bölgeye yeni yazı yazılır. Taranmış sayfada arama yapılır ama bulunanlar
  değiştirilemez.
- **Windows only** (Windows 10 / 11). 🇹🇷 **Yalnız Windows'ta** çalışır.

## Running from source / Kaynak koddan çalıştırma

For developers. 🇹🇷 Geliştiriciler için.

```
git clone https://github.com/kaanberktirpann-arch/simple-pdf-editor.git
cd simple-pdf-editor
python -m pip install -r paketleme/requirements.txt
python pdf_duzenleyici.py
```

- **Tested with Python 3.15.** 🇹🇷 Python 3.15 ile denenmiştir.
- **Main libraries / Başlıca kütüphaneler:** [PyMuPDF](https://github.com/pymupdf/PyMuPDF)
  (PDF), Tkinter (UI / pencere), Pillow (images / resim), tkinterdnd2 (drag and drop /
  sürükle-bırak), winrt (Windows text recognition / yazı tanıma).
- **Tests / Testler:** `python tests/run_tests.py` runs all tests with sample PDFs (about 2 minutes,
  Windows only). Details are at the top of `tests/run_tests.py`.<br>
  🇹🇷 `python tests/run_tests.py` bütün testleri örnek PDF'lerle çalıştırır (yaklaşık 2 dakika,
  yalnız Windows). Ayrıntılar `tests/run_tests.py` dosyasının başında.
- **Exe package / Exe paketi:** built with PyInstaller, see `paketleme/NASIL.txt` (in Turkish).<br>
  🇹🇷 PyInstaller ile yapılır: `paketleme/NASIL.txt`.
- **Optional logo / İsteğe bağlı logo:** put `logo.png` (and `logo_2x.png` for high-DPI screens)
  in the program folder and it is shown at the top right; without them the program has no logo.<br>
  🇹🇷 Program klasörüne `logo.png` (büyük ekranlar için `logo_2x.png`) koyarsanız sağ üstte
  gösterilir; yoksa program logosuz açılır.
- **Translations / Çeviri:** English texts are in `dil_en.py`; improvements are welcome.<br>
  🇹🇷 İngilizce yazılar `dil_en.py` dosyasındadır.
- **Version history / Sürüm geçmişi:** [DEGISIKLIKLER.md](DEGISIKLIKLER.md) (in Turkish); short
  English release notes are on the Releases page.<br>
  🇹🇷 Kısa İngilizce sürüm notları Releases sayfasındadır.

## Bug reports and suggestions / Hata bildirme ve öneriler

If you find a bug or have a suggestion, please open an
[issue](https://github.com/kaanberktirpann-arch/simple-pdf-editor/issues). If possible, attach a
screenshot and the `hata.log` file (click "Error log" at the bottom of the window to open it).

🇹🇷 Bir hata bulursanız ya da bir öneriniz varsa
[Issues](https://github.com/kaanberktirpann-arch/simple-pdf-editor/issues) sayfasından yazın.
Mümkünse ekran görüntüsü ve `hata.log` dosyasını ekleyin (pencerenin altındaki "Hata kaydı"
yazısına tıklayınca açılır).

Want to change the code? See [CONTRIBUTING.md](CONTRIBUTING.md).<br>
🇹🇷 Kodu değiştirmek isterseniz: [CONTRIBUTING.md](CONTRIBUTING.md).

## License / Lisans

[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE).
You may use, modify and share the program for free; if you share a modified version, you must also
publish its source code under the same license. The program uses the AGPL-licensed PyMuPDF
library, which is why it carries this license.

🇹🇷 Programı ücretsiz kullanabilir, değiştirebilir ve paylaşabilirsiniz; değiştirilmiş sürümü
paylaşırsanız kaynak kodunu da aynı lisansla açmanız gerekir. Program, AGPL lisanslı PyMuPDF
kütüphanesini kullandığı için bu lisansı taşır.

Developed by / Geliştiren: **Kaan Tırpan**
