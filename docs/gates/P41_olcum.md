# P41 ölçüm raporu: P40 fikirlerinin dar hâlleri (PIV-K, PIV-S, MONO-O)

Tarih: 2026-12-22. Dal: `feat/p41-rule-variants` (`feat/p40-rule-ideas` ucundan). **Kural belgesi ve ürün kodu değişmedi.** Fikirler yalnızca ölçüm betiğinde, bayrakla açılıyor.

| Dal | Commit | İçerik |
| --- | --- | --- |
| `exp/p41-rule-variants` | `c358318` | `scripts/experiments/p40_rule_ideas.py` P41 denemeleriyle genişletildi; testleri `test_p40_rule_ideas.py` (11 test, geçiyor) |

P40'tan gelen insan kararları: MONO M1/M2 olduğu gibi reddedildi. ETH 1m c1 çizimi aynen kalır.

## Kısa sonuç

- **PIV-K** (kesmeyi yalnız mum içi sıra kanıtlıysa yap): denemeler içinde en dar olanı.
  - Gürültüyü azaltıyor: XRP 5m'de ana liste 90'dan 70'e iniyor.
  - Yasak yapı üretmiyor (0), V6 sınırına çarpmıyor. 49 isteğin 14'ünde sonuç değişiyor (PIV'de 24).
  - Alt mumsuz istekte ETH 5m c1 diyagonalini koruyor (ana listede 1.) ve ETH 1m c1'i "doğrulanamadı" listesinde 1. sıraya çıkarıyor.
  - 1m alt mumlu istekte diyagonali kaybediyor: 1m mumları ek dalgaları kanıtlıyor (ayrıntı h'de).
  - PIV'in kazancı olan XRP 1h üçgen ana listeye girmiyor. Alt mum varken "doğrulanamadı" listesinde 2. sırada.
  - **Bedeli süre:** 1000 mumluk 1m alt mumlu istekte 53 sn yerine 800 sn sürüyor (15 kat). Alt mumsuz istekte 21–29 sn yerine 44 sn.
- **PIV-S** (yalnız sol yan): yararı yok. Diyagonali de üçgeni de kaybediyor ve 2 istekte V6 sınırına çarpıyor.
- **MONO-O** (yalnız alt mumsuz istekte "olası itki" işareti):
  - Alt mum varsa hiçbir şeyi değiştirmiyor (tasarım gereği).
  - Alt mumsuz istekte ana listeyi çok büyütüyor: XRP 5m gürültüde 90'dan 199'a çıkıyor; bunların **113'ü işaretli**.
  - İşaretlenen bacakların 1m mumlarıyla denetimi P40'taki M1 ile aynı: 31 bacaktan 5'i gerçekten 5'li, 5'i 3'lü, 21'i doğrulanamıyor.
  - ETH 1m c1'i kurtarmıyor. Yan etkisi var: AVAX 1h c1 yassısı "doğrulanamadı" listesinden düşüyor (aşağıda, b).
- **h:** Diyagonalin PIV'de düşme nedeni iki bacağın 3'lüden 5'liye dönmesi: 1. bacak (03:45 tepesi ve 04:00 dibi eklenince) ve 5. bacak (10:45 tepesi ve 10:50 dibi eklenince).

## Denemeler: kesin tanım

| Deneme | Ne yapıyor |
| --- | --- |
| V0 | Bugünkü motor |
| PIV | P40'taki tam hâli: tepe/dip karşılaştırma penceresi iki yanda da en yakın ters pivotta kesilir |
| PIV-K | PIV, ama bir yan ancak ters pivot mumunun **mum içi sırası kanıtlıysa** kesilir. Kanıt yoksa o yanda bugünkü N mumluk pencere kalır |
| PIV-S | PIV, yalnız sol yanda. Sağ yanda pencere hep bugünkü gibi N mum |
| MONO-O | Yalnız istekte alt zaman dilimi mumu **yoksa**: hiçbir ölçekte içinde pivot olmayan, en az 4 mumluk bacak 5 gereken yerde "olası itki" sayılır. Sayım ana listeye girer ve `possible_motive_legs: [bacak etiketleri]` işaretini taşır (yalnız betikte) |
| PIV-K+MONO-O | İkisi birlikte |

**Kanıt nedir (PIV-K)?** Bir mumun high'ının mı low'unun mu önce geldiği.
1. Önce mumun kendisine bakılır:
   - Açılış = high ya da kapanış = low ise high önce (HL).
   - Açılış = low ya da kapanış = high ise low önce (LH).
   - İkisi birden ya da hiçbiri tutmuyorsa kanıt yoktur.
2. Mumun kendisi kanıtlamıyorsa ve istekte alt mum varsa: o mumun içindeki alt mumlarda en yüksek high, en düşük low'dan önce mi?

**Örnek** (ETH 1m, 19 Aralık, `table ex`): 17:26 mumunda açılış = high = 1544,40. Mum sırası kanıtlı (HL). Bu yüzden PIV-K de PIV gibi 17:26 dibini ve 17:28 tepesini ekliyor.

## h) ETH 5m c1 diyagonali PIV'de neden düşüyor

Çizilen sayım: diyagonal, pivotlar 02:40 → 04:10 → 05:25 → 06:20 → 10:05 → 11:05 (18 Aralık, UTC). Beş dalganın hepsi 3'lü (3-3-3-3-3). Kural R-DIA-3'e göre diyagonalin 1., 3. ve 5. dalgası ya hepsi 5'li ya hepsi 3'lü olmalıdır.

**Bugün (V0):** beş dalganın iç yapısı da 3'lü. Sayım geçerli.

**PIV ile iki dalga 5'liye dönüyor, biri 3'lü kalıyor:** 1. dalga 5'li (diyagonal), 3. dalga 3'lü, 5. dalga 5'li (itki). Karışım R-DIA-3'ü bozuyor, sayım reddediliyor.

### 1. dalga (02:40 → 04:10, yükseliş): 3'lüden 5'liye

| Saat | Ne | Fiyat | Bugün | PIV |
| --- | --- | --- | --- | --- |
| 02:40 | dip | 1415,08 | pivot | pivot |
| 03:00 | tepe | 1429,40 | pivot | pivot |
| 03:15 | dip | 1416,63 | pivot | pivot |
| 03:45 | tepe | 1430,38 | – | **yeni** |
| 04:00 | dip | 1426,33 | – | **yeni** |
| 04:10 | tepe | 1431,37 | pivot | pivot |

- **Bugün:** 04:00 dibi (1426,33) pivot değil. Solundaki 4 mumun içinde 03:40 mumunun daha alçak dibi var (1424,73).
- **PIV ile:** araya 03:45 tepesi giriyor ve pencere orada kesiliyor. 03:40 karşılaştırmadan çıkınca 04:00 dibi pivot oluyor.
  - 03:45 tepesi de kalıyor. Bugün de ham bir tepe adayı, ama arkasından dip gelmediği için tepe–dip sırası kuralında eleniyor.
  - Böylece yükseliş 3 yerine 5 parçaya bölünüyor.
- **03:45 mumu:** açılış 1426,59, high 1430,38, low 1426,37, kapanış 1428,91.
  - Mumun kendisi sırayı kanıtlamıyor: açılış ya da kapanış, high'a ya da low'a eşit değil.
  - **1m mumları kanıtlıyor:** önce low, sonra high (LH). Kesme için gereken de bu.

### 5. dalga (10:05 → 11:05, yükseliş): 3'lüden 5'liye

| Saat | Ne | Fiyat | Bugün | PIV |
| --- | --- | --- | --- | --- |
| 10:05 | dip | 1421,69 | pivot | pivot |
| 10:15 | tepe | 1428,68 | pivot | pivot |
| 10:30 | dip | 1424,10 | pivot | pivot |
| 10:45 | tepe | 1445,59 | – | **yeni** |
| 10:50 | dip | 1437,62 | – | **yeni** |
| 11:05 | tepe | 1448,14 | pivot | pivot |

- **Bugün:** 10:50 dibi (1437,62) pivot değil. Solundaki 2 mumun içinde 10:40 mumunun çok daha alçak dibi var (1428,34).
- **PIV ile:** araya 10:45'teki sıçramanın tepesi giriyor; 10:50 dibi ve 10:45 tepesi pivot oluyor.
- **10:45 mumu:** açılış 1433,54, high 1445,59, low 1433,28, kapanış 1441,52. Mumun kendisi kanıtlamıyor; **1m mumları kanıtlıyor** (LH).

### Gerçek mi, varsayım mı?

Dört yeni pivotun hepsinde kesme, sol yandaki ters pivot mumunda yapılıyor.

| | Alt mumsuz istek | 1m alt mumlu istek |
| --- | --- | --- |
| Sıra kanıtı | Yok (varsayım) | Var: iki mumda da 1m LH |
| PIV | Diyagonal düşer | Diyagonal düşer |
| **PIV-K** | **Diyagonal kalır** (ana listede 1.) | Diyagonal düşer (R-DIA-3) |
| PIV-S | Diyagonal düşer | Diyagonal düşer |

1m mumları, 1. ve 5. dalganın içinde gerçekten iki ek kıpırtı olduğunu gösteriyor. Yani PIV-K mantığıyla bakılırsa, 1m varken diyagonali düşüren şey bir varsayım değil, ölçülen sıra. PIV-S bu durumda hiçbir şeyi değiştirmiyor, çünkü belirleyici kesmelerin ikisi de sol yanda.

## Ölçümler

P40'ın veri ve yöntemleri aynen kullanıldı.

### a) ETH 1m c1

| Deneme | Alt mum yok | Alt mum var |
| --- | --- | --- |
| V0 | yok (R-FRC-3: A, B; R-ZZ-1: C) | yok |
| PIV | doğrulanamadı listesinde **1.** | doğrulanamadı listesinde **1.** |
| PIV-K | doğrulanamadı listesinde **1.** | doğrulanamadı listesinde **1.** |
| PIV-S | doğrulanamadı listesinde **1.** | doğrulanamadı listesinde **1.** |
| MONO-O | yok (B'de R-FRC-3) | yok |
| PIV-K+MONO-O | doğrulanamadı listesinde **1.** (takılan yalnız B) | doğrulanamadı listesinde **1.** |

ETH 1m c1 hiçbir denemede ana listeye girmiyor. B, zigzagın b'si; 3 gerektiği için MONO-O ona uygulanmıyor.

### b) Etiketler (P40 kopyası; alt mumsuz 6, alt mumlu 5 sayım)

| Sayım | Alt mum | V0 | PIV | PIV-K | PIV-S | MONO-O | PIV-K+MONO-O |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ETH 5m c1 diyagonal | yok | **ana 1** | R-DIA-3 | **ana 1** | R-DIA-3 | ana 2 | **ana 1** |
| ETH 5m c1 diyagonal | var | **ana 2** | R-DIA-3 | R-DIA-3 | R-DIA-3 | **ana 2** | R-DIA-3 |
| XRP 1h c1 üçgen | yok | R-TRI-1 | **ana 1** | R-TRI-1 | R-TRI-1 | R-TRI-1 | R-TRI-1 |
| XRP 1h c1 üçgen | var | R-TRI-1 | **ana 1** | doğr. 2 | R-TRI-1 | R-TRI-1 | doğr. 2 |
| AVAX 1h c1 yassı | yok | doğr. 1 | listede yok | doğr. 1 | listede yok | **R-FLT-1, R-FRC-3** | R-FRC-3 |
| AVAX 1h c1 yassı | var | doğr. 1 | listede yok | doğr. 3 | listede yok | doğr. 1 | doğr. 3 |
| ETH 1m c1 zigzag | yok / var | R-FRC-3 | doğr. 1 | doğr. 1 | doğr. 1 | R-FRC-3 | doğr. 1 |
| ETH 1m c4 diyagonal | yok | doğr. 7 | doğr. 7 | doğr. 7 | doğr. 7 | doğr. 7 | doğr. 7 |

"doğr. n" = "iç yapısı doğrulanamadı" listesinde n. sıra. ETH 1m c2, ETH 3m c3 (çizim zaten reddediliyor) ve ETH 5m c2 (pivot ölçekte yok) bütün denemelerde aynı; tabloya alınmadı.

**MONO-O'nun yan etkisi (AVAX):**
- Betik "olası itki"yi bacağın konumuna (A, C) göre veriyor. Zigzagın A'sı 5 ister, yassınınki 3.
- Alt mumsuz istekte AVAX'ın A bacağı "olası itki" olunca yassı reddediliyor: R-FLT-1 (A ve C bacakları) ve R-FRC-3 (B). Bugün aynı sayım "doğrulanamadı" listesinde 1. sırada.
- P40'taki M1 de aynı şekilde çalışıyordu. Düzgün bir uygulamada bacak, 3 gereken desende "doğrulanamadı" olarak kalmalıydı. Bu ölçülmedi.

### c) Fikstürler (13 geçersiz beklenen)

| Deneme | Ana liste | "Olası itki" bacaklı sayım | Yasak yapı aynı uçta | Yasak yapı aynı pivotlarda |
| --- | --- | --- | --- | --- |
| V0 | 68 | 0 | 0 | 0 |
| PIV | 106 | 0 | 0 | 0 |
| PIV-K | 68 | 0 | 0 | 0 |
| PIV-S | 65 | 0 | 0 | 0 |
| MONO-O | 218 | 150 | 2 | 0 |
| PIV-K+MONO-O | 218 | 150 | 2 | 0 |

MONO-O'nun 2'si: "örtüşen 4. dalga, itki değil diyagonal" fikstüründe, aynı uçlarda (pivotlar farklı) 2 itki. P40'taki M1 ile aynı.

### d) Değişim: P36'nın 49 isteği

| Deneme | Sonucu değişen | Sayım (V0 → deneme, toplam) | "Olası itki" bacaklı istek | V6 sınırına çarpan |
| --- | --- | --- | --- | --- |
| PIV | 24 | 105 → 134 | 0 | 2 (XRP 5m 1000, low/off) |
| PIV-K | 14 | 105 → 130 | 0 | 0 |
| PIV-S | 20 | 105 → 103 | 0 | 2 (aynı) |
| MONO-O | 18 | 105 → 241 | 18 | 0 |
| PIV-K+MONO-O | 30 | 105 → 277 | 19 | 0 |

Değişen isteklerin hepsinde sayım kümesi değişiyor; yalnız sırası değişen istek yok.

### e) Gürültü: P37'nin XRP 5m seçimleri, ana liste boyu

| Deneme | 92+463 | 1250+433 | 155+252 | 1449+387 | 898+415 | Toplam | İşaretli |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | 15 | 5 | 1 | 30 | 39 | 90 | 0 |
| PIV | 15 | 45 | 1 | 48 | 33 | 142 | 0 |
| PIV-K | 19 | 8 | 1 | 37 | 5 | **70** | 0 |
| PIV-S | 8 | 1 | 0 | 28 | 40 | 77 | 0 |
| MONO-O | 22 | 11 | 4 | 63 | 99 | 199 | 113 |
| PIV-K+MONO-O | 27 | 27 | 6 | 84 | 47 | 191 | 121 |

### f) Süre: XRP 5m 1000 mum, dört iş paralel

| Deneme | Alt mumsuz (bayrak kapalı / açık) | 1m alt mumlu (kapalı / açık) |
| --- | --- | --- |
| V0 | 27,7 / 30,2 sn | 53,5 / 56,6 sn |
| PIV | 19,1 / 20,2 sn | 50,6 / 52,0 sn |
| PIV-K | 64,0 / 65,1 sn | **801,5 / 838,6 sn** |
| PIV-S | 21,9 / 24,1 sn | 50,7 / 54,0 sn |
| MONO-O | 28,0 / 29,7 sn | 45,9 / 49,8 sn |
| PIV-K+MONO-O | 66,5 / 67,1 sn | **843,4 / 806,1 sn** |

PIV-K'nın yavaşlığı mum içi sıranın hesabından gelmiyor: o hesap mum başına sabit süre. Yavaşlık motorun yeni pivotlarla yaptığı ek doğrulama işinde. Nedeni bu ölçümde ayrıştırılmadı.

### i) MONO-O: işaretler ve 1m denetimi

| Deneme | Gürültü: ana liste | İşaretli | Etiketler (alt mumsuz): ana liste | İşaretli | Bulunan etiketlerden işaretli |
| --- | --- | --- | --- | --- | --- |
| MONO-O | 199 | **113** | 68 | **53** | 0 / 1 |
| PIV-K+MONO-O | 191 | **121** | 64 | **49** | 0 / 1 |

XRP 5m gürültü seçimlerinde işaretlenen bacaklar, 1m mumlarında yeniden sayıldı:

| Deneme | İşaretli bacak | 1m'de 5'li | 1m'de yalnız 3'lü | 1m'de doğrulanamıyor |
| --- | --- | --- | --- | --- |
| MONO-O | 31 | 5 | 5 | 21 |
| PIV-K+MONO-O | 34 | 5 | 7 | 22 |

1m'de 3'lü çıkan bacaklar (MONO-O):

| Bacak | Saat (UTC) | Fiyat | Mum |
| --- | --- | --- | --- |
| 92+241→244 | 25 Kas 14:45 → 15:00 | 0,8889 → 0,9137 | 4 |
| 155+178→181 | 25 Kas 14:45 → 15:00 | 0,8889 → 0,9137 | 4 |
| 155+181→184 | 25 Kas 15:00 → 15:15 | 0,9137 → 0,8931 | 4 |
| 1449+318→321 | 30 Kas 14:15 → 14:30 | 0,9276 → 0,9393 | 4 |
| 898+284→287 | 28 Kas 13:30 → 13:45 | 0,9412 → 0,9328 | 4 |

İlk iki satır aynı bacak, iki ayrı seçimde.

### j) Süre: tek başına, XRP 5m 1000 mum, alt mumsuz, her deneme 2 kez

| Deneme | 1. koşu | 2. koşu |
| --- | --- | --- |
| V0 | 21,4 sn | 28,9 sn |
| PIV | 16,1 sn | 15,2 sn |
| PIV-K | 44,3 sn | 44,3 sn |
| PIV-S | 17,2 sn | 17,7 sn |
| MONO-O | 24,7 sn | 24,8 sn |
| PIV-K+MONO-O | 54,4 sn | 51,8 sn |

### g) Etkilenen kurallar ve önerilen metin (TODO(user); kural belgesine yazılmadı)

| Fikir | Etkilediği kurallar | Önerilen kural metni |
| --- | --- | --- |
| PIV-K | R-PIV-1, R-PIV-6 (mum içi sıra), R-FRC-5 (alt mum), R-PIV-3, R-PIV-2 | R-PIV-1 (ek, TODO(user)): Bir mum R-PIV-1'e göre tepe değilse de şu durumda tepedir: high'ı, solunda ve sağında en çok N mum içindeki en yakın dip pivotlarının (R-PIV-1) arasındaki mumların en yükseğidir. Bir dip mumu karşılaştırmadan ancak o mumun high'ının komşu dalgaya ait olduğu kanıtlıysa çıkarılır: soldaki dipte high önce (açılış = high ya da kapanış = low; yoksa alt zaman dilimi mumlarında en yüksek, en düşükten önce), sağdaki dipte high sonra (kapanış = high ya da açılış = low; yoksa alt mumlarda sonra). Kanıt yoksa o yanda N mum karşılaştırılır. Dip için tersi. N mumun hepsi eşitse pivot yoktur. |
| PIV-S | R-PIV-1, R-PIV-3, R-PIV-2 | R-PIV-1 (ek, TODO(user)): Bir mum R-PIV-1'e göre tepe değilse de, high'ı solundaki en yakın dip pivotundan (en çok N mum, o mum hariç) kendisine kadar olan mumların ve sağındaki N mumun en yükseğiyse tepedir. Dip için tersi. |
| MONO-O | R-FRC-3, R-FRC-4, R-DEC-2a, R-DEC-7, AGENTS ilke 3 | R-FRC-4 (ek, TODO(user)): İstekte alt zaman dilimi mumu yoksa, hiçbir ölçekte içinde pivot olmayan ve en az 4 mumluk bacak, 5 gereken yerde (1, 3, 5, A, C) "olası itki" sayılır. Bu bacağı taşıyan sayım geçerli listeye girer ama "olası itki bacakları" işaretini (bacak etiketleriyle) taşır. 3 gereken yerde ve alt zaman dilimi mumu verildiğinde uygulanmaz. |

MONO-O da R-FRC-4'teki "Üst derecedeki hiçbir bacak, doğrulanmadan itkisel (5'li) etiketlenemez" cümlesiyle ve AGENTS.md ilke 3 ile çelişiyor. İşaret bu çelişkiyi yumuşatıyor ama kaldırmıyor; kabul edilirse ikisinin de insan tarafından değiştirilmesi gerekir.

## Yeniden üretim

Git Bash'te, `DIR` boş bir klasör, `REQ` P37'nin istek klasörü (P40 raporundaki gibi):

```
git show exp/p41-rule-variants:scripts/experiments/p40_rule_ideas.py > p40_rule_ideas.py   # ya da dalı aç
P40_WORK=DIR P37_REQ=REQ .venv312/Scripts/python.exe scripts/experiments/p40_rule_ideas.py table all
```

- `table all` eksik denemeleri önce koşturur. PIV-K ve PIV-K+MONO-O 1m alt mumlu istekler yüzünden yaklaşık 30'ar dakika, diğerleri 3'er dakika sürer. Tek başına süre (j) yaklaşık 6 dakika daha.
- Tek tablo için: `table a|b|bd|c|d|e|f|h|i|j|g41|ex`.
- Testler: `.venv312/Scripts/python.exe -m pytest -q scripts/experiments/test_p40_rule_ideas.py`.

## İnsanın vereceği kararlar

1. **PIV**
   - a) PIV-K'yı kabul et, önerilen R-PIV-1 ekiyle.
     - Kazanç: gürültü azalıyor (90 → 70), yasak yapı ve V6 çarpması yok, ETH 1m c1 "doğrulanamadı" listesinde 1. sırada.
     - Bedel: 1m alt mumlu istekte ETH 5m c1 diyagonali düşüyor; o istekte süre 15 kat.
   - b) PIV-K'yı kabul et, ama önce yavaşlığın nedeni ayrı bir ölçümle bulunsun.
   - c) Tam PIV (P40) — XRP 1h üçgen ana listeye giriyor, ama değişim ve gürültü en fazla.
   - d) PIV-S — önerilmez: hiçbir kazancı yok.
   - e) PIV'in hiçbir hâlini kabul etme.
2. **MONO-O**
   - a) Kabul et, önerilen R-FRC-4 ekiyle. Alt mumsuz istekte ana liste ikiye katlanıyor; işaretli bacakların 1m'de 5'li çıkanı az (31'den 5).
   - b) Kabul et, ama bacak 3 gereken desende (yassının A'sı gibi) "doğrulanamadı" olarak kalsın. AVAX yan etkisini gidermek için uygulama değişir; ayrıca ölçülmesi gerekir.
   - c) Reddet.
3. **ETH 5m c1 diyagonali (3-3-3-3-3)**
   - a) Çizim aynen kalsın. PIV-K seçilirse 1m alt mumlu istekte bulunamaması kabul edilir.
   - b) 1m'nin gösterdiği ek kıpırtılarla çizimi yeniden değerlendir (1. ve 5. dalga 5'li).
   - c) Kural sorusu aç: 1m'de görünen kıpırtı bir dalgayı 5'li yapmaya yeter mi?
4. **Sonraki adım:** Seçilen fikir için bir uygulama fazı açılsın mı (kural metni insan onayıyla), yoksa P12'ye mi geçilsin?
