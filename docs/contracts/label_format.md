# Elliott etiket dosya formatı (schema_version 1)

crypto-chart'ın **Etiketle** modu, grafikte elle işaretlenen Elliott sayımlarını ElliottLens'in
içe aktaracağı iki dosya olarak kaydeder:

| Dosya | İçerik |
| --- | --- |
| `{SYMBOL}_{interval}_{başlangıç}_{bitiş}.csv` | Mum verisi |
| `{SYMBOL}_{interval}_{başlangıç}_{bitiş}.json` | Etiketler (bu belge) |

- `başlangıç` / `bitiş`: CSV'deki ilk ve son mumun açılış zamanı, UTC, dosya adına uygun
  kompakt biçimde `YYYYMMDDTHHMMZ` (ör. `20261201T1230Z`).
- Örnek: `BTCUSDT_1h_20261120T0400Z_20261128T1700Z.csv`

> Bu araç Elliott kurallarını **doğrulamaz**. Kural denetimi ElliottLens'tedir. Uygulama yalnızca
> engellemeyen uyarılar gösterir (panelde ve Kaydet sonrası): ardışık iki pivotun aynı türde
> (H-H / L-L) olması, sayının yapıya göre eksik olması ve alt sayımın üst bacakla hizasız olması
> (bkz. [Alt sayım hizası](#alt-sayım-hizası)).

![Etiketleme modu: impulse sayımı ve yan sütundaki panel](screenshots/elliott-labeling.png)

Panel grafiğin üstüne binmez; ayrı bir yan sütundur ve daraltılabilir
([daraltılmış görünüm](screenshots/elliott-panel-collapsed.png),
[alt sayım ve bacak hizası uyarısı](screenshots/elliott-subcount.png)).

Makine tarafından okunabilir şema: [`label_format.schema.json`](label_format.schema.json)
(JSON Schema 2020-12).

## Mum CSV'si

- Başlık satırı birebir: `timestamp,open,high,low,close,volume`
- `timestamp`: mum **açılış** zamanı, ISO-8601 UTC, saniyeli, `Z` ekli — `2026-12-01T12:30:00Z`
- Fiyat ve hacim: 8 ondalık basamak — `0.95540000`
- Satırlar zamana göre artan sırada; satır sonu `\n`, dosya sonunda yeni satır var.
- Aralık: tüm sayımlardaki **ilk pivottan 50 mum öncesinden son pivottan 50 mum sonrasına** kadar
  (grafikte daha az veri varsa mevcut uçta kesilir).
- Henüz kapanmamış canlı mum CSV'ye yazılmaz.

## JSON

```json
{
  "schema_version": 1,
  "symbol": "BTCUSDT",
  "interval": "1h",
  "candles_file": "BTCUSDT_1h_20261120T0400Z_20261128T1700Z.csv",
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
    }
  ]
}
```

### Kök alanlar

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `schema_version` | `1` | Sabit. Uyumsuz değişikliklerde artırılır. |
| `symbol` | string | Büyük harf sembol, ör. `BTCUSDT`. |
| `interval` | string | Mum aralığı, ör. `15m`, `1h`, `4h`, `1d`. |
| `candles_file` | string | Eşlik eden CSV'nin dosya adı. |
| `labeler` | string | Etiketleyen kişinin adı (serbest metin). |
| `created_at` | string | Kaydın oluşturulma zamanı, ISO-8601 UTC saniyeli `Z`. |
| `counts` | array | Sayımlar (aynı grafikte birden çok olabilir). Pivotu olmayan sayımlar yazılmaz. |

### Sayım (`counts[]`)

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `id` | string | Dosya içinde benzersiz, ör. `c1`. |
| `root_structure` | enum | `impulse`, `leading_diagonal`, `ending_diagonal`, `zigzag`, `flat`, `triangle`, `wxy` |
| `degree` | string | Derece, serbest metin (ör. `minor`, `minute`). |
| `confidence` | enum | `low` / `mid` / `high` |
| `is_primary` | bool | `true` birincil, `false` alternatif sayım. |
| `parent_id` | string \| null | Bu sayımın alt dalga olarak bölüştürdüğü üst sayımın `id`'si. |
| `parent_label` | string \| null | Üst sayımın hangi bacağı: o bacağın **bittiği** pivotun etiketi (ör. `"2"` → 1→2 bacağı, `"C"` → B→C bacağı). `parent_id` null ise null. |
| `pivots` | array | Zamana göre sıralı pivotlar. |
| `note` | string | Serbest not. |

### Etiket sırası

| `root_structure` | Etiketler |
| --- | --- |
| `impulse`, `leading_diagonal`, `ending_diagonal` | `0 1 2 3 4 5` |
| `zigzag`, `flat` | `0 A B C` |
| `triangle` | `0 A B C D E` |
| `wxy` | `0 W X Y` |

Bir sayım eksik olabilir (ör. yalnızca `0 1 2 3`); fazla pivot olamaz.

### Pivot (`pivots[]`)

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `time` | string | Pivot mumunun **açılış** zamanı, ISO-8601 UTC saniyeli `Z`. CSV'deki bir `timestamp` ile birebir eşleşir. |
| `price` | number | `kind` `H` ise mumun high'ı, `L` ise low'u — 8 ondalığa yuvarlanmış, CSV'deki aynı `timestamp` satırındaki değerle **birebir** eşit. |
| `kind` | `"H"` \| `"L"` | Tepe / dip. |
| `label` | string | Yukarıdaki sıraya göre etiket. |

**Bar indeksi kullanılmaz.** Pivotlar yalnızca zamanla tanımlanır; CSV'deki satıra `time` eşleşmesiyle
bağlanır. İçe aktarımda bulunan `index`/`bar_index` alanları yok sayılır.

## Alt sayım hizası

`parent_id` dolu bir sayım, üst sayımın `parent_label` bacağını bölüştürür. Bacak, üst sayımda
sıradaki bir önceki etiketten `parent_label`'a uzanır (ör. `"3"` → `2→3`, `"C"` → `B→C`). Beklenen:

- Alt sayımın **ilk** pivotu, bacağın başlangıç pivotuyla aynı `time` değerine sahip olmalı.
- Alt sayım **tamamsa**, **son** pivotu bacağın bitiş pivotuyla aynı `time` değerine sahip olmalı.

Uymayan durumlar (ve üst sayımda o bacağın pivotları henüz yoksa) uyarı olarak gösterilir; kayıt
engellenmez, dosya olduğu gibi yazılır. Bu bir kural doğrulaması değil, iki sayımın birbirine
tutarlı bağlanıp bağlanmadığının kontrolüdür.

## Uygulamada pivot yerleştirme

- Mum tıklandığında, tıklanan fiyat mumun high'ına daha yakınsa `H`, low'una daha yakınsa `L` seçilir.
- Sonra tıklanan mumun **±3 mum** çevresinde en uç (en yüksek high / en düşük low) mum seçilir.
- Sürükleyerek taşırken tür korunur, yeni konumda yine ±3 mum içinde en uç muma yapışır.

## İçe aktarma (Yükle)

Uygulama `schema_version: 1` dosyalarını açar; sembol/aralık farklıysa grafiği o sembol ve aralığa
geçirir. Etiketler yapı sırasına göre yeniden düzenlenir (değişirse uyarı verilir). Taslaklar ayrıca
tarayıcıda `localStorage` anahtarı `crypto-chart:elliott-draft:v1:{SYMBOL}:{interval}` altında tutulur.
