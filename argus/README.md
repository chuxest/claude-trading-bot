# ARGUS v0.5 • Pozisyon takibi ve yön değişimi

ARGUS, kapanmış dört saatlik mumlarla fiyatın RSI toparlanmasına ne ölçüde eşlik ettiğini inceler. Giriş sinyali, açık pozisyon incelemesi ve ters yön takibi ayrı sonuçlardır. Program borsa hesabına erişmez ve emir göndermez. Bu sürümün deneysel kuralları geçmişte görülen bir örnekten yola çıkılarak tasarlandı.

## Çalıştırma

Python 3.10+ ile depo kökünden başlayın. Aşağıdaki komutlar sırasıyla testleri, Haziran örneğini, çıkış karşılaştırmasını ve bağımsız olay sayımını çalıştırır.

```sh
cd argus
python -m unittest -v
python response.py
python profile_study.py --compare-response
python response_events.py
```

Mevcut mum aralığındaki tek bir varsayımsal pozisyonu incelemek için fiyatı ve saat dilimi içeren giriş zamanını yerel olarak girin.

```sh
python argus.py --symbols BTCUSDT --position LONG 45000 2026-12-21T19:00:00+03:00
```

Örnek tarih veri penceresinin dışındaysa güncel bir tarih seçin. --position isteğe bağlıdır. --log kullanılırsa girilen varsayımsal pozisyon bilgileri de yerel günlüğe kaydedilir. response.py tarihsel 67.274 örneğini ayrı arşivden okur.

## position_review nasıl okunur?

Girişteki son kapanmış dört saatlik RSI14 ve ATR14 referans alınır. ATR son 14 gerçek aralığın basit ortalamasıdır. price_atr girişten itibaren işleme göre yönlendirilmiş fiyat farkını bu değere böler. points_from_entry girişten, rebound ise girişten beri görülen en ters RSI seviyesinden değişimi gösterir. price_return brüt fiyat hareketidir. Burada belirtilen girişe yaklaşma bir dolum ya da masraflar sonrası başa baş garantisi taşımaz.

| Olay | Long için deneme kuralı |
|---|---|
| observe | Yeni bir koşul oluşmadı. Mevcut risk sınırları korunur. |
| supported | İki kapanış boyunca fiyat yükselir, RSI her seferinde 0–6 puan aralığında pozitif ilerler. Son hacim önceki 20 mum ortalamasının en az 1,2 katı, agresif alış payı %50 üstü ve agresif alış miktarı önceki mumdan yüksektir. |
| exit_review | RSI 30 veya altını gördükten sonra en az 10 puan toparlanıp 25 veya üzerine ulaşır. Fiyat girişten en fazla 0,25 ATR uzaktadır ve supported koşulu yoktur. |
| wait_counter | Çıkış değerlendirmesinden sonraki üç mumda yeni kanıt beklenir. |
| counter_bias | Önceki mumun dibi altında kapanış, düşen RSI, artan toplam hacim ve artan agresif satış miktarı beraber görülür. Agresif satış payı %50 üzerindedir. |
| cancel / expired | Çıkış uyarısı mumunun tepesi üstünde kapanış veya üç mum içinde teyit gelmemesi takibi bitirir. |

Short için yönler aynalanır. RSI 70 ve üzerini gördükten sonra 75 veya altına geri çekilme aranır. Aday ters yön aynı mumda üretilmez. Güncel karar için zaman damgalarını kontrol edin. timeline ilk tamamlanan takipten sonra durur. position_review girişten bu yana pozisyonun izlenebildiğini varsayar. Hesaptaki stop, hedef veya tasfiye durumunu bilmez. Temel stratejinin decision alanını değiştirmez.

## Tarihsel kontrol

2 Haziran 2026 19.00 TSİ, BTCUSDT, varsayımsal 67.274 long. Ertesi gün 11.00'de kapanış 67.186,70 ve RSI 25,75 olduğunda exit_review, 15.00'te wait_counter, 19.00'da counter_bias SHORT oluştu. Daha önce görülen mum içi fiyatlardan çıkış varsayılmadı. Bu tek örnek, kuralların tasarımında kullanıldı.

22 Aralık 2023 dahil, 22 Aralık 2026 hariç. profile_study.py aynı girişleri korur. Stop ve hedef kontrolü önce gelir. Erken çıkış sonraki saatlik açılıştan hesaplanır. Aşağıdaki değerler varsayımsal toplam 15 baz puan maliyet ve yaklaşık fonlama sonrası nominal işlem ortalamalarıdır.

| Sözleşme | Eşleşen giriş | v0.4 protect | v0.5 response | Erken çıkış |
|---|---:|---:|---:|---:|
| BTCUSDT | 20 | −%1,690 | −%1,347 | 3 |
| ETHUSDT | 33 | −%1,155 | −%1,141 | 3 |

Altı erken çıkışın tamamı short pozisyonlarda görüldü. Üçünde zarar azaldı, üçünde sonuç kötüleşti. Ters pozisyon açılmadı. Kaldıraç ve tasfiye simülasyonu yoktur.

response_events.py ayrı bir tanısal ölçümdür. RSI'ın 30 altına veya 70 üstüne ilk geçişi kabul edilir, eşitlik dahildir. Her yön için çakışmayan 108 saatlik gözlemlerde ilk 72 saat içinde girişe yakın toparlanma ve takip eden en fazla 12 saatte karşı teyit aranır. Her olaydan 24 saat sonraki kapanış, kendi olay anıyla karşılaştırılır. BTC long yönlü 54 başlangıçta 30 çıkış uyarısı görüldü. 19'unda 24 saat sonra fiyat yükseldi. Yedi karşı teyidin altısında fiyat teyitten 24 saat sonra düştü. Bu ölçüm alım satım kârı veya kalibre edilmiş olasılık değildir. Ücret, stop ve işlem filtreleri kullanılmaz.

## v0.4 • RSI, fiyat ve hacim takibi


Bu sürüm v0.3 raporuna bağımsız bir profile araştırma alanı ekler. Eski decision alanını değiştirmez. Canlı emir, pozisyona ekleme veya otomatik stop güncellemesi yapmaz.

```sh
cd argus
python -m unittest -v
python argus.py --offline-context
python profile_study.py --events
```

İlk tarihsel çalışma Binance'ten saatlik, dört saatlik ve fonlama serilerini .history içine indirir. --events her 4 saatlik RSI 15 aşağı kesişiminden sonraki 48 saatin dibine kadar mumları gösterir. base_units baz varlık miktarı, relative20 önceki 20 mum ortalamasına oran, same_hour20 aynı saat dilimindeki geçmiş 20 güne oran, falling3 art arda üç hacim düşüşüdür. at_low, önceki kapanışlar sabit tutularak mum dibinde hesaplanan geçici RSI tahminidir. Saatler TSİ ile mum sonunu belirtir.

## Profil deneyi

- Son üç tamamlanmış 4 saatlik Wilder RSI14 değeri içinde 30 veya altı long, 70 veya üstü short izlemesi başlatır. 20 ve 80 uçları ayrı işaretlenir. İki yön aynı anda tetiklenirse beklenir.
- Saatlik mumda 4 saatlik pivot bölgesinin süpürülüp geri alınması aranır. Fiyat bölgeye yaklaşırken son üç saatin ortalama hacmi önceki üç saate göre düşerse zayıflama sayılır. Alternatif teyitler 1,5× hacim veya 1,2× hacimle en fazla %30 gövde oranıdır. Sonuncusu olası absorpsiyon için kaba tahmindir.
- İlk saat kapanışı sonrası giriş, stop fitilin 0,25 ATR ötesi, hedef karşıdaki ilk aşılmamış bölge kenarıdır. 2R ve 48h satırları aynı sinyalleri 48 saatle sınırlar. zone için süre 72, uç RSI'da 168 saattir. protect ek olarak RSI 65 veya 35'e ulaşmışken yönlü ilerleme 0,5R altında kalırsa tahmini maliyeti karşılayan stop veya sonraki açılıştan çıkışı dener. Fonlama ve fiyat sıçramaları nedeniyle başa baş garanti değildir.
- fade sadece zayıflama teyidini alır. retest altı saate kadar üç mum boşluğu ya da kırılmış ters mum gövdesi arar, ilk 12 saat içinde orta noktanın tekrar görülmesini bekler. Bunlar basitleştirilmiş varsayımlardır.
- wick yalnızca önceden zayıflayan hacimle koşullu bir senaryodur. Bölgenin aşılması ve aynı saat kapanışında geri kazanılması şartıyla dönüş eşiğinde dolum varsayar. Kapanış seçimi geriye dönük olduğundan gerçek zamanlı performans ölçümü değildir. Mum içindeki tüm yollar bilinemez. Giriş mumunda stop önceliklidir, limit girişte hedef o mumda sayılmaz.
- 22 Aralık 2023 dahil, 22 Aralık 2026 hariç. Saatlik veriden 4 saatlik mumlar yeniden üretilir. İki sözleşmede de 29 Ekim 2024 00.00 UTC kapanışında kaynaklar arasında açılış ve dip farkı görüldü. Olay dökümü orijinal dört saatlik seriyi kullanır. Son 180 saat yeni girişe kapalıdır. Her alternatif kendi içinde tek pozisyon taşır. Sonuçlar nominal getiri, 15 baz puan gidiş dönüş maliyeti ve yaklaşık fonlama içerir. Kaldıraç, tasfiye ve kasa simülasyonu yoktur. Çakışan sinyaller ve küçük örneklemler bağımsız kanıt sayılmamalıdır.

## v0.3 • Temel stratejiler


Python 3.10+ ile depo kökünden çalıştırın. Örnek bütçe USDT cinsindendir. Kişisel hesap bilgisi gerekmez. Çıktılar araştırma amaçlıdır. Emir gönderilmez.

```sh
cd argus
python -m unittest -v
python argus.py --capital 100 --log journal.jsonl
python compare.py --start 2023-12-22 --end 2026-12-22 --cost-bps 15
python replay.py --capital 100
python replay.py --capital 100 --baseline
```

## Kapanıştan sonra okunacak alanlar

- sweep.lower ve sweep.upper son kapanış itibarıyla aşağıdaki ve yukarıdaki en yakın üç tahmini bölgedir. lower_before ve upper_before sinyal mumundan önceki kümeleri gösterir. Bunlar OHLC tahminidir. Gerçek stop, emir veya likidasyon konumu bilinmez.
- Son 60 tamamlanmış 4 saatlik mumda iki soldan ve iki sağdan teyitli, sonradan aşılmamış dip ve tepeler aranır. Merkez çevresinde önceki 14 mumun ortalama gerçek aralığının (ATR) %10'u kadar pay kullanılır. Yakın pivotlar touches olarak gruplanır.
- LONG için fitil alt bölgenin altına inmeli ve mum bölgenin üstünde kapanmalıdır. SHORT için tersi gerekir. İki yön birden süpürülürse süpürme planı çıkmaz. side değerleri 1 LONG, −1 SHORT, 0 bekle anlamındadır.
- RSI14 Wilder yöntemiyle hesaplanır. LONG için önceki üç RSI değerinden en az biri 40 veya altı ve son değer yükselmiş olmalıdır. SHORT için 60 veya üzeri ve düşüş aranır. Son hacim önceki 20 mum ortalamasının en az 1,2 katı olmalıdır. Bu eşikler başlangıç hipotezidir.
- sweep.wait eksik koşulları gösterir. Üçlü teyitte stop fitilin 0,25 ATR ötesi, hedef brüt 2R'dir. İşaret fiyatı son kapanıştan 0,25 ATR'den fazla uzaksa, fonlama çok yüksekse veya lot uygun değilse plan çıkmaz. Kırılım ve dönüş iki ayrı stratejidir. Mevcut kırılımla ters yönlü dönüşte veto, aynı yönde kırılım planı önceliklidir. strategy alanı adayın kaynağını belirtir. Kırılım tek başına üçlü onay sayılmaz.
- --ai isteğe bağlıdır. Yapı rolü artık süpürme ve RSI verilerini, akış rolü göreli hacmi de görür. Üç rol sadece sanal planı veto edebilir. Aşağıdaki ölçümlerde model yoktur.

## Üç yıllık sinyal karşılaştırması

UTC 22 Aralık 2023 dahil, 22 Aralık 2026 hariç. Her paritede 6.576 dört saatlik mum, ayrıca 500 ısınma mumu kullanıldı. Hücrelerde işlem sayısı ve işlem başına ortalama net nominal getiri gösterilir.

| Sinyal | BTCUSDT | ETHUSDT |
|---|---:|---:|
| 20 mum kırılımı | 335 / −%0,056 | 329 / −%0,080 |
| Süpürme | 360 / −%0,238 | 354 / −%0,279 |
| Süpürme ve RSI | 67 / −%0,189 | 49 / −%0,669 |
| Süpürme ve hacim | 262 / −%0,289 | 246 / −%0,265 |
| Üçlü teyit | 51 / −%0,203 | 37 / −%0,726 |

compare.py aynı çıkış kurallarıyla beş sinyali ayrı ölçer. Her sinyalde aynı anda tek pozisyon, sonraki açılıştan giriş, kapanışa göre hesaplanan fitil ötesi stop ve 2R hedef, aynı mumda stop önceliği, 48 saat sonra zorunlu çıkış, yaklaşık tarihsel fonlama ve 15 baz puan toplam maliyet vardır. Son 12 mumda yeni pozisyon açılmaz. Geçmiş dosyalar .history altında yerel saklanır. Bu kısa vadeli deneyde üçlü teyit iki paritede de negatif kaldı. Kasa getirisi, tasfiye, kaldıraç veya yıllık kazanç hesaplanmadı.

compare.py yalnızca sinyalleri karşılaştırır. Açık pozisyon, hesap oranı, minimum lot, fonlama vetosu ve üst zaman trendlerini uygulamaz. Tam kural karşılaştırması için replay.py ile --baseline seçeneğini aynı bütçeyle karşılaştırın. Burada kapsam ortak saatlik ve türev verisiyle sınırlıdır. v0.3'te raporun 15 ve 16 numaralı satırları gösterge ölçümüdür. Ayrı yapay zekâ oturumları değildir.

## v0.2 • Ortak altyapı


Bu klasörde Python 3.10+ ile çalışır. BTC ve ETH varsayılan, XRP isteğe bağlıdır. Borsa hesabı ve emir işlevi yoktur. Depo kökünden çalıştırın.

```sh
cd argus
python -m unittest -v
python argus.py --capital 100 --log journal.jsonl
python replay.py --capital 100 --cost-bps 15
python review.py journal.jsonl
```

Sermaye örnektir. Günlüğü paylaşmayın. Her satır bağımsız JSON kaydıdır. Windows'ta BLS saat dilimi bulunamazsa Python tzdata paketi gerekir. --offline-context yalnızca Binance'i sorgular. CLI tek sefer çalışır.

## v0.2 neyi değiştiriyor?

Dört saatlik son 20 mumda tamamen dolmamış FVG'ler, 1,2 kat hacimle bant içine dönen spring/upthrust adayları ve iki yandan doğrulanan altı pivota dayalı itki ön filtresi raporlanır. Bu filtreler tam dalga sayımı veya birikim evresi tespiti yapmaz. Aynı fiyat verisine ek oy vermezler. views alanında karşıt yönler, roles altında veto gerekçesi görülür.

sources.py DXY (Yahoo Finance), BTC piyasa payı (CoinGecko), sıradaki BLS takvim kaydı, son Fed duyurusu ve Bitcoin için son blok bilgisini (mempool.space) ekler. BLS zamanı gelecekteki etkinliği belirtir. Fed başlığının ilk 180 karakteri gösterilir. Kaynak ve hata bilgisi context alanındadır. Bağlam verileri yön oyu üretmez. ETH zincir verisi, kapsamlı haber taraması ve likidasyon haritası yoktur.

## İsteğe bağlı model paneli

```sh
python argus.py --symbols BTCUSDT --ai --log journal.jsonl
```

Yalnızca --ai seçilince her sembol için üç ayrı Codex CLI süreci sırayla çalışır. Güncel Codex CLI ve kullanıcı oturumu gerekir. Oturumun kullanım limitleri veya ücretlendirmesi geçerlidir. [Codex CLI yönergeleri](https://developers.openai.com/codex/noninteractive/). Otomatik testler gerçek model çağrısı yapmaz.

- structure son 24 mum ve çoklu dönem trendlerini, flow son 12 mum hacim ve agresif işlem farklarını, derivatives fiyat değişimi, açık pozisyon, fonlama ve hesap oranını alır.
- Her sürece ayrı geçici dizinde sadece kendi piyasa paketi verilir. Bütçe, günlük ve diğer görüşler isteme eklenmez. Görüşler ayrı oturumlarda aynı modelden gelebilir. İstatistiksel bağımsızlık varsayılmaz.
- Her yanıt view, evidence ve invalid_if içerir. Model paneli ancak temel kuralların izin verdiği sanal planı veto edebilir. WAIT, ters görüş, zaman aşımı veya bozuk yanıt planı kaldırır. Üç dakikayı aşan analiz de bekler. Model hatasında kod 1 döner. Modeller yeni bir plan başlatamaz.
- review.py yeni günlükte model görüşlerini de ayrı ölçer. Farklı sürüm ve ayarlar için ayrı günlük kullanın.

## Geçmiş testin kapsamı

replay.py her sembolü ayrı çalıştırır. Son 180 açık pozisyon gözlemi ile erişilen mum geçmişinin kesişimini kullanır. 50 mumluk ısınma sonrası sadece o tarihe kadar kapanmış verilerle kurallar çalışır. Canlı işaret fiyatı yerine 4 saatlik kapanış, giriş için sonraki açılış kullanılır. Güncel lot filtreleri geçmişe de uygulanır. En az bir risk senaryosunun uygun olması gerekir. Aynı sembolde aynı anda bir sanal işlem tutulur.

Önce stop, sonra brüt 2R hedefi, en geç 12 mumda çıkış değerlendirilir. Aynı mumda ikisi görülürse stop seçilir. Stop boşluğunda daha kötü açılış geçerlidir. Fonlama, çıkış mumu içinde gerçekleşme sırası bilinmediğinde o mumun başına kadar yaklaşık hesaplanır. Örnek toplam maliyet 15 baz puandır. mean_net işlem başına ortalama nominal getiri oranıdır. Kasa getirisi, marjin, kaldıraç, gerçekleşme garantisi veya tasfiye simülasyonu içermez. Bugünkü haberler ve yapay zekâ paneli geriye dönük çalıştırılmaz. Küçük örneklemden kârlılık çıkarımı yapmayın.

## Eski sürüm v0.1 • swing.py


Binance USDⓈ-M sürekli vadeli sözleşmelerini inceler. Python 3.10+ ve internet yeterli. Bu klasör tek başına çalışır. Üst dizindeki botu, emir yürütücüsünü veya API anahtarlarını kullanmaz. Hesaba bağlanmaz. Sanal planlar manuel inceleme içindir.

## Çalıştırma

Depo kökünde, PowerShell veya terminalde aşağıdaki komutları çalıştırın. Windows'ta gerekirse python yerine py kullanın.

```sh
cd argus
python -m unittest -v
python swing.py --symbols BTCUSDT ETHUSDT --capital 100 --cost-bps 15 --log journal.jsonl
python review.py journal.jsonl
```

Örnek sermaye USDT cinsindendir. Günlük isteğe bağlı, yerel ve git dışında tutulur. XRPUSDT ayrıca seçilebilir. XAUUSDT farklı sözleşme türü olduğu için bu sürüme dahil edilmedi. Her çalıştırmada bir anlık görüntü alınır. Sürekli izleme veya sohbet bağlantısı kurulmaz.

## Raporda neye bakılır?

- VERİ HATASI • BEKLE durumunda saat, bağlantı, son kapanış ve eksik seri kontrol edilir. Hata halinde program 1 koduyla çıkar. Başarılı semboller yine raporlanır.
- BEKLE durumunda veto gerekçesi son iki satırdadır. Aralık uçları yalnızca izleme seviyeleridir.
- SANAL LONG veya SANAL SHORT koşulları geçtiğinde işaret fiyatı referans alınır. stop kırılan bandın bir ATR ötesi, target2R brüt riskin iki katı uzaklıktadır. Fiyatlar emir hassasiyetine yuvarlanmaz. Her yeni kapanışta yeniden hesaplayın.
- Her senaryo için qty miktarı, notional pozisyon değerini, loss varsayımsal kaybı gösterir. null miktar, bütçeyle uygun lot bulunamadığı anlamına gelir.

## Karar kuralları v1

14 rapor rolü tek Python sürecinde deterministik kurallarla değerlendirilir. Harici dil modeli çağrısı yoktur. Göstergeler çoğunluk oyu kullanmaz.

1. Önceki 20 tamamlanmış dört saatlik mumun en yüksek veya en düşük seviyesinin dışında yeni bir kapanış aranır. Günlük ve saatlik kapanış ile 20 ve 50 dönemlik basit ortalamalar aynı yönde sıralanmalı. Haftalık trend ters olmamalı.
2. Son 24 saatte agresif alım eksi satış hacmi ve fiyat değişimi yönü desteklemeli. Aynı sürede açık pozisyon miktarı artmalı. Son gerçekleşen fonlama işlem yönünde %0,05 veya üzerindeyse veto edilir. Hesap oranı bilgi amaçlıdır.
3. İşaret fiyatı kırılan seviyenin dışında kalmalı ve son kapanıştan yarım ATR'den fazla uzaklaşmamalı. ATR son 14 gerçek aralığın basit ortalamasıdır.
4. %1, %2, %3 bağımsız deneme bütçeleridir. Miktar, bütçenin birim başına stop mesafesi ve tahmini toplam maliyet toplamına bölünüp lot adımına aşağı yuvarlanmasıyla bulunur. 15 baz puan örnek gidiş dönüş maliyetidir. Gerçek komisyon, fonlama, kayma ve tasfiye hesaplanmaz. Cross teminatı ve diğer pozisyonlar bilinmez. Kayıp bütçeyi aşabilir. Kaldıraç önerilmez.

FVG, hacimli bant dönüşü, Fibonacci ve yerel dip/tepe yalnızca bağlam sağlar. Tam ICT, Wyckoff, Elliott veya likidasyon modeli yoktur. Makro, haber ve zincir üstü için kaynak bağlı olmadığından bu alanlar boş kalır. Herhangi bir canlı işlem onayı üretilmez.

## Ölçüm sınırları

12. satır mevcut 4 saatlik seride çakışmayan 20 mum kırılımlarının sonraki açılıştan 12 mum sonraki kapanışa kadar brüt hareketini ölçer. Diğer filtreleri içermez. Başarı olasılığı veya strateji getirisi sayılmaz.

review.py günlükteki her sembol için aynı saate ait ilk başarılı kaydı kullanır. Takip eden tam saatin açılışından itibaren 48 saatlik brüt hareketi LONG ve SHORT diyen roller için ayrı ölçer. BEKLE sırasında bildirilen yönler de dahildir. Yalnızca son 500 saatlik veri penceresinde kalan tamamlanmış gözlemler sayılır. Pencereler çakışabilir. Bu araç gerçekleşen işlemleri veya stop ve hedef sırasını ölçmez.

Kaynaklar • [Binance API](https://developers.binance.com/) ve [piyasa verisi arşivi](https://github.com/binance/binance-public-data). Kullanılan salt okunur yollar market.py içindedir. Zamanlar Türkiye saatiyle gösterilir.
