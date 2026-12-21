# P38 ölçüm raporu: unverified filtreleri ve eşit fitil varyant sınırı

Tarih: 2026-12-21. Dal: `feat/p38-variants` (`feat/p37-unverified` ucundan). **Ürün kodu değişmedi.** Filtreler ve seçenekler yalnızca betiklerde. P36 ve P37 onay bekliyor.

| Dal | Commit | İçerik |
| --- | --- | --- |
| `exp/p37-filters` | `5c3bc08` | `scripts/experiments/p37_filters.py` (A) |
| `exp/p38-variants` | `32743d5` | `scripts/experiments/p38_variants.py` (B) |

## Özet
- **A (filtreler):** En iyi sonucu **F5** (aynı uç ve aynı yapıda yalnızca en yüksek puanlı aday kalır) veriyor.
  - F5'ten sonra ilk 10 alınınca liste 10 adaya iniyor.
  - Bu sırada ilk 10'daki çizili sayımların hepsi korunuyor; ancak alt mumlu güncel kümede 2 bulgu ve P31'deki 61. sıradakiler düşüyor.
  - Fikstürlerde aynı uçta yasak adlı aday 139'dan 10'a iniyor; aynı pivotta yasak yapı 0.
- **B (varyantlar):** SOL 5s'te varyant sayısı 10⁸–10²⁵, yani sınırsız.
  - **V6** (en çok 1024 varyantta hepsi; fazlasında grubun ilk mumu ve bayrak) 49 istekte yanıtı birebir aynı bırakıyor.
  - V6 ile bitmeyen üç SOL 5s seçimi 1–12 sn'de bitiyor.
  - Bedeli: 1024'ü aşan isteklerde sonuç, temsilci seçimine bağlı ve çok değişken (aynı seçimde 108 ile 1969 sayım arasında).

## A) Unverified listesi filtreleri (P37)

**Kurulum**
- Arama bütçesi betikte 10 katına çıkarıldı: 2 milyon adım yerine 20 milyon. Kesilen istek kalmadı.
- P37'de kesik çıkan XRP 898+415 seçimi şimdi kesilmeden 39 830 aday veriyor (P37'de 8477'de kesilmişti).
- Etiket ve fikstür sonuçları P37'yle aynı; yani P37'de kesilme yanlılığı yoktu.

**Kümeler**
- **Gürültü:** P37'deki 5 XRP 5m seçimi.
- **Çizili sayımlar:** Güncel küme P37 anlık görüntüsü; P31 kümesi P31_tam. SOL 15m c1 ikisinden de çıkarıldı.
- **Sıra eşleşmesi:** Sıra, filtrelenmiş listede ±2 mum (BAR_TOLERANCE) ile ölçüldü. Hücreler "bulunan / analiz edilen [sıralar]" biçiminde.

| Filtre | Liste boyu medyan / en çok | Güncel, alt mumsuz | Güncel, alt mumlu | P31, alt mumsuz | P31, alt mumlu | Fikstür: aynı uçta yasak | Aynı pivotta yasak | Filtre süresi (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Yok (P37) | 6350 / 39830 | 7/15 [1,1,5,5,9,60,61] | 5/14 [1,4,4,5,61] | 2/6 [5,61] | 2/6 [4,61] | 139 | 0 | – |
| F1: bacak = 1 | 131 / 421 | 0/15 | 0/14 | 0/6 | 0/6 | 2 | 0 | 2 |
| F2: bacak ≤ 2 | 962 / 3612 | 2/15 [4,10] | 1/14 [4] | 0/6 | 0/6 | 8 | 0 | 1 |
| F3: yalnız iç sayım nedeni | 2320 / 21339 | 0/15 | 2/14 [1,3] | 0/6 | 0/6 | 0 | 0 | 12 |
| F4: aynı uçta doğrulanmış sayım yok | 4469 / 37122 | 6/15 [1,1,5,5,9,60] | 2/14 [1,5] | 1/6 [5] | 0/6 | 88 | 0 | 3 |
| **F5: uç + yapı başına en iyi** | 186 / 269 | 5/15 [1,1,3,3,7] | 3/14 [1,3,3] | 1/6 [3] | 1/6 [3] | 10 | 0 | 5 |
| F6: ilk 10 | 10 / 10 | 5/15 [1,1,5,5,9] | 4/14 [1,4,4,5] | 1/6 [5] | 1/6 [4] | 34 | 0 | 0 |
| F6: ilk 20 | 20 / 20 | aynı | aynı | aynı | aynı | 63 | 0 | 0 |
| F6: ilk 50 | 50 / 50 | aynı | aynı | aynı | aynı | 99 | 0 | 0 |
| F1+F5 | 59 / 108 | 0/15 | 0/14 | 0/6 | 0/6 | 1 | 0 | 2 |
| F1+F4+F5 | 38 / 76 | 0/15 | 0/14 | 0/6 | 0/6 | 1 | 0 | 1 |
| F3+F5 | 118 / 212 | 0/15 | 2/14 [1,2] | 0/6 | 0/6 | 0 | 0 | 15 |
| F2+F4+F5 | 98 / 181 | 1/15 [4] | 0/14 | 0/6 | 0/6 | 2 | 0 | 3 |
| **F5 + ilk 10** (ek) | 10 / 10 | 5/15 [1,1,3,3,7] | 3/14 [1,3,3] | 1/6 [3] | 1/6 [3] | 10 | 0 | 5 |
| F4+F5 (ek) | 125 / 207 | 5/15 [1,1,3,3,7] | 1/14 [1] | 1/6 [3] | 0/6 | 5 | 0 | 13 |

**Okuma notları**
- **F1 ve F2 bulguları yok ediyor.** Çizili sayımların takılan bacağı çoğunlukla 3–5 tane.
  - Gürültüde takılan bacak sayısının dağılımı: 1 bacak 868, 2 bacak 5968, 3 bacak 15 727, 4 bacak 20 368, 5 bacak 16 456.
- **F3 alt mum yokken hiçbir şey bırakmıyor.** Alt mumsuz istekte kısa bacaklarda neden çoğunlukla "ölçekte iç pivot yok".
  - Gürültüdeki bacak nedenleri: iç sayım doğrulanmadı 182 495, iç pivot yok 33 981, bacak çok kısa 6261, dış mum 1000.
- **F5 bulguları öne alıyor:** 5. sıradakiler 3. sıraya çıkıyor.
  - Ama alt mumlu güncel kümede 2 çizili sayımı düşürüyor. Bunların aynı uçta ve aynı yapıda daha yüksek puanlı bir kardeşi var; çizilen pivotlar o kardeşte ±2 mumun dışında kalıyor.
- **Süre:** Filtrenin kendisi en çok 18 ms. Asıl bedel bütçe:
  - 10 kat bütçeyle en ağır gürültü seçimi 24,9 sn sürdü (P37'de 1 kat bütçeyle 8,0 sn).
  - Etiket isteklerinde en çok 6,4 sn.
  - Ölçümler 4 paralel koşuldu; süreler kaba.

**Öneri (uygulanmadı)**
- **F5 + ilk 10.**
  - Liste her istekte 10 aday.
  - İlk 10'daki çizili sayımların hepsi korunuyor ve sıraları iyileşiyor.
  - Yasak adlı aday 139 → 10.
- **F4'ü filtre değil uyarı olarak öner:** "Aynı uçta doğrulanmış sayım var".
  - Filtre olarak alt mumlu bulguları düşürüyor (güncel 3 → 1, P31 1 → 0).
- F5 tek başına uygulanacaksa liste en çok 269 aday; bu da kabul edilebilir bir üst sınır.

**Yasak adlı adaylar için öneri**

Fikstürlerde aynı uçta 139 yasak adlı aday var; aynı pivotlarda 0.
- 139'un 51'inin aynı uçlarında ana listede doğrulanmış bir sayım var.
- Takılan bacakların nedeni 337 kez "iç pivot yok", 224 kez "iç sayım doğrulanmadı". Fikstür bacakları düz çizgi olduğu için iç yapı zaten gösterilemiyor.

| Seçenek | Fikstürde kalan | Çizili sayım bedeli |
| --- | --- | --- |
| Kalsın (bugünkü P37) | 139 | yok |
| **Uyarıyla kalsın** (F5 + ilk 10, F4 koşuluna uyarı) | 10; 5'i uyarılı | ilk 10'un bulguları korunuyor |
| Çıkarılsın (F4 filtresi, F5 ile) | 5 | alt mumlu güncel küme 3 → 1, P31 alt mumlu 1 → 0 |
| Çıkarılsın (F3) | 0 | alt mumsuz bütün bulgular gidiyor (7 → 0) |

Öneri: **uyarıyla kalsın.** Yasak adı ürün koşulunda bilmenin yolu yok; fikstürdeki "yasak" testin tanımından geliyor. Bu yüzden ürünün verebileceği uyarı, F4 koşulu ("aynı uçta doğrulanmış sayım var").

## B) Eşit fitil varyantları (R-PIV-2)

### 1. Dağılım

Bir istekte varyant sayısı, sayım ölçeklerindeki eşit fitil gruplarının boylarının çarpımı. Tabloda her isteğin en büyük sayım ölçeği alındı.
- "Oto" satırı aralık kuralının kendi N'i. N=2–5 satırları aynı isteğin zorlanmış N ile ölçümü.
- Etiket aralıkları güncel ve P31 kümelerinden. Ayrıca P37'nin gürültü seçimleri ve kaynak başına 100 rastgele 200–500 mumluk seçim (tohum 39) ölçüldü.

| Küme | TF | Oto N: istek / medyan / en çok | N=2 en çok | >10³ / >10⁴ / >10⁶ (oto) |
| --- | --- | --- | --- | --- |
| Etiket | 1h, 15m | 10 / 1 / 1 | 1 | 0 / 0 / 0 |
| Etiket | 5m | 16 / 1 / 2 | 2 | 0 / 0 / 0 |
| Etiket | 1m | 19 / 4 / 16 | 192 | 0 / 0 / 0 |
| Gürültü P37 | XRP 5m | 5 / 4 / 4 | 96 | 0 / 0 / 0 |
| Gürültü P37 | SOL 5s | 3 / 1,0e10 / 9,5e14 | 1,1e21 | 3 / 3 / 3 |
| Rastgele 200–500 | XRP 5m | 100 / 4 / 128 | 6144 (8'i >10³) | 0 / 0 / 0 |
| Rastgele 200–500 | SOL 5s | 100 / 1,2e8 / 2,2e18 | 9,3e24 | 99 / 96 / 82 |
| Uzun seçim | XRP 5m (500/1000/2000) | 6 / 24 / 1,2e4 | 1,5e8 | 2 / 2 / 0 |
| Uzun seçim | SOL 5s (500–2000) | 8 / 2,5e31 / 1,1e50 | 1,0e79 | 8 / 8 / 8 |

Oto N ile toplam 267 istek var:
- 112'si 10³'ü aşıyor;
- 109'u 10⁴'ü aşıyor;
- 93'ü 10⁶'yı aşıyor.

Bunların hepsi SOL 5s ya da XRP 5m 2000 mum.

**Varyantı en çok patlatan örüntü:** SOL 5s, 2000 mum, N=2. Fiyat adımı 0,01 ve 2016 mumda yalnızca 150 farklı fiyat var.
- Temel ölçekteki 801 pivotun 210'u eşit fitil grubunda: 137 ikili, 51 üçlü, 20 dörtlü, 2 beşli. Çarpım 10⁷⁹.
- Somut örnek: 62,46'da beş eşit tepe, mum 353, 354, 361, 362 ve 363 (17:03:25–17:04:15). Aralarında bu tepelerden düşük bir dip var, ama R-PIV-3'e göre ayrı bir dip pivotu oluşmuyor.
- Patlamayı tek bir büyük grup yapmıyor; çok sayıda küçük grubun çarpımı yapıyor. İlk gruplar: 63,00'da tepe (mum 0, 1), 62,92'de dip (2, 3), 62,94'te tepe (33, 34), 62,97'de tepe (37, 38).

### 2–3. Seçenekler

**Seçenekler**
- **V1-K:** Çarpımın ilk K varyantı.
- **V2:** Grup başına tek temsilci; ilk ya da son mum.
- **V3:** Grubun yalnızca iki ucu.
- **V4-B:** Varyantlar sırayla çözülür; B yeni aralık hesabı harcanınca durur ve bayrak konur. Adım ölçülür, saat değil; sonuç deterministik.
- **V5 (ek):** V3, en çok 256 varyant.
- **V6 (ek):** Varyant sayısı en çok 1024 ise hepsi, değilse V2-ilk ve bayrak.

**Ölçüm koşulları**
- Süreler 2 paralel ve istek başına 120 sn sınırıyla ölçüldü.
- "Bitmedi (>10⁷)": bu kadar varyantı demete açmak belleği tüketir, o yüzden istek koşulmadı. P37'de aynı seçimler 150 sn'de bitmemişti.
- Aynı iş tekrarlarda %40–70 farklı sürebiliyor; süreler kaba. Örnek: XRP 1000'de V0 24 sn, V6 43 sn sürdü, ikisi aynı işi yapıyor.

| Seçenek | 49'da sayım, puan, sıra aynı | 49'da tam yanıt aynı | 49'da kesilen istek | Ana listede çizili | Fikstürde yasak | SOL 5s 1101+424 | SOL 5s 1527+393 | SOL 5s 315+427 | XRP 1000 | XRP 1000 + alt |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 (bugün) | 49 | 49 | 0 | ETH 5m c1: #1 / alt mumlu #2 | 0 | bitmedi (>10⁷) | bitmedi (>10⁷) | bitmedi (>10⁷) | 24 sn | 50 sn |
| V1-64 | 49 | 49 | 0 | aynı | 0 | 25 sn, 815 sayım | 8 sn, 384 | 18 sn, 136 | 25 sn | 53 sn |
| V1-256 | 49 | 49 | 0 | aynı | 0 | 91 sn, 1969 | 32 sn, 1536 | 75 sn, 337 | 31 sn | 76 sn |
| V1-1024 | 49 | 49 | 0 | aynı | 0 | bitmedi | bitmedi | bitmedi | 48 sn | 83 sn |
| V2-ilk | **45** | 25 | 24 | aynı | 0 | 2,6 sn, 34 | 0,8 sn, 6 | 1,4 sn, 3 | 10 sn | 43 sn |
| V2-son | **45** | 25 | 24 | aynı | 0 | 2,3 sn, 28 | 0,7 sn, 5 | 1,1 sn, 1 | 9 sn | 37 sn |
| V3 | 49 | 33 | 16 | aynı | 0 | bitmedi (>10⁷) | bitmedi (>10⁷) | bitmedi | 26 sn | 62 sn |
| V4-200000 | 49 | 47 | 2 | aynı | 0 | 63 sn, 964 | 57 sn, 2972 | 35 sn, 372 | 14 sn | 35 sn |
| V4-1000000 | 49 | 49 | 0 | aynı | 0 | bitmedi | bitmedi | bitmedi | 34 sn | 75 sn |
| V5 | 49 | 33 | 16 | aynı | 0 | 100 sn, 1538 | 51 sn, 336 | 45 sn, 44 | 25 sn | 67 sn |
| **V6** | **49** | **49** | 0 | aynı | 0 | 3,8 sn, 108 | 1,2 sn, 6 | 12 sn, 352 | 43 sn | 64 sn |

**Okuma notları**
- **V2 sonucu değiştiriyor.** SOL 1m c1–c3'ün 4 isteğinde geçerli sayım sayısı 8'den 1'e iniyor. Çizili sayım yine bulunuyor.
- **"Tam yanıt" farkları:** V3, V4-200000 ve V5'te sayım, puan ve sıra aynı. Fark yanıttaki istatistiklerden geliyor: denenen gruplama sayısı ve kural başına ret sayısı.
- **49 isteğin hepsi 64 varyantın altında.** Bu yüzden V1, V4-1000000 ve V6 bu sette hiçbir şeyi değiştirmiyor. Etiketlerde en çok varyant N=2'de 192, oto N'de 16.
- **Ana listede çizili sayım:** Bugün yalnızca ETH 5m c1 bulunuyor (alt mumsuz #1, alt mumlu #2). Hiçbir seçenek bunu değiştirmiyor; sınırın bulma üzerindeki etkisi bu verilerle ölçülemiyor.
- **Sınırlı seçeneklerde sonuç kararsız.** Aynı SOL 5s seçiminde sayım sayısı seçeneğe göre 3 ile 2972 arasında değişiyor. Hangi eşit tepenin seçildiği, sayımın kendisini belirliyor.

### 4. Hangi kural etkilenebilir

Kural belgesine dokunulmadı.

| Seçenek | Etkilenen kural | Nasıl |
| --- | --- | --- |
| V1, V4 | R-PIV-2, R-DEC-1 | Bazı varyantlar hiç çözülmüyor. "Bütün geçerli sayımlar" (R-DEC-1) ancak bayrakla dürüst kalır. Hangi varyantların atlanacağını R-PIV-2'nin seçim ölçütü değil, çarpımın sırası belirliyor. |
| V2, V3, V5 | R-PIV-2 | Seçimi iç sayım ya da önceki yapı yerine mumun konumu yapıyor. R-PIV-2'ye göre seçim sayım katmanında, iç sayıma göre yapılır. |
| V6 | R-PIV-2, R-DEC-1 | 1024'e kadar R-PIV-2 aynen geçerli; üstünde V2-ilk'in etkisi ve bayrak. Doğrulama ölçeklerindeki `_sanitize_ties` zaten "ilk üye" seçiyor (R-FRC-4 ölçekleri); V6 bunu sayım ölçeğine, yalnızca eşiğin üstünde taşıyor. |
| Hepsi | R-DEC-3 | Etkilenmiyor: pivotlar değişmiyor, yalnızca hangi varyantların çözüleceği değişiyor. |
| Hepsi | R-PIV-3, R-PIV-6 | Etkilenmiyor. |

**Öneri (uygulanmadı): V6.**
- Eşik 1024'ün altında sonuç birebir aynı: 49/49 tam yanıt.
- Patlayan veride istek bitiyor ve sonuç deterministik.
- Yanıtta `variants_truncated` gibi bir bayrak ve kural metni gerekir.
- **TODO(user) önerisi, R-PIV-2'ye ek:** "Bir sayım ölçeğinde eşit fitil seçeneklerinin çarpımı 1024'ü aşarsa her grubun ilk mumu alınır ve sonuç 'varyantlar kesildi' diye işaretlenir."

**İkinci seçenek: V4-200000.** Daha çok varyant çözüyor, ama SOL 5s'te 35–63 sn sürüyor ve sonucu çarpımın sırasına bağlı.

## İnsanın vereceği kararlar

1. **Unverified listesinin daraltılması:**
   a) F5 + ilk 10 (öneri);
   b) yalnız F5 (en çok 269 aday);
   c) yalnız ilk N (10, 20 ya da 50);
   d) bugünkü gibi kalsın.
2. **Yasak adlı adaylar:**
   a) uyarıyla kalsın, uyarı F4 koşulu "aynı uçta doğrulanmış sayım var" (öneri);
   b) F4 ile çıkarılsın (alt mumlu bulgular gider);
   c) bugünkü gibi kalsın.
3. **Eşit fitil varyant sınırı:**
   a) V6, eşik 1024 (öneri);
   b) V6, başka eşik;
   c) V4, adım bütçesiyle;
   d) V1-K;
   e) sınır yok (SOL 5s gibi veride istek bitmez).
4. **Sınır gelecekse kural metni:** R-PIV-2'ye yukarıdaki TODO(user) eki ya da senin metnin.
5. **Bütçe:** Unverified arama bütçesi 2M'de kalsın mı, artırılsın mı?
   - 10 katında kesilme yok, ama en ağır gürültü seçimi 8 sn'den 25 sn'ye çıkıyor.
   - 1 katında ilk 10'un içeriği değişmedi: etiketlerde kesilen istek yoktu.

## P37'nin iki açık sorusu, bu verilerle

1. **"Aynı uçlarda farklı iç sınırlarla çıkan yasak adlı adaylar listede kalsın mı?"**
   - Aynı pivotta hiç yok (0/13); aynı uçta 139 tane var.
   - F5 + ilk 10 bunu 10'a, F4+F5 5'e indiriyor. F3 0'a indiriyor ama alt mumsuz bütün bulguları siliyor.
   - Önerim: F5 + ilk 10 ile kalsın, F4 koşulunda uyarı taşısın (karar 2a).
2. **"Liste için üst sınır istiyor musun?"**
   - Sınırsız liste medyan 6350, en çok 39 830 aday.
   - İlk 10 tek başına çizili sayımların ilk 10'daki hepsini koruyor; F5'le birlikte sıralar iyileşiyor (5 → 3).
   - Önerim: F5'ten sonra ilk 10 (karar 1a).

## Bilinen eksikler
- **Fikstürler sentetik:** Bacaklar düz çizgi, iç pivot yok. Yasak adlı aday sayısı gerçek veriyi temsil etmeyebilir.
- **Gürültü seti yalnızca 5 XRP 5m seçimi.** SOL 5s'te unverified listesi, varyant sorunu yüzünden ölçülemedi. A ve B birlikte ölçülmedi: varyant seçeneklerinin unverified listesine etkisi bilinmiyor. P37'de unverified araması zaten her ölçekte yalnızca son varyantın pivotlarına bakıyor.
- **Ana listede çizili sayım yalnızca 1 (ETH 5m c1).** Seçeneklerin bulmaya etkisi bu setle ayırt edilemiyor.
- **Süreler kaba:** 2–4 paralel koşuldu; aynı iş %40–70 farklı sürebiliyor.
- **V0 ve V3 koşulmadı:** 10⁷'yi aşan varyantla bellek koruması nedeniyle bu istekler koşulmadı; "bitmedi" diye yazıldı.
- **Dağılım kapsamı:** Etiket dosyalarının tamamı için otomatik N (R-PIV-5) dağılımı ölçülmedi; yalnızca aralık istekleri N=2–5 ile ölçüldü.
- **P37 betiğinde bulgu:** `exp/p37-measure` dalındaki `p37_measure.py`'nin `windows(38, …)` fonksiyonu, P37 kapısındaki üç ek XRP seçimini (155+252, 1449+387, 898+415) yeniden üretmiyor; başka seçimler çiziyor. Kapı tablosundaki sayılar doğru seçimlerle ölçülmüştü. A betiği bu seçimleri açıkça listeliyor.
- **Bu dalda bir test dosyası da değişti:** İnsan kararıyla `tests/test_next_task_roadmap.py`'deki faz sırasına P38 eklendi. Bu bir gevşetme değil, sıraya yeni faz eklendi.

## Komutlar (insan)
Önce iki ölçüm dalını ayrı çalışma ağaçlarına aç. `data/` git dışında olduğu için her ağaçta ana depodaki `data/`'ya bağlantı gerekir:
```
git worktree add ../wt_a exp/p37-filters
git worktree add ../wt_b exp/p38-variants
```

Ölçüm komutları `wt_a` ya da `wt_b` içinde, `P37_WORK=<req/ ve eq49.txt'yi içeren dizin>` ile koşulur. `req/` dizinini `exp/p37-measure` dalındaki `scripts/experiments/p37_requests.py` üretir.

| Ölçüm | Ağaç | Komut |
| --- | --- | --- |
| A | `wt_a` | `.venv312/Scripts/python.exe scripts/experiments/p37_filters.py collect` sonra `... report` |
| B dağılım | `wt_b` | `.venv312/Scripts/python.exe scripts/experiments/p38_variants.py dist` |
| B seçenekler | `wt_b` | `.venv312/Scripts/python.exe scripts/experiments/p38_variants.py run`, sonra `timing`, sonra `report` |

Ana depoda faz sırası testi: `.venv312/Scripts/python.exe -m pytest -q tests/test_next_task_roadmap.py`
