# P31.6 — Kural seti v2'nin altın sayımlara etkisi

`scripts/rules_impact.py` üretir; elle düzenlenmez. İki taraf da aynı etiketlerden (`data/labels_snapshots/P31`) ve aynı ölçümle çıkar. Eski taraf `tests/data/gold_old_rules_P31.json`: `3aba7a7` commit'inin kopyasında `--record` ile üretildi.

## Özet

- Geçerli altın sayım: eski 0/9, yeni 0/9.
- Bacakların iç yapısına bakmadan, yalnızca etiketin fiyatlarıyla ihlalsiz: eski 9/9, yeni 9/9.
- İhlal listesi değişen sayım: 0 (yok).

## Sayım başına

Sıra: aracın sayımı bulduğu en iyi sıra, `full / recent` (birebir ya da ±2 mum; oto N, 10, 15, 20 ve N_label içinde). `—`: hiçbir N'de bulunmuyor. Parantez içi bacaktır.

| Sayım | Yapı | Eski | Yeni | Eski sıra | Yeni sıra | Yeni kurallarla ihlal |
|---|---|---|---|---|---|---|
| AVAX 1h 2100Z c1 | flat | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (A), R-FRC-3 (B), R-FRC-3 (C) |
| SOL 15m 1330Z c1 | diagonal | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (4) |
| SOL 1m 1545Z c1 | diagonal | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (1), R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOL 1m 1545Z c2 | diagonal | geçersiz | geçersiz | — / — | — / — | R-DIA-3, R-FRC-3 (4), R-FRC-3 (5) |
| SOL 1m 1545Z c3 | diagonal | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (1), R-FRC-3 (4), R-FRC-3 (5) |
| SOL 1m 1830Z c1 | wxy | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (W), R-FRC-3 (Y) |
| SOL 5m 1535Z c1 | diagonal | geçersiz | geçersiz | — / — | — / — | R-DIA-3, R-FRC-3 (3), R-FRC-3 (4) |
| SOL 5m 1535Z c2 | diagonal | geçersiz | geçersiz | — / — | — / — | R-DIA-3, R-FRC-3 (3), R-FRC-3 (4) |
| SOL 5m 1535Z c3 | wxyxz | geçersiz | geçersiz | — / — | — / — | R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W), R-WXY-2 (Y) |

## Değişimi yapan kural

| Sayım | Geçerlilik | Kalkan ihlal | Yeni ihlal | Yeni ihlalin mesajı |
|---|---|---|---|---|
| — | — | — | — | — |

Doğrulanan yapısı değişen bacaklar:

| Sayım | Bacak | Eski | Yeni |
|---|---|---|---|
| SOL 5m 1535Z c2 | 1 | impulse/diagonal | impulse |

## Aracın bulduğu geçerli sayım sayısı

Altın sayımın mumlarında, N başına eski → yeni. Yalnızca değişen satırlar.

| Sayım | N | full | recent |
|---|---|---|---|
| SOL 15m 1330Z c1 | 10 | 0 → 0 | 0 → 1 |
| SOL 1m 1545Z c1 | 10 | 0 → 0 | 16 → 8 |
| SOL 1m 1545Z c2 | 10 | 0 → 0 | 16 → 8 |
| SOL 1m 1545Z c3 | 10 | 0 → 0 | 16 → 8 |
| SOL 5m 1535Z c1 | oto | 14 → 4 | 97 → 25 |
| SOL 5m 1535Z c1 | 10 | 0 → 0 | 28 → 11 |
| SOL 5m 1535Z c1 | 15 | 0 → 0 | 4 → 5 |
| SOL 5m 1535Z c1 | 20 | 0 → 0 | 0 → 2 |
| SOL 5m 1535Z c1 | N_label | 0 → 0 | 33 → 16 |
| SOL 5m 1535Z c2 | oto | 14 → 4 | 97 → 25 |
| SOL 5m 1535Z c2 | 10 | 0 → 0 | 28 → 11 |
| SOL 5m 1535Z c2 | 15 | 0 → 0 | 4 → 5 |
| SOL 5m 1535Z c2 | 20 | 0 → 0 | 0 → 2 |
| SOL 5m 1535Z c3 | oto | 14 → 4 | 97 → 25 |
| SOL 5m 1535Z c3 | 10 | 0 → 0 | 28 → 11 |
| SOL 5m 1535Z c3 | 15 | 0 → 0 | 4 → 5 |
| SOL 5m 1535Z c3 | 20 | 0 → 0 | 0 → 2 |
| SOL 5m 1535Z c3 | N_label | 0 → 0 | 35 → 17 |

## Koşul sabitleme ve öneriler

- Yeni koşul `data/labels_snapshots/P31`; manifest `tests/data/labels_snapshot_P31.json`.
- `tests/gold/baseline.json` yeniden yazılmadı. `data/labels` sıralarının hepsi eskiden de boştu; regresyon testi yeni kurallarla geçiyor. Yeniden yazmak insan kararıdır.
- Dondurulmuş P18, P19, P28 ve P30 raporları değişmedi. Yeniden üretim testleri dondurulmuş metni `tests/data/rule_changes_P31.json`'daki satırlarla karşılaştırır.
- Öneri: bir sonraki kural değişikliğinde bu satır listesi büyütülmesin. O zaman P18, P19, P28 ve P30'un yeniden üretim testleri kaldırılsın, yerlerine yeni kurallarla tek bir rapor konsun. Eski raporların değişmediğini `tests/test_frozen_reports.py` zaten sınıyor.
