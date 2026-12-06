# P14 Teşhis raporu

Veri: `xrpusdt_5m.csv`, 1000 mum. Üretim: `.venv312/Scripts/python.exe scripts/diagnosis_report.py`.

## 1) P14.1 Doğrulanamayan bacak teşhisi

N=15 near-miss adaylarında (recent ve global tepeden başlayan) R-FRC-3 ile elenen her bacak, kendi ölçeğinden en ince doğrulama ölçeğine kadar incelendi (R-FRC-4). Ayrıştırıcı bir bacağı, bacağın atomik olmadığı ilk ölçekte doğrular; daha ince ölçekler yalnızca açıklama içindir. Her ölçekte en iyi 3 alt sayım adayı tüm ihlalleriyle verilir. Kök bacağın kalan derinliği max_depth − 1 = 1.

Recent near-miss adayları (API ile aynı, en iyi 3):

1. leading_diagonal 41-70-234-326-385-876 (ölçek 30) — doğrulanamayan: 5 (385→876)
2. leading_diagonal 41-70-234-326-447-876 (ölçek 30) — doğrulanamayan: 5 (447→876)
3. leading_diagonal 41-70-234-418-447-876 (ölçek 30) — doğrulanamayan: 5 (447→876)

Global tepeden (bar 99) başlayan near-miss adayları (en iyi 3):

1. leading_diagonal 99-326-385-572-682-876 (ölçek 30) — doğrulanamayan: 5 (682→876)
2. leading_diagonal 99-326-447-572-682-876 (ölçek 30) — doğrulanamayan: 5 (682→876)
3. ending_diagonal 99-326-385-572-682-876 (ölçek 30) — doğrulanamayan: 5 (682→876)

### Bacak 682→876 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 2 | evet | alt sayım adayları denendi | hayır |
| 15 | 6 | hayır | alt sayım adayları denendi | hayır |
| 7 | 20 | hayır | alt sayım adayları denendi | hayır |
| 3 | 28 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |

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
| 7 | 37 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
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

### Bacak 447→876 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: hayır (H→H, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 6 | evet | alt sayım adayları denendi | hayır |
| 15 | 12 | hayır | alt sayım adayları denendi | hayır |
| 7 | 36 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | 56 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |

Ölçek 30, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | zigzag | 447-572-682-876 | 2 | R-FRC-3 @ C; R-ZZ-1 @ A |
| 2 | flat | 447-572-682-876 | 2 | R-FRC-3 @ C; R-FLT-2 @ B |
| 3 | wxy | 447-572-682-876 | 2 | R-FRC-3 @ Y; R-WXY-2 @ W |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 447-572-682-717-793-876 | 1 | R-FRC-3 @ 5 |
| 2 | zigzag | 447-516-619-876 | 1 | R-FRC-3 @ C |
| 3 | zigzag | 447-658-727-876 | 1 | R-FRC-3 @ C |

### Kontrol: 447→846 (ölçek 30)

- yön: aşağı; uç türleri yönle uyumlu: evet (H→L, aşağı); kalan derinlik: 1

| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |
|---|---|---|---|---|
| 30 | 5 | evet | alt sayım adayları denendi | hayır |
| 15 | 11 | hayır | alt sayım adayları denendi | hayır |
| 7 | 31 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |
| 3 | 51 | hayır | arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı | hayır |

Ölçek 30, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | ending_diagonal | 447-572-619-658-682-846 | 1 | R-DIA-1 @ 3 |
| 2 | zigzag | 447-572-682-846 | 1 | R-ZZ-1 @ A |
| 3 | flat | 447-572-682-846 | 1 | R-FLT-2 @ B |

Ölçek 15, en iyi 3 alt sayım adayı:

| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |
|---|---|---|---|---|
| 1 | impulse | 447-516-619-717-793-846 | 1 | R-IMP-4 @ 3 |
| 2 | ending_diagonal | 447-516-619-658-727-846 | 1 | R-DIA-2 @ 1 |
| 3 | zigzag | 447-516-619-846 | 1 | R-FRC-3 @ C |

Süre: 1.1 sn
