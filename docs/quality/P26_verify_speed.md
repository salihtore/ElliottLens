# P26.2 — Varsayılan verify hızı

Tarih: 2026-12-09. Dal `feat/p26-maint` (P26.1 sonrası, `3f58672`). Makine: 8 çekirdek, `-n auto --dist loadfile` (8 worker), `-m "not slow"`. Hedef: varsayılan verify ≤ 80 sn (P22).

**Bu görevde kod ya da test değişmedi.** Aşağıdaki öneri, varsayılan koşudan kapsam çıkarır; karar insanındır (kapı).

## Ölçüm
| Koşu | Test | pytest süresi | Duvar |
| --- | --- | --- | --- |
| `scripts/verify.py` (ruff + pytest) | 1020 geçti | 84,5 sn | 86 sn |
| pytest varsayılan seçim, `--durations=20` | 1020 geçti | 82,5 sn | 83 sn |
| pytest varsayılan seçim, tekrar (2 koşu) | 1020 geçti | 83,7 / 83,5 sn | 84 / 84 sn |
| Deneme: `test_p15_report.py::test_real_xrp_p15_report_content` seçim dışı | 1019 geçti | 56,4 sn | 57 sn |

P25 kapısındaki 105 sn, aynı oturumdaki başka yükün etkisiydi. Boş makinede bugünkü değer 83–85 sn, yani hedefin hemen üstünde.

## En yavaş 20 test (`--durations=20`, varsayılan seçim)
| Süre | Test |
| --- | --- |
| 72,22 sn | `test_p15_report.py::test_real_xrp_p15_report_content` |
| 40,61 sn | `test_gold_regression.py::test_gold_ranks_do_not_get_worse[data/labels]` |
| 33,21 sn | `test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning[10]` |
| 19,87 sn | `test_diagnosis_report.py::test_real_xrp_full_ranking_matches_the_api_top_10` |
| 14,92 sn | `test_fractal_verification.py::test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses` |
| 14,87 sn | `test_live_replay.py::test_report_lists_the_measurements` |
| 14,85 sn | `test_diagnosis_report.py::test_real_xrp_verified_ratio_section_has_before_after_rows` |
| 13,20 sn | `test_live_replay.py::test_replay_equals_full_analysis_and_counts_steps` |
| 11,75 sn | `test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning[15]` |
| 11,12 sn | `test_fine_verification.py::test_real_xrp_fine_verification_only_verifies_and_keeps_invariants[10]` |
| 10,78 sn | `test_overshoot_extreme.py::test_real_xrp_n10_rank1_overshoot` |
| 10,31 sn | `test_fine_verification.py::test_real_xrp_n10_top_count_verified_ratio_increases` |
| 9,96 sn | `test_coverage_ranking.py::test_real_xrp_rank_one_is_the_widest_valid_count[recent-10]` |
| 9,30 sn | `test_tie_geometry.py::test_real_xrp_n10_top_four_tie_geometry` |
| 9,18 sn | `test_incremental_analysis.py::test_incremental_equals_full_analysis_at_risky_steps[4-full]` |
| 8,97 sn | `test_structure_changed.py::test_structure_changed_matches_the_steps_with_a_new_pivot[4]` |
| 8,56 sn | `test_incremental_analysis.py::test_incremental_equals_full_analysis_at_risky_steps[4-recent]` |
| 8,40 sn | `test_coverage_report.py::test_real_xrp_report_proves_new_top_count_is_fractal` |
| 5,59 sn | `test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_pruning[20]` |
| 5,08 sn | `test_p18_report.py::test_committed_p18_report_is_reproducible` |

## Dosya bazında (loadfile: bir dosya tek worker'da)
Toplam test süresi 426 sn, 114 dosya. 8 worker'a eşit bölünse yaklaşık 53 sn eder.

| Dosya | Test | Toplam |
| --- | --- | --- |
| `test_p15_report.py` | 4 | 75,3 sn |
| `test_kind_mismatch_pruning.py` | 14 | 50,8 sn |
| `test_gold_regression.py` | 14 | 41,6 sn |
| `test_diagnosis_report.py` | 8 | 37,3 sn |
| `test_live_replay.py` | 5 | 28,1 sn |
| `test_fine_verification.py` | 16 | 24,6 sn |
| `test_incremental_analysis.py` (slow olmayanlar) | 11 | 23,6 sn |
| `test_fractal_verification.py` | 10 | 18,7 sn |

**Darboğaz tek bir test.** `test_real_xrp_p15_report_content` (72 sn) bölünemez. `conftest.py`'deki `LONG_FILES_FIRST` onu zaten ilk başlatıyor; koşunun duvar süresi bu testin süresi artı yaklaşık 10 sn açılış. Diğer testleri hızlandırmak ya da dağıtımı değiştirmek duvar süresini düşürmez. Bu test dışarıda kalınca bir sonraki sınır `test_kind_mismatch_pruning.py` dosyası (51 sn), ölçülen duvar 57 sn.

Test, P15 raporunun tamamını gerçek XRP üzerinde üretiyor (`build_p15_report`): N = 10, 15, 20 için iniş açık, iniş kapalı ve budamasız olmak üzere 9 tam sıralama, ayrıca `run_summary` ve eşitlik geometrisi. Ardından üç şeyi sınıyor:
- N=15 satırı `| 15 | 15 | 0 → 15 |`;
- budama açık/kapalı eşitliği, `| n | evet |`, N = 10, 15, 20;
- `verified_scale` metni.

## `slow` aday listesi (öneri; uygulanmadı)
| # | Aday | Varsayılan etkisi (ölçülen / tahmin) | Varsayılan kapsamda ne kaybolur | Gerekçe |
| --- | --- | --- | --- | --- |
| 1 | `test_p15_report.py::test_real_xrp_p15_report_content` | 84 → **57 sn** (ölçüldü) | Gerçek XRP'de P15 raporunun bütün olarak üretilmesi ve N=15 "0 → 15" satırı | Budama eşitliği (N = 10, 15, 20) varsayılanda `test_kind_mismatch_pruning.py` ile aynen sınanıyor. Raporun bölüm başlıkları ve belirlenimciliği sentetik veride (`test_p15_report_has_every_section_and_is_deterministic`) sınanıyor. Kaybolan, gerçek veride raporun montajı ve N=15 sayım satırı. `--full` ikisini de çalıştırmaya devam eder. |
| 2 | (1'den sonra, gerekirse) `test_kind_mismatch_pruning.py::…[10]` | 57 sn → tahminen 50 sn civarı (sınır `test_gold_regression.py`, 42 sn + açılış) | Gerçek XRP'de N=10 budama eşitliği; N=15 ve N=20 kalır | Gereksiz: hedef 1 ile zaten sağlanıyor. Yalnızca hedef ileride düşürülürse. |

Kapsam kaybı olmayan alternatif (öneri, uygulanmadı): 1'deki testi bölümlere ayırmak. Örneğin "N=15 satırı" (`run_summary` + `before_after_section`) ve "budama satırları" (`pruning_section`) ayrı dosyalarda, yalnızca gereken sıralamalarla hesaplanır. Böylece iş iki worker'a dağılır. Ancak budama satırları tek başına 6 sıralama (yaklaşık 50 sn) gerektirir ve raporun bütün olarak montajı yine sınanmaz. Kazancın 1'den az olacağı tahmin ediliyor; ölçülmedi.

**Uygulamak için:** `@pytest.mark.slow` işareti ve `tests/test_verify_script.py::test_only_the_agreed_tests_are_slow` listesine `test_p15_report.py` eklenmesi. Liste P22.4'te insan kararıyla sabitlendi, bu yüzden değişiklik insan onayı ister.
