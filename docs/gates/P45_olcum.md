# P45 — "İyi sayım" bulgularının ölçümü

Tarih: 2026-12-22. Bütün saatler UTC+3. Kural belgesi ve ürün kodu değişmedi; bu yalnızca bir ölçüm.
Önceki inceleme: [iyi_sayim_incelemesi.md](iyi_sayim_incelemesi.md).

## Kısa sonuç

| Fikir | Sonuç | Öneri |
| --- | --- | --- |
| Aralık analizine N = 9 eklemek | SOL 1h flat ana listede 1. sıraya çıkıyor, bir çizim daha bulunuyor. Uzun istekte süre iki katı. | Ekle |
| N = 4 eklemek | 9 ile aynı çizimleri buluyor, ama daha çok gürültü getiriyor. İkisini birden eklemek fazladan çizim bulmuyor. | Gerek yok |
| UC-H (her bacak uçta bitsin) | Liste çok kısalıyor, ama 30 canlı pencerenin 17'si boş kalıyor. Kuralların izin verdiği yapıları da eliyor. | Bu hâliyle zorunlu yapma |
| UC-5 (yalnızca 5'li bacaklar uçta bitsin) | Gürültü yarıdan aza iniyor, bulunan çizimler aynı kalıyor. 10 pencere boş kalıyor. | Zorunlu kural istenirse bu |
| UC-S (eleme yok, uyanlar öne) | Hiçbir sayım kaybolmuyor; iyi flat öne geçiyor. | En güvenli ilk adım |
| Geçici bitişlileri arkaya almak | 28 pencerenin 6'sında 1. sıra değişiyor. İlk 20 mumda 1. sıradaki sayım biraz daha kalıcı, 50 mumda fark yok. | Küçük kazanç; isteğe bağlı |

**Dikkat:**

- 9 ve 4 bu çizimlere bakılarak seçildi: **yeni çizimle sınanmadı.** Tek istisna, seçimden sonra kaydedilen SOL 5m flat (22.12 01:35). O çizim bugün de, 4 ya da 9 eklenince de "doğrulanamadı" listesinde 2. sırada; yani eklerin lehine de aleyhine de kanıt değil.
- Dalga ucu kuralına uymak bir sayımı canlıda **daha kalıcı yapmadı** (bölüm B). Kuralın gerekçesi göze doğal gelmesi ve kısa liste; ileriyi daha iyi bildiği gösterilmedi.

## Terimler

- **Uçta bitmek:** Bacağın iki ucu arasındaki hiçbir mum, bacağın başlangıç ya da bitiş fiyatını geçmiyor. Eşitlik serbest. Uç mumların kendi ters fitiline bakılmıyor, çünkü o fitil komşu dalgaya ait olabilir.
- **Kök bacak:** Sayımın en üst bacakları (1–5, A–C gibi). **İç bacak:** onların alt dalgaları.
- **Geçici bitiş:** Fiyat sayımın sonunu geçmiş, son dalga hâlâ sürüyor olabilir (R-DEC-5).
- **Ana / D:** Çizim geçerli sayımlar listesinde / "doğrulanamadı" listesinin ilk 10'unda bulundu. Noktalar en çok 2 mum kayabilir, yapı aynı olmalı.
- **Gürültü:** XRP 5m'de çizim yapılmamış 5 seçimde çıkan sayımlar. Az olması iyidir.

## A) Dalga ucu

### Senin örneğin: SOL 1h, canlı liste

58,58'de biten dalgayı taşıyan dört sayım bugün ilk dört sırada. **UC-H de UC-5 de dördünü birden eliyor** ve iyi flat 5. sıradan 1. sıraya çıkıyor.

| Bugünkü sıra | Sayım | UC-H | UC-5 | UC-S sırası |
| --- | --- | --- | --- | --- |
| 1, 2 | zikzak, 11 ve 13 Kasım'dan 20 Aralık'a | düşer | düşer | 3, 4 |
| 3 | flat, 26 Kasım'dan | düşer | düşer | 5 |
| 4 | diyagonal, 1 Aralık'tan | düşer | düşer | 6 |
| **5** | **iyi flat, 5 Aralık'tan** | **kalır, 1.** | **kalır, 1.** | **1** |
| 6 | flat, 8 Aralık'tan | kalır | kalır | 2 |
| 7 | flat, 13 Aralık'tan | düşer (A'nın içinde kısa C) | kalır | 7 |

### Kaç sayım kalıyor?

| Veri | Bugün | UC-H: yalnız kök | UC-H: yalnız iç | UC-H: ikisi | UC-5: yalnız kök | UC-5: yalnız iç | UC-5: ikisi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 30 canlı pencere | 757 | 57 | 185 | **35** | 177 | 656 | **156** |
| Gürültü, 5 seçim | 90 | 3 | 32 | **2** | 49 | 70 | **38** |
| 17 çizim aralığı | 25 | 2 | 19 | **2** | 15 | 25 | **15** |
| Listesi boş canlı pencere | 2 | – | – | **17** | – | – | **10** |

- Asıl etki kök bacaklardan geliyor. İç bacak şartı UC-5'te az, UC-H'de çok eliyor.
- Kendisi 5'li olan kök (itki, diyagonal) tek dalga olarak da denetlendi. Kendisi 3'lü olan kök denetlenmedi; yoksa iyi flat kendi kısa C'si yüzünden düşerdi.

### Bilinen gerilim: UC-H geçerli 3'lü yapıları eliyor

Kısa C'li yassı, genişleyen yassı ve üçgen kurallara göre geçerlidir, ama 3'lü bir bacak olarak uçta bitmez.

| Veri | Bugün | Yalnızca 3'lü bacak yüzünden düşen |
| --- | --- | --- |
| 30 canlı pencere | 757 | **120** (%16) |
| Gürültü | 90 | **46** (%51) |
| Çizim aralıkları | 25 | **13** (%52) |

Canlı pencerelerde 3'lü bacaklarda görülen nedenler (bir sayımda birden çok olabilir): B başlangıcı geçiyor 271, C kısa 228, ikisi birden 184, uç daha derinde 64, üçgen 9. UC-H'den sonra kök yassılar 366'dan 38'e iniyor.

5'li bacaklarda en sık neden 5. dalganın 3.'nün sonunu geçememesi (306). Kural belgesi bunu bugün ne yasaklıyor ne de açıkça anıyor; motor kabul ediyor. **UC-5 kısa 5. dalgayı fiilen yasaklar**; kabul ederken bunu bilerek seçmelisin.

### Uymayan 4 çizim

"Gerçek uç" bacağın mumları içindeki en uç fitildir.

| Çizim ve bacak | Çizilen nokta | Gerçek uç | Fark | Sonuç |
| --- | --- | --- | --- | --- |
| ETH 5m flat 18.12, B'nin başı (= A'nın sonu) | 20:15, 1486,01 | 20:20, 1485,99 | 1 mum, 0,02 | **Nokta 1 mum kaymış** |
| ETH 3m itki 18.12, 2'nin sonu | 17:06, 1425,89 | 17:00 mumu, 1425,01 | 2 mum, 0,88 | **Muhtemelen kaymış:** 1m'de bu dip 17:01'de, yani 17:00'deki tepeden sonra; 2. dalganın içinde |
| ETH 3m itki 18.12, 4'ün sonu | 17:39, 1438,77 | 17:30 mumu, 1436,65 | 3 mum, 2,12 | **Belirsiz:** tepe ve dip aynı 1m mumunda, hangisi önce bilinmiyor |
| ETH 1m itki 19.12, 4'ün sonu | 20:28, 1542,34 | 20:26 mumu, 1544,40 | 2 mum, 2,06 | **Çizim doğru:** 1s'de bu tepe (20:26:00) dipten (20:26:31) önce; 3. dalgaya ait |
| SOL 5m WXY 06.12, W'nin başı | 20:05, 62,51 | 23:35, 62,54 | 42 mum, 0,03 | **Kayma değil:** neredeyse eşit iki tepeden ilki seçilmiş. Bilerek mi, sen söyleyebilirsin |

- Dört çizimde beş nokta var. Uç mumların ters fitiline bakmayan tanımla yalnızca ETH 5m flat ve SOL 5m WXY kurala aykırı.
- Çizimlere dokunulmadı.

## B) Geçici bitiş: 30 canlı pencere

SOL, XRP, ETH, AVAX, BTC × 5m, 15m, 1h, 4h, artı rastgele 10 pencere; Ocak 2025 – Aralık 2026, sabit tohum 45, 999'ar mum. Aynı yapı ve noktalar bir kez sayılınca 505 sayım var; 142'si (%28) geçici. Sayım çıkan 28 pencerenin 11'inde 1. sıradaki geçici.

### Dayanıklılık: pencere ilerleyince ne kalıyor?

| Sayımlar | İlerleme | Aynen listede | Aynen ilk 5'te | Aynen ya da yalnızca bitişi kaymış | Geçersizlik fiyatı aşılmamış |
| --- | --- | --- | --- | --- | --- |
| Geçici (132) | 10 mum | %52 | %24 | %59 | %92 |
| | 20 mum | **%17** | %6 | %58 | %89 |
| | 50 mum | %7 | %4 | **%56** | %88 |
| Kesin (325) | 10 mum | %82 | %17 | %85 | %93 |
| | 20 mum | **%71** | %14 | %77 | %91 |
| | 50 mum | %21 | %4 | **%32** | %87 |

- Geçici sayımın aynen kalmaması beklenen bir şey: son dalgası uzadıkça bitişi kayar. 50 mum sonra iskeletini koruyan geçici sayım, kesinden **daha çok** (%56'ya karşı %32). Yani "geçici" kötü sayım demek değil, bitişi oynayacak sayım demek.
- Liste yalnızca son iki dönüşte biten sayımları gösterir. Yeni dönüşler geldikçe eski sayımların düşmesi bu yüzden normal; fiyat seviyesi ise neredeyse hepsinde sağlam kalıyor.
- Pencere kayınca otomatik N 2, 3 ve 7 pencerede (10, 20, 50 mum) değişti; bu da birkaç sayımı düşürüyor.
- Başlangıçta fiyatla geçersiz olan 48 sayım tabloya alınmadı.

### Sıralama değişince

| Sıra | 1. sıra değişen | İlk 5'e yeni giren | 1. sıradaki aynen duruyor: 10 / 20 / 50 mum |
| --- | --- | --- | --- |
| Bugün | – | – | 19 / 12 / 5 (28'de) |
| Geçici arkaya | 6 / 28 | 21 sayım, 8 pencere | 22 / 16 / 4 |
| UC-S | 11 / 28 | 19 sayım, 11 pencere | 20 / 10 / 4 |
| UC-S + geçici arkaya | 14 / 28 | 35 sayım, 15 pencere | 22 / 13 / 4 |

UC-H'ye uyan 22 sayımın %41'i, uymayan 435'in %56'sı 20 mum sonra aynen listede. 22 küçük bir sayı; kesin bir fark göstermez, ama uyanların daha kalıcı olduğunu da göstermez.

## C) Kör nokta: aralık analizinde ek N

Çizimler: en az 20 mumluk 16 çizim (6 kısa çizim aralık analizine uymuyor), 15'i alt mumla da denendi. Süre ve bellek tek başına ölçüldü.

| N | Alt mumsuz (16): ana / D | Alt mumlu (15): ana / D | SOL 1h flat | Çizimlerde toplam sayım (alt mumsuz / alt mumlu) | Gürültü* | Süre: SOL 1h flat + 15m / XRP 5m 1000 mum + 1m | Bellek (aynı istekler) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bugünkü | 1 / 6 | 1 / 3 | **yok** | 15 / 24 | 73 | 5,5 / 14,8 sn | 104 / 429 MB |
| + 4 | 2 / 7 | 2 / 4 | ana 1. | 18 / 27 | 129 | 10,1 / 33,7 sn | 124 / 656 MB |
| **+ 9** | **2 / 7** | **2 / 4** | **ana 1.** | 18 / 28 | 114 | 6,3 / 30,4 sn | 105 / 630 MB |
| + 4 ve 9 | 2 / 7 | 2 / 4 | ana 1. | 20 / 30 | 137 | 12,3 / 51,7 sn | 124 / 656 MB |
| 2…12 hepsi | 2 / 8 | 2 / 5 | ana 1. | 58 / 76 | 323 | 43,5 / 210,1 sn | 181 / 1109 MB |

\* Aynı yapı ve noktalar bir kez sayıldı. Uygulamanın bugünkü listesinde (A bölümü) aynı seçimler 90 sayım.

- Yeni bulunanlar: SOL 5m zikzak (06.12 19:35) ana listede 1.; XRP 1h üçgen "doğrulanamadı"da + 9 ile 1., + 4 ile 3.
- Bütün N'leri birleştirmek bir çizim daha buluyor, ama gürültü 4,4 kat, uzun istekte süre 14 kat.
- 16 çizimin çoğu hâlâ ana listede değil. Ek N bunu çözmüyor.

## D) Birleşim: + 9 ve + 4, üç uç kuralıyla

| N | Uç kuralı | Alt mumsuz (16): ana / D | Alt mumlu (15): ana / D | SOL 1h flat | Gürültü | Seçim seçim gürültü | Süre SOL / XRP |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bugünkü | yok ya da UC-S | 1 / 6 (UC-S 8) | 1 / 3 (UC-S 5) | yok (UC-S: D 1.) | 73 | 13, 4, 1, 22, 33 | 5,5 / 14,8 sn |
| Bugünkü | UC-5 | 1 / 6 | 1 / 3 | yok | 29 | 9, 1, 0, 18, 1 | 4,1 / 15,5 sn |
| Bugünkü | UC-H | 1 / 9 | 1 / 6 | D 1. | 2 | 1, 0, 0, 1, 0 | 3,3 / 11,8 sn |
| + 9 | UC-S | 2 / 8 | 2 / 5 | ana 1. | 114 | 17, 10, 1, 28, 58 | 6,3 / 30,4 sn |
| **+ 9** | **UC-5** | 2 / 7 | 2 / 4 | ana 1. | **41** | 13, 1, 0, 22, 5 | 4,9 / 32,1 sn |
| + 9 | UC-H | 2 / 9 | 2 / 6 | ana 1. | 3 | 1, 0, 0, 2, 0 | 4,9 / 27,2 sn |
| + 4 | UC-S | 2 / 7 | 2 / 4 | ana 1. | 129 | 18, 19, 1, 33, 58 | 10,1 / 33,7 sn |
| + 4 | UC-5 | 2 / 7 | 2 / 4 | ana 1. | 48 | 13, 5, 0, 25, 5 | 9,5 / 34,6 sn |
| + 4 | UC-H | 2 / 8 | 2 / 5 | ana 1. | 4 | 1, 0, 0, 3, 0 | 9,1 / 27,5 sn |

- **Yasak yapı: 13 fikstürün hiçbirinde, hiçbir denemede çıkmadı.** Beklenen 6 yapının 6'sı her denemede bulundu.
- Gürültü seçimleri sırayla: 92, 1250, 155, 1449 ve 898. mumdan başlayanlar.
- UC-S yalnızca sırayı değiştirir; süresi kuralsız denemeyle aynı alındı, ayrıca ölçülmedi.
- UC-H'de "D" artıyor, çünkü rakip adaylar eleniyor ve çizim ilk 10'a giriyor. Kurala uymayan ETH 5m flat bile, bir noktası 1–2 mum kaymış hâliyle, 1. sırada bulunuyor.
- Canlı istekte (SOL 1h, 999 mum) süre: bugün 3,3 sn, UC-H 2,5 sn, UC-5 3,3 sn.

## Önerilen kural metinleri (TODO(user); kural belgesine yazılmadı)

| Fikir | Etkilediği kurallar | Önerilen metin |
| --- | --- | --- |
| UC-S | R-DEC-6 (sıra) | TODO(user): Fiyatla geçersizleşenler ayrıldıktan sonra, bütün kök bacakları ve onların alt bacakları uçta bitip başlayan sayımlar önce gelir. Bir bacak, iki uç mumu arasındaki hiçbir mumun fitili başlangıç ya da bitiş fiyatını geçmiyorsa uçta biter ve başlar; eşitlik geçme sayılmaz. |
| UC-5 | R-MEAS-2 (bacak içinde daha uç fiyata izin), R-FRC-3, R-ZZ-3 (kısalmış c), R-IMP ve R-DIA (kısa 5. dalga) | TODO(user): 5 dalgalı bir bacak (itki, diyagonal ya da 5 dalga gereken yerdeki doğrulanmamış bacak) uçta başlar ve uçta biter. 5 dalgalı kök de buna uyar. 3 dalgalı bacaklarda bu şart yoktur. |
| UC-H | R-MEAS-2, R-FLT ve R-TRI ile gerilimli | TODO(user): Her bacak uçta başlar ve uçta biter. Kısa C'li yassı, genişleyen yassı ve üçgen bu yüzden yalnızca kök yapı olabilir, bacak olamaz. |
| Geçici arkaya | R-DEC-5, R-DEC-6 | TODO(user): Geçici bitişli sayımlar, bitişi kesin olanlardan sonra sıralanır. |
| Ek N = 9 | R-PIV-5 (aralık analizi) | TODO(user): Aralık analizi otomatik N'ye ek olarak N = 9 ile de yapılır; aynı yapı ve noktalar tek sayımdır, liste R-DEC-6 ile sıralanır. |

## Ölçümün sınırları

- Çizim sayısı az (16) ve çoğu SOL. 5 gürültü seçimi tek dosyadan.
- UC-S'de alt zaman dilimiyle doğrulanan bacakların iç uçları denetlenmedi; UC-H ve UC-5'te aramanın içinde denetlendi.
- Canlı pencereler geçmiş veridir ve alt mum içermez.

## Yeniden üretim

`exp/p45-count-quality` dalında, PowerShell:

```
$py = ".venv312/Scripts/python.exe"
& $py scripts/experiments/good_count.py fetch                  # SOL mumları (yoksa)
& $py scripts/experiments/p45_quality.py run fixtures          # 1 dk
& $py scripts/experiments/p45_quality.py run noise             # 1,5 dk (data/p43 gerekir)
& $py scripts/experiments/p45_quality.py run labels            # 3,5 dk
& $py scripts/experiments/p45_quality.py run live              # birkaç dakika; ilk koşuda mumları indirir
& $py scripts/experiments/p45_quality.py table drawings        # A, uymayan çizimler
& $py scripts/experiments/p45_quality.py table ends            # A, kaç sayım kalıyor
& $py scripts/experiments/p45_quality.py table live            # B
& $py scripts/experiments/p45_quality.py table blind           # C, çizim çizim
& $py scripts/experiments/p45_quality.py table combo           # C ve D
& $py scripts/experiments/p45_quality.py solo xrp1000 9 5      # süre: sol|xrp1000|live, N listesi ya da own, off|H|5
& $py -m pytest -q scripts/experiments/test_p45_quality.py
```

Senin örneğinin tablosu ve 4 çizimdeki 1m/1s fitil sırası tek seferlik sorgularla çıkarıldı; betikte ayrı komutları yok.

## İnsanın vereceği kararlar

1. **Dalga ucu**
   - a) **UC-S (önerilen):** eleme yok, uyanlar öne. İyi flat 1. sıraya çıkar, geçerli hiçbir sayım kaybolmaz. Liste kısalmaz.
   - b) UC-5 zorunlu: örneğindeki dört sayım elenir, gürültü 73 → 29. Bedeli: 10 canlı pencere boş kalır, kısa 5. dalga yasaklanır.
   - c) UC-H zorunlu: gürültü 73 → 2. Bedeli: 17 canlı pencere boş kalır, bacak olarak yassı ve üçgen neredeyse biter.
   - d) Değişiklik yok.
2. **Geçici bitişli sayımlar**
   - a) Arkaya alınsın.
   - b) **Sıra değişmesin (önerilen):** UC-S seçilirse örnekteki sorun zaten çözülüyor.
3. **Aralık analizinde ek N**
   - a) **+ 9 (önerilen).** Uzun istekte süre yaklaşık iki katı.
   - b) + 4.
   - c) 4 ve 9.
   - d) Önce birkaç yeni çizimle sınansın, sonra karar verilsin.
4. **Çizimler**
   - a) ETH 5m flat'ta 20:15 noktası 20:20'ye taşınsın mı?
   - b) ETH 3m itkide 2. dalganın sonu 17:00 mumundaki dibe alınsın mı? 3m'de tepe ve dip aynı mumda kalır; çizim 1m'de yapılmalı.
   - c) SOL 5m WXY'nin 20:05'te başlaması bilerek mi? Dalga ucu zorunlu olursa bu çizim kurala aykırı kalır.
5. **Sonraki adım:** Seçilenler için bir uygulama fazı mı açılsın, yoksa P12'ye mi geçilsin?
