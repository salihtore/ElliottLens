# ElliottLens – Yol Haritası

Biçim (script bu biçimi okur, bozma): faz başlığı `## Faz N — Ad`, görev `- [ ] Pn.m Başlık — kabul: ...`.
Ajan görevleri sırayla yapar; her faz sonunda insan onayı gerekir (`PROGRESS.md` > `APPROVED: Pn`).

## Faz 0 — Temel
- [x] P0.1 Proje iskeleti: `src/elliottlens` paketi, `make verify` (ruff + pytest) çalışır — kabul: `make verify` yeşil.
- [x] P0.2 CI: GitHub Actions'ta `make verify` — kabul: workflow dosyası mevcut ve yerelde aynı komutla geçer.
- [x] P0.3 Kural kimliği sözleşmesi: `RuleId` sabitleri ve `Violation(rule_id, message)` tipi — kabul: `docs/elliott_rules.md`'deki her `R-...` kimliği kodda tanımlı (test eder).
Kabul testi (insan): `make verify`

## Faz 1 — Veri katmanı
- [x] P1.1 OHLCV şeması ve yükleyici (csv/parquet; zaman, open, high, low, close, volume) — kabul: örnek dosya doğru yüklenir.
- [x] P1.2 Doğrulama: sıralı zaman, yinelenen/eksik mum, high ≥ max(open, close, low) — kabul: bozuk veri anlamlı hata verir.
- [x] P1.3 Test için sentetik OHLCV üretici (bilinen pivotlu) — kabul: üretilen veride pivot konumları bilinir.
Kabul testi (insan): `make verify`; kendi XRP/SOL OHLCV dosyanı `data/` altına koyup yükleyici ile aç.

## Faz 2 — Pivot motoru
- [x] P2.1 N-mum uç nokta pivotu (high/low fitil, R-PIV-1) — kabul: sentetik veride beklenen pivotlar.
- [x] P2.2 Tepe/dip dönüşümü zorunluluğu (R-PIV-3) — kabul: ardışık aynı tip pivot kalmaz, uç olan korunur.
- [x] P2.3 Çok ölçek (N listesi) ve hiyerarşi — kabul: büyük N pivotları küçük N kümesinin alt kümesidir.
- [x] P2.4 Tam eşit fitilli ikili tepe/dip işaretleme (R-PIV-2); seçim sayım katmanına bırakılır — kabul: `tie_group` alanı dolu.
- [x] P2.5 Altın test: `tests/golden/xrp_c_5m_pixel_pivots_N25.json` — kabul: kendi XRP verinle aynı yapıyı üretir (insan fixture'ı gerçek OHLCV'den üretir).
Kabul testi (insan): `make verify`; kendi veride N=25 pivotlarını grafikle karşılaştır.

## Faz 3 — Kural doğrulayıcılar
- [x] P3.1 Ortak tipler: `Wave`, `Leg`, `Result(valid, violations)` — kabul: tür denetimi ve testler.
- [x] P3.2 `is_impulse` (R-IMP-*) — kabul: her kural için ayrı pozitif ve negatif test.
- [x] P3.3 `is_diagonal` (R-DIA-*; 2 ve 4 flat olamaz; bitiş diyagonali 1. dalga olabilir) — kabul: aynı.
- [x] P3.4 `is_zigzag` (R-ZZ-*) — kabul: aynı.
- [x] P3.5 `is_flat` (düzenli/genişleyen/koşan, R-FLT-*) — kabul: aynı.
- [x] P3.6 `is_triangle` (R-TRI-*) — kabul: aynı.
- [x] P3.7 `is_wxy` (çift/üçlü, R-WXY-*) — kabul: aynı.
- [x] P3.8 Fraktal denetçi: 5'li bacağın içi 5, 3'lü bacağın içi 3; iç yapı doğrulanamayan veya geometrik 3'lü bacak düzeltici (R-FRC-*) — kabul: "3'lü bacağı 5'li etiketleme" hatasını yakalayan testler.
Kabul testi (insan): `make verify`; ihlal mesajlarının kural kimliği taşıdığını elle doğrula.

## Faz 4 — Özyinelemeli ayrıştırıcı
- [x] P4.1 Aday üretimi: pivot dizisinden bacak gruplamaları — kabul: küçük dizilerde tüm gruplamalar üretilir.
- [x] P4.2 Üstten alta özyinelemeli ayrıştırma, memoization — kabul: sonuç deterministik.
- [x] P4.3 Çoklu geçerli sayım, geçersizleri eleme, zorla itki yok (R-DEC-*) — kabul: geçerli sayım yoksa "düzeltici/belirsiz" döner.
- [x] P4.4 Sayım ağacı JSON şeması (derece, etiket, pivot indeksleri, kullanılan kural kimlikleri) — kabul: şema testi.
- [x] P4.5 Altın testler: sohbetteki elle doğrulanmış sayımlar `tests/golden/` altında — kabul: geçersiz sayım üretilmez.
Kabul testi (insan): kendi grafiklerinde üretilen sayımları incele, hatalı sayım varsa `tests/golden/`'a ekle.

## Faz 5 — Puanlama ve alternatifler
- [x] P5.1 Fibonacci oran puanı (yönerge, ihlal değil) — kabul: parametreler YAML'da.
- [x] P5.2 Alternasyon puanı — kabul: test.
- [x] P5.3 Süre oranı puanı — kabul: test.
- [x] P5.4 Ağırlık yapılandırması (`config/scoring.yaml`) — kabul: değişiklik sıralamayı değiştirir.
- [x] P5.5 İlk 3 sayım, her biri için geçersizleşme seviyesi ve güven puanı; deterministik sıralama — kabul: aynı girdi aynı sıra.
Kabul testi (insan): sıralamayı kendi sezginle karşılaştır.

## Faz 6 — API ve görselleştirme
- [x] P6.1 FastAPI `POST /analyze` — kabul: OHLCV al, sayım JSON'u dön.
- [x] P6.2 `GET /counts/{id}` — kabul: kaydedilmiş sayımı döner.
- [x] P6.3 Web: React + Lightweight Charts, dereceye göre renkli çizgi ve etiket — kabul: sayım grafikte görünür.
- [x] P6.4 Alternatif sayım geçişi — kabul: arayüzde değiştirilebilir.
- [x] P6.5 Geçersizleşme seviyesi çizgisi — kabul: grafikte görünür.
Kabul testi (insan): uygulamayı çalıştırıp kendi verinle dene.

## Faz 7 — Etiketleme aracı
- [x] P7.1 SQLite şeması (sayım, karar, neden, zaman) — kabul: migrasyon testi.
- [x] P7.2 Onayla/reddet/düzelt arayüzü — kabul: karar kaydedilir.
- [x] P7.3 Ret nedeni etiketleri (örn. fraktal ihlal, yanlış pivot) — kabul: listeden seçilir.
- [x] P7.4 Etiketlerin dışa aktarımı (parquet/csv) — kabul: şema belgeli.
Kabul testi (insan): birkaç sayımı etiketleyip dışa aktar.

## Faz 10 — Düzeltme: grafikte dalga etiketleme
Sorun: gerçek (uzun) OHLCV verisinde grafikte dalga etiketi görünmüyor. Olası neden: ayrıştırıcı ilk ve son pivot arasının tamamını tek yapı olarak arıyor ve geçerli sayım bulamayınca (R-DEC-2) hiçbir şey çizilmiyor. Kural: geçersiz sayım ASLA çizilmez ve zorla sayım üretilmez; yalnızca aranan aralık ve gösterim değişir.
- [x] P10.1 Teşhis: `/analyze` yanıtına `diagnostics` ekle (ölçek başına pivot sayısı, denenen gruplama sayısı, ret nedenleri kural kimliğine göre sayılmış) ve arayüzde "neden sayım yok" paneli göster — kabul: gerçek XRP 5 dk verisinde boş sonucun nedeni ekranda okunur.
- [x] P10.2 Analiz modları: `recent` (son pivotta biten kayan alt aralıklar, tüm ölçekler; varsayılan) ve `full` (tüm seri) — kabul: uzun gerçek seride en az bir geçerli sayım döner veya teşhis nedenini söyler.
- [x] P10.3 Devam eden son dalga: son bacak tamamlanmamış olabilir; kurallar yalnızca tamamlanmış kısımda uygulanır, son dalga "devam ediyor" işaretlenir (R-DEC-5) — kabul: sonu yarım itki/zigzag örnekleri için testler.
- [x] P10.4 Kısmi gösterim: tam sayım yoksa yalnızca kesin doğrulanmış alt yapılar etiketlenir, gerisi etiketsiz bırakılır — kabul: geçersiz veya doğrulanmamış hiçbir etiket çizilmez (test eder).
- [x] P10.5 Web: sayım boş değilken etiketler grafikte render edilir, boşsa teşhis paneli görünür; uçtan uca test — kabul: kullanıcının XRP 5 dk verisinde dalga etiketleri görünür.
- [x] P10.6 Altın regresyon ertelendi: kullanıcı mevcut onaylı etiketlerin güvenilir olmadığını belirtti; `tests/golden/` içine referans sayım eklenmedi. Yeniden ele almak için insan tarafından doğrulanmış XRP (C) 5 dk sayımı gerekir. (P11.4'e devredildi)
Kabul testi (insan): kendi XRP 5 dk verini yükle, grafikte etiketleri ve (yoksa) teşhis panelini gör.


## Faz 11 — Analiz kalitesi (kapsam ve hiyerarşi)
Sorun: recent modu en kısa geçerli alt aralığı seçiyor; sayım amatör görünüyor. Kurallar: R-DEC-6, R-DEC-7, R-PIV-4. Geçersiz veya doğrulanmamış sayım yine çizilmez.

- [x] P11.5 Kural belgesi sözleşmesi: belgedeki tüm R-/G- kimlikleri kodda var, kodda olan her kural belgede var — kabul: test_rules_contract temiz checkout'ta yeşil.
- [x] P11.6 Fraktal doğrulamayı ayrıştırıcıya bağla (R-FRC-1..4) — kabul: "Uçtan uca değişmezler" 1, 2, 5.
- [x] P11.7 WXY ve ilgili kısıtlar (R-WXY-3/4, R-TRI-1/2, R-FLT-2) — kabul: değişmezler 3, 4.
- [x] P11.8 Kısalmış c (R-ZZ-3) puan düşürme — kabul: kısalmış c'li zigzag puanı, eşdeğer tam zigzagdan düşük (test).
- [x] P11.9 R-DEC-5 uyarısı: son fiyat geçersizleşme seviyesini aştıysa yanıtta `invalidated_by_price: true`, sıralamada o sayım sona, arayüzde uyarı rozeti — kabul: test + E2E.
- [x] P11.1 Sıralama: önce kapsam (en geniş geçerli yapı), sonra puan; kısa alt aralıklar alternatif (R-DEC-6) — kabul: gerçek XRP 5 dk'da #1 sayım en geniş geçerli olandır, test eder.
- [x] P11.2 Hiyerarşik sayım: seçilen sayımın her bacağı için doğrulanmış alt derece sayımı üretilir; doğrulanamayan bacak etiketsiz (R-DEC-7, R-FRC-3) — kabul: ağaçta derinlik ≥ 2 düğüm var; doğrulanmamış etiket çizilmez (test).
- [x] P11.3 Anlamlılık filtresi ve otomatik ölçek seçimi (R-PIV-4; yalnızca TODO(user) onaylandıysa) — kabul: 5 dk XRP'de gürültü pivotu azalır, pivot sayısı makul aralıkta.
- [x] P11.4 Kalite raporu: tests/golden/ içindeki elle doğrulanmış sayımlar ile otomatik #1 sayımın pivot uyum oranı — kabul: rapor üretilir ve CI'da regresyon olarak izlenir. Kabul testi (insan): kendi XRP 5 dk verinde #1 sayımın büyük düşüşü kapsayıp kapsamadığına bak.

## Faz 13 — Doğrulama merdiveni ve kapsam teşhisi
Sorun: gerçek XRP'de bacakların çoğu taban derecede doğrulanamıyor (verified_ratio düşük) ve sayım bulunamayan aralıklarda kullanıcı nedenini göremiyor. Kurallar: R-FRC-4 (ince doğrulama ölçekleri), R-DEC-2, R-DEC-7.

- [x] P13.1 İnce doğrulama ölçekleri (R-FRC-4): pivot hiyerarşisini temel N'in altına genişlet (N/2, N/4, min 2); yalnızca bacak doğrulamasında kullan — kabul: gerçek XRP N=10'da #1 sayımın verified_ratio'su rapora göre artar; değişmezler 1–4 yeşil; analiz süresi makul (raporla).
- [x] P13.2 Near-miss teşhisi: bir aralık için geçerli sayım yoksa en az ihlalli en iyi 3 aday ve ihlal ettikleri kurallar (kural kimliği + hangi bacak) — kabul: `/analyze` yanıtında `near_misses` ve arayüzde sayım yokken gösterilen panel; test.
- [x] P13.3 Kapsam deneyi raporu (docs/quality/P13_coverage_report.md): global tepe (bar 99) ve N=10/15 için, ince doğrulama sonrası geçerli sayım sayısı, #1 kapsamı, near-miss özetleri.

## Faz 14 — Doğrulanamayan bacak teşhisi
Sorun: gerçek XRP N=15'te en iyi adayların tek ihlali 5. bacağın (682→876, 385→876) R-FRC-3 ile doğrulanamaması; nedeni görünmüyor. Kurallar: R-FRC-3, R-FRC-4, R-PIV-6, R-DEC-2, R-DEC-6. Kural değiştirilmez; yalnızca teşhis ve raporlama.

- [x] P14.1 Özyinelemeli near-miss: R-FRC-3 ile elenen bacak için, her ince ölçekte en iyi 3 alt sayım adayı ve ihlalleri (kural + alt bacak) — kabul: N=15, 5. bacak (682→876 ve 385→876) için rapor; test.
- [x] P14.2 Near-miss iyileştirme: aynı yapı+aralık için tek aday (iç pivot varyantları birleştirilsin), özette pivotlar görünsün; MAX_NEAR_MISS_PIVOTS 24→40, toplam süre bütçesi (varsayılan 15 sn) aşılırsa kısmi sonuç ve `truncated: true` — kabul: test.
- [x] P14.3 verified_ratio tanımı: bütçe dışı (max_depth) yapraklar paydadan çıkar, ayrı alan `out_of_budget` olarak raporlanır; "doğrulanamadı" yalnızca doğrulama denenip başarısız olanlar — kabul: test; N=10/N=15 önce/sonra tablosu.
- [x] P14.4 Sıralama incelemesi: N=10 recent'teki 127 sayımı kök aralığı+yapıya göre grupla; ilk 5'in farkları, #1'in neden #1 olduğu (kapsam, ihlalsizlik, puan) rapora — kabul: rapor.
Kabul testi (insan): `docs/quality/P14_diagnosis_report.md`'yi oku; N=15 5. bacak teşhisine ve sıralama gerekçesine bak.

## Faz 15 — Recent bitişi, alt ölçeğe iniş ve determinizm
Sorun: P14 teşhisi — recent sayımları son pivotta bitmek zorunda (uç türü ters olabilir) ve atomik olmayan bacak alt ölçekte denenmiyor; süre bütçeleri makineye bağlı. Kurallar: R-DEC-5, R-DEC-6, R-FRC-4, R-PIV-6, R-DIA-1. Kural belgesine yalnızca insanın verdiği R-DEC-5/6 ve R-FRC-4 metinleri eklenir (geçici izin, P14 koruma prosedürü).

- [x] P15.1 Kural metinleri: R-DEC-5/6 (recent bitişi: son veya bir önceki pivotta bitiş, uç türü son hareket yönüyle uyumlu, sonrası `in_progress` kuyruğu, R-DEC-5 fiyat kontrolü son muma kadar, eşitlikte son pivotta biten önce) ve R-FRC-4 (alt ölçeğe iniş: ilk atomik olmayan ölçekte doğrulanamazsa veya R-PIV-6 engeli varsa kümedeki bir sonraki ince ölçek; küme dışına inilmez, derece değişmez, `verified_scale`) + bağlayan testler — kabul: koruma kaldır/ekle/geri koy; hook dosyası eskisiyle bayt bayt aynı.
- [x] P15.2 R-DEC-5/6 uygulaması: API yanıtında `in_progress` (start_bar, end_bar, direction); arayüzde kuyruk kesikli ve etiketsiz — kabul: test; değişmezler 1–5 korunur.
- [x] P15.3 R-FRC-4 alt ölçeğe iniş: ayrıştırıcı, near-miss ve diagnose_leg aynı mantık; `verified_scale` ağaçta ve API'de — kabul: test.
- [x] P15.4 Arama iyileştirmesi (kural değil): uç türü yönle uyumsuz bacak üreten aday pivot dizileri üretimde ve near-miss'te elenir — kabul: N=10, 15, 20 için önce/sonra geçerli sayım kümeleri birebir aynı (P15.2–P15.3 uygulanmış); fixture testleri. Fark çıkarsa geri al ve raporla.
- [x] P15.5 Determinizm: near-miss ve arama bütçesi adım/düğüm bütçesi; saat yalnızca güvenlik tavanı (aşılırsa `truncated`) — kabul: aynı girdi her makinede aynı çıktı (test).
- [x] P15.6 Eşit sayımlar: pivotları ve tüm puan bileşenleri aynı sayımlara ortak `tie_group` (API ve arayüz), birleştirme yok; N=10 #1–#4 için 4→1 örtüşme ve 1-3/2-4 trend çizgisi ölçümü, R-DIA alıntısı — kabul: test + rapor; kural değişikliği yok.
- [x] P15.7 Etki raporu: `scripts/diagnosis_report.py` → `docs/quality/P15_report.md` (N=10/15/20/Oto önce/sonra, N=15 sonucu, P15.3 yeni doğrulanan bacaklar ve `verified_scale`, süreler; N=15'te sayım varsa `docs/gates/screenshots/P15_xrp_N15_recent_rank1.png`) — kabul: rapor.
Kabul testi (insan): `docs/quality/P15_report.md` ve `docs/gates/P15.md`'yi oku.

## Faz 16 — Diyagonal yönergesi, geçici bitiş, hız ve arayüzün kalanı
Sorun: P15.6 — örtüşmesiz yapı aynı pivotlarda impulse ve diyagonal olarak eşit puanlı; recent sayımın bitiş pivotu sonradan aşılmışsa son dalga açık; verify yavaş (~170 sn); Faz 12'nin kalanı açık. Kurallar: G-DIA-1 (yeni yönerge), R-DEC-5/6 (geçici bitiş eki). Kural belgesine yalnızca insanın verdiği bu iki metin eklenir (geçici izin, P15 koruma prosedürü).

- [x] P16.1 Kural metinleri: G-DIA-1 (diyagonalde, öncü ve bitiş, 4. dalga 1. dalganın fiyat alanına girmiyorsa yönerge puanı düşer; kama şartı yok) ve R-DEC-5/6 eki (bitiş pivotundan sonra fiyat sayım yönünde bitiş pivotunu aşmışsa son dalga açık: sayım geçerli, geçersizleşme değil, `end_provisional: true`, arayüzde son etiket "?" ile, sıralamayı etkilemez) + bağlayan testler — kabul: koruma kaldır → ekle → metin testleri → geri koy; `.claude/settings.json` ve `guard_edits.py` sha256 eşit.
- [x] P16.2 G-DIA-1 uygulaması: ağırlık G-ALT/G-FIB/G-TIME ölçeğinde, ağaçtaki her diyagonal düğüme diğer yönergeler gibi uygulanır — kabul: test; N=10, 15, 20 ilk 10 sayımın önce/sonra sırası ve N=10 #1–#4 `tie_group` bölünmesi raporda.
- [x] P16.3 `end_provisional`: API (şema sürümü artar), arayüz (son etiket "?" + kuyrukta kısa açıklama), testler — kabul: test + E2E; N=10/15/20 #1 değeri raporda.
- [x] P16.4 verify süresi < 120 sn, hiçbir test atlanmadan/gevşetilmeden: önce `pytest --durations=25`, sonra session-scope pivot/analiz önbelleği, gerekirse pytest-xdist — kabul: önce/sonra süre tablosu.
- [x] P16.5 Faz 12'nin kalanı: P12.5/P12.6 Playwright ekran görüntüleri CI'da (CI Python 3.12), P12.7 arayüzde "Oto N"; README'deki eski Antigravity bölümü güncel Claude Code akışıyla değiştirilir — kabul: CI iş akışı + testler; README güncel.
Kabul testi (insan): `docs/gates/P16.md`'yi oku.

## Faz 17 — Altın etiket kümesi: içe aktarma, kural denetimi, araçla karşılaştırma
Sorun: elle Elliott etiketleri crypto-chart projesinden `docs/contracts/label_format.md` (schema_version 1) biçiminde geliyor; bu biçim sözleşmedir, ondan sapılmaz. İnsan sayımlarının kurallara uyumu ve aracın bu sayımları hangi sırada bulduğu ölçülmüyor. Kurallar: tüm R-* doğrulayıcıları, R-FRC-3/4. Kural belgesi değişmez; yalnızca raporlama.

- [x] P17.1 İçe aktarıcı `src/elliottlens/labels/`: JSON şema doğrulaması (`docs/contracts/label_format.schema.json`); `candles_file` okunur; pivot time → bar eşlemesi (eşleşmeyen zaman hatadır); price o barın high/low değerine eşit (tolerans 1e-9); kind H/L tutarlılığı; ardışık pivotlarda H/L sırası; parent_id/parent_label bağları ve alt sayım uçlarının üst bacakla eşleşmesi. Hatalar dosya ve pivot bazında açık mesajlı — kabul: test.
- [x] P17.2 Altın küme: `data/labels/` altındaki tüm çiftler `scripts/import_labels.py` ile listelenir ve doğrulanır; sentetik test etiketleri `tests/fixtures/labels/` altında — kabul: test + betik çıktısı.
- [x] P17.3 İnsan sayımını kurallarla denetle: her altın sayım ElliottLens ağacına çevrilip mevcut doğrulayıcılar ve fraktal denetimle (R-FRC-3/4) kontrol edilir. Çıktı: geçerli mi; değilse hangi kural, hangi bacak, hangi ölçek. Kural değiştirilmez — kabul: test + tablo.
- [x] P17.4 Araçla karşılaştırma: her altın sayım için aynı CSV'de Oto N ve N=10/15/20 analizi. Metrikler: aynı kök yapı + tüm pivotlar birebir eşleşen sayımın sırası; ±2 bar toleransla eşleşen sayımın sırası; eşleşme yoksa en yakın sayım ve pivot farkları; eşleşen sayımın `tie_group` ve `end_provisional` değeri — kabul: test + tablo.
- [x] P17.5 Regresyon: `tests/gold/baseline.json` her altın sayımın mevcut eşleşme sırasını tutar; sıra kötüleşirse test başarısız. Baseline yalnızca insan onayıyla güncellenir — kabul: test; PROGRESS notu.
- [x] P17.6 `data/xrp_c_5m.csv` isteyen ve atlanan iki test: dosya üretilebiliyorsa üret ve testleri çalıştır; üretilemiyorsa nedenini ve öneriyi raporla. Kendi başına silme yok — kabul: rapor.
- [x] P17.7 Rapor: `docs/quality/P17_gold_report.md` (P17.3 ve P17.4 tabloları), betikle yeniden üretilebilir — kabul: rapor.
Kabul testi (insan): `docs/gates/P17.md` ve `docs/quality/P17_gold_report.md`'yi oku.

## Faz 18 — Hata düzeltme, diyagonal birleştirmesi, WXYXZ, etiket formatı v2, karşılaştırma ve teşhis
Sorun: P17 açık soruları — aynı mumda tepe+dip olan veride `/analyze` 500 dönüyor; öncü/bitiş diyagonali ayrı yapılar olduğu için 1. dalgada eşit puanlı ikizler oluşuyor; WXYXZ yok; etiket formatı v2'ye geçiyor; karşılaştırma recent moda dayalı; R-FRC-3 nedenleri ayrışmıyor; iki test kaynağı bilinmeyen veriye bağlı. Kurallar: R-DIA (tümü), G-DIA-1, R-WXY 1–4 (+ WXYXZ genişlemesi), R-TRI-2, R-FRC-3/4, R-PIV-6. Kural belgesine yalnızca insanın verdiği diyagonal birleştirmesi ve WXYXZ metni eklenir (geçici izin; koruma kaldır → ekle → metin testleri → geri koy → sha256 bayt kontrolü).
Kararlar (insan): karşılaştırmada `full` esas, `recent` ikincil; ince ölçek sınırı kural davranışı olarak kalır, raporda ayrı kategori; xrp_c_5m testleri değiştirilir.
Sıra (insan): görev satırları yürütme sırasındadır. P18.3, `docs/contracts/label_format.schema.json` içinde `"schema_version": {"const": 2}` olana kadar başlamaz (değilse PROGRESS'e yazılır, beklenir); P18.4, P18.7, P18.8 P18.3'ten sonra gelir.

- [x] P18.1 Hata düzeltme: aynı mumda tepe+dip olduğunda bar→pivot eşlemesi türü kaybetmesin; "Leg must have non-zero price movement" ve "end.index must be > start.index" hataları giderilsin. SOL 1545Z ve 1830Z CSV'leri `tests/fixtures/` altına kopyalanır, regresyon testi; `/analyze` bu verilerle 500 değil geçerli yanıt döner; değişmezler 1–5 yeşil — kabul: test.
- [x] P18.2 Diyagonal birleştirmesi ve WXYXZ: kural metni (izinle) + uygulama + testler; `leading_diagonal`/`ending_diagonal` → tek yapı `diagonal` (iç yapı 5-3-5-3-5 ya da 3-3-3-3-3, karışık değil; bilgi `diagonal_535`/`diagonal_333`; konum 1., 5., A, C; 3. dalga değil; eski adlar API'de ve içe aktarımda takma ad). WXYXZ (W X Y XX Z): R-WXY 1–4 aynı mantıkla; X ve XX W başlangıcını geçemez; geçersizleşme W başlangıcı; üçgen yalnızca Z (R-TRI-2). Ek hüküm gerekirse soru yazılır, wxyxz yalnızca içe aktarılır ve fiyat denetimiyle raporlanır. API şema sürümü artar — kabul: test; N=10/15/20 XRP ilk 10 sayımın önce/sonra tablosu ve `tie_group` değişimleri.
- [x] P18.5 Denetim raporunda R-FRC-3 nedenleri: (a) çözünürlük sınırı (bacak en ince R-FRC-4 ölçeğinde atomik), (b) R-PIV-6 dış mum, (c) gerçek yapı uyumsuzluğu (iç pivot var ama 3/5 doğrulanmıyor); özet tabloda üç kategori ayrı sayılır. Kural değişmez — kabul: test + tablo.
- [x] P18.6 `data/xrp_c_5m.csv` isteyen iki atlanan test, aynı değişmezi `data/xrpusdt_5m.csv` ve altın küme üzerinde sınayan testlerle değiştirilir; eskiler kaldırılır; gerekçe PROGRESS'te — kabul: atlanan test sayısı 0.
- [x] P18.3 Etiket formatı v2: `docs/contracts/` v2 sözleşmesine göre içe aktarıcı v1 ve v2 okur (v1 şeması git geçmişinden `docs/contracts/label_format.v1.schema.json`); degree enum, "XX" etiketi, `diagonal`, `wxyxz`; `data/labels_v2/` → `data/labels/`, tüm küme doğrulanır — kabul: test + betik çıktısı.
- [x] P18.4 Karşılaştırma: esas sonuç `full` (tüm CSV), `recent` ikincil sütun; alt sayımlar (parent_id) da karşılaştırılır (aracın ağacında aynı bacağın alt yapısı); derece bilgisi raporda — kabul: test + tablo.
- [x] P18.7 Baseline: v2 küme içe aktarıldıktan ve P18.1–P18.4 bittikten sonra `tests/gold/baseline.json` yeniden üretilir (bu seferlik insan onaylı; PROGRESS notu) — kabul: test.
- [x] P18.8 Rapor: `docs/quality/P18_gold_report.md` (P17 raporu formatı + P18.4/P18.5 ekleri), betikle yeniden üretilebilir — kabul: rapor.
Kabul testi (insan): `docs/gates/P18.md` ve `docs/quality/P18_gold_report.md`'yi oku; verify yeşil ve < 120 sn.

## Faz 19 — Rapor geçmişi, etiket-uyumlu N, çözünürlük göstergesi, süre ve alt sayım teşhisi
Sorun: P18 raporu üretilirken P17 raporu yeniden üretilerek değişti (geçmiş kayboldu); oto N altın sayımların pivotlarını taşımadığından denetim ve karşılaştırma çoğunlukla çözünürlük sınırına takılıyor; yeni etiketi tek komutla denetlemenin yolu yok; verify 120 sn sınırına yaklaşıyor; SOL 5m c2 alt sayımı araç ağacında yok. Kurallar: R-PIV-1, R-PIV-5, R-FRC-3/4, R-PIV-6, R-DEC-3. Kural belgesi değişmez; N_label bir ölçüm seçeneğidir, kural değildir.
Kısıtlar (insan): test gevşetme yok, test atlama yok, git push yok.

- [x] P19.1 Rapor geçmişi: `docs/quality/P17_gold_report.md` 4a94be5'teki haline geri getirilir. `scripts/gold_report.py` eski faz raporlarının üzerine yazmaz: `--phase` zorunlu, mevcut başka bir fazın dosyasına yazmayı reddeder; her faz kendi dosyası — kabul: test.
- [x] P19.2 Etiket-uyumlu N: her altın sayım için N_label = 2..30 tam sayılarından sayımın tüm pivotlarının pivot olduğu en büyük N. Denetim (P17.3) ve karşılaştırma (P18.4, full ve recent) N_label ile de çalışır (sayım ölçeği N_label, doğrulama ölçekleri N_label/2, N_label/4, en az 2). Raporda oto N'nin yanında ayrı sütun; böyle bir N yoksa nedeni yazılır — kabul: test + tablo.
- [x] P19.3 Çözünürlük göstergesi: her altın sayım için en kısa bacağın mum sayısı ve "en ince ölçekte iç yapısı görülebilir mi" raporda. `scripts/check_label.py <json>`: tek etiket dosyası için içe aktarma + denetim + karşılaştırma özeti (oto N ve N_label) — kabul: test + betik çıktısı.
- [x] P19.4 Baseline: P19.2 sonrası `tests/gold/baseline.json` N_label dahil yeniden üretilir (bu seferlik insan onaylı; PROGRESS notu) — kabul: test.
- [x] P19.5 Rapor: `docs/quality/P19_gold_report.md` (oto N ve N_label yan yana; R-FRC-3 neden dağılımı her iki N için), betikle yeniden üretilebilir — kabul: rapor.
- [x] P19.6 Süre: verify < 120 sn kalmalı, hedef < 90 sn. P19.2'nin ek analizleri önbellekten gelir; en yavaş 10 test önce/sonra ölçülür. Hiçbir test atlanmaz ve gevşetilmez — kabul: ölçüm.
- [x] P19.7 Alt sayım teşhisi: SOL 5m c2 (c1'in 1. bacağı, 300→314) araç ağacında neden hiçbir derinlikte düğüm değil (max_depth, ölçek, çözünürlük)? Kısa teşhis; kural değişmez — kabul: teşhis notu.
Kabul testi (insan): `docs/gates/P19.md` ve `docs/quality/P19_gold_report.md`'yi oku; verify yeşil ve < 120 sn.

## Faz 20 — Canlı analiz servisi (crypto-chart bağlantısı)
Amaç: ElliottLens'i crypto-chart'a canlı analiz servisi olarak bağlamak. Veriyi ElliottLens çekmez; crypto-chart yalnızca KAPANMIŞ mumları gönderir. Kurallar: R-DEC-5, R-PIV-1, R-PIV-5. Kural belgesi değişmez.
Kısıtlar (insan): kural belgesine dokunma, test gevşetme yok, git push yok, kural belirsizliğinde tahmin yok.
P19 kararları (insan, 2026-12-07): etiketleme kuralı son pivottan sonra en az 30 mum; P19 rapor testi `test_gold_regression.py`'ye taşınır; onaylı faz raporları onay anında sha256 ile dondurulur; P19.3 tanımları onaylı; check_label süresi kabul.

- [x] P20.0 Küçük işler: P19 rapor testini `tests/test_gold_regression.py`'ye taşı (süre önce/sonra); onaylı faz raporlarını onay anında sha256 ile donduran mekanizma, P18 ve P19 raporlarına uygulanır — kabul: test + ölçüm.
- [x] P20.1 Artımlı API: oturum tabanlı uç noktalar (POST /sessions {symbol, interval, pivot_scale|auto, candles}, POST /sessions/{id}/candles {kapanmış mumlar}, GET /sessions/{id}/analysis). Kapanmamış ya da sırası bozuk mum açık hata koduyla reddedilir. Durum bellekte; oturum zaman aşımı ve üst sınır — kabul: test.
- [x] P20.2 Artımlı hesap: yeni mum hiçbir sayım ölçeğinde yeni pivot onaylatmıyorsa tam analiz yapılmaz; yalnızca R-DEC-5 fiyat geçersizleşmesi, end_provisional ve in_progress güncellenir; yeni pivot onaylanırsa yeniden analiz. Değişmez: her adımda artımlı sonuç, aynı önek üzerinde tam analizle birebir aynı (ilk 10, puanlar, tie_group) — kabul: eşitlik testi zorunlu.
- [x] P20.3 Onaylanmamış uç: in_progress'e son onaylı pivottan bu yana en uç fiyat ve barı (tentative_extreme) ekle; sayımlara girmez, etiketlenmez (R-DEC-5), yalnızca bilgi — kabul: test.
- [x] P20.4 Önbellek: (sembol, aralık, N, son onaylı pivota kadar mum içeriğinin özeti) anahtarlı LRU; bellek sınırı yapılandırılabilir — kabul: test.
- [x] P20.5 Tekrar oynatma ve kararlılık: `data/xrpusdt_5m.csv` ilk 300 mumdan başlayarak mum mum oynatılır. Ölçüm: adım başına süre (yeni pivotsuz / yeni pivotlu, p50/p95), #1 sayımın kaç kez değiştiği ve değişim anları, tam analiz sayısı. Hedef: yeni pivotsuz adım < 200 ms. Rapor: `docs/quality/P20_live_report.md` — kabul: test + rapor.
- [x] P20.6 Sözleşme: `docs/contracts/analysis_api.md` (crypto-chart için): uç noktalar, istek/yanıt örnekleri, hata kodları, sürümleme, CORS ayarı; OpenAPI ile tutarlılığını sınayan test — kabul: test + belge.
Kabul testi (insan): `docs/gates/P20.md` ve `docs/quality/P20_live_report.md`'yi oku; verify yeşil ve < 120 sn.

## Faz 22 — Canlı API v1.4
Amaç: P20 kapısındaki açık maddeleri kapatmak: kuyrukta sayım yönündeki uç (`overshoot_extreme`), mumsuz yanıt (`include_candles`), şema 1.4, verify süresi.
Sıra (insan): bu faz P21'den (kural ayarı) önce yürütülür. Numara 21 kural ayarına ayrıldığı için bu faz 22'dir; dosya sırası iş sırasıdır (Faz 13–20'nin Faz 12'den önce gelmesi gibi).
Kısıtlar (insan): kural belgesine dokunma, test gevşetme yok, git push yok, kural belirsizliğinde tahmin yok.
P20 kararları (insan, 2026-12-07): `tentative_extreme` mevcut yorumuyla kalır (son sayım pivotunun karşı türünün ucu; eşitlikte en erken bar). Kuyrukta fiyat bitiş pivotunu aştığında sayım yönündeki uç ayrı alanda verilir (P22.1). Analiz yanıtında mumlar isteğe bağlı olur (P22.2).

- [x] P22.1 `in_progress.overshoot_extreme` (R-DEC-5): yalnızca `end_provisional` true iken dolu, aksi halde null. Sayımın son pivotundan sonra sayım yönündeki en uç fiyat (son pivot H ise en yüksek high, L ise en düşük low); eşitlikte en erken bar. Alanlar `tentative_extreme` ile aynı (bar, zaman, fiyat, tür, kural kimliği). Yalnızca bilgi; sıralamayı ve etiketleri etkilemez — kabul: provisional olan/olmayan sentetik test, XRP N=10 beklenen değer (bar ≈ 991), artımlı = tam eşitliği alanı kapsar.
- [x] P22.2 `include_candles` (varsayılan true): `GET /sessions/{id}/analysis` ve `POST /analyze`; false iken `candles` yanıtta yok ya da boş (seçim sözleşmede gerekçeli); diğer her alan true ile birebir aynı — kabul: test; XRP 1000 mumda iki modda yanıt boyutu raporda.
- [x] P22.3 Şema 1.4: `API_SCHEMA_VERSION` 1.3 → 1.4 (alan ekleme = küçük sürüm); `docs/contracts/analysis_api.md` iki yeni alan ve parametre, örnekler gerçek çıktıdan; sürüm sabitini kullanan testler geçmiş yorumuyla güncellenir — kabul: OpenAPI tutarlılık testi yeşil.
- [x] P22.4 verify süresi: gerçek XRP örnekleme testi `slow` işaretiyle varsayılan verify dışına; `scripts/verify.py --full` slow dahil her şeyi çalıştırır; faz kapısında `--full` zorunlu (kapı prosedürüne yazılır). Sentetik her-adım eşitlik testleri kapsam kaybetmeden hızlandırılabiliyorsa hızlandırılır, değilse raporlanır — kabul: varsayılan verify ≤ 80 sn (iki ölçüm, makine boşta).
Kabul testi (insan): `docs/gates/P22.md`'yi oku; `scripts/verify.py` ≤ 80 sn ve `scripts/verify.py --full` yeşil.

## Faz 23 — Bakım
Amaç: P22 kapısındaki açık maddeler: dondurulmuş raporların betiklerce ezilmesine karşı koruma, xdist iç API'sine bağımlılığın güvenli hale getirilmesi, `--full` kuralı, web tiplerinin şema 1.4'e getirilmesi.
Sıra (insan): Faz 22'nin ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma, test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile, kural belirsizliğinde PROGRESS "Kural soruları"na yaz. Her görev ayrı commit, dal `feat/p20-live-analysis`.

- [x] P23.1 Dondurulmuş dosya koruması: ortak yardımcı, hedef yol `docs/quality/frozen_reports.json`'da kayıtlıysa yazmayı reddeder (çıkış 1, açık mesaj). Rapor yazan tüm betikler (live_replay, gold_report ve diğerleri) bu yardımcıyı kullanır. `live_replay.py`'de `--out` zorunlu (varsayılan yok) — kabul: her betik dondurulmuş bir yola yazmayı reddeder (test).
- [x] P23.2 xdist: `pytest-xdist>=3.6,<4` sabitlenir. `tests/conftest.py` dağıtımı, beklenen iç API (`LoadFileScheduling._reschedule`, `_pending_of`, `workqueue`) yoksa tek bir uyarı verip varsayılan dağıtıma döner; test düşmez — kabul: iç API yokmuş gibi yapılınca (monkeypatch) uyarı ve dönüş testi.
- [x] P23.3 `--full` kuralı: `src/elliottlens` altında canlı, artımlı ya da analiz hattına dokunan görevde commit'ten önce `scripts/verify.py --full` zorunlu; `.claude/commands/autopilot.md`, `phase-gate.md` ve README'de yazılı. `verify.py`, main'e göre değişen dosyalar bu yollardaysa uyarı basar ve `--full` önerir; yol listesi tek yerde — kabul: test.
- [x] P23.4 Web tipleri: `web/src/types.ts`'e şema 1.4 alanları (`tentative_extreme`, `overshoot_extreme`), `include_candles` parametresi ve oturum uç noktalarının tipleri. UI değişikliği yok — kabul: web testleri, tip denetimi ve e2e yeşil.
Kabul testi (insan): `docs/gates/P23.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil; PR taslağı (`docs/gates/P22_pr_description.md`) P22 ve P23'ü kapsar.

## Faz 24 — Canlı API 1.5
Amaç: crypto-chart'ın istekleri (`crypto-chart/docs/elliottlens_requests.md`, salt okunur kaynak) 1–5: yinelenen mumda idempotent ekleme, `sendBeacon` ile oturum kapatma, yanıtın kapsadığı mum aralığı, ağaç pivotlarının yanıtta bulunma garantisi, `structure_changed`. İstek 6 (derece önerisi) ve 7 (aylık aralık) yapılmaz; sözleşmede gerekçesiyle "planlanmadı" yazılır.
Sıra (insan): Faz 23'ün ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma, test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile. Faz `api/` yollarına dokunur: her commit'ten önce `scripts/verify.py --full`. Her görev ayrı commit, dal `feat/p24-live-api-1-5`.

- [x] P24.1 Yinelenen mum idempotent (istek 3, yüksek öncelik): `POST /sessions/{id}/candles`'ta oturumda zaten olan aynı timestamp ve aynı OHLCV'li mum 200 döner, hiçbir şey eklenmez. Aynı timestamp, farklı değer: `409 DUPLICATE_TIMESTAMP` (değişmez). Karışık parti (önce zaten var olan aynı mumlar, sonra yeniler): aynılar atlanır, yeniler eklenir. Parti atomik kalır: biri bile hatalıysa hiçbir şey değişmez — kabul: tüm durumlar için test.
- [x] P24.2 `POST /sessions/{id}/close` (istek 4): gövdesiz, `204`; bilinmeyen oturum da `204` (idempotent, `sendBeacon` için). `DELETE` aynen kalır — kabul: test.
- [x] P24.3 Yanıt kapsamı (istek 2): `AnalyzeResponse`'a `candle_count`, `first_timestamp`, `last_timestamp`; `/analyze` ve oturum analizinde aynı (`include_candles`'tan bağımsız) — kabul: test.
- [x] P24.4 Ağaç pivot garantisi (istek 1): sözleşmede "`ranked_counts[].tree` içindeki her `pivot_indices` barı `pivots` ∪ `verification_pivots` içinde bulunur" — kabul: sentetik veri ve XRP üzerinde artımlı oynatmanın her adımında test.
- [x] P24.5 `structure_changed` (istek 5): mum ekleme yanıtında (`SessionOut`) `structure_changed: bool`; yapısal imza değiştiyse (bir sonraki analiz tam analiz) true — kabul: XRP kısa oynatmada yeni pivotlu adımlarla birebir örtüşme testi.
- [x] P24.6 Şema 1.5 ve sözleşme: `API_SCHEMA_VERSION` 1.4 → 1.5; sözleşme ve örnekler gerçek çıktıdan; istek 6 ve 7 "planlanmadı" (gerekçeli) — kabul: OpenAPI ve `web/src/types.ts` tutarlılık testleri yeşil.
Kabul testi (insan): `docs/gates/P24.md`'yi oku (verify ve `--full` test sayısı ve süre; kısa oynatmada artımlı = tam, yeni alanlar dahil; uvicorn ile gerçek HTTP denemesi: yinelenen mum, close, structure_changed); PR main'e açık, merge edilmemiş.

## Faz 25 — Alt zaman dilimiyle doğrulama
Amaç: R-FRC-4 ölçeklerinde doğrulanamayan ya da R-PIV-6 engelli bacakları alt zaman dilimi mumlarıyla doğrulamak (R-FRC-5); API, sözleşme ve etiket formatını buna göre genişletmek. Kurallar: R-FRC-3, R-FRC-4, R-FRC-5, R-PIV-6, R-MEAS-1.
Sıra (insan): Faz 24'ün ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma (R-FRC-5'i insan ekledi), test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile, kural belirsizliğinde PROGRESS "Kural soruları"na yaz ve o kısımda dur. Analiz hattına dokunan commit'lerden önce `scripts/verify.py --full`. Her görev ayrı commit, dal `feat/p25-lower-tf`.

- [x] P25.1 Kural belgesi: R-FRC-5'in varlığını ve metnini sınayan metin testleri; belgenin sha256'sına bağlı kontrol varsa yeni değer; belge insan değişikliği olarak ayrı commit — kabul: test.
- [x] P25.2 Motor: `run_analysis`'e isteğe bağlı alt zaman dilimi mumları; R-FRC-5 uygulaması; alt verinin üst mumlarla tutarlılık denetimi (üst mumun high/low'u alt mumların uç değerine eşit), tutarsızlıkta kodlu hata. Alt veri yoksa çıktı bayt bayt aynı (mevcut testler ve gold baseline değişmeden yeşil) — kabul: sentetik testler (üstte doğrulanamayıp altta doğrulanan bacak, altta da doğrulanamayan bacak, R-PIV-6 engelinin kalkması, tutarsız alt veri).
- [x] P25.3 API ve sözleşme: `/analyze` ve oturumlara isteğe bağlı `lower_candles` + `lower_interval` (oturumda yalnızca kapanmış alt mumlar; artımlı = tam eşitliği alt veriyle de); yeni alan `verified_timeframe`; `/health`'e `version` ve `schema` (crypto-chart istek 8); `POST /labels/check` (check_label mantığı JSON: hata/uyarı listesi, her maddede bacak indeksi, kod, mesaj). Şema 1.6 — kabul: test; sözleşme, OpenAPI testleri ve `web/src/types.ts` güncel.
- [x] P25.4 Etiket formatı: label_format v2'ye isteğe bağlı alt zaman dilimi CSV başvurusu (geriye uyumlu küçük sürüm); şema, sözleşme, import_labels, check_label ve gold_report kullanır; check_label kısa bacak kuralı: alt veri yoksa hata, varsa ve bacak altta ≥ 8 mumsa geçer — kabul: test.
- [x] P25.5 Altın küme ihtiyacı: her etiket için gereken alt zaman dilimi ve zaman aralığı makinece okunur listede (`docs/quality/P25_lower_tf_needs.json`; crypto-chart bu listeyle veri çeker) — kabul: test + dosya.
Kabul testi (insan): `docs/gates/P25.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil; PR main'e açık, merge edilmemiş.

## Faz 26 — Bakım
Amaç: P25 kapısındaki açık maddeler: 1m etiketlerin alt zaman dilimi (1s) ve varsayılan verify süresi.
Sıra (insan): Faz 25'in ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma, test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile. Analiz hattına dokunan commit'lerden önce `scripts/verify.py --full`. Kapsam kaybı olacak değişiklik yapılmaz; önerilir ve kapıda bırakılır. Her görev ayrı commit, dal `feat/p26-maint`.

- [x] P26.1 1m → 1s alt zaman dilimi eşlemesi: `1s` aralığı motor, API, etiket formatı ve `lower_tf_needs`'te desteklenir; liste yeni dosyada yeniden üretilir (`docs/quality/P26_lower_tf_needs.json`; P25 dosyası dondurulmuş tarihtir, üretim testi P26 dosyasına taşınır) — kabul: test + dosya.
- [x] P26.2 Verify hızı: `pytest --durations` ile en yavaş 20 test raporlanır; `slow` aday listesi gerekçesiyle önerilir. Hedef varsayılan verify ≤ 80 sn. Kapsam kaybı olacak değişiklik yapılmaz, öneri kapıda bırakılır — kabul: rapor + test sayısı ve süre.
Kabul testi (insan): `docs/gates/P26.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil; PR main'e açık, merge edilmemiş.

## Faz 27 — Etiket bakımı
Amaç: altın kümedeki v1 etiketlerini v2'ye yükseltmek ve alt zaman dilimi verisinin üst mumlarla tutarlılık denetimine 1 tick'lik veri toleransı tanımak.
Sıra (insan): Faz 26'nın ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma (tick toleransı kural değil, veri tutarlılık denetimidir), test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile. Analiz hattına dokunan commit'lerden önce `scripts/verify.py --full`. Her görev ayrı commit, dal `feat/p27-labels-v2`.

- [x] P27.1 v1 → v2 yükseltme: `data/labels`'taki 3 v1 JSON'u (AVAX 1h, SOL 1m ×2) mevcut v1→v2 dönüştürücüsüyle v2 olarak yeniden yazılır; her birinin `.bak` yedeği alınır. Gold baseline ve tüm altın küme testleri değişmeden yeşil kalır; değişirse yazılmaz, fark raporlanır — kabul: test + baseline aynı.
- [x] P27.2 Alt veri toleransı: üst mumun high/low'u ile alt mumların uç değeri arasında en fazla 1 tick fark kabul edilir; tick CSV fiyatlarının ondalık basamağından çıkarılır. Fark varsa uyarı `LBL-LOWER-TICK`; 1 tick'ten büyük fark yine hata. Motor (R-FRC-5), içe aktarma ve `/labels/check` aynı kuralı kullanır. Sözleşmeye yazılır, şema 1.7 — kabul: test; sözleşme, OpenAPI testleri ve `web/src/types.ts` güncel.
- [x] P27.3 `docs/quality/P27_lower_tf_needs.json` üretilir — kabul: test + dosya.
Kabul testi (insan): `docs/gates/P27.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil; PR main'e açık, merge edilmemiş.

## Faz 28 — R-FRC-5 teşhisi
Amaç: alt zaman diliminde denenip doğrulanamayan bacakların nedenini görünür kılmak ve alt veride görülen ardışık aynı tür pivotların kaynağını bulmak.
Sıra (insan): Faz 27'nin ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): kural belgesine dokunma; kural belirsizliğinde "Kural soruları"na yaz ve dur. Test gevşetme yok, dosya düzenlemesi yalnızca Edit/Write ile. Analiz hattına dokunan commit'lerden önce `scripts/verify.py --full`. Dondurulmuş raporlar değişmez (`--ignore-lower` koşulu geçerli). Her görev ayrı commit, dal `feat/p28-frc5-diag`.

- [x] P28.1 Ardışık aynı tür pivot: alt verideki bacak içi pivot dizisinde görülen HH/LL'nin (ör. SOLUSDT_5m#c1 bacak 3, ölçek 3; R-PIV-3) nedeni bulunur: uç (anchor) seçimiyle ölçek pivotlarının birleşmesi, pencere kesimi ya da gerçek veri. Hataysa testle sabitlenip düzeltilir; değilse gerekçesiyle raporlanır — kabul: test veya gerekçeli rapor.
- [x] P28.2 Teşhis raporu: alt veride denenip doğrulanamayan her bacak için düşen kural(lar) ölçek bazında gösterilir; `gold_report`'a yeni R-FRC-3 nedeni "(d) alt veride de doğrulanmadı" ve kısa neden eklenir. Dondurulmuş raporlar değişmez — kabul: test + dondurulmuş rapor denetimi yeşil.
- [x] P28.3 İçe aktarım tablosu: dosya düzeyindeki uyarılar "dosya:" önekiyle yazılır (`None:` yerine); sütun başlığı "Uyarılar" olur — kabul: test.
- [x] P28.4 (insan kararı, P28 engeli) Alt veri ihtiyaç listesi: P27'den sonraki backfill (1s) ile `docs/quality/P28_lower_tf_needs.json` üretilir; üretim testi P27 dosyasından (dondurulmuş tarih, verisi saklanmadı) bu dosyaya taşınır. Gerçek kümedeki `LBL-LOWER-TICK` uyarıları tam 3 satıra (dosya, mum, kenar) sabitlenir — kabul: test + dosya.
- [x] P28.5 (insan kararı, P28.1 kural sorusu) R-FRC-5 uçları alt dizide pivot: bacak uçları tanım gereği her alt ölçekte pivot sayılır; ucun yanındaki aynı tür iç pivot uçtan daha uç değilse düşer (R-PIV-3), daha uçsa bacak o ölçekte doğrulanmaz. Kural belgesi değişmez; yorum PROGRESS'te — kabul: test; dondurulmuş raporlar aynı.
- [x] P28.6 (insan kararı) İhtiyaç aralığı payı: `lower_tf_needs` aralığı iki yandan en büyük alt ölçek (N/2 alt mum) kadar genişletilir; `P28_lower_tf_needs.json` yeniden üretilir; kapı raporuna "crypto-chart backfill yeniden çalıştırılmalı" notu — kabul: test + dosya.
Kabul testi (insan): `docs/gates/P28.md`'yi oku (5 etiketin tüm bacakları için yeni neden dağılımı ve P28.1 sonucu); `scripts/verify.py` ve `scripts/verify.py --full` yeşil; PR main'e açık, merge edilmemiş.

## Faz 29 — Alt veride R-PIV-6 dış mum teşhisi (yalnızca ölçüm, kural değişmez)
Amaç: alt veride R-PIV-6 dış mumuna takılan (d) bacaklarında dış mumların türünü ve kaldırılmalarının etkisini ölçmek.
Sıra (insan): Faz 28'in ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): yalnızca ölçüm; motor ve kural belgesi değişmez, tahminle kural değiştirilmez. Canlı veri testi kırılırsa gevşetilmez, durulup raporlanır. Kapıda dur; push ve PR yok. Dal `feat/p29-piv6-lower`. Rapor `docs/quality/P29_piv6_lower.md`.

- [x] P29.1 Güncel veri: güncel `data/labels` ile `gold_report --phase P28` dondurulmuş yolun dışına üretilir; P28 raporuyla farkı özetlenir — kabul: fark özeti raporda, canlı veri testleri yeşil.
- [x] P29.2 Dış mum sınıfları: (d) bacaklarında R-PIV-6'ya takılan her (bacak, ölçek) için dış mumlar sınıflanır: (i) gerçek tek mum tepe+dip, (ii) en az biri R-PIV-2 eşit fitil grubu üyesi, (iii) high == low düz mum. Sınıf başına sayı ve örnek; (ii)/(iii) sayılmasaydı engelden kurtulacak bacak sayısı yalnızca betikte ölçülür — kabul: test + rapor; motor değişmez.
- [x] P29.3 Karar soruları `PROGRESS.md` > "Kural soruları"na yazılır — kabul: sorular ölçümlere dayanır, kural değişmez.
- [x] P29.4 (insan, veri hazırlık ayarı; kural değil) `lower_tf_needs.py` aralığı tam üst mumlara yuvarlar (`start` aşağı, `end` yukarı; N/2 alt mumluk payın tamamını kapsar). Yeni liste `docs/quality/P29_lower_tf_needs.json`; dondurulmuş P28 dosyası değişmez — kabul: etiket denetiminin (`LBL-LOWER`) aralığı kabul ettiği test + dosya.
Kabul testi (insan): `docs/quality/P29_piv6_lower.md` ve `docs/gates/P29.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 30 — 1m etiketler için kaba alt veri ölçümü (1s→5s/15s yerel toplama) ve eşit fitil–R-PIV-6 yeniden ölçümü
Sıra (insan): Faz 29'un ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): motor, API eşlemesi (1m→1s) ve kural belgesi değişmez; her şey ölçüm betiğinde. `data/labels`'a yazılmaz. Aynı test 3 kez kalırsa dur. Dosya düzenlemeleri yalnızca Edit/Write ile. Kapıda dur; push ve PR yok. Dal `feat/p30-coarse-lower`. Rapor `docs/quality/P30_coarse_lower.md`.

- [x] P30.1 Kaba alt mumlar: iki 1m etiketin 1s alt CSV'sinden yerelde 5s ve 15s mum üretilir (OHLC toplama, eksik saniye raporlanır); çıktı `data/labels_snapshots/P30` altında, sha256 sabit — kabul: toplama ve eksik saniye testi, manifest, yeniden üretim testi.
- [x] P30.2 R-FRC-5 karşılaştırması: bu etiketlerin tüm bacaklarında R-FRC-5 1s, 5s ve 15s ile ayrı ayrı çalıştırılır (ölçekler R-FRC-4 sayıları, alt mum biriminde). Bacak başına: doğrulandı / (d) + düşen kural / arama sınırı — kabul: test + raporda karşılaştırma tablosu.
- [x] P30.3 Dış mumlar: her alt aralıkta R-PIV-6 dış mumları P29.2 sınıflarıyla sayılır; "eşit fitiller önce tek pivota indirilip sonra R-PIV-6 bakılsa" varyantı yalnızca ölçüm olarak uygulanır, kaç bacağın doğrulandığı yazılır — kabul: test + rapor; motor değişmez.
- [x] P30.4 Varsayılan verify'daki en yavaş 10 test süreleriyle listelenir, `slow` adayı önerilir; işaretleme uygulanmaz (karar insanın) — kabul: rapor.
- [x] P30.5 Bulgulara göre karar soruları `PROGRESS.md` > "Kural soruları"na yazılır — kabul: sorular ölçümlere dayanır, kural değişmez.
Kabul testi (insan): `docs/quality/P30_coarse_lower.md` ve `docs/gates/P30.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 31 — Kural seti v2 (P21'den önce)
Amaç: kullanıcının yeni kural kararlarını (`docs/rules_draft_P31.md`) koda, API'ye, puanlamaya ve etiket formatına uygulamak.
Sıra (insan): Faz 30'un ardından, P21'den (kural ayarı) önce yürütülür; dosya sırası iş sırasıdır.
Ön koşul (insan): taslaktaki "Açık sorular" cevaplanır ve `docs/elliott_rules.md` insan tarafından düzenlenir. Belge düzenlenmeden P31.1'e başlanmaz.
Kısıtlar (insan): ajan kural belgesine dokunmaz; kural belirsizliğinde "Kural soruları"na yaz ve dur. Önce test; test gevşetme yok (eski kural metnini sabitleyen testler yeni metne göre güncellenir, gerekçesi PROGRESS'e yazılır). Analiz hattına dokunan commit'lerden önce `scripts/verify.py --full`. Dondurulmuş raporlar değişmez. Dal `feat/p31-rules`.

- [x] P31.1 Kompleks düzeltmenin 4 türe ayrılması: `RuleId`/`GuidelineId` yeni belgeyle eşlenir (insanın belge düzenlemesiyle aynı commit; kalkan kimlikler koddan çıkar, `.agents/rules/domain.md` kimlik listesi güncellenir). `wxy`/`wxyxz` yerine `double_zigzag`, `triple_zigzag`, `double_combo`, `triple_combo`: yapı türleri, parser, doğrulayıcılar, geçersizleşme seviyesi ve API şeması (`ranked_counts[].possible_role` dahil, R-DIA-8; taslak B.7). API ve sayım ağacı şema sürümleri artar — kabul: test; kural sözleşmesi ve OpenAPI testleri yeşil, `docs/contracts/analysis_api.md` ve `web/src/types.ts` güncel.
- [x] P31.2 Diğer kural değişiklikleri: R-MEAS-2 ölçümü (P11.7 iç pivot denetimi bitiş pivotuna çekilir), itki, diyagonal (4→1 örtüşme zorunlu, bitişi aşılan üçlü yapının yeniden etiketlenmesi), flat (B/A sınırları ve türleri), üçgen (bacaklar ve konum) — kabul: test; her ihlal yeni kural kimliğini taşır.
- [x] P31.3 Puanlama değişiklikleri: alternasyon yalnızca itkide (G-ALT-1, R-DEC-1) ve yeni sert/yatay sınıflarıyla, diyagonal biçim yönergesi, flat B/A ve C/A hedefleri, B/A > 1,382 cezası, flatın A ve B'sinde üçlü yapı yönergesi; `config/scoring.yaml` güncellenir — kabul: test; sayılar belgeden ya da ayardan gelir.
- [x] P31.4 Her yeni ve değişen kural için en az bir olumlu ve bir olumsuz sentetik fikstür testi; eşitlik sınırları (0,786; 1,0; 1,236; 1,382; tam değme) ayrıca — kabul: kural kimliği → test eşlemesi eksiksiz, eksik kimlikte test kırılır.
- [x] P31.5 Etiket formatı ve `import_labels` yeni türleri tanır (format sürümü ve JSON şeması güncellenir). Eski `wxy`/`wxyxz` etiketlerinde tür fiyattan çıkarılabiliyorsa atanır, çıkarılamıyorsa dosya ve sayım adıyla raporlanır; tahmin edilmez, `data/labels` bu görevde yeniden yazılmaz — kabul: test + geçiş listesi; sözleşme güncel, crypto-chart tarafında gereken değişiklik kapı raporunda.
- [x] P31.6 Altın küme ve snapshot etkisi raporu `docs/quality/P31_rules_impact.md`: sayım başına eski ve yeni kural setiyle geçerlilik, düşen kural ve sıra. Koşul sabitleme: eski raporlar ve `tests/gold/baseline.json` sessizce yeniden yazılmaz; yeni koşul `data/labels_snapshots/P31` ve sha256 manifestiyle sabitlenir, eski kural setine bağlı yeniden üretim testleri için öneri rapora yazılır — kabul: rapor + test; baseline değişikliği insan kararı.
Kabul testi (insan): `docs/gates/P31.md` ve `docs/quality/P31_rules_impact.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 32 — İç içe etiket (P21'den önce)
Amaç: kullanıcı bir sayımın bir bacağının içini ayrı bir sayımla etiketleyebilsin; etiket denetimi o bacağı motorun kendi aramasıyla değil, kullanıcının iç sayımıyla doğrulasın.
Sıra (insan): Faz 31'in ardından, P21'den önce yürütülür; dosya sırası iş sırasıdır.
Kararlar (insan, 2026-12-18): 1) İç sayım bağı mevcut `parent_id` + `parent_label` alanlarıdır (bacak, bittiği pivotun etiketiyle); yeni alan eklenmez. 2) Bir bacağın en fazla bir **birincil** (`is_primary: true`) iç sayımı olur ve bacağı o doğrular; alternatif iç sayımlar kendi başına denetlenir, bacağı doğrulamaz. 3) Üst ya da iç sayımın derecesi `null` ise derece denetimi atlanır, uyarı verilir. 4) Koşul sabitleme: mevcut yeniden üretim testleri ve dondurulmuş raporlar "iç sayım kapalı" (yalnızca motor) koşulunda koşar; yeni davranış ayrı testlerle sınanır, gerçek veriye etkisi kapı raporunda.
Kısıtlar (insan): dal `feat/p32-nested-labels`, push/PR yok. `data/labels`, `data/labels_pending`, `data/labels_snapshots`'a dokunulmaz. Kural belgesine dokunulmaz. Görev commit'lerinden önce `scripts/verify.py --full`. Analiz motoru (`/analyze`, canlı) değişmez.

- [x] P32.1 Etiket biçimi v2.3 (`schema_version` 2 kalır, geriye uyumlu): `parent_id`/`parent_label` iç sayım bağı olarak tanımlanır; derece listesi TradingView'ın Elliott derece listesinin tamamına genişletilir (eksikler geriye uyumlu eklenir); `label_format.md` ve JSON şeması güncellenir; eski dosyalar aynen geçerli — kabul: test; eski biçim fikstürü aynen içe aktarılır.
- [x] P32.2 İçe aktarma denetimi, yeni `LBL-` kodları (`label_format.md`'de): üst sayım ve bacak var; iç sayımın ilk ve son pivotu üst bacağın iki ucuyla aynı mum ve fiyat; derece üst derecenin bir altı (null → uyarı); bir bacakta en fazla bir birincil iç sayım; döngü yok, derinlik sınırsız; iç sayımın yapısı o konumda izinli (R-IMP-4, R-DIA-4/5, R-FLT-1, R-ZZ-1, R-TRI-1/2, R-WXY-2, R-MZZ-1, R-CMB-1/2/4) — kabul: her yeni kod için olumlu ve olumsuz test.
- [x] P32.3 Denetim (audit, gold_report, `/labels/check`): iç sayımı olan bacak iç sayımla özyinelemeli denetlenir (kaynak `label`; iç sayım geçersizse bacak geçersiz, ihlaller raporlanır); olmayan bacak motorla (R-FRC-3/4/5, kaynak `engine`); raporlarda bacak kaynağı; `/labels/check` yanıtı bacak kaynağını ve iç sayım ihlallerini döndürür, `analysis_api.md` ve şema sürümü 1.8 → 1.9 — kabul: test; mevcut yeniden üretim testleri "iç sayım kapalı" koşulunda aynı.
- [x] P32.4 Sentetik iç içe etiket fikstür seti: iç sayımla doğrulanan bacak, iç sayımı geçersiz olan bacak, iki seviyeli iç içelik, eski biçim dosyası; LBL kodu → test eşlemesi eksiksiz (eksik kodda test kırılır) — kabul: test.
- [x] P32.5 Kapı taslağı `docs/gates/P32.md`: gerçek veriye etki (iç sayım açık/kapalı), crypto-chart'ın bilmesi gerekenler (biçim alanları, derece listesi, `/labels/check` yanıtı) ayrı başlıkta — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P32.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 33 — Serbest etiket ve çoklu zaman dilimi (P21'den önce)
Amaç: kullanıcı bir dosyada farklı zaman dilimlerinde sayım çizebilsin ve pivot fiyatını serbest yerleştirebilsin; denetim her sayımı kendi zaman diliminin mumlarıyla ve mumların fitil fiyatıyla yapsın.
Sıra (insan): Faz 32'nin ardından, P21'den önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): dal `feat/p33-free-labels`, push/PR yok; GATE P33'te dur. `data/labels*` klasörlerine ve kural belgesine dokunulmaz. Görev commit'lerinden önce `scripts/verify.py --full`. Test gevşetme yok; etkilenen eski testler koşul sabitlemeyle. Aynı test 3 kez kalırsa dur. Analiz motoru (`/analyze`, canlı) değişmez.

- [x] P33.1 Etiket biçimi v2.4 (`schema_version` 2 kalır, geriye uyumlu): `counts[].interval` (yoksa dosyanın `interval`'ı), dosya düzeyinde `candles_files` (`{"<interval>": "<csv>"}`; yoksa mevcut ana/alt CSV alanları); kullanılan her zaman diliminin CSV'si yüklenir; `label_format.md` ve JSON şeması — kabul: test; eski biçim dosyaları aynen içe aktarılır.
- [x] P33.2 Serbest fiyat: çizilen fiyat korunur, pivot kendi sayımının zaman dilimindeki muma zamanla eşlenir ve denetim o mumun `kind`'a göre high/low değerini (normalize fiyat) kullanır; fark hata değil bilgidir — kabul: test.
- [x] P33.3 `LBL-INNER-ENDS` yeni tanım: iç sayımın ilk/son pivotu, üst bacağın ilgili uç mumunun `[t, t + üst interval)` aralığında ve aynı `kind` ise aynı noktadır, denetimde üst pivotun normalize fiyatı kullanılır; aralık dışı hata; iç sayım üst sayımla aynı ya da daha küçük zaman diliminde — kabul: aralık içi/dışı testleri.
- [x] P33.4 Denetim: her sayım kendi zaman diliminin mumlarıyla (R-FRC-5 alt verisi dahil); `/labels/check` yanıtında sayım başına `interval`, pivot başına normalize fiyat; API şema sürümü artar; `analysis_api.md`, `web/src/types.ts`, betikler güncel — kabul: test.
- [x] P33.5 Çok zaman dilimli iç içe fikstür (5m üst, 1m iç), serbest fiyat ve eski biçim fikstürleri; LBL kodu → test eşlemesi eksiksiz — kabul: test.
- [x] P33.6 İnsan kararları (2026-12-19): son mumun ötesindeki pivotu içeren sayım ve iç sayımları uyarıyla atlanır (`LBL-BEYOND-LAST`), dosya reddedilmez; `LBL-INNER-ENDS` hata kalır; `/labels/check` `candles_csvs` alanının adı ve biçimi sözleşmede kesinleşir — kabul: test.
- [x] P33.7 `counts[].style` (isteğe bağlı nesne, yalnızca görünüm): şema kabul eder, içe aktarma ve denetim yok sayar — kabul: test.
- [x] P33.8 Kapı taslağı `docs/gates/P33.md`: biçim değişiklikleri, kod kararları (gerekçeyle), gerçek veriye etki, "crypto-chart'ın bilmesi gerekenler" — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P33.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 34 — Flat B sınırı (P21'den önce)
Amaç: B/A'sı 0,786 ile 0,80 arasında olan flat geçerli kalsın ama puanı düşsün. İnsan kararı: B/A < 0,786 flat değildir (değişmedi); 0,786 ≤ B/A < 0,80 düzenli flattır ve puan 0,9 ile çarpılır (yeni yönerge G-FLT-4, başlangıç değeri, Faz 21'de ayarlanacak); 0,80 ≤ B/A ≤ 1,0 cezasız düzenli flattır; koşan ve genişleyen sınırları aynıdır.
Sıra (insan): Faz 33'ün ardından, P21'den önce yürütülür; dosya sırası iş sırasıdır.
Kısıtlar (insan): dal `feat/p34-flat-b`, push/PR yok; GATE P34'te dur. Kural belgesinde yalnızca R-FLT-2 ve G-FLT-4 düzenlenir (geçici izin; koruma kaldır → düzenle → geri koy → sha256 → Edit denemesi engelli). Dosya düzenlemesi yalnızca Edit/Write ile. Görev commit'lerinden önce `scripts/verify.py --full`. Test gevşetme yok; etkilenen eski testler koşul sabitlemeyle. Dondurulmuş raporlar ve `tests/gold/baseline.json` değişmez.

- [x] P34.1 Kural metni: R-FLT-2 düzenlemesi ve yeni G-FLT-4 (koruma prosedürüyle), `GuidelineId.G_FLT_4`, sınırı ondalık tam karşılaştırmayla bulan sayaç, metin ve sınır testleri (0,7859 / 0,786 / 0,7999 / 0,80) — kabul: test; iki koruma dosyasının sha256'sı önce ve sonra aynı.
- [x] P34.2 Puan: `config/scoring.yaml` çarpanı (0,9), yükleyici, puan dökümü ve eşit puan anahtarı; geçerlilik değişmez — kabul: test; çarpan 1,0 iken puan eskisiyle aynı.
- [x] P34.3 Altın küme ve gerçek veri etkisi (iç sayım kapalı/açık), kapı taslağı `docs/gates/P34.md` — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P34.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 35 — Etiket denetiminde iç yapı kontrolü kapalı (P21'den önce)
Amaç: kullanıcının etiketleri denetlenirken bacakların iç yapısı (R-FRC-3/4/5) aranmasın; kullanıcıya güvenilsin. Motorun analizi (`/analyze`, oturumlar, Canlı Elliott) değişmez.
Sıra (insan): Faz 34'ün ardından, P21'den önce yürütülür; dosya sırası iş sırasıdır.
Kararlar (insan, 2026-12-20): 1) İç sayımı olmayan bacakta iç yapı doğrulanmaz, kaynağı `user`'dır (güvenildi), R-FRC-3 bulgusu üretilmez. 2) İç sayımı olan bacak P32/P33'teki gibi iç sayımıyla özyinelemeli denetlenir. 3) Fiyat ve geometri kuralları aynen denetlenir. 4) Bacak türüne dayanan kurallar yalnızca türü iç sayımdan bilinen bacağa uygulanır, diğerlerinde atlanır. 5) Eski davranış `--strict` (CLI) ve `"strict": true` (API isteği) ile seçilir.
Kısıtlar (insan): dal `feat/p35-label-trust`, push/PR yok; GATE P35'te dur. Dosya düzenlemesi yalnızca Edit/Write ile. Görev commit'lerinden önce `scripts/verify.py --full`. Test gevşetme yok; etkilenen eski testler koşul sabitlemeyle (strict). Dondurulmuş raporlar ve yeniden üretim testleri strict koşulda aynen. Kural belgesi değişmez; gerekirse dur ve sor.

- [x] P35.1 Denetim çekirdeği (`labels/audit.py`, saf): varsayılan "kullanıcıya güven" koşulu, bacak kaynağı `user`, türü bilinen/bilinmeyen bacak kuralları, `strict` seçeneği; motorla ölçüm yapan eski betikler strict'e sabitlenir — kabul: kural başına olumlu ve olumsuz test; strict sonuçlar eskisiyle aynı.
- [x] P35.2 `check_label.py --strict` ve `/labels/check` `strict` isteği: bacak kaynağı `user`/`label`/`engine`, özet satırı, API şema sürümü 1.10 → 1.11, `analysis_api.md`, `label_format.md`, `web/src/types.ts` — kabul: test.
- [x] P35.3 `gold_report.py --strict`: varsayılan yeni koşul; dondurulmuş raporlar `--strict` ile birebir üretilir — kabul: test.
- [x] P35.4 Altın küme etkisi (eski/yeni geçerli sayım, engelleyen kurallar) ve "crypto-chart'ın bilmesi gerekenler" ile kapı taslağı `docs/gates/P35.md` — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P35.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 36 — Aralık analizi (P21'den önce)
Amaç: kullanıcının grafikte seçtiği aralık, kendi uzunluğuna uygun küçük N ile analiz edilsin; seçimin uçları pay mumlarıyla pivot olabilsin.
Sıra (insan): Faz 35'in ardından, P21'den önce yürütülür; dosya sırası iş sırasıdır.
Kararlar (insan, 2026-12-20): 1) Aralık analizinde ölçek N1'dir: N = max(2, ⌊seçimin mum sayısı / 25⌋), en çok 5. Yalnızca aralık analizi; Canlı Elliott ve oturumlar değişmez. 2) Aralık analizinde kökteki üçgen geçerlidir ve "olası 4/B/X" olarak işaretlenir. `/labels/check` ve altın küme denetiminde kullanıcının kökteki üçgen etiketi R-TRI-2 ihlali sayılmaz. Canlı Elliott ve oturumlar değişmez. Üçgenle biten kombo kökte her yerde yasaktır (R-CMB-4).
Kısıtlar (insan): dal `feat/p36-range`, push/PR yok; GATE P36'da dur. Dosya düzenlemesi yalnızca Edit/Write ile. Görev içinde yalnızca ilgili test dosyaları; `scripts/verify.py --full` yalnızca kapıdan önce bir kez; ek galeri/rapor yok. Aynı test 3 kez kalırsa dur. Kural belgesinde yalnızca R-PIV-5 ve R-TRI-2, koruma prosedürüyle.

- [x] P36.1 Kural belgesi (R-PIV-5 aralık istisnası, R-TRI-2 kök üçgen maddesi), N1 ölçek seçimi ve doğrulayıcıda açık izinle kök üçgen — kabul: metin ve sınır testleri; izin verilmeyen çağrılar eskisi gibi.
- [x] P36.2 `POST /analyze` aralık modu: `selection: {start, end}`, pay mumları yalnızca pivot doğrulaması için, alt zaman dilimi mumları, en küçük seçim sınırı, `possible_role: "triangle_4bx"`, API şema sürümü 1.12 → 1.13, `analysis_api.md`, `web/src/types.ts` — kabul: test; seçimsiz analiz ve oturumlar aynı.
- [x] P36.3 Etiket denetimi: kökteki üçgen etiketi R-TRI-2 ihlali değildir (`/labels/check`, altın küme denetimi) — kabul: test.
- [x] P36.4 Eşit fitil (R-PIV-2) varyantlarında aynı gruplamanın tekrar değerlendirilmemesi — kabul: önce/sonra sayım, puan ve sıra birebir aynı (karşılaştırma testi).
- [x] P36.5 Aralık modunun ölçümü (güncel ve P31 etiketleri, alt veriyle ve alt verisiz; 13 fikstür) ve "crypto-chart'ın bilmesi gerekenler" ile kapı taslağı `docs/gates/P36.md` — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P36.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 37 — "İç yapısı doğrulanamadı" listesi (P12'den önce)
Amaç: fiyat kurallarının hepsine uyan, ama bacaklarının iç yapısı doğrulanamadığı için (R-FRC-3) reddedilen adaylar, istek üzerine ayrı bir listede gösterilsin; listenin ne kadar güvenilir olduğu ölçülsün.
Sıra (insan): Faz 36'nın ucundan ayrı dalda, Faz 36 onayı beklerken yürütülür.
Kısıtlar (insan, 2026-12-20): dal `feat/p37-unverified` (`feat/p36-range` ucundan), push/PR yok; GATE P37'de dur. Varsayılan davranış değişmez: ana liste, puan ve sıra birebir aynı. Kural belgesine dokunulmaz; gereken kural metni raporda `TODO(user)` olarak önerilir. Görev içinde yalnızca ilgili testler; `scripts/verify.py --full` yalnızca kapıda bir kez. Aynı test 3 kez kalırsa dur. Kapsam dışı (yalnızca raporlanır): eşit fitil varyant üst sınırı, alt TF ölçek zinciri, R-PIV-6.

- [x] P37.0 SOL 15m c1 etiketini güncel kümeden ve P31 kümesinden çıkar (insan kararı: R-DIA-3 ile çelişiyor); eski raporların koşulu anlık görüntü ve sha256 ile sabit — kabul: eski yeniden üretim testleri aynı beklentiyle geçer.
- [x] P37.1 `/analyze` ve `/analysis-jobs`: isteğe bağlı `include_unverified` (varsayılan false); true ise yanıtta ayrı `unverified_counts` listesi (tek engeli R-FRC-3 olan adaylar, takılan bacaklar ve nedenleri). API şema sürümü 1.13 → 1.14, `analysis_api.md`, `web/src/types.ts` — kabul: test; P36'daki 49 istekte ana sonuç birebir aynı.
- [x] P37.2 Ölçüm (sahte pozitif, bulma, gürültü, süre) ve kapı taslağı `docs/gates/P37.md`; betik `exp/p37-measure` dalında — kabul: taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P37.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 38 — Eşit fitil varyant sınırı ve unverified listesinin daraltılması (P12'den önce)
Amaç: eşit fitil (R-PIV-2) varyantlarının sayısı bir sayım ölçeğinde sınırlansın, istek her veride bitsin; P37'nin unverified listesi okunur boya insin ve yasak adlı adaylar uyarıyla gösterilsin.
Ölçüm (yapıldı, 2026-12-21): `docs/gates/P38_olcum.md` (dal `feat/p38-variants`, betikler `exp/p37-filters`, `exp/p38-variants`).
Kararlar (insan, 2026-12-21): 1) Unverified listesi: aynı ilk ve son pivotta, aynı yapıda yalnızca en yüksek puanlı aday (F5), ardından ilk 10; `total_unverified_counts` F5 sonrası toplam. 2) Yasak adlı adaylar uyarıyla kalır: her adayda `verified_same_endpoints` (filtre değil). 3) V6: sayım ölçeğinde varyant çarpımı ≤ 1024 ise hepsi; aşarsa her grubun ilk mumu ve `variants_truncated: true`; çarpım erken durdurmayla, tek sabit `VARIANT_LIMIT = 1024`. 4) Unverified arama bütçesi 2M adımda kalır.
Kısıtlar (insan): dal `feat/p38-limits` (`feat/p38-variants` ucundan), push/PR yok; GATE P38'de dur. Kural belgesinde tek seferlik izinle yalnızca R-PIV-2 cümlesi, koruma prosedürüyle; R-DEC-2a TODO(user) kalır. Dosya değişikliği yalnızca Edit/Write ile. Görev içinde yalnızca ilgili testler; `verify --full` kapıda bir kez. Aynı test 3 kez kalırsa dur.

- [x] P38.1 Kural belgesi: R-PIV-2'nin sonuna insanın cümlesi (koruma kaldır → ekle → geri koy, sha256'lar, deneme Edit'i reddedilir); metin testi — kabul: metin testi.
- [x] P38.2 V6: varyant çarpımı erken durdurmayla, `VARIANT_LIMIT = 1024`, eşik üstünde grubun ilk mumu, `variants_truncated` — kabul: eşik altı/üstü, taşma yok, bayrak, deterministik sonuç testleri.
- [x] P38.3 Unverified listesi: F5, ardından ilk 10; `total_unverified_counts` F5 sonrası; `verified_same_endpoints` — kabul: test.
- [x] P38.4 API şema sürümü 1.14 → 1.15 (`variants_truncated`, `verified_same_endpoints`), `analysis_api.md`, `web/src/types.ts`, `test_web_types`; kabul ölçümleri ve kapı taslağı `docs/gates/P38.md` — kabul: test + taslak + `--full` yeşil.
Kabul testi (insan): `docs/gates/P38.md`'yi oku; `scripts/verify.py` ve `scripts/verify.py --full` yeşil.

## Faz 39 — Sıralayıcı (ML) fizibilitesi (P12'den önce; Faz 8 öne çekildi: fizibilite)
Soru (insan, 2026-12-21): Motorun fiyat kurallarına uyan adayları arasından, kullanıcının çizdiği sayımı öne çıkaran bir sıralayıcı mevcut etiketlerle öğrenilebilir mi? Kaç etiket gerekir?
Kısıtlar (insan): yalnızca ölçüm, ürün kodu değişmez. Dal `feat/p39-ranker` (main'den), betikler `exp/p39-ranker` dalında. Push/PR yok. Kural belgesine dokunulmaz. Dosya değişikliği yalnızca Edit/Write ile. `verify --full` yok; yalnızca betiğin testleri. Ağ yalnızca önbellekte olmayan Binance mumları için; model ve veri dışarı gönderilmez.

- [x] P39.1 Ölçüm betiği `scripts/experiments/p39_ranker.py` (`exp/p39-ranker`): aday havuzu (ana liste + yalnızca R-FRC-3 engelli adaylar, grup başına en çok 200), açıklanabilir özellikler, motor sırası / lojistik / ikili karşılaştırma, birini ve sembolü dışarıda bırak, öğrenme eğrisi, 13 fikstürde sahte pozitif — kabul: betiğin testleri.
- [x] P39.2 Rapor `docs/gates/P39_fizibilite.md` — kabul: her tablo tek komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P39_fizibilite.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 40 — İki kural fikrinin ölçümü: ters pivot sınırı (PIV) ve düz bacak itkiseldir (MONO) (P12'den önce)
Soru (insan, 2026-12-21): ETH 1m c1 bulunamıyor. 1) Tepe/dip karşılaştırma penceresi en yakın ters pivotun ötesine geçmesin (PIV). 2) Hiçbir doğrulama ölçeğinde iç pivotu olmayan bacak 5 gereken yerde itkisel sayılsın (M1; M2: ayrıca monoton). Denemeler: V0, PIV, M1, M2, PIV+M1, PIV+M2.
Kısıtlar (insan): yalnızca ölçüm; kural belgesi ve ürün kodu değişmez, fikirler yalnızca betikte bayrakla. Dal `feat/p40-rule-ideas` (main'den, PR #22 sonrası), betikler `exp/p40-rule-ideas` dalında. Push/PR yok. `verify --full` yok; yalnızca betiğin testleri. Dosya değişikliği yalnızca Edit/Write ile. Paralel iş en çok 4.

- [x] P40.1 Ölçüm betiği `scripts/experiments/p40_rule_ideas.py` (`exp/p40-rule-ideas`): ETH 1m c1, P40 etiketleri (alt mumlu/mumsuz, aralık yolu), 13 fikstür ve gerçek veride yasak yapı, P36'nın 49 isteğinde değişim, XRP 5m gürültü, süre — kabul: betiğin testleri.
- [x] P40.2 Rapor `docs/gates/P40_olcum.md` ve önerilen kural metinleri (TODO(user)) — kabul: her tablo tek komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P40_olcum.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 41 — P40 fikirlerinin dar varyantlarının ölçümü (P12'den önce)
Soru (insan, 2026-12-21, P40 kararları): MONO M1/M2 olduğu gibi reddedildi; ETH 1m c1 çizimi aynen kalır. PIV ve MONO'nun dar hâlleri ölçülür. Denemeler: V0, PIV, PIV-K (ters pivot mumunun mum içi sırası kanıtlıysa kes: OHLC ya da alt mumlar), PIV-S (yalnız sol yan), MONO-O (yalnız alt mumsuz istekte, ≥4 mumluk NO_INNER_PIVOT bacağı 5 gereken yerde "olası itki", sayım işaretle ana listeye girer), PIV-K+MONO-O.
Kısıtlar (insan): yalnızca ölçüm; kural belgesi ve ürün kodu değişmez. Dal `feat/p41-rule-variants` (`feat/p40-rule-ideas` ucundan), betik `exp/p41-rule-variants` dalında (P40 betiği genişletilir). Push/PR yok. `verify --full` yok; yalnızca betiğin testleri. Dosya değişikliği yalnızca Edit/Write ile. Paralel iş en çok 4.

- [x] P41.1 Betik `scripts/experiments/p40_rule_ideas.py` (`exp/p41-rule-variants`): P40'ın a–f ölçümleri aynı veride; h) ETH 5m c1 diyagonalinin PIV'de neden düştüğü; i) MONO-O işaretlerinin 1m ile denetimi; j) tek başına süre — kabul: betiğin testleri.
- [x] P41.2 Rapor `docs/gates/P41_olcum.md` ve önerilen kural metinleri (TODO(user)) — kabul: her tablo tek komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P41_olcum.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 42 — PIV-K neden yavaş: teşhis ve hızlandırma denemesi (P12'den önce)
Soru (insan, 2026-12-22, P41 kararları): PIV-K kabul edilmedi, önce yavaşlığı çözülecek. PIV-S reddedildi. ETH 5m c1 çizimi aynen kalır. MONO-O kararı bekliyor; bu fazda dokunulmaz.
Kısıtlar (insan): kural belgesi ve ürün kodu değişmez. Dal `feat/p42-pivk-speed` (`feat/p41-rule-variants` ucundan), kod yalnızca `exp/p42-pivk-speed` dalında (`exp/p41-rule-variants` ucundan). En çok 3 hızlandırma denemesi; sonucu değiştirebilecek yöntem uygulanmaz, öneri olarak yazılır. Tek koşu en çok 20 dk. Süre ölçümleri tek başına koşar. Push/PR yok. `verify --full` yok; yalnızca betiğin testleri. Dosya değişikliği yalnızca Edit/Write ile.

- [x] P42.1 Betikler `scripts/experiments/p42_pivk_speed.py` ve `p42_fast.py` (`exp/p42-pivk-speed`): V0, PIV, PIV-K yan yana teşhis; sonucu değiştirmeyen hızlandırma — kabul: P36'nın 49 isteği ve P40 etiketlerinde sayım, puan ve sıra P41'deki PIV-K ile birebir aynı; hedef 1000 mum + 1m alt mum en çok 60 sn.
- [x] P42.2 Rapor `docs/gates/P42_olcum.md`: neden, denemeler, süreler ve P41'deki "90 → 70" gürültü iddiasının düzeltmesi — kabul: her sayı yazılı komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P42_olcum.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 43 — P42 hızlandırması ürün kodunda (P12'den önce)
Karar (insan, 2026-12-22): P42'nin iki hızlandırması motora taşınır: 1m doğrulama hazırlığının saklanması ve eşit fitil dizilerinin tek aramada yürütülmesi. PIV, PIV-K ve MONO ürüne girmez.
Kısıtlar (insan): sonuç, kural belgesi ve şema (1.15) değişmez; `VARIANT_LIMIT = 1024` ve unverified 2M adım bütçesi aynen kalır. Üründe tek yol; eski yol yalnızca testlerde. Eşitlikte fark çıkarsa dur ve raporla. Dal `feat/p43-speed` (`feat/p42-pivk-speed` ucundan). Push/PR yok. `verify --full` kapıda bir kez. Paralel iş en çok 4; süre ölçümleri tek başına koşar.

- [x] P43.1 Uygulama: `parser/variant_search.py` bütün eşit fitil varyantlarını tek aramada çözer (`variant_cache.py` kalkar); `LowerTimeframeVerifier` bacak başına hazırlığı saklar — kabul: her varyantı ayrı çözen başvuru yoluyla (`tests/variant_reference.py`) her alan aynı.
- [x] P43.2 Eşitlik: `scripts/engine_compare.py` ile önce/sonra: P36'nın 49 isteği, P40 etiketleri, 1024'ü aşan ve sınır altı seçimler, `/analyze`, `/sessions`, `/analysis-jobs`, 13 fikstür; `include_unverified` kapalı ve açık — kabul: cevabın tamamı birebir aynı.
- [x] P43.3 Kaynak ve kapı: tek başına süre ve en yüksek bellek (XRP 5m 500/1000/2000, alt mumlu ve alt mumsuz), `docs/gates/P43.md` — kabul: tablolar yazılı komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P43.md`'deki komutları çalıştır; süreyi ve bellek tablosunu oku.

## Faz 45 — "İyi sayım" bulgularının ölçümü (P12'den önce)
Soru (insan, 2026-12-22, `docs/gates/iyi_sayim_incelemesi.md` sonrası): dalga, içindeki en dip/en tepe noktada başlayıp bitmeli mi (UC-H, UC-5, UC-S); geçici bitişli sayımlar arkaya mı alınmalı; aralık analizine N = 4 ve 9 eklenmeli mi? Faz 44 yoktur.
Kısıtlar (insan): kural belgesi ve ürün kodu değişmez. Dal `feat/p45-count-quality` (main'den), betik yalnızca `exp/p45-count-quality` dalında. Tek koşu en çok 10 dk; paralel iş en çok 4; süre ölçümleri tek başına koşar. Push/PR yok. `verify --full` yok. Dosya değişikliği yalnızca Edit/Write ile.

- [x] P45.1 Betik `scripts/experiments/p45_quality.py` (`exp/p45-count-quality`): A) dalga ucu, B) geçici bitiş ve dayanıklılık (30 canlı pencere), C) aralık analizinde ek N'ler, D) birleşim — kabul: betiğin testleri; kural kapalıyken sayımlar motorunkiyle aynı.
- [x] P45.2 Rapor `docs/gates/P45_olcum.md` ve önerilen kural metinleri (TODO(user)) — kabul: her tablo yazılı komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P45_olcum.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 46 — Geometrik uyum ve bitiş ölçüsü: iki fikrin ölçümü (P12'den önce)
Karar (insan, 2026-12-22, P45 sonrası; uygulama ayrı fazda): UC-5 zorunlu; aralık analizine N = 9 eklenir; geçici bitişlilerin sırası bu fazın B ölçümünü bekler. Bu fazda taban = UC-5 + (+9).
Soru (insan): doğru sayımın düzeltmeleri üst zaman dilimlerinde birlikte mi görünüp kayboluyor (G); bitişten sonra geçen süre sayımın bittiğini gösteriyor mu (GEÇİCİ, GÜÇLENİYOR, GÜÇLÜ, AŞILDI)?
Kısıtlar (insan): kural belgesi, ürün kodu ve etiketler değişmez. Dal `feat/p46-harmony` (`feat/p45-count-quality` ucundan), betik yalnızca `exp/p46-harmony` dalında. Yeni veri indirilmez (P45'in 30 penceresi); G3 (motoru üst dilimde koşmak) atlanır; rastgele pivot kontrolü zorunlu. Tek koşu en çok 10 dk. Push/PR yok. `verify --full` yok. Dosya değişikliği yalnızca Edit/Write ile.

- [x] P46.1 Betik `scripts/experiments/p46_harmony.py` (`exp/p46-harmony`): A) geometrik uyum, B) bitiş ölçüsü ve kontrolü, C) tabanla birlikte etki — kabul: betiğin testleri; tanım insanın iki örneğini ayırır.
- [x] P46.2 Rapor `docs/gates/P46_olcum.md` ve önerilen kural metinleri (TODO(user)) — kabul: her tablo yazılı komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P46_olcum.md`'yi oku; "İnsanın vereceği kararlar" listesinden seç.

## Faz 47 — Onaylanan değişiklikler motorda: R-UC-5, N = 9, uyum bilgisi (P12'den önce)
Karar (insan, 2026-12-22, P45 ve P46 sonrası): UC-5 zorunlu kural olur (4. dalga flat istisnasıyla); aralık analizi N = 9 ile de yapılır; geometrik uyum oranı yalnızca bilgi olarak verilir. Zaman ölçüsü, PIV-K ve joker bu faza girmez.
Kısıtlar (insan): kural belgesine yalnızca insanın verdiği metinler eklenir (tek seferlik izin). Uç kuralına uymayan yeni çizim kaydı reddedilir; kayıtlı eski etiketler değişmez. Dal `feat/p47-apply` (`feat/p46-harmony` ucundan). Push/PR yok. Tam suite ve `verify --full` kapıda bir kez. Dosya değişikliği yalnızca Edit/Write ile.

- [x] P47.1 Etiket arşivi ve kural belgesi: ETH 5m etiket dosyası (4 sayım) `data/labels_archive/eth/` altına; R-UC-5, R-PIV-5 eki, G-HRM-1 — kabul: sha256'lar aynı; koruma geri konur, deneme düzenlemesi reddedilir.
- [x] P47.2 Motor: R-UC-5 zorunlu, aralık analizinde N = 9 (aynı sayım bir kez), `harmony_ratio`, şema 1.16 — kabul: istenen sentetik testler; SOL 1h flat 1. sayım; uyum alanı sırayı değiştirmez.
- [x] P47.3 Etiket kaydı: R-UC-5 ihlali `error` — kabul: mesaj sayımı, noktayı, gerçek ucun mumunu ve fiyatını yazar; flat durumları ve eşit fitil kaydedilir.
- [x] P47.4 Kısa ölçüm ve kapı: `docs/gates/P47.md` — kabul: tablolar yazılı komutla yeniden üretilir.
Kabul testi (insan): `docs/gates/P47.md`'yi oku; "Sana kalan kararlar" listesinden seç.

## Faz 48 — Yedek sayım: kurallara uyan sayım yoksa elenen en iyisi (P12'den önce)
Karar (insan, 2026-12-22): kurallara uyan hiç sayım yoksa, yalnızca R-UC-5 yüzünden elenen sayımların en iyisi (R-DEC-6 sırası) ayrı bir alanda, uyarısıyla verilir. Geçerli sayılmaz, ana listeye ve oturumda takip edilen sayıma karışmaz.
Kısıtlar (insan): kural belgesine yalnızca insanın verdiği metin eklenir (tek seferlik izin). Uyan sayım varken çıktı aynı kalır, ek arama yapılmaz. Dal `feat/p48-fallback-count` (`main` ucundan). Push/PR yok. `verify --full` kapıda bir kez. Dosya değişikliği yalnızca Edit/Write ile.

- [x] P48.1 Kural belgesi: R-DEC-8 — kabul: sha256'lar aynı; koruma geri konur, deneme düzenlemesi reddedilir.
- [x] P48.2 Motor: `fallback_count`, bütün R-UC-5 ihlalleriyle, canlı ve aralık analizinde; şema 1.17 — kabul: istenen beş test başlığı.
- [x] P48.3 Kısa ölçüm ve kapı: `docs/gates/P48.md` — kabul: tablo yazılı komutla yeniden üretilir; dolu 20 pencerenin çıktısı aynı.
Kabul testi (insan): `docs/gates/P48.md`'yi oku; "Sana kalan kararlar" listesinden seç.

## Faz 12 — Profesyonel arayüz

Tasarım şartnamesi: docs/design/frontend_brief.md (tek kaynak). Bu faza başlamadan önce dosyayı tamamen oku.

- [x] P12.1 Tasarım sistemi (renk/tipografi/boşluk token'ları) ve uygulama kabuğu (üst bar, ana grafik, sağ panel, durum çubuğu) — kabul: 1440x900 ekran görüntüsü şartnameyle uyumlu, konsol hatası yok.
- [x] P12.2 Grafik üstü etiket stili: derece rozetleri, derece başına çizgi kalınlığı/renk, derece aç-kapa — kabul: şartnamedeki etiket kuralları uygulanmış.
- [x] P12.3 Sağ panel: sayım listesi (kapsam, puan), seçili sayımın ağaç görünümü, kural uyum listesi (kural kimlikleriyle), geçersizleşme seviyesi — kabul: panel gerçek veriyle dolu.
- [x] P12.4 Etiketleme akışı: tek satırlık eylem çubuğu (Onayla/Reddet/Düzelt), neden çipleri, klavye kısayolları — kabul: kısayollar karar kaydeder.
- [x] P12.5 Boş/yükleniyor/hata/teşhis durumları; rehber metni "?" arkasına — kabul: her durum için ekran görüntüsü. (P16.5: `state-*.png` taban çizgileri, win32 + linux)
- [x] P12.6 Responsive, erişilebilirlik ve görsel regresyon (Playwright ekran görüntüleri) — kabul: CI'da ekran görüntüsü testi geçer. (P16.5: CI `e2e` işi Playwright imajında; push yapılmadığı için GitHub'da çalıştırılmadı, aynı imajla yerelde geçti) Kabul testi (insan): uygulamayı aç ve şartnamedeki "kabul kontrol listesi"ni tek tek işaretle.
- [x] P12.7 Arayüze 'Oto N' seçeneği (R-PIV-5) (P16.5)

Faz sırası dosyada şöyle kalmalı: 0..7, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 45, 46, 47, 48, 12, 9, 8.
## Faz 9 — Yayın
- [ ] P9.1 Tüm altın testler CI'da regresyon olarak çalışır — kabul: CI yeşil.
- [ ] P9.2 Dockerfile — kabul: container ayağa kalkar.
- [ ] P9.3 Dokümantasyon (kurulum, kullanım, kural belgesi) — kabul: README adımları sıfırdan çalışır.
Kabul testi (insan): sıfır ortamda README'yi izle.
    

## Faz 8 — ML sıralayıcı (yalnızca yeterli etiket varsa; ertelendi, dosyada sonda)
- [ ] P8.1 Özellik çıkarımı (oranlar, uzunluklar, hangi kural ne kadar zorlandı) — kabul: sabit şema.
- [ ] P8.2 Zamana göre eğitim/test ayrımı (sızıntı yok) — kabul: test ayrıştırma sınır testi.
- [ ] P8.3 Kural tabanlı sıralama ile model karşılaştırması — kabul: rapor üretilir; model geçmezse kural tabanlı kalır.
- [ ] P8.4 Model kaydı ve sürümleme — kabul: yükle/tahmin et döngüsü.
Kabul testi (insan): karşılaştırma raporunu incele.
