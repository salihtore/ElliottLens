# PR taslağı — `feat/p20-live-analysis` → `main`

**Başlık:** Canlı analiz servisi (P20) ve canlı API v1.4 (P22)

## Özet
ElliottLens'i crypto-chart'a canlı analiz servisi olarak bağlar. İstemci yalnızca kapanmış mumları gönderir; ElliottLens veri çekmez. Yeni mum yeni bir pivot onaylatmıyorsa analiz artımlı yapılır ve sonuç her adımda tam analizle birebir aynıdır. Kural belgesi (`docs/elliott_rules.md`) değişmedi.

- **P20** (onaylı, raporlar donduruldu): oturum API'si, artımlı hesap, `tentative_extreme`, süreç boyu yapı önbelleği, tekrar oynatma raporu, API sözleşmesi ve CORS ayarı.
- **P22** (onay bekliyor): `overshoot_extreme`, `include_candles`, şema 1.4, `verify --full` ve daha kısa varsayılan verify.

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

### İç yapı
- `run_analysis` iki aşamaya ayrıldı: yalnız pivotlara bağlı yapısal aşama ve mumlara bağlı birleştirme aşaması.
- `IncrementalAnalyzer`, yapısal imza değişmedikçe yapıyı yeniden kullanır.
- Oturumlar arası LRU yapı önbelleği (`ELLIOTTLENS_CACHE_MAX_MB`).

### Geliştirme süreci
- `scripts/freeze_reports.py`: onaylı faz raporları sha256 ile dondurulur; bir test bunu zorunlu kılar.
- `scripts/verify.py --full`: `slow` testler dahil her şey; faz kapısında zorunlu. Varsayılan verify `slow` testleri hariç tutar. CI (`make verify`) her şeyi çalıştırır.
- `tests/conftest.py`: xdist loadfile dağıtımı, uzun dosyaları önce başlatır ve yalnızca boştaki işçiye yeni dosya verir.

## Doğrulama
- `scripts/verify.py --full`: 826 geçti, 0 atlandı, 71 sn.
- `scripts/verify.py`: 822 geçti (4 slow seçilmedi), 68–70 sn; arka plan yükü altındaki bir ölçümde 83 sn. P20 öncesi 70–76 sn, P20 sonunda 99–102 sn'ydi.
- Artımlı = tam (XRP 5m):
  - 300→1000 oynatmada 701/701 adım aynı (P20.5);
  - 950→1000 kısa oynatmada 51/51 adım aynı, yeni alanlar ve `include_candles=false` dahil (P22 kapısı).
- Yeni pivotsuz adım p50 56 ms, p95 98 ms. Yeni pivotlu adım (tam analiz) p50 ~2 sn, p95 ~5,5 sn.

## İnceleme için notlar
- Yanıt şeması yalnızca alan ekleyerek büyüdü. Parametre göndermeyen bir istemci için 1.2 yanıtının bütün alanları aynı anlamla duruyor.
- `include_candles=false` alanı atmıyor, boş liste döndürüyor. Gerekçesi sözleşmede.
- Dağıtım xdist'in iç API'sine dayanıyor (`pytest-xdist` 3.8.0). Sabitleme önerisi `docs/gates/P22.md` içinde.
- `scripts/live_replay.py` `--out` verilmeden çalıştırılırsa dondurulmuş P20 raporunun üzerine yazar. Bu PR'da düzeltilmedi (`docs/gates/P22.md`, madde 4).
- Kapsam dışı: web arayüzündeki tipler ve crypto-chart tarafındaki entegrasyon.

Kapı raporları: `docs/gates/P20.md`, `docs/gates/P22.md`. Ölçüm raporu: `docs/quality/P20_live_report.md`.
