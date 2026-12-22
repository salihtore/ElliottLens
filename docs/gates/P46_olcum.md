# P46 — Geometrik uyum ve bitiş ölçüsü

Tarih: 2026-12-22. Bütün saatler UTC+3. Kural belgesi, ürün kodu ve etiketler değişmedi; bu yalnızca bir ölçüm.

## Kısa sonuç

| Fikir | Sonuç | Öneri |
| --- | --- | --- |
| **A) Geometrik uyum** | Tanım iki örneğini de doğru ayırıyor. Çizimlerin gürültüden daha uyumlu, ama fark orta düzeyde. Eleme yapınca senin ETH 5m diyagonalin de düşüyor. | Eleme yapma. İstersen yalnızca bilgi ya da küçük bir sıralama ölçüsü |
| **B) Bitiş ölçüsü** | **Kontrolü geçmiyor.** GÜÇLÜ sayımın son noktası, aynı süre aşılmamış herhangi bir pivottan belirgin biçimde daha sağlam değil. | Sıralamada kullanma |

**Örnek az.** A'da 5 bacaklı 15 çizim var ve bazıları aynı hareketin farklı zaman dilimindeki hâli. B'de 30 pencereden yalnızca 29–32 farklı bitiş noktası çıkıyor. Küçük farklar bu veriyle görülemez.

## P45 kararların (kayıt)

Uygulama ayrı bir fazda yapılacak. Bu rapordaki **taban** ilk iki kararın birleşimi.

| Konu | Karar |
| --- | --- |
| Dalga ucu | UC-5 zorunlu: 5 dalgalı bacak kendi en uç noktasında başlar ve biter |
| Aralık analizi | Otomatik N'ye ek olarak N = 9 |
| Geçici bitişlilerin sırası | Bu raporun B bölümünü bekliyordu; öneri aşağıda, karar 2 |

## A) Geometrik uyum

### Tanım

Düzeltme bir üst zaman diliminde şu iki koşuldan **biri** sağlanırsa görünür:

- **Süre:** tepesinin mumu ile dibinin mumu arasında en az bir tam mum var.
- **Derinlik:** derinliği, o dilimde sayımı oluşturan mumların ortanca boyu kadar ya da daha fazla. Bu durumda tek mumda bile görünür; tepe ve dibin sırası alt mumlardan bilinir.

Ölçüler:

- **G1:** bütün düzeltmelerin hâlâ göründüğü üst dilim sayısı.
- **G2:** ilk düzeltmenin kaybolduğu dilim ÷ son düzeltmenin kaybolduğu dilim. **1 = birlikte kayboluyorlar.**
- **G3** (motoru üst dilimde yeniden koşmak) kararınla atlandı.

Mumlar 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 8h ve 1D'ye UTC sınırlarıyla toplandı.

### İki örneğin

| Örnek | 2. dalga | 4. dalga | Kaybolma | G1 | G2 |
| --- | --- | --- | --- | --- | --- |
| **Uyumlu:** SOL 1m diyagonal, 22.12 04:38–06:13 | 04:50 → 05:15, 57,85 → 57,47 (25 dk, 0,38) | 05:46 → 05:55, 58,21 → 57,82 (9 dk, 0,39) | İkisi de 30m'de | 3 | **1** |
| **Uyumsuz:** 1h, sentetik | 2 mum, 110 → 106,18 (3,82) | 8 mum, 126,18 → 118,54 (7,64) | 2. dalga 2h ya da 4h'te, 4. dalga 8h'te | 0–1 | **0,25–0,5** |

- SOL'de 15m'de (3) ve (4) aynı mumda, ama düzeltme sıradan bir mum kadar derin. Bu yüzden görünür; senin "gayet net" dediğin durum.
- Sentetik örnekte derinlik varsayımı: iki düzeltme de önceki dalganın %38,2'si; itki saatte 2 birim. 4h mumunun başladığı saatin dört olası hâlinin dördünde de uyumsuz çıktı.
- Aynı 2 mumluk 2. dalga %80 derin olsaydı G2 = 1 olurdu. Yani tanım yalnızca süreye bakmıyor.

### Çizimler ile gürültü

Yalnızca 5 bacaklılar: 3 bacaklı sayımda tek düzeltme olduğu için G2 hep 1 çıkar ve bir şey söylemez.

| Küme | Adet | G2 medyanı | G2 = 1 | G2 < 0,5 |
| --- | --- | --- | --- | --- |
| Senin çizimlerin | 15 | 1,00 | **%60** | %13 |
| Gürültü (XRP 5m) | 27 | 0,50 | **%26** | %30 |
| Aynı aralıktaki diğer adaylar | 130 | 0,50 | %46 | %22 |

- Rastgele bir çizimin rastgele bir gürültü sayımından daha uyumlu olma olasılığı %68, aynı aralıktaki başka bir adaydan %58. Ayırt etmeseydi %50 olurdu. Sinyal var, ama asıl işe yarayacağı yerde (aynı aralıkta seçim) zayıf.
- **G1 kullanışlı değil:** esas olarak sayımın uzunluğunu ölçüyor. Gürültüde medyan 4, çizimlerde 2, çünkü gürültü sayımları daha uzun.
- Uyumsuz çıkan kendi çizimlerin:

| Çizim | Kaybolma (2. / 4. dalga) | G2 |
| --- | --- | --- |
| ETH 1m itki 19.12 20:17 | 3m / 15m | 0,2 |
| ETH 5m diyagonal 18.12 05:40 (2: 1431,37 → 1421,15, 75 dk; 4: 1437,73 → 1421,69, 225 dk) | 1h / 4h | 0,25 |
| SOL 1m, 3m, 5m ve 15m'de dört diyagonal | bir basamak arayla | 0,5 |

### Bugünkü süre puanından farklı mı?

**Kısmen.** İki puanın sıra ilişkisi 0,32 (0 = ilgisiz, 1 = aynı). G2 = 1 olan 67 adayın 17'sinde düzeltmelerin süreleri iki kattan fazla farklı; bunları derinlik kurtarıyor. Süre puanı bunu göremez.

### Aday havuzunda çizimin sırası

P39'daki gibi gruplandı: bir çizim × alt mum var/yok. 20 mumdan kısa çizimler girmedi. 35 grubun 17'sinde çizim havuzda var; bunların 9'u 5 bacaklı.

| Sıra | İlk 1 | İlk 3 | İlk 10 | Yalnız 5'li: ilk 1 / 3 / 10 |
| --- | --- | --- | --- | --- |
| Taban, bugünkü sıra | 11 | 12 | 17 | 3 / 4 / 9 |
| **G2, kapsamdan hemen sonra** | 11 | **13** | 17 | 3 / **5** / 9 |
| G2 en önde | 11 | 13 | 17 | 3 / 5 / 9 |
| G2, sonra G1 | 11 | 11 | 17 | 3 / 3 / 9 |
| Eleme: G2 < 0,5 | 9 | 11 | 15 | 1 / 3 / 7 |
| Eleme: G2 < 1 | 9 | 11 | 14 | 1 / 3 / 6 |

- Sıralamada kazanç tek çizimden geliyor: SOL 5m diyagonal (06.12 19:35) 3.'den 2.'ye, alt mumlu hâli 4.'den 3.'ye çıkıyor.
- **Eleme zarar veriyor:** ana listede 1. sırada bulunan ETH 5m diyagonalini siliyor.

## B) Bitiş ölçüsü

### Tanım

| Durum | Son noktadan beri geçen süre |
| --- | --- |
| GEÇİCİ | Son düzeltmeyi henüz geçmedi |
| GÜÇLENİYOR | Son düzeltmeden uzun |
| GÜÇLÜ | En uzun düzeltmeden de uzun |
| AŞILDI | Bir fitil son noktayı geçti (P45'te "geçici bitiş" denen durum) |

**Örnek 1, SOL 1m diyagonal:** son nokta 58,33 (22.12 06:13). 4. dalga 9 dk sürdüğü için 06:23'te GÜÇLENİYOR olur. 2. dalga 25 dk sürdüğü için, 58,33 aşılmazsa 06:39'da GÜÇLÜ olur. Kayıtlı mumlar 06:25'te bitiyor.

**Örnek 2, SOL 1h flat:** son nokta 61,58 (20.12 16:00), B dalgası 172 saat. 22.12 03:00'te 35 saat geçmişti: hâlâ GEÇİCİ.

3 bacaklı sayımda tek düzeltme (B) olduğu için GÜÇLENİYOR ile GÜÇLÜ aynı şeydir. Üçgenler ölçüme girmedi.

### Nasıl ölçüldü?

- P45'in 30 penceresi kullanıldı. Pencerelerde yalnızca 50 mum gelecek olduğu için analiz her pencerenin içinde üç erken anda yapıldı (500., 650. ve 800. mum, 500'er mumluk veriyle). Sonraki mumlar "gelecek" sayıldı.
- Durum yalnızca o ana kadarki mumlarla belirlendi.
- **Kontrol:** 30 penceredeki aynı büyüklükte bütün pivotlar. Aynı süre aşılmamış olanların yüzde kaçı sonraki aynı süre boyunca da aşılmadı?
- Aynı noktada biten sayımlar tek örnek sayıldı. 60 pencere hedefi, yeni veri indirilmediği için tutmadı.

### Sonuç: son nokta aşılmadı mı?

Her hücre: sayım / kontrol, **fark** (puan) ve farkın %90 güven aralığı. Aralık sıfırı içeriyorsa fark kanıtlanmış değildir.

| Durum | Sayım süresinin 0,5 katı | 1 katı | 2 katı |
| --- | --- | --- | --- |
| GEÇİCİ | %67 / %46, **+21** [+8, +34] | %39 / %37, +2 [−11, +16] | %36 / %29, +7 [−15, +32] |
| GÜÇLENİYOR | %64 / %60, +4 [−7, +13] | %44 / %48, −5 [−20, +9] | %27 / %38, −12 [−27, +8] |
| **GÜÇLÜ** | **%64 / %61, +4 [−7, +13]** | **%44 / %49, −5 [−20, +9]** | %27 / %38, −12 [−27, +8] |
| Sabit 10 mum | %65 / %50, +15 [+3, +27] | %43 / %40, +3 [−11, +15] | %40 / %32, +8 [−14, +33] |
| Sabit 20 mum | %67 / %52, +16 [+3, +28] | %43 / %41, +1 [−12, +13] | %40 / %33, +7 [−15, +32] |
| Sabit 30 mum | %70 / %54, +15 [+3, +28] | %44 / %44, +1 [−12, +13] | %27 / %35, −8 [−24, +10] |
| Farklı bitiş noktası | 27–32 | 24–28 | 11–15 |

- **GÜÇLÜ ve GÜÇLENİYOR kontrolü geçmiyor.** GÜÇLÜ'nün %64'ü iyi görünüyor, ama aynı süre dayanmış sıradan bir pivot da %61 dayanıyor.
- **Sabit 10–30 mum kuralı daha kötü değil, kısa vadede daha iyi görünüyor.** GÜÇLÜ ortalama 71 mum bekletiyor, sabit kural 45–51.
- Tek olumlu işaret: **sayımın bittiği nokta, ilk yarım süre boyunca sıradan pivottan daha sağlam** (+15 ile +21). Bu üstünlük beklemekle artmıyor ve 1 katında kayboluyor. Çok sayıda hücreye bakıldı; bu işaret yeni veriyle doğrulanmadan kural yapılmamalı.

### 5'li ve 3'lü ayrı (GÜÇLÜ)

| Sayım | 0,5 katı | 1 katı | Farklı bitiş |
| --- | --- | --- | --- |
| 5'li | %60 / %59, +1 [−21, +22] | %39 / %45, −6 [−28, +15] | 10 ve 9 |
| 3'lü | %62 / %61, +1 [−11, +12] | %38 / %49, −11 [−27, +5] | 26 ve 23 |

5'lide 10 bitiş noktasıyla bir sonuç çıkarılamaz.

### "Son dalganın içi tamam" şartının katkısı

| GEÇİCİ durumda | 0,5 katı | 1 katı |
| --- | --- | --- |
| İç yapı tamam (ana liste) | %67 / %46, **+21** [+8, +34] | %39 / %37, +2 [−11, +16] |
| Tamam değil ("doğrulanamadı" listesi) | %37 / %33, +4 [−5, +13] | %12 / %25, **−13** [−20, −5] |

**Şart işe yarıyor gibi görünüyor**, süre ölçüsünden daha çok. Ana listedeki sayımlarda motor bu şartı zaten arıyor. Fark, iki listenin başka yönlerinden de (uzunluk gibi) gelebilir.

### Canlı listede sıralama

Sayım çıkan 47 liste, üçgenler hariç 201 sayım: 80 AŞILDI, 78 GEÇİCİ, 4 GÜÇLENİYOR, 39 GÜÇLÜ.

| Sıra | 1. sıra değişen | İlk 5'i değişen | 1. sıradakinin son noktası 20 / 50 mum sonra aşılmamış |
| --- | --- | --- | --- |
| Bugün | – | – | 28 / 27 (47'de) |
| GÜÇLÜ → GÜÇLENİYOR → GEÇİCİ → AŞILDI | 9 | 5 | 30 / 29 |

47 listede 2 fazlası anlamlı bir kazanç değil. Listede zaten AŞILDI olan 80 sayım var; küçük kazanç onları geri atmaktan geliyor.

## C) Tabanla birlikte

En iyi G (kapsamdan hemen sonra G2) ve bitiş durumu, taban üzerinde bir kez ölçüldü. 18 çizim aralığı var: P45'teki 16 ve yeni iki SOL 1m çizimi.

| Deneme | Alt mumsuz (18): ana / D | Alt mumlu (17): ana / D | SOL 1h flat | Gürültü | Fikstür: yasak / beklenen |
| --- | --- | --- | --- | --- | --- |
| Taban | 2 / 8 | 2 / 5 | ana 1. | 41 | 0 / 6'da 6 |
| Taban + G2 sıralama | 2 / 8 | 2 / 5 | ana 1. | 41 | 0 / 6'da 6 |
| Taban + G2 < 0,5 eleme | **1** / 8 | **1** / 5 | ana 1. | 33 | 0 / 6'da 6 |
| Taban + G2 < 1 eleme | **1** / 7 | **1** / 5 | ana 1. | 21 | 0 / 6'da 6 |

- **D:** çizim "doğrulanamadı" listesinin ilk 10'unda.
- Bitiş durumu yalnızca canlı listenin sırasını değiştirir. Aralık analizinde bulunan çizimi, gürültüyü ve fikstürleri etkilemez.
- **Süre (tek başına, XRP 5m 1000 mum + 1m):** taban 31,0 sn; G'nin eklediği 0,01 sn'den az. Bellek 623 MB. Bitiş durumu birkaç çıkarma işlemi olduğu için ayrıca ölçülmedi.

## Ölçümün sınırları

- G'nin tanımı iki örneğe bakılarak kuruldu ve biri ölçümdeki çizimlerden. Yeni çizimle sınanmadı.
- Gürültü tek dosyadan (XRP 5m) geliyor.
- B'de uzun sayımların çoğu dışarıda kaldı: 1 ve 2 katlık süre için yeterli mum yoktu.
- 10 puanlık bir farkı güvenle görmek için kabaca dört kat daha çok bitiş noktası (120 civarı) gerekir.

## Önerilen kural metinleri (TODO(user); kural belgesine yazılmadı)

| Fikir | Etkilediği kurallar | Önerilen metin |
| --- | --- | --- |
| UC-5 (kabul edildi) | R-MEAS-2, R-FRC-3, R-ZZ-3 | P45 raporundaki metin; uygulama fazında kesinleşir |
| N = 9 (kabul edildi) | R-PIV-5 | P45 raporundaki metin; uygulama fazında kesinleşir |
| Uyum, sıralama | R-DEC-6, yeni G-HRM-1 | TODO(user): 5 bacaklı sayımda düzeltmelerin üst zaman dilimlerinde birlikte kaybolması tercih edilir. Kapsamı eşit sayımlardan, ilk ve son kaybolan düzeltmenin dilim oranı büyük olan önce gelir. İhlal sayılmaz. |
| Uyum, bilgi | yeni G-HRM-1 | TODO(user): Aynı oran sayımın yanında bilgi olarak gösterilir; sıraya ve puana girmez. |
| Bitiş ölçüsü | R-DEC-5 | Önerilmiyor: kontrolü geçmedi. |

## Yeniden üretim

`exp/p46-harmony` dalında, PowerShell (`data/p43`, `data/p45` ve `data/iyi_sayim` gerekir):

```
$py = ".venv312/Scripts/python.exe"
& $py scripts/experiments/p46_harmony.py run noise fixtures pools live   # 1,5 dk
& $py scripts/experiments/p46_harmony.py table calibrate                 # A, iki örnek
& $py scripts/experiments/p46_harmony.py table shape                     # A, çizim ve gürültü
& $py scripts/experiments/p46_harmony.py table pools                     # A, havuzdaki sıra
& $py scripts/experiments/p46_harmony.py table ends                      # B, durumlar ve kontrol
& $py scripts/experiments/p46_harmony.py table live                      # B, canlı liste
& $py scripts/experiments/p46_harmony.py table combo                     # C
& $py scripts/experiments/p46_harmony.py solo                            # C, süre
& $py -m pytest -q scripts/experiments/test_p46_harmony.py
```

## İnsanın vereceği kararlar

1. **Geometrik uyum**
   - a) **Yalnızca bilgi olarak gösterilsin (önerilen).** Yeni çizimler geldikçe işe yarayıp yaramadığı görülür.
   - b) Sıralamaya girsin (kapsamdan sonra). Kazanç bugün tek çizim, kayıp yok.
   - c) Eleme olsun. Önerilmez: ETH 5m diyagonalin düşer.
   - d) Bırakılsın.
2. **Geçici (AŞILDI) sayımların canlı listedeki sırası**
   - a) **Değişmesin (önerilen).** Ne P45 ne P46 anlamlı kazanç gösterdi.
   - b) Yalnızca AŞILDI olanlar arkaya alınsın.
3. **Bitiş ölçüsü (GÜÇLENİYOR, GÜÇLÜ)**
   - a) **Kural ya da sıralama olmasın (önerilen).**
   - b) Yalnızca etiket olarak gösterilsin. "Güçlü" sözcüğü, ölçümün desteklemediği bir güven verir.
   - c) Daha çok veriyle (yaklaşık 120 pencere) yeniden ölçülsün. Kısa vadedeki +15–21 puanlık işaret de böyle sınanır.
4. **ETH 5m diyagonal (18.12 05:40):** 2. dalga 75 dk, 4. dalga 225 dk; kendi tanımına göre uyumsuz. Çizim mi yanlış, yoksa tanımın istisnası mı var?
5. **Sonraki adım:** UC-5 ve + 9 için uygulama fazı açılsın mı, yoksa önce P12'ye mi geçilsin?
