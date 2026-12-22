# ARGUS • Swing araştırması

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
