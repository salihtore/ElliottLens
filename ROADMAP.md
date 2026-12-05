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
- [ ] P10.4 Kısmi gösterim: tam sayım yoksa yalnızca kesin doğrulanmış alt yapılar etiketlenir, gerisi etiketsiz bırakılır — kabul: geçersiz veya doğrulanmamış hiçbir etiket çizilmez (test eder).
- [ ] P10.5 Web: sayım boş değilken etiketler grafikte render edilir, boşsa teşhis paneli görünür; uçtan uca test — kabul: kullanıcının XRP 5 dk verisinde dalga etiketleri görünür.
- [ ] P10.6 Altın regresyon: `tests/golden/` içindeki elle doğrulanmış XRP (C) 5 dk sayımı, `recent` modda çıktılar arasında bulunur — kabul: test geçer; bulunamazsa teşhis nedenini raporlar.
Kabul testi (insan): kendi XRP 5 dk verini yükle, grafikte etiketleri ve (yoksa) teşhis panelini gör.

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
