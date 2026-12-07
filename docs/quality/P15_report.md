# P15 Etki raporu

Veri: `xrpusdt_5m.csv`, 1000 mum. Üretim: `.venv312/Scripts/python.exe scripts/diagnosis_report.py --p15`.

## 1) Önce/sonra (P14 → P15): sayım sayısı, #1, `in_progress`

Önce = P14 kodu (bc5f3e8), `scripts/run_summary.py` ile ayrı bir git worktree'de üretildi (`docs/quality/P15_baseline.json`). Sonra = bu kod. Recent mod, max_depth=2, top_k=10. Kapsam = sayım başlangıcı → bitişi (bar, R-DEC-6).

| N | ölçek | sayım (önce → sonra) | #1 önce | #1 sonra | kapsam önce → sonra | puan önce → sonra | `in_progress` önce → sonra |
|---|---|---|---|---|---|---|---|
| 10 | 10 | 127 → 139 | impulse 99-360-386-572-619-960 | impulse 99-360-386-572-619-960 | 861 → 861 | 0.589 → 0.589 | — → 960→999 down |
| 15 | 15 | 0 → 17 | — | flat 41-181-234-846 | — → 805 | — → 0.4957 | — → 846→999 down |
| 20 | 20 | 58 → 67 | impulse 99-360-386-572-682-960 | impulse 99-360-386-572-682-960 | 861 → 861 | 0.5407 → 0.5407 | 960→999 down → 960→999 down |
| Oto | 10 | 127 → 139 | impulse 99-360-386-572-619-960 | impulse 99-360-386-572-619-960 | 861 → 861 | 0.589 → 0.589 | — → 960→999 down |

`in_progress` yönü kuyruğun net fiyat hareketidir (sayım sonu fiyatı → son kapanış). Önce sütununda kuyruk yalnızca sayım son pivotta bitip daha ince bir ölçekte sonraki pivot yoksa veriliyordu.

## 2) N=15 sonucu

N=15 recent: **17 geçerli sayım** (P14'te 0). İlk 3:

| sıra | yapı | pivotlar | kapsam | puan | bitiş | tie_group |
|---|---|---|---|---|---|---|
| 1 | flat | 41-181-234-846 | 805 | 0.4957 | bir önceki pivot | 1 |
| 2 | flat | 41-181-234-846 | 805 | 0.4957 | bir önceki pivot | 1 |
| 3 | zigzag | 234-658-727-960 | 726 | 0.7990 | bir önceki pivot | 3 |

## 3) P15.3 alt ölçeğe iniş: yeni doğrulanan bacaklar (aşırı gevşeme kontrolü)

İnişli (P15.3) ve inişsiz (P15.2 + P15.4, `FINER_SCALE_DESCENT=False`) ayrıştırıcı karşılaştırması. "İnişle doğrulanan bacak": `verified_scale`'i, bacağın atomik olmadığı ilk ölçekten daha ince olan bacak (o ölçekte doğrulanamadı ya da R-PIV-6 engeli vardı). Anahtar: (başlangıç, bitiş, verified_scale, yapı), tüm geçerli sayım ağaçlarında tekil.

| N | sayım inişsiz → inişli | yalnızca inişle var olan kök | inişle doğrulanan bacak | verified_scale dağılımı | ilk ölçek → verified_scale | #1 ağacında |
|---|---|---|---|---|---|---|
| 10 | 139 → 139 | 0 | 4 | 20: 2, 5: 2 | 10→5: 1, 20→5: 1, 40→20: 2 | 1 |
| 15 | 15 → 17 | 1 | 3 | 15: 1, 7: 2 | 15→7: 2, 30→15: 1 | 1 |
| 20 | 64 → 67 | 3 | 7 | 20: 2, 10: 3, 5: 2 | 10→5: 1, 20→10: 3, 20→5: 1, 40→20: 2 | 1 |

- N=10 #1 inişsiz: impulse 99-360-386-572-619-960; inişli: impulse 99-360-386-572-619-960 → değişmedi.
- N=15 #1 inişsiz: zigzag 234-658-727-960; inişli: flat 41-181-234-846 → değişti.
- N=20 #1 inişsiz: impulse 99-360-386-572-682-960; inişli: impulse 99-360-386-572-682-960 → değişmedi.

## 4) P15.2 R-DEC-5 bitişi: son / bir önceki pivotta biten sayımlar

| N | son pivotta biten | bir önceki pivotta biten | toplam |
|---|---|---|---|
| 10 | 133 | 6 | 139 |
| 15 | 0 | 17 | 17 |
| 20 | 61 | 6 | 67 |

## 5) P15.4 arama budaması: geçerli sayım kümeleri budamalı / budamasız

Tüm geçerli recent sayımları (`rank_all_counts`, P15.2 ve P15.3 uygulanmış), ağaç JSON'u ve sırasıyla karşılaştırıldı. Test: `tests/test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning`.

| N | birebir aynı | sayım budamasız | sayım budamalı |
|---|---|---|---|
| 10 | evet | 139 | 139 |
| 15 | evet | 17 | 17 |
| 20 | evet | 67 | 67 |

## 6) P15.6 Eşit sayımlar ve diyagonal geometrisi (N=10 #1–#4)

| sıra | tie_group | yapı | pivotlar | 1. dalga alt yapısı | 4→1 alanı | örtüşme | 1-3 eğim | 2-4 eğim | aralık (1. sonu → 5. sonu) | çizgiler |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | impulse | 99-360-386-572-619-960 | leading_diagonal | hayır | -0.0371 | -3.849e-04 | -2.064e-04 | 0.0164 → 0.1234 | genişliyor |
| 2 | 1 | impulse | 99-360-386-572-619-960 | ending_diagonal | hayır | -0.0371 | -3.849e-04 | -2.064e-04 | 0.0164 → 0.1234 | genişliyor |
| 3 | 1 | leading_diagonal | 99-360-386-572-619-960 | leading_diagonal | hayır | -0.0371 | -3.849e-04 | -2.064e-04 | 0.0164 → 0.1234 | genişliyor |
| 4 | 1 | leading_diagonal | 99-360-386-572-619-960 | ending_diagonal | hayır | -0.0371 | -3.849e-04 | -2.064e-04 | 0.0164 → 0.1234 | genişliyor |

Kural belgesinden alıntı (değiştirilmedi):

> **R-IMP-3** 4. dalga 1. dalga fiyat bölgesine giremez (örtüşme yok).
> **R-DIA-1** 4. dalga 1. dalga bölgesine girebilir (örtüşme serbest). 3. dalga en kısa olamaz.
> **R-DIA-2** Bitiş diyagonali: iç yapı 3-3-3-3-3. Yakınsayan (daralan) kama; genişleyen bitiş diyagonali de kabul edilir.
> **R-DIA-3** Öncü diyagonal: iç yapı 5-3-5-3-5 veya 3-3-3-3-3.

## 7) Çalışma süreleri

| N | /analyze önce (P14) | /analyze sonra | tüm sayımlar inişsiz | inişli | budamasız | budamalı |
|---|---|---|---|---|---|---|
| 10 | 11.2 sn | 5.0 sn | 2.7 sn | 4.9 sn | 13.5 sn | 4.9 sn |
| 15 | 6.1 sn | 1.6 sn | 0.9 sn | 1.6 sn | 4.2 sn | 1.6 sn |
| 20 | 1.4 sn | 1.1 sn | 0.7 sn | 1.2 sn | 2.8 sn | 1.2 sn |
| Oto | 10.4 sn | 5.4 sn | — | — | — | — |
