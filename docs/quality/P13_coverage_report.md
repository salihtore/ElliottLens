# P13 Kapsam deneyi raporu

Üretici: `scripts/coverage_report.py`. Kurallar: R-FRC-4 (ince doğrulama ölçekleri), R-DEC-2 (near-miss yalnızca açıklama; sayım değildir), R-DEC-6 (kapsam önce).

Veri: `xrpusdt_5m.csv`, 1000 mum.

## 1) İnce doğrulama (P13.1) öncesi / sonrası

Sayım seviyeleri (N, 2N, 4N) ve pivotları iki koşuda birebir aynıdır; ince ölçekler (R-FRC-4: N/2, N/4, en az 2) yalnızca bacak doğrulamasında kullanılır.

| N | koşu | sayım ölçeği pivotları | ince ölçek pivotları | geçerli sayım | #1 yapı / kapsam | #1 verified_ratio (derinlik) | süre |
|---|---|---|---|---|---|---|---|
| 10 | önce | 10: 54, 20: 30, 40: 12 | — | 9 | leading_diagonal 234–960 (726 bar) | 8/33 = 0.24 (d1: 5/5; d2: 3/15; d3: 0/13) | 3.6 sn |
| 10 | sonra | 10: 54, 20: 30, 40: 12 | 2: 219, 5: 103 | 127 | impulse 99–960 (861 bar) | 15/56 = 0.27 (d1: 5/5; d2: 10/21; d3: 0/30) | 10.5 sn |
| 15 | önce | 15: 37, 30: 16, 60: 8 | — | 0 | — | — | 1.3 sn |
| 15 | sonra | 15: 37, 30: 16, 60: 8 | 3: 147, 7: 88 | 0 | — | — | 2.9 sn |

## 2) Global tepe (bar 99, high 0.9621) → son pivot

Her sayım ölçeğinde, tepe bu ölçeğin pivotuysa, tepeden ölçeğin son pivotuna kadar olan aralık `full` modda (ince doğrulama açık) ayrıştırıldı.

| N | ölçek | aralık | pivot | geçerli sayım | #1 yapı / kapsam |
|---|---|---|---|---|---|
| 10 | 10 | 99–967 | 47 | 0 | — |
| 10 | 20 | 99–960 | 27 | 24 | impulse 99–960 |
| 10 | 40 | 99–876 | 12 | 0 | — |
| 15 | 15 | 99–967 | 32 | 0 | — |
| 15 | 30 | 99–876 | 14 | 0 | — |
| 15 | 60 | 99–619 | 8 | 0 | — |

### Bar 99 near-miss (N=10; tepeden başlayan, ihlali olan en iyi 3 aday)

| # | yapı | ölçek | pivotlar | ihlal | ihlaller (kural @ bacak) |
|---|---|---|---|---|---|
| 1 | zigzag | 40 | 99-572-619-876 | 1 | R-FRC-3 @ C |
| 2 | zigzag | 40 | 99-572-682-876 | 1 | R-FRC-3 @ C |
| 3 | impulse | 40 | 99-181-385-572-619-876 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |

### Bar 99 near-miss (N=15; tepeden başlayan, ihlali olan en iyi 3 aday)

| # | yapı | ölçek | pivotlar | ihlal | ihlaller (kural @ bacak) |
|---|---|---|---|---|---|
| 1 | leading_diagonal | 30 | 99-326-385-572-682-876 | 1 | R-FRC-3 @ 5 |
| 2 | leading_diagonal | 30 | 99-326-447-572-682-876 | 1 | R-FRC-3 @ 5 |
| 3 | ending_diagonal | 30 | 99-326-385-572-682-876 | 1 | R-FRC-3 @ 5 |

Not: near-miss araması ölçek başına en çok 24 pivotluk aralıklarda yapılır; daha uzun aralıklar üst ölçekte daha az pivotla taranır.

## 3) Yeni #1 sayımın fraktal denetimi (N=10)

| derinlik | etiket | yapı | pivotlar | doğrulama ölçeği | check_wave_fractal | kendi geçersizleşmesi |
|---|---|---|---|---|---|---|
| 0 | root | impulse | 99-360-386-572-619-960 | 20 | geçti | geçti |
| 1 | 1 | leading_diagonal | 99-227-280-326-340-360 | 20 | geçti | geçti |
| 2 | 1 | corrective | 99-181-194-227 | 20 | geçti | geçti |
| 2 | 2 | corrective | 227-234-266-280 | 20 | geçti | geçti |
| 2 | 3 | corrective | 280-308-316-326 | 10 | geçti | geçti |
| 2 | 4 | corrective | 326-332-336-340 | 5 | geçti | geçti |
| 2 | 5 | corrective | 340-345-350-360 | 5 | geçti | geçti |
| 1 | 2 | corrective | 360-374-379-386 | 5 | geçti | geçti |
| 1 | 3 | impulse | 386-418-447-516-528-572 | 20 | geçti | geçti |
| 1 | 4 | corrective | 572-600-606-619 | 10 | geçti | geçti |
| 1 | 5 | ending_diagonal | 619-658-727-846-876-960 | 20 | geçti | geçti |
| 2 | 1 | corrective | 619-647-649-658 | 2 | geçti | geçti |
| 2 | 2 | corrective | 658-682-717-727 | 20 | geçti | geçti |
| 2 | 3 | corrective | 727-786-793-846 | 20 | geçti | geçti |
| 2 | 4 | corrective | 846-863-875-876 | 10 | geçti | geçti |
| 2 | 5 | corrective | 876-901-909-960 | 10 | geçti | geçti |

Tüm düğümler geçti: evet. Kök sınırları sayım ölçeği pivotları: evet. Ağaçta kullanılan ince ölçek pivotları: 12.

## 4) Recent analizde sayım yoksa gösterilen near-miss

### N=10: 127 geçerli sayım

Sayım var; near-miss gösterilmez.

### N=15: 0 geçerli sayım

| # | yapı | ölçek | pivotlar | ihlal | ihlaller (kural @ bacak) |
|---|---|---|---|---|---|
| 1 | leading_diagonal | 30 | 41-70-234-326-385-876 | 1 | R-FRC-3 @ 5 |
| 2 | leading_diagonal | 30 | 41-70-234-326-447-876 | 1 | R-FRC-3 @ 5 |
| 3 | leading_diagonal | 30 | 41-70-234-418-447-876 | 1 | R-FRC-3 @ 5 |

