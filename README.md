# Dropship Radar TR — MVP v0.1

Yurt dışında reklamı görülen fiziksel ürünleri Türkiye'deki tedarik ve satış fırsatlarına dönüştürmek için yerel araştırma paneli. Başlangıç ülkeleri ABD, İngiltere ve Almanya; FR, CA, AU, NL, ES de desteklenir. Gerçek veri içermeyen boş veritabanıyla başlar.

## Windows kurulumu (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe app.py
```

http://127.0.0.1:8765 adresini açın. Sunucu yalnızca yerel bilgisayarda dinler. Python 3.10+ önerilir. Bu ilk sürüm Python stdlib HTTP + HTML/JS kullanır; Node.js ve ayrı bir backend kurulumu gerekmez.

## Meta RPA

Meta otomatik veri toplama için önceden izin gerektirebilir; `--authorized` iznin varlığını beyan eder, izin sağlamaz. İzniniz yoksa RPA çalıştırmayın; yetkili veri dışa aktarımı veya elle CSV kullanın. Oturum/erişim engeli varsa durur; proxy, CAPTCHA aşma veya gizleme yoktur. Canlı Meta DOM testi yapılmadı; platformun güncel kart yapısına göre seçici ayarlanması gerekebilir. Reklam metni ve kütüphane kimliği toplanır; görsel/video indirme ve otomatik görsel tanıma bu sürümde yoktur.

Yalnızca gerekli izniniz varsa ikinci terminalde:

```powershell
.\.venv\Scripts\python.exe rpa.py --authorized --countries US,GB,DE --queries-per-country 2 --scrolls 2 --output captures/ads.csv
```

İsteğe bağlı: `--keyword "free shipping"`, `--card-selector "..."` (canlı DOM'a göre doğrulanmış kart seçicisi), `--ollama` (çalışan yerel Ollama sunucusu gerekir; varsayılan model qwen3:8b, `OLLAMA_MODEL` ile değişir). Ollama yalnızca metinden ürün çıkarır; sonuçlar inceleme gerektirir. CSV'yi panelde reklam olarak içe aktarın, reklam inceleme sekmesinde ürün adı, reklamveren, başlangıç ve aktiflik alanlarını doğrulayın. Ürünler normalize edilmiş adlarla gruplanır; anlamsal/görsel eşleştirme henüz yok.

## Tedarik ve Türkiye pazarı

- Kendi izinli bayi XML kataloglarınızı veya CSV'lerinizi panelde içe aktarın. XML alan eşlemesini dosyanıza göre düzenleyin. `examples/` altında yalnızca temsili, gerçek olmayan CSV'ler bulunur.
- Ürün raporu Türkiye reklamı, Google Trends, fiyat karşılaştırma siteleri ve yerli tedarik arama bağlantıları üretir. Bunlar gerçek fiyat veya stok kanıtı değildir.
- İsteğe bağlı Brave Search API ile otomatik web kaynak adayları: panel sunucusunu başlatmadan önce `$env:BRAVE_SEARCH_API_KEY = 'kendi-anahtarınız'` tanımlayın. API ücret/kota gerektirebilir. Sonuçların fiyatları kendiliğinden doğrulanmaz. API anahtarını Git'e eklemeyin.
- Eşleşmiş katalogda ürün + kargo + dropship ücreti + yıllık bayilik ücretinin adet başına payı hesaplanır. Eksik maliyet sıfır sayılmaz. Stok, MOQ=1, KDV dahil fiyat, doğrulanmış ürün eşleşmesi, URL ve dropship desteği gerekli. Sıralama toplam birim maliyete göre yapılır; eksikler sona gelir.
- Pazar CSV'sinde `confirmed_match=yes` veya aynı barkod ile ürün eşleşmesini doğrulayın. Fiyatlar TL. Kârlılık senaryosuna iade rezervi, komisyon, ödeme, reklam ve net vergi/diğer maliyetleri açıkça girin. Kâr, muhasebe kesinliği taşımaz.
- Hedef kitle kural tabanlı hipotezdir; gerçek demografi, dönüşüm, Google Trends verisi veya satış hacmi çekilmez. Fırsat skoru şimdilik kanıt kapsamını değerlendirir; satış tahmini veya önceki tasarlanan tam fırsat modeli değildir.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Sonraki aşama

Canlı izinli Meta kartlarının doğrulanması, RPA görev kuyruğu ve panelden başlatma, görsel eşleştirme, izinli tedarikçi katalog entegrasyonları, ölçülen Türkiye talebi ve rakip doygunluğu. MVP CSV aktarımıyla çalışır; canlı uçtan uca otomatik tarama doğrulanmış değildir.

## Faz 2–3: Panelden tarama

Reklam keşfi sekmesinden ülkeleri ve kapsamı seçin. Meta'nın gerekli otomatik erişim izni varsa izin onayını işaretleyin. Görünür Chromium açılır; her kaydırma turundan sonra yeni kayıtlar SQLite'a yazılır. Görev durdurma, canlı loglar ve ilerleme panelden izlenebilir. Durdurma mevcut tarayıcı/model çağrısının bitmesini bekler. Ollama isteğe bağlıdır; ham reklamlar model hatasında korunur. Aynı ülke/reklam kimliği tek kayıt olarak gösterilir; manuel doğrulama yeniden taramada korunur. CLI ve panel taramasını aynı anda çalıştırmayın (aynı tarayıcı profili). Bu sürüm canlı Meta DOM doğrulaması, görsel model eşleştirme ve otomatik tedarikçi fiyat doğrulaması içermez.

## Harici AI (ChatGPT / Claude)

Panelde **ChatGPT / Claude** sekmesi: 40 reklamlık JSON dosyası dışa aktarılır (başlangıç 0, sonra 40, 80 vb.; en fazla 500). Dosyada araştırma talimatı, reklam kanıtları ve sonuç şeması var. ChatGPT/Claude'a yükleyip web araştırmasını yapmasını ve research-result.json döndürmesini isteyin. Sonucu aynı panelde içe aktarın. Sonuç şeması, parti kimliği, tüm reklam referansları, URL ve fiyat tarihleri doğrulanır; eksik/uydurulmuş ref reddedilir. Harici AI sonuçları ayrı saklanır; tedarik adayları görülen ürün fiyatına göre sıralanır, bilinmeyen fiyatlar sonda gösterilir. Bu fiyat ve kaynakların gerçekliği sistem tarafından doğrulanmaz. İnsan doğrulaması olmadan katalog/kârlılık verisi veya reklam doğrulaması olarak kullanılmaz. Aynı parti tekrar yüklenirse son sonuç gösterilir. Yalnız reklam metni ve bağlantıları aktarılır, görsel dosyalar yoktur. Ollama isteğe bağlı kalır.

## Veri kalitesi ve odaklı keşif

Yeni Veri kalitesi sekmesi mevcut kayıtları yeniden taramadan açık İngilizce kart etiketlerinden ayrıştırır (tarih, aktiflik, reklamveren ve kreatif adet etiketi). Manuel değerler korunur; otomatik ayrıştırma insan doğrulaması değildir. Reklam ID'si ülke bazlı kayıtlarda korunur; çok ülkeli ID'ler ve aynı metin parmak izleri raporlanır. Ön eleme etiketleri yalnızca adaydır, hiçbir reklam silinmez. Yeni taramalarda aynı kartın görünür bağlantıları, yeterli boyutlu img ve video poster URL'leri aday olarak kaydedilir. Bunlar gerçek ürün görseli/satış sayfası olarak doğrulanmış değildir ve CDN linkleri zamanla geçersiz olabilir; görsel dosyaları indirilmez. Eski kayıtların görselleri yeniden izinli tarama olmadan geri getirilemez. Harici AI paketi yeni metadata ve aday URL'leri içerir. Dropshipping odaklı keşif modunda dile göre kampanya/ürün arama havuzu kullanılır; özel anahtar kelime her zaman önceliklidir. Canlı DOM yeni alanlar için tekrar doğrulanmalıdır.

## Reklamveren kuyruğu, geçmiş ve görsel paketi

Reklamverenler sekmesi mevcut reklam metinlerinden yerel aday listesi üretir. En fazla 5 reklamvereni seçip, Reklam keşfi sekmesinde izinli ülke/scroll ayarlarını yaparak adlarıyla anahtar kelime taraması başlatın. Bu tam sayfa ID araması değildir; sonuçta farklı reklamverenler olabilir. Otomatik zincir tarama yok; erişim engeli olursa görev durur. Geçmiş günlük gözlem kayıtlarını ve bu sürümden itibaren görev sonuçlarını gösterir. Bir reklamın görünmemesi pasiflik kanıtı değildir. Tekrar grupları aynı ID veya metin parmak izi üzerinden oluşturulur, ürün grubu değildir. Görsel arşivi isteğe bağlıdır, yalnız izinli taramada tamamen görünür yüklenmiş img öğesinin ekran görüntüsünü alır, video indirmez ve ek URL isteği yapmaz. captures/media içeriği SHA-256 ile adlandırılır ve Git dışındadır. Eski kayıtlar yalnız URL içerir; eski URL'ler otomatik indirilmez. ChatGPT/Claude sekmesinde aday veya tam reklamveren filtresi ve isteğe bağlı ZIP (research.json + mevcut görseller; en fazla 50 MB görsel) vardır. ZIP içindeki manifest eksikleri bildirir. Modelin okuyamadığı ZIP'i açıp JSON ve ilgili görselleri ayrı yükleyin. Canlı görsel arşivleme ve reklamveren sorguları ayrıca test edilmelidir.

### Arşiv teşhisi
Arşiv açık/kapalı durumu ve sonuç nedenleri her sorguda loglanır. Görünür alanla kesişen yüklenmiş img öğeleri değerlendirilir; aynı reklam sonraki kaydırmada görünür olduğunda arşiv tekrar denenebilir. Yeni kayıt ve arşivli kayıt sayaçları görev bazında gösterilir. Yerel görseller hâlâ yalnız reklam görseli adayıdır. Yaş doğrulaması gerektiren kartlar arşivlenmez. Arşiv canlı tarama testi gerektirir.

### Orijinal görsel arşivi
Arşiv açıksa yalnız izinli gezinme esnasında tamamlanmış image yanıtları izlenir. Reklam kartındaki gerçek görsel/poster URL'si ile birebir eşleşen tamamlanmış yanıtın mevcut gövdesi okunur; ek ağ isteği, yeniden indirme, URL dolaşımı yoktur. PNG/JPEG/WebP/GIF temel dosya imzası ve 5 MB sınırı kontrol edilir; tam görsel dekodlama veya ürün doğrulaması değildir. Yanıt bulunamazsa önceki görünür öğe ekran görüntüsü yöntemi devreye girer. `response_saved`, `cache_reused`, `response_missing_or_invalid`, `saved`, `not_visible` sayaçları denemeleri belirtir; panelde arşivli kayıt sayısı ayrı ölçülür. Eski PNG dosyaları ve JSON/ZIP uyumluluğu korunur. Canlı taramada yanıt gövdesinin tarayıcı tarafından erişilebilirliği değişebilir.

### Çok dilli metadata ve öncelik
Kart başlığındaki açık aktiflik/tarih/sponsor etiketleri EN/DE/FR/ES/NL/TR için sınırlı kalıplarla ayrıştırılır; bilinmeyen veya çelişkili başlık değerleri boş kalır, mevcut değerler korunur. candidate_kind ve candidate_score yerel sezgisel sinyallerdir; ürün, satış ve kâr doğrulaması değildir. Öncelikli kapsam fiziksel aday ve puan >=50, sıralama puan azalan/ref artan; tüm kayıtlar kapsamı korunur. Reklamverenler öncelikli benzersiz ID sayısıyla sıralanır. Var olan kayıtlar okunurken yeniden zenginleştirilir, veri silinmez.

### Akıllı keşif
Panelden Akıllı planı önizle ile ülke başına öneri ve sorgu geçmişi görüntülenir. Akıllı modda özel anahtar kelime boş kalır; izin onayı ve kullanıcı başlatması gerekir. En fazla 21 sorgu, tek işçi; başarısız son sorgular önerilmez, otomatik yeniden deneme yoktur. Önceki görevlerin sorgu bazlı kazanımları bilinmiyorsa ölçülmemiş gösterilir. Yeni ülke/reklam kaydı ilk görüldüğü sorguya atfedilir. Kategori sorguları yerel çok dilli havuzdan, reklamveren sorguları mevcut adaylardan seçilir. Puanlar sezgiseldir ve satış göstergesi değildir.

### Ürün radarı
Yerel aday kümeleri: aynı reklam ID veya aynı reklamveren + her kayıtta tek ve aynı ürün URL'si. İzleme parametreleri temizlenir, varyant ve diğer parametreler korunur. Aynı görsel dosyası, algısal dHash (isteğe bağlı Pillow), benzer metin yalnız inceleme önerisidir, otomatik birleştirme değildir. İsteğe bağlı kurulum: python -m pip install Pillow (Python sürümünüzle uyumlu paket mevcutsa). Pillow yoksa tam dosya eşleşmesi ve metin çalışır. Puanlar kanıt kapsamı, gözlem süresi, farklı ID/metin ve ülke sayısını gösterir; satış/kâr tahmini değildir. Eski veritabanı değişmez. En fazla 200000 karşılaştırma, 2000 görsel dosyası, 300 öneri gösterimi; sınır panelde belirtilir.

### AI araştırma V2
Önce kimlik ZIP'i (en çok 40 küme/150 reklam, varsayılan 20 küme); içindeki research.json ve medya dosyalarını harici modele verin. Modelin sonuç JSON'unu panele yükleyin. Tüm ref'ler tam bir kez kapsanır; eski sonuçlar ayrı tutulur. İncelenmiş ref'ler sonraki partilerden çıkarılır. Parti içi gruplandırma model iddiasıdır; partiler arası aynı ad veya mevcut ürün ID ilişkisi yalnız olası tekrar işaretidir. Katalogdan 1–8 reddedilmemiş ürün seçip Türkiye araştırma JSON'u oluşturun. Pazar sonucu ID, fiyat/tarih ve URL kontrollerinden geçer. Bilinen toplam ürün+kargo olup KDV/diğer ücret ve uygunluk doğrulaması değildir. V1 iş akışı korunur; AI iddiaları manuel ürün/teklif ve kârlılık tablosuna otomatik aktarılmaz.

### V3 ticari fırsat akışı
Kategori odaklı tarama (8 kategori, 8 ülke, tek görev, en fazla 21 sorgu) → Ürün radarı V3 ön eleme → Ürün tanımlama V3 kapsamı → Türkiye fırsatları ön kontrol paketi → kullanıcı maliyet senaryosu → derin araştırma paketi. Kelime eşleşmeleri yalnız öncelik sinyalidir, ham reklam silinmez. Harici model kaynakları doğrulanmış teklifler değildir. 100 puanlık ağırlıklar tedarik 25, problem 20, marj 20, rekabet 15, kreatif 10, yabancı reklam 5, lojistik 5. Bilinmeyen kriterler null; eksik kanıt ile nihai puan verilmez. Kullanıcı maliyetleri ayrı tutulur. V1/V2 akışları korunur. Meta izin ve tek tarama sınırı değişmez.

V3 kategori sorgularında reklam metni ve harici ürün URL yolu ile konservatif alaka kontrolü yapılır. Eşleşmeyen ve belirsiz kayıtlar ham veride kalır, varsayılan V3 aday paketine girmez. Sorgu veriminde alaka yüzdesi ölçülür. HTTP erişim reddinde tarama durur, yeniden deneme veya alternatif erişim uygulanmaz; yerel teşhiste yanıt durumu, yol, içerik türü ve varsa Retry-After kaydedilir.

### V3.2 çeşitlilik
16 kategori ve 65 dil-bağımsız problem ailesi; EN/DE/FR/NL/ES sorguları. Tek görevde mümkün olduğunca farklı aileler, geçmiş ülke bağımsız aile maruziyeti ve kategori dengesi kullanılır. Seçilen aileler tükenirse diğer ülke sorguları tekrarlanabilir; ülke başına aynı aile aynı görevde tekrarlanmaz. Kimlik paketinde aile ve ortak görsel tekrarları geriye alınır; kayıtlar birleştirilmez/silinmez, sonraki partilerde incelenebilir. Görsel ortaklığı ürün özdeşliği kanıtı değildir. Önceki V2 kapsamları değişmez.

HTTP 200 reklam kütüphanesi sayfasında yalnızca genel `security check` ifadesinin bütün örnekleri doğrulanmış reklam kartı metninde bulunuyorsa yanlış pozitif olarak sınıflandırılır. Dialog, form, challenge UI, diğer engel ifadeleri, sayım uyuşmazlığı ve HTTP erişim reddi durdurma nedenidir. DOM belirsizse durur. Otomatik tekrar yoktur.
