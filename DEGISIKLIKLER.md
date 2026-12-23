# PDF Düzenleyici – Değişiklik Geçmişi

Programın sürümü pencerenin altında yazar (ör. "v1.0 · Geliştiren: Kaan Tırpan").

## v4.9 – 23.12.2026
- Kurulum programı artık "Birlikte aç" listesine ekliyor: PDF'e sağ tık > Birlikte aç >
  PDF Düzenleyici. Varsayılan PDF programı değişmez. Kaldır.bat bu kaydı da siler.
- Programın kendisinde değişiklik yok. v4.8'in yedeği "Eski sürümler" klasöründe.

## v4.8 – 23.12.2026
- Yeni: Özel Araçlar → "🔎 Aranabilir kaydet (taranmış)". Taranmış sayfaların yazısı
  Windows yazı tanıma ile okunur ve kaydedilen kopyaya görünmez yazı olarak eklenir: kopya
  Acrobat, Edge gibi her programda aranır, yazısı seçilip kopyalanır. Sayfanın görünüşü ve
  açık belge değişmez. Döndürülmüş, yan ya da hafif eğik taranmış sayfalarda da çalışır.
- Taranmış sayfa yoksa ya da okunabilen yazı bulunamazsa bilgi verilir, dosya yazılmaz.
- v4.7'nin yedeği "Eski sürümler" klasöründe.
## v4.7 – 17.12.2026
- Yeni: Özel Araçlar → "🗜 Küçülterek kaydet". "Hafif" (görünüş neredeyse aynı) ya da
  "Güçlü" (daha küçük, fotoğraflar biraz bulanıklaşabilir) seçilir. Büyük resimler yeniden
  sıkıştırılır; siyah-beyaz taramalar ve saydam imza/kaşe resimleri bozulmaz. Açık belge
  değişmez. Kaydedince eski ve yeni boyut gösterilir (örnek taranmış sayfada 4,9 MB → 0,8 MB).
- Son seçilen küçültme derecesi hatırlanır.
- v4.6'nın yedeği "Eski sürümler" klasöründe.
## v4.6 – 17.12.2026
- Yeni: "⌫ Alanı Sil" açıkken ipucu şeridinde iki seçenek: "Beyaz ile kapat" (eskisi gibi)
  ve "Siyah ile karart". Karartmada kutu siyah olur; ortası kutunun içinde kalan harfler
  (görünmez OCR yazısı dahil), resimlerin kutuya düşen pikselleri ve tamamen kutunun içindeki
  çizimler PDF'ten kalıcı olarak silinir. Komşu satırlar ve kutudan taşan harfler kalır.
  Taranmış belgedeki gizli bilgi de böylece yok edilebilir.
- Program her açılışta "Beyaz ile kapat"tan başlar (yanlışlıkla karartma olmasın diye).
- README'deki "taranmış belgede kalıcı silme yok" sınırlaması güncellendi.
- v4.5'in yedeği "Eski sürümler" klasöründe.
## v4.5 – 17.12.2026
- Yeni: Özel Araçlar → "💧 Filigran ekle". Yazı, renk (gri/kırmızı/mavi), koyuluk
  (açık/orta/koyu), yön (çapraz/yatay) ve sayfalar (tümü/seçili) seçilir. Filigran her
  sayfanın ortasına, sayfayı dolduracak büyüklükte, yarı saydam yazı olarak eklenir;
  döndürülmüş ve yatay sayfalarda da ortada durur. Hepsi tek Geri Al ile kalkar.
- Filigran sayfanın ortasını kapladığı için sadece "☝ Seç / Gez" açıkken tutulur (taşınır,
  Delete ile silinir, çift tıklayıp düzeltilir); diğer araçlarda tıklama altındaki yazıya gider.
- Son seçilen filigran ayarları hatırlanır.
- v4.4'ün yedeği "Eski sürümler" klasöründe.
## v4.4 – 17.12.2026
- Yeni: Özel Araçlar → "🔒 Şifreyle kaydet". Şifre iki kez sorulur, sonra kayıt yeri
  seçilir; PDF AES-256 ile şifrelenir ve şifre yazılmadan açılamaz. Program şifreyi hiçbir
  yere kaydetmez; açık olan belge şifresiz kalır.
- Şifreli PDF açılınca çıkan uyarı, şifreli kopya için bu komutu gösteriyor.
- v4.3'ün yedeği "Eski sürümler" klasöründe.
## v4.3 – 17.12.2026
- Yeni: Özel Araçlar → "ℹ Belge bilgileri (yazar, program…)". PDF'in içinde saklanan,
  sayfada görünmeyen bilgileri gösterir: başlık, yazar, konu, anahtar sözcükler, oluşturan
  program, PDF'e çeviren, oluşturulma/değiştirilme tarihi ve XMP bölümü. "Hepsini temizle"
  ile hepsi silinir (sayfalar değişmez); kaydedince PDF'e yazılır, Geri Al ile geri alınır.
- v4.2'nin yedeği "Eski sürümler" klasöründe.
## v4.2 – 17.12.2026
- Kod temizliği: hiçbir yerden çağrılmayan 4 eski işlev silindi (yazi_yaz,
  yazi_degistir_parca, yazi_degistir_kutu, resim_ekle; eskiden sadece testler
  kullanıyordu). Programın davranışı değişmedi.
- v4.1'in yedeği "Eski sürümler" klasöründe.
## v4.1 – 17.12.2026
- Kalem, fosforlu kalem ve şekillerin PDF'e yazılan bilgisi (yazan / konu) artık seçili dilde
  ("PDF Editor", "Pen", "Highlighter", "Rectangle"…). Önceden her zaman Türkçe yazılıyordu;
  Acrobat'ın yorumlar listesinde görünür. Yapışkan notların "yazan" bilgisi de aynı.
- Arama büyük PDF'te hızlandı: aranan yazı düz metinde hiç geçmeyen sayfalar harf harf
  okunmuyor (400 sayfada ilk arama yaklaşık 10 sn'den 4 sn'ye indi). 30 sayfadan uzun
  belgede arama sürerken bekleme imleci ve "Aranıyor…" yazısı çıkar.
- Tarih (📅) İngilizcede gün/ay karışmasın diye "17 Dec 2026" biçiminde yazılır
  (Türkçede yine 17.12.2026). Ay adı Windows'un bölge ayarından bağımsız.
- Kurulum (Kur.bat) ve kaldırma (Kaldır.bat):
  - Program açıksa artık uyarmadan kapatılmıyor: "kaydedip kapatın, sonra Enter" diye sorar;
    K yazılırsa kaydetmeden kapatır.
  - Yalnızca kurulu klasördeki programa bakar; başka yerden açılmış kopyalara dokunmaz.
  - Kaldırırken kayıtlı imza ve ayarlar sorulmadan silinmiyor (Enter = kalsın, E = sil).
  - Yazılar Windows'un diline göre Türkçe ya da İngilizce.
- v4.0'ın yedeği "Eski sürümler" klasöründe.
## v4.0 – 13.12.2026
- Açık kaynak hazırlığı (1. kısım):
  - Logo isteğe bağlı: program klasöründe (exe ise exe'nin yanında) logo.png / logo_2x.png
    varsa sağ üstte gösterilir, yoksa program logosuz açılır. Yüksek çözünürlükte 2x logo
    yoksa 1x logo kullanılır. Paketleme ayarı da logoyu sadece varsa pakete koyar.
  - logo.png ve logo_2x.png .gitignore'a eklendi (açık depoya gitmez).
  - Kodun başına lisans satırı: AGPL-3.0-or-later, Copyright (C) 2026 Kaan Tırpan.
    Lisans metni (LICENSE) açık depo kurulurken eklenecek.
  - Hakkında penceresine lisans ve kaynak kodu adresi eklendi (Türkçe / İngilizce).
  - Kurulum hatasında ve OKUBENI'de "Kaan Tırpan'a gönder" yerine GitHub hata bildirme
    adresi (simple-pdf-editor/issues).
  - Sürüm geçmişindeki şirket adı ve sipariş numarası genel ifadeyle değiştirildi.
  - BENIOKU.txt açık depoya gönderilmez (.gitignore); onun yerine README olacak.
  - BENIOKU'daki depo adı düzeltildi (pdf-duzenleyici-company).
  - README.md (her bölümde önce İngilizce, hemen altında 🇹🇷 Türkçe; resimler tek) ve docs\screenshots klasöründe 9 ekran görüntüsü
    (İngilizce, logosuz, uydurma örnek belgelerle).
  - paketleme\gereksinimler.txt → requirements.txt (GitHub'daki alışılmış ad).
  - İngilizce Hakkında: "Version history: DEGISIKLIKLER.md" yerine "Release notes: GitHub Releases".
  - İngilizce dil düzeltmesi: tek sayfada "1 pages rotated" gibi yanlış çoğul çıkıyordu;
    sayı içeren İngilizce mesajlar "Rotated (pages: 1)." biçimine çevrildi.
- v3.9'un yedeği "Eski sürümler" klasöründe.

## v3.9 – 12.12.2026
- Dil seçeneği: Türkçe / English. Sağ üstteki "🌐 TR ▾ / 🌐 EN ▾" düğmesinden seçilir;
  pencere kapanmadan bütün yazılar o anda değişir, seçim hatırlanır.
- Programı ilk kez kuran (ayar dosyası olmayan) İngilizce başlar; daha önce kullananlar
  Türkçe devam eder. İngilizce adı: "PDF Editor".
- İngilizce yazılar ayrı dosyada: dil_en.py (Türkçe yazı → İngilizcesi). Hata kaydı
  (hata.log) her zaman Türkçe kalır.
- İngilizcede önerilen dosya adları da İngilizce olur: "ad (edited).pdf", "ad - page 1.jpg";
  sayfa numarası biçimi "Page 1 / 12".
- v3.8'in yedeği "Eski sürümler" klasöründe.

## v3.8 – 12.12.2026
- İmza çizme: "◉ Kaşe / İmza" düğmesi artık menü açar: ✍ İmza çiz…, 📂 Kaşe / imza
  resmi seç…, ⭐ Kayıtlı imzam, ◉ Son kaşe, 🗑 Kayıtlı imzayı sil.
- İmza çiz penceresi: beyaz alana fareyle (ya da kalemle) imza atılır; renk siyah ya da
  lacivert, 🧽 Temizle, Ctrl+Z son çizgiyi siler. İmza saydam zeminli resim olarak kaşe
  gibi sayfaya gelir (taşınır, büyütülür, çevrilir, kırpılır).
- Son çizilen imza hatırlanır (bu bilgisayarda, %LOCALAPPDATA%\PDF Duzenleyici\imza.png;
  hiçbir yere gönderilmez). Kayıtlı imza varken yeni imza çizilince "değiştirilsin mi?"
  diye sorar; Hayır → yeni imza sadece o sefer kullanılır.
- Başlığın altındaki "Yazı değiştir · yazı ekle · kaşe-imza bas · sayfaları düzenle"
  yazısı kaldırıldı.
- v3.7'nin yedeği "Eski sürümler" klasöründe.

## v3.7 – 11.12.2026
- Büyük PDF'te hız: soldaki küçük resimler sadece görünen sayfalar için çizilir,
  kaydırdıkça gerisi. 200 sayfalık 120 MB'lık bir PDF'te (ölçüm): açma 2,8 → 0,4 sn,
  Geri Al 3,9 → 1,1 sn, sayfa silme/taşıma 1,4 → 0,8 sn.
- Bellek: Geri/İleri Al kayıtları toplamda en fazla ~700 MB tutar (önceden 30 adımın
  hepsi dosyanın tam kopyasıydı: 120 MB'lık PDF'te 3,5 GB'a çıkabiliyordu). Büyük PDF'te
  Geri Al adım sayısı azalır, küçük PDF'te değişmez (30 adım).
- Arama yazıyı okurken sayfalardaki resimleri açmıyor.
- v3.6'nın yedeği "Eski sürümler" klasöründe.

## v3.6 – 11.12.2026
- PDF formu doldurma: "🧰 Özel Araçlar ▾ → 📝 Formu doldur…" ya da formdaki kutuya çift
  tıklama. Bütün alanlar tek pencerede: yazı (tek/çok satır), onay kutusu, açılır liste,
  liste, seçim düğmeleri. Kilitli (salt okunur) alanlar gri, değiştirilemez.
- Formlu PDF açılınca üstte bilgi çıkar. Doldurma tek Geri Al adımıdır; kaydedince
  değerler PDF'in kendi form alanlarına yazılır (başka programda da dolu görünür).
- Türkçe harfli değerlerin (Ş, ğ, ı…) kutudaki görünüşü program tarafından çizilir
  (PyMuPDF'in kendi çiziminde yanlış yerde/görünmez çıkıyordu).
- v3.5'in yedeği "Eski sürümler" klasöründe.

## v3.5 – 11.12.2026
- Bul / Değiştir taranmış sayfalarda da arıyor: Windows'un kendi yazı tanıması (OCR,
  internet gerekmez) sayfanın yazısını okur. İlk aramada bir kez yapılır (sayfa başına
  ~1 sn), sayfa değişmedikçe tekrar yapılmaz. Yan/ters taranmış sayfalar da tanınır.
- Taranmış sayfada bulunanlar listede "≈" ile işaretli; bunlar resim olduğu için
  değiştirilemez (Tümünü Değiştir yazılı sayfaları değiştirir, taranmışları atlar ve söyler).
- Paket: winrt (Windows yazı tanıma) paketlemeye eklendi.
- v3.4'ün yedeği "Eski sürümler" klasöründe.

## v3.4 – 11.12.2026
- Şifreli PDF: şifre yanlış girilince tekrar sorulur (3 deneme hakkı). Şifre penceresinde
  "İptal"e basınca hata kutusu çıkmaz, sessizce vazgeçilir (PDF Ekle'de de).
- Şifreli PDF açılınca üstte bilgi: kaydedilen kopya şifresiz olur, orijinal şifreli kalır.
- v3.3'ün yedeği "Eski sürümler" klasöründe.

## v3.3 – 11.12.2026
- Yeni düğme: "🖨 Yazdır" (Kaydet'in yanında, Ctrl+P). Windows'un yazıcı penceresi açılır:
  yazıcı, kopya sayısı ve sayfa aralığı seçilir. Soldaki listede art arda sayfalar seçiliyse
  aralık onlarla dolu gelir.
- Kaydetmeden, eklenen yazı/kaşe/çizgilerle birlikte basar. Sayfa kâğıda sığdırılıp
  ortalanır; yatay sayfa dik kâğıda çevrilerek konur. Yapışkan not simgeleri basılmaz.
- Bilgisayarda Acrobat gibi bir PDF programı olması gerekmez (sayfalar doğrudan yazıcıya
  gider).
- (Geliştirirken yakalanan: yazıcı penceresi programın penceresine bağlanınca program
  donuyordu; pencere ayrı açılıyor, açıkken program penceresi kilitli.)
- v3.2'nin yedeği "Eski sürümler" klasöründe.

## v3.2 – 11.12.2026
- "📂 PDF Aç"ın yanında ▾ düğmesi: son açılan 8 dosya (en yeni üstte, klasör adıyla).
  Silinmiş/taşınmış dosyalar listede görünmez. "Listeyi temizle" ile boşaltılır.
- v3.1'in yedeği "Eski sürümler" klasöründe.

## v3.1 – 11.12.2026
- "🧰 Özel Araçlar ▾" menüsünde "🔢 Sayfa numarası ekle…": bütün sayfalara tek seferde numara.
  Biçim (1 · Sayfa 1 / 12 · 1 / 12 · - 1 -), yer (alt orta, alt sağ, üst sağ), ilk numara,
  büyüklük ve "ilk sayfaya (kapak) koyma" seçilir; seçimler hatırlanır.
- Numaralar kaydedene kadar eklenen yazı gibidir: taşınır, çift tıklayıp düzeltilir,
  Delete ile silinir. Hepsi tek Geri Al ile kalkar. Döndürülmüş sayfada da altta durur.
- v3.0'ın yedeği "Eski sürümler" klasöründe.

## v3.0 – 11.12.2026
- Resim de eklenebilir: "PDF Ekle" ile JPG, PNG vb. seçilince her resim bir A4 sayfa olarak
  sona eklenir (yatay resim yatay sayfa). Telefon fotoğrafının yönü düzeltilir, çok büyük
  fotoğraf küçültülür (dosya şişmesin).
- Soldaki listede sağ tık: "Buraya PDF / resim ekle" — o sayfanın hemen arkasına ekler.
- Resim pencereye sürüklenip bırakılabilir; "PDF Aç" ile resim açılınca PDF'e çevrilir.
- v2.9'un yedeği "Eski sürümler" klasöründe.

## v2.9 – 11.12.2026
- Kaşe/imza seçiliyken yeni düğme: "Zemini sil". Taranmış ya da fotoğrafı çekilmiş kaşenin
  beyaz (ya da kâğıt rengi) zemini saydam olur, mürekkep kalır; altındaki yazı görünür.
  Tekrar basınca ("Zemini geri getir") eski hâline döner. Geri Al ile de geri alınır.
- Seçim hatırlanır: zemini silinmiş bir kaşeden sonra basılan kaşeler de zeminsiz konur.
- v2.8'in yedeği "Eski sürümler" klasöründe.

## v2.8 – 10.12.2026
- "Farklı Kaydet" penceresinde kayıt türü olarak "JPG resmi" de seçilebilir. Belge çok
  sayfalıysa bütün sayfalar mı, sadece seçili sayfa(lar) mı diye sorar; her sayfa ayrı
  resim olur ("ad - sayfa 1.jpg" gibi). Eklenen yazı, kaşe ve çizgiler resimde çıkar.
  - JPG kaydetmek PDF'i kaydetmiş sayılmaz: kaydedilmemiş değişiklik varsa program
    kapatırken yine uyarır.
- "🧰 Özel Araçlar ▾" menüsüne "🖼 Resim olarak kaydet (JPG)" eklendi (soldaki listede
  sağ tıkla açılan seçenek de duruyor).
- v2.7'nin yedeği "Eski sürümler" klasöründe.

## v2.7 – 07.12.2026
- Yeni araç: "🧰 Özel Araçlar ▾" menüsünde "✥ Taşı". PDF'te var olan bir yazıyı ya da
  resmi (logo, imza, kaşe resmi vb.) fareyle tutup sürükleyince yeni yerine taşınır.
  Sadece tıklamak bir şey yapmaz (yanlışlıkla değiştirme penceresi açılmaz).
  - Yazı: eski yeri kâğıt rengiyle kapatılır, aynı yazı yeni yere yazılır (yazı tipi
    orijinale benzer, birebir aynı olmayabilir).
  - Resim: resim o sayfadan kaldırılır (altındaki yazıya ve diğer sayfalardaki aynı
    resme dokunulmaz), saydamlığı ve yönüyle yeni yere konur. Başka bir resmin üstündeyse
    eski yeri kâğıt rengiyle kapatılır.
  - Taşınan yazı/resim kaydedene kadar serbesttir: tekrar taşınır, köşesinden büyütülür,
    çevrilir, ok tuşlarıyla kaydırılır.
  - Taranmış sayfanın kendisi (tek parça ya da şerit şerit) taşınabilir resim sayılmaz.
- "Yazıyı Değiştir"deki sürükleyip taşıma da aynen duruyor.
- v2.6'nın yedeği "Eski sürümler" klasöründe.

## v2.6 – 06.12.2026
- Yakınlaştırma (−, %, +, Sığdır) alt çubuğa, sağ alta taşındı: pencere daralınca araç
  çubuğundan taşıp görünmüyordu. (Ctrl + fare tekerleği ile yakınlaştırma da çalışır.)
- Araç çubuğu pencere genişliğine uyar: genişte tam yazı; biraz darsa kısaltılmış adlar
  ("PDF Ekle", "Kaydet…"); iyice darsa sadece simgeler (üstüne gelince adı çıkar).
  "Kaydet" düğmesi her boyutta görünür.
- DÜZELTME: Uzaklaştırıp/yakınlaştırıp pencereyi küçültünce sayfa sağa kayıyordu; artık
  pencere boyutu değişince sayfa yeniden ortalanır (yakınlaştırma oranı aynı kalır).
- Ara penceresi: alttaki açıklama yazısı kaldırıldı; yerine bulunan yerlerin listesi
  geldi (sayfa no + çevresindeki yazı). Listeden tıklanan yere gidilir.
- v2.5'in yedeği "Eski sürümler" klasöründe.

## v2.5 – 06.12.2026
- Eklenen yazı, ✔ tik, ✘ çarpı ve 📅 tarih de köşeden büyütülüp küçültülebilir: seçince
  sağ alt köşede mavi kare çıkar; çekince harf büyüklüğü orantılı değişir, sol üst köşe
  yerinde kalır. Çekerken farenin yanında yeni büyüklük yazar (ör. "14 pt"). Çevrilmiş
  yazıda da çalışır, tek Geri Al ile geri alınır. Çift tıklayıp düzeltme aynen duruyor.
- v2.4'ün yedeği "Eski sürümler" klasöründe.

## v2.4 – 05.12.2026
- DÜZELTME: Kaydedilmiş bir PDF tekrar açılıp tik / çarpı (ya da önceden kullanılmamış
  bir harf) eklenince boş kutu (□) görünüyordu. Sebebi: kaydederken yazı tipi sadece
  kullanılan harflerle küçültülüyor, tekrar açınca program o küçük yazı tipini yeniden
  kullanıyordu. Artık yeni eklenen yazı için tam yazı tipi ekleniyor.
- Yapışkan not fareyle taşınabilir: sarı simgesini basılı tutup sürükleyin. Seç/Gez,
  Yazıyı Değiştir ve Özel Araçlar'da çalışır (Kalem, Fosforlu, Silgi ve şekillerde
  çalışmaz). Not sayfanın dışına çıkmaz; tek Geri Al ile geri alınır.
- v2.3'ün yedeği "Eski sürümler" klasöründe.

## v2.3 – 05.12.2026
- Araç çubuğunda "🧰 Özel Araçlar ▾" menüsü:
  - ✔ Tik, ✘ Çarpı, 📅 Tarih: seçince tıkladığınız her yere konur (Esc ile çıkılır).
    Kaşe gibi kaydedene kadar taşınabilir, çift tıklayıp düzeltilebilir, Delete ile silinir.
  - ▭ Dikdörtgen, ◯ Daire, ➜ Ok: fareyle sürükleyerek çizilir. Renk ve kalınlık kalemdeki
    düğmelerle seçilir. Kalem çizgisi gibi PDF'e "not" olarak kaydedilir; Silgi ile silinir.
  - 🔍 Bul / Değiştir (aşağıdaki Ara penceresini açar).
- Araç çubuğunda "🔍 Ara" düğmesi ve Ctrl+F: Ara / Değiştir penceresi.
  - Büyük/küçük harf fark etmez (Türkçe İ/i, I/ı, Ş/ş dahil). Bulunanlar turuncu
    çerçeveyle gösterilir; Sonraki / Önceki (Enter / Shift+Enter) ile gezilir.
  - "Yerine" kutusu doluysa Değiştir (sadece işaretli yer) ya da Tümünü Değiştir (onay
    sorulur). Hepsi tek Geri Al adımıdır. Sadece bilgisayarda hazırlanmış (yazısı
    seçilebilen) PDF'te çalışır; taranmış PDF'te uyarı verir.
  - Değişen yazının bulunduğu parça yeniden yazılır (Yazıyı Değiştir'deki gibi). Daha
    önce değiştirilen/eklenen yazılarda da arar.
- Silgi artık şekilleri de siler.
- v2.2'nin yedeği "Eski sürümler" klasöründe.

## v2.2 – 05.12.2026
- Sayfanın üstünde sağ tık menüsü (her araçta çalışır):
  - "📝 Buraya not ekle": yapışkan not. Sayfada küçük sarı bir simge olarak durur;
    farenin ucunu üstüne getirince yazısı görünür, çıktıda görünmez. Acrobat'ta da
    "yorum" olarak açılır. Notun üstüne sağ tıklayınca "Notu düzelt" / "Notu sil".
  - "✔ Tik koy", "✘ Çarpı koy", "📅 Tarih yaz" (bugünün tarihi, ör. 05.12.2026):
    tıklanan yere konur (tik/çarpı ortası, tarih başlangıcı). Eklenen yazı gibi
    kaydedene kadar taşınabilir, çift tıklayıp büyüklüğü/rengi değiştirilebilir,
    Delete ile silinebilir. Büyüklük ve renk en son "Yazı Ekle"de seçilen gibi.
- v2.1'in yedeği "Eski sürümler" klasöründe.

## v2.1 – 05.12.2026
- Soldaki sayfa listesinde sağ tık menüsü:
  - "📄 Boş sayfa ekle": tıkladığınız sayfanın hemen arkasına, ekranda onunla aynı
    boyutta (A4'e A4, yatay sayfaya yatay) boş sayfa ekler. Geri Al ile geri alınır.
  - "🖼 Resim olarak kaydet (JPG)": sayfayı 200 dpi JPG yapar (eklenen yazı, kaşe ve
    kalem çizgileri dahil). Birden çok sayfa seçiliyse her biri ayrı JPG olur ve
    klasör sorulur. Açık PDF değişmez.
  - Sola / Sağa döndür, Sil, Ayır (soldaki düğmeler de yerinde).
- Seçili sayfaların dışındaki bir sayfaya sağ tıklayınca o sayfa seçilir; seçili
  sayfalardan birine sağ tıklayınca seçim korunur (işlem hepsine uygulanır).
- v2.0'ın yedeği "Eski sürümler" klasöründe.

## v2.0 – 05.12.2026
- Yeni araç: "✏ Kalem". Fareyle basılı tutup sayfaya serbest çizin. Renk (Kırmızı,
  Mavi, Siyah, Yeşil) ve kalınlık (İnce, Orta, Kalın) üstteki mavi şeritten seçilir;
  program son seçimi hatırlar. Tek tıklama nokta koyar.
- Yeni araç: "🖍 Fosforlu". Yarı saydam sarı, kalın çizgi; altındaki yazı okunur kalır.
- Yeni araç: "🧽 Silgi". Çizginin üstüne tıklayın ya da silgiyle üstünden geçin:
  çizginin tamamı silinir. Silinecek çizgi fare üstüne gelince kırmızı çerçeveyle
  belli olur. Bir silgi hareketi tek Geri Al adımıdır.
- Çizgiler PDF'e "işaretleme notu" olarak kaydedilir (sayfaya basılmaz): kaydedip
  tekrar açınca silgiyle silinebilir; Acrobat gibi programlarda da seçilip silinebilir.
  Başka programda çizilmiş kalem çizgileri de silgiyle silinir.
- Kalem ve silgi, eklenen yazı/kaşenin üstünde de çalışır (onları tutmaz).
- v1.9'un yedeği "Eski sürümler" klasöründe.

## v1.9 – 02.12.2026
- Yeni araç: "⌫ Alanı Sil". Silmek istediğiniz yerin çevresine kutu çizin ya da bir
  yazıya tıklayın: orası hemen kâğıdın rengiyle kapatılır, soru sorulmaz. Fareyle
  yazının üstüne gelince silinecek yazı kırmızı çerçeveyle belli olur.
- Bilgisayarda hazırlanmış PDF'te yazı PDF'ten de silinir (kopyalanamaz, aranamaz);
  taranmış PDF'te alan kâğıdın rengiyle kapatılır. Tablo çizgilerine dokunulmaz.
- Yanlış olursa Geri Al. "Yazıyı Değiştir"de yazıyı boş bırakınca silme de eskisi gibi
  çalışmaya devam ediyor.
- v1.8'in yedeği "Eski sürümler" klasöründe.

## v1.8 – 02.12.2026
- DÜZELTME: Fare tekerleğiyle aşağı kaydırırken son sayfanın sonuna gelince (1 sayfalık
  PDF'te her seferinde) sayfa başa geri zıplıyordu. Artık son sayfanın sonunda ve ilk
  sayfanın başında yerinde kalıyor; kısa süre "Son sayfa" / "İlk sayfa" yazıyor.
- Sayfa geçişi daha doğal: sayfanın sonuna gelince ilk tekerlek turunda hemen geçmiyor,
  "↓ Sonraki sayfa için bir kez daha kaydırın" yazıyor; bir tur daha çevirince geçiyor.
  Geçince üstte kısa süre "Sayfa 2 / 3" gibi bilgi görünüyor. Yukarı kaydırırken de aynı.
- v1.7'nin yedeği "Eski sürümler" klasöründe.

## v1.7 – 27.11.2026
- Kaşe / imza kırpma:
  - "✂ Kırp": kaşeyi seçip basınca resmin tamamı görünür, kesilecek kısım soluk olur.
    Turuncu çerçevenin kenarlarından ya da köşelerinden tutup içeri çekin, içinden
    tutup kaydırın; Enter ya da "Tamam" ile uygulayın, Esc ile vazgeçin.
  - "Otomatik kırp": tek tıkla kaşenin etrafındaki boş beyaz kenarları keser.
  - Kırpınca kaşenin görünen kısmı sayfada yerinden oynamaz.
  - Kırpma geri alınabilir: Geri Al ile ya da yeniden "Kırp"a basıp kenarları
    dışarı çekerek (kesilen kısım silinmez).
  - Çevrilmiş kaşede ve döndürülmüş sayfada da çalışır.
- DÜZELTME: Çevrilmiş (eğik) kaşenin kenarında ince gri bir çizgi görünüyordu (v1.5'ten
  beri). Artık resim döndürülmüyor, düz hâliyle sayfaya çevrilerek basılıyor; çizgi yok
  ve kaşe daha net.
- v1.6'nın yedeği "Eski sürümler" klasöründe.

## v1.6 – 24.11.2026
- DÜZELTME: Sayfayı çapraz kesen eğik filigran yazısına (ör. sipariş
  formlarındaki tekrarlanan sipariş numarası) "Yazıyı Değiştir" ile tıklanınca, eğik
  yazının kutusu neredeyse bütün sayfayı kapladığı için sayfanın tamamı beyazla
  örtülüyordu. Artık eğik yazılar tıklanabilir yazı sayılmıyor; filigranın üstündeki
  normal yazılar eskisi gibi değiştirilebilir. Filigranı kapatmak isteyen kutu çizebilir.
- 10 farklı türde PDF ile test edildi (CATIA çizim, Word, Excel, sistem raporu,
  fotokopi taraması, sipariş formu, döndürülmüş tarama, e-imzalı, form alanlı,
  134 sayfalık kitapçık).
- v1.5'in yedeği "Eski sürümler" klasöründe.

## v1.5 – 23.11.2026
- Eklenen kaşe/imza ve yazılar çevrilebiliyor:
  - Serbest çevirme: parçayı seçince üstünde mavi yuvarlak (↻) çıkar; onu fareyle
    tutup çevirin. Çevirirken ortada açı yazar (ör. 37°).
  - 0°, 90°, 180°, 270°'ye yaklaşınca oraya kendiliğinden oturur; Shift basılıysa
    15'er derece döner.
  - Seçili parçada üstteki şeritte "↺ Sola 90°" ve "↻ Sağa 90°" düğmeleri.
- Çevrilmiş parça da taşınır, köşesinden büyütülür (oran ve açı korunur), çift tıklayıp
  düzeltilir, Delete ile silinir; hepsi Geri Al / İleri Al ile geri alınır.
- Çevrilmiş yazı kaydedilen PDF'te yine okunabilir/aranabilir yazıdır.
- Döndürülmüş sayfalarda da doğru yöne çevrilir.
- Dönmüş parçanın köşelerindeki boş alana tıklayınca parça seçilmez (sadece kendisi).
- Soldaki sayfa paneli biraz genişledi (bazı ekranlarda "Sağa döndür" kesiliyordu).
- v1.4'ün yedeği "Eski sürümler" klasöründe.
- Paylaşım paketi hazırlandı: "Paylaşım\PDF Düzenleyici v1.5.zip" (41 MB). Kur.bat ile
  kurulur, Python ve Office gerekmez. Paketlenmiş hâli 36 kontrolle denendi.

## v1.4 – 23.11.2026
- DÜZELTME: Bir yazıyı ya da kaşeyi sürüklerken sayfa yeniden çizilirse (ör. fare
  tekerleği, Ctrl + tekerlek, pencere boyutu, PgUp/PgDn) program "tuple index out
  of range" hatası veriyordu (hata kaydında 23.11.2026 17:44 ve 20:19). Artık:
  - Sürüklerken tekerlek, yakınlaştırma, sayfa değiştirme, Geri Al/İleri Al, Delete
    ve kaydetme bekler; fareyi bırakınca normal çalışır.
  - Pencere boyutu değişirse sayfa fareyi bırakınca yeniden çizilir.
  - Ne olursa olsun sürüklenen şeyin görüntüsü kaybolursa program onu yeniden
    oluşturur, hata vermez.
- Aynı koruma kaşe büyütme, var olan yazıyı sürükleme ve kutu çizme için de var.
- v1.3'ün yedeği "Eski sürümler" klasöründe.

## v1.3 – 23.11.2026
- PDF'te baştan var olan yazı da taşınabiliyor: "Yazıyı Değiştir" seçiliyken yazıyı
  fareyle tutup sürükleyin. Eski yerin üstü kâğıdın rengiyle kapatılır, aynı yazı
  aynı büyüklük, renk ve kalınlıkta yeni yere yazılır. Yazı tipi orijinalden biraz
  farklı görünebilir.
- Taşınan yazı ayrı parça olur: sonra yine sürüklenebilir, ok tuşlarıyla kaydırılabilir,
  çift tıklayıp düzeltilebilir, Delete ile silinebilir.
- Sürüklerken yazının eski yeri turuncu çerçeveyle boş görünür, yazı farenin altında
  ilerler. Esc ile vazgeçilir.
- Yazıya tıklamak (sürüklemeden) eskisi gibi değiştirme penceresini açar. Kutu çizmek
  için boş bir yerden başlamak gerekir.
- Sadece "Yazıyı Değiştir" aracında çalışır (yanlışlıkla kaydırmasın diye).
- v1.2'nin yedeği "Eski sürümler" klasöründe.

## v1.2 – 23.11.2026
- Eklenen yazılar, kaşe/imzalar ve değiştirilen yazıların yeni hâli artık
  kaydedene kadar serbest:
  - Fareyle tutup sürükleyerek taşınır (her araç seçiliyken).
  - Kaşe/imza köşesindeki mavi kareden çekilerek büyütülür/küçültülür; oranı bozulmaz.
  - Yazıya çift tıklayınca (ya da üstteki "Düzelt" ile) yazısı, büyüklüğü, rengi,
    kalınlığı, hizası düzeltilir. Sağa yaslı yazıda sağ kenar yerinde kalır.
  - Seçip Delete tuşuyla (ya da "Sil" ile) silinir.
  - Ok tuşlarıyla 1 nokta, Shift + ok ile 10 nokta kaydırılır.
  - Bunların hepsi Geri Al / İleri Al ile geri alınabilir.
- Değiştirilen yazı taşınırsa eski yazının üstündeki beyaz kapatma yerinde kalır.
- Parça sayfanın dışına sürüklenirse sayfanın kenarında tutulur.
- Sayfa silinince/taşınınca üstündeki parçalar da sayfayla birlikte gider.
- DÜZELTME: Programın yazdığı yazılarda tire (-) ve boşluk, PDF'ten kopyalanınca
  ya da PDF'te aranınca farklı karakterlere dönüşüyordu (ör. "23-11-2026" aramada
  bulunmuyordu). Artık düzgün.
- v1.1'in yedeği "Eski sürümler" klasöründe.

## v1.1 – 23.11.2026
- İleri Al düğmesi (Ctrl+Y): Geri Al ile geri alınan işlemi yeniden yapar.
  Geri aldıktan sonra yeni bir değişiklik yapılırsa ileri alınacaklar silinir
  (Word'deki gibi).
- "Kaydedilmemiş değişiklik var" uyarısı artık doğru: geri alıp kaydedilen hâle
  dönülürse uyarı kalkar.
- Hata kaydı ayrıntılı oldu (Dosya Çevirici'deki gibi): tarih, program sürümü,
  bilgisayar/kullanıcı adı, Windows sürümü, dosyanın adı-boyutu-sayfa sayısı-
  şifreli mi-taranmış mı, hangi araç seçiliydi, hangi adımda hata oldu, açık
  belgenin durumu, sade Türkçe mesaj + teknik ayrıntı. PDF'in içeriği kayda girmez.
- "Bozuk PDF", "şifre yanlış", "dosya başka programda açık" gibi uyarılar da
  kayda UYARI olarak yazılır.
- Hata kutularında "Hata kaydını aç" düğmesi.
- Hata kaydı 1 MB'ı geçerse eski kayıtlar silinir, yeniler kalır.

## v1.0 – 23.11.2026
- İlk sürüm.
- Yazıyı Değiştir: yazıya tıklayınca program yazıyı kendisi bulur. Eskisinin
  üstü kâğıdın rengiyle kapatılır, yenisi aynı yere yazılır. Tablodaki çizgilere
  ve resimlere dokunulmaz. Aynı satırdaki birim fiyat ile toplam ayrı ayrı seçilir.
  Fiyat gibi rakamlar sağa yaslanır. Türkçe harflerin hepsi yazılabilir.
- Taranmış PDF'te ya da yazı bulunamazsa fareyle kutu çizilir, kutunun içi
  kapatılıp yeni yazı yazılır.
- Yazı Ekle: sayfada istenen yere bir veya birden çok satır yazı eklenir; büyüklük,
  kalınlık ve renk seçilir.
- Kaşe / İmza: resim (PNG/JPG) seçilir, fareyle çizilen kutuya konur. Tıklanırsa
  normal boyutta (42 mm) konur. Seçilen resim hatırlanır.
- Sayfa işleri: PDF ekleme (birleştirme), ayırma (seçili sayfalar ya da her sayfa
  ayrı), silme, döndürme, yukarı/aşağı taşıma. Ctrl/Shift ile çoklu seçim.
- Geri Al (Ctrl+Z, 30 adım).
- Kaydederken her zaman "Farklı Kaydet" açılır. Orijinal PDF'in üstüne kaydetmeye
  izin verilmez.
- Kaydedilmemiş değişiklik varsa kapatırken sorar.
- Döndürülmüş sayfalarda da yazı ve kaşe düz görünür.
- Şifreli PDF'te şifre sorulur.
- Sağ üstte logo; altta "Geliştiren: Kaan Tırpan", Hakkında ve Hata kaydı.
