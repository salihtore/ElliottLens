# ElliottLens canlı analiz API sözleşmesi (crypto-chart için)

Bu belge, crypto-chart'ın ElliottLens'i canlı analiz servisi olarak nasıl kullanacağını tanımlar. Belge kodla tutarlılık açısından testle denetlenir (`tests/test_analysis_api_contract.py`): uç nokta tablosu OpenAPI ile, JSON örnekleri modellerle, hata kodu tablosu kodla birebir aynı olmalıdır.

## Temel ilke

- **ElliottLens veri çekmez.** Mumları crypto-chart gönderir.
- **Yalnızca kapanmış mumlar** kabul edilir. Oluşmakta olan mum (ör. Binance kline `x: false`) gönderilmez; gönderilirse reddedilir.
- Durum sunucu belleğindedir. Sunucu yeniden başlarsa oturumlar kaybolur; istemci `404 SESSION_NOT_FOUND` alınca oturumu yeniden açar.
- Sonuçlar deterministiktir: aynı mumlar her zaman aynı analizi verir. Canlı oturumun analizi, aynı mumlarla `POST /analyze` yanıtıyla birebir aynıdır.

## İstemci akışı

1. Grafik açılınca: `POST /sessions` — sembol, aralık ve elde olan kapanmış mumlarla (ör. son 300–1000 mum).
2. Her mum kapandığında: `POST /sessions/{id}/candles` — yalnızca yeni kapanan mum(lar).
3. Ardından: `GET /sessions/{id}/analysis` — sayımları çiz.
4. Grafik kapanınca ya da sembol/aralık değişince: `DELETE /sessions/{id}`; yeni sembol için yeni oturum aç. Sekme kapanırken: `navigator.sendBeacon` ile `POST /sessions/{id}/close`.
5. `404 SESSION_NOT_FOUND` (süre doldu ya da sunucu yeniden başladı): 1. adıma dön.
6. `409` (sıra hatası, ör. bağlantı kopması sonrası eksik mum): oturumu silip mumların tamamıyla yeniden aç.

Analiz yeni mum yeni bir pivot onaylatmadığında hızlıdır (XRP 5m, 1000 muma kadar: p50 56 ms, p95 98 ms). Yeni pivot onaylanınca tam analiz çalışır (p50 ~2 sn, p95 ~5,5 sn; `docs/quality/P20_live_report.md`). İstemci analiz isteğini mum ekleme yanıtından sonra göndermeli ve bir istek sürerken yenisini başlatmamalıdır.

## Uç noktalar

| Yöntem | Yol | Açıklama |
| --- | --- | --- |
| `GET` | `/health` | Canlılık, paket sürümü ve şema sürümü (1.6): `HealthResponse` |
| `POST` | `/labels/check` | Etiket dosyası denetimi (1.6): `200`, gövde `LabelCheckResponse` |
| `POST` | `/sessions` | Oturum aç: `201 Created`, gövde `SessionOut` |
| `POST` | `/sessions/{session_id}/candles` | Kapanmış mum ekle (hepsi ya da hiçbiri): `200`, gövde `SessionOut` |
| `GET` | `/sessions/{session_id}/analysis` | Güncel mumların analizi: `200`, gövde `AnalyzeResponse` (`?include_candles=false`: mumsuz) |
| `DELETE` | `/sessions/{session_id}` | Oturumu kapat: `204 No Content` |
| `POST` | `/sessions/{session_id}/close` | Oturumu kapat (`navigator.sendBeacon` için): gövdesiz, her zaman `204 No Content` |

Her istek oturumun süresini yeniler (`expires_at`).

### `GET /health` (1.6)

crypto-chart isteği 8. `version` paket sürümüdür (`elliottlens.__version__`), `api_schema_version` yanıt şeması sürümüdür (OpenAPI `info.version` ile aynı). İstemci şemayı `/openapi.json` indirmeden buradan okuyabilir.

<!-- example: HealthResponse -->
```json
{"status": "ok", "version": "0.0.1", "api_schema_version": "1.18"}
```

### `POST /labels/check` (1.6)

crypto-chart isteği 9. Bir etiket dosyasını (`docs/contracts/label_format.md`, `schema_version` 1 ya da 2) ElliottLens'in içe aktarma ve kural denetimiyle kontrol eder. Mantık `scripts/check_label.py` ile aynıdır (ortak modül `elliottlens.labels.check`).

İstek, crypto-chart'ın önerdiği biçimdedir: `label_file` etiket JSON'u, `candles_csv` onun `candles_file` alanında adı geçen CSV'nin metnidir. `candles_file` yalnızca düz bir `*.csv` dosya adı olabilir (dizin parçası içermez); aksi halde içe aktarma `LBL-CANDLES` ya da `LBL-SCHEMA` hatası verir. İsteğe bağlı `lower_candles_csv` (P25.4, etiket formatı v2.1): `lower_candles_file` alanında adı geçen alt zaman dilimi CSV'sinin metni. Dosya `lower_candles_file` taşıyıp bu alan gönderilmezse içe aktarma `LBL-LOWER` hatası verir. Birden çok zaman dilimi için `candles_csvs` kullanılır (aşağıda).

<!-- example: LabelCheckRequest -->
```json
{
  "label_file": {"schema_version": 2, "symbol": "SOLUSDT", "interval": "5m", "candles_file": "SOLUSDT_5m_20261205T1535Z_20261206T2320Z.csv", "counts": []},
  "candles_csv": "timestamp,open,high,low,close,volume\n2026-12-05T15:35:00Z,233.1,233.4,232.9,233.2,1520.4\n"
}
```

`candles_csvs` (1.10, etiket formatı v2.4; ad ve biçim kesindir): birden çok zaman diliminde çizilmiş dosyanın CSV'leri.
- Biçim: isteğe bağlı nesne (ya da `null`). Anahtar zaman dilimi, `label_file.candles_files`'taki anahtarla aynı yazılır (ör. `"1m"`); değer o CSV'nin tam metnidir, başlık satırıyla birlikte. Dosya adı gönderilmez, `candles_files`'tan alınır.
- `label_file.interval` dışında `candles_files`'ta adı geçen her zaman dilimi gönderilir. Eksik olan `LBL-CANDLES` hatası verir.
- Dosyanın kendi `interval`'ı her zaman zorunlu `candles_csv`'den okunur. `candles_csvs`'te ona ya da `candles_files`'ta olmayan bir zaman dilimine ait girdi yok sayılır.
- Dosya `lower_candles_file` de taşıyor ve aynı CSV `candles_files`'ta da geçiyorsa metin `lower_candles_csv` ya da `candles_csvs` ile gönderilebilir; ikisi de gelirse `lower_candles_csv` geçerlidir.

<!-- example: LabelCheckRequest -->
```json
{
  "label_file": {"schema_version": 2, "symbol": "SOLUSDT", "interval": "5m", "candles_file": "SOLUSDT_5m_20261205T1535Z_20261206T2320Z.csv", "candles_files": {"5m": "SOLUSDT_5m_20261205T1535Z_20261206T2320Z.csv", "1m": "SOLUSDT_1m_20261205T1535Z_20261206T2324Z.csv"}, "counts": []},
  "candles_csv": "timestamp,open,high,low,close,volume\n2026-12-05T15:35:00Z,233.1,233.4,232.9,233.2,1520.4\n",
  "candles_csvs": {"1m": "timestamp,open,high,low,close,volume\n2026-12-05T15:35:00Z,233.1,233.2,232.9,233.0,310.2\n"}
}
```

Yanıt her zaman `200`'dür (dosyadaki sorunlar HTTP hatası değildir). `ok`: hata yok, yani dosya içe aktarılır ve kaydedilebilir (1.12: uyarılar, `LBL-SHORT-LEG` dahil, etkilemez). `short_leg_min_candles`: `LBL-SHORT-LEG` eşiği (8 mum; tanım `docs/contracts/label_format.md` "Etiket kontrolleri"); istemci eşiği buradan okur. `issues[]`:
- `severity`: `error` kaydı engeller: içe aktarma hataları (etiket sözleşmesi kodları `LBL-*`) ve `R-UC-5` (1.16: 5 dalgalı bir bacak uçta başlamıyor ya da bitmiyor; mesaj sayımı, noktayı, gerçek ucun mumunu ve fiyatını yazar; ayrıntı `docs/contracts/label_format.md` "Etiket kontrolleri"). `warning` engellemez: v1 dönüşüm notları (`LBL-V1-*`), `LBL-SHORT-LEG` (1.12'ye kadar hataydı; etiketleme yönergesi, kural değil; alt zaman dilimi CSV'si varsa bacak orada da kısaysa), `LBL-PIVOT-SCALE` (1.12: pivot aracın oto N ölçeklerinin hiçbirinde pivot değil; pivot başına bir uyarı, `label` o pivottur ve mesajda adı, zamanı ve türü yazar; sayımı geçersiz yapmaz), son mumun ötesine uzandığı için denetlenmeyen sayımlar (`LBL-BEYOND-LAST`, 1.10) ve kural denetimi bulguları (`R-*`, `docs/elliott_rules.md` kimlikleri). Kural bulguları oto N (R-PIV-5) ve N_label (P19.2) için ayrı ayrı verilir; hangisi olduğu `base_scale`'dadır. `info` (1.10) düzeltme istemez, `ok`'u etkilemez: `LBL-PRICE`, yani mumun fitilinden uzakta çizilmiş pivot (serbest fiyat, etiket formatı v2.4).
- `count_id`, `label` (pivot etiketi), `leg_index`: bulgunun yeri. `leg_index`, sayımın o pivotta biten bacağıdır (0'dan); sayımın ilk pivotu (`0`) için ilk bacak (0). Sayıma bağlı olmayan bulguda üçü de `null`.
- `code`, `message`: makinece okunur kod ve insan okunur açıklama.

İç sayımlar (1.9, Faz 32; etiket formatı v2.3, `docs/contracts/label_format.md` "İç sayım"):
- İçe aktarma, iç sayım bağlarını `LBL-PARENT` ve `LBL-INNER-*` kodlarıyla denetler (hata; `LBL-INNER-DEGREE-UNKNOWN` uyarıdır). `LBL-ALIGN` kalktı, yerine `LBL-INNER-ENDS`.
- Birincil (`is_primary: true`) iç sayımı olan bacak motorla aranmaz: iç sayım aynı kurallarla, üst sayımdaki konumunda (`parent_label`) denetlenir ve geçerliyse bacak onun yapısıyla doğrulanmış sayılır; geçersizse bacak doğrulanmamıştır (`R-FRC-3` uyarısı, mesajda iç sayımın kimliği) ve iç sayımın ihlalleri kendi `count_id`'siyle `issues[]`'tedir. İç içelik özyinelemelidir. Diğer bacaklar için aşağıdaki "Bacak kaynağı" geçerlidir.
- `legs[]` (1.9): içe aktarılan dosyada her sayımın her bacağı, her denetim için bir satır: `count_id`, `label` (bacağın bitiş pivotunun etiketi), `leg_index` (0'dan), `source` (`"user"` / `"label"` / `"engine"`, aşağıda), `inner_count_id` (`source` `"label"` ise iç sayımın `id`'si, değilse `null`), `verified` (aşağıda), `audit` (`"auto"` oto N ya da `"n_label"` N_label) ve `base_scale` (o N). Dosya içe aktarılmadıysa `[]`.
- Bu yalnızca etiket denetimidir: `POST /analyze` ve oturumlar iç sayımı bilmez, analiz değişmez.

Bacak kaynağı ve `strict` (1.11, Faz 35):

| `source` | Ne zaman | `verified` |
| --- | --- | --- |
| `"user"` | Birincil iç sayımı olmayan bacak, `strict` yokken. Kullanıcıya güvenilir: iç yapı aranmaz, `R-FRC-3` bulgusu çıkmaz. | her zaman `true`: kabul edildi, denetlenmedi |
| `"label"` | Birincil iç sayımı olan bacak (iki koşulda da). | iç sayım geçerli mi |
| `"engine"` | Birincil iç sayımı olmayan bacak, yalnızca `"strict": true` ile (R-FRC-3/4/5). | motor doğruladı mı |

- İstekte `strict` (isteğe bağlı boolean, varsayılan `false`): `true` ise 1.10'un kural denetimi yapılır (`LBL-*` kodlarının önemi iki koşulda aynıdır). Yanıttaki `strict` isteğin koşuludur.
- `strict` yokken fiyat ve konum kuralları (R-IMP-1..3, R-DIA-1/6/7/9, R-ZZ-2, R-FLT-2/3, R-TRI, R-WXY/R-MZZ/R-CMB fiyat koşulları) aynen uygulanır. Bacağın türüne dayanan kurallar (R-DIA-3, R-IMP-4, R-FLT-1, R-ZZ-1, R-WXY-2 …) yalnızca türü geçerli bir iç sayımdan bilinen bacaklara uygulanır; türü bilinmeyen bacakta atlanır.
- Kökteki (konumu bilinmeyen) üçgen etiketi R-TRI-2 ihlali değildir (1.13, `strict`'ten bağımsız). Konumu bilinen bir iç sayımda R-TRI-2 aynen uygulanır; kökte üçgenle biten kombo yasak kalır (R-CMB-4).
- `leg_summary`: dosyadaki bacakların kaynağa göre sayısı. `user`, `label`, `engine` ve `rejected` (`verified: false` olan bacaklar, kaynağı ne olursa olsun). Her bacak bir kez sayılır (`audit: "auto"` satırları); `legs[]` ise N_label'ı olan sayımda bacak başına iki satır taşır. Dosya içe aktarılmadıysa hepsi `0`.
- `strict` yokken bir sayımın oto N ve N_label bulguları aynıdır (iç yapı aranmadığı için N sonucu değiştirmez); iki denetim de listelenmeye devam eder.

Zaman dilimleri ve serbest fiyat (1.10, Faz 33; etiket formatı v2.4, `docs/contracts/label_format.md` "Zaman dilimleri" ve "Serbest fiyat"):
- Her sayım kendi zaman diliminin mumlarıyla denetlenir. `base_scale` o mumlarda ölçülür.
- Son mumun ötesinde pivotu olan sayım ve iç sayımları denetlenmez: her biri `issues[]`'te bir `LBL-BEYOND-LAST` uyarısıdır, `legs[]` ve `counts[]`'ta yer almaz. `ok`'u etkilemez; diğer sayımlar normal denetlenir.
- `counts[]` (1.10): içe aktarılan dosyanın denetlenen her sayımı, dosya sırasıyla: `count_id`, `interval` (sayımın zaman dilimi; yoksa dosyanınki) ve `pivots[]`. Dosya içe aktarılmadıysa `[]`.
- `pivots[]`: `label`, `kind`, `time` ve `price` (dosyadaki çizilen nokta), `normalized_time` ve `normalized_price` (denetimin kullandığı nokta). Normalize fiyat mumun `kind`'a göre high/low'udur (R-MEAS-1). `normalized_time` yalnızca daha küçük zaman dilimindeki bir iç sayımın ilk ve son pivotunda `time`'dan farklı olabilir: o uç, üst pivotun noktasıdır.
- Yeni kodlar: `LBL-INTERVAL` ve `LBL-INNER-INTERVAL` (hata). `LBL-PRICE` artık `info`'dur. `LBL-INNER-ENDS` zaman aralığıyla karşılaştırır.

crypto-chart önerisinden farklar ve gerekçeleri:
- `severity`, `leg_index`, `base_scale` ve `ok` eklendi. Önerideki alanlar (`count_id`, `label`, `code`, `message`) aynen duruyor. `leg_index` istemcinin "etiketten bacak bulma" kuralını sunucuda sabitler (öneri: `0`/`null` → ilk bacak; burada da öyle).
- Uyarılar da listelenir. İstemci yalnızca `severity: "error"` maddeleri kayıt engeli saymalıdır.
- `422 {"detail": {"issues": […]}}` kullanılmaz. `422` yalnızca istek gövdesinin şeması bozuksa gelir (FastAPI standart biçimi).
- `check_label.py`'nin araç karşılaştırması (sayımın analizde kaçıncı sırada bulunduğu) yanıtta yok. Bu karşılaştırma her N için tam analiz ister ve saniyeler sürer; kayıt anındaki bir denetim için uygun değil. Betik aynı karşılaştırmayı vermeye devam eder.

Gerçek yanıt (`tests/fixtures/labels/invalid/` dosyası):

<!-- example: LabelCheckResponse -->
```json
{
  "api_schema_version": "1.18",
  "ok": false,
  "strict": false,
  "short_leg_min_candles": 8,
  "leg_summary": {"user": 0, "label": 0, "engine": 0, "rejected": 0},
  "issues": [
    {"severity": "error", "code": "LBL-KIND", "message": "kind H ama fiyat 109.5 mumun low değeri (109.5)", "count_id": "c1", "label": "1", "leg_index": 0, "base_scale": null},
    {"severity": "error", "code": "LBL-TIME", "message": "zaman 2026-01-01T18:30:00Z mum dosyasında yok", "count_id": "c1", "label": "3", "leg_index": 2, "base_scale": null}
  ],
  "legs": [],
  "counts": []
}
```

İçe aktarılan bir dosyada bir `legs[]` satırı (1.9; örnek: c2, c1'in 2. dalgasının birincil iç sayımı ve geçersiz, bu yüzden bacak doğrulanmadı):

<!-- example: LabelCheckLegOut -->
```json
{"count_id": "c1", "label": "2", "leg_index": 1, "source": "label", "verified": false, "audit": "auto", "base_scale": 2, "inner_count_id": "c2"}
```

Bir `counts[]` satırı (1.10; örnek: 5m'lik bir sayımın 1m'lik iç sayımı, uçları ve fiyatları serbest çizilmiş; kısaltılmış, iki pivot):

<!-- example: LabelCheckCountOut -->
```json
{"count_id": "a1", "interval": "1m", "pivots": [
  {"label": "0", "kind": "L", "time": "2026-01-01T00:41:00Z", "price": 99.2, "normalized_time": "2026-01-01T00:42:00Z", "normalized_price": 99.5},
  {"label": "1", "kind": "H", "time": "2026-01-01T01:24:00Z", "price": 109.8, "normalized_time": "2026-01-01T01:24:00Z", "normalized_price": 109.5}
]}
```

### Alt zaman dilimi mumları (1.6, R-FRC-5)

`POST /analyze`, `POST /sessions` ve `POST /sessions/{session_id}/candles` isteğe bağlı olarak bir alt zaman diliminin mumlarını alır. Bunlar, analiz edilen ölçeklerde (R-FRC-4) doğrulanamayan ya da R-PIV-6 engeline takılan bacakları doğrular (R-FRC-5). Sayım derecesi ve etiketler değişmez.

- Alanlar: `lower_interval` (ör. `1m`) ve `lower_candles` (mum biçimi aynı). `lower_candles` gönderiliyorsa `lower_interval` zorunludur. Oturumda `lower_interval` açılışta verilir; mum ekleme isteğindeki `lower_candles` bu aralıktadır.
- `lower_interval` analiz edilen aralığın tam ve ondan küçük bir bölenidir (`5m` için `1m`; `2m` değil; `1m` için `1s`, P26.1). Yalnızca bir alt zaman dilimi kullanılır.
- Tutarlılık (1.7, P27.2): alt mumu olan her üst mumun `high` değeri alt mumların en yüksek `high`'ına, `low` değeri en düşük `low`'una eşit olmalıdır; **en fazla 1 tick** farka izin verilir. Bu bir veri tutarlılık denetimidir, Elliott kuralı değil (`docs/elliott_rules.md`'de yok; pivot fiyatları yine üst mumların fitilinden, toleranssız ölçülür, R-MEAS-1). Tick, üst ve alt mumların open/high/low/close fiyatlarında sondaki sıfırlar atılarak sayılan en büyük ondalık basamağın bir birimidir (`5.456` → `0.001`; ondalıksız fiyatlarda `1`). Fark 1 tick'ten büyükse `LOWER_CANDLES_INCONSISTENT` (`422`). 0 < fark ≤ 1 tick ise istek kabul edilir, alt mumlar olduğu gibi kullanılır ve yanıtın `lower_warnings` listesine her üst mum kenarı için bir `LOWER_CANDLES_TICK` uyarısı eklenir (aşağıda). `POST /labels/check` aynı durumu `LBL-LOWER-TICK` uyarısı olarak verir. Alt mum üst mumun alt ızgarasında olmalı ve sınırını aşmamalıdır. Analiz edilen aralığın dışındaki alt mumlar (ör. henüz kapanmamış üst mumun alt mumları) yok sayılır.
- Alt veri kısmi olabilir. Alt mumu olmayan bir üst muma dokunan bacak alt veride doğrulanmaz (R-FRC-3).
- Oturumda alt mumlar da yalnızca kapanmışsa kabul edilir. Sıra, boşluk ve idempotent yeniden gönderim kuralları üst mumlarla aynıdır. Üst ve alt parti birlikte kabul ya da reddedilir. Oturum analizi, aynı üst ve alt mumlarla `POST /analyze` yanıtıyla birebir aynıdır. Alt mum sınırı `ELLIOTTLENS_SESSION_MAX_CANDLES × (interval / lower_interval)`'dır.
- Yanıt: alt veride doğrulanan bacağın ağaç düğümü `verified_timeframe` (alt aralık) ve `lower_subwave_count` (5 ya da 3) taşır. `verified_scale` o zaman alt mum birimindedir. Bu düğümün `children` listesi boştur: alt dalgalar alt mumların bar numaralarındadır ve ağaca eklenmez. Bacak üçgenle biten bir kombo ise (R-CMB-4) düğüm ayrıca `triangle_ended: true` taşır (1.8). Diğer düğümlerde bu alanlar yoktur; alt veri gönderilmeyen yanıt 1.5 ile aynıdır (yalnızca `api_schema_version` farklıdır).
- `lower_warnings` (1.7): `AnalyzeResponse` alanı, bar sırasında `LowerWarningOut` listesi: `code` (`LOWER_CANDLES_TICK`), `bar`, `timestamp`, `side` (`high`/`low`), `price` (üst mumun değeri), `lower_price` (alt mumların uç değeri), `tick`, `message`. Yalnızca bilgi: alt veri yoksa ya da birebir eşitse `[]`. Oturum analizinde de `POST /analyze` ile aynıdır.
- `count_id`, alt veri gönderildiyse onu da kapsar.
- Hatalar `422`, oturum hatalarıyla aynı biçimde (`detail.code`): `LOWER_INTERVAL_INVALID`, `LOWER_INTERVAL_NOT_DIVISOR`, `LOWER_CANDLES_MISALIGNED`, `LOWER_CANDLES_INCONSISTENT` (tablo aşağıda). Mesaj `R-FRC-5:` ile başlar.

### Aralık analizi (1.13)

`POST /analyze` (ve `POST /analysis-jobs`) isteğe bağlı `selection` alanıyla yalnızca seçilen mumları analiz eder. Alan yoksa yanıt 1.12 ile aynıdır (`api_schema_version` ve `"selection": null` dışında). Oturumlarda (`/sessions`) aralık analizi yoktur.

- İstek: `"selection": {"start": "…", "end": "…"}`. İkisi de `candles` içindeki bir mumun açılış zamanıdır; iki uç da seçime dahildir.
- Pay mumları: `candles`, seçimin iki yanında fazladan mum içerir. Pivotun iki yanında N mum gerekir (R-PIV-1); pay gönderilmezse seçimin ilk ve son mumları pivot olamaz, uçtan uca sayım bulunmaz. **Her yanda 36 mum** her seçim için yeter (Faz 54; Faz 53'te 72 idi): bir ucun gerçek dönüş olup olmadığına en çok 36 mum uzağa bakılır, N = 9'un en büyük ölçeği de 36'dır. Daha az gönderen istemci de çalışır; dönüş olmayan bir uç dönüş sayılabilir ya da kaba ölçeklerin uç pivotları eksik kalabilir. Seçim son mumlara kadar uzanıyorsa sağda ne kadar varsa o kadar gönderilir.
- Pay mumları yalnızca bir ucun gerçek dönüş olup olmadığını sınamak ve pivot doğrulamak içindir; hiçbir uç pay mumlarında aranmaz. Sayımlar kullanılan aralığın içindedir (aşağıda "Aralığın uçları"); `invalidated_by_price`, `end_provisional` ve `in_progress` yalnızca bu aralığın mumlarına bakar.
- N: `pivot_scale` verilmezse seçimin mum sayısından hesaplanır: `max(2, ⌊mum / 25⌋)`, en çok 5 (R-PIV-5). Pay mumları sayılmaz. Verilirse verilen değer kullanılır.
- N = 9 (1.16): `pivot_scale` verilmediyse seçim N = 9 ile de analiz edilir. İki analizin sayımları tek listededir: aynı yapı ve aynı noktalar tek sayımdır (iyi sıradaki kalır), sıra R-DEC-6'dır; `total_valid_counts` bu birleşik listeyi sayar. Doğrulanamayan adaylar da aynı biçimde birleşir. `pivot_scale`, `pivots`, `diagnostics` ve `margin_full` otomatik N'yi anlatır; N = 9 sayımlarının o ölçeklerde bulunmayan pivotları `verification_pivots`'tadır.
- En kısa seçim **20 mum** (pay mumları sayılmaz); daha kısası `SELECTION_TOO_SHORT`. Üst sınır yoktur.
- Bar numaraları kullanılan aralığa göredir (1.18): bar 0 = gerçek başlangıç mumu, seçilen ilk mum olmayabilir. `candles`, `candle_count`, `first_timestamp` ve `last_timestamp` bu aralığı tanımlar (pay mumları dönmez). İstemci barları kendi seçtiği mumlarla değil, `selection.start` ile `selection.end` arasındaki mumlarla eşlemelidir.
- Yanıttaki `selection`: `start`, `end` (kullanılan aralık), `margin_before` ve `margin_after` (bu aralığın iki yanındaki pay mumu sayısı), `margin_full` (bu N'de her yanda kullanılabilen en çok pay, 4N). Pay `margin_full`'dan azsa o uçta kaba ölçeklerin pivotları eksik kalabilir.
- Kökte üçgen yalnızca burada geçerlidir (R-TRI-2) ve `possible_role`: `triangle_4bx` taşır. İstemci onu "olası 4/B/X" olarak işaretlemelidir. Üçgenle biten kombo kökte yine yasaktır (R-CMB-4).
- `lower_candles` / `lower_interval` aynen kullanılır; kullanılan aralığın dışındaki alt mumlar yok sayılır. Uç seçimin dışına çıkmadığı için seçimi kapsayan alt mumlar yeter (Faz 54). N=2'de alt veri ölçeği de 2'dir (R-FRC-5).
- `count_id` seçimi de kapsar.
- Hatalar `422`, `detail.code` ile: `SELECTION_INVALID` (uç bir mumun açılış zamanı değil ya da `end`, `start`'tan önce), `SELECTION_TOO_SHORT` (20 mumdan kısa). `POST /analysis-jobs`'ta iş `failed` olur ve mesaj `error` alanındadır.

### Aralığın uçları (1.18)

Aralık analizi baştan sona sayar (R-PIV-5): fiyat 10'dan 20'ye çıktıysa her sayım 10'dan başlar. Seçilen uçlar tam tepe ya da dip olmayabilir; motor gerçek uçları **seçimin içinde** arar, dışına hiç çıkmaz (Faz 54):

- Başlangıç, seçimin başına en yakın gerçek dönüştür. Dipse sayım yukarı, tepeyse aşağıdır.
- Bitiş, seçimin son %10'undaki karşı yönlü en uç gerçek dönüştür; orada yoksa son %25'e bakılır. Yukarı sayımda başlangıçtan yüksek, aşağı sayımda alçak olmalıdır; böyle bir bitiş yoksa sonraki gerçek dönüş başlangıç olur.
- Gerçek dönüş: iki yanında seçimin %10'u kadar mumun (en çok 36) hepsinden uç olan dip ya da tepe. Pay eksikse gelen mumlara göre değerlendirilir.

Oturumlar ve `selection` göndermeyen istekler değişmez.

- `range_ends` (yalnızca aralık analizinde, aksi halde `null`; aralık analizinde de uç bulunamazsa `null`, bkz. `range_message`): `direction` (`"up"` ya da `"down"`), `start` ve `end`. Her uçta:
  - `kind`: `"L"` = dip, `"H"` = tepe.
  - `selected_timestamp`, `selected_price`: seçilen mum ve o mumun bu türdeki fitili.
  - `timestamp`, `price`: kullanılan mum ve fiyatı.
  - `shift`: kullanılan mumun seçilenden kaç mum kaydığı; artı = daha geç, eksi = daha erken, 0 = aynı mum. Başlangıçta 0 ya da artı, bitişte 0 ya da eksidir (Faz 54).
- `ranked_counts`, `unverified_counts`, `near_misses` ve `fallback_count` yalnızca gerçek başlangıçtan gerçek bitişe uzanan sayım ve adayları taşır. `verified_substructures` boştur.
- `early_counts`: aynı başlangıçtan başlayan ama bitişe varmadan biten geçerli sayımlar, en çok 10. Biçimi `ranked_counts` ile aynıdır, `rank` kendi içinde 1'den başlar. Ayrı bir bölümde gösterilmelidir. `total_early_counts`: hepsinin sayısı. `total_valid_counts` ve `status` bunları saymaz.
- Başka yerden başlayan sayım hiçbir listede yoktur. `fallback_count` da aynı başlangıçtan bitişe uzanır ve `ranked_counts` boşsa dolabilir; `early_counts` dolu olsa bile verilir (R-DEC-8). O zaman ikisi birlikte gelir: `early_counts` geçerli ama kısa sayımlar, `fallback_count` uyarılı yedektir.
- Bacaklar da uçta başlar ve biter (R-UC-5, Faz 54): içinde kendi ucundan daha uç bir fiyat olan bacak hiçbir listede yoktur. İstisna yalnızca iç yapısı görülen bacaktadır: flat'in B dalgası başlangıcı, üçgenin iç dalgaları bitişi aşabilir. Yedek sayımda yalnızca 5 dalgalı bacak kuralı bozabilir (R-DEC-8).
- `range_message`: `ranked_counts` ve `early_counts` boşsa "bu başlangıçtan sayım bulunamadı", aksi halde `null`. Motor başka bir başlangıç denemez. Seçimde kullanılacak iki gerçek dönüş yoksa "seçimde başlangıç ve bitiş olacak iki gerçek dönüş bulunamadı" (Faz 54); o zaman `range_ends` `null`, bütün listeler boştur ve `selection` seçilen aralıktır.

### Eşit fitil varyantları (1.15, R-PIV-2)

Fitilleri tam eşit tepe ya da dipler (`tie_group`) sayım katmanında seçenektir; bir sayım ölçeğindeki seçenekler gruplarının çarpımı kadar varyant verir. Çarpım en çok 1024 ise her varyant çözülür (eskisi gibi). 1024'ü aşarsa her grupta tek mum alınır: komşu iki bacağından daha çoğunun iç yapısı doğrulanan mum, eşitlikte ilk mum (Faz 52; önceden her zaman ilk mum). Bu durumda yanıtta `variants_truncated: true` döner; aksi halde `false`. Alan her yanıtta (oturumlar dahil) vardır.

- `variants_truncated: true` iken sayımlar yalnızca o seçimle bulunmuştur; başka bir eşit tepe ya da dip seçilseydi sayımlar farklı olabilirdi. İstemci bunu "varyantlar kesildi" notuyla göstermelidir.
- Fiyat adımı kaba ve çok eşit fitilli verilerde (ör. 5 saniyelik mumlar) görülür; 1024'ü aşmayan verinin sonucu değişmez.

### Doğrulanamayan adaylar (1.14)

`POST /analyze` (ve `POST /analysis-jobs`) isteğinde `"include_unverified": true` gönderilirse yanıta ayrı bir liste eklenir: bütün fiyat kurallarını geçen, tek engeli R-FRC-3 olan adaylar (en az bir bacağın iç yapısı doğrulanamıyor). Alan yoksa ya da `false` ise yanıt 1.13 ile aynıdır (`api_schema_version` ve üç `null` alan dışında). Oturumlarda bu liste yoktur.

- **Bunlar sayım değildir** (R-DEC-2, R-DEC-2a, R-FRC-3). `ranked_counts`, `total_valid_counts`, `status`, puanlar ve sıra bayraktan bağımsızdır. İstemci bu adayları sayım gibi çizmemeli, "iç yapısı doğrulanamadı" diye ayrı göstermelidir. Aday kesin etiketle gösterilmez ve etiket kümesine kaydedilmez. Kullanıcı bir adayı seçtiğinde, bacakların `label` alanından soluk ve soru işaretli taslak etiket çizilebilir (ör. `W?`, `3?`); doğrulanamayan bacağa kesin 5'li ya da 3'lü etiketi konmaz.
- `unverified_counts` (1.15): adaylar sayımlarla aynı ölçütle sıralanır (R-DEC-5: fiyatla geçersizleşen sona; R-DEC-6: önce kapsam, sonra puan). Bu yüzden puanı daha yüksek bir aday daha aşağıda olabilir. Aynı ilk pivot, aynı son pivot ve aynı yapıdaki adaylardan bu sırada en çok ilk 3'ü kalır (Faz 52; önceden yalnızca ilki); ilk gelen en yüksek puanlı olmayabilir (ör. yüksek puanlısı fiyatla geçersizleşmişse). Kalanların ilk 10'u bu sırayla listelenir (`top_k`'dan bağımsız). `rank` yalnızca bu listeyi sıralar. `score` kılavuz puanıdır; `confidence` yoktur. `scale`, sınırların bulunduğu ölçektir. `invalidation`, `invalidated_by_price`, `possible_role` sayımlardaki anlamı taşır.
- Ana listede zaten bulunan yapı (aynı yapı, aynı pivotlar) burada tekrar edilmez. Aynı yapı ve pivotlar birden çok ölçekte bulunursa doğrulanamayan bacağı az olan kalır.
- `legs[]`: her bacak için `label`, `start_bar`, `end_bar`, `wanted` (`"motive"` = 5 gerekir, `"corrective"` = 3 gerekir), `verified`. Doğrulanmış bacakta `structure` doludur, neden alanları `null`'dır. Doğrulanamayan bacakta `structure` `null`'dır ve `reason`, `rule_id`, `message` nedenini söyler:

| `reason` | `rule_id` | Anlam |
| --- | --- | --- |
| `LEG_TOO_SHORT` | `R-FRC-4` | Bacak en ince zaman diliminde 4 mumdan kısa; üç alt dalga sığmaz. |
| `NO_INNER_PIVOT` | `R-FRC-4` | Hiçbir doğrulama ölçeğinde bacağın içinde pivot yok. |
| `OUTSIDE_BAR` | `R-PIV-6` | Pivotu olan ölçeklerde bacak hem tepe hem dip olan bir mumda başlıyor ya da bitiyor; mumun iç sırası bilinmiyor. |
| `INNER_COUNT_NOT_VERIFIED` | `R-FRC-3` (alt veride `R-PIV-3` olabilir) | İçinde pivot var, ama hiçbir ölçekte iç sayımı doğrulanmadı. |

- `unverified_leg_count`: doğrulanamayan bacak sayısı (en az 1).
- `verified_same_endpoints` (1.15): analizin geçerli sayımlarından biri (yalnızca gösterilen `top_k` değil, `total_valid_counts`'un hepsi) aynı ilk ve son pivottadır. Bir uyarıdır, aday listede kalır. İstemci bu adayı "aynı uçlarda doğrulanmış sayım var" notuyla göstermelidir.
- `total_unverified_counts` (1.15): bulunan (ilk pivot, son pivot, yapı) gruplarının sayısı; aday sayısı değildir (bir gruptan en çok 3 aday listelenir). `unverified_truncated: true` ise arama sınırına ulaşıldı (geniş aralıklar önce aranır, dar aralıklar aranmadı); toplam o zaman bir alt sınırdır.
- Aday sayısı yüksek olabilir (kısa bir seçimde yüzlerce). Liste sayım kalitesi için değil, "neden sayım yok" sorusu için bir tanı aracıdır.
- `count_id` bayrak `true` iken farklıdır (istek farklı); `false` iken 1.13 ile aynıdır.

### Yedek sayım (1.17, R-DEC-8)

Kurallara uyan hiç sayım yoksa (`ranked_counts` boşsa) yanıttaki `fallback_count`, yalnızca R-UC-5 yüzünden elenen sayımların en iyisini taşır. Oturumlarda, `POST /analyze`'da ve aralık analizinde aynıdır; istekte ayrı bir alan gerekmez. Uyan en az bir sayım varsa ya da elenen her sayım başka bir kuralı da bozuyorsa veya fiyatla geçersizleşmişse (R-DEC-5) alan `null`'dır.

- **Geçerli bir sayım değildir.** `status` `corrective_or_uncertain`, `total_valid_counts` 0 kalır; `near_misses`, `verified_substructures`, `unverified_counts` ve diğer alanlar değişmez. İstemci onu her zaman R-UC-5 uyarısıyla göstermeli ve **canlı oturumda takip edilen sayımın yerine koymamalıdır**. Sonraki mumda uyan bir sayım çıkarsa alan yine `null` olur.
- `count`: `ranked_counts[]` ögesiyle aynı alanlar (`tree`, `invalidation`, `in_progress`, …). `rank` hep 1, `tie_group` hep `null`, `invalidated_by_price` hep `false`'tur. Seçim R-DEC-6 sırasıyladır: önce kapsam, sonra puan. Fiyatla geçersizleşen aday yedek olmaz; yedek sonraki bir mumda geçersizleşirse yerine sıradaki aday gelir ya da alan `null` olur.
- `pivots`: `count.tree` içindeki her bar, sırayla. Bu pivotlar `pivots` ve `verification_pivots` listelerinde bulunmayabilir; çizim için bu liste yeter.
- `violations[]`: bütün R-UC-5 ihlalleri, en az bir tane.
  - `leg`: kökten bacağa etiketler (`["C"]`, `["C", "5"]`); `[]` = 5 dalgalı sayımın kendisi. Son bacağın ucu kökün de ucuysa ikisi ayrı ayrı yazılır.
  - `side`: `"start"` ya da `"end"`; `point`: o noktanın etiketi (`"0"` = ilk bacağın başlangıcı).
  - `bar`, `timestamp`, `price`: noktanın mumu ve fiyatı. `extreme_bar`, `extreme_timestamp`, `extreme_price`: gerçek ucun mumu (eşit fitilde en erken) ve fiyatı.
  - `interval`: `null` ise saatler analiz edilen mumlarındır. Doluysa bacak alt mumlarda doğrulanmıştır (R-FRC-5) ve iki saat de o zaman dilimindendir; `bar` ve `extreme_bar` yine analiz edilen mumlardır.
  - `message`: aynı bilgi, okunur metin (UTC ve UTC+3).
- Aralık analizinde otomatik N ve N = 9 birlikte değerlendirilir: ikisinden birinde baştan sona uyan sayım varsa alan `null`'dır; yoksa ikisinin adayları tek sırada yarışır. Bitişe varmayan geçerli sayımlar (`early_counts`) yedeği engellemez.

### `POST /sessions/{session_id}/close` (1.5)

Sekme kapanırken güvenilir tek istek `navigator.sendBeacon`'dır ve yalnızca `POST` gönderebilir; `DELETE` gönderemez. Bu uç nokta oturumu kapatır:
- Gövde gerekmez; gönderilirse (ör. `text/plain`) yok sayılır.
- Yanıt her zaman `204 No Content`: bilinmeyen ya da süresi dolmuş oturum da hata değildir (idempotent; beacon'ın yanıtını zaten kimse okumaz).
- `DELETE /sessions/{session_id}` aynen kalır (bilinmeyen oturumda `404 SESSION_NOT_FOUND`).

```js
window.addEventListener("pagehide", () => navigator.sendBeacon(`${API}/sessions/${id}/close`));
```

### Mum biçimi

- `timestamp`: mumun **açılış** zamanı, ISO 8601. Saat dilimi yoksa UTC kabul edilir.
- `open`, `high`, `low`, `close`, `volume` (≥ 0).
- `closed`: isteğe bağlı, varsayılan `true`. `false` ise mum reddedilir.
- Sunucu ayrıca `timestamp + interval` değerinin sunucu saatini geçmediğini denetler. Geçiyorsa mum henüz kapanmamıştır ve reddedilir.
- Mumlar sıralı ve boşluksuz olmalıdır: her mum bir öncekinden tam olarak `interval` sonra gelir.

### `POST /sessions`

`interval`: `<sayı><s|m|h|d|w>`, ör. `1m`, `5m`, `1h`, `4h`, `1d`, `1w`. Büyük/küçük harfe duyarlıdır; ay (`1M`) desteklenmez. `pivot_scale`: tam sayı ≥ 1 ya da `"auto"` (varsayılan; R-PIV-5, her analizde yeniden seçilir). İsteğe bağlı: `analysis_mode` (`recent` varsayılan, `full`), `max_depth` (1–4, varsayılan 2), `top_k` (1–10, varsayılan 3).

<!-- example: SessionCreateRequest -->
```json
{
  "symbol": "XRPUSDT",
  "interval": "5m",
  "pivot_scale": "auto",
  "top_k": 3,
  "candles": [
    {"timestamp": "2026-12-01T12:30:00Z", "open": 0.9554, "high": 0.9568, "low": 0.9553, "close": 0.9559, "volume": 139171.3},
    {"timestamp": "2026-12-01T12:35:00Z", "open": 0.9559, "high": 0.9569, "low": 0.9557, "close": 0.9563, "volume": 125291.5}
  ]
}
```

Yanıt (`201 Created`):

<!-- example: SessionOut -->
```json
{
  "api_schema_version": "1.18",
  "session_id": "6f1c2d0a9b8e4f3a8c7d6e5f4a3b2c1d",
  "symbol": "XRPUSDT",
  "interval": "5m",
  "pivot_scale": "auto",
  "analysis_mode": "recent",
  "candle_count": 2,
  "last_timestamp": "2026-12-01T12:35:00Z",
  "expires_at": "2026-12-01T13:10:02Z",
  "structure_changed": true
}
```

`structure_changed` (1.5): bir sonraki `GET /sessions/{id}/analysis` yapıyı yeniden kuracak mı? `true`: oturumun **son analizinden** bu yana yeni bir pivot onaylandı, taban ölçek N değişti ya da henüz analiz yok (açılışta her zaman `true`); sonraki analiz tam analizdir (p50 ~2 sn; paylaşılan önbellekte varsa daha kısa). `false`: sonraki analiz yalnızca fiyata bağlı kısmı (R-DEC-5 geçersizleşmesi, `end_provisional`, `in_progress`) günceller ve hızlıdır. Karşılaştırma son eklemeyle değil son analizle yapılır: arada analiz istenmezse değişiklik analiz edilene kadar `true` kalır. İstemci `true` görünce "hesaplanıyor" göstergesini açabilir; `false` iken kuyruğu kendi mumlarıyla güncelleyip analizi ertelemesi de mümkündür (sayımlar, sıralama ve R-DEC-5 alanları yine de fiyata göre değişebilir).

### `POST /sessions/{session_id}/candles`

<!-- example: CandlesAppendRequest -->
```json
{
  "candles": [
    {"timestamp": "2026-12-01T12:40:00Z", "open": 0.9563, "high": 0.9571, "low": 0.9560, "close": 0.9570, "volume": 98012.0, "closed": true}
  ]
}
```

Yanıt: `SessionOut` (`candle_count` artmış). Partide tek bir mum bile reddedilirse hiçbiri eklenmez.

**Yeniden gönderim idempotenttir (1.5).** İstek sunucuda başarılı olup yanıt istemciye ulaşmadıysa (zaman aşımı, ağ kopması) istemci aynı partiyi yeniden gönderebilir:
- Oturumda zaten olan, aynı `timestamp` ve aynı OHLCV'li mum `200` ile kabul edilir, eklenmez.
- Karışık parti (önce oturumda zaten olan aynı mumlar, sonra yeniler): aynılar atlanır, yeniler eklenir.
- Aynı `timestamp`, farklı değer: `409 DUPLICATE_TIMESTAMP`.
- Parti yine tek bir dizi olarak denetlenir ve atomiktir: tek bir mum bile reddedilirse (farklı değerli yineleme, sıra, boşluk, kapanmamış ya da geçersiz mum) hiçbir şey eklenmez. Mum sınırı (`SESSION_CANDLE_LIMIT`) yalnızca yeni mumları sayar.

### `GET /sessions/{session_id}/analysis`

Yanıt `POST /analyze` ile aynı şemadadır (`AnalyzeResponse`).

#### Sorgu parametreleri

| Parametre | Varsayılan | Uç noktalar | Anlam |
| --- | --- | --- | --- |
| `include_candles` | `true` | `GET /sessions/{session_id}/analysis`, `POST /analyze` | `false`: yanıtta `candles: []`. Diğer her alan `true` ile birebir aynıdır. |

`include_candles=false` neden alanı atmıyor da boş liste döndürüyor:
- Yanıt şeması değişmez. `candles` zorunlu bir liste olarak kalır; tipli istemciler (ör. TypeScript arayüzü) değişmeden çalışır, parametreyi hiç göndermeyen istemci hiçbir fark görmez.
- Boş liste yalnızca istemci açıkça istediğinde gelir. Bar numaraları (`tree`, `pivots`, `in_progress`) her zaman sunucunun gördüğü mum dizisindeki sıradır; istemci bu diziyi zaten tutar (oturuma kendisi göndermiştir).
- Sunucuda saklanan analiz (`GET /counts/{count_id}`) ve oturumun önbelleği her zaman mumların tamamını içerir; parametre yalnızca bu yanıtı küçültür. `count_id` parametreden bağımsızdır.

Boyut (XRP 5m, 1000 mum, N=10, 3 sayım, sıkıştırmasız JSON, şema 1.5): `true` 172 737 bayt, `false` 61 984 bayt (−%64).

Grafik için önemli alanlar:

- `ranked_counts[]`: sıralı sayımlar (`rank` 1 en iyisi). Her birinde:
  - `tree`: etiketli dalga ağacı. Bar numaraları `candles` dizisindeki sıradır. Kompleks düzeltmelerin `structure` değeri (1.8, R-WXY-1): `double_zigzag`, `double_combo` (çocuklar W-X-Y), `triple_zigzag`, `triple_combo` (W-X-Y-XX-Z). Eski `wxy` ve `wxyxz` değerleri artık dönmez.
  - `invalidation`: geçersizleşme seviyesi ve kural kimliği.
  - `invalidated_by_price`: R-DEC-5'e göre fiyat bu seviyeyi zaten geçmişse `true`; bu sayım sona sıralanır.
  - `end_provisional`: R-DEC-5 geçici bitiş; son dalga açıktır ("5?", "C?" gibi çizilir).
  - `possible_role` (1.8, R-DIA-8): `"diagonal_wave_1"` ya da `null`. Dolu ise kök `triple_zigzag` ya da `triple_combo`'dur, fiyat onun bitişini sonradan aynı yönde aşmıştır ve arada karşı yönde en az bir pivot oluşmuştur. Bu sayım düzeltme değildir: 3-3-3-3-3 diyagonalin olası 1. dalgasıdır. İstemci onu düzeltme olarak göstermemeli, "olası diyagonal 1. dalgası" olarak işaretlemelidir; 2–5. dalgalar dönmez. `structure` değişmez, `end_provisional` bu sayımda `false`'tur (`overshoot_extreme` da `null`). Arada pivot yoksa alan `null` kalır ve R-DEC-5 geçici bitişi geçerlidir. Yalnızca `analysis_mode: "recent"` iken dolabilir; sıralamayı etkilemez. 1.13'ten beri üçüncü değer `"triangle_4bx"` (R-TRI-2): yalnızca aralık analizinde, kökü `triangle` olan sayımda; olası 4, B ya da X dalgası. Bu değer `end_provisional`'ı değiştirmez.
  - `harmony_ratio` (1.16, G-HRM-1): geometrik uyum oranı, 0 ile 1 arası sayı ya da `null`. Bir düzeltme (her ikinci bacak) üst zaman diliminde şu durumda görünür sayılır: iki ucunun mumları arasında en az bir tam mum vardır ya da derinliği, sayımı kapsayan mumların ortanca boyu kadardır. Oran = ilk kaybolan düzeltmenin zaman dilimi / son kaybolanın zaman dilimi; 1 = düzeltmeler birlikte kaybolur. **Yalnızca bilgidir:** sıraya, puana ve elemeye girmez. İkiden az düzeltmede (3 bacaklı yapılar), `timeframe` bilinmiyorsa ya da daha büyük zaman dilimi yoksa `null`.
  - `tie_group`: aynı pivotlara ve aynı puanlara sahip sayımların ortak kimliği.
- `ranked_counts[].in_progress`: sayım sonundan son muma kadar süren kuyruk. Kesikli ve etiketsiz çizilir.
  - `tentative_extreme`: bu kuyruğun henüz onaylanmamış ucu, yani bir sonraki pivotun adayı. Sayımın son pivotunun karşı türündedir: H'den sonra en düşük low, L'den sonra en yüksek high. Eşit fiyatta en erken bar seçilir. Sonraki bar yoksa `null`.
  - `overshoot_extreme` (1.4): yalnızca `end_provisional: true` iken dolu, aksi halde `null`. Sayımın son pivotundan sonra **sayım yönündeki** en uç fiyattır: son pivot H ise en yüksek high, L ise en düşük low. Eşit fiyatta en erken bar seçilir. Fiyatın son pivotu ne kadar aştığını gösterir (açık son dalganın şimdiye kadarki ucu).
  - İki alanın biçimi aynıdır: `bar`, `timestamp`, `price`, `kind`, `rule_id` (`R-DEC-5`). İkisi de yalnızca bilgidir: pivot değildir, etiketlenmez, sayıma girmez, sıralamayı etkilemez.
- `status`: `counted` ya da `corrective_or_uncertain`. İkincisinde sayım yoktur ve `near_misses` en iyi reddedilen adayları kuralları ile açıklar; bunlar sayım olarak çizilmez. `fallback_count` (1.17) dolu ise uyarıyla gösterilecek yedek sayımdır.
- `pivots`, `verification_pivots`, `pivot_scale`, `pivot_scale_auto`, `diagnostics`.
  - **Garanti (1.5):** `ranked_counts[].tree` içindeki (tüm alt düğümler dahil) her `pivot_indices` barı `pivots` ya da `verification_pivots` içinde bulunur. İstemci `include_candles=false` ile de her ağaç pivotunun fiyatını ve türünü (`H`/`L`) bu iki listeden okuyabilir. Testle sınanır: sentetik veri ve XRP 5m üzerinde artımlı oynatmanın her adımında (`tests/test_incremental_analysis.py`, `tests/test_incremental_real_xrp.py`).
- `candles`: analiz edilen mumların tamamı (sunucunun gördüğü haliyle). `include_candles=false` ise `[]`.
- `candle_count`, `first_timestamp`, `last_timestamp` (1.5): analiz edilen mum dizisinin uzunluğu ve ilk/son mumun açılış zamanı (UTC). `include_candles`'tan bağımsızdır; `/analyze` ve oturum analizinde aynıdır. Bar n, bu dizinin n'inci mumudur (0'dan). İstemci her analizde kendi kopyasıyla eşlemeyi doğrulayabilir: `candle_count` ve `last_timestamp`, mum ekleme yanıtındaki (`SessionOut`) değerlerle aynıdır.

Kısaltılmış örnek: gerçek bir yanıttan alındı (XRPUSDT 5m, 1000 mum, `pivot_scale` 10, `GET /sessions/{id}/analysis?include_candles=false`). `pivots`, `ranked_counts` ve `tree.children` kısaltıldı: listeden yalnızca #3 sayım gösteriliyor (1.16). #3 sayım bar 960'taki L (0,761) pivotunda bitiyor. Fiyat sonra bu dibin altına indi, bu yüzden `end_provisional: true`. `overshoot_extreme` en düşük low'u gösteriyor (bar 991, 0,6461). `tentative_extreme` ise sonraki pivot adayı olan en yüksek high'ı gösteriyor (bar 967, 0,7828). `candles` boş olsa da `candle_count`, `first_timestamp` ve `last_timestamp` analiz edilen 1000 mumu tanımlıyor.

<!-- example-partial: AnalyzeResponse -->
```json
{
  "api_schema_version": "1.18",
  "count_id": "bfe273a86747ae17",
  "symbol": "XRPUSDT",
  "timeframe": "5m",
  "analysis_mode": "recent",
  "pivot_scale": 10,
  "pivot_scale_auto": false,
  "status": "counted",
  "fallback_label": null,
  "tentative": false,
  "total_valid_counts": 13,
  "pivots": [
    {"index": 960, "timestamp": "2026-12-04T20:30:00Z", "price": 0.761, "kind": "L", "scale": 20, "tie_group": null}
  ],
  "ranked_counts": [
    {
      "rank": 3,
      "confidence": 0.4939448929607627,
      "score_breakdown": {"total": 0.4939448929607627, "fibonacci": 0.5, "alternation": 0.5, "time_ratio": 0.6303360244312426, "diagonal_overlap": 1.0, "diagonal_shape": 0.3333333333333333},
      "invalidation": {"price": 0.9446, "rule_id": "R-DIA-6", "reason": "Break beyond Wave 1 origin (0.9446) invalidates diagonal count"},
      "tree": {
        "degree": 0, "label": "root", "structure": "diagonal",
        "start_pivot_index": 280, "end_pivot_index": 960,
        "pivot_indices": [280, 360, 386, 418, 447, 960],
        "rules_used": ["R-MEAS-1", "R-MEAS-2", "R-DIA-1", "R-DIA-2", "R-DIA-3", "R-DIA-4", "R-DIA-5", "R-DIA-6", "R-DIA-7", "R-DIA-9"],
        "tentative": false, "verified": true, "verification_scale": 20, "verified_scale": 20,
        "diagonal_variant": "diagonal_333",
        "children": []
      },
      "in_progress": {
        "start_bar": 960, "end_bar": 999, "direction": "down",
        "start_price": 0.761, "current_price": 0.7349, "rule_id": "R-DEC-5",
        "tentative_extreme": {"bar": 967, "timestamp": "2026-12-04T21:05:00Z", "price": 0.7828, "kind": "H", "rule_id": "R-DEC-5"},
        "overshoot_extreme": {"bar": 991, "timestamp": "2026-12-04T23:05:00Z", "price": 0.6461, "kind": "L", "rule_id": "R-DEC-5"}
      },
      "invalidated_by_price": false,
      "verified_ratio": 0.6153846153846154,
      "out_of_budget": 20,
      "tie_group": null,
      "end_provisional": true,
      "possible_role": null,
      "harmony_ratio": 1.0
    }
  ],
  "near_misses": [],
  "near_misses_truncated": false,
  "near_misses_truncated_reason": null,
  "variants_truncated": false,
  "candles": [],
  "candle_count": 1000,
  "first_timestamp": "2026-12-01T12:30:00Z",
  "last_timestamp": "2026-12-04T23:45:00Z",
  "lower_warnings": []
}
```

## Hatalar

Oturum hataları tek biçimdedir. `issues[].index`, gönderilen `candles` (alt mum hatasında `lower_candles`) dizisindeki konumdur (oturumdaki bar numarası değildir). `POST /analyze`'ın alt zaman dilimi hataları (`LOWER_*`) da bu biçimdedir (`issues: []`).

<!-- example: SessionErrorDetail -->
```json
{
  "detail": {
    "code": "MISSING_CANDLE",
    "message": "candles do not continue the session",
    "issues": [
      {"code": "MISSING_CANDLE", "index": 0, "message": "missing candle gap of 0:10:00 (expected 0:05:00, ~1 missing bar(s)) between 2026-12-01T12:35:00+00:00 and 2026-12-01T12:45:00+00:00"}
    ]
  }
}
```

| Kod | HTTP | Anlam ve istemcinin yapacağı |
| --- | --- | --- |
| `INVALID_INTERVAL` | 422 | `interval` biçimi geçersiz. |
| `CANDLE_NOT_CLOSED` | 422 | Mum `closed: false` ya da `timestamp + interval` sunucu saatinden sonra. Mum kapanınca gönder. |
| `INVALID_CANDLE` | 422 | OHLC tutarsız (`high < max(open, close)`, negatif fiyat ya da hacim, sonlu olmayan değer). |
| `SESSION_CANDLE_LIMIT` | 422 | Oturumdaki mum sayısı üst sınırı aşar. Yeni oturumu daha kısa bir geçmişle aç. |
| `OUT_OF_ORDER` | 409 | Mum, oturumdaki son mumdan önce ve oturumdaki bir mumun yinelemesi değil (ör. oturumun ilk mumundan önce), ya da parti kendi içinde sırasız. |
| `DUPLICATE_TIMESTAMP` | 409 | Aynı `timestamp` farklı değerlerle (oturumdaki mumdan ya da partide iki kez). Aynı değerli yineleme hata değildir (`200`). Oturumu yeniden aç. |
| `MISSING_CANDLE` | 409 | Arada eksik mum var. Eksikleri sırayla gönder ya da oturumu yeniden aç. |
| `IRREGULAR_INTERVAL` | 409 | Mum aralığı `interval`'dan kısa. |
| `SESSION_NOT_FOUND` | 404 | Oturum yok ya da süresi doldu. Yeniden aç. |
| `SESSION_LIMIT_REACHED` | 429 | Sunucudaki oturum sayısı dolu. Kullanılmayan oturumları sil ya da bekle. |
| `LOWER_INTERVAL_INVALID` | 422 | (1.6, R-FRC-5) `lower_candles` var ama `lower_interval` yok, aralık biçimi geçersiz ya da oturum `lower_interval`'sız açılmış. `POST /analyze`'da analiz edilen `timeframe` da gereklidir. |
| `LOWER_INTERVAL_NOT_DIVISOR` | 422 | (1.6) `lower_interval`, analiz edilen aralığın ondan küçük tam böleni değil. |
| `LOWER_CANDLES_MISALIGNED` | 422 | (1.6) Bir alt mum üst mumun alt ızgarasında değil ya da üst mumun sınırını aşıyor. |
| `LOWER_CANDLES_INCONSISTENT` | 422 | (1.6; 1.7'den beri 1 tick'e kadar fark uyarıdır, `lower_warnings`) Bir üst mumun `high`/`low` değeri alt mumlarının uç değerinden 1 tick'ten fazla farklı. Aynı kaynaktan yeniden çek. |

Şema doğrulaması (eksik alan, `pivot_scale: 0`, boş `candles` listesi gibi) FastAPI'nin standart `422` biçimiyle döner: `detail` bir listedir ve `code` alanı yoktur.

## Sürümleme

- Yanıt şeması sürümü: `api_schema_version` = `1.18`. Sürüm `büyük.küçük` iki tam sayıdır: `1.10`, `1.9`'dan sonradır; metin ya da ondalık sayı olarak karşılaştırılmaz. Aynı değer OpenAPI `info.version` alanındadır (`GET /openapi.json`) ve `GET /health` yanıtındadır.
- Yeni alan eklemek küçük sürüm artışıdır. İstemci bilmediği alanları yok saymalıdır.
  - 1.2 → 1.3: `in_progress.tentative_extreme`.
  - 1.3 → 1.4: `in_progress.overshoot_extreme` ve isteğe bağlı `include_candles` sorgu parametresi (varsayılan `true`; göndermeyen istemci için yanıt değişmez).
  - 1.4 → 1.5: `AnalyzeResponse.candle_count` / `first_timestamp` / `last_timestamp`, `SessionOut.structure_changed`, `POST /sessions/{session_id}/close`; aynı değerli mumun yeniden gönderimi `409` yerine `200` (idempotent; yalnızca daha önce hata olan bir durumu kabul eder); ağaç pivotlarının `pivots` ∪ `verification_pivots` içinde bulunması sözleşmede garanti.
  - 1.5 → 1.6: isteğe bağlı `lower_candles` / `lower_interval` (`POST /analyze`, `POST /sessions`, `POST /sessions/{session_id}/candles`; R-FRC-5), ağaç düğümünde isteğe bağlı `verified_timeframe` / `lower_subwave_count`, `LOWER_*` hata kodları, `HealthResponse.version` / `api_schema_version`, `POST /labels/check` (isteğe bağlı `lower_candles_csv`, yanıtta `short_leg_min_candles`). Alt veri göndermeyen istemci için yanıt değişmez (`api_schema_version` dışında).
  - 1.6 → 1.7: alt mum tutarlılığında 1 tick tolerans (veri tutarlılık denetimi, kural değil); `AnalyzeResponse.lower_warnings` (`LowerWarningOut`, kod `LOWER_CANDLES_TICK`); `POST /labels/check`'te `LBL-LOWER-TICK` uyarısı. Daha önce `422` olan 1 tick'lik farklar artık kabul edilir; alt veri göndermeyen istemci için yanıta yalnızca `"lower_warnings": []` eklenir.
  - 1.7 → 1.8 (kural seti v2, Faz 31): `ranked_counts[].possible_role` (R-DIA-8); ağaç düğümünde isteğe bağlı `triangle_ended` (R-CMB-4); `score_breakdown.diagonal_shape` (G-DIA-2: ağaçtaki diyagonallerin genişlemeyen payı, diyagonal yoksa 1). `score_breakdown.diagonal_overlap` kullanımdan kalktı: örtüşme artık kuraldır (R-DIA-7), alan 2.0'a kadar hep `1.0` döner. `structure` değerlerinden `wxy` ve `wxyxz` kalktı; yerlerine `double_zigzag`, `double_combo`, `triple_zigzag`, `triple_combo` geldi (R-WXY-1). Yapı adına göre davranan istemci bu dört adı tanımalıdır. Kurallar değiştiği için aynı mumların sayımları ve sırası da değişebilir.
  - 1.8 → 1.9 (iç içe etiket, Faz 32): `LabelCheckResponse.legs[]` (`LabelCheckLegOut`: bacak kaynağı `label`/`engine`, `inner_count_id`, `verified`, `audit`, `base_scale`); etiket formatı v2.3'ün iç sayımları `POST /labels/check`'te özyinelemeli denetlenir ve üst bacağı belirler; yeni içe aktarma kodları `LBL-INNER-ENDS`, `LBL-INNER-DEGREE`, `LBL-INNER-DEGREE-UNKNOWN` (uyarı), `LBL-INNER-DUPLICATE`, `LBL-INNER-STRUCTURE`; `LBL-ALIGN` kalktı. Analiz uç noktalarının (`/analyze`, `/sessions`) yanıtı değişmez (`api_schema_version` dışında).
  - 1.9 → 1.10 (serbest etiket ve çoklu zaman dilimi, Faz 33): `LabelCheckResponse.counts[]` (`LabelCheckCountOut`, `LabelCheckPivotOut`: sayım başına `interval`, pivot başına çizilen ve normalize nokta); istekte isteğe bağlı `candles_csvs`; `severity`'ye `info` eklendi ve `LBL-PRICE` hatadan `info`'ya indi; yeni hata kodları `LBL-INTERVAL`, `LBL-INNER-INTERVAL`; yeni uyarı `LBL-BEYOND-LAST` (son mumun ötesindeki pivot artık `LBL-TIME` hatası değil, sayım atlanır); `LBL-INNER-ENDS` zaman aralığıyla karşılaştırır. v2.4 alanları taşımayan ve fiyatları fitilde olan bir dosyanın bulguları değişmez. Analiz uç noktalarının yanıtı değişmez (`api_schema_version` dışında).
  - 1.10 → 1.11 (kullanıcıya güvenen etiket denetimi, Faz 35): `POST /labels/check` iç sayımı olmayan bacağın iç yapısını varsayılan olarak aramaz; `legs[].source`'a `"user"` eklendi. İstekte isteğe bağlı `strict` (varsayılan `false`; `true` = 1.10'un denetimi), yanıtta `strict` ve `leg_summary` (`LabelCheckLegSummaryOut`). Varsayılan istekte daha az `R-*` uyarısı gelir ve `"engine"` kaynağı görülmez; hata kodları ve `ok` değişmez. Analiz uç noktalarının yanıtı değişmez (`api_schema_version` dışında).
  - 1.11 → 1.12 (Faz 35 kapanışı): `POST /labels/check`'te `LBL-SHORT-LEG` hatadan uyarıya indi, `ok`'u artık etkilemez; yeni uyarı kodu `LBL-PIVOT-SCALE`. İkisi de `strict`'ten bağımsızdır. Alanlar ve analiz uç noktalarının yanıtı değişmez (`api_schema_version` dışında).
  - 1.12 → 1.13 (aralık analizi, Faz 36): `POST /analyze` ve `POST /analysis-jobs` isteğinde isteğe bağlı `selection`, yanıtta `AnalyzeResponse.selection` (`SelectionOut`; `selection` gönderilmediyse `null`); `possible_role` değeri `"triangle_4bx"` (yalnızca aralık analizinde); hata kodları `SELECTION_INVALID`, `SELECTION_TOO_SHORT`. `POST /labels/check` kökteki üçgen etiketini artık R-TRI-2 ihlali saymaz. `selection` göndermeyen istemcinin ve oturumların sayımları değişmez.
  - 1.13 → 1.14 (doğrulanamayan adaylar, Faz 37): `POST /analyze` ve `POST /analysis-jobs` isteğinde isteğe bağlı `include_unverified` (varsayılan `false`); yanıtta `unverified_counts` (`UnverifiedCountOut`, `UnverifiedLegOut`), `total_unverified_counts`, `unverified_truncated`. Alan gönderilmezse üçü `null`'dır; diğer her alan, sayımlar, puanlar ve sıra değişmez.
  - 1.14 → 1.15 (eşit fitil varyant sınırı ve unverified listesi, Faz 38): yanıtta her zaman `variants_truncated` (R-PIV-2: bir sayım ölçeğinde eşit fitil seçeneklerinin çarpımı 1024'ü aşarsa her grubun ilk mumu alınır ve alan `true` olur; aksi halde `false`). `unverified_counts[]` her (ilk pivot, son pivot, yapı) için yalnızca en iyi adayı taşır, en çok 10; `total_unverified_counts` bu grupların sayısıdır; adaylarda `verified_same_endpoints` (aynı uçlarda doğrulanmış sayım var; uyarı, filtre değil). 1024 seçeneği aşmayan isteklerin sayımları, puanları ve sırası değişmez.
  - 1.15 → 1.16 (onaylanan kurallar, Faz 47): yeni alan `ranked_counts[].harmony_ratio` (G-HRM-1, yalnızca bilgi). Eski alanların adı ve biçimi değişmez, ama kurallar değiştiği için sayımlar değişebilir: R-UC-5 (5 dalgalı bacak uçta başlar ve biter) bütün analizlerde ve oturumlarda geçerlidir, `rejected_by_rule` ve `near_misses[].violations[]` `R-UC-5` taşıyabilir; aralık analizi, `pivot_scale` verilmediyse, otomatik N'ye ek olarak N = 9 ile de yapılır (R-PIV-5). `POST /labels/check`'te yeni hata kodu `R-UC-5`: `ok` `false` olur, çizim kaydedilmez.
  - 1.16 → 1.17 (yedek sayım, Faz 48): yeni alan `AnalyzeResponse.fallback_count` (`FallbackCountOut`, `WaveEndViolationOut`; R-DEC-8). Yalnızca uyan sayım yokken dolabilir, aksi halde `null`. Eski alanların hiçbiri değişmez. Sayımı olmayan mumlarda analiz daha uzun sürer (ikinci arama).
  - 1.17, Faz 52 (sürüm değişmedi, alan eklenmedi): `unverified_counts` bir gruptan en çok 3 aday taşır; 1024 eşit fitil seçeneği aşılınca mum iç yapıya göre seçilir. 1024'ü aşmayan isteklerde `unverified_counts` dışındaki her alan aynıdır.
  - 1.17 → 1.18 (baştan sona aralık analizi, Faz 53): yeni alanlar `range_ends` (`RangeEndsOut`, `RangeEndOut`), `early_counts`, `total_early_counts`, `range_message`. **Aralık analizinde `selection` ve bar numaraları artık kullanılan aralığa göredir;** uç kayarsa seçilen mumlarla eşleşmez, istemci güncellenmelidir. Listeler yalnızca gerçek başlangıçtan başlayan sayımları taşır. `selection` göndermeyen isteklerde ve oturumlarda yalnızca yeni alanlar varsayılan değerleriyle eklenir.
- Alan kaldırmak ya da bir alanın anlamını değiştirmek büyük sürüm artışıdır (2.0).
- Oturum uç noktaları (`/sessions`) 1.3 ile eklendi.

## Planlanmayan istekler

crypto-chart isteklerinden (`docs/elliottlens_requests.md`, crypto-chart reposu) 1–5 şema 1.5 ile, 8 (`/health` sürümü) ve 9 (`POST /labels/check`) şema 1.6 ile karşılandı. 10 (alt zaman dilimi CSV'si) etiket formatı sözleşmesindedir (`docs/contracts/label_format.md`). Aşağıdakiler **planlanmadı**:

- **6. Derece önerisi** (ağaç düğümlerinde Minor, Minute… gibi Elliott derecesi): planlanmadı. Kural belgesi (`docs/elliott_rules.md`) dereceyi zaman dilimine ya da `pivot_scale`'a bağlayan bir kural tanımlamıyor; ElliottLens kimliği olmayan kural uydurmaz. Ağaçtaki `degree` göreli kalır (0 = kök, her alt seviye +1). Mutlak derece adı istemcinin seçimidir (crypto-chart'ın kullanıcı seçimi ve "alt dalga bir alt derece" yaklaşımı bununla tutarlıdır).
- **7. Aylık aralık (`1M`)**: planlanmadı. Aylık mumun süresi sabit değildir (28–31 gün); oturumun sıra denetimi (`MISSING_CANDLE`, `IRREGULAR_INTERVAL`) ve kapanış denetimi (`timestamp + interval` ≤ sunucu saati) sabit bir `interval` süresine dayanır. `1M` desteği takvim aritmetiği gerektirir ve analiz kalitesine katkısı (aylık grafikte az mum) bu değişikliği şu an gerekçelendirmiyor. `interval` biçimi değişmez: `1M` `422 INVALID_INTERVAL` ile reddedilir; `1w` ve daha kısa aralıklar desteklenir.

## Yapılandırma (sunucu ortam değişkenleri)

| Değişken | Varsayılan | Anlam |
| --- | --- | --- |
| `ELLIOTTLENS_SESSION_TTL_SECONDS` | `1800` | Erişilmeyen oturumun silinme süresi (sn). |
| `ELLIOTTLENS_MAX_SESSIONS` | `32` | Eş zamanlı oturum üst sınırı. |
| `ELLIOTTLENS_SESSION_MAX_CANDLES` | `5000` | Oturum başına mum üst sınırı. |
| `ELLIOTTLENS_CACHE_MAX_MB` | `256` | Oturumlar arası paylaşılan yapı önbelleğinin bellek sınırı (MB, tahmini). |
| `ELLIOTTLENS_CORS_ORIGINS` | `*` | İzinli CORS kökenleri, virgülle ayrılmış. |

### CORS

Varsayılan `*`, her kökenden çağrıya izin verir; geliştirme için uygundur. Üretimde crypto-chart'ın kökenini açıkça yazın:

```
ELLIOTTLENS_CORS_ORIGINS=https://chart.example.com,http://localhost:5173
```

Çerez ve kimlik bilgisi kullanılmaz (`allow_credentials=false`). Tüm yöntemlere ve başlıklara izin verilir.
