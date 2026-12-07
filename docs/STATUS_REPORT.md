# ElliottLens — Durum Raporu (Antigravity → Claude Code geçişi)

Tarih: 2026-12-06 · Dal: `feat/p6.3-web-lightweight-charts` @ `2a26c27` · Hazırlayan: Claude Code (salt okuma + ölçüm; bu dosya dışında repo değiştirilmedi)

Etiketler: **[ÇALIŞTIRDIM]** komutu çalıştırıp çıktıyı gördüm · **[OKUDUM]** kodu/dosyayı okudum, çalıştırmadım · **[VARSAYIM]** doğrulayamadım.

---

## 1. Yönetici özeti

1. **Var olan:** Python 3.12 çekirdeği (veri → pivot → doğrulayıcılar → özyinelemeli ayrıştırıcı → puanlama → FastAPI) + React/Lightweight Charts arayüzü + SQLite etiketleme. Faz 0–7 onaylı, Faz 10 ve 12 işaretli, Faz 11/9/8 açık. [OKUDUM]
2. **Çalışan:** `ruff` temiz, **162 test geçti / 1 atlandı**, kapsam **%94**; web `tsc` + build temiz, **4/4 birim**, **11/11 Playwright E2E** geçti; arayüz gerçek XRP CSV'si ile konsol hatasız açılıyor. [ÇALIŞTIRDIM]
3. **Bozuk (en kritik):** Ayrıştırıcı, iç pivotu olmayan her bacağı **doğrulamadan hem `impulse` hem `zigzag` yaprağı** olarak üretiyor (`recursive.py:318-343`). Fraktal denetçi (`validators/fractal.py`) üretim kodunda **hiç çağrılmıyor**. Sonuç: R-FRC-1/3 ve AGENTS.md ilke 3 fiilen uygulanmıyor. [ÇALIŞTIRDIM]
4. **Bozuk:** `is_wxy` yalnızca yapı etiketine bakıyor; **rastgele 500 dört-pivotluk dizinin 500'ü de "geçerli WXY"**. `recent` modunun #1 sayımı bu yüzden her zaman son 4 pivot üzerindeki önemsiz bir WXY oluyor; gerçek XRP'de geçersizleşme seviyesi (0,8111) sayımın kendi X bacağınca (0,761) zaten aşılmış. [ÇALIŞTIRDIM]
5. **Bozuk:** `full` modu gerçek XRP verisinde **hiç sayım bulamıyor** (N=15: 76.122 gruplama; N=10: 1.058.968 gruplama, 9,2 sn). Büyük düşüş (0,9621 → 0,6461) hiçbir sayımda kapsanmıyor. [ÇALIŞTIRDIM]
6. **Süreç:** `scripts/next_task.py` Faz 11 görevlerini ve Faz 12'yi **göremiyor** (ROADMAP biçimi bozuk); P10 onaylanınca doğrudan `GATE P11` döner. Faz 12 sıra dışı ve tek commit'te yapılmış. Kural belgesindeki R-DEC-5/6/7 ve R-PIV-4 **commit'lenmemiş**; commit'li HEAD'de kural sözleşme testi kırmızı olurdu. [ÇALIŞTIRDIM]
7. **En büyük risk:** Test paketi yeşil ama altın testler ihlali kodluyor (`bullish_impulse_basic` doğrulanmamış bacaklardan `impulse` üretilmesini **şart koşuyor**). Yeşil CI, kurallara uygunluğu kanıtlamıyor. [OKUDUM]

---

## 2. Ölçümler

| Ölçüm | Değer | Kanıt |
|---|---|---|
| Python kaynak (`src/elliottlens`) | 43 dosya (35 `__init__` dışı), **5.692 satır** | [ÇALIŞTIRDIM] `wc -l` |
| Python testleri (`tests/`) | 37 dosya, 4.111 satır | [ÇALIŞTIRDIM] |
| Betikler (`scripts/`) | 2 dosya, 112 satır | [ÇALIŞTIRDIM] |
| Web (TS/TSX) | 9 dosya, 1.412 satır + CSS 845 + E2E 329 | [ÇALIŞTIRDIM] |
| pytest (3.12 venv) | **162 passed, 1 skipped**, 3,67 sn | [ÇALIŞTIRDIM] |
| pytest (3.14 `.venv`) | 162 passed, 1 skipped | [ÇALIŞTIRDIM] |
| ruff | `All checks passed!` | [ÇALIŞTIRDIM] |
| Kapsam (coverage, `src`+`scripts`) | **%94** (2.303 ifade, 147 eksik) | [ÇALIŞTIRDIM] |
| Web birim testi | 4/4 | [ÇALIŞTIRDIM] |
| Web E2E (Playwright) | 11/11 (10'u API'yi taklit ediyor) | [ÇALIŞTIRDIM] |
| Web lint | **betik yok** (ESLint tanımlı değil) | [OKUDUM] `web/package.json` |
| Tür denetimi (Python) | mypy kurulu değil; ruff `ANN` kuralları kapalı. `--select ANN` ile 5 bulgu (hepsi `ANN401 Any`) | [ÇALIŞTIRDIM] |
| TODO/FIXME (kod) | 0 | [ÇALIŞTIRDIM] `grep` |
| `TODO(user)` (kural belgesi) | **9 açık madde** | [ÇALIŞTIRDIM] |
| Kural kimliği | Kodda 35 `R-*` (`RuleId`) + belgede 4 `G-*` yönerge | [ÇALIŞTIRDIM] |
| Commit (bu dal) | 68 toplam; 49 tanesi `feat/fix/test(Pn.m)`; 2 merge | [ÇALIŞTIRDIM] |
| `main`'e göre | Bu dal **21 commit önde**; `main` = `origin/main` = `d5d8981` (P6.2) | [ÇALIŞTIRDIM] |
| Push edilmemiş | **7 commit** (`origin/feat/p6.3…` → HEAD) | [ÇALIŞTIRDIM] |
| Etiket veritabanı | 36 sayım, **11 karar / 5 farklı sayım** (5 onay, 4 ret, 2 düzelt) | [ÇALIŞTIRDIM] salt-okuma SQLite |

Modül bazında kapsam (düşükten yükseğe; geri kalanların hepsi ≥%89) [ÇALIŞTIRDIM]:

| Modül | Kapsam |
|---|---|
| `scripts/export_labels.py` | %0 |
| `validators/fractal.py` | %81 |
| `parser/schema.py` | %82 |
| `scoring/config.py` | %85 |
| `data/loader.py`, `data/schema.py` | %86 |
| `api/app.py`, `validators/flat.py` | %89 |
| `scripts/next_task.py`, `validators/diagonal.py` | %90 |
| `parser/recursive.py`, `parser/decision.py`, `parser/candidates.py` | %99 |
| `validators/impulse.py`, `validators/wxy.py`, `rules.py`, `api/models.py` | %100 |

Not: Kapsamın yüksek olması anlamlı doğrulama demek değil; bkz. §5 ve §9.

---

## 3. Faz durumu

| Faz | Görev | ROADMAP `[x]` | Kanıtlanan | Onay | Kapı raporu | Bilinen eksik |
|---|---|---|---|---|---|---|
| P0 Temel | 3 | 3 | ruff+pytest [ÇALIŞTIRDIM] | APPROVED | `docs/gates/P0.md` | `make` bu Windows makinesinde yok [ÇALIŞTIRDIM] |
| P1 Veri | 3 | 3 | `test_ohlcv_*` geçiyor [ÇALIŞTIRDIM]; gerçek CSV yüklendi [ÇALIŞTIRDIM] | APPROVED | P1.md | — |
| P2 Pivot | 5 | 5 | pivot testleri geçiyor [ÇALIŞTIRDIM] | APPROVED | P2.md | P2.5 gerçek veri testi **atlanıyor**; Desktop CSV ile çalıştırınca **FAILED** (§6.5) |
| P3 Doğrulayıcı | 8 | 8 | 33 doğrulayıcı testi geçiyor [ÇALIŞTIRDIM] | APPROVED | P3.md | P3.8 fraktal denetçi üretimde kullanılmıyor (§5) |
| P4 Ayrıştırıcı | 5 | 5 | testler geçiyor [ÇALIŞTIRDIM] | APPROVED | P4.md | Atomik yaprak = doğrulanmamış `impulse` (§5); altın testler ihlali kodluyor |
| P5 Puanlama | 5 | 5 | testler geçiyor [ÇALIŞTIRDIM] | APPROVED | P5.md | G-FIB-1/2 `TODO(user)`; `wave3_vs_wave1` hedefinde belgede olmayan 2.618 var [OKUDUM] |
| P6 API+Web | 5 | 5 | API testleri + E2E [ÇALIŞTIRDIM] | APPROVED | **yok** | `docs/gates/P6.md` yazılmamış |
| P7 Etiketleme | 4 | 4 | testler [ÇALIŞTIRDIM]; 11 karar kayıtlı | APPROVED | **yok** | `export_labels.py` %0 kapsam (yalnızca kütüphane test ediliyor) |
| P10 Düzeltme | 6 | 6 | E2E + gerçek CSV'de etiket görünüyor [ÇALIŞTIRDIM] | **yok** | **yok** | P10.6 `[x]` ama **yapılmadı, ertelendi**; commit yok (yalnızca commit'lenmemiş ROADMAP değişikliği) |
| P11 Kalite | 4 | 0 | — | yok | yok | Satırlar `- ` öneksiz → `next_task.py` 0 görev görüyor [ÇALIŞTIRDIM] |
| P12 Arayüz | 6 | 6 | E2E, 2 ekran görüntüsü snapshot'ı [ÇALIŞTIRDIM] | yok | yok | `## ` başlığı yok → betik fazı görmüyor; 6 görev **tek commit** (`2a26c27`); P12.5 "her durum için ekran görüntüsü" yok (yalnızca 2 snapshot); P12.6 "CI'da ekran görüntüsü testi" **yok** (CI web'i hiç çalıştırmıyor) |
| P9 Yayın | 3 | 0 | — | — | — | Dockerfile yok |
| P8 ML | 4 | 0 | — | — | — | Ertelendi (yeterli etiket yok) |

**Görev ↔ commit eşleşmesi** [ÇALIŞTIRDIM `git log`]:
- P0.1–P7.4 ve P10.1–P10.5: her görev için en az bir `Pn.m` commit'i var. P10.5 commit'i `test(P10.5)`, PROGRESS'te `feat(P10.5)` yazıyor (küçük tutarsızlık).
- P10.6: `[x]` ama commit yok, iş yapılmadı (erteleme kararı).
- P12.1–P12.6: tek commit `feat(P12)`; AGENTS.md "her görev = tek commit" kuralı ihlal.
- PROGRESS günlüğünde P10.6 ve P12 satırları biçim dışı (`(…)` içinde, başlık satırının üstünde) ve commit'lenmemiş.
- Faz 12, P10 kapısı onaylanmadan ve Faz 11'den önce yapılmış (AGENTS.md "yalnızca sıradaki görev" ilkesine aykırı; PROGRESS'e göre kullanıcı önceliği).

**"Dosyalarda biten" ile "kanıta göre biten" farkı:**
- Dosyalara göre: P0–P7, P10, P12 bitti.
- Kanıta göre: P0–P3 (doğrulayıcılar tek başına), P5, P6, P7 bitti. **P4 kabul ölçütü ("geçersiz sayım üretilmez") ve P3.8'in amacı fiilen karşılanmıyor**: ayrıştırıcı doğrulanmamış bacağı 5'li etiketliyor ve fraktal denetçiyi kullanmıyor. **P10.6 yapılmadı.** **P12.5 ve P12.6'nın kabul ölçütleri karşılanmıyor.** P2.5 gerçek veriyle doğrulanmadı.

---

## 4. Mimari ve veri akışı

### 4.1 Modül haritası [OKUDUM]

| Modül | Satır | Görev | Genel API | Bağımlılık |
|---|---|---|---|---|
| `rules.py` | 82 | Kural kimliği sözleşmesi | `RuleId` (35), `Violation` | — |
| `data/schema.py` | 79 | OHLCV tipleri | `Candle`, `OHLCVSeries` | — |
| `data/loader.py` | 274 | CSV/Parquet yükleme | `load_csv`, `load_parquet`, `load_ohlcv` | pyarrow, validation |
| `data/validation.py` | 217 | Sıra/yinelenen/boşluk/OHLC tutarlılığı | `validate_ohlcv`, `OHLCVValidationError` | schema |
| `data/synthetic.py` | 218 | Bilinen pivotlu sentetik veri | `generate_synthetic_ohlcv` | schema |
| `pivots/detector.py` | 109 | N-mum fitil uç noktası | `detect_extrema_pivots`, `extract_pivots` | alternation, ties |
| `pivots/alternation.py` | 75 | Tepe/dip dönüşümü | `enforce_alternation` | types |
| `pivots/ties.py` | 82 | Eşit fitil `tie_group` | `mark_tie_groups`, `tie_groups_map` | types |
| `pivots/multiscale.py` | 110 | Çok ölçek, alt küme garantisi | `extract_multiscale_pivots`, `PivotHierarchy` | detector |
| `validators/types.py` | 270 | `Leg`, `Wave`, `Result`, `StructureKind` | — | pivots |
| `validators/impulse.py` | 133 | R-IMP-1..4 | `is_impulse` | types |
| `validators/diagonal.py` | 194 | R-DIA-1..6 | `is_diagonal` | types |
| `validators/zigzag.py` | 116 | R-ZZ-1..3 | `is_zigzag` | types |
| `validators/flat.py` | 190 | R-FLT-1..3 | `is_flat`, `classify_flat` | types |
| `validators/triangle.py` | 106 | R-TRI-1..2 | `is_triangle` | types |
| `validators/wxy.py` | 93 | R-WXY-1..2 | `is_wxy` | types |
| `validators/fractal.py` | 194 | R-FRC-1..3 | `check_leg_fractal`, `check_wave_fractal`, `classify_leg_fractal` | types — **üretimde kullanılmıyor** |
| `parser/candidates.py` | 154 | Bacak gruplamaları, tie varyantları | `generate_leg_groupings`, `resolve_tie_variants` | pivots |
| `parser/recursive.py` | 680 | Özyinelemeli ayrıştırıcı + memo | `RecursiveParser`, `WaveNode`, `parse_pivots` | candidates, tüm doğrulayıcılar (fractal hariç) |
| `parser/decision.py` | 191 | R-DEC-1..4, kısmi yapılar | `analyze_pivots`, `ParseOutcome` | recursive |
| `parser/schema.py` | 258 | JSON şeması | `wave_node_to_dict`, `outcome_to_json`… | recursive |
| `scoring/*` (6 dosya) | 494 | Fib/alternasyon/süre puanı, sıralama, geçersizleşme | `score_count`, `rank_counts`, `compute_invalidation_level` | yaml, parser |
| `api/service.py` | 272 | Uçtan uca akış | `run_analysis` | hepsi |
| `api/app.py` | 183 | FastAPI uçları | `/health`, `/analyze`, `/analysis-jobs`, `/counts/{id}`, `/counts/{id}/decision` | service, store, labeling |
| `api/models.py` / `store.py` | 170 / 64 | Pydantic şemalar, sayım deposu | `AnalyzeRequest/Response`, `CountStore` | pydantic |
| `labeling/*` | 246 | SQLite karar kaydı, dışa aktarım | `SQLiteLabelStore`, export | sqlite3, pyarrow |
| `web/src/App.tsx` | 623 | Tüm UI durumu (`useState`) | — | React |
| `web/src/components/ElliottChart.tsx` | 197 | Grafik, etiket yerleşimi | — | lightweight-charts 5.3 |
| `web/src/waveOverlay.ts` | 180 | Ağaç → çizgi/etiket | `buildWaveOverlay` | — |

Üretimde kullanılmayan genel API'ler (yalnızca tanımlandığı dosyada/testlerde): `check_leg_fractal`, `check_wave_fractal`, `classify_leg_fractal`, `classify_flat`, `generate_candidate_groupings`, `parse_pivots`, `tie_groups_map`, `outcome_from_json`, `outcome_to_json`, `validate_count_tree_dict`, `REGULAR_FLAT_MAX_B_RETRACEMENT` (tanımlı ama hiçbir mantıkta kullanılmıyor). [ÇALIŞTIRDIM `grep -rlw`]

### 4.2 Veri akışı [OKUDUM]

```
CSV (tarayıcıda okunur)            web/src/App.tsx  → runAnalyze() → POST /analysis-jobs
   │
   ▼
FastAPI                            src/elliottlens/api/app.py:87  start_analysis_job() (thread)
   │                                (senkron: app.py:68 analyze())
   ▼
Doğrulama                          api/service.py:72 run_analysis()
                                   └─ data/validation.py  validate_ohlcv()
   ▼
Pivot çıkarma (sayımdan bağımsız)  service.py:94  ölçekler = N × (1, 2, 4)
                                   └─ pivots/multiscale.py:416 extract_multiscale_pivots()
                                       ├─ pivots/detector.py:131 iter_extrema_pivot_scan()  (R-PIV-1, R-MEAS-1)
                                       ├─ pivots/alternation.py:210 enforce_alternation()   (R-PIV-3)
                                       └─ pivots/ties.py:282 mark_tie_groups()              (R-PIV-2)
   ▼
Aday üretimi                       parser/decision.py:122 resolve_tie_variants()  (candidates.py:230)
                                   parser/candidates.py:258 generate_leg_groupings()  (3 ve 5 bacak)
   ▼
Özyinelemeli ayrıştırıcı           parser/recursive.py:217 parse()  (full)  |  :245 parse_recent()  (recent)
                                   └─ :297 _parse_span()  memo anahtarı (start,end,depth,position)
                                       ├─ :318 atomik 1-bacak → IMPULSE + ZIGZAG yaprağı  ⚠ doğrulamasız
                                       ├─ :347 derinlik bitti, 3 bacak → CORRECTIVE (R-FRC-2)
                                       ├─ :429 _evaluate_five_leg()  → is_impulse / is_diagonal×2 / is_triangle / is_wxy
                                       └─ :561 _evaluate_three_leg() → is_zigzag / is_flat / is_wxy
   ▼
Karar                              parser/decision.py:87 analyze_pivots()  (R-DEC-1..4, kısmi yapılar)
                                   api/service.py:231 _combine_outcomes()  (ölçekleri birleştir)
   ▼
Puanlama / sıralama                scoring/ranking.py:121 rank_counts()  → composite.score_count()
                                   scoring/ranking.py:51 compute_invalidation_level()
                                   api/service.py:117-127  recent modda "en yeni bitiş önce" yeniden sıralama
                                   api/service.py:209 _in_progress_wave()  (R-DEC-5)
   ▼
API yanıtı                         parser/schema.py wave_node_to_dict() → api/models.py AnalyzeResponse
                                   kayıt: api/store.py CountStore + labeling SQLiteLabelStore (data/labels.sqlite3)
   ▼
Arayüz                             web/src/waveOverlay.ts buildWaveOverlay()
                                   web/src/components/ElliottChart.tsx  (çizgi + rozet, çakışma kaydırma)
                                   web/src/App.tsx  sağ panel, eylem çubuğu, kısayollar
```

---

## 5. Kural → kod izlenebilirliği

Durum: **UYGULANDI** / **KISMEN** / **YOK** / **KURALDAN SAPIYOR**. Satır numaraları `src/elliottlens/` altına göredir.

| Kimlik | Kod | Test | Durum | Not |
|---|---|---|---|---|
| R-MEAS-1 | `pivots/detector.py:146,154`; doğrulayıcılarda katı `<`/`>` (ör. `validators/impulse.py:66,85`) | `test_pivots_extrema.py::test_detect_extrema_uses_wicks_not_body_and_zero_tolerance`, `test_pivots_ties.py::test_zero_tolerance_near_equal_wicks_are_not_tied` | UYGULANDI | Belgede hâlâ `TODO(user)`; PROGRESS'te `[x]` ama yazılı cevap yok [OKUDUM] |
| R-PIV-1 | `pivots/detector.py:131-160` | `test_pivots_extrema.py::test_detect_extrema_finds_expected_synthetic_pivots` | UYGULANDI | Düz plato pivot sayılmaz (`max_high > min_high`) |
| R-PIV-2 | `pivots/ties.py:282`; seçim `parser/candidates.py:230` | `test_pivots_ties.py::*` (7), `test_parser_decision.py::test_r_dec_3_resolves_tie_groups_without_mutating_pivots` | KISMEN | Seçim "iç sayıma göre" yapılmıyor: bitişik aynı tip pivotların Kartezyen çarpımı alınıp tüm varyantların sayımları birleştiriliyor. Karşı tip pivotla ayrılmış eşit tepeler (`tie_group` ile işaretli, ör. XRP'de bar 340 ve 385/386) için varyant üretilmiyor |
| R-PIV-3 | `pivots/alternation.py:210` | `test_pivots_alternation.py::*` (6) | UYGULANDI | `keep_ties=True` iken eşit fitilli bitişik aynı tip pivotlar bilinçli olarak korunuyor (XRP N=25'te `…HH…` görüldü [ÇALIŞTIRDIM]) |
| R-PIV-4 | — (`ATR` kodda yok) | — | YOK | Yalnızca `RuleId` sabiti; P11.3 |
| R-IMP-1 | `validators/impulse.py:66` | `test_validator_impulse.py::test_r_imp_1_wave2_cannot_exceed_wave1_start` | UYGULANDI | |
| R-IMP-2 | `validators/impulse.py:75` | `::test_r_imp_2_wave3_cannot_be_shortest` | UYGULANDI | Eşitlikte "en kısa" sayılmıyor (R-MEAS-1 ile tutarlı) |
| R-IMP-3 | `validators/impulse.py:85` | `::test_r_imp_3_wave4_cannot_overlap_wave1_territory` | UYGULANDI | |
| R-IMP-4 | `validators/impulse.py:94-128` | `::test_r_imp_4_internal_structure_and_leg_count` | KISMEN | Doğrulayıcı yalnızca **etikete** bakıyor; ayrıştırıcı bu etiketi atomik bacağa doğrulamadan veriyor (`parser/recursive.py:322-331`) |
| R-DIA-1 | `validators/diagonal.py:225` | `test_validator_diagonal.py::test_r_dia_1_…` | UYGULANDI | |
| R-DIA-2 | `validators/diagonal.py:268-286` | `::test_r_dia_2_ending_diagonal_structure_contracting_and_expanding` | UYGULANDI | Genişleyen kama kabul ediliyor; belgede `TODO(user)`, PROGRESS'te cevapsız `[x]` → kabul edildiği **[VARSAYIM]** |
| R-DIA-3 | `validators/diagonal.py:295-322` | `::test_r_dia_3_…` | UYGULANDI | |
| R-DIA-4 | `validators/diagonal.py:244-259` | `::test_r_dia_4_waves_2_and_4_cannot_be_flat` | UYGULANDI | 2 ve 4 `FLAT` ise ihlal; `ZIGZAG/WXY/CORRECTIVE` dışı her şey de ihlal |
| R-DIA-5 | `validators/impulse.py:18-24` (W1'de `ENDING_DIAGONAL`), `validators/diagonal.py:163-169,288` | `::test_r_dia_5_ending_diagonal_allowed_as_wave_1_but_not_wave_3` | UYGULANDI | |
| R-DIA-6 | `validators/diagonal.py:235` | `::test_r_dia_6_wave2_cannot_exceed_wave1_start` | UYGULANDI | Belgede `TODO(user)` |
| R-ZZ-1 | `validators/zigzag.py:258-278` | `test_validator_zigzag.py::test_r_zz_1_…` | KISMEN | R-IMP-4 ile aynı sorun: A/C "impulse" etiketi atomik bacaktan geliyor |
| R-ZZ-2 | `validators/zigzag.py:281` | `::test_r_zz_2_…` | UYGULANDI | |
| R-ZZ-3 | `validators/zigzag.py:291-305` | `::test_r_zz_3_…` | UYGULANDI | Kısalmış C yalnızca 5 alt dalga varsa (kullanıcı cevabıyla uyumlu) |
| R-FLT-1 | `validators/flat.py:66-87` | `test_validator_flat.py::test_r_flt_1_…` | KISMEN | Etiket kaynağı sorunu aynı |
| R-FLT-2 | `validators/flat.py:21,96` (`0.80`) | `::test_r_flt_2_regular_flat_80_percent_retracement_threshold` | **KURALDAN SAPIYOR** | Belge `%90` diyor, kod `%80`. PROGRESS'te kullanıcı "%80 onaylı" demiş ama tek doğruluk kaynağı güncellenmemiş |
| R-FLT-3 | `validators/flat.py:23,105,123-156` (`1.38`) | `::test_r_flt_3_…` | UYGULANDI | `1.38` belgede "öneri"; PROGRESS'te cevapsız `[x]` → onay **[VARSAYIM]** |
| R-TRI-1 | `validators/triangle.py:251-291` | `test_validator_triangle.py::test_r_tri_1_…` (2) | **KURALDAN SAPIYOR** (ek kısıt) | Belgede olmayan "E, C'nin ötesine geçemez" kısıtı eklenmiş (`:285-291`) |
| R-TRI-2 | `validators/triangle.py:232-240` | `::test_r_tri_2_only_allowed_in_wave_4_b_or_x` | KISMEN | Kökte `position=None` → üçgen her yerde kabul. Ayrıştırıcı 5 bacaklı **her** ebeveynin çocuklarına `IMPULSE_POSITIONS` (1..5) veriyor (`parser/recursive.py:448`); üçgen/WXY ebeveynlerde konum yanlış |
| R-WXY-1 | `validators/wxy.py:340-368` | `test_validator_wxy.py::test_r_wxy_1_…` (2) | UYGULANDI (belge eksik) | Fiyat/geometri kısıtı yok; belge de tanımlamıyor. Sonuç: her 4 alternatif pivot geçerli WXY (§6.3) |
| R-WXY-2 | `validators/wxy.py:369-378` | `::test_r_wxy_2_…` | UYGULANDI | |
| R-FRC-1 | `validators/fractal.py:73-162` | `test_validator_fractal.py::test_r_frc_1_…` (2) | **KURALDAN SAPIYOR** (üretimde) | Denetçi doğru ama ayrıştırıcıda/serviste hiç çağrılmıyor [ÇALIŞTIRDIM `grep`] |
| R-FRC-2 | `parser/recursive.py:345-363`; `validators/fractal.py:68,97` | `::test_r_frc_2_…` | KISMEN | Derinlik bitince 3 bacaklı aralık `CORRECTIVE` sayılıyor. Ama aynı bacak daha ince ölçekte 3'lü görünse bile kaba ölçekte atomikse `impulse` etiketleniyor (§6.4) |
| R-FRC-3 | `parser/recursive.py:318-343` | `::test_r_frc_3_…` (yalnızca doğrulayıcı) | **KURALDAN SAPIYOR** | İç yapısı doğrulanmamış atomik bacak `IMPULSE` etiketi alıyor; "belirsiz" dönmüyor |
| R-DEC-1 | `parser/decision.py:60-72,179` | `test_parser_decision.py::test_r_dec_1_…` | KISMEN | "En az zorlayan" ölçülmüyor; sıralama alternasyon + yapı önceliği; API'de puana, `recent`'ta tazeliğe göre yeniden sıralanıyor |
| R-DEC-2 | `parser/decision.py:158-177` | `::test_r_dec_2_…` | KISMEN | Karar katmanı zorla itki üretmiyor ✔. Ama doğrulanmamış yapraklar sayesinde "geçerli" itki/WXY bulunuyor; `recent`'ta düzeltici/belirsiz sonucu pratikte hiç dönmüyor |
| R-DEC-3 | `parser/candidates.py:230-247`, donmuş `Pivot` | `::test_r_dec_3_…` | UYGULANDI | Ayrıştırıcı pivotu değiştiremiyor |
| R-DEC-4 | `parser/decision.py:75-84,139` | `::test_r_dec_4_…` | KISMEN | Kesiklik algılanmıyor; istemcinin `truncated_start` bayrağına bağlı |
| R-DEC-5 | `api/service.py:209-228`, `api/models.py:77` | `test_api_analyze.py` (P10.3 testleri) | KISMEN | `in_progress` üretiliyor ✔; ancak geçersizleşme ile son fiyat karşılaştırılmıyor (XRP'de son fiyat 0,7349 < geçersizleşme 0,8111, uyarı yok) |
| R-DEC-6 | — (tersine: `parser/recursive.py:264` en kısa, `api/service.py:117-127` en yeni) | — | YOK (aksi uygulanıyor) | P11.1 |
| R-DEC-7 | — | — | YOK | Ağaç en fazla 2 düzey; alt derece daha ince ölçeğe inmiyor. P11.2 |
| R-USR-* | — | — | — | Tanımlı kullanıcı kuralı yok |
| G-ALT-1 | `scoring/alternation.py` | `test_scoring_alternation.py` (3) | UYGULANDI | |
| G-FIB-1 | `config/scoring.yaml` `wave2/4_retracement` | `test_scoring_fibonacci.py` (3) | UYGULANDI | `TODO(user)` |
| G-FIB-2 | `config/scoring.yaml` `wave3_vs_wave1` | aynı | KISMEN | Belgede olmayan `2.618` hedefi eklenmiş |
| G-TIME-1 | `scoring/time_ratio.py` | `test_scoring_time_ratio.py` (3) | UYGULANDI | |

### 5.1 Özel incelemeler

**R-MEAS-1** [OKUDUM]: Pivot tespiti `highs[idx] == max_high` (tam eşitlik, tolerans yok). Doğrulayıcılar katı karşılaştırma kullanıyor; tam eşitlik ihlal değil (ör. `impulse.py:66` `w2.end.price < w1.start.price`). Belgedeki varsayılanla uyumlu. Tolerans sabiti yok.

**R-PIV-1..4** [OKUDUM]: Pivot fonksiyonları saf ve deterministik; girişleri yalnızca `OHLCVSeries` ve `n`. Ayrıştırıcı/servis pivotları geri yazmıyor (`Pivot` `frozen=True`). Pivot katmanı sayımdan bağımsız. `tie_group` işaretleniyor, ama seçim §5 tablosundaki gibi yalnızca bitişik aynı tip koşularda ve "tüm varyantların birleşimi" şeklinde; iç sayıma dayalı bir seçim mantığı yok. R-PIV-4 yok.

**R-FRC-1..3 (en önemli)** — kod izi ve deney [ÇALIŞTIRDIM]:
- Kod izi: `_parse_span` iki pivotluk aralıkta (`span_len == 1`) **hiçbir kontrol yapmadan** `IMPULSE` ve `ZIGZAG` yaprağı döndürüyor (`parser/recursive.py:318-343`, `allow_atomic_leaves=True` varsayılan). `_node_to_leg` bu yaprağı `structure=IMPULSE`, `subwaves=()` olan bir `Leg`'e çeviriyor (`:153-173`). `is_impulse` yalnızca `structure` alanına bakıyor. `check_leg_fractal` tam bu durumda `R-FRC-3` ihlali verirdi, ama hiç çağrılmıyor.
- Deney A: 6 atomik pivot (`100→120→110→140→130→150`), `max_depth=2` → `status=counted`, 4 sayım; #1 `impulse`, çocukları `1 impulse (0 alt dalga), 2 zigzag (0), 3 impulse (0), 4 zigzag (0), 5 impulse (0)`.
- Deney A′: Aynı girdi, `allow_atomic_leaves=False` → `corrective_or_uncertain`, 0 sayım.
- Deney A″: `check_leg_fractal(Leg(..., IMPULSE))` → `R-FRC-3: Leg lacks verified internal subwaves and cannot be labeled 5-wave (impulse); result is uncertain`. Yani doğru cevabı veren kod var, ama devre dışı.
- Deney B: 1. dalganın içi 3 bacak (A-B-C) olan 8 pivot → ayrıştırıcı bu gruplamayı itki 1'i olarak kabul etmiyor ✔. Ama başka bir gruplamada (`0→3` atomik bacak = "1", `3→15` = "2" WXY) yine `impulse` buluyor. Bu sayımda 2. dalganın içindeki X tepesi (120) 1. dalganın sonunu (112) aşıyor; bunu engelleyen bir kural belgede yok.
- Sonuç: **Geometrik olarak 3'lü görünen bacak, pivot ölçeği kabaysa 5'li etiketlenebiliyor; iç yapı doğrulanamadığında "belirsiz" yerine etiket üretiliyor.** Gerçek veri örneği §6.4'te.

**R-DIA-4/5** [OKUDUM]: İkisi de doğrulayıcıda var ve test ediliyor (`diagonal.py:244-259`, `impulse.py:18-24`, `diagonal.py:163-169`).

**R-DEC-2** [ÇALIŞTIRDIM]: Karar katmanı geçerli sayım yoksa `corrective_or_uncertain` / `düzeltici/belirsiz` döndürüyor (`full` mod XRP'de görüldü). Zorla itki **karar katmanında** yok. Ancak doğrulanmamış yapraklar nedeniyle "geçerli" itki/WXY sayımları kolayca oluşuyor. Bu, R-DEC-2'nin amacını dolaylı yoldan deliyor.

**Faz 11 maddeleri** [ÇALIŞTIRDIM]: R-DEC-5/6/7 ve R-PIV-4 kural belgesine yalnızca **commit'lenmemiş** bir değişiklikle, Bölüm 8'in altına biçimsiz bir talimat bloğu olarak eklenmiş ("A) docs/elliott_rules.md dosyasına ekle (sen yapıyorsun, ajan dokunmaz)…"). Kimlikler `RuleId`'ye P10.3 commit'inde (`750aaf8`) eklenmiş. Commit'li HEAD belgesinde 31, kodda 35 kimlik var; fark `R-DEC-5, R-DEC-6, R-DEC-7, R-PIV-4`. Yani temiz checkout'ta `test_every_doc_rule_id_is_defined_in_code` **kırmızı** olur (belge HEAD'den çıkarılıp aynı regex ile karşılaştırıldı). Kodda yalnızca R-DEC-5 davranışı var; R-DEC-6/7 ve R-PIV-4 yok.

**Açık `TODO(user)` maddeleri (9)** [ÇALIŞTIRDIM]: R-MEAS-1, R-DIA-2, R-DIA-6, R-ZZ-3, R-FLT-2, R-FLT-3, G-FIB-1, G-FIB-2, R-PIV-4. İlk altısı PROGRESS'te `[x]` kapatılmış ama belge metni güncellenmemiş. R-MEAS-1, R-DIA-2, R-DIA-6 ve R-FLT-3 için yazılı cevap da yok.

---

## 6. Gerçek veri deneyi

Veri: `C:\Users\ASUS\Desktop\xrpusdt_5m.csv` (repo dışında; `data/` altında CSV yok). 1.000 mum, 2026-12-01 12:30 → 2026-12-04 23:45 UTC. En yüksek: bar 99 (0,9621); en düşük: bar 991 (0,6461). Çağrı: `api.service.run_analysis` (`max_depth=2`). [ÇALIŞTIRDIM]

### 6.1 Özet tablo [ÇALIŞTIRDIM]

| N (ölçekler) | Mod | Süre | Pivot (ölçek başına) | Gruplama | Geçerli sayım | Sonuç |
|---|---|---|---|---|---|---|
| 15 (15/30/60) — arayüz varsayılanı | recent | 0,03 sn | 37 / 16 / 10 | 68 | 2 | `counted` |
| 15 | full | 0,91 sn | 37 / 16 / 10 | 76.122 | **0** | `corrective_or_uncertain`, 210 kısmi yapı |
| 10 (10/20/40) — API varsayılanı | recent | 0,03 sn | 54 / 30 / 12 | 8 | 4 (3 gösterilir) | `counted` |
| 10 | full | **9,15 sn** | 54 / 30 / 12 | **1.058.968** | **0** | `corrective_or_uncertain`, 178 kısmi yapı |

### 6.2 #1 sayım (N=15, recent) [ÇALIŞTIRDIM]

- Yapı: `wxy`, pivotlar `[846, 876, 960, 967]` → mum aralığı 846–967 (**121 mum**, verinin %12'si), 2026-12-04 11:00 → 21:05.
- Ağaç derinliği: 2 (kök + üç atomik yaprak `W/X/Y = zigzag`, hiçbirinin alt dalgası yok).
- Puan (güven): **0,4744**. #2 sayım (`wxy` 658–876, 218 mum) puanı **0,4882**, yani daha yüksek puanlı sayım ikinci sırada.
- Geçersizleşme: 0,8111 (`R-WXY-1`, "pattern origin"). Sayımın kendi X bacağı 0,761'e inmiş, son fiyat 0,7349. Gösterilen geçersizleşme seviyesi **zaten aşılmış**.
- `in_progress`: 967 → 999, 0,7828 → 0,7349. Gerçek dip (bar 991, 0,6461) hiçbir sayımda yok.
- N=10 recent #1: `wxy` 901–967 (66 mum), puan 0,4969; #2 `zigzag` 793–960 puan **0,8417** (en yüksek puan, ama 2. sırada).

JSON kesiti (N=15 recent, rank 1):
```json
{"rank": 1, "confidence": 0.4744, "score_breakdown": {"total": 0.4744, "fibonacci": 0.5, "alternation": 0.5, "time_ratio": 0.3721},
 "invalidation": {"price": 0.8111, "rule_id": "R-WXY-1", "reason": "Break beyond pattern origin (0.8111) invalidates combination"},
 "in_progress": {"label": "?", "start_index": 967, "end_index": 999, "start_price": 0.7828, "current_price": 0.7349, "rule_id": "R-DEC-5"},
 "tree": {"degree": 0, "label": "root", "structure": "wxy", "pivot_indices": [846, 876, 960, 967], "rules_used": ["R-WXY-1", "R-WXY-2"],
  "children": [
   {"degree": 1, "label": "W", "structure": "zigzag", "pivot_indices": [846, 876], "rules_used": ["R-MEAS-1"], "children": []},
   {"degree": 1, "label": "X", "structure": "zigzag", "pivot_indices": [876, 960], "rules_used": ["R-MEAS-1"], "children": []},
   {"degree": 1, "label": "Y", "structure": "zigzag", "pivot_indices": [960, 967], "rules_used": ["R-MEAS-1"], "children": []}]}}
```

### 6.3 "Amatör sayım" sorununun kök nedeni (kod düzeyinde) [ÇALIŞTIRDIM + OKUDUM]

Sorun doğrulandı. Üç halka var:
1. **`RecursiveParser.parse_recent`** (`parser/recursive.py:245-275`): `start_pos` değerini `end_pos - 3`'ten geriye doğru tarıyor ve **ilk** geçerli sonucu döndürüyor. Yani en kısa (4 pivotluk) son ek önce deneniyor.
2. **Atomik yaprak + `is_wxy`** (`recursive.py:318-343`, `validators/wxy.py:358-378`): 4 pivotun 3 bacağı da atomik, `ZIGZAG` yaprağı alıyor. `is_wxy` yalnızca "W/Y basit düzeltme, X düzeltici" etiketlerine bakıyor, fiyat ilişkisine bakmıyor. Bu yüzden **ilk denenen 4 pivot her zaman geçerli WXY**. Kanıt: rastgele 500 alternatif 4-pivot dizisinin **500/500**'ü geçerli WXY verdi. Uç örnek `100 → 101 → 50 → 51` (X, W'nin 51 katı) → `counted ['wxy']`.
3. **Sıralama** (`api/service.py:117-127`): `recent` modda sayımlar `(-end_pivot_index, -confidence, rank)` ile yeniden sıralanıyor; en yeni biten öne geçiyor. Ayrıca `rank_counts` `top_k` kesimini bu yeniden sıralamadan **önce** yapıyor (`scoring/ranking.py:160`), ekrana yalnızca puanca ilk 3 gelenler giriyor.

Sonuç: `recent` #1 = son ölçekteki son 4 pivot üzerinde önemsiz bir WXY. Bu R-DEC-6'nın tam tersi.

### 6.4 İç yapısı 3'lü görünen bacağın 5'li etiketlenmesi — gerçek örnek [ÇALIŞTIRDIM]

N=10 isteğinde (ölçekler 10/20/40) #2 sayım `zigzag 793–960` (A=impulse, B=zigzag, C=impulse), **N=20 ölçeğinden** geliyor:
- **A bacağı = bar 793 → 846** (2026-12-04 06:35 → 11:00), `impulse`, 0 alt dalga. N=20'de arada pivot yok (atomik). Daha ince N=10'da içeride 2 pivot var: `793 H 0,8542 → 816 L 0,8187 → 839 H 0,8302 → 846 L 0,8111`, yani **geometrik olarak 3 bacak**. R-FRC-2 gereği düzeltici sayılmalı, R-FRC-3 gereği 5'li etiketlenemez.
- **C bacağı = bar 876 → 960** (13:30 → 20:30), `impulse`, 0 alt dalga. N=10'da içeride `901 L, 909 H` → `876 H → 901 L → 909 H → 960 L`, yine **3 bacak**.
- Yani "5-3-5 zigzag" olarak sunulan yapının A ve C bacakları bir alt ölçekte 3'lü görünüyor. Ayrıştırıcı çok ölçekli hiyerarşiyi bacak doğrulaması için kullanmıyor; her ölçek ayrı ayrı ayrıştırılıyor (`api/service.py:105-113`).

### 6.5 Altın fixture'lar [ÇALIŞTIRDIM + OKUDUM]

- `tests/golden/xrp_c_5m_pixel_pivots_N25.json` iki testte kullanılıyor (`test_golden_xrp_pivots.py`, `test_golden_counts.py::test_golden_xrp_n25_pivots_produce_only_valid_counts`); 3 test geçiyor. Ancak geçen testler pikselden **sentetik seri üretip** aynı pivotları geri buluyor (döngüsel; gerçek veriyi sınamıyor). Gerçek veri testi (`test_golden_xrp_real_ohlcv_when_provided_in_data_dir`) `data/xrp_c_5m.csv` olmadığı için **atlanıyor**.
- Desktop CSV ile çalıştırınca (`ELLIOTTLENS_XRP_GOLDEN_OHLCV=…/xrpusdt_5m.csv`): **FAILED**. N=25'te 22 pivot (`LHLHLHLHLHHLHLHLHLHLHL`), fixture 14 pivot (`HLHL…`). Bu CSV'nin ekran görüntüsündeki "XRP (C)" penceresiyle aynı veri olup olmadığını bilmiyorum **[VARSAYIM: büyük olasılıkla farklı pencere]**. Bu yüzden başarısızlık motor hatası olarak yorumlanmamalı.
- `tests/golden/verified_wave_counts.json`: 8 senaryo, hepsi **sentetik fiyat listesi** (insan tarafından gerçek grafikte doğrulanmış sayım değil). `bullish_impulse_basic` ve `bearish_impulse_basic` 6 atomik pivottan `impulse` üretilmesini **zorunlu** kılıyor. Bu, R-FRC-3 ihlalini test olarak sabitliyor. `_assert_tree_strictly_valid` (`test_golden_counts.py:50-100`) fraktal denetçiyi çağırmıyor.

---

## 7. Arayüz durumu

**Başlatma** [ÇALIŞTIRDIM]:
```bash
# API (etiket DB'sini ayrı tutmak için ELLIOTTLENS_LABELS_DB önerilir)
PYTHONPATH=src .venv312/Scripts/python.exe -m uvicorn elliottlens.api.app:app --port 8000
# Web
cd web && npx vite          # http://localhost:5173
# E2E (bu makinede Vite yalnızca localhost/IPv6'da dinliyor; Playwright varsayılanı 127.0.0.1)
ELLIOTTLENS_E2E_BASE_URL=http://localhost:5173 npx playwright test --workers=1
```
README'deki komutla (`baseURL` 127.0.0.1) E2E bu makinede bağlanamaz: `curl 127.0.0.1:5173` → 000, `localhost:5173` → 200 [ÇALIŞTIRDIM].

**Bileşenler** [OKUDUM]: `App.tsx` (623 satır; üst bar, sağ panel, eylem çubuğu, yardım, durum çubuğu tek dosyada), `ElliottChart.tsx` (grafik + HTML rozet katmanı), `waveOverlay.ts` (ağaç → çizgiler/etiketler), `countSelection.ts`, `reviewReasons.ts`.
**Durum yönetimi**: Yalnızca `useState` (20+ durum, tek bileşende). Şartnamedeki "tek yerde (örn. zustand)" karşılanmıyor.
**Grafik**: lightweight-charts 5.3; dalga çizgileri ayrı line series, etiketler HTML rozet (`ElliottChart.tsx:117-145`).
**Çakışma çözümü**: Var ama basit. Aynı x civarındaki rozet dikeyde 18 px adımlarla en fazla 8 kez kaydırılıyor (`ElliottChart.tsx:131-138`).
**Etiketleme akışı**: Onayla/Reddet/Düzelt + 5 ret nedeni; kısayollar `A/R/E/Enter/←/→/1–5/?` (`App.tsx:147-194`). E2E ile `A` ve `R+Enter` doğrulandı (API taklitli) [ÇALIŞTIRDIM].
**SQLite şeması** [ÇALIŞTIRDIM salt-okuma]: `schema_migrations(version, applied_at)`, `counts(count_id PK, payload_json, created_at)`, `decisions(decision_id PK AI, count_id FK→counts ON DELETE CASCADE, decision CHECK IN ('approve','reject','correct'), reason, created_at)`. Kayıt: 36 sayım, 11 karar (5 sayım). PROGRESS'e göre kullanıcı mevcut onayları güvenilir bulmuyor.

**Ekran görüntüleri** [ÇALIŞTIRDIM] (repo dışında, geçici klasörde):
- `C:\Users\ASUS\AppData\Local\Temp\claude\s\701374851356\scratchpad\ui_empty_1440x900.png`
- `C:\Users\ASUS\AppData\Local\Temp\claude\s\701374851356\scratchpad\ui_xrp_recent_1440x900.png`. Gerçek CSV ile: 4 rozet, durum çubuğu "2 sayım · 37 pivot · Güncel yapı · N 15 · wxy %47.4", `scrollHeight=innerHeight=900`, konsol hatası 0.

**`docs/design/frontend_brief.md` kabul kontrol listesi** (insan işaretleyecek; benim gözlemim):

| Madde | Durum | Kanıt |
|---|---|---|
| 1440×900'de sayfa kaydırması yok, grafik baskın | Karşılanıyor | [ÇALIŞTIRDIM] scrollHeight 900; ekran görüntüsü |
| Eğitim paragrafı ana ekranda yok, `?` ile açılıyor | Karşılanıyor | [ÇALIŞTIRDIM] ekran görüntüsü + E2E "help opens with the question mark" |
| Etiketler çakışmıyor, tepe/dip yönü doğru, renkler tutarlı | Kısmen | [ÇALIŞTIRDIM] tek derecede çakışma yok, yön doğru. Gerçek veride ağaç 1 etiket düzeyi ürettiği için çok dereceli çakışma sınanamadı |
| Derece aç/kapa çalışıyor | Kodda var, test yok | [OKUDUM] `App.tsx:186-189`, onay kutuları; E2E kapsamıyor |
| Sağ panel: liste, ağaç, kural uyumu, geçersizleşme dolu | Karşılanıyor (içerik zayıf) | [ÇALIŞTIRDIM] ekran görüntüsü; geçersizleşme seviyesi mantıksal olarak hatalı (§6.2) |
| Klavye kısayolları karar kaydediyor | Karşılanıyor | [ÇALIŞTIRDIM] E2E (API taklitli) |
| Boş/yükleniyor/hata/sayım-yok durumları ayrı | Karşılanıyor | [ÇALIŞTIRDIM] 4 ayrı E2E testi |
| Konsol hatası yok; Playwright ekran görüntüsü testleri CI'da geçiyor | Kısmen | Konsol hatası 0 [ÇALIŞTIRDIM]. **CI web/Playwright çalıştırmıyor** [OKUDUM `ci.yml`]; snapshot'lar yalnızca `-win32` adıyla var, Linux CI'da eşleşmez |

Şartnamede olup bulunamayanlar [OKUDUM `grep`]: pivot üzerine gelince tooltip (oran/geri alım), kaydedildi bildirimi + **geri al**, lucide ikonları (bağımlılık yok), kural kimliğine tıklayınca belge metni (yalnızca `<details>` var), "yalnızca görünür aralıkta çizim" garantisi. Ayrıca dosya seçici tarayıcının İngilizce "Choose File" düğmesini gösteriyor.

---

## 8. Claude Code geçiş envanteri (öneri; hiçbiri oluşturulmadı)

Gözlem [ÇALIŞTIRDIM]: Bu Claude Code oturumu `AGENTS.md`'yi proje talimatı olarak otomatik yükledi. `AGENTS.md` içindeki `@docs/elliott_rules.md` içe aktarımı da çalışıyor.

| Antigravity kaynağı | Claude Code karşılığı (öneri) | Not |
|---|---|---|
| `AGENTS.md` | `CLAUDE.md` → tek satır `@AGENTS.md` (+ `@.agents/rules/domain.md`, `@.agents/rules/engineering.md`) | Tek kaynak AGENTS.md kalır; diğer araçlarla uyum korunur |
| `.agents/rules/*.md` | `CLAUDE.md` içinden `@` importu | Ayrı kopya tutma, sapma riski |
| `.agents/workflows/autopilot.md` | `.claude/commands/autopilot.md` (veya `.claude/skills/autopilot/SKILL.md`) | Ön bilgi `description` aynen taşınabilir; `make verify` yerine çapraz platform komut |
| `.agents/workflows/phase-gate.md` | `.claude/commands/phase-gate.md` | "APPROVED yazma" yasağını hook ile zorla |
| `.agents/workflows/unblock.md` | `.claude/commands/unblock.md` | |
| (yok) doğrulama kapısı | `.claude/settings.json` → `Stop` veya `PreToolUse(Bash: git commit*)` hook: `python -m ruff check . && python -m pytest -q` | `make` bu makinede yok; hook doğrudan Python çağırmalı |
| (yok) kural belgesi koruması | `PreToolUse` hook veya `permissions.deny`: `Edit(docs/elliott_rules.md)`, `Write(docs/elliott_rules.md)` | AGENTS.md ilke 1'i mekanik hale getirir |
| (yok) onay koruması | `PreToolUse(Edit/Write PROGRESS.md)` hook: yeni `APPROVED:` satırı içeren düzenlemeyi reddet | "Faz onayını yalnızca insan yazar" |
| izinler | `permissions.allow`: `Bash(python -m pytest*)`, `Bash(python -m ruff*)`, `Bash(python scripts/next_task.py)`, `Bash(git status*)`, `Bash(git diff*)`, `Bash(git log*)`, `Bash(npm run *)`, `Bash(npx playwright test*)` · `ask`: `Bash(git push*)`, `Bash(git commit*)` | Otonom döngüde gereksiz soru azalır |
| `Makefile` | Korunabilir, ama `scripts/verify.py` (veya `python -m` tabanlı komut) eklenmeli | Windows'ta `make` yok [ÇALIŞTIRDIM] |

**`scripts/next_task.py`** [ÇALIŞTIRDIM]: Claude Code'dan bağımsız, saf Python, 5 birim testi geçiyor, şu an `GATE P10` (çıkış 2) döndürüyor. **Ancak ROADMAP'in güncel hâlini doğru okumuyor**:
- `TASK_RE = ^-\s+\[( |x)\]\s+(P\d+\.\d+)` (`next_task.py:14`). Faz 11/12 satırları `[ ] P11.1 …` (başında `- ` yok) ve Faz 12 başlığı `## ` olmadan yazılmış.
- Simülasyon: `APPROVED: P10` eklenince → `GATE P11` (P11'in 4 görevi atlanıyor); `APPROVED: P11` eklenince → `TASK P9.1`. Faz 12 hiç görünmüyor.
- Testler bu biçim hatasını yakalamıyor (yalnızca sentetik küçük ROADMAP ile test ediliyor).

**Otonom döngü riskleri**:
1. ROADMAP biçim kırılganlığı (yukarıda) → yanlış faz kapısı veya görev atlama.
2. `PROGRESS.md` "Güncel görev"/günlük biçimi bozulmuş; günlük satırları elle eklenmiş, sıralama tutarsız.
3. Kural belgesi commit'lenmemiş değişiklik taşıyor; temiz checkout'ta sözleşme testi kırmızı.
4. İki sanal ortam: `.venv` = Python **3.14** (PATH'teki `python` bu), `.venv312` = 3.12 (proje hedefi). Ajan yanlış yorumlayıcıyla doğrulama yapabilir.
5. Dal stratejisi: P6.3'ten beri her şey tek özellik dalında (21 commit, 7'si push edilmemiş); `main` P6.2'de. Antigravity dönemindeki "görev başına dal + merge" alışkanlığı P6.3'te bırakılmış.
6. 8 görev/oturum sınırı ve "aynı hatada 3 deneme" kuralı yalnızca talimatla korunuyor; hook yok.
7. Yeşil test ≠ kurala uygunluk (§6.5). Otonom ajan yanlış davranışı koruyan testleri "kırmızıya çevirmemek" için gevşetme baskısıyla karşılaşacak (AGENTS.md "testi gevşetme" kuralıyla çatışma). İnsan kararı gerekiyor.
8. CI durumu doğrulanamadı: `gh` oturumu açık değil **[VARSAYIM: CI son push'ta yeşil]**.

---

## 9. Riskler, öneriler, açık sorular

### 9.1 En kritik 5 sorun (etki × çaba)

| # | Sorun | Etki | Çaba | Kanıt |
|---|---|---|---|---|
| 1 | Atomik bacak doğrulamasız `impulse`/`zigzag` etiketleniyor; fraktal denetçi üretimde kullanılmıyor | Çok yüksek (projenin temel ilkesi) | Orta (ayrıştırıcı + altın testler değişir) | `parser/recursive.py:318-343`; Deney A/A′/A″; XRP 793–846 ve 876–960 (§6.4) |
| 2 | `is_wxy` fiyat kısıtsız → her 4 pivot geçerli WXY; geçersizleşme seviyesi anlamsız | Yüksek (recent #1 her zaman önemsiz) | Düşük–orta (önce kural belgesine kısıt eklenmeli) | `validators/wxy.py:358-378`; 500/500 deneyi; `scoring/ranking.py:101-105` |
| 3 | `recent` = en kısa son ek + tazelik sıralaması (R-DEC-6'nın tersi) | Yüksek (kullanıcının "amatör sayım" şikâyeti) | Düşük | `parser/recursive.py:264-275`, `api/service.py:117-127`; XRP #1 121 mum, puanca düşük olan önde |
| 4 | `full` mod gerçek veride sonuçsuz ve pahalı; hiyerarşi (R-DEC-7) yok | Yüksek (büyük resim yok) | Yüksek (P11.2 kapsamı) | N=10: 1,06 M gruplama / 9,15 sn / 0 sayım; ağaç derinliği ≤ 2 |
| 5 | Süreç/durum bütünlüğü: `next_task.py` P11/P12'yi göremiyor; kural belgesi commit'siz; R-FLT-2 belge %90 / kod %80; altın testler ihlali kodluyor; dal birleştirilmemiş | Yüksek (otonom döngü yanlış ilerler) | Düşük | §3, §5.1, §8 simülasyonu |

### 9.2 Teknik borç

- **Kural ↔ kod uyumsuzlukları**: R-FLT-2 (`validators/flat.py:21`, 0.80 ≠ belge 0.90); R-TRI-1 ek kısıtı (`validators/triangle.py:285-291`); G-FIB-2'de 2.618 (`config/scoring.yaml`); R-TRI-2 konum eşlemesi (`parser/recursive.py:448`, WXY/üçgen çocuklarına 1..5 konumu veriliyor).
- **"Kodu kurala uydurma" şüphesi**: `allow_atomic_leaves=True` varsayılanı ve `bullish_impulse_basic` altın senaryosu (`tests/golden/verified_wave_counts.json`). Kuralı sağlayan çözüm (`allow_atomic_leaves=False`) sayım üretmediği için varsayılanın açık bırakıldığı izlenimi veriyor **[VARSAYIM: geliştirme sırasındaki niyet]**.
- **"Pivotu sayıma uydurma"**: Bulunmadı. Pivot katmanı saf; ayrıştırıcı pivot üretmiyor/değiştirmiyor; `in_progress` sentetik pivot eklemiyor (`api/service.py:209-228`).
- **Yanlış soyutlama / tekrar**: `_evaluate_five_leg` ve `_evaluate_three_leg` içinde 8 kez neredeyse aynı `WaveNode(...)` bloğu (`parser/recursive.py:469-650`). Doğrulayıcı-yapı eşlemesi `tests/test_golden_counts.py:83-98` içinde ayrıca kopyalanmış. `_node_sort_key` "özel" ama 3 modülde import ediliyor.
- **Kombinatorik kırpma**: `by_struct` her çocuk için yapı başına tek temsilci tutuyor (`parser/recursive.py:452-457`). Geçerli alternatif alt sayımlar sessizce düşüyor.
- **Sahte ilerleme**: `api/service.py:101-103` ilerlemeyi analizden önce %100 bildiriyor.
- **İş durumu bellekte**: `api/app.py:48` `jobs` sözlüğü hiç temizlenmiyor (uzun oturumda bellek büyür).
- **`confidence` adı yanıltıcı**: Yalnızca yönerge puanı (fib/alternasyon/süre); olasılık değil, ama arayüzde "Güven %47.4" olarak gösteriliyor.
- **Tür denetimi zorlanmıyor**: AGENTS.md "tür ipuçları zorunlu" diyor ama mypy/pyright yok, ruff `ANN` kapalı.
- **Web**: 623 satırlık tek bileşen; lint yok; CI'da web yok.

### 9.3 Sıradaki 5 somut aksiyon (öncelik sırasıyla)

1. **(İnsan) Kural belgesini temizle ve commit'le.** R-DEC-5/6/7 ve R-PIV-4'ü ilgili bölümlere `- **R-…**` biçiminde taşı, cevaplanmış `TODO(user)` metinlerini (R-MEAS-1, R-DIA-2, R-DIA-6, R-ZZ-3, R-FLT-2=%80?, R-FLT-3) güncelle. **Bitti ölçütü:** temiz checkout'ta `pytest tests/test_rules_contract.py` yeşil ve belgede yalnızca bilinçli açık `TODO(user)` kalıyor.
2. **ROADMAP Faz 11/12 biçimini düzelt.** `- [ ]` öneki ve `## Faz 12 — …` başlığı ekle; `next_task.py`'ye gerçek ROADMAP üzerinde koşan bir test ekle. **Bitti ölçütü:** `APPROVED: P10` eklenmiş kopyada `next_task.py` → `TASK P11.1 …`.
3. **Fraktal tutarlılığı ayrıştırıcıya bağla (P11.2'den önce ayrı görev).** Atomik bacak `UNKNOWN` olsun, bir alt ölçeğin pivotlarıyla iç yapısı doğrulansın, her aday ağaç `check_wave_fractal`'dan geçsin; `bullish_impulse_basic` vb. senaryolar iç pivotlu hale getirilsin. **Bitti ölçütü:** Deney A `impulse` üretmiyor; XRP N=10'da `zigzag 793–960` (A/C=impulse) artık üretilmiyor; yeni test bunu sınıyor.
4. **WXY için kural sorusunu insana sor, sonra uygula** (X'in geri alım sınırı, W/Y yön ilişkisi, geçersizleşme seviyesinin yönü). **Bitti ölçütü:** rastgele 4-pivot deneyinde geçerli WXY oranı %100'den belirgin biçimde düşüyor; ekranda gösterilen geçersizleşme seviyesi sayımın kendi bacaklarınca aşılmış olmuyor (test).
5. **P11.1: kapsam-öncelikli sıralama (R-DEC-6).** `parse_recent` en kısa yerine tüm geçerli son ekleri döndürsün; `service.py`'deki tazelik sıralaması kaldırılsın; `top_k` kesimi sıralamadan sonra yapılsın. **Bitti ölçütü:** gerçek XRP 5 dk'da #1 sayım en geniş geçerli yapı; test bunu doğruluyor.

(Ayrıca, düşük çaba: `feat/p6.3-web-lightweight-charts` dalını push et ve `main`'e birleştirme kararını ver; P10 kapı raporunu yaz.)

### 9.4 Karar bekleyen sorular (sana)

1. **R-FRC-3 uygulaması:** Kaba ölçekte iç pivotu olmayan bir bacak için ayrıştırıcı daha ince N'e mi insin, yoksa doğrudan "belirsiz/etiketsiz" mi kalsın? (İnmek R-DEC-7 ile uyumlu ama maliyetli.)
2. **WXY kısıtları:** X bağlantısı W'nin ne kadarını geri alabilir? Net yön W ile aynı olmak zorunda mı? Geçersizleşme seviyesi WXY için hangi pivot olmalı? (Belge şu an hiçbir fiyat kısıtı tanımlamıyor.)
3. **R-FLT-2:** Belge %90, PROGRESS cevabı %80. Belgeyi %80'e mi güncelleyeceksin?
4. **Cevapsız `[x]` maddeleri:** R-MEAS-1 (eşitlik ihlal değil), R-DIA-2 (genişleyen bitiş diyagonali kabul), R-DIA-6, R-FLT-3 (%138) kodda "kabul" varsayıldı. Onaylıyor musun?
5. **R-TRI-1:** "E, C'nin ötesine geçemez" ek kısıtı kural olarak kalsın mı (belgeye eklensin mi), kaldırılsın mı? Konum bilinmeyen kökte üçgene izin verilsin mi (R-TRI-2)?
6. **Altın testler:** `bullish_impulse_basic`/`bearish_impulse_basic` (atomik bacaklardan impulse şartı) kural ihlalini kodluyor. Senaryoları iç pivotlu olarak yeniden yazmama izin veriyor musun? (AGENTS.md "testi gevşetme" kuralı nedeniyle senin kararın gerekli.)
7. **XRP altın verisi:** `Desktop/xrpusdt_5m.csv`, `xrp_c_5m_pixel_pivots_N25.json` ekran görüntüsüyle aynı pencere mi? Değilse doğru CSV'yi `data/xrp_c_5m.csv` olarak koyabilir misin?
8. **R-PIV-4:** Varsayılan eşik 2 × ATR(14) onaylı mı?
9. **Faz sırası:** Faz 12 onaysız ve Faz 11'den önce yapıldı. P10'u onaylayıp Faz 12'yi geriye dönük kabul mü edeceksin, yoksa P12.5/P12.6 eksikleri (durum ekran görüntüleri, CI'da Playwright) tamamlanana kadar açık mı kalsın?
10. **G-FIB-2:** `wave3_vs_wave1` hedefindeki 2.618 belgede yok. Belgeye eklensin mi, koddan çıkarılsın mı?
11. **Dal stratejisi:** 21 commit'lik özellik dalı `main`'e birleştirilsin mi? Claude Code döneminde görev başına dal mı, tek çalışma dalı mı?

---

## 10. Ek: çalıştırılan komutlar ve çıktı özetleri

Tümü `c:\Users\ASUS\Desktop\ElliottLens` altında, Git Bash. Geçici dosyalar `C:\Users\ASUS\AppData\Local\Temp\claude\s\701374851356\scratchpad\` altında. Repo yan etkileri: pytest/ruff çalıştırmaları git dışı `__pycache__`, `.pytest_cache`, `.ruff_cache` klasörlerini güncellemiş olabilir; `git status` öncesi/sonrası aynı (`M PROGRESS.md, M ROADMAP.md, M docs/elliott_rules.md, ?? docs/design/` + bu rapor).

| # | Komut | Özet |
|---|---|---|
| 1 | `git status --short`, `git diff --stat`, `git diff docs/elliott_rules.md ROADMAP.md PROGRESS.md` | 3 dosya commit'lenmemiş (+39/−2); kural belgesine R-DEC-5/6/7, R-PIV-4 bloğu; ROADMAP'e Faz 11/12 |
| 2 | `git log --oneline`, `git branch -a`, `git rev-list --count main..HEAD` / `origin/feat/p6.3…..HEAD` | 68 commit; 21 commit main'in önünde; 7 push edilmemiş |
| 3 | `which make` | `make` yok |
| 4 | `.venv312/Scripts/python.exe -m ruff check .` | `All checks passed!` |
| 5 | `.venv312/Scripts/python.exe -m pytest -q -rs` | `162 passed, 1 skipped, 2 warnings in 3.67s`; atlanan: gerçek XRP fixture yok |
| 6 | `.venv/Scripts/python.exe` (3.14) ruff + pytest | Aynı sonuç |
| 7 | `pip install --target <scratch>/covlib coverage`; `coverage run --source=src/elliottlens,scripts -m pytest`; `coverage report` | TOTAL %94 (2303/147) |
| 8 | `ruff check src scripts --select ANN --statistics` | 5 × ANN401 |
| 9 | `grep -rn TODO\|FIXME…` | 0 |
| 10 | `sqlite3` salt-okuma (`mode=ro`) `data/labels.sqlite3` | 3 tablo; 36 sayım, 11 karar |
| 11 | `experiment.py <csv> 15,10 <out.json>` (`run_analysis`, recent/full) | §6.1 tablosu |
| 12 | `fractal_probe.py <csv>` | Deney A/A′/A″/B ve ince ölçek pivotları (§5.1, §6.4) |
| 13 | Ölçek başına `analyze_pivots(..., mode="recent")` | `zigzag 793–960` N=20'den geliyor |
| 14 | Rastgele 500 dört-pivot dizisi + `100→101→50→51` | 500/500 WXY; uç örnek `counted ['wxy']` |
| 15 | `ELLIOTTLENS_XRP_GOLDEN_OHLCV=<csv> pytest tests/test_golden_xrp_pivots.py` | `1 failed, 3 passed` (22 vs 14 pivot) |
| 16 | `git show HEAD:docs/elliott_rules.md` + regex karşılaştırma | HEAD belge 31, kod 35 kimlik; fark DEC-5/6/7, PIV-4 |
| 17 | `python scripts/next_task.py` | `GATE P10` (exit 2) |
| 18 | `next_task.decide()` simülasyonu (+`APPROVED: P10`, +`P11`) | `GATE P11` → `TASK P9.1`; P11 0 görev, Faz 12 yok |
| 19 | `npx tsc -p tsconfig.json --noEmit` | exit 0 |
| 20 | `npx vite build --outDir <scratch>/webdist` | 40 modül, JS 420 kB (gzip 134 kB), 0,9 sn |
| 21 | `npm test` | 4/4 geçti |
| 22 | `uvicorn …` (`ELLIOTTLENS_LABELS_DB=<scratch>`), `npx vite` | API `/health` ok; Vite yalnızca `localhost` |
| 23 | `ELLIOTTLENS_E2E_BASE_URL=http://localhost:5173 ELLIOTTLENS_E2E_CSV=<csv> npx playwright test --workers=1 --output <scratch>` | 11 passed (5.8s) |
| 24 | `node shot.mjs` (Playwright, 1440×900) | 2 PNG; marker-count 4; konsol hatası 0; scroll yok |
| 25 | `Stop-Process` (8000, 5173) | Başlattığım iki sunucu kapatıldı |
| 26 | `gh run list` | Başarısız: `gh auth login` gerekli |
