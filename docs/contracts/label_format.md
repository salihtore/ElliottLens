# Elliott etiket dosya formatı (schema_version 2, v2.4)

crypto-chart'ın **Etiketle** modu, grafikte elle işaretlenen Elliott sayımlarını ElliottLens'in
içe aktaracağı iki dosya olarak kaydeder (v2.1'de isteğe bağlı üçüncü dosya: alt zaman dilimi
CSV'si, bkz. [Alt zaman dilimi CSV'si](#alt-zaman-dilimi-csvsi-v21)):

| Dosya | İçerik |
| --- | --- |
| `{SYMBOL}_{interval}_{başlangıç}_{bitiş}.csv` | Mum verisi |
| `{SYMBOL}_{interval}_{başlangıç}_{bitiş}.json` | Etiketler (bu belge) |
| `{SYMBOL}_{lower_interval}_{başlangıç}_{bitiş}.csv` | İsteğe bağlı (v2.1): alt zaman dilimi mumları |
| `{SYMBOL}_{counts[].interval}_{başlangıç}_{bitiş}.csv` | İsteğe bağlı (v2.4): sayımların çizildiği her başka zaman diliminin mumları ([Zaman dilimleri](#zaman-dilimleri-v24)) |

- `başlangıç` / `bitiş`: CSV'deki ilk ve son mumun açılış zamanı, UTC, dosya adına uygun
  kompakt biçimde `YYYYMMDDTHHMMZ` (ör. `20261201T1230Z`).
- Örnek: `BTCUSDT_1h_20261109T1800Z_20261128T1700Z.csv`

> Bu araç Elliott kurallarını **doğrulamaz**. Kural denetimi ElliottLens'tedir. Uygulama yalnızca
> **engellemeyen** uyarılar gösterir (panelde ve Kaydet sonrası; bkz. [Uyarılar](#uyarılar)).
> Uyarılı dosya da olduğu gibi kaydedilir.

![Etiketleme modu: derece renkleri ve gösterimi](screenshots/elliott-degrees.png)

Panel grafiğin üstüne binmez; ayrı bir yan sütundur ve daraltılabilir
([etiketleme](screenshots/elliott-labeling.png),
[daraltılmış görünüm](screenshots/elliott-panel-collapsed.png),
[bacağa tıklayıp alt sayım](screenshots/elliott-subcount.png)).

Makine tarafından okunabilir şema: [`label_format.schema.json`](label_format.schema.json)
(JSON Schema 2020-12). v1'den farklar: [v1 → v2](#v1--v2-farkları); eski v1 şeması
[`label_format.v1.schema.json`](label_format.v1.schema.json) olarak korunur.

## Mum CSV'si

- Başlık satırı birebir: `timestamp,open,high,low,close,volume`
- `timestamp`: mum **açılış** zamanı, ISO-8601 UTC, saniyeli, `Z` ekli — `2026-12-01T12:30:00Z`
- Fiyat ve hacim: 8 ondalık basamak — `0.95540000`
- Satırlar zamana göre artan sırada; satır sonu `\n`, dosya sonunda yeni satır var.
- Aralık (dolgu): tüm sayımlardaki **ilk pivottan 300 mum öncesinden son pivottan 50 mum
  sonrasına** kadar. İki değer de panelde (**Ayarlar → CSV dolgusu**) değiştirilebilir ve
  tarayıcıda saklanır. Grafikte daha az veri yüklüyse mevcut uçta kesilir (300 mumluk öncül
  dolgu için grafiği yeterince geriye kaydırıp veri yükleyin).
- Yalnızca **kapanışı doğrulanmış** mumlar yazılır. Bir mum ancak şu iki koşul birlikte
  sağlanıyorsa CSV'ye girer: (1) kapanış zamanı (açılış + aralık) geçmiş, (2) uygulamada tutulan
  verisi bu kapanış zamanından **sonra** alınmış (grafik yüklenirken ya da bağlantı kopup
  dönünce yapılan REST çekimi). Örn. grafik 10:30'da açıldıysa 10:00 mumunun elimizdeki verisi
  10:30 anlık görüntüsüdür; 11:05'te Kaydet'e basılsa da bu mum yazılmaz. Emin olunamayan (alınma
  zamanı bilinmeyen) mum yazılmaz; ilk doğrulanamayan mumdan itibaren CSV kesilir, böylece arada
  boşluk oluşmaz. Özel zaman dilimlerinde (birleştirilmiş mumlar) bir mum, içindeki **tüm** ham
  mumlar o mumun kapanışından sonra alınmışsa doğrulanmış sayılır. Yazılmayan mum sayısı Kaydet
  mesajında belirtilir; "son 3 mum" uyarısı da bu doğrulanmış CSV'ye göre hesaplanır.

## JSON

```json
{
  "schema_version": 2,
  "symbol": "BTCUSDT",
  "interval": "1h",
  "candles_file": "BTCUSDT_1h_20261109T1800Z_20261128T1700Z.csv",
  "labeler": "emin",
  "created_at": "2026-12-06T09:15:42Z",
  "counts": [
    {
      "id": "c1",
      "root_structure": "impulse",
      "degree": "minor",
      "confidence": "mid",
      "is_primary": true,
      "parent_id": null,
      "parent_label": null,
      "pivots": [
        { "time": "2026-11-22T06:00:00Z", "price": 91250.5, "kind": "L", "label": "0" },
        { "time": "2026-11-23T02:00:00Z", "price": 94810.0, "kind": "H", "label": "1" },
        { "time": "2026-11-23T19:00:00Z", "price": 92640.1, "kind": "L", "label": "2" },
        { "time": "2026-11-25T11:00:00Z", "price": 99120.0, "kind": "H", "label": "3" },
        { "time": "2026-11-26T03:00:00Z", "price": 96980.4, "kind": "L", "label": "4" },
        { "time": "2026-11-26T15:00:00Z", "price": 100410.0, "kind": "H", "label": "5" }
      ],
      "note": ""
    },
    {
      "id": "c2",
      "root_structure": "zigzag",
      "degree": "minute",
      "confidence": "low",
      "is_primary": true,
      "parent_id": "c1",
      "parent_label": "2",
      "pivots": [
        { "time": "2026-11-23T02:00:00Z", "price": 94810.0, "kind": "H", "label": "0" },
        { "time": "2026-11-23T09:00:00Z", "price": 93010.0, "kind": "L", "label": "A" },
        { "time": "2026-11-23T13:00:00Z", "price": 94120.0, "kind": "H", "label": "B" },
        { "time": "2026-11-23T19:00:00Z", "price": 92640.1, "kind": "L", "label": "C" }
      ],
      "note": "2. dalga basit zigzag"
    },
    {
      "id": "c3",
      "root_structure": "triple_zigzag",
      "degree": "minute",
      "confidence": "low",
      "is_primary": false,
      "parent_id": "c1",
      "parent_label": "2",
      "pivots": [
        { "time": "2026-11-23T02:00:00Z", "price": 94810.0, "kind": "H", "label": "0" },
        { "time": "2026-11-23T06:00:00Z", "price": 93380.0, "kind": "L", "label": "W" },
        { "time": "2026-11-23T09:00:00Z", "price": 94020.0, "kind": "H", "label": "X" },
        { "time": "2026-11-23T12:00:00Z", "price": 93010.0, "kind": "L", "label": "Y" },
        { "time": "2026-11-23T15:00:00Z", "price": 94120.0, "kind": "H", "label": "XX" },
        { "time": "2026-11-23T19:00:00Z", "price": 92640.1, "kind": "L", "label": "Z" }
      ],
      "note": "alternatif: 2. dalga üçlü üç"
    }
  ]
}
```

### Kök alanlar

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `schema_version` | `2` | Sabit. Uyumsuz değişikliklerde artırılır. Kaydet her zaman `2` yazar. |
| `symbol` | string | Büyük harf sembol, ör. `BTCUSDT`. |
| `interval` | string | Mum aralığı, ör. `15m`, `1h`, `4h`, `1d`. |
| `candles_file` | string | Eşlik eden CSV'nin dosya adı. |
| `lower_interval` | string, isteğe bağlı (v2.1) | Alt zaman dilimi CSV'sinin aralığı; `interval`'ın tam böleni ve ondan küçük (ör. `1h` altında `15m`, `1m` altında `1s`). `lower_candles_file` ile birlikte yazılır. |
| `lower_candles_file` | string, isteğe bağlı (v2.1) | Alt zaman dilimi CSV'sinin dosya adı (`candles_file` ile aynı adlandırma ve biçim). `lower_interval` ile birlikte yazılır. |
| `candles_files` | object, isteğe bağlı (v2.4) | Zaman dilimi → CSV dosya adı, kullanılan her zaman dilimi için bir tane, ör. `{"5m": "…", "1m": "…"}` ([Zaman dilimleri](#zaman-dilimleri-v24)). Yoksa `candles_file` ve `lower_candles_file` geçerlidir. |
| `labeler` | string | Etiketleyen kişinin adı (serbest metin). |
| `created_at` | string | Kaydın oluşturulma zamanı, ISO-8601 UTC saniyeli `Z`. |
| `counts` | array | Sayımlar (aynı grafikte birden çok olabilir). Pivotu olmayan sayımlar yazılmaz. |

### Sayım (`counts[]`)

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `id` | string | Dosya içinde benzersiz, ör. `c1`. |
| `root_structure` | enum | `impulse`, `diagonal`, `zigzag`, `flat`, `triangle`, `double_zigzag`, `double_combo`, `triple_zigzag`, `triple_combo` (v2.2); yalnızca okunur: `wxy`, `wxyxz` ([eski adlar](#kompleks-düzeltme-türleri-v22)) |
| `degree` | enum \| null | [Derece listesi](#dereceler-ve-gösterim)nden biri; bilinmiyorsa `null` (kayıtta uyarı verilir). |
| `confidence` | enum | `low` / `mid` / `high` |
| `is_primary` | bool | `true` birincil, `false` alternatif sayım. |
| `parent_id` | string \| null | v2.3: bu sayım bir **iç sayım** ise, içini etiketlediği bacağın üst sayımının `id`'si ([İç sayım](#iç-sayım-v23)). |
| `parent_label` | string \| null | Üst sayımın hangi bacağı: o bacağın **bittiği** pivotun etiketi (ör. `"2"` → 1→2 bacağı, `"C"` → B→C bacağı, `"XX"` → Y→XX bacağı). `parent_id` null ise null. |
| `interval` | string, isteğe bağlı (v2.4) | Sayımın çizildiği zaman dilimi, ör. `1m`. Yoksa dosyanın `interval`'ı ([Zaman dilimleri](#zaman-dilimleri-v24)). |
| `pivots` | array | Zamana göre sıralı pivotlar. |
| `note` | string | Serbest not. |
| `style` | object, isteğe bağlı (v2.4) | Sayımın grafikteki görünümü ([Görünüm](#görünüm-countsstyle-v24)). |

### Görünüm (`counts[].style`, v2.4)

Yalnızca görünümdür ve crypto-chart'ındır. ElliottLens içe aktarma ve denetimde yok sayar: alanın
olması, olmaması ya da içeriği hiçbir bulguyu değiştirmez. Alanların hepsi isteğe bağlıdır; şema
yalnızca `style`'ın bir nesne olmasını ister, değerleri denetlemez ve başka alanları reddetmez.
v1 dosyalarında yoktur.

| Alan | Açıklama |
| --- | --- |
| `line_color` | Çizgi rengi. |
| `line_width` | Çizgi kalınlığı. |
| `line_style` | Çizgi biçimi (ör. düz, kesikli). |
| `label_color` | Dalga etiketlerinin rengi. |
| `font_size` | Dalga etiketlerinin yazı boyutu. |
| `locked` | Sayımın grafikte düzenlemeye kilitli olup olmadığı. |

### Etiket sırası

| `root_structure` | Etiketler |
| --- | --- |
| `impulse`, `diagonal` | `0 1 2 3 4 5` |
| `zigzag`, `flat` | `0 A B C` |
| `triangle` | `0 A B C D E` |
| `double_zigzag` | `0 W X Y` |
| `double_combo` | `0 W X Y` |
| `triple_zigzag` | `0 W X Y XX Z` |
| `triple_combo` | `0 W X Y XX Z` |
| `wxy` (eski, yalnızca okunur) | `0 W X Y` |
| `wxyxz` (eski, yalnızca okunur) | `0 W X Y XX Z` |

Üçlü yapılarda ikinci X **`XX`** olarak yazılır; böylece bir alt sayımın `parent_label`'ı hangi X
bacağını kastettiği konusunda belirsiz kalmaz. Grafikte de `XX` olarak (derecenin parantez ve harf
kuralıyla) gösterilir.

Bir sayım eksik olabilir (ör. yalnızca `0 1 2 3`); fazla pivot olamaz.

### Kompleks düzeltme türleri (v2.2)

Geriye uyumlu küçük sürüm: `schema_version` **2** kalır. `wxy` ve `wxyxz` yerine dört ad yazılır
(R-WXY-1, `docs/elliott_rules.md`):

| Ad | W, Y (ve Z) |
| --- | --- |
| `double_zigzag` | ikisi de zigzag |
| `double_combo` | zigzag ya da flat; Y üçgen de olabilir; ikisi birden zigzag değil |
| `triple_zigzag` | üçü de zigzag |
| `triple_combo` | zigzag ya da flat; Z üçgen de olabilir; en fazla biri zigzag |

- **Yazan** uygulama yalnızca yeni adları yazar; türü etiketleyen kişi seçer.
- **Okuyan** taraf eski adları kabul etmeyi sürdürür; `wxy`/`wxyxz` "türü belirtilmemiş" demektir.
  ElliottLens böyle bir etiketi iki olası türle de sınar ve dosyayı değiştirmez.
- `scripts/import_labels.py` eski etiketleri dosya ve sayım adıyla listeler. Mumların W, Y ve Z için
  doğruladığı yapılar tek tür bırakıyorsa o türü yazar; bırakmıyorsa nedenini yazar, tahmin etmez.
  Mevcut etiketlerin listesi: [`P31_label_migration.md`](../quality/P31_label_migration.md).

## İç sayım (v2.3)

Geriye uyumlu küçük sürüm: `schema_version` **2** kalır; yeni alan yoktur. v2.3 iki şey getirir:
[derece listesi](#dereceler-ve-gösterim) TradingView'ın Elliott derece listesinin tamamına
genişler, ve `parent_id` + `parent_label` **iç sayım** bağı olarak tanımlanır.

- **İç sayım:** `parent_id` dolu bir sayım, `parent_id` sayımının `parent_label` bacağının içini
  etiketler. Bacak, üst sayımda sıradaki bir önceki etiketten `parent_label`'a uzanır (ör. `"3"` →
  `2→3`, `"C"` → `B→C`, `"XX"` → `Y→XX`).
- `parent_label` değerleri üst sayımın yapısına göre: itki/diyagonal `1`..`5`, zigzag/flat
  `A`..`C`, üçgen `A`..`E`, ikili `W X Y`, üçlü `W X Y XX Z`. Etiketler JSON'da hep sadedir (büyük
  harf); grafikteki küçük harf/parantez gösterimi dereceden gelir.
- İç sayımın da iç sayımı olabilir; derinlik sınırsızdır.
- `parent_id`'si olmayan dosyalar (v2.3 öncesi) aynen geçerlidir.
- İçe aktarma denetimleri ve etiket denetimine etkisi: [Alt sayım hizası](#alt-sayım-hizası).

## Zaman dilimleri (v2.4)

Geriye uyumlu küçük sürüm: `schema_version` **2** kalır; `candles_files` ve `counts[].interval`
taşımayan dosyalar aynen geçerlidir. v1 dosyalarında bu alanlar yoktur.

- Bir dosyada farklı zaman dilimlerinde çizilmiş sayımlar olabilir. Sayımın zaman dilimi
  `counts[].interval`'dır; yoksa dosyanın `interval`'ı. Pivotların `time` değeri **o zaman
  diliminin** bir mumunun açılış zamanıdır.
- Kullanılan her zaman dilimi için bir CSV olmalıdır. `candles_files` varsa CSV'ler oradan okunur;
  yoksa `interval` için `candles_file`, `lower_interval` için `lower_candles_file` geçerlidir.
  İkisi birlikte de yazılabilir. `interval` ve `candles_file` her zaman zorunludur;
  `candles_files` bu zaman dilimini yinelerse dosya adı aynı olmalıdır (`lower_*` için de öyle).
- Her CSV [Mum CSV'si](#mum-csvsi) biçimindedir. Adındaki zaman dilimi, `candles_files`
  anahtarıyla aynı olmalıdır.
- Her sayım kendi zaman diliminin mumlarıyla denetlenir. Alt veri (R-FRC-5): sayımın zaman
  diliminin tam böleni olan, dosyadaki **en yakın** (en büyük) küçük zaman dilimi; dosyanın
  `interval`'ı için `lower_interval` verilmişse o.
- Biri ötekinin tam böleni olan zaman dilimleri
  [Alt zaman dilimi CSV'si](#alt-zaman-dilimi-csvsi-v21) bölümündeki tutarlılık denetiminden geçer
  (`LBL-LOWER`, `LBL-LOWER-TICK`; mesaj `5m/1m:` ile başlar). Küçük zaman diliminin CSV'si bir
  büyük mumun ortasında başlayabilir ya da bitebilir: yarım kapsanan o mum için alt veri yok
  sayılır, dosya reddedilmez. (`lower_candles_file` için yarım mum hâlâ hatadır.)

| Kod | Önem | Ne zaman |
| --- | --- | --- |
| `LBL-INTERVAL` | hata | Sayımın zaman dilimi için mum CSV'si yok. |
| `LBL-CANDLES` | hata | `candles_files`'taki bir CSV bulunamıyor ya da okunamıyor; adındaki zaman dilimi anahtarıyla aynı değil; `candles_file` / `lower_candles_file` ile çelişiyor. |
| `LBL-DATES` | hata | Bir zaman diliminin mumları dosyanın `interval` mumlarıyla hiç örtüşmüyor: dosyaya başka tarihten kalmış çizimler karışmış. Mesaj tarihleri ve o zaman dilimindeki sayımları yazar. |

### Pivot (`pivots[]`)

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `time` | string | Pivot mumunun **açılış** zamanı, ISO-8601 UTC saniyeli `Z`. Sayımın zaman diliminin CSV'sindeki bir `timestamp` ile birebir eşleşir. |
| `price` | number | Çizilen fiyat, 8 ondalığa yuvarlanmış. v2.4: mumun fitiline eşit olması gerekmez ([Serbest fiyat](#serbest-fiyat-v24)). |
| `kind` | `"H"` \| `"L"` | Tepe / dip. |
| `label` | string | Yukarıdaki sıraya göre **sade** etiket (`0`, `1`..`5`, `A`..`E`, `W`, `X`, `Y`, `XX`, `Z`). |

**Bar indeksi kullanılmaz.** Pivotlar yalnızca zamanla tanımlanır; CSV'deki satıra `time` eşleşmesiyle
bağlanır. İçe aktarımda bulunan `index`/`bar_index` alanları yok sayılır.

### Serbest fiyat (v2.4)

- `price` kullanıcının çizdiği fiyattır ve dosyada öyle kalır; ElliottLens dosyayı değiştirmez.
- İçe aktarma pivotu `time` ile sayımının zaman dilimindeki muma bağlar. Denetim o mumun `kind`
  `H` ise high, `L` ise low değerini kullanır: **normalize fiyat** (R-MEAS-1, toleranssız).
- Yalnızca fiyat serbesttir: `time` o zaman diliminde bir mumun açılış zamanı olmalıdır
  (`LBL-TIME`).
- **Son mumun ötesindeki pivot:** `time` sayımın zaman dilimindeki son mumun bitişinde
  (açılış + zaman dilimi) ya da sonrasındaysa pivotun mumu henüz yoktur. Dosya reddedilmez; o
  sayım ve bütün iç sayımları (her derinlikte) denetlenmez, her biri için bir `LBL-BEYOND-LAST`
  uyarısı verilir. Diğer sayımlar, atlananlar dosyada yokmuş gibi denetlenir: atlanan iç sayımın
  üst bacağını motor değerlendirir. Atlanan sayımın öteki sorunları (etiket sırası, uçlar, …)
  mumları gelip sayım yeniden denetlenince raporlanır; yinelenen `id` (`LBL-ID`) her durumda
  hatadır.

| Kod | Önem | Ne zaman |
| --- | --- | --- |
| `LBL-PRICE` | bilgi | Çizilen fiyat normalize fiyattan farklı (v2.4 öncesi hataydı). Düzeltme gerekmez, içe aktarmayı engellemez. |
| `LBL-TIME` | hata | Zaman, sayımın zaman diliminde bir mumun açılışı değil: bir mumun ortasında, veri boşluğunda ya da ilk mumdan önce. (Son mumun ötesi: `LBL-BEYOND-LAST`.) |
| `LBL-BEYOND-LAST` | uyarı | Sayımın bir pivotu son mumun ötesinde ya da üst sayımı bu yüzden atlandı. Sayım denetlenmez, dosya içe aktarılır. |
| `LBL-KIND` | hata | Çizilen fiyat mumun **karşı** fitiline eşit (`H` ama fiyat low, `L` ama fiyat high): fiyat ile `kind` çelişiyor. |
| `LBL-ALT` | hata | Ardışık iki pivot aynı türde ya da tepenin normalize fiyatı bitişik dibinkinden yüksek değil. |

## Dereceler ve gösterim

JSON'da etiketler sadedir; grafikteki gösterim ve renk sayımın `degree` değerinden türetilir.
Gösterim ve renkler tek bir yapılandırma dosyasındadır:
[`src/lib/elliott-degrees.ts`](../src/lib/elliott-degrees.ts). Varsayılan gösterim Frost &
Prechter / EWI'yi izler:

| `degree` (büyükten küçüğe) | İtki | Düzeltme | Renk |
| --- | --- | --- | --- |
| `supermillennium` | v2.3: crypto-chart belirler | v2.3: crypto-chart belirler | crypto-chart belirler |
| `millennium` | v2.3: crypto-chart belirler | v2.3: crypto-chart belirler | crypto-chart belirler |
| `submillennium` | v2.3: crypto-chart belirler | v2.3: crypto-chart belirler | crypto-chart belirler |
| `grand_supercycle` | [I] [II] [III] [IV] [V] | [a] [b] [c] | `#ff5c8a` |
| `supercycle` | (I) (II) (III) (IV) (V) | (a) (b) (c) | `#ff8a3d` |
| `cycle` | I II III IV V | a b c | `#f5c542` |
| `primary` | ((1)) ((2)) ((3)) ((4)) ((5)) | ((A)) ((B)) ((C)) | `#a3e05a` |
| `intermediate` | (1) (2) (3) (4) (5) | (A) (B) (C) | `#34d399` |
| `minor` | 1 2 3 4 5 | A B C | `#38bdf8` |
| `minute` | ((i)) ((ii)) ((iii)) ((iv)) ((v)) | ((a)) ((b)) ((c)) | `#5b8cff` |
| `minuette` | (i) (ii) (iii) (iv) (v) | (a) (b) (c) | `#a78bfa` |
| `subminuette` | i ii iii iv v | a b c | `#e879f9` |
| `micro` | &lt;1&gt; &lt;2&gt; &lt;3&gt; &lt;4&gt; &lt;5&gt; | &lt;A&gt; &lt;B&gt; &lt;C&gt; | `#d4b483` |
| `submicro` | &lt;i&gt; &lt;ii&gt; &lt;iii&gt; &lt;iv&gt; &lt;v&gt; | &lt;a&gt; &lt;b&gt; &lt;c&gt; | `#94a3b8` |
| `miniscule` | v2.3: crypto-chart belirler | v2.3: crypto-chart belirler | crypto-chart belirler |
| `null` (bilinmiyor) | 1 2 3 4 5 | A B C | `#e5e7eb` |

- **v2.3 derece listesi:** TradingView'ın Elliott çizim araçlarındaki derece listesinin tamamı
  (Supermillennium, Millennium, Submillennium, Grand Supercycle, Supercycle, Cycle, Primary,
  Intermediate, Minor, Minute, Minuette, Subminuette, Micro, Submicro, Miniscule; yazım
  TradingView'ınki). Eklenen dört derecenin gösterimi ve rengi crypto-chart'ındır; ElliottLens
  yalnızca adı okur.
- **micro / submicro:** yaygın kabul görmüş bir gösterimleri yok. Başka hiçbir derecenin
  kullanmadığı **açılı parantez** (`<…>`, ASCII) seçildi: micro rakam + büyük harf (`<3>`, `<C>`),
  submicro küçük Roma + küçük harf (`<iii>`, `<c>`). Böylece ikisi birbirinden ve diğer tüm
  derecelerden renk olmadan da ayırt edilir.
- `W X Y XX Z` ve `D E` aynı parantez ve büyük/küçük harf kuralını izler (ör. primary `((W))`,
  minute `((xx))`, cycle `e`). `0` yalnızca parantez alır (`((0))`).
- EWI tablosu gereği düzeltme harfleri cycle ile subminuette'te (`a b c`) ve supercycle ile
  minuette'te (`(a) (b) (c)`) aynıdır; bu derecelerde ayrımı renk ve itki rakamları sağlar.
- Panelde derece göstergesi (renk + ad + örnek gösterim) aynı zamanda **filtredir**: işareti
  kaldırılan derecelerin sayımları grafikte çizilmez (dosyaya yine yazılır).

## Uyarılar

Hiçbiri kaydı engellemez; panelde listelenir ve Kaydet sonrası tekrar gösterilir.

| Kod | Ne zaman |
| --- | --- |
| `same_kind_consecutive` | Ardışık iki pivot aynı türde (H-H / L-L). |
| `incomplete` | Sayım yapıya göre eksik. |
| `extra_pivots` | Yapı daha kısa bir yapıyla değiştirildi ve fazla pivot kaldı (dosyaya yazılmaz; eski yapıya dönünce geri gelir). |
| `degree_missing` | `degree` null. |
| `primary_overlap` | Aynı derecede, zaman aralıkları çakışan birden fazla birincil sayım (yalnızca uç pivotta değmek çakışma sayılmaz). |
| `sub_degree_not_lower` | Alt sayımın derecesi üst sayımınkinden küçük değil. |
| `pivot_not_extreme` | Pivot, ±3 mum içindeki en uç (en yüksek high / en düşük low) mum değil — sürükleme ve içe aktarma sonrası dahil. |
| `near_csv_end` | Sayımın son pivotu, kaydedilecek CSV'nin son 3 mumu içinde (ya da canlı mumda): dalga tamamlanmamış olabilir. |
| `parent_missing`, `parent_label_invalid`, `parent_leg_*` | Alt sayım bağlantı/hiza sorunları ([aşağıda](#alt-sayım-hizası)). |

## Alt zaman dilimi CSV'si (v2.1)

Geriye uyumlu küçük sürüm: `schema_version` **2** kalır (yalnızca uyumsuz değişikliklerde
artırılır); bu iki alanı taşımayan v2 dosyaları aynen geçerlidir. v1 dosyalarında bu alanlar
yoktur.

- `lower_interval` ve `lower_candles_file` **ikisi birlikte** yazılır ya da hiç yazılmaz.
- Alt CSV, [Mum CSV'si](#mum-csvsi) ile aynı biçimdedir (başlık, ISO-8601 UTC açılış zamanı,
  8 ondalık, yalnızca kapanışı doğrulanmış mumlar). `1s` desteklenir (P26.1, `1m` etiketlerin
  alt zaman dilimi). Dosya adındaki `başlangıç`/`bitiş` dakika hassasiyetindedir; `1s` CSV'de
  saniyeler adda yer almaz (ör. son mum `19:20:59` → `…T1920Z`). Kapsamı serbesttir (yalnızca bazı
  bacakları kapsayabilir); ana CSV'nin dışında kalan alt mumlar yok sayılır.
- Önerilen kapsam (P28.6, P29.4; veri sözleşmesi, Elliott kuralı değil): `scripts/lower_tf_needs.py`
  listesindeki aralık. İlk pivot mumunun açılışından `margin_lower_candles` alt mum öncesinden,
  son pivot mumunun kapanışından o kadar alt mum sonrasına kadar. Pay, etiketin otomatik N'inin
  (R-PIV-5) en büyük alt ölçeğidir (N/2, aşağı yuvarlama); alt pivot çıkarımı (R-PIV-1) uçların
  iki yanında bu kadar mum ister. Aralık tam üst mumlara yuvarlanır (`start` aşağı, `end` yukarı;
  P29.4): yarım kapsanan bir üst mumun high'ı ya da low'u alt mumlarda bulunmayabilir ve dosya
  `LBL-LOWER` (`LOWER_CANDLES_INCONSISTENT`) ile reddedilir.
- ElliottLens içe aktarırken (kod `LBL-LOWER`, mesajda R-FRC-5 `LOWER_*` kodu) şunları
  denetler: `lower_interval`, `interval`'ın tam böleni (`LOWER_INTERVAL_NOT_DIVISOR`); her alt
  mum kendi üst mumunun alt ızgarasında (`LOWER_CANDLES_MISALIGNED`); alt mumu olan her üst
  mumun high'ı alt mumların en yüksek high'ına, low'u en düşük low'una eşit, **en fazla 1 tick**
  farkla (P27.2); dosya bulunur ve okunur.
- Tick toleransı (P27.2) bir **veri tutarlılık denetimidir, Elliott kuralı değil**
  (`docs/elliott_rules.md`'de yer almaz; pivot fiyatları yine üst mumun fitilinden, toleranssız
  ölçülür, R-MEAS-1). Tick, iki CSV'deki open/high/low/close fiyatlarının **sondaki sıfırlar
  atılarak** sayılan en büyük ondalık basamağının bir birimidir (`5.41000000` → 2 basamak,
  `5.45600000` → 3 basamak; ikisi birlikte → tick `0.001`). Ondalıksız fiyatlarda tick 1'dir.
  - Fark 0: sorun yok.
  - 0 < fark ≤ 1 tick: dosya içe aktarılır; her üst mum kenarı (high/low) için bir **uyarı**
    `LBL-LOWER-TICK` (mesajda `LOWER_CANDLES_TICK`, bar, alt mumların uç değeri ve tick).
    Alt mumlar olduğu gibi kullanılır.
  - Fark > 1 tick: hata `LBL-LOWER` (`LOWER_CANDLES_INCONSISTENT`), dosya içe aktarılmaz.
  - Motor (`POST /analyze`, oturumlar; R-FRC-5), içe aktarma ve `POST /labels/check` /
    `check_label.py` aynı denetimi kullanır (`check_lower_candles`).
- Kullanım: kısa bacak denetimi (aşağıda) ve strict kural denetimi (P35: `--strict` /
  `"strict": true`), üst zaman diliminde doğrulanamayan bacağı alt mumlarla doğrular (R-FRC-5).
  Varsayılan denetim iç yapı aramadığı için alt mumları yalnızca kısa bacak denetiminde kullanır.

## Etiket kontrolleri (`check_label`)

İçe aktarma hataları (`LBL-SCHEMA`, `LBL-CANDLES`, `LBL-LOWER`, `LBL-KIND`, `LBL-TIME`, …)
dosyayı geçersiz kılar. İçe aktarılan dosyada ayrıca şu **etiketleme uyarıları** verilir
(Elliott kuralı değildir; `docs/elliott_rules.md`'de ve kural kimliklerinde yer almaz). Hiçbiri
kaydı engellemez ve `ok`'u etkilemez:

| Kod | Önem | Ne zaman |
| --- | --- | --- |
| `LBL-PIVOT-SCALE` | uyarı | (P35) Pivot, aracın oto N ölçeklerinin (N, 2N, 4N, N/2, N/4) hiçbirinde aynı mumda ve aynı `kind` ile pivot değil; mesaj pivotu adıyla yazar. Araç bu sayımı o ölçeklerde aynı pivotlarla üretemez. Sayımı geçersiz yapmaz. |
| `LBL-SHORT-LEG` | uyarı | (P35 öncesi hataydı) Bacak **8 mumdan** kısa (iki uç mum dahil: bitiş barı − başlangıç barı + 1 < 8) **ve** alt zaman dilimi CSV'si yok, bacağın her mumunu kapsamıyor ya da bacak alt zaman diliminde de 8 mumdan kısa. |
| `LBL-LOWER-TICK` | uyarı | (P27.2) Bir üst mumun high/low'u alt mumlarının uç değerinden 1 tick farklı ([Alt zaman dilimi CSV'si](#alt-zaman-dilimi-csvsi-v21)); içe aktarmayı engellemez. |

**Kaydı engelleyen kural: `R-UC-5`** (P47, insan kararı). 5 dalgalı bir bacak uçta başlamıyor ya da
bitmiyorsa `POST /labels/check` ve `scripts/check_label.py` **hata** verir (`ok: false`): çizim
kaydedilmez. Dosyadaki tek bir uymayan sayım dosyanın kaydını engeller. Kuraldan önce kaydedilmiş
dosyalar içe aktarılmaya devam eder.

- Her sayım **kendi zaman diliminin** mumlarıyla denetlenir. Mesaj sayımın `id`'sini, noktayı,
  gerçek ucun mumunu (UTC ve UTC+3) ve fiyatını yazar.
- Bakılanlar: kökü `impulse` ya da `diagonal` olan sayımın tamamı (iç sayımlar dahil); birincil iç
  sayımı olmayan itki 1, 3, 5, zigzag A, C ve flat C bacakları. Diyagonalin 1, 3, 5 bacaklarına
  yalnızca içlerinden birinin iç sayımı 5 dalgalıysa bakılır (R-DIA-3).
- Reddedilmeyenler: eşit fitil, 3 dalgalı bacaklar, 5. dalgadan sonraki flat'in B'si ve 4. dalgadaki
  flat'in B'si. Sonuncusu için 5. dalga 3. dalganın ucunu geçmeli ve flat, 4. dalganın birincil iç
  sayımı olarak çizilmiş olmalıdır.

- **Eşik: 8 mum.** İstemci eşiği koda gömmez; `POST /labels/check` yanıtındaki
  `short_leg_min_candles` alanından okur.
- Alt zaman diliminde bacak uzunluğu: her uç mumun içinde, uç fiyatı (H: en yüksek high, L: en
  düşük low) taşıyan **en erken** alt mumdan diğerine, iki uç alt mum dahil (R-FRC-5 uç tanımı).
- Bulgu, sayımın `id`'si, bacağın bitiş pivotunun etiketi ve 0 tabanlı bacak indeksiyle
  raporlanır (`"1"` → 0).

## Alt sayım hizası

`parent_id` dolu bir sayım, üst sayımın `parent_label` bacağının **iç sayımıdır**
([İç sayım](#iç-sayım-v23)). Bacak, üst sayımda sıradaki bir önceki etiketten `parent_label`'a
uzanır (ör. `"3"` → `2→3`, `"C"` → `B→C`).

crypto-chart uymayan durumları kayıtta uyarı olarak gösterir (kaydı engellemez). ElliottLens
içe aktarırken (P32.2, v2.3) aşağıdakileri denetler; hata kodları dosyayı geçersiz kılar:

| Kod | Önem | Ne zaman |
| --- | --- | --- |
| `LBL-PARENT` | hata | `parent_id`'nin gösterdiği sayım dosyada yok; sayım kendisini gösteriyor; `parent_id` zinciri döngüsel; `parent_label` üst yapının bir bacak bitişi değil; üst sayımda o bacağın pivotları yok. |
| `LBL-INNER-ENDS` | hata | İç sayımın **ilk** pivotu bacağın başlangıç pivotu, **son** pivotu bacağın bitiş pivotu değil. Aynı zaman diliminde aynı mum (`time`) ve aynı `kind`; daha küçük zaman diliminde (v2.4) pivotun zamanı üst pivotun mumunun içinde, `[t, t + üst zaman dilimi)`, ve aynı `kind` olmalı. Çizilen fiyatlar karşılaştırılmaz. Eksik iç sayım da bacağın sonuna kadar uzanmalı. (v2.3 öncesi `LBL-ALIGN`'ın yerine; o yalnızca zamana ve tam sayımın sonuna bakıyordu.) |
| `LBL-INNER-INTERVAL` | hata | (v2.4) İç sayımın zaman dilimi üst sayımınkinden büyük. Aynı ya da daha küçük olabilir. |
| `LBL-INNER-DEGREE` | hata | İki derece de dolu ve iç sayımın derecesi üst sayımın derecesinin **bir altı** değil (`miniscule`'ün altı yoktur). |
| `LBL-INNER-DEGREE-UNKNOWN` | uyarı | Üst ya da iç sayımın derecesi `null`: derece denetimi atlanır, dosya içe aktarılır. |
| `LBL-INNER-DUPLICATE` | hata | Aynı bacağın ikinci **birincil** (`is_primary: true`) iç sayımı. Bir bacağın en fazla bir birincil iç sayımı olur ve bacağı o doğrular; alternatif (`is_primary: false`) iç sayımlar sınırsızdır, kendi başlarına denetlenir. |
| `LBL-INNER-STRUCTURE` | hata | İç sayımın yapısı o konumda izinli değil. Mesaj kural kimliğini taşır (aşağıdaki tablo). |

**Uçlar, farklı zaman dilimlerinde (v2.4).** Üst pivot 5m mumunda (`t` = 10:40), iç sayım 1m'de
ise iç sayımın o ucu 10:40, 10:41, … 10:44 mumlarından herhangi birinde çizilebilir; 10:39 ve
10:45 `LBL-INNER-ENDS` verir. Aralık içindeki uç üst pivotla **aynı noktadır**:

- Denetim o uçta üst pivotun normalize fiyatını kullanır.
- Denetimin baktığı mum, üst mumun içinde uç değeri (H: en yüksek high, L: en düşük low) taşıyan en
  erken küçük mumdur (R-FRC-5 uç tanımı); hangi dakikada çizildiği sonucu değiştirmez. Bu mum
  komşu pivotun öbür yanına düşüyorsa çizilen mum kalır.
- Aradaki pivotlar taşınmaz. Dosya değiştirilmez.

İzinli iç yapılar (`docs/elliott_rules.md`; mesajdaki kimlikler):

| Üst yapı | Bacak | İzinli iç sayım | Kural |
| --- | --- | --- | --- |
| `impulse` | 1, 5 | `impulse`, `diagonal` | R-IMP-4, R-DIA-5 |
| `impulse` | 3 | `impulse` | R-IMP-4, R-DIA-5 |
| `impulse` | 2 | zigzag, flat, ikili/üçlü zigzag, kombo (üçgenle biten kombo değil) | R-IMP-4, R-CMB-4 |
| `impulse` | 4 | her düzeltme (üçgen ve üçgenle biten kombo dahil) | R-IMP-4, R-TRI-2, R-CMB-4 |
| `diagonal` | 1, 5 | `impulse`, `diagonal` (5-3-5-3-5) ya da zigzag, flat, ikili/üçlü zigzag, kombo (3-3-3-3-3) | R-DIA-4, R-DIA-5 |
| `diagonal` | 3 | `impulse` (5-3-5-3-5) ya da zigzag, flat, ikili/üçlü zigzag, kombo (3-3-3-3-3) | R-DIA-4, R-DIA-5 |
| `diagonal` | 2, 4 | zigzag, ikili/üçlü zigzag, kombo (üçgenle biten değil) | R-DIA-4, R-CMB-4 |
| `zigzag` | A, C | `impulse`, `diagonal` | R-ZZ-1, R-DIA-5 |
| `zigzag` | B | her düzeltme (üçgen ve üçgenle biten kombo dahil) | R-ZZ-1, R-TRI-2, R-CMB-4 |
| `flat` | A, B | zigzag, flat, ikili/üçlü zigzag, kombo (üçgenle biten değil) | R-FLT-1, R-CMB-4 |
| `flat` | C | `impulse`, `diagonal` | R-FLT-1 |
| `triangle` | A–E | zigzag, ikili/üçlü zigzag, flat | R-TRI-1 |
| `double_zigzag`, `triple_zigzag` | W, Y, Z | zigzag | R-MZZ-1, R-WXY-2 |
| `double_combo` | W | zigzag, flat | R-CMB-1, R-WXY-2 |
| `double_combo` | Y | zigzag, flat, üçgen | R-CMB-1, R-WXY-2, R-TRI-2 |
| `triple_combo` | W, Y | zigzag, flat | R-CMB-2, R-WXY-2 |
| `triple_combo` | Z | zigzag, flat, üçgen | R-CMB-2, R-WXY-2, R-TRI-2 |
| ikili yapı | X | her düzeltme (üçgen ve üçgenle biten kombo dahil) | R-WXY-1, R-TRI-2, R-CMB-4 |
| üçlü yapı | X | her düzeltme; üçgen ve üçgenle biten kombo değil | R-WXY-1, R-TRI-2, R-CMB-4 |
| üçlü yapı | XX | her düzeltme (üçgen ve üçgenle biten kombo dahil) | R-WXY-1, R-TRI-2, R-CMB-4 |

- **Üçgenle biten kombo:** son bileşeninin (Y ya da Z) birincil iç sayımı `triangle` olan
  `double_combo`/`triple_combo` (R-CMB-4).
- **Kardeş denetimi** (aynı kodla): `double_combo`'da W ve Y'nin birincil iç sayımları ikisi de
  zigzag olamaz (R-CMB-1); `triple_combo`'da W, Y, Z içinde en fazla bir zigzag (R-CMB-2).
- Eski `wxy`/`wxyxz` üst sayımlar iki olası türünden birinin izin verdiğini kabul eder.
- Diyagonalin 1., 3. ve 5. iç sayımlarının hepsinin 5'li ya da hepsinin 3'lü olması (R-DIA-3)
  ve fiyat kuralları içe aktarmada değil, etiket denetiminde (`check_label`, `/labels/check`,
  altın rapor) sınanır.
- İç içelik derinliği sınırsızdır.

**Etiket denetiminde iç sayım (P32.3).** `check_label` ve `POST /labels/check` bir bacağı şöyle
değerlendirir (analiz, `/analyze`, değişmez):

- Bacağın birincil iç sayımı varsa (kaynak `label`) bacak motorun aramasıyla değil, o iç sayımın
  denetimiyle değerlendirilir. İç sayım üst bacaktaki konumunda (`parent_label`) aynı kurallarla,
  özyinelemeli denetlenir. Geçerliyse bacak onun yapısıyla doğrulanır; geçersizse bacak doğrulanmaz
  ve üst sayımda o bacak için tek bir R-FRC-3 bulgusu çıkar (mesajda iç sayımın kimliği ve
  kuralları). İç sayımın kendi ihlalleri iç sayımın `count_id`'siyle raporlanır.
- İç sayımı olmayan bacakta kullanıcıya güvenilir (kaynak `user`, P35): iç yapı aranmaz, R-FRC-3
  bulgusu çıkmaz. Fiyat ve konum kuralları aynen uygulanır; bacağın türüne dayanan kurallar
  (R-DIA-3, R-IMP-4, R-FLT-1, R-ZZ-1, R-WXY-2 …) yalnızca türü geçerli bir iç sayımdan bilinen
  bacaklara uygulanır.
- Eski denetim seçilebilir: `check_label.py` için `--strict`, `/labels/check` için
  `"strict": true`. O zaman iç sayımı olmayan bacağı motor doğrular (kaynak `engine`;
  R-FRC-3/4/5).
- Alternatif iç sayımlar bacağı belirlemez; kendi başlarına denetlenir.
- `/labels/check` yanıtındaki `legs[]` her bacağın kaynağını, doğrulanıp doğrulanmadığını ve iç
  sayımın kimliğini verir; `leg_summary` kaynakları sayar (`docs/contracts/analysis_api.md`,
  şema 1.9 ve 1.11).
- v2.4: her sayım kendi zaman diliminin mumlarıyla ve kendi alt verisiyle (R-FRC-5) denetlenir;
  oto N, N_label ve `LBL-SHORT-LEG` de o mumlarda hesaplanır. Yanıttaki `counts[]` sayım başına
  `interval` ve pivot başına çizilen ve normalize noktayı verir (şema 1.10).

## Uygulamada etiketleme

- **Pivot yerleştirme:** tıklanan fiyat mumun high'ına daha yakınsa `H`, low'una daha yakınsa `L`
  seçilir; sonra **±3 mum** içindeki en uç mum seçilir. Sürüklerken tür korunur.
- **Salınım noktaları** (isteğe bağlı, varsayılan kapalı; Ayarlar): basit N-mum tepe/dip
  noktaları (varsayılan N = 5) soluk noktalarla gösterilir ve açıkken tıklama ±3 mum içindeki
  salınım noktasına yapışır. Bu bir Elliott sayımı **değildir**; yalnızca yerleştirme yardımcısıdır.
- **Alt sayım:** bitmiş bir sayımın bacağına tıklayıp **Alt sayım ekle** (ya da panelde
  "Alt sayım ekle" altındaki bacak düğmeleri): `parent_id`/`parent_label` dolar, derece bir alt
  dereceye iner, ilk pivot bacağın başına konur, yapı bacağa göre önerilir (itki 1/3/5, zigzag A/C,
  flat C → `impulse`; diğerleri → `zigzag`). Alt sayımın **son** pivotu, nereye tıklanırsa
  tıklansın bacağın sonuna yapışır.
  Bir sayım çizilirken (yarım ve etkin) tıklamalar her zaman pivot ekler; bacaklar sayım
  bitince (tamamlanınca ya da Enter ile) tıklanabilir olur.
- **Alternatif yap:** sayımı yeni bir kimlikle kopyalar, `is_primary=false` yapar.
- **Yapı değiştirme:** var olan pivotlar yeni sıraya göre yeniden etiketlenir; pivot silinmez.
- **Kısayollar** (yalnızca etiketleme modunda, panelde de listelenir):

  | Tuş | İşlev |
  | --- | --- |
  | `I` | impulse (Türkçe klavyede `ı`/`İ` de çalışır) |
  | `D` | diagonal |
  | `Z` / `F` / `T` | zigzag / flat / triangle |
  | `W` / `Shift+W` | ikili / üçlü yapı (v2.2: tür ayrıca seçilir; ElliottLens önerisi, crypto-chart'ın kararı) |
  | `[` / `]` | derece aşağı / yukarı (AltGr ile de) |
  | `Enter` | sayımı bitir (sonraki tık yeni sayım başlatır) |
  | `Esc` | iptal: önce açık menü/seçim; yoksa yarım sayımı siler (Ctrl+Z ile geri gelir) |
  | `Ctrl+Z` | geri al |
  | `Delete` | seçili pivotu sil |

## İçe aktarma (Yükle)

Uygulama `schema_version` **1 ve 2** dosyalarını açar; sembol/aralık farklıysa grafiği o sembol ve
aralığa geçirir. Etiketler yapı sırasına göre yeniden düzenlenir (değişirse uyarı verilir). v1
dosyaları aşağıdaki kurallarla v2'ye dönüştürülür; **Kaydet her zaman v2 yazar**. Taslaklar ayrıca
tarayıcıda `localStorage` anahtarı `crypto-chart:elliott-draft:v1:{SYMBOL}:{interval}` altında
tutulur (eski taslaklar da aynı dönüşümle açılır).

## v1 → v2 farkları

| Konu | v1 | v2 |
| --- | --- | --- |
| `schema_version` | `1` | `2` |
| `root_structure` | `impulse`, `leading_diagonal`, `ending_diagonal`, `zigzag`, `flat`, `triangle`, `wxy` | `impulse`, **`diagonal`**, `zigzag`, `flat`, `triangle`, `wxy`, **`wxyxz`**; v2.2'de bu ikisinin yerine **`double_zigzag`**, **`double_combo`**, **`triple_zigzag`**, **`triple_combo`** |
| Diyagonal | iki ayrı yapı: `leading_diagonal`, `ending_diagonal` | tek yapı **`diagonal`** (etiketler `0 1 2 3 4 5`) |
| Etiketler | `0`, `1`..`5`, `A`..`E`, `W`, `X`, `Y` | ek olarak **`XX`** ve **`Z`** (yalnızca üçlü yapılarda) |
| `degree` | serbest metin (string) | **enum** (11 derece; v2.3'te 15) ya da **`null`** |
| CSV dolgusu | 50 mum önce / 50 mum sonra | **300 önce / 50 sonra**, ayarlanabilir (dosya formatını etkilemez) |
| Son mumun kapanışı | yalnızca saat: açılış + aralık ≤ şimdi ise yazılır (veri kapanıştan önce alınmışsa yarım mum yazılabiliyordu) | **doğrulanır**: kapanış zamanı geçmiş **ve** mumun verisi kapanıştan sonra alınmış olmalı; emin olunamazsa mum (ve sonrası) yazılmaz ([Mum CSV'si](#mum-csvsi)) |
| Şema dosyası | [`label_format.v1.schema.json`](label_format.v1.schema.json) | [`label_format.schema.json`](label_format.schema.json) |
| Alt zaman dilimi CSV'si | yok | v2.1: isteğe bağlı `lower_interval` + `lower_candles_file` |
| Çoklu zaman dilimi | yok | v2.4: isteğe bağlı `counts[].interval` + `candles_files` |
| Görünüm | yok | v2.4: isteğe bağlı `counts[].style` (denetimde yok sayılır) |

v1 dosyası yüklenirken:

- `degree` metni derece listesindeki bir adla **büyük/küçük harf duyarsız** eşleşiyorsa (boşluk
  ve tire `_` sayılır, ör. `"Grand Supercycle"`) o değere dönüştürülür; eşleşmiyorsa (boş dahil)
  `null` olur ve **uyarı** verilir.
- `root_structure` `leading_diagonal` ya da `ending_diagonal` ise **`diagonal`** olarak
  dönüştürülür ve **uyarı** verilir (öncü/bitiş ayrımı v2'de yok; gerekiyorsa `note`'a yazın).
- v2 dosyalarında `leading_diagonal`/`ending_diagonal` geçersizdir (yükleme hata verir);
  listede olmayan bir `degree` ise `null` olarak alınır ve uyarı verilir.
