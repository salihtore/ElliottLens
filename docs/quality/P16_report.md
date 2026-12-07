# P16 etki raporu

Önce: P16.2 öncesi kod (e1ca3c6, `docs/quality/P16_baseline.json`). Sonra: güncel kod. Veri: gerçek XRP 5 dk, recent, max_depth=2, top_k=10.

## 1) G-DIA-1 ağırlığı

G-DIA-1 bileşeni: ağaçtaki 5 alt dalgalı her diyagonal düğüm (kök ve iç, öncü ve bitiş) için 4. dalga 1. dalganın fiyat alanına giriyorsa 1, girmiyorsa 0; bileşen bunların ortalamasıdır. Ağaçta diyagonal yoksa 1 (yönerge yalnızca düşürür). Tam temas girmek sayılmaz (R-MEAS-1, R-IMP-3 ile aynı karşılaştırma). Bileşen diğer yönergeler gibi ağırlıklı toplama girer.

| yönerge | ham ağırlık (`config/scoring.yaml`) | normalize |
|---|---|---|
| fibonacci | 0,50 | 0,4167 |
| alternation | 0,30 | 0,2500 |
| time_ratio | 0,20 | 0,1667 |
| G-DIA-1 | 0,20 | 0,1667 |

Ağırlık G-TIME-1 ile aynı (en küçük mevcut ağırlık). Örtüşmesiz tek diyagonallı bir ağacın toplam puanı 0,1667 düşer; diyagonalsiz ağaçların puanları ortak bir doğrusal dönüşümle değişir (aralarındaki sıra korunur).

## 2) P16.2 sıralama: N=10, 15, 20 ilk 10 sayım önce/sonra

### N=10

| sıra (sonra) | yapı | pivotlar | 1. dalga | puan | G-DIA-1 | tie_group | sıra (önce) | puan (önce) | tie_group (önce) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | impulse | 99-360-386-572-619-960 | leading_diagonal | 0,5742 | 0,50 | 1 | 1 | 0,5890 | 1 |
| 2 | impulse | 99-360-386-572-619-960 | ending_diagonal | 0,5742 | 0,50 | 1 | 2 | 0,5890 | 1 |
| 3 | impulse | 99-360-385-572-619-960 | leading_diagonal | 0,5718 | 0,50 | 3 | 5 | 0,5861 | 5 |
| 4 | impulse | 99-360-385-572-619-960 | ending_diagonal | 0,5718 | 0,50 | 3 | 6 | 0,5861 | 5 |
| 5 | leading_diagonal | 99-360-386-572-619-960 | leading_diagonal | 0,5464 | 0,33 | 5 | 3 | 0,5890 | 1 |
| 6 | leading_diagonal | 99-360-386-572-619-960 | ending_diagonal | 0,5464 | 0,33 | 5 | 4 | 0,5890 | 1 |
| 7 | leading_diagonal | 99-360-385-572-619-960 | leading_diagonal | 0,5440 | 0,33 | 7 | 7 | 0,5861 | 5 |
| 8 | leading_diagonal | 99-360-385-572-619-960 | ending_diagonal | 0,5440 | 0,33 | 7 | 8 | 0,5861 | 5 |
| 9 | impulse | 99-360-386-572-682-960 | leading_diagonal | 0,5339 | 0,50 | 9 | 9 | 0,5407 | 9 |
| 10 | impulse | 99-360-386-572-682-960 | ending_diagonal | 0,5339 | 0,50 | 9 | 10 | 0,5407 | 9 |

Süre: önce 4.9 sn, sonra 5.5 sn.

### N=15

| sıra (sonra) | yapı | pivotlar | 1. dalga | puan | G-DIA-1 | tie_group | sıra (önce) | puan (önce) | tie_group (önce) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | flat | 41-181-234-846 | corrective | 0,5797 | 1,00 | 1 | 1 | 0,4957 | 1 |
| 2 | flat | 41-181-234-846 | corrective | 0,5797 | 1,00 | 1 | 2 | 0,4957 | 1 |
| 3 | zigzag | 234-658-727-960 | leading_diagonal | 0,7492 | 0,50 | 3 | 3 | 0,7990 | 3 |
| 4 | zigzag | 234-658-727-960 | leading_diagonal | 0,7492 | 0,50 | 3 | 4 | 0,7990 | 3 |
| 5 | zigzag | 280-658-727-960 | leading_diagonal | 0,7634 | 0,50 | 5 | 5 | 0,8161 | 5 |
| 6 | zigzag | 280-658-727-960 | leading_diagonal | 0,7634 | 0,50 | 5 | 6 | 0,8161 | 5 |
| 7 | leading_diagonal | 280-360-386-418-447-960 | corrective | 0,6378 | 1,00 | 7 | 7 | 0,5653 | 7 |
| 8 | ending_diagonal | 280-360-386-418-447-960 | corrective | 0,6378 | 1,00 | 7 | 8 | 0,5653 | 7 |
| 9 | leading_diagonal | 280-360-385-418-447-960 | corrective | 0,6374 | 1,00 | 9 | 9 | 0,5648 | 9 |
| 10 | ending_diagonal | 280-360-385-418-447-960 | corrective | 0,6374 | 1,00 | 9 | 10 | 0,5648 | 9 |

Süre: önce 1.7 sn, sonra 1.9 sn.

### N=20

| sıra (sonra) | yapı | pivotlar | 1. dalga | puan | G-DIA-1 | tie_group | sıra (önce) | puan (önce) | tie_group (önce) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | impulse | 99-360-386-572-682-960 | leading_diagonal | 0,5339 | 0,50 | 1 | 1 | 0,5407 | 1 |
| 2 | impulse | 99-360-386-572-682-960 | ending_diagonal | 0,5339 | 0,50 | 1 | 2 | 0,5407 | 1 |
| 3 | impulse | 99-360-385-572-682-960 | leading_diagonal | 0,5330 | 0,50 | 3 | 5 | 0,5397 | 5 |
| 4 | impulse | 99-360-385-572-682-960 | ending_diagonal | 0,5330 | 0,50 | 3 | 6 | 0,5397 | 5 |
| 5 | leading_diagonal | 99-360-386-572-682-960 | leading_diagonal | 0,5062 | 0,33 | 5 | 3 | 0,5407 | 1 |
| 6 | leading_diagonal | 99-360-386-572-682-960 | ending_diagonal | 0,5062 | 0,33 | 5 | 4 | 0,5407 | 1 |
| 7 | leading_diagonal | 99-360-385-572-682-960 | leading_diagonal | 0,5053 | 0,33 | 7 | 7 | 0,5397 | 5 |
| 8 | leading_diagonal | 99-360-385-572-682-960 | ending_diagonal | 0,5053 | 0,33 | 7 | 8 | 0,5397 | 5 |
| 9 | zigzag | 99-572-682-846 | leading_diagonal | 0,7628 | 1,00 | 9 | 9 | 0,7154 | 9 |
| 10 | zigzag | 99-572-682-846 | leading_diagonal | 0,7628 | 1,00 | 9 | 10 | 0,7154 | 9 |

Süre: önce 1.1 sn, sonra 1.3 sn.

## 3) N=10 #1–#4 `tie_group` bölünmesi

| sıra (önce) | tie_group (önce) | yapı | 1. dalga | sıra (sonra) | tie_group (sonra) |
|---|---|---|---|---|---|
| 1 | 1 | impulse | leading_diagonal | 1 | 1 |
| 2 | 1 | impulse | ending_diagonal | 2 | 1 |
| 3 | 1 | leading_diagonal | leading_diagonal | 5 | 5 |
| 4 | 1 | leading_diagonal | ending_diagonal | 6 | 5 |

## 4) P16.3 `end_provisional` (R-DEC-5 geçici bitiş): N=10, 15, 20 #1

Bitiş pivotundan sonra fiyat sayım yönünde bitişi aştıysa (aşağı sayımda daha düşük low, yukarı sayımda daha yüksek high; eşitlik aşma değil) son dalga açıktır. Sayım geçerli kalır, geçersizleşme değildir, sıralamayı etkilemez.

| N | #1 yapı | pivotlar | bitiş | kuyruk (bitiş → son mum, yön) | `end_provisional` |
|---|---|---|---|---|---|
| 10 | impulse | 99-360-386-572-619-960 | 960 | 960 → 999, down | true |
| 15 | flat | 41-181-234-846 | 846 | 846 → 999, down | true |
| 20 | impulse | 99-360-386-572-682-960 | 960 | 960 → 999, down | true |

## 5) P16.4 verify süresi (önce/sonra)

Makine: geliştirici makinesi (Windows 11, 8 çekirdek), .venv312, Python 3.12. Hiçbir test atlanmadı veya gevşetilmedi; atlanan 2 test P16.4 öncesinde de atlanıyordu (veri dosyası yok).

| düzen | komut | verify (sn) | pytest (sn) | geçen | atlanan |
|---|---|---|---|---|---|
| Önce: seri, önbelleksiz (886b924) | scripts/verify.py (pytest -q) | 150 | 148,5 | 460 | 2 |
| Oturum önbelleği, seri | pytest -q | — | 109,3 | 464 | 2 |
| Önbellek + xdist (-n auto, --dist load) | pytest -q -n auto | — | 66,1 | 464 | 2 |
| Önbellek + xdist (-n auto, --dist loadfile) | pytest -q -n auto --dist loadfile | — | 59,2 | 464 | 2 |
| Sonra: scripts/verify.py (ruff + pytest -n auto --dist loadfile), 1. ölçüm | scripts/verify.py | 69 | 68,7 | 466 | 2 |
| Sonra: scripts/verify.py, 2. ölçüm | scripts/verify.py | 77 | 75,7 | 466 | 2 |

En yavaş testler (seri; önce → yalnızca önbellek):

| test | önce (sn) | sonra (sn) |
|---|---|---|
| test_p15_report.py::test_real_xrp_p15_report_content | 47,06 | 21,88 |
| test_kind_mismatch_pruning.py::…[10] | 20,23 | 13,10 |
| test_diagnosis_report.py::test_real_xrp_full_ranking_matches_the_api_top_10 | 11,17 | 10,19 |
| test_diagnosis_report.py::test_real_xrp_verified_ratio_section_has_before_after_rows | 7,33 | 6,71 |
| test_fine_verification.py::…invariants[10] | 6,43 | 5,97 |
| test_kind_mismatch_pruning.py::…[15] | 5,69 | 5,54 |
| test_diagnosis_report.py::test_real_xrp_ranking_section_explains_top_five | 5,59 | ilk 25 dışında (< 0,38 sn): sıralama önbellekten |
| test_coverage_report.py::test_real_xrp_report_proves_new_top_count_is_fractal | 5,50 | 5,21 |
| test_tie_geometry.py::test_real_xrp_n10_top_four_tie_geometry | 4,70 | 6,38 |
| test_kind_mismatch_pruning.py::…[20] | 3,71 | 3,04 |

Atlanan testler:

- test_fractal_verification.py:239 — data/xrp_c_5m.csv yok (önceden de atlanıyordu; veri dosyası yok)
- test_golden_xrp_pivots.py:163 — data/xrp_c_5m.csv yok (önceden de atlanıyordu; veri dosyası yok)
