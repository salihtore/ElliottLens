# P30 — 1m etiketler için kaba alt veri (5s, 15s)

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md
```

Yalnızca ölçüm: motor, API eşlemesi (1m→1s) ve kural belgesi değişmedi.

## P30.1 — Üretilen mumlar

İki 1m etiketin 1s alt CSV'si saat ızgarasında toplandı: open ilk, close son saniyeden, high en yüksek, low en düşük fitil, hacim toplam. Girdi `data/labels_snapshots/P29` (2026-12-10'daki `data/labels` ile aynı), çıktı `data/labels_snapshots/P30` (git dışı; sha256: `tests/data/labels_snapshot_P30.json`). `data/labels`'a yazılmadı.

| 1s CSV | 1s mum | Aralık | Üretilen mum | Eksik saniye |
| --- | --- | --- | --- | --- |
| `SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv` | 10080 | 5s | 2016 | 0 |
| `SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv` | 10080 | 15s | 672 | 0 |
| `SOLUSDT_1s_20261206T1920Z_20261206T1952Z.csv` | 2100 | 5s | 420 | 0 |
| `SOLUSDT_1s_20261206T1920Z_20261206T1952Z.csv` | 2100 | 15s | 140 | 0 |

## P30.2 — R-FRC-5: 1s, 5s, 15s

İki 1m etiketin 4 sayımındaki 18 bacağın hepsi, her alt aralıkta ayrı ayrı bugünkü R-FRC-5 ile denendi (1m'de R-FRC-4 ile doğrulananlar da). Oto N; alt ölçekler N/2 ve N/4, alt mum biriminde (N=17: 8 ve 4; N=18: 9 ve 4). Sonuç ayrıştırıcının kararıdır. '(d)': doğrulanmadı, yanında düşen kural (en az ihlalli aday; aranan ölçek yoksa R-PIV-6). 'Arama sınırı': ayrıştırıcı doğrulamadı, ama teşhis 40'tan fazla pivotu aramadığı için düşen kural bilinmiyor. Aynı bar aralığı birden çok sayımda bulunabilir.

| Alt aralık | Doğrulandı | (d) | Arama sınırı | (d) içinde R-PIV-6 | Doğrulananlardan 1m'de (R-FRC-4) doğrulanmamış olan |
| --- | --- | --- | --- | --- | --- |
| 1s | 0 | 18 | 0 | 18 | 0 |
| 5s | 1 | 17 | 0 | 6 | 1 |
| 15s | 6 | 12 | 0 | 5 | 5 |

### Bacak bacak karşılaştırma

| Altın sayım | Bacak | Barlar | 1m (R-FRC-4) | 1s | 5s | 15s |
| --- | --- | --- | --- | --- | --- | --- |
| 1m 20261206T1545Z (1)#c1 | 1 | 50→70 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | doğrulandı (impulse/diagonal, ölçek 8) |
| 1m 20261206T1545Z (1)#c1 | 2 | 70→81 | ölçek 4 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c1 | 3 | 81→98 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 4 | 98→104 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 5 | 104→121 | hayır | (d) R-PIV-6 | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 1 | 50→121 | ölçek 8 | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 2 | 121→142 | ölçek 8 | (d) R-PIV-6 | (d) diagonal: R-FRC-3(3), R-DIA-5 | (d) impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1545Z (1)#c2 | 3 | 142→180 | ölçek 8 | (d) R-PIV-6 | (d) impulse: R-FRC-3(3) | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 4 | 180→197 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c2 | 5 | 197→215 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1545Z (1)#c3 | 1 | 106→121 | hayır | (d) R-PIV-6 | (d) diagonal: R-FRC-3(5) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 2 | 121→142 | ölçek 8 | (d) R-PIV-6 | (d) diagonal: R-FRC-3(3), R-DIA-5 | (d) impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1545Z (1)#c3 | 3 | 142→181 | ölçek 8 | (d) R-PIV-6 | (d) impulse: R-FRC-3(3) | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 4 | 181→197 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c3 | 5 | 197→215 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1830Z#c1 | W | 50→61 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 9) |
| 1m 20261206T1830Z#c1 | X | 61→77 | ölçek 4 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1830Z#c1 | Y | 77→82 | hayır | (d) R-PIV-6 | doğrulandı (corrective, ölçek 9) | doğrulandı (corrective, ölçek 4) |

### Alt ölçekler

| Altın sayım | Bacak | 1s | 5s | 15s |
| --- | --- | --- | --- | --- |
| 1m 20261206T1545Z (1)#c1 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: doğrulandı (impulse); 4: zigzag: R-FRC-3(A), R-FRC-3(B) |
| 1m 20261206T1545Z (1)#c1 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-FRC-3(C); 4: diagonal: R-DIA-3, R-DIA-5 | 8: doğrulandı (corrective); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c1 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(C); 4: zigzag: R-FRC-3(C) | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(3), R-DIA-5; 4: arama sınırı (46 pivot) | 8: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: impulse: R-FRC-3(3); 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: flat: R-FRC-3(C); 4: R-PIV-6 | 8: doğrulandı (corrective); 4: doğrulandı (flat) |
| 1m 20261206T1545Z (1)#c2 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(5); 4: diagonal: R-FRC-3(5) | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(3), R-DIA-5; 4: arama sınırı (46 pivot) | 8: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: impulse: R-FRC-3(3); 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: flat: R-FRC-3(C); 4: R-PIV-6 | 8: doğrulandı (corrective); 4: doğrulandı (flat) |
| 1m 20261206T1545Z (1)#c3 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: R-PIV-6 |
| 1m 20261206T1830Z#c1 | W | 9: R-PIV-6; 4: R-PIV-6 | 9: flat: R-FRC-3(C); 4: R-PIV-6 | 9: doğrulandı (corrective); 4: impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1830Z#c1 | X | 9: R-PIV-6; 4: R-PIV-6 | 9: zigzag: R-FRC-3(C); 4: impulse: R-FRC-3(3) | 9: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1830Z#c1 | Y | 9: R-PIV-6; 4: R-PIV-6 | 9: doğrulandı (corrective); 4: zigzag: R-FRC-3(A), R-FRC-3(B) | 9: atomik; 4: doğrulandı (corrective) |

## P30.3 — R-PIV-6 dış mumları ve eşit fitil indirgemesi

Dış mum ve sınıflar P29.2'deki gibi: o alt ölçekte bacağın (uçları pivot sayılan, P28) dizisinde hem tepe hem dip pivotu olan alt mum; öncelik (iii), (ii), (i). Burada 18 bacağın hepsi sayıldı (P29.2 yalnızca (d) bacaklarını saymıştı; 1s'te o bacaklar için sayılar P29.2 ile aynı, test eder). Aynı mum her bacak ve ölçekte ayrı sayılır.

| Alt aralık | Engelli (bacak, ölçek) | En az bir ölçekte engelli bacak | Dış mum geçişi | (i) gerçek tek mum tepe+dip | (ii) eşit fitil grubu üyesi (R-PIV-2) | (iii) düz mum (high == low) | Art arda eşit fitil indirgemesinden sonra da tepe+dip |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 36 | 18 | 614 | 9 | 605 | 0 | 349 |
| 5s | 17 | 11 | 29 | 5 | 24 | 0 | 25 |
| 15s | 12 | 7 | 12 | 2 | 10 | 0 | 12 |

Varyant (yalnızca bu betikte; motor değişmedi): bugün ayrıştırıcı R-PIV-6'yı ham alt ölçekte okur, eşit fitilleri sonra indirger. Varyantta her alt ölçek önce indirgenir (kaba ölçekten inceye; bacak uçları ve bir üst ölçeğin pivotları korunur), uçlar yeniden pivot yapılır (P28), sonra R-FRC-5 bugünkü gibi çalışır. 'Eşit fitil' iki türlü okunabildiği için iki varyant ölçüldü. V1: ayrıştırıcının bugünkü indirgemesi (`_sanitize_ties`): art arda gelen, aynı tür eşit fiyatlı pivotlardan biri kalır. V2: R-PIV-2 eşit fitil grubundan (`tie_group`, aralarında karşı tür pivot olabilir) biri kalır, sonra R-PIV-3 yeniden uygulanır. Korunan üye yoksa ilk üye kalır.

| Varyant | Alt aralık | Doğrulanan bacak | Bugüne göre yeni | Bugüne göre kaybedilen | Doğrulananlardan 1m'de (R-FRC-4) doğrulanmamış olan | R-PIV-6 engelli (bacak, ölçek) |
| --- | --- | --- | --- | --- | --- | --- |
| bugün | 1s | 0 |  |  | 0 | 36 |
| bugün | 5s | 1 |  |  | 1 | 17 |
| bugün | 15s | 6 |  |  | 5 | 12 |
| V1 art arda eşit fitil | 1s | 0 | 0 | 0 | 0 | 35 |
| V1 art arda eşit fitil | 5s | 1 | 0 | 0 | 1 | 15 |
| V1 art arda eşit fitil | 15s | 6 | 0 | 0 | 5 | 12 |
| V2 eşit fitil grubu | 1s | 0 | 0 | 0 | 0 | 20 |
| V2 eşit fitil grubu | 5s | 4 | 3 | 0 | 4 | 12 |
| V2 eşit fitil grubu | 15s | 6 | 0 | 0 | 5 | 8 |

### Sonucu değişen (bacak, alt aralık)

| Altın sayım | Bacak | Alt aralık | Bugün | V1 art arda eşit fitil | V2 eşit fitil grubu |
| --- | --- | --- | --- | --- | --- |
| 1m 20261206T1545Z (1)#c1 | 1 | 5s | (d) R-PIV-6 | (d) R-PIV-6 | (d) diagonal: R-FRC-3(1) |
| 1m 20261206T1545Z (1)#c1 | 2 | 5s | (d) zigzag: R-FRC-3(A), R-FRC-3(C) | (d) zigzag: R-FRC-3(A), R-FRC-3(C) | (d) impulse: R-IMP-3(4) |
| 1m 20261206T1545Z (1)#c1 | 3 | 1s | (d) R-PIV-6 | (d) R-PIV-6 | arama sınırı |
| 1m 20261206T1545Z (1)#c1 | 4 | 5s | (d) R-PIV-6 | (d) R-PIV-6 | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c1 | 4 | 15s | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-FRC-3 (atomik) |
| 1m 20261206T1545Z (1)#c1 | 5 | 15s | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1545Z (1)#c2 | 5 | 5s | (d) R-PIV-6 | (d) diagonal: R-FRC-3(4) | doğrulandı (diagonal, ölçek 8) |
| 1m 20261206T1545Z (1)#c3 | 1 | 15s | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1545Z (1)#c3 | 5 | 5s | (d) R-PIV-6 | (d) diagonal: R-FRC-3(4) | doğrulandı (diagonal, ölçek 8) |
| 1m 20261206T1830Z#c1 | W | 1s | (d) R-PIV-6 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1830Z#c1 | Y | 1s | (d) R-PIV-6 | (d) R-PIV-6 | (d) diagonal: R-DIA-5 |

## P30.4 — Varsayılan verify'da en yavaş testler

Ölçüm: `scripts/coarse_lower_report.py --slow-tests` (pytest: `python -m pytest -q -n auto --dist loadfile -m not slow --durations=0 --durations-min=0 --deselect=tests/test_coarse_lower_report.py::test_committed_report_is_reproducible`). Sonuç: 1134 passed, 16 warnings in 81.21s (0:01:21), çıkış kodu 0. Süreler pytest'in setup + call + teardown toplamı; paralel koşuda (xdist) ölçüldü, makineye bağlı.

### En yavaş 10 test

| # | Test | Süre (sn) |
| --- | --- | --- |
| 1 | `tests/test_gold_regression.py::test_gold_ranks_do_not_get_worse[data/labels]` | 52.19 |
| 2 | `tests/test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning[10]` | 34.79 |
| 3 | `tests/test_gold_regression.py::test_committed_p19_report_is_reproducible` | 24.04 |
| 4 | `tests/test_diagnosis_report.py::test_real_xrp_full_ranking_matches_the_api_top_10` | 19.62 |
| 5 | `tests/test_coarse_lower_report.py::test_every_leg_is_measured_on_every_interval_with_the_frc4_numbers` | 19.48 |
| 6 | `tests/test_live_replay.py::test_replay_equals_full_analysis_and_counts_steps` | 15.42 |
| 7 | `tests/test_fractal_verification.py::test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses` | 15.19 |
| 8 | `tests/test_diagnosis_report.py::test_real_xrp_verified_ratio_section_has_before_after_rows` | 13.38 |
| 9 | `tests/test_live_replay.py::test_report_lists_the_measurements` | 12.76 |
| 10 | `tests/test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning[15]` | 11.10 |

### En yavaş 10 dosya (bir dosya tek işçide koşar, `--dist loadfile`)

| # | Dosya | Toplam (sn) |
| --- | --- | --- |
| 1 | `tests/test_gold_regression.py` | 76.46 |
| 2 | `tests/test_kind_mismatch_pruning.py` | 52.13 |
| 3 | `tests/test_diagnosis_report.py` | 35.39 |
| 4 | `tests/test_live_replay.py` | 28.20 |
| 5 | `tests/test_coarse_lower_report.py` | 25.33 |
| 6 | `tests/test_fine_verification.py` | 24.15 |
| 7 | `tests/test_incremental_analysis.py` | 19.50 |
| 8 | `tests/test_fractal_verification.py` | 19.19 |
| 9 | `tests/test_coverage_ranking.py` | 18.73 |
| 10 | `tests/test_structure_changed.py` | 15.05 |

Öneri (uygulanmadı; karar insanın). Varsayılan verify bu ölçümde 81,2 sn, 80 sn hedefinin üstünde (P29 kapısında 77,3 sn). Duvar süresini en yavaş dosya belirler; o da `test_gold_regression.py` (76 sn, dosyanın P28 rapor testi zaten `slow`). `slow` adayları, kazanç sırasıyla:

1. `test_gold_regression.py::test_gold_ranks_do_not_get_worse[data/labels]` (52 sn): canlı `data/labels` ile sıra gerilemesi. En büyük kazanç; dosya 76 sn'den yaklaşık 24 sn'ye iner.
2. `test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning` (N=10 35 sn, N=15 11 sn): P15.4 budamasının eşitlik ispatı, gerçek XRP; budama kodu değişmedikçe sonucu değişmez.
3. `test_gold_regression.py::test_committed_p19_report_is_reproducible` (24 sn): dondurulmuş P19 raporu. P28 rapor testi gibi `slow` olabilir.
4. `test_coarse_lower_report.py` (P30, 25 sn): süre `measured_legs` önbelleğini ilk dolduran teste yazılır (19 sn). Ölçüm betiğinin testleri motoru korumaz; birim testleri hariç gerçek veri testleri `slow` olabilir.

1 ve 3 aynı dosyada; ikisi birlikte işaretlenirse o dosya kritik yoldan çıkar. `tests/test_verify_script.py`'deki `slow` listesine yeni dosya eklenmesi de karar ister (2 ve 4).
