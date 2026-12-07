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
4. Grafik kapanınca ya da sembol/aralık değişince: `DELETE /sessions/{id}`; yeni sembol için yeni oturum aç.
5. `404 SESSION_NOT_FOUND` (süre doldu ya da sunucu yeniden başladı): 1. adıma dön.
6. `409` (sıra hatası, ör. bağlantı kopması sonrası eksik mum): oturumu silip mumların tamamıyla yeniden aç.

Analiz yeni mum yeni bir pivot onaylatmadığında hızlıdır (XRP 5m, 1000 muma kadar: p50 56 ms, p95 98 ms). Yeni pivot onaylanınca tam analiz çalışır (p50 ~2 sn, p95 ~5,5 sn; `docs/quality/P20_live_report.md`). İstemci analiz isteğini mum ekleme yanıtından sonra göndermeli ve bir istek sürerken yenisini başlatmamalıdır.

## Uç noktalar

| Yöntem | Yol | Açıklama |
| --- | --- | --- |
| `GET` | `/health` | Canlılık: `{"status": "ok"}` |
| `POST` | `/sessions` | Oturum aç: `201 Created`, gövde `SessionOut` |
| `POST` | `/sessions/{session_id}/candles` | Kapanmış mum ekle (hepsi ya da hiçbiri): `200`, gövde `SessionOut` |
| `GET` | `/sessions/{session_id}/analysis` | Güncel mumların analizi: `200`, gövde `AnalyzeResponse` |
| `DELETE` | `/sessions/{session_id}` | Oturumu kapat: `204 No Content` |

Her istek oturumun süresini yeniler (`expires_at`).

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
  "api_schema_version": "1.3",
  "session_id": "6f1c2d0a9b8e4f3a8c7d6e5f4a3b2c1d",
  "symbol": "XRPUSDT",
  "interval": "5m",
  "pivot_scale": "auto",
  "analysis_mode": "recent",
  "candle_count": 2,
  "last_timestamp": "2026-12-01T12:35:00Z",
  "expires_at": "2026-12-01T13:10:02Z"
}
```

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

### `GET /sessions/{session_id}/analysis`

Yanıt `POST /analyze` ile aynı şemadadır (`AnalyzeResponse`). Grafik için önemli alanlar:

- `ranked_counts[]`: sıralı sayımlar (`rank` 1 en iyisi). Her birinde:
  - `tree`: etiketli dalga ağacı. Bar numaraları `candles` dizisindeki sıradır.
  - `invalidation`: geçersizleşme seviyesi ve kural kimliği.
  - `invalidated_by_price`: R-DEC-5'e göre fiyat bu seviyeyi zaten geçmişse `true`; bu sayım sona sıralanır.
  - `end_provisional`: R-DEC-5 geçici bitiş; son dalga açıktır ("5?", "C?" gibi çizilir).
  - `tie_group`: aynı pivotlara ve aynı puanlara sahip sayımların ortak kimliği.
- `ranked_counts[].in_progress`: sayım sonundan son muma kadar süren kuyruk. Kesikli ve etiketsiz çizilir.
  - `tentative_extreme`: bu kuyruğun henüz onaylanmamış ucu. H başlangıçtan sonra en düşük low, L'den sonra en yüksek high. Yalnızca bilgidir: pivot değildir, sayıma girmez, sıralamayı etkilemez.
- `status`: `counted` ya da `corrective_or_uncertain`. İkincisinde sayım yoktur ve `near_misses` en iyi reddedilen adayları kuralları ile açıklar; bunlar sayım olarak çizilmez.
- `pivots`, `verification_pivots`, `pivot_scale`, `pivot_scale_auto`, `diagnostics`.
- `candles`: analiz edilen mumların tamamı (sunucunun gördüğü haliyle).

Kısaltılmış örnek (gerçek bir yanıttan; `tree.children` ve listeler kısaltıldı):

<!-- example-partial: AnalyzeResponse -->
```json
{
  "api_schema_version": "1.3",
  "count_id": "f216fe1021f11638",
  "symbol": "XRPUSDT",
  "timeframe": "5m",
  "analysis_mode": "recent",
  "pivot_scale": 4,
  "pivot_scale_auto": false,
  "status": "counted",
  "fallback_label": null,
  "tentative": false,
  "total_valid_counts": 6,
  "pivots": [
    {"index": 134, "timestamp": "2026-01-01T11:10:00Z", "price": 165.0, "kind": "H", "scale": 8, "tie_group": null}
  ],
  "ranked_counts": [
    {
      "rank": 1,
      "confidence": 0.7398,
      "score_breakdown": {"total": 0.7398, "fibonacci": 0.9036, "alternation": 0.12, "time_ratio": 1.0, "diagonal_overlap": 1.0},
      "invalidation": {"price": 100.0, "rule_id": "R-IMP-1", "reason": "Break beyond Wave 1 origin (100.0) invalidates impulse count"},
      "tree": {
        "degree": 0, "label": "root", "structure": "impulse",
        "start_pivot_index": 8, "end_pivot_index": 134,
        "pivot_indices": [8, 38, 56, 86, 104, 134],
        "rules_used": ["R-MEAS-1", "R-IMP-1", "R-IMP-2", "R-IMP-3", "R-IMP-4", "R-DIA-5"],
        "tentative": false, "verified": true, "verification_scale": 4, "verified_scale": 4,
        "diagonal_variant": null,
        "children": []
      },
      "in_progress": {
        "start_bar": 134, "end_bar": 142, "direction": "down",
        "start_price": 165.0, "current_price": 158.21875, "rule_id": "R-DEC-5",
        "tentative_extreme": {"bar": 142, "timestamp": "2026-01-01T11:50:00Z", "price": 158.0, "kind": "L", "rule_id": "R-DEC-5"}
      },
      "invalidated_by_price": false,
      "verified_ratio": 0.1923,
      "out_of_budget": 0,
      "tie_group": 1,
      "end_provisional": false
    }
  ],
  "near_misses": [],
  "candles": [
    {"timestamp": "2026-01-01T11:50:00Z", "open": 158.13125, "high": 158.30625, "low": 158.0, "close": 158.21875, "volume": 1000.0}
  ]
}
```

## Hatalar

Oturum hataları tek biçimdedir. `issues[].index`, gönderilen `candles` dizisindeki konumdur (oturumdaki bar numarası değildir).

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
| `OUT_OF_ORDER` | 409 | Mum, oturumdaki son mumdan önce. |
| `DUPLICATE_TIMESTAMP` | 409 | Mum zaten var (ör. aynı mum iki kez gönderildi). Atla. |
| `MISSING_CANDLE` | 409 | Arada eksik mum var. Eksikleri sırayla gönder ya da oturumu yeniden aç. |
| `IRREGULAR_INTERVAL` | 409 | Mum aralığı `interval`'dan kısa. |
| `SESSION_NOT_FOUND` | 404 | Oturum yok ya da süresi doldu. Yeniden aç. |
| `SESSION_LIMIT_REACHED` | 429 | Sunucudaki oturum sayısı dolu. Kullanılmayan oturumları sil ya da bekle. |

Şema doğrulaması (eksik alan, `pivot_scale: 0`, boş `candles` listesi gibi) FastAPI'nin standart `422` biçimiyle döner: `detail` bir listedir ve `code` alanı yoktur.

## Sürümleme

- Yanıt şeması sürümü: `api_schema_version` = `1.3`. Aynı değer OpenAPI `info.version` alanındadır (`GET /openapi.json`).
- Yeni alan eklemek küçük sürüm artışıdır (1.2 → 1.3: `in_progress.tentative_extreme`). İstemci bilmediği alanları yok saymalıdır.
- Alan kaldırmak ya da bir alanın anlamını değiştirmek büyük sürüm artışıdır (2.0).
- Oturum uç noktaları (`/sessions`) 1.3 ile eklendi.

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
