# P20 — Canlı analiz tekrar oynatma raporu

Kaynak: `data/xrpusdt_5m.csv` (1000 mum). Oturum ilk 300 mumla açıldı, kalan 700 mum tek tek eklendi; her adımda analiz okundu (`SessionStore`, süreç içi, HTTP yok). N: oto (R-PIV-5), top_k 10, recent.

Yeniden üretim: `scripts/live_replay.py --check-full --out docs/quality/P20_live_report.md`. Süreler makineye ve yüküne bağlıdır; sayımlar ve #1 değişimleri deterministiktir.

## Özet

| Ölçü | Değer |
| --- | --- |
| Adım (analiz) | 701 |
| Yeni pivotlu adım (yapı değişti) | 83 |
| Tam analiz (ayrıştırıcı çalıştı) | 82 |
| Önbellekten gelen yapı | 1 |
| Yeni pivotsuz adım (yalnız fiyat güncellemesi) | 618 |
| #1 sayım değişimi | 22 |
| Kullanılan N | 10, 11, 12, 13 |
| Hedef: yeni pivotsuz adım < 200 ms (p95) | karşılandı |

## Adım süresi

Mum ekleme + analiz okuma, milisaniye.

| Adım türü | Adet | p50 | p95 | en çok |
| --- | --- | --- | --- | --- |
| yeni pivotsuz | 618 | 56 | 98 | 238 |
| yeni pivotlu | 83 | 1957 | 5531 | 5829 |

İlk adım (oturum açılışı) yeni pivotlu sayılır.

## #1 sayım kararlılığı

#1 sayım 22 kez değişti (kimlik: yapı@pivot barları; `—` = sayım yok).

| Mum sayısı | Zaman (UTC) | Yeni pivot | Önceki #1 | Yeni #1 |
| --- | --- | --- | --- | --- |
| 351 | 2026-12-02T17:40:00Z | evet | `—` | `flat@41-70-99-326` |
| 373 | 2026-12-02T19:30:00Z | evet | `flat@41-70-99-326` | `flat@41-70-99-360` |
| 413 | 2026-12-02T22:50:00Z | evet | `flat@41-70-99-360` | `flat@41-70-99-326` |
| 443 | 2026-12-03T01:20:00Z | evet | `flat@41-70-99-326` | `diagonal@280-308-317-360-385-418` |
| 500 | 2026-12-03T06:05:00Z | evet | `diagonal@280-308-317-360-385-418` | `diagonal@234-308-340-418-432-441` |
| 513 | 2026-12-03T07:10:00Z | evet | `diagonal@234-308-340-418-432-441` | `diagonal@280-308-317-360-385-418` |
| 514 | 2026-12-03T07:15:00Z | evet | `diagonal@280-308-317-360-385-418` | `diagonal@280-326-340-418-447-501` |
| 527 | 2026-12-03T08:20:00Z | evet | `diagonal@280-326-340-418-447-501` | `diagonal@280-326-340-418-432-516` |
| 537 | 2026-12-03T09:10:00Z | evet | `diagonal@280-326-340-418-432-516` | `zigzag@99-360-447-516` |
| 565 | 2026-12-03T11:30:00Z | evet | `zigzag@99-360-447-516` | `zigzag@99-360-386-544` |
| 583 | 2026-12-03T13:00:00Z | evet | `zigzag@99-360-386-544` | `zigzag@99-360-386-572` |
| 617 | 2026-12-03T15:50:00Z | evet | `zigzag@99-360-386-572` | `zigzag@99-360-386-606` |
| 658 | 2026-12-03T19:15:00Z | evet | `zigzag@99-360-386-606` | `zigzag@99-360-386-647` |
| 669 | 2026-12-03T20:10:00Z | evet | `zigzag@99-360-386-647` | `zigzag@99-360-386-658` |
| 679 | 2026-12-03T21:00:00Z | evet | `zigzag@99-360-386-658` | `flat@41-181-234-658` |
| 728 | 2026-12-04T01:05:00Z | evet | `flat@41-181-234-658` | `zigzag@99-360-386-717` |
| 738 | 2026-12-04T01:55:00Z | evet | `zigzag@99-360-386-717` | `flat@41-181-234-717` |
| 807 | 2026-12-04T07:40:00Z | evet | `flat@41-181-234-717` | `zigzag@99-360-386-786` |
| 867 | 2026-12-04T12:40:00Z | evet | `zigzag@99-360-386-786` | `flat@41-181-234-846` |
| 951 | 2026-12-04T19:40:00Z | evet | `flat@41-181-234-846` | `impulse@99-360-386-572-619-930` |
| 971 | 2026-12-04T21:20:00Z | evet | `impulse@99-360-386-572-619-930` | `flat@41-181-234-846` |
| 981 | 2026-12-04T22:10:00Z | evet | `flat@41-181-234-846` | `impulse@99-360-386-572-619-960` |

## Artımlı = tam eşitliği

Her adımda oturum yanıtı aynı önekteki `run_analysis` yanıtıyla tamamen karşılaştırıldı (ilk 10, puanlar, tie_group dahil): 701/701 adım birebir aynı.
