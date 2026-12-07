# P14 Teşhis raporu

Veri: `xrpusdt_5m.csv`, 1000 mum. Üretim: `.venv312/Scripts/python.exe scripts/diagnosis_report.py`.

## 1) P14.1 Doğrulanamayan bacak teşhisi

N=15 near-miss adaylarında (recent ve global tepeden başlayan) R-FRC-3 ile elenen her bacak, kendi ölçeğinden en ince doğrulama ölçeğine kadar incelendi (R-FRC-4). Ayrıştırıcı bir bacağı, bacağın atomik olmadığı ilk ölçekte doğrular; daha ince ölçekler yalnızca açıklama içindir. Her ölçekte en iyi 3 alt sayım adayı tüm ihlalleriyle verilir. Kök bacağın kalan derinliği max_depth − 1 = 1.

Recent near-miss adayları (API ile aynı, en iyi 3):

1. flat 41-70-99-967 (ölçek 15) — doğrulanamayan: C (99→967)
2. impulse 99-360-385-572-682-967 (ölçek 15) — doğrulanamayan: 5 (682→967)
3. leading_diagonal 99-360-385-572-682-967 (ölçek 15) — doğrulanamayan: 5 (682→967)

Global tepeden (bar 99) başlayan near-miss adayları (en iyi 3):

1. impulse 99-360-385-572-682-967 (ölçek 15) — doğrulanamayan: 5 (682→967)
2. leading_diagonal 99-360-385-572-682-967 (ölçek 15) — doğrulanamayan: 5 (682→967)
3. zigzag 99-360-385-967 (ölçek 15) — doğrulanamayan: C (385→967)

P13 kapı raporundaki 5. bacaklar (ölçek 30, near-miss arama sınırı 24 iken) ayrıca incelenir.

### Bacak 682→876 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 2 | evet | alt sayım adayları denendi | hayır |
| 15 | 6 | hayır | alt sayım adayları denendi | hayır |
| 7 | 20 | hayır | alt sayım adayları denendi | hayır |
| 3 | 28 | hayır | alt sayım adayları denendi | hayır |

Ölçek 30, en iyi 0 alt sayım adayı:

(aday yok: 2 alt bacak ne 3/5'tir ne de 3/5 bacağa gruplanabilir)

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 682-717-793-876 | 2 | R-FRC-3 @ C; R-ZZ-1 @ A |
| 2 | flat | 682-717-793-876 | 2 | R-FRC-3 @ C; R-FLT-2 @ B |
| 3 | wxy | 682-717-793-876 | 2 | R-FRC-3 @ Y; R-WXY-2 @ W |

Ölçek 7, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 682-717-757-777-793-876 | 1 | R-FRC-3 @ 5 |
| 2 | zigzag | 682-748-757-876 | 1 | R-FRC-3 @ C |
| 3 | leading_diagonal | 682-717-757-777-793-876 | 2 | R-FRC-3 @ 5; R-DIA-3 @ tüm yapı |

Ölçek 3, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 682-717-751-765-780-876 | 1 | R-FRC-3 @ 5 |
| 2 | zigzag | 682-748-757-876 | 1 | R-FRC-3 @ C |
| 3 | impulse | 682-748-757-765-780-876 | 2 | R-FRC-3 @ 3; R-FRC-3 @ 5 |

### Kontrol: 682→846 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 1 | hayır | atomik (iç pivot yok) → bir alt ölçeğe inilir | hayır |
| 15 | 5 | evet | alt sayım adayları denendi | evet |
| 7 | 15 | hayır | alt sayım adayları denendi | evet |
| 3 | 23 | hayır | alt sayım adayları denendi | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 682-717-727-786-793-846 | 0 | — |
| 2 | impulse | 682-717-727-786-793-846 | 1 | R-IMP-3 @ 4 |
| 3 | leading_diagonal | 682-717-727-786-793-846 | 1 | R-DIA-3 @ tüm yapı |

Ölçek 7, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 682-717-757-786-817-846 | 0 | — |
| 2 | leading_diagonal | 682-717-757-786-817-846 | 1 | R-DIA-3 @ tüm yapı |
| 3 | ending_diagonal | 682-748-757-786-817-846 | 1 | R-DIA-2 @ 1 |

Ölçek 3, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 682-717-751-816-822-846 | 1 | R-FRC-3 @ 3 |
| 2 | ending_diagonal | 682-717-793-816-822-846 | 1 | R-FRC-3 @ 2 |
| 3 | ending_diagonal | 682-777-793-816-822-846 | 1 | R-FRC-3 @ 1 |

### Bacak 385→876 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 8 | evet | alt sayım adayları denendi | hayır |
| 15 | 14 | hayır | alt sayım adayları denendi | hayır |
| 7 | 42 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | 64 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |

Ölçek 30, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-418-447-572-682-876 | 1 | R-FRC-3 @ 5 |
| 2 | leading_diagonal | 385-418-447-572-682-876 | 2 | R-FRC-3 @ 5; R-DIA-3 @ tüm yapı |
| 3 | ending_diagonal | 385-418-447-572-619-876 | 2 | R-FRC-3 @ 5; R-DIA-4 @ 4 |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-418-447-572-682-876 | 1 | R-FRC-3 @ 5 |
| 2 | ending_diagonal | 385-516-619-658-727-876 | 1 | R-FRC-3 @ 5 |
| 3 | ending_diagonal | 385-516-619-717-793-876 | 1 | R-FRC-3 @ 5 |

### Kontrol: 385→846 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 7 | evet | alt sayım adayları denendi | hayır |
| 15 | 13 | hayır | alt sayım adayları denendi | evet |
| 7 | 37 | hayır | alt sayım adayları denendi | hayır |
| 3 | 59 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |

Ölçek 30, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-418-447-572-619-846 | 1 | R-DIA-4 @ 4 |
| 2 | ending_diagonal | 385-418-447-572-682-846 | 1 | R-DIA-2 @ 5 |
| 3 | zigzag | 385-572-682-846 | 1 | R-ZZ-1 @ A |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-516-619-658-727-846 | 0 | — |
| 2 | zigzag | 385-572-682-846 | 0 | — |
| 3 | leading_diagonal | 385-516-619-658-727-846 | 1 | R-DIA-3 @ tüm yapı |

Ölçek 7, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | impulse | 385-441-474-777-793-846 | 1 | R-FRC-3 @ 3 |
| 2 | ending_diagonal | 385-418-447-501-528-846 | 1 | R-FRC-3 @ 5 |
| 3 | ending_diagonal | 385-418-447-786-817-846 | 1 | R-FRC-3 @ 3 |

### Bacak 682→967 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 8 | evet | alt sayım adayları denendi | hayır |
| 7 | 28 | hayır | alt sayım adayları denendi | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 682-717-793-967 | 2 | R-FRC-3 @ C; R-ZZ-1 @ A |
| 2 | zigzag | 682-786-876-967 | 2 | R-FRC-3 @ C; R-ZZ-1 @ A |
| 3 | zigzag | 682-846-876-967 | 2 | R-FRC-3 @ B; R-FRC-3 @ C |

Ölçek 7, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 682-748-757-967 | 1 | R-FRC-3 @ C |
| 2 | impulse | 682-689-727-786-817-967 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |
| 3 | impulse | 682-748-757-816-839-967 | 2 | R-FRC-3 @ 3; R-FRC-3 @ 5 |

### Kontrol: 682→960 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 7 | evet | alt sayım adayları denendi | hayır |
| 7 | 27 | hayır | alt sayım adayları denendi | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 682-717-727-960 | 2 | R-FRC-3 @ B; R-ZZ-1 @ A |
| 2 | zigzag | 682-717-793-960 | 2 | R-ZZ-1 @ A; R-ZZ-1 @ C |
| 3 | zigzag | 682-786-876-960 | 2 | R-FRC-3 @ C; R-ZZ-1 @ A |

Ölçek 7, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 682-748-757-960 | 1 | R-FRC-3 @ C |
| 2 | impulse | 682-689-727-786-817-960 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |
| 3 | impulse | 682-748-757-816-839-960 | 2 | R-FRC-3 @ 3; R-FRC-3 @ 5 |

### Bacak 385→967 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 16 | evet | alt sayım adayları denendi | hayır |
| 7 | 50 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-418-447-572-682-967 | 1 | R-FRC-3 @ 5 |
| 2 | ending_diagonal | 385-516-619-658-727-967 | 1 | R-FRC-3 @ 5 |
| 3 | zigzag | 385-572-682-967 | 1 | R-FRC-3 @ C |

### Kontrol: 385→960 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 15 | evet | alt sayım adayları denendi | hayır |
| 7 | 49 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 385-418-447-572-682-960 | 1 | R-FRC-3 @ 5 |
| 2 | ending_diagonal | 385-418-447-572-793-960 | 1 | R-FRC-3 @ 4 |
| 3 | ending_diagonal | 385-418-447-717-793-960 | 1 | R-FRC-3 @ 3 |

### Bacak 99→967 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 30 | evet | alt sayım adayları denendi | hayır |
| 7 | 74 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | impulse | 99-326-385-572-682-967 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |
| 2 | impulse | 99-360-385-572-682-967 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |
| 3 | impulse | 99-360-447-516-619-967 | 2 | R-FRC-3 @ 1; R-FRC-3 @ 5 |

### Kontrol: 99→960 (ölçek 15)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 15 | 29 | evet | alt sayım adayları denendi | hayır |
| 7 | 73 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | — | hayır | R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz | hayır |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 99-123-170-717-793-960 | 1 | R-FRC-3 @ 3 |
| 2 | ending_diagonal | 99-161-194-717-793-960 | 1 | R-FRC-3 @ 3 |
| 3 | zigzag | 99-658-727-960 | 1 | R-FRC-3 @ A |

Süre: 5.7 sn

## 2) P14.2 Near-miss: tekilleştirme, arama sınırı 24 → 40, süre bütçesi

Aynı yapı + bar aralığına sahip adaylar (iç pivot varyantları) tek adayda birleştirilir; en az ihlalli olan kalır, `varyant` birleşen aday sayısıdır. Süre bütçesi 15 sn; aşılırsa kısmi sonuç ve `truncated: true` döner.

| arama sınırı | truncated | # | yapı | ölçek | pivotlar | varyant | ihlaller | süre |
|---|---|---|---|---|---|---|---|---|
| 24 | hayır | 1 | leading_diagonal | 30 | 41-70-234-326-385-876 | 43 | R-FRC-3 @ 5 | 0.9 sn |
| 24 | hayır | 2 | ending_diagonal | 30 | 41-70-234-326-385-876 | 43 | R-FRC-3 @ 5 | 0.9 sn |
| 24 | hayır | 3 | flat | 30 | 41-70-99-876 | 11 | R-FRC-3 @ C | 0.9 sn |
| 40 | hayır | 1 | flat | 15 | 41-70-99-967 | 65 | R-FRC-3 @ C | 3.6 sn |
| 40 | hayır | 2 | impulse | 15 | 99-360-385-572-682-967 | 990 | R-FRC-3 @ 5 | 3.6 sn |
| 40 | hayır | 3 | leading_diagonal | 15 | 99-360-385-572-682-967 | 990 | R-FRC-3 @ 5 | 3.6 sn |

## 3) P14.3 verified_ratio: bütçe dışı yapraklar paydadan çıktı

Önce (P11.4): doğrulanmış / tüm bacaklar. Sonra (P14.3): doğrulanmış / denenen bacaklar; iç pivotu hâlâ bir ölçekte bulunan (R-PIV-6 engeli olmadan) ama ağacın derinlik bütçesinde (max_depth) hiç denenmemiş yapraklar `out_of_budget` olarak ayrı sayılır. `doğrulanamadı` = denenip başarısız (R-FRC-4 taban derece veya R-PIV-6). `recent`, max_depth=2, ilk 10 sayım.

| N | sıra | #1 yapı / aralık | önce | out_of_budget | doğrulanamadı | sonra | derinlik (doğrulanmış/toplam, bütçe dışı) |
|---|---|---|---|---|---|---|---|
| 10 | 1 | impulse 99–960 | 15/56 = 0.27 | 26 | 15 | 15/30 = 0.50 | d1: 5/5, 0; d2: 10/21, 8; d3: 0/30, 18 |
| 10 | ilk 10 ort. | — | 0.27 | 25.4 | — | 0.49 | — |
| 15 | — | sayım yok | — | — | — | — | — |

## 4) P14.4 Sıralama incelemesi (N=10 recent)

Sıralama anahtarı (R-DEC-5, R-DEC-6, P5.5): 1) son fiyatla geçersizleşmemiş olan önce, 2) kapsam (bar) büyük olan önce, 3) puan (toplam, sonra Fibonacci, alternasyon, süre), 4) eşitlikte deterministik yapı anahtarı (kök yapı önceliği, pivotlar, alt yapılar). Tüm sayımlar ihlalsizdir: geçersiz aday sayım listesine hiç girmez (R-DEC-2).

Toplam 127 sayım, kök aralığı + yapıya göre 21 grup.

| grup | kök aralığı | yapı | sayım | en iyi sıra | kapsam (bar) | en iyi puan | R-DEC-5 geçersiz |
|---|---|---|---|---|---|---|---|
| 1 | 99–960 | impulse | 12 | 1 | 861 | 0.5890 | 0 |
| 2 | 99–960 | leading_diagonal | 12 | 3 | 861 | 0.5890 | 0 |
| 3 | 234–960 | zigzag | 4 | 25 | 726 | 0.7990 | 0 |
| 4 | 234–960 | leading_diagonal | 14 | 29 | 726 | 0.6208 | 0 |
| 5 | 234–960 | ending_diagonal | 2 | 30 | 726 | 0.6208 | 0 |
| 6 | 234–960 | impulse | 12 | 33 | 726 | 0.5131 | 0 |
| 7 | 280–960 | zigzag | 6 | 57 | 680 | 0.8210 | 0 |
| 8 | 280–960 | leading_diagonal | 10 | 63 | 680 | 0.5903 | 0 |
| 9 | 280–960 | ending_diagonal | 10 | 64 | 680 | 0.5903 | 0 |
| 10 | 340–960 | zigzag | 10 | 83 | 620 | 0.8215 | 0 |
| 11 | 340–960 | leading_diagonal | 4 | 91 | 620 | 0.5449 | 0 |
| 12 | 340–960 | ending_diagonal | 4 | 92 | 620 | 0.5449 | 0 |
| 13 | 385–960 | zigzag | 6 | 101 | 575 | 0.8212 | 0 |
| 14 | 386–960 | zigzag | 6 | 107 | 574 | 0.8206 | 0 |
| 15 | 447–960 | zigzag | 3 | 113 | 513 | 0.8213 | 0 |
| 16 | 528–960 | zigzag | 1 | 116 | 432 | 0.7486 | 0 |
| 17 | 528–960 | flat | 1 | 117 | 432 | 0.5445 | 0 |
| 18 | 619–960 | leading_diagonal | 2 | 118 | 341 | 0.7229 | 0 |
| 19 | 619–960 | ending_diagonal | 2 | 119 | 341 | 0.7229 | 0 |
| 20 | 682–960 | leading_diagonal | 3 | 122 | 278 | 0.6955 | 0 |
| 21 | 682–960 | ending_diagonal | 3 | 123 | 278 | 0.6955 | 0 |

### İlk 5 sayım

| sıra | yapı | pivotlar | kapsam | geçersiz | puan | fib | alt | süre | alt yapılar | #1'den farkı |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | impulse | 99-360-386-572-619-960 | 861 | hayır | 0.5890 | 0.6526 | 0.2619 | 0.9207 | 1: leading_diagonal, 2: corrective, 3: impulse, 4: corrective, 5: ending_diagonal | — |
| 2 | impulse | 99-360-386-572-619-960 | 861 | hayır | 0.5890 | 0.6526 | 0.2619 | 0.9207 | 1: ending_diagonal, 2: corrective, 3: impulse, 4: corrective, 5: ending_diagonal | alt yapı 1: leading_diagonal→ending_diagonal; puan aynı |
| 3 | leading_diagonal | 99-360-386-572-619-960 | 861 | hayır | 0.5890 | 0.6526 | 0.2619 | 0.9207 | 1: leading_diagonal, 2: corrective, 3: impulse, 4: corrective, 5: ending_diagonal | kök yapı leading_diagonal (≠ impulse); puan aynı |
| 4 | leading_diagonal | 99-360-386-572-619-960 | 861 | hayır | 0.5890 | 0.6526 | 0.2619 | 0.9207 | 1: ending_diagonal, 2: corrective, 3: impulse, 4: corrective, 5: ending_diagonal | kök yapı leading_diagonal (≠ impulse); alt yapı 1: leading_diagonal→ending_diagonal; puan aynı |
| 5 | impulse | 99-360-385-572-619-960 | 861 | hayır | 0.5861 | 0.6526 | 0.2619 | 0.9062 | 1: leading_diagonal, 2: corrective, 3: impulse, 4: corrective, 5: ending_diagonal | pivot 386→385; puan -0.0029 |

### #1 neden #1?

- İhlalsizlik: 127 sayımın tümü geçerli; son fiyatla geçersizleşen (R-DEC-5) 0 sayım var, #1 geçersizleşmemiş.
- Kapsam (R-DEC-6): #1 99–960 = 861 bar, en geniş kapsam. Aynı kapsamda 24 sayım var.
- Puan: bu 24 sayım içinde #1'in puanı 0.5890; tüm puan bileşenleri #1 ile birebir aynı olan 4 sayım var (sıra 1, 2, 3, 4). Bunların arasındaki sıra yönergelerden değil, deterministik yapı anahtarından gelir.
- Karşılaştırma: tüm listedeki en yüksek puan 0.8215 (sıra 83, zigzag 340–960, 620 bar); kapsam puandan önce geldiği için daha aşağıda.
