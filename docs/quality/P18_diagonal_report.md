# P18.2 Diyagonal birleştirmesi: sıralama etkisi (XRP 5m, `data/xrpusdt_5m.csv`)

Önce: P18.1 commit'i (`04c9c47`), sonra: P18.2. Her iki veri `scripts/run_summary.py` ile üretildi
(`docs/quality/P18_diagonal_before.json`, `docs/quality/P18_diagonal_after.json`; recent, derinlik 2).
Kural: R-DIA-2 (tek yapı `diagonal`), R-DIA-3 (`diagonal_535` / `diagonal_333`), R-DIA-5 (1, 5, A, C; 3 değil).

## Özet

| N | geçerli sayım (önce → sonra) | #1 önce | #1 sonra | #1 tie_group (önce → sonra) | ilk 10'da tie_group'lu sayım (önce → sonra) |
|---|---|---|---|---|---|
| 10 | 139 → 93 | impulse 99-360-386-572-619-960 (1. dalga leading_diagonal) | impulse 99-360-386-572-619-960 (1. dalga diagonal) | 1 → — | 10 → 2 |
| 15 | 17 → 15 | flat 41-181-234-846 (1. dalga corrective) | flat 41-181-234-846 (1. dalga corrective) | 1 → 1 | 10 → 8 |
| 20 | 67 → 42 | impulse 99-360-386-572-682-960 (1. dalga leading_diagonal) | impulse 99-360-386-572-682-960 (1. dalga diagonal) | 1 → — | 10 → 2 |

## N=10: ilk 10

| sıra | önce: yapı | pivotlar | 1. dalga | puan | tie_group | sonra: yapı | pivotlar | 1. dalga | puan | tie_group |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | impulse | 99-360-386-572-619-960 | leading_diagonal | 0.5742 | 1 | impulse | 99-360-386-572-619-960 | diagonal | 0.5742 | — |
| 2 | impulse | 99-360-386-572-619-960 | ending_diagonal | 0.5742 | 1 | impulse | 99-360-385-572-619-960 | diagonal | 0.5718 | — |
| 3 | impulse | 99-360-385-572-619-960 | leading_diagonal | 0.5718 | 3 | diagonal | 99-360-386-572-619-960 | diagonal | 0.5464 | — |
| 4 | impulse | 99-360-385-572-619-960 | ending_diagonal | 0.5718 | 3 | diagonal | 99-360-385-572-619-960 | diagonal | 0.544 | — |
| 5 | leading_diagonal | 99-360-386-572-619-960 | leading_diagonal | 0.5464 | 5 | impulse | 99-360-386-572-682-960 | diagonal | 0.5339 | — |
| 6 | leading_diagonal | 99-360-386-572-619-960 | ending_diagonal | 0.5464 | 5 | impulse | 99-360-385-572-682-960 | diagonal | 0.533 | — |
| 7 | leading_diagonal | 99-360-385-572-619-960 | leading_diagonal | 0.544 | 7 | diagonal | 99-360-386-572-682-960 | diagonal | 0.5062 | — |
| 8 | leading_diagonal | 99-360-385-572-619-960 | ending_diagonal | 0.544 | 7 | diagonal | 99-360-385-572-682-960 | diagonal | 0.5053 | — |
| 9 | impulse | 99-360-386-572-682-960 | leading_diagonal | 0.5339 | 9 | impulse | 99-360-447-516-619-960 | diagonal | 0.4743 | 9 |
| 10 | impulse | 99-360-386-572-682-960 | ending_diagonal | 0.5339 | 9 | impulse | 99-360-447-516-619-960 | diagonal | 0.4743 | 9 |

## N=15: ilk 10

| sıra | önce: yapı | pivotlar | 1. dalga | puan | tie_group | sonra: yapı | pivotlar | 1. dalga | puan | tie_group |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | flat | 41-181-234-846 | corrective | 0.5797 | 1 | flat | 41-181-234-846 | corrective | 0.5797 | 1 |
| 2 | flat | 41-181-234-846 | corrective | 0.5797 | 1 | flat | 41-181-234-846 | corrective | 0.5797 | 1 |
| 3 | zigzag | 234-658-727-960 | leading_diagonal | 0.7492 | 3 | flat | 41-181-234-846 | corrective | 0.5242 | 3 |
| 4 | zigzag | 234-658-727-960 | leading_diagonal | 0.7492 | 3 | flat | 41-181-234-846 | corrective | 0.5242 | 3 |
| 5 | zigzag | 280-658-727-960 | leading_diagonal | 0.7634 | 5 | zigzag | 234-658-727-960 | diagonal | 0.7492 | 5 |
| 6 | zigzag | 280-658-727-960 | leading_diagonal | 0.7634 | 5 | zigzag | 234-658-727-960 | diagonal | 0.7492 | 5 |
| 7 | leading_diagonal | 280-360-386-418-447-960 | corrective | 0.6378 | 7 | zigzag | 280-658-727-960 | diagonal | 0.7634 | 7 |
| 8 | ending_diagonal | 280-360-386-418-447-960 | corrective | 0.6378 | 7 | zigzag | 280-658-727-960 | diagonal | 0.7634 | 7 |
| 9 | leading_diagonal | 280-360-385-418-447-960 | corrective | 0.6374 | 9 | diagonal | 280-360-386-418-447-960 | corrective | 0.6378 | — |
| 10 | ending_diagonal | 280-360-385-418-447-960 | corrective | 0.6374 | 9 | diagonal | 280-360-385-418-447-960 | corrective | 0.6374 | — |

## N=20: ilk 10

| sıra | önce: yapı | pivotlar | 1. dalga | puan | tie_group | sonra: yapı | pivotlar | 1. dalga | puan | tie_group |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | impulse | 99-360-386-572-682-960 | leading_diagonal | 0.5339 | 1 | impulse | 99-360-386-572-682-960 | diagonal | 0.5339 | — |
| 2 | impulse | 99-360-386-572-682-960 | ending_diagonal | 0.5339 | 1 | impulse | 99-360-385-572-682-960 | diagonal | 0.533 | — |
| 3 | impulse | 99-360-385-572-682-960 | leading_diagonal | 0.533 | 3 | diagonal | 99-360-386-572-682-960 | diagonal | 0.5062 | — |
| 4 | impulse | 99-360-385-572-682-960 | ending_diagonal | 0.533 | 3 | diagonal | 99-360-385-572-682-960 | diagonal | 0.5053 | — |
| 5 | leading_diagonal | 99-360-386-572-682-960 | leading_diagonal | 0.5062 | 5 | zigzag | 99-572-682-846 | diagonal | 0.7628 | 5 |
| 6 | leading_diagonal | 99-360-386-572-682-960 | ending_diagonal | 0.5062 | 5 | zigzag | 99-572-682-846 | diagonal | 0.7628 | 5 |
| 7 | leading_diagonal | 99-360-385-572-682-960 | leading_diagonal | 0.5053 | 7 | diagonal | 234-326-385-846-876-960 | corrective | 0.6006 | — |
| 8 | leading_diagonal | 99-360-385-572-682-960 | ending_diagonal | 0.5053 | 7 | diagonal | 234-326-386-846-876-960 | corrective | 0.6002 | — |
| 9 | zigzag | 99-572-682-846 | leading_diagonal | 0.7628 | 9 | impulse | 234-360-386-572-682-960 | diagonal | 0.4923 | — |
| 10 | zigzag | 99-572-682-846 | leading_diagonal | 0.7628 | 9 | impulse | 234-360-385-572-682-960 | diagonal | 0.4918 | — |

## Yorum

- 1. dalga öncü/bitiş eşitliği kalktı: önce N=10 ve N=20'de #1–#2, #3–#4, … çiftleri aynı pivot ve puanla yalnızca 1. dalganın `leading_diagonal`/`ending_diagonal` adıyla ayrışıyordu (tie_group 1, 3, 5, …). Sonra her çift tek sayım: N=10 ilk 8 ve N=20 ilk 4 sayımda tie_group yok (N=20 #5–#6 zigzag 99-572-682-846 çifti gerçek eşitlik olarak kalır).
- #1 değişmedi (N=10: impulse 99-360-386-572-619-960; N=20: impulse 99-360-386-572-682-960); yalnızca eşi kayboldu. Puanlar aynı: birleştirme hiçbir puan bileşenini değiştirmedi (G-DIA-1 her diyagonal düğüme aynen uygulanır).
- Geçerli sayım sayısı ikizler birleştiği için düştü: N=10 139 → 93, N=15 17 → 15, N=20 67 → 42.
- Kalan tie_group'lar gerçek eşitlikler: aynı pivotlarda farklı alt yapı ağaçları (ör. N=15 flat 41-181-234-846 çiftleri, N=10 #9/#10 impulse 99-360-447-516-619-960), diyagonal adlandırmasından kaynaklanmıyor.
