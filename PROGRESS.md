# ElliottLens – İlerleme Durumu

Bu dosya ajanın hafızasıdır. Ajan: "Güncel görev", "Günlük", "Engeller" ve "Kural soruları" bölümlerini günceller.
İnsan: `APPROVED: Pn` satırını ve açık maddelere cevapları yazar (açık madde `- [ ]`, kapalı madde `- [x]`).
Açık madde (`- [ ]`) varsa `scripts/next_task.py` BLOCKED döner ve ajan çalışmaz.

## Onaylı fazlar
APPROVED: P0
APPROVED: P1
APPROVED: P2
APPROVED: P3
APPROVED: P4
APPROVED: P5
APPROVED: P6
APPROVED: P7
APPROVED: P10
APPROVED: P11
APPROVED: P13
APPROVED: P14
## Güncel görev

## Engeller
- [x] Faz 8 koşulu karşılanmıyor (0 etiket). Cevap: Faz 8 ertelendi; ROADMAP.md'de en sona alındı. Önce Faz 10 ve Faz 9 yapılacak, etiketler birikince Faz 8'e dönülecek.
- [x] P10.6 altın sayımı ertelendi. Kullanıcı, üç onaylı etiketin de kötü olduğunu belirtti; hiçbiri `tests/golden/` için referans alınmayacak. Faz 10 kapısına geçildi.

## Kural soruları
- [x] R-DEC-4 kapsamı: Cevap: ayrı kimlik kullanılsın. R-DEC-4 başlangıç kesikliği için kalır; devam eden son dalga R-DEC-5'tir.
- [x] R-DEC-5 uygulaması: Cevap: Son onaylı pivot başlangıç kabul edilir; son mum yeni pivot sayılmaz, yalnızca devam eden dalganın çizim ucu olur. Tamamlanmış önceki bacaklar doğrulanır; son dalga `in_progress` işaretlenir.
- [x] Analiz aralığı: Cevap: her ikisi. Varsayılan `recent` (son mumda biten kayan alt aralıklar, tüm ölçekler), `full` seçenek olarak kalsın. Son dalga tamamlanmamış olabilir; devam eden dalga desteklensin (Faz 10). Geçersiz veya doğrulanmamış sayım yine çizilmez.
- [x] R-MEAS-1: Eşitlik durumu — tam eşitlik ihlal sayılmaz, yalnızca aşma ihlaldir (varsayılan) onaylı mı?
  - 2026-12-06: kullanıcı tüm öneri kararlarını onayladı (belge güncellendi)
- [x] R-DIA-2: Genişleyen (expanding) bitiş diyagonali kabul edilsin mi, yoksa yalnızca yakınsayan (daralan) kama mı geçerli olsun?
  - 2026-12-06: kullanıcı tüm öneri kararlarını onayladı (belge güncellendi)
- [x] R-DIA-6: Diyagonalde 2. dalga 1. dalganın başlangıcını geçemez — onaylı mı?
  - 2026-12-06: kullanıcı tüm öneri kararlarını onayladı (belge güncellendi)
- [x] R-ZZ-3: Zigzag'da kısalmış (truncated) C dalgasına izin verilsin mi, yoksa C her zaman A'nın sonunu geçmek zorunda mı? iç sayımlara bak uygunsa kabul
- [x] R-FLT-2: Düzenli flat için B dalgasının A'yı geri alma alt eşiği %80 (0.80) onaylı mı? yüzde 80 onaylı
- [x] R-FLT-3: Genişleyen/koşan flat için B dalgasının üst sınırı (öneri %138 / 1.38) onaylı mı, yoksa üst sınır olmasın mı?
  - 2026-12-06: kullanıcı tüm öneri kararlarını onayladı (belge güncellendi)
- [x] R-TRI-2 / R-WXY-2 çelişkisi: R-WXY-2 W, Y, Z için üçgene izin veriyor; R-TRI-2 üçgeni yalnızca 4, B, X konumunda kabul ediyor. Kod şimdilik kısıtlayıcı olanı uyguluyor (Y/Z konumunda üçgen reddedilir). Y/Z (son düzeltme) üçgen olabilsin mi?
  - 2026-12-06 Cevap: üçgen kombinasyonun son bileşeni (Y/Z) olabilir, W olamaz (belge ve kod güncellendi).
- [x] R-WXY-3 eşitlik: metin "X, W'yi %100'den az geri alır" diyor; R-MEAS-1 ise tam eşitliği ihlal saymıyor. Kod şimdilik R-MEAS-1'i uyguluyor (X tam W başlangıcına eşitse geçerli). Doğru mu?
  - 2026-12-06 Cevap: eşitlik geçerli (R-MEAS-1); belgeye eklendi.
- [x] Belgede olup kodda olmayan kurallar (R-ZZ-3 kısalmış c puan düşürme, R-DEC-5 son fiyatla geçersizleşme uyarısı)?
  - 2026-12-06 Cevap: P11.8 ve P11.9 görevleri oldu.
- [x] R-PIV-4 (P11.3) uygulama ayrıntısı: (a) ATR(14) hangi barda ölçülür — salınımın bitiş pivotunun barında mı (öneri: Wilder ATR(14), bitiş pivotu barı), yoksa tüm serinin ortalaması mı? (b) Salınım 2×ATR'den küçükse iki pivotun ikisi birden mi üst dereceden düşer (öneri: ikisi birden, R-PIV-3 dönüşümü korunur)? (c) Filtre yalnızca üst ölçeklere (2N, 4N) mi uygulanır, temel N filtresiz mi kalır (öneri: evet)?
  - 2026-12-06 Cevap: (a)(b)(c) öneriler onaylandı; R-PIV-4'e eklendi.
- [x] P11.3 "otomatik ölçek seçimi" ve "makul aralık" için kural/kimlik yok: N nasıl seçilsin ve hedef pivot sayısı aralığı nedir (öneri: N adayları 5,10,15,20,25,30; R-PIV-4 sonrası temel ölçekte pivot sayısı [20, 60] aralığına giren en küçük N; kullanıcı N verirse otomatik seçim yapılmaz)? Belgeye kimlikli kural olarak eklenmesi gerekir (örn. R-PIV-5).
  - 2026-12-06 Cevap: onaylandı, R-PIV-5 olarak eklendi; hedef aralık 1000 mum başına 20–60 pivota normalize edildi (N adayları 5–30).

## Günlük
(2026-12-06 | P10.6 | Kullanıcı kararıyla güvenilir insan onaylı XRP (C) altın etiket bulunmadığından altın regresyon ertelendi; Faz 10 kapısı bekleniyor | docs)
(2026-12-06 | P12.1–P12.6 | Kullanıcı önceliğiyle profesyonel arayüz şartnamesi tamamlandı; masaüstü/mobil görsel regresyonlar eklendi | feat(P12))
(tarih | görev | özet | commit)
- 2026-12-05 | P0.1 | `src/elliottlens` paketi, `pyproject.toml` dev bağımlılıkları ve paket testi eklendi; ruff + pytest yeşil | feat(P0.1)
- 2026-12-05 | P0.2 | `.github/workflows/ci.yml` eklendi (`make verify` + Python 3.12) ve test edildi | feat(P0.2)
- 2026-12-05 | P0.3 | `RuleId` (31 kural kimliği) ve `Violation` sözleşmesi eklendi, belge ile 1-1 eşleşme test edildi | feat(P0.3)
- 2026-12-05 | P1.1 | `Candle`, `OHLCVSeries` şeması ve CSV/Parquet yükleyici (`load_csv`, `load_parquet`, `load_ohlcv`) eklendi | feat(P1.1)
- 2026-12-05 | P1.2 | `validate_ohlcv`, `OHLCVValidationError` ve `DataIssue` eklendi; sıralı zaman, yinelenen/eksik mum ve OHLC tutarlılığı doğrulandı | feat(P1.2)
- 2026-12-05 | P1.3 | Deterministik sentetik OHLCV üretici (`generate_synthetic_ohlcv`, `KnownPivot`, `SyntheticDataset`) eklendi ve test edildi | feat(P1.3)
- 2026-12-05 | P2.1 | N-mum uç nokta pivot dedektörü (`Pivot`, `detect_extrema_pivots`; R-PIV-1, R-MEAS-1) eklendi ve test edildi | feat(P2.1)
- 2026-12-05 | P2.2 | Tepe/dip dönüşümü (`enforce_alternation`, `extract_pivots`; R-PIV-3) eklendi ve test edildi | feat(P2.2)
- 2026-12-05 | P2.3 | Çok ölçekli pivot hiyerarşisi (`PivotHierarchy`, `extract_multiscale_pivots`; büyük N ⊆ küçük N) eklendi ve test edildi | feat(P2.3)
- 2026-12-05 | P2.4 | Tam eşit fitilli ikili tepe/dip `tie_group` işaretleme (`mark_tie_groups`, `tie_groups_map`; R-PIV-2) eklendi ve test edildi | feat(P2.4)
- 2026-12-05 | P2.5 | XRP N=25 altın pivot testleri (`tests/test_golden_xrp_pivots.py`) eklendi; gerçek OHLCV kanca testi hazırlandı | feat(P2.5)
- 2026-12-05 | P3.1 | Ortak doğrulayıcı tipleri (`Leg`, `Wave`, `Result`, `StructureKind`, `WavePosition`) eklendi ve test edildi | feat(P3.1)
- 2026-12-05 | P3.2 | `is_impulse` doğrulayıcısı (R-IMP-1..4, R-MEAS-1) ve pozitif/negatif testler eklendi | feat(P3.2)
- 2026-12-05 | P3.3 | `is_diagonal` doğrulayıcısı (R-DIA-1..6; daralan/genişleyen kama, flat yasağı, bitiş diyagonali W1 izni) eklendi | feat(P3.3)
- 2026-12-05 | P3.4 | `is_zigzag` doğrulayıcısı (R-ZZ-1..3; iç sayımlı kısalmış C desteği) eklendi ve test edildi | feat(P3.4)
- 2026-12-05 | P3.5 | `is_flat` ve `classify_flat` (R-FLT-1..3; %80 düzenli, %138 genişleyen/koşan) eklendi ve test edildi | feat(P3.5)
- 2026-12-05 | P3.6 | `is_triangle` doğrulayıcısı (R-TRI-1..2; 3-3-3-3-3, yakınsayan çizgiler, 4/B/X konumu) eklendi ve test edildi | feat(P3.6)
- 2026-12-05 | P3.7 | `is_wxy` doğrulayıcısı (R-WXY-1..2; çift/üçlü düzeltme, basit düzeltme ve X kısıtları) eklendi ve test edildi | feat(P3.7)
- 2026-12-05 | P3.8 | Fraktal denetçi (`classify_leg_fractal`, `check_leg_fractal`, `check_wave_fractal`; R-FRC-1..3) eklendi ve test edildi | feat(P3.8)
- 2026-12-05 | P4.1 | Aday bacak gruplama üreticisi (`LegGrouping`, `generate_leg_groupings`, `generate_candidate_groupings`, `resolve_tie_variants`) eklendi | feat(P4.1)
- 2026-12-05 | P4.2 | Üstten alta özyinelemeli ayrıştırıcı ve memoization (`WaveNode`, `ParseStats`, `RecursiveParser`, `parse_pivots`) eklendi | feat(P4.2)
- 2026-12-05 | P4.3 | Çoklu sayım karar prosedürü (`ParseOutcome`, `analyze_pivots`; R-DEC-1..4, zorla itki yok) eklendi | feat(P4.3)
- 2026-12-05 | P4.4 | Sayım ağacı JSON şeması ve serileştirme (`COUNT_TREE_JSON_SCHEMA`, `outcome_to_json`, `outcome_from_json`, `validate_count_tree_dict`) eklendi | feat(P4.4)
- 2026-12-05 | P4.5 | Altın sayım regresyon testleri (`tests/golden/verified_wave_counts.json`, `tests/test_golden_counts.py`) eklendi; sıfır geçersiz sayım doğrulandı | feat(P4.5)
- 2026-12-05 | P5.1 | Fibonacci oran puanı (`score_fibonacci`, `load_fibonacci_config`, `config/scoring.yaml`; G-FIB-1..2) eklendi | feat(P5.1)
- 2026-12-05 | P5.2 | Alternasyon puanı (`score_alternation`; G-ALT-1 yapı + derinlik alternasyonu) eklendi ve test edildi | feat(P5.2)
- 2026-12-05 | P5.3 | Süre oranı puanı (`score_time_ratio`; G-TIME-1 dalga süre orantılılığı) eklendi ve test edildi | feat(P5.3)
- 2026-12-05 | P5.4 | Ağırlık yapılandırması (`config/scoring.yaml` weights, `ScoringWeights`, `load_scoring_config`, `score_count`) eklendi | feat(P5.4)
- 2026-12-05 | P5.5 | İlk 3 sayım, geçersizleşme seviyesi ve güven puanı deterministik sıralaması (`rank_counts`, `compute_invalidation_level`) eklendi | feat(P5.5)
- 2026-12-05 | P6.1 | FastAPI `POST /analyze` ve `GET /health` uç noktaları (`src/elliottlens/api/`) eklendi ve test edildi | feat(P6.1)
- 2026-12-05 | P6.2 | `GET /counts/{id}` ve kalıcı `CountStore` (`InMemoryCountStore`, `JsonFileCountStore`) eklendi | feat(P6.2)
- 2026-12-05 | P6.3 | React + Lightweight Charts arayüzü, derece renkli dalga çizgileri/etiketleri ve API CORS desteği eklendi; derleme ve testler geçti | feat(P6.3)
- 2026-12-05 | P6.4 | İlk 3 sayım arasında seçim alanı ve seçilen sayım ağacını güncelleyen davranış eklendi; web ve Python doğrulamaları geçti | feat(P6.4)
- 2026-12-05 | P6.5 | Aktif sayımın geçersizleşme fiyatı kesikli yatay çizgi ve eksen etiketi olarak gösterildi; doğrulamalar geçti | feat(P6.5)
- 2026-12-05 | P7.1 | Sayım, karar, neden ve zaman alanlarını içeren SQLite şeması ile tekrarlanabilir v1 migrasyonu eklendi; migrasyon testleri geçti | feat(P7.1)
- 2026-12-05 | P7.2 | Onayla/reddet/düzelt UI'si, karar API'si ve SQLite kalıcılığı eklendi; API ve web doğrulamaları geçti | feat(P7.2)
- 2026-12-05 | P7.3 | Reddetme için seçilebilir beş neden etiketi ve API doğrulaması eklendi; karar etiketi SQLite'a kaydediliyor | feat(P7.3)
- 2026-12-05 | P7.4 | Etiketleri CSV/Parquet'e aktaran kütüphane ve CLI ile Türkçe şema belgesi eklendi; iki biçimin dışa aktarımı ve testler geçti | feat(P7.4)
- 2026-12-05 | UX (P7.2 takip) | Etiketleme akışına adım adım rehber, seçili sayım özeti ve boş durum açıklaması eklendi | fix(P7.2)
- 2026-12-06 | P10.1 | `/analyze` teşhisleri ve boş sonuç paneli eklendi; gerçek XRP 5 dk CSV'de N=15 ile 37 pivot, 75.478 grup denemesi ve ret nedenleri doğrulandı | feat(P10.1)
- 2026-12-06 | P10.2 | `recent` varsayılanı (N, 2N, 4N ölçeklerinde son pivotla biten en kısa geçerli alt aralık), `full` seçeneği ve en güncel sayımı öne alan sıralama eklendi; gerçek XRP 5 dk CSV'sinde 2 geçerli sayım bulundu | feat(P10.2)
- 2026-12-06 | P10.3 | R-DEC-5'e göre son doğrulanmış pivot ile son mum arasındaki hareket sayımdan ayrı `in_progress` alanında döndürülüp grafikte kesikli çizgi ve `?` ile gösteriliyor; kural kimlikleri eşitlendi | feat(P10.3)
- 2026-12-06 | P10.4 | Tam sayım yokken doğrulanmış çok bacaklı alt yapılar API'de döndürülüyor ve grafikte gösteriliyor; doğrulanmamış kalan bölüm etiketsiz | feat(P10.4)
- 2026-12-06 | P10.5 | Sayım/teşhis durumlarını doğrulayan Playwright E2E testleri eklendi; kullanıcının XRP 5 dk CSV'si arayüzden yüklenince 37 pivot, 2 sayım, WXY etiketleri ve devam eden son hareket grafikte render edildi | feat(P10.5)
- 2026-12-06 | docs(rules) | Onaylanan kararlar kural belgesine yazıldı (R-PIV-4, R-WXY-3/4, R-FRC-4, R-DEC-5/6/7; kurallarda TODO(user) kalmadı); koruma geçici kaldırılıp geri yüklendi | docs(rules), chore
- 2026-12-06 | P11.5 | İki yönlü kural sözleşmesi: belge R-/G- kimlikleri == RuleId/GuidelineId, kaynakta geçen her kimlik belgede tanımlı; temiz checkout'ta yeşil | feat(P11.5)
- 2026-12-06 | P11.6 | Atomik bacak artık itki/zigzag yaprağı değil (R-FRC-4 taban derece, doğrulanmamış); alt ölçek pivotlarıyla bacak doğrulama, her adayda check_wave_fractal, JSON/web'de verified + verification_scale; değişmez 1, 2, 5 yeşil; altın senaryolar iç pivotlu | feat(P11.6)
- 2026-12-06 | P11.7 | is_wxy fiyat ilişkisi (R-WXY-3), WXY geçersizleşmesi W başlangıcı (R-WXY-4), bilinmeyen kökte üçgen yok ve çocuk konumu ebeveyn türüne göre (R-TRI-2), kendi bacaklarıyla aşılmış geçersizleşme elenir; değişmez 3, 4 yeşil | feat(P11.7)
- 2026-12-06 | rules | R-TRI-2/R-WXY-2: üçgen yalnızca WXY'nin son bileşeni (Y/Z), W asla; R-WXY-3 eşitlik geçerli | docs(rules), fix(rules)
- 2026-12-06 | P11.8 | R-ZZ-3: ağaçtaki her kısalmış-c zigzag puanı `penalties.truncated_c_factor` (0.8) ile çarpar; `ScoreBreakdown.truncated_c_count` | feat(P11.8)
- 2026-12-06 | P11.9 | R-DEC-5: sayım bitişinden sonraki herhangi bir fitil geçersizleşme seviyesini aşarsa (eşitlik hariç) `invalidated_by_price: true`, sıralamada sona; arayüzde "Geçersiz (R-DEC-5)" rozeti ve panel uyarısı; pytest + Playwright E2E | feat(P11.9)
- 2026-12-06 | P11.1 | R-DEC-6: `recent` son pivotta biten tüm geçerli son-ekleri döndürür; sıralama (R-DEC-5, -kapsam, -puan); "en yeni önce" kaldırıldı. Gerçek XRP N=10 recent: 9 sayım, #1 leading_diagonal bar 234–960 (727 mum, 2g 12s 30dk); N=10 full ve N=15 (recent/full): 0 sayım. Gerçek veri testi `data/xrpusdt_5m.csv` (git dışı) veya `ELLIOTTLENS_XRP_CSV` ile çalışır | feat(P11.1)
- 2026-12-06 | P11.2 | R-DEC-7: `deepen_count` sıralanan sayımların geometrik bacaklarını kendi ölçeği + alt ölçeklerle yeniden ayrıştırır; ebeveyn doğrulayıcısı, fraktal kontrol ve geçersizleşme korunursa doğrulanmış alt sayım yerleşir (sentetikte 2. dalga → zigzag A/B/C, derece 2). Gerçek XRP N=10 #1'de ek bacak doğrulanamadı: 1. ve 2. bacakların alt bacaklarında N=10 iç pivotu yok (R-FRC-4 taban derece) | feat(P11.2)
- 2026-12-06 | P11.3 | R-PIV-4: Wilder ATR(14) bitiş pivotu barında, salınım < 2×ATR ise iki uç birden düşer, yalnızca 2N/4N (`extract_multiscale_pivots(significance_filter=True)`, API'de açık); R-PIV-5: `pivot_scale` verilmezse N∈{5,…,30} içinden 1000 mumda 20–60 pivot veren en küçük N (`pivot_scale_auto`). Gerçek XRP: otomatik N=10 (5→103, 10→54 /1000 mum); N=10'da 2N/4N salınımlarının en küçüğü 2,21×ATR, filtre hiçbir pivot düşürmedi (54/30/12, 9 sayım, #1 aynı). N=15'te 4N 10→8 (0,28×ATR gürültü salınımı), sayım 0. Aralık dışı N için yedek seçim (en yakın yoğunluk) kural dışı: kapı raporunda soru | feat(P11.3)
- 2026-12-06 | P11.4 | `elliottlens.quality` (verification_summary/verified_ratio, Jaccard pivot uyumu, diagnose_range); `scripts/quality_report.py` → `docs/quality/P11.4_quality_report.md`; altın uyum CI'da `tests/golden/quality_baseline.json`'a karşı izleniyor (8/8 senaryo uyum 1,00); API `ranked_counts[].verified_ratio` (puana/sıralamaya katılmaz). P10.6 raporda: gerçek XRP için insan onaylı referans sayım hâlâ yok. Gerçek XRP N=10 #1 verified_ratio 8/33=0,24. `test_next_task_roadmap` P11 tamamlanınca GATE P11 bekleyecek şekilde düzeltildi (test P11'de açık görev olduğunu varsayıyordu) | feat(P11.4)
- 2026-12-06 | rules | Kullanıcı kararları belgeye işlendi: R-PIV-4 (ATR tanımsız ilk 13 bar korunur; kod zaten uyuyordu), R-PIV-5 (5–30 tüm tam sayılar, aralık dışında en yakın yoğunluk / eşitlikte küçük N; kod (5,10,…,30)'dan güncellendi, gerçek XRP otomatik N=10 değişmedi), R-FRC-4 (N/2, N/4, min 2 ince doğrulama ölçekleri). "Kural soruları"nda açık madde yoktu | docs(rules), fix(rules)
- 2026-12-06 | roadmap | Faz 13 (doğrulama merdiveni + near-miss) Faz 12'den önce eklendi; P12.7 'Oto N' eklendi | docs(roadmap)
- 2026-12-06 | P13.1 | R-FRC-4 ince doğrulama ölçekleri: `fine_verification_scales` (N//2, N//4, en az 2; N=10→{2,5}, N=15→{3,7}); ince seviyeler ayrı çıkarılır (filtresiz), sayım seviyeleri N/2N/4N ve pivotları birebir aynı kalır. Ayrıştırıcıda atomik bacak bir sonraki ince ölçekte de atomikse en alt ölçeğe kadar iner (önceden `b-a<3` ile kesiliyordu). Aynı mumda hem tepe hem dip pivotu olan barlar (N=2: 273/748/930, N=3: 930) o ölçekte doğrulama dışı (mum içi sıra bilinmez). API: `verification_pivots`, `diagnostics.verification_scales`; arayüz ağaç çiziminde ince pivotları yalnızca fiyat/zaman eşlemesi için kullanır. Gerçek XRP: N=10 sayım 9→127, #1 leading_diagonal 234–960 (vr 8/33=0,24; derinlik 5/5, 3/15, 0/13) → impulse 99–960 (vr 15/56=0,27; 5/5, 10/21, 0/30), süre 3,5→10,5 sn; N=15 sayım 0→0 (süre 0,7→2,0 sn). Tüm sıralı sayımlarda değişmezler 2/4/5 ve kök sınırlarının sayım pivotu olduğu test edildi | feat(P13.1)
- 2026-12-06 | P13.2 | `elliottlens.parser.near_miss.find_near_misses`: sayım ölçeklerinde son pivotta biten aralıklar (≤24 pivot; full modda yalnız ilk pivottan başlayan), 9 desen ailesi; her aday için TÜM ihlaller toplanır (doğrulanamayan her bacak için tek R-FRC-3 + desen doğrulayıcısının tüm ihlalleri + tüm bacaklar doğrulanmışsa check_wave_fractal ve kendi geçersizleşme ihlali), bacak etiketiyle. Sıralama: ihlal sayısı → kapsam → ölçek → yapı. API `near_misses` (yalnızca sayım yokken, en iyi 3); arayüzde "Neden sayım bulunamadı?" içinde "En yakın adaylar" paneli (birim + Playwright E2E). Gerçek XRP N=15 recent: 3 aday leading_diagonal 41→876 (N=30), her biri tek ihlal R-FRC-3 (5. bacak); süre 2,8 sn | feat(P13.2)
- 2026-12-06 | P13.3 | `scripts/coverage_report.py` → `docs/quality/P13_coverage_report.md` (önce/sonra tablosu, global tepe bar 99 → son pivot, bar 99 near-miss, yeni #1 fraktal kanıtı, recent near-miss); test `tests/test_coverage_report.py` (sentetik CSV ile deterministik, gerçek XRP varsa fraktal kanıt). Bar 99: N=10'da yalnızca 20 ölçeğinde 24 geçerli sayım (#1 impulse 99–960); N=15'te hiçbir ölçekte sayım yok, en iyi adaylar 30 ölçeğinde leading/ending diagonal 99→876, tek ihlal 5. bacak (682→876) R-FRC-3 | feat(P13.3)
- 2026-12-06 | rules | Kullanıcı kararları belgeye işlendi: R-FRC-4 (N/2, N/4 tam sayı bölmesi, aşağı yuvarlama, en az 2), yeni R-PIV-6 (aynı mumda tepe+dip: o ölçekte bu mumdan başlayan/biten bacak doğrulanmaz, pivotlar değişmez). `RuleId.R_PIV_6`; ince ölçekteki outside-bar retleri artık R-PIV-6 ile kaydediliyor (davranış aynı; bitiş noktası durumu önceden yanlışlıkla "iç pivot yok / R-FRC-4" etiketiyle kaydediliyordu). Mevcut davranışı bağlayan testler: `tests/test_rules_piv6_frc4_rounding.py` | docs(rules), chore
- 2026-12-06 | roadmap | Faz 14 (doğrulanamayan bacak teşhisi, P14.1–P14.4) Faz 12'den önce eklendi | docs(roadmap)
- 2026-12-06 | P14.1 | `diagnose_leg` (near_miss.py): bacağı kendi ölçeğinden en ince ölçeğe kadar inceler (alt bacak sayısı, ayrıştırıcının kullandığı ölçek, atomik/R-PIV-6/derinlik bütçesi/arama sınırı durumu, ölçek başına en iyi 3 alt sayım adayı + tüm ihlaller @ alt bacak, ayrıştırıcının geometrik 3/5 sınıflaması dahil); near-miss değerlendirmesi artık dalga konumunu doğrulayıcıya geçirebiliyor. `scripts/diagnosis_report.py` → `docs/quality/P14_diagnosis_report.md` §1. Gerçek XRP N=15: 682→876, 385→876, 447→876 aşağı yönlü ama H→H (bitiş 876 tepe, gerçek dip 846 içeride); 682→876 ölçek 30'da 2 alt bacak (aday yok), ince ölçeklerde her adayın son alt bacağı (…→876) yine R-FRC-3. Kontrol: 682→846 doğrulanıyor (ölçek 15, 5 alt bacak); 385→846 ölçek 30'da her aday tek fiyat ihlaliyle düşüyor, ölçek 15'te ihlalsiz (ayrıştırıcı atomik olmayan bacağı alt ölçekte denemiyor) | feat(P14.1)
- 2026-12-06 | P14.2 | Near-miss: aynı yapı + bar aralığı tek aday (en iyi varyant, `variant_count`), `MAX_NEAR_MISS_PIVOTS` 24→40, `search_near_misses` süre bütçesi `NEAR_MISS_TIME_BUDGET_S`=15 sn (enjekte edilebilir saat; aşılırsa kısmi sonuç, `truncated`), ölçekler kabadan inceye taranır. API: `near_misses[].variant_count`, `near_misses_truncated`; arayüz özeti pivotları ve varyant sayısını gösterir, kısmi sonuç notu (birim + E2E). `test_all_violations_are_collected_not_only_the_first` aynı adayı (ana pivotlar) artık birleştirme öncesi değerlendiriciyle sınıyor (birleştirme o varyantı daha iyisiyle değiştirdiği için; iddialar aynı). Gerçek XRP N=15 recent: sınır 24 → en iyi aday 43 varyantın birleşimi (P13'teki 3 'aynı' satır); sınır 40 → ölçek 15 tarandı, #1 flat 41-70-99-967 (R-FRC-3 @ C), #2/#3 impulse/leading_diagonal 99→967 (R-FRC-3 @ 5, 990 varyant), 3,5 sn, truncated yok. Rapor §2 | feat(P14.2)
- 2026-12-06 | P14.3 | `verification_summary(node, pivots_by_scale)`: iç pivotu hâlâ bir ölçekte bulunan (R-PIV-6 engeli olmadan) ama ağaçta hiç denenmemiş doğrulanmamış yaprak `out_of_budget` (paydadan çıkar); `failed_legs` = denenip başarısız (R-FRC-4 taban derece veya yalnızca R-PIV-6 engelli). Pivot verilmezse eski tanım. API: `ranked_counts[].verified_ratio` yeni tanım, `out_of_budget` alanı; puana/sıralamaya katılmaz. Gerçek XRP N=10 #1 impulse 99–960: 15/56 = 0,27 → 15/30 = 0,50 (bütçe dışı 26, doğrulanamadı 15; d3: 0/30 → 18 bütçe dışı); ilk 10 ortalaması 0,27 → 0,49. N=15: sayım yok. `test_real_xrp_n10_top_count_verified_ratio_increases` API değerini yeni tanımla karşılaştırıyor (P13.1 kabul iddiası korunuyor). Rapor §3 | feat(P14.3)
- 2026-12-06 | P14.4 | Rapor §4: `rank_all_counts` (API ile aynı sıralama, derinleştirme öncesi; ilk 10'un API ile birebir aynı olduğu test edildi). Gerçek XRP N=10 recent: 127 sayım, kök aralığı + yapıya göre 21 grup; 99–960'ta 24 sayım (12 impulse + 12 leading_diagonal). #1–#4 aynı pivotlar (99-360-386-572-619-960) ve tüm puan bileşenleri aynı (0,5890); farkları yalnızca kök yapı (impulse/leading_diagonal) ve 1. dalga alt yapısı (leading/ending diagonal), aralarındaki sıra deterministik yapı anahtarından. #5 yalnızca eşit fitilli 385/386 ikilisinin (R-PIV-2) diğer üyesi (puan −0,0029, süre bileşeni). En yüksek puan 0,8215 (zigzag 340–960) kapsam önce geldiği için 83. sırada (R-DEC-6). R-DEC-5 ile geçersizleşen sayım yok | feat(P14.4)
- 2026-12-06 | roadmap | Faz 15 (recent bitişi R-DEC-5/6, R-FRC-4 alt ölçeğe iniş, arama budaması, determinizm, eşit sayımlar, etki raporu; P15.1–P15.7) Faz 12'den önce eklendi | docs(roadmap)
- 2026-12-06 | P15.1 | Kullanıcının kural metinleri belgeye işlendi: R-DEC-5 (recent bitişi son veya bir önceki pivotta, uç türü son hareket yönüyle uyumlu; sonrası etiketsiz/doğrulanmamış `in_progress` kuyruğu; fiyat geçersizleşmesi son muma kadar), R-DEC-6 (kapsam = sayım başlangıcı → bitişi; kapsam+puan eşitse son pivotta biten önce), R-FRC-4 (alt ölçeğe iniş, küme dışına inilmez, `verified_scale`). Bağlayan testler `tests/test_rules_p15_text.py`. Koruma kaldırıldı/geri kondu; `.claude/settings.json` ve `guard_edits.py` sha256 eşit | docs(rules), chore
- 2026-12-06 | P15.2 | R-DEC-5/6: `parse_recent` son veya bir önceki pivotta biten aralıkları dener, `end_matches_last_move` (aşağı→L, yukarı→H) uymayan kökü R-DEC-5 ile reddeder; sıralamada kapsam+puan eşitse ölçeğin son pivotunda biten önce (`rank_counts(last_pivot_bars=…)`). API `in_progress` = {start_bar (sayım bitişi), end_bar (son mum), direction, start_price, current_price, rule_id}; `label` kaldırıldı, sonraki pivot olsa da kuyruk raporlanır. Arayüz kuyruğu kesikli ve etiketsiz çiziyor. Kural değişikliğinin sonucu olarak güncellenen testler: `test_api_analyze` (in_progress biçimi), `test_parser_decision` (bitiş son veya önceki pivot), `test_diagnosis_report` (N=15'te artık sayım var). Gerçek XRP recent: N=10 127→139 sayım (#1 aynı impulse 99–960), N=15 0→15 (#1 zigzag 234-658-727-960), N=20 64; web 8/8, E2E 11+1 atlandı | feat(P15.2)
- 2026-12-06 | P15.3 | R-FRC-4 alt ölçeğe iniş: `RecursiveParser._leg_span` (çocuk bacak ve `leg_options`) kendi ölçeğinde atomik olmayıp doğrulanamayan bacağı zincirdeki bir sonraki ince ölçekte dener; `_verify_on_finer` R-PIV-6 engelinde (başlangıç/bitiş/aralıkta dış mum) bir sonraki ince ölçeğe geçer; zincirin en incesinin altına inilmez, kökler inmez (derece değişmez). Near-miss `leg_options` üzerinden aynı mantığı kullanır; `diagnose_leg` iniş zincirini `used_by_parser` ile işaretler ve `verified_scale` döner. `WaveNode.verified_scale`, ağaç JSON şeması 1.2 (`verified_scale`), arayüz ağacında `N=…`. Düzeltme: ayrıştırıcı R-PIV-6 dış mumlarını eşit fitil (R-PIV-2) temizliğinden sonra hesaplıyordu (bar 273 H/L, H'si 272 ile eşit → gizleniyordu); artık ham ölçekten (servis/deepen/diagnose ile aynı). Kural değişikliğinin sonucu güncellenen test: `test_leg_diagnosis` (N=15 682/385→876 artık tüm ölçeklerde deneniyor, hiçbirinde doğrulanmıyor). İniş gruplama sayısını artırdığı için `_viable_groupings` düz DFS yerine ayrıştırıcı düzeyinde memolu son-ek DP'si kullanıyor (aynı gruplamalar, aynı sıra, aynı `attempted_groupings`; düz DFS ile eşitlik testi). Gerçek XRP recent: N=10 139→139 (#1 aynı), N=15 15→17 (#1 flat 41-181-234-846), N=20 64→67; 385→846 ölçek 30'da başarısız → alt ölçekte doğrulanıyor. Süre N=10 11→13 sn (DP'siz 27 sn), N=15 2→4 sn; verify ~170 sn (pre-commit hook sınırı 300 sn) | feat(P15.3)
