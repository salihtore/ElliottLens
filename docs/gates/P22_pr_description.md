# PR taslağı — `feat/p20-live-analysis` → `main`

**Başlık:** Canlı analiz servisi (P20), canlı API v1.4 (P22) ve bakım (P23)

## Özet
ElliottLens'i crypto-chart'a canlı analiz servisi olarak bağlar. İstemci yalnızca kapanmış mumları gönderir; ElliottLens veri çekmez. Yeni mum yeni bir pivot onaylatmıyorsa analiz artımlı yapılır ve sonuç her adımda tam analizle birebir aynıdır. Kural belgesi (`docs/elliott_rules.md`) değişmedi.

- **P20** (onaylı, raporlar donduruldu): oturum API'si, artımlı hesap, `tentative_extreme`, süreç boyu yapı önbelleği, tekrar oynatma raporu, API sözleşmesi ve CORS ayarı.
- **P22** (onaylı, raporu donduruldu): `overshoot_extreme`, `include_candles`, şema 1.4, `verify --full` ve daha kısa varsayılan verify.
- **P23** (onay bekliyor): dondurulmuş raporlara yazma koruması, `pytest-xdist` sabitleme ve güvenli geri dönüş, `--full` kuralı, web tipleri şema 1.4.

## Değişiklikler

### API (şema 1.2 → 1.4; yalnızca alan ekleme)
- Oturum uç noktaları:
  - `POST /sessions`, `POST /sessions/{id}/candles`, `GET /sessions/{id}/analysis`, `DELETE /sessions/{id}`.
  - Kapanmamış, sırası bozuk ya da eksik mumlar kodlu hatayla reddedilir (10 hata kodu).
  - Sınırlar: TTL, oturum sayısı ve mum sayısı; hepsi ortam değişkeniyle ayarlanır.
- `ranked_counts[].in_progress` iki bilgi alanı aldı. İkisi de yalnızca bilgidir; etiketlenmez ve sıralamayı etkilemez (R-DEC-5):
  - `tentative_extreme` (1.3): bir sonraki pivot adayı.
  - `overshoot_extreme` (1.4): yalnızca `end_provisional` sayımda; fiyatın son pivotu sayım yönünde ne kadar aştığı.
- `include_candles` sorgu parametresi (1.4, varsayılan `true`): `false` iken `candles: []`. XRP 1000 mumda yanıt 172 636 → 61 883 bayt (−%64). Diğer alanlar birebir aynı.
- `ELLIOTTLENS_CORS_ORIGINS` (varsayılan `*`).
- Sözleşme: `docs/contracts/analysis_api.md`. Belge testle OpenAPI'ye, modellere ve hata kodlarına bağlıdır.

### Web (P23.4; UI değişikliği yok)
- `web/src/types.ts` şema 1.4'e getirildi: `tentative_extreme`, `overshoot_extreme`, `include_candles` sorgu tipi, oturum uç noktalarının istek/yanıt/hata tipleri, `API_SCHEMA_VERSION = "1.4"`.
- Bir Python testi TypeScript arayüzlerinin anahtarlarını pydantic modelleriyle karşılaştırır; tipler API'den sapamaz.

### İç yapı
- `run_analysis` iki aşamaya ayrıldı: yalnız pivotlara bağlı yapısal aşama ve mumlara bağlı birleştirme aşaması.
- `IncrementalAnalyzer`, yapısal imza değişmedikçe yapıyı yeniden kullanır.
- Oturumlar arası LRU yapı önbelleği (`ELLIOTTLENS_CACHE_MAX_MB`).

### Geliştirme süreci
- `scripts/freeze_reports.py`: onaylı faz raporları sha256 ile dondurulur; bir test bunu zorunlu kılar.
- `scripts/frozen_guard.py` (P23.1): dosya yazan her betik, dondurulmuş bir rapora yazmayı reddeder (çıkış 1). `scripts/live_replay.py`'de `--out` artık zorunlu (eski varsayılanı dondurulmuş P20 raporuydu).
- `scripts/verify.py --full`: `slow` testler dahil her şey; faz kapısında zorunlu. Varsayılan verify `slow` testleri hariç tutar. CI (`make verify`) her şeyi çalıştırır.
- `--full` kuralı (P23.3): canlı, artımlı ya da analiz hattına dokunan görevde commit'ten önce `--full` zorunlu. Yolların tek listesi `scripts/verify.py` > `FULL_VERIFY_PATHS`; bir test bu listeyi hattın gerçek içe aktarma grafiğine bağlar. Varsayılan verify, `main`'e göre değişen dosyalar bu yollardaysa uyarır.
- `tests/conftest.py`: xdist loadfile dağıtımı, uzun dosyaları önce başlatır ve yalnızca boştaki işçiye yeni dosya verir. `pytest-xdist>=3.6,<4` ile sabitlendi; beklenen iç API yoksa tek uyarı verip xdist'in kendi dağıtımına döner (P23.2).

## Doğrulama
- P23 kapısı (makine yükü altında, CPU ~%52):
  - `scripts/verify.py --full`: 884 geçti, 0 atlandı, 100–101 sn.
  - `scripts/verify.py`: 880 geçti (4 slow seçilmedi), 84–97 sn.
  - P22 kapısında boşa yakın makinede: `--full` 826 testte 71 sn, varsayılan 822 testte 68–70 sn. P23'ün 56 yeni testi toplam ~2 sn.
- Web: `npm test` 12/12, `npm run build` temiz, `npm run test:e2e` 15 geçti / 1 atlandı (yerel CSV isteyen, önceden var olan test).
- Artımlı = tam (XRP 5m):
  - 300→1000 oynatmada 701/701 adım aynı (P20.5);
  - 950→1000 kısa oynatmada 51/51 adım aynı, yeni alanlar ve `include_candles=false` dahil (P22 kapısı).
- Yeni pivotsuz adım p50 56 ms, p95 98 ms. Yeni pivotlu adım (tam analiz) p50 ~2 sn, p95 ~5,5 sn.

## İnceleme için notlar
- Yanıt şeması yalnızca alan ekleyerek büyüdü. Parametre göndermeyen bir istemci için 1.2 yanıtının bütün alanları aynı anlamla duruyor.
- `include_candles=false` alanı atmıyor, boş liste döndürüyor. Gerekçesi sözleşmede.
- `--full` uyarısı dal genelinde (`main`'e göre). Bu dalda her görevde çıkar (`docs/gates/P23.md`, madde 1).
- `FULL_VERIFY_PATHS` `labeling/`'i de kapsar, çünkü `api/models.py` onu içe aktarıyor (`docs/gates/P23.md`, madde 2).
- `scripts/live_replay.py --out -` raporu stdout'a yazar; zorunlu `--out` için açık bir stdout seçeneği.
- Kapsam dışı: crypto-chart tarafındaki entegrasyon; web arayüzü yeni alanları henüz göstermiyor (yalnızca tipler).

Kapı raporları: `docs/gates/P20.md`, `docs/gates/P22.md`, `docs/gates/P23.md`. Ölçüm raporu: `docs/quality/P20_live_report.md`.
