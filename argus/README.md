# ARGUS v0.2 • Swing araştırması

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
