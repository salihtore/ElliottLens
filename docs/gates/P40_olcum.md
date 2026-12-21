# P40 ölçüm raporu: iki kural fikri (PIV ve MONO)

Tarih: 2026-12-22. Dal: `feat/p40-rule-ideas` (main'den, PR #22 merge edildikten sonra). **Kural belgesi ve ürün kodu değişmedi.** Fikirler yalnızca ölçüm betiğinde, bayrakla açılıyor.

| Dal | Commit | İçerik |
| --- | --- | --- |
| `exp/p40-rule-ideas` | `5245d9e` | `scripts/experiments/p40_rule_ideas.py`, testleri `test_p40_rule_ideas.py` (7 test, geçiyor) |

## Kısa sonuç
- **ETH 1m c1 hiçbir denemede ana listeye girmiyor.**
  - PIV ile "iç yapısı doğrulanamadı" listesinde **1. sıraya** çıkıyor, alt mumlu ve alt mumsuz. Bugün o listede hiç yok.
  - Kalan engel A ve B bacaklarının iç yapısı. B, zigzagın b'si; 3 gerektiği için MONO ona hiç uygulanmıyor.
- **PIV**
  - Etiketlerde 1 kazanç (XRP 1h üçgen ana listede 1. sıra) ve 1 kayıp (ETH 5m c1 diyagonal ana listeden düşüyor) var.
  - Fikstürlerde yasak yapı çıkmıyor (0).
  - 49 isteğin 24'ünde sonuç değişiyor.
- **MONO**
  - Alt mum varsa hiçbir şey değiştirmiyor: 1s ve 1m mumlarında bacakların içinde hep pivot var.
  - Alt mum yokken gerçek veride kabul ettiği bacakların bir kısmı 1m mumlarında **3'lü** çıkıyor:
    - M1: 31 bacağın 5'i;
    - M2: 7 bacağın 3'ü;
    - M2'nin kabul ettiği bacaklardan **hiçbiri** 1m'de 5'li doğrulanmıyor.

## Fikirler: kesin tanım ve somut örnek

Örneklerin hepsi ETH 1m, 19 Aralık (UTC), N = 2. Tablo `table ex` ile üretiliyor.

| Mum | Saat | High | Low | Bugünkü pivot | PIV ile pivot |
| --- | --- | --- | --- | --- | --- |
| 21 | 17:25 | 1553,41 | 1541,01 | | |
| 22 | 17:26 | **1544,40** | **1533,29** | | **dip** |
| 23 | 17:27 | 1541,13 | 1536,09 | | |
| 24 | 17:28 | **1542,34** | 1536,01 | | **tepe** |
| 25 | 17:29 | 1541,80 | 1538,53 | | |
| 26 | 17:30 | 1538,56 | **1531,21** | dip | dip |

### PIV: ters pivot sınırı

**Tanım (betikte uygulanan):** Bir mum R-PIV-1'e göre tepe değilse de şu koşulla tepe sayılır:
- Solunda ve sağında, en çok N mum içinde, en yakın R-PIV-1 dip pivotu aranır.
- Mumun high'ı, bu iki dip **arasındaki** mumların en yükseğiyse mum tepedir. İki dip mumunun kendisi karşılaştırmaya girmez.
- Bir yanda N mum içinde dip yoksa o yanda bugünkü gibi N mum karşılaştırılır.
- N mumun hepsi eşitse (düz plato) pivot yoktur; bu R-PIV-1'deki gibi.
- Dip için aynı kural tersinden uygulanır.
- Bugünkü her pivot pivot kalır; PIV yalnızca pivot ekler.

**Örnek:**
- Bugün 17:28 tepesi (1542,34), iki mum önceki 17:26 mumunun high'ıyla (1544,40) karşılaştırılıyor ve eleniyor.
- 17:26 mumu 1544,40'tan açılıp 1533,29'a inmiş. Yani o high, bir önceki düşüşün parçası.
- PIV'de 17:26 bir dip olduğu için karşılaştırma 17:27'den başlıyor. 17:27–17:29 arasında en yüksek high 1542,34 olduğundan 17:28 tepe oluyor.
- Bu tepe araya girince 17:26 dibi de korunuyor (aşağıda R-PIV-3).
- Sonuç: C dalgası 1m'de 5 parça görünüyor:
  - 17:17 1560,00 → 17:20 1553,90 → 17:22 1556,66 → 17:26 1533,29 → 17:28 1542,34 → 17:30 1531,21.
  - Bu, C'nin itki olarak doğrulanması demek. Kullanıcının c2 çizimiyle aynı.

**Diğer kurallarla ilişkisi:**
- **R-PIV-3 (sıra):** PIV'den sonra sıra kuralı aynen uygulanıyor.
  - Bugün 17:26 ve 17:30 iki ardışık dip olduğu için R-PIV-3 alçak olanı (17:30) tutuyor ve 17:26'yı siliyordu.
  - PIV'in eklediği 17:28 tepesi bu ikisini ayırdığı için 17:26 dibi silinmiyor.
  - Eklenen pivot bir koşuda uç değilse R-PIV-3 onu yine siler.
- **R-PIV-6 (dış mum):** PIV, karşılaştırmadan çıkardığı ters pivot mumunun öbür fitilini komşu dalgaya veriyor: soldakini önceki dalgaya, sağdakini sonraki dalgaya.
  - Bu, mum içi sıranın bilinmediği yerde yapılmış bir varsayım. 17:26'da açılış = high olduğu için doğru, ama her mumda kanıtlanamaz.
  - Yeni pivot zaten ters pivot olan bir muma düşerse o mum dış mum olur ve R-PIV-6 bugünkü gibi uygulanır.
  - Alt mumlu ETH isteğinde PIV, 1s mumlarında daha çok pivot ürettiği için A ve B bacaklarının nedeni "iç pivot yok"tan "dış mum (R-PIV-6)"ya dönüyor (tablo a).
- **R-PIV-2 ve V6:** Kırpılmış pencerede eşit fitiller ikisi birden pivot oluyor ve eşit fitil grubu olarak işaretleniyor.
  - Varyant sayısı artıyor: 49 istekten 2'sinde (XRP 5m 1000 mum, alt mumlu ve alt mumsuz) V6 sınırı (1024) aşılıyor ve `variants_truncated` dönüyor. V0'da bu sayı 0.
- **R-PIV-5:** Oto N pivot yoğunluğuna bakıyor; PIV yoğunluğu artırır. Aralık analizinde N mum sayısından geldiği için bu ölçümde etkisi yok.
- **İlke 2 (pivotu sayıma uydurma):** PIV yalnızca mumlara bakan, sayımdan bağımsız, deterministik bir kural. İlkeyle çelişmiyor.

### MONO: düz bacak itkiseldir

**Tanım:** Bacak şu koşulların hepsini sağlıyorsa 5 gereken yerde (1, 3, 5, A, C) itki kabul edilir:
- 5'li olarak doğrulanamadı.
- Hiçbir doğrulama ölçeğinde (sayım ölçekleri, N/2, N/4 ve varsa alt zaman diliminin ölçekleri) içinde pivot yok ve dış mum yok. Bu, R-DEC-2a'daki NO_INNER_PIVOT nedeni.
- En az 4 mum. LEG_TOO_SHORT olan bacak aynen doğrulanmamış kalıyor.
- **M2** ayrıca şunu istiyor: bacağın her mumunun high'ı ve low'u bir öncekinden düşük (iniş) ya da yüksek (çıkış).

3 gereken yerde (2, 4, B, üçgen bacakları, W/X/Y) kabul yok. Betik itki seçeneğini yalnızca 1/3/5/A/C yuvalarına veriyor; flat A gibi 3 gereken bir A'yı ise yapının kendi doğrulayıcısı reddediyor.

**Örnek (A bacağı):**
- 17:04'te 1566,17'den 17:11'de 1551,20'ye iniş: 14,97 puan, 8 mum.
- Mumların high'ı her dakika düşüyor (1566,17 → 1563,77 → 1562,99 → 1560,66 → 1560,60 → 1559,40 → 1557,81 → 1557,04), low'u da öyle (1563,79 → … → 1551,20).
- 1m'de içinde tek pivot yok, bu yüzden bugün "doğrulanamadı" sayılıyor. M1 ve M2 ikisi de bu bacağı itki kabul ediyor.
- Ama 1s mumları verildiğinde A'nın içinde 187 pivot var. Bacak artık "iç pivot yok" sayılmıyor ve MONO uygulanmıyor.

## Ölçümler

**Kurulum**
- **Etiketler:** P40 anlık görüntüsü (SOL yok). Her sayım için kendi ilk ve son pivotu aralık olarak seçildi, 20 pay mumuyla; alt mumlu ve alt mumsuz.
  - 20 mumdan kısa iki sayım (ETH 1m c2, ETH 3m c3) aralık analizinde reddediliyor. Analiz edilen: alt mumsuz 6, alt mumlu 5.
- **Eşleşme:** Yapı uyuyor ve her pivot ±2 mum içinde. Unverified sırası ürünün verdiği listede (F5 sonrası ilk 10).
- **Süre:** Ölçümler 4 paralel koştu (süre ölçümü 2 paralel); süreler kaba.

### a) ETH 1m c1

| Deneme | Alt mum | Ana liste (sıra / toplam) | Unverified ilk 10 | Takıldığı yer |
| --- | --- | --- | --- | --- |
| V0 (bugün) | yok / var | – / 0 | – | A ve B iç yapı (R-FRC-3), C 3'lü (R-ZZ-1) |
| PIV | yok | – / 0 | **1** | A, B: iç pivot yok |
| PIV | var | – / 0 | **1** | A, B: dış mum (R-PIV-6, 1s) |
| M1 | yok | – / 1 | – | B iç yapı (R-FRC-3), C 3'lü (R-ZZ-1) |
| M1 / M2 | var | – / 0 | – | bugünkü gibi (1s'de A'nın içinde pivot var) |
| M2 | yok | – / 0 | – | B iç yapı, C 3'lü |
| PIV+M1 / PIV+M2 | yok | – / 0 | **1** | yalnız B: iç pivot yok |
| PIV+M1 / PIV+M2 | var | – / 0 | **1** | A, B: dış mum (1s) |

- **M1 alt mumsuz:** Ana listedeki tek sayım `zigzag 0-7-18-26`. Bu, SOL çıkarma işindeki ETH 1m c1 açıklamasında önerilen "B'yi 17:22'ye taşı" sayımı.
  - A (17:04→17:11) ve C (17:22→17:30, 9 mum) 1m'de içlerinde pivot olmadığı için MONO ile itki oluyor.
  - C monoton değil (17:27–17:29 mumları), bu yüzden M2 bu sayımı kabul etmiyor.
- **PIV+M1:** Çizilen sayım için tek engel B kalıyor (17:11→17:17, 7 mum, içinde pivot yok). B 3 olmalı ve MONO 3 vermiyor.

### b) Etiketler (P40)

| Deneme | Alt mum | Analiz | Ana listede [sıra] | Unverified ilk 10 [sıra] | Hiçbirinde |
| --- | --- | --- | --- | --- | --- |
| V0 | yok | 6 | 1 [1] | 2 [1, 7] | 3 |
| V0 | var | 5 | 1 [2] | 1 [1] | 3 |
| PIV | yok | 6 | 1 [1] | 2 [1, 7] | 3 |
| PIV | var | 5 | 1 [1] | 1 [1] | 3 |
| M1 | yok | 6 | 1 [2] | 1 [7] | 4 |
| M1 | var | 5 | 1 [2] | 1 [1] | 3 |
| M2 | yok / var | | V0 ile aynı | | |
| PIV+M1, PIV+M2 | yok / var | | PIV ile aynı | | |

Toplam sayılar aynı kalsa da bulunan sayımlar değişiyor (tablo `bd`):

| Sayım | V0 | PIV (ve PIV+M) | M1 |
| --- | --- | --- | --- |
| XRP 1h c1 üçgen | yok (R-TRI-1) | **ana 1** | yok |
| ETH 5m c1 diyagonal | ana 1 (alt mumlu 2) | **yok (R-DIA-3)** | ana 2 |
| ETH 1m c1 zigzag | yok | **unverified 1** | yok |
| AVAX 1h c1 flat | unverified 1 | ilk 10'un dışında | alt mumsuz: yok |
| ETH 1m c4 diyagonal | unverified 7 | unverified 7 | unverified 7 |

ETH 5m c2 flat bütün denemelerde "pivot ölçekte yok".

### c) Fikstürler (13 geçersiz beklenen) ve gerçek veride yasak yapı

| Deneme | Ana listede sayım | MONO bacaklı sayım | Yasak yapı, aynı uçta | Yasak yapı, aynı pivotlarda |
| --- | --- | --- | --- | --- |
| V0 | 68 | 0 | 0 | 0 |
| PIV | 106 | 0 | 0 | 0 |
| M1, M2, PIV+M1, PIV+M2 | 218 (PIV'li: 256) | 150 | 2 (`overlapping_w4_diagonal_not_impulse` itki) | 0 |

- **Fikstürlerin MONO için zayıf bir sınav olduğu:**
  - Fikstür mumları düz çizgi üzerinde (high = low, bacak başına 10 mum). Her bacak monoton ve içinde pivot yok, bu yüzden MONO her bacağa uygulanıyor.
  - 218 sayımın 150'si MONO bacağı kullanıyor.
  - Yine de çizilen pivotlarda yasak yapı çıkmıyor; çıkan 2 itki aynı uçta ama başka iç pivotlarda.
- **Gerçek veriden yasak yapı örnekleri, nasıl kuruldu:**
  1. XRP 5m'deki 5 gürültü seçimi alt mumsuz analiz edildi.
  2. Ana listedeki sayımların kullandığı MONO bacakları toplandı.
  3. Her bacak, aynı seçimin Binance XRP 1m mumlarıyla bugünkü motorla (V0, R-FRC-5) doğrulandı.
  4. 1m'de yalnızca 3'lü doğrulanan bacak, 5 yerine konduğu için yasak yapıdır.
  - Seçimler örtüştüğü için bir bacak iki kez sayılabiliyor; M1'de 31 bacağın 26'sı farklı.

| Deneme | MONO bacağı | 1m'de 5 | 1m'de yalnız 3 (yasak) | 1m'de doğrulanamıyor |
| --- | --- | --- | --- | --- |
| M1 | 31 | 5 | **5** | 21 |
| M2 | 7 | 0 | **3** | 4 |
| PIV+M1 | 20 | 2 | **4** | 14 |
| PIV+M2 | 8 | 0 | **4** | 4 |

Örnek: 25 Kasım 14:45 → 15:00 XRP 5m, 0,8889'dan 0,9137'ye çıkış, 4 mum.
- 5m'de düz bir çıkış ve içinde pivot yok; M1 ve M2 bunu itki sayıyor.
- 1m mumlarında ise yalnız 3'lü (düzeltici) doğrulanıyor.
- Yani MONO burada yanlış bir 5 üretiyor.

### d) Değişim: P36'nın 49 isteği

49 istek P38'deki eşitlik kümesi: P37 ve P31 etiket aralıkları (SOL dahil, çünkü bu ölçüm etiketleri değil sonucu karşılaştırıyor) ve XRP 5m 500/1000 mum. Karşılaştırılan şey, ana listenin tamamı (yapı ve pivotlar, sırasıyla).

| Deneme | Sonucu değişen | Sayım kümesi değişen | Yalnız sıra değişen | Sayım toplamı (V0 → deneme) | MONO bacaklı istek | V6 sınırı aşılan |
| --- | --- | --- | --- | --- | --- | --- |
| PIV | 24 | 24 | 0 | 105 → 134 | 0 | 2 |
| M1 | 19 | 19 | 0 | 105 → 243 | 18 | 0 |
| M2 | 9 | 8 | 1 | 105 → 124 | 9 | 0 |
| PIV+M1 | 34 | 34 | 0 | 105 → 369 | 20 | 2 |
| PIV+M2 | 28 | 28 | 0 | 105 → 162 | 11 | 2 |

Örnekler:
- **PIV, ETH 5m c1 (alt mumsuz):**
  - Sayım sayısı 2'den 11'e çıkıyor.
  - Çizilen diyagonal `0-18-33-44-89-101` ilk 10'dan çıkıyor; yerine `zigzag 0-65-89-101` giriyor.
- **M1, AVAX 1h c1 (alt mumsuz):** 0 sayımdan 3'e çıkıyor, örneğin `zigzag 0-9-31-41`.
- **M2, ETH 5m c2 (alt mumsuz):** 0 sayımdan 1'e çıkıyor: `flat 29-38-46-49`.

### e) Gürültü: P37'nin XRP 5m seçimleri, ana liste boyu

| Deneme | 92+463 | 1250+433 | 155+252 | 1449+387 | 898+415 | Toplam | MONO bacaklı sayım |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | 15 | 5 | 1 | 30 | 39 | 90 | 0 |
| PIV | 15 | 45 | 1 | 48 | 33 | 142 | 0 |
| M1 | 22 | 11 | 4 | 63 | 99 | 199 | 113 |
| M2 | 16 | 5 | 3 | 39 | 39 | 102 | 12 |
| PIV+M1 | 17 | 78 | 8 | 87 | 44 | 234 | 93 |
| PIV+M2 | 17 | 53 | 5 | 51 | 33 | 159 | 17 |

### f) Süre: XRP 5m 1000 mum

| Deneme | Alt mumsuz (include_unverified kapalı / açık) | 1m alt mumlu (kapalı / açık) |
| --- | --- | --- |
| V0 | 48,5 / 51,8 sn | 89,3 / 95,6 sn |
| PIV | 19,4 / 20,7 sn | 54,4 / 56,2 sn |
| M1 | 32,5 / 34,5 sn | 56,1 / 59,3 sn |
| M2 | 28,5 / 30,9 sn | 55,5 / 57,5 sn |
| PIV+M1 | 20,7 / 22,4 sn | 47,9 / 49,7 sn |
| PIV+M2 | 19,3 / 20,6 sn | 47,7 / 49,6 sn |

- V0'ın bu tablodaki sayısı paralel koşunun yükü yüzünden şişkin.
- Aynı istek tek başına iki kez tekrarlandı (alt mumsuz, kapalı): V0 27,0 ve 25,8 sn; PIV 19,7 ve 19,0 sn.
- Yani PIV gerçekten biraz daha hızlı. Hiçbir deneme bugünden yavaş değil.
- Bu tekrar komutu betikte yok; tablo `table f` paralel koşunun sayılarıdır.

### g) Etkilenen kurallar ve önerilen metin (TODO(user); kural belgesine yazılmadı)

| Fikir | Etkilediği kurallar | Önerilen kural metni |
| --- | --- | --- |
| PIV | R-PIV-1 (tanım), R-PIV-3, R-PIV-6, R-PIV-2 (V6), R-PIV-5, R-FRC-4/5 (doğrulama ölçeklerinin pivotları) | **R-PIV-1 (ek, TODO(user)):** Bir mum, R-PIV-1'e göre tepe değilse de, solunda ve sağında en çok N mum içindeki en yakın dip pivotunun (R-PIV-1) arasındaki mumlar içinde en yüksek high ise tepedir; o iki dip mumu karşılaştırmaya girmez. Yanında N mum içinde dip pivotu yoksa o yanda N mum karşılaştırılır. Dip için tersi. N mumun hepsi eşitse pivot yoktur. |
| M1 | R-FRC-3, R-FRC-4 ("taban derece, doğrulanmamış"), R-DEC-2a (NO_INNER_PIVOT nedeni), R-DEC-7, AGENTS.md ilke 3 ("doğrulanamayan şeyi etiketleme") | **R-FRC-4 (ek, TODO(user)):** Hiçbir doğrulama ölçeğinde (sayım ölçekleri, N/2, N/4 ve varsa alt zaman diliminin ölçekleri) içinde pivot olmayan ve en az 4 mumluk bacak, 5 gereken yerde (1, 3, 5, A, C) itkisel kabul edilir. 3 gereken yerde kabul edilmez. 4 mumdan kısa bacak doğrulanmamış kalır. |
| M2 | M1'inkiler | M1 metni, ek koşulla: bacağın her mumunun high'ı ve low'u bir öncekinden düşüktür (iniş) ya da yüksektir (çıkış). |

MONO, R-FRC-4'teki "Üst derecedeki hiçbir bacak, doğrulanmadan itkisel (5'li) etiketlenemez" cümlesiyle ve AGENTS.md ilke 3 ile doğrudan çelişiyor. Kabul edilirse ikisinin de insan tarafından değiştirilmesi gerekir.

## Yeniden üretim

Git Bash'te, `DIR` boş bir klasör, `REQ` P37'nin istek klasörü (`exp/p38-variants` dalındaki `p37_requests.py` yazar; XRP 1m mumları ilk koşuda Binance'ten bir kez iner):

```
git show exp/p40-rule-ideas:scripts/experiments/p40_rule_ideas.py > p40_rule_ideas.py   # ya da dalı aç
P40_WORK=DIR P37_REQ=REQ .venv312/Scripts/python.exe scripts/experiments/p40_rule_ideas.py table all
```

- `table all` eksik denemeleri önce koşturur; altı deneme yaklaşık 18 dakika sürer.
- Tek tablo için: `table a|b|bd|c|d|e|f|r|g|ex`.
- Testler: `.venv312/Scripts/python.exe -m pytest -q scripts/experiments/test_p40_rule_ideas.py`.

## İnsanın vereceği kararlar

1. **PIV (ters pivot sınırı)**
   - a) Kabul et, önerilen R-PIV-1 ekiyle. Bedeli: ETH 5m c1 diyagonali ana listeden düşüyor, 49 isteğin 24'ü değişiyor, 2 istekte V6 sınırı aşılıyor.
   - b) Kabul et, ama yalnızca sol yan için (ters pivotun fitili önceki dalgaya verilir; sağ yanda bugünkü pencere kalır). Ayrıca ölçülmesi gerekir.
   - c) Kabul et, ama yalnızca mum içi sıranın kanıtlandığı yerde (örneğin ters pivot mumunda açılış = high). Ayrıca ölçülmesi gerekir.
   - d) Reddet.
2. **MONO (düz bacak itkiseldir)**
   - a) M1'i kabul et. 1m mumlarında 31 bacağın 5'i 3'lü çıkıyor.
   - b) M2'yi kabul et. Daha az bacak alıyor (7), ama aldıklarından hiçbiri 1m'de 5 doğrulanmıyor, 3'ü 3'lü.
   - c) Yalnızca alt zaman dilimi verilmemişse uygula ve sonucu "olası" diye işaretle. Yeni bir işaret gerektirir; ayrıca ölçülmesi gerekir.
   - d) Reddet. Önerilen bu: gerçek veride yanlış 5 üretiyor, ETH 1m c1'i de tek başına kurtarmıyor.
3. **ETH 1m c1**
   - a) PIV yeterli. Sayım "iç yapısı doğrulanamadı" listesinde 1. sırada gösterilir, kesin sayım olmaz.
   - b) Çizimi değiştir: B'yi 17:22'ye taşı. M1 ile ana listeye giren tek sayım bu.
   - c) B'nin (7 mum, içinde pivot yok) doğrulanması için ayrı bir kural sorusu aç. 3 gereken yerde MONO bilerek yok.
4. **Sonraki adım:** Bu ölçümle bir uygulama fazı açılsın mı (seçilen fikir için kural metni, insan onayıyla), yoksa P12'ye mi geçilsin?
