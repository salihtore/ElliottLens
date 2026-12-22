# P42 ölçüm raporu: PIV-K neden yavaş, hızlanabilir mi

Tarih: 2026-12-22. Dal: `feat/p42-pivk-speed` (`feat/p41-rule-variants` ucundan). **Kural belgesi ve ürün kodu değişmedi.** Hızlandırma yalnızca deneme betiğinde.

| Dal | Commit | İçerik |
| --- | --- | --- |
| `exp/p42-pivk-speed` | `d77dae2` | `scripts/experiments/p42_pivk_speed.py` (teşhis, süre, karşılaştırma), `p42_fast.py` (hızlandırma), `test_p42_fast.py` (132 test, geçiyor) |

## Kısa sonuç

- **Hedef tuttu.** 1000 mum + 1m alt mumlu istekte PIV-K **428 sn yerine 11–12 sn** sürüyor (hedef en çok 60 sn).
- **Sonuç değişmedi.** 60 isteğin 60'ında sayım, puan ve sıra P41'deki PIV-K ile birebir aynı.
- **Yavaşlığın nedeni motor, deneme betiği değil.** Motor, eşit fitil seçeneklerinin her birini ayrı ayrı baştan arıyor. PIV-K'da bu seçenekler 24'ten 768'e çıkıyor.
- **Hızlandırma bugünkü motora da yarıyor:** V0 aynı istekte 42–45 sn yerine 8–9 sn sürüyor.
- **P41'deki "PIV-K gürültüyü azaltıyor (90 → 70)" cümlesi yanıltıcıydı.** Düşüş tek bir seçimden geliyor; diğer dört seçimin toplamı arttı.

## 1. Teşhis

Denemeler: **V0** bugünkü motor; **PIV** P40'taki tam hâl; **PIV-K** kesmeyi yalnız mum içi sıra kanıtlıysa yapan dar hâl.

**Eşit fitil seçeneği nedir?** Aynı tepede ya da dipte fitilleri birebir eşit birkaç mum varsa pivot bunlardan herhangi biri olabilir (R-PIV-2). Motor her olasılığı ayrı bir pivot dizisi olarak dener. Olasılıklar çarpılarak büyür: iki seçenekli sekiz yer ve üç seçenekli bir yer 768 dizi eder. Çarpım 1024'ü aşarsa motor hepsini bırakır, tek dizi dener.

### Yan yana: XRP 5m, 1000 mum + 1m alt mum

| | V0 | PIV | PIV-K |
| --- | --- | --- | --- |
| Pivot sayısı, N=5 / 10 / 20 | 107 / 62 / 29 | 171 / 87 / 42 | 140 / 82 / 39 |
| Pivot sayısı, N=2 (iç yapı) | 256 | 388 | 331 |
| Alt zaman dilimi (1m) pivotu | 1507 | 2178 | 1788 |
| N=5'te eşit fitil çarpımı | 24 | 4096 | 768 |
| **N=5'te denenen dizi** | **24** | **1** (sınır aşıldı) | **768** |
| N=5'te denenen gruplama | 6,5 milyon | 0,7 milyon | **339 milyon** |
| Doğrulanan bacak | 475 bin | 298 bin | 1,7 milyon |
| Önbellekten yeniden okunan kayıt | 4,0 milyon | 0,4 milyon | **165 milyon** |
| 1m'ye sorulan bacak / gerçekten hesaplanan | 273 bin / 59 bin | 231 bin / 102 bin | 1,43 milyon / 85 bin |

### Yan yana: 500 mum + 1m alt mum

| | V0 | PIV | PIV-K |
| --- | --- | --- | --- |
| Pivot sayısı, N=5 | 56 | 82 | 66 |
| N=5'te denenen dizi | 12 | 16 | 16 |
| N=5'te denenen gruplama | 0,8 milyon | 2,5 milyon | 1,8 milyon |
| Önbellekten yeniden okunan kayıt | 0,55 milyon | 1,08 milyon | 1,06 milyon |
| Süre (tek başına) | 7,9 sn | 11,7 sn | 13,7 sn |

500 mumda seçenek sayıları yakın, süreler de yakın. Fark 1000 mumda, seçenekler patlayınca çıkıyor.

### PIV daha çok pivot ekliyor, neden yavaş değil?

PIV'in çarpımı 4096; 1024 sınırını aşıyor ve motor **tek diziye düşüyor**. PIV-K'nın 768'i sınırın hemen altında kaldığı için hepsi deneniyor. Yani PIV verimli olduğu için değil, seçenekleri denemediği için hızlı.

**Sağlaması:** PIV-K, hızlandırma olmadan ve yalnız sınır değiştirilerek tek diziyle koşturuldu.

| PIV-K, 1000 mum + 1m, tek başına | Süre | Ana liste |
| --- | --- | --- |
| 768 dizi (normal) | 427,9 sn | 18 sayım |
| Tek dizi (yalnız nedeni göstermek için) | 28,8 sn | 16 sayım |

Sürenin yaklaşık %93'ü seçeneklerden geliyor. Tek dizi sonucu da değiştirdiği (18 → 16) için çözüm olarak kullanılmadı.

### Betik mi, motor mu?

**Motor.** Betiğin eklediği iş, mumun iç sırasını bulmak; mum başına sabit ve kısa. Fonksiyon ölçümünde zaman, dizileri tek tek aramaya ve önbellek kayıtlarını her dizi için yeniden okumaya gidiyor. Dalga kurallarının kendisi baskın değil. Aynı sorun, eşit fitili bol olan her grafikte bugünkü motorda da çıkabilir.

## 2. Hızlandırma denemeleri

En çok 3 deneme hakkı vardı, 2'si kullanıldı. İkisi de hiçbir adayı elemiyor.

| Deneme | Ne yapıyor | Etkisi (tek başına koşu) |
| --- | --- | --- |
| 1 | 1m doğrulamasında her bacak için hazırlık bir kez yapılıyor ve saklanıyor | V0 1000+1m: 42–45 → 26,7 sn. PIV-K 500+1m: 13,7 → 8,0 sn |
| 2 (1 ile birlikte) | Bütün diziler tek aramada birlikte yürütülüyor; ortak kısım bir kez hesaplanıyor | V0 1000+1m: → 7,8–8,8 sn. PIV-K 500+1m: → 4,1 sn |

## 3. Kabul

### Eşitlik

| Karşılaştırma | İstek | Birebir aynı |
| --- | --- | --- |
| PIV-K: P41 hâli ile hızlandırılmış | 49 (P36) + 11 (P40 etiketleri) | **60 / 60** |
| V0: bugünkü ile hızlandırılmış | 49 + 11 | **60 / 60** |

Karşılaştırılan: sayımlar, puanlar, sıra, iç yapı ağaçları ve cevabın tamamı. PIV'in hızlandırılmış hâli böyle karşılaştırılmadı; yalnız ana liste boyunun aynı kaldığı görüldü.

### Süre: tek başına koşu, XRP 5m

| İstek | Deneme | Önce | Sonra |
| --- | --- | --- | --- |
| 1000 mum + 1m | **PIV-K** | 427,9 sn | **12,1 / 11,1 sn** |
| | V0 | 44,6 / 41,6 sn | 8,8 / 7,8 sn |
| | PIV | 41,5 / 39,0 sn | 12,7 / 12,7 sn |
| 1000 mum, alt mumsuz | PIV-K | 43,2 sn | 5,3 sn |
| | V0 | 20,2 sn | 4,7 sn |
| | PIV | 15,6 sn | 9,2 sn |
| 500 mum + 1m | PIV-K | 13,7 sn | 4,1 sn |
| | V0 | 7,9 sn | 2,8 sn |
| | PIV | 11,7 sn | 4,5 sn |

- İki sayı olan yerde iki koşu var, diğerleri tek koşu.
- P41'deki 800 sn, dört iş aynı anda koşarken ölçülmüştü. Tek başına gerçek değer 428 sn.
- Hiçbir koşu 20 dakika sınırına takılmadı.

## 4. Gürültü düzeltmesi: "90 → 70" ne demekti

| | 92+463 | 1250+433 | 155+252 | 1449+387 | 898+415 | Toplam |
| --- | --- | --- | --- | --- | --- | --- |
| V0 | 15 | 5 | 1 | 30 | 39 | 90 |
| PIV-K | 19 | 8 | 1 | 37 | **5** | 70 |

- 898+415 dışındaki dört seçimin toplamı 51'den **65'e çıkıyor**.
- 898+415'te 38 sayım kayboluyor, 4 yeni sayım geliyor (net 34).

**38 sayımın ilk engeli aynı:** R-FRC-3, tek bir bacakta. O bacak V0'da 3'lü (düzeltici) doğrulanıyordu, PIV-K'da doğrulanamıyor.

| Takılan bacak (28 Kasım, UTC) | Kaybolan sayım |
| --- | --- |
| 19:15 → 20:25 | 20 |
| Bu kısa bacakları içeren üç uzun C bacağı | 8 |
| 17:45 → 18:45 | 5 |
| 20:25 → 21:30 | 5 |

**Neden:**
- Sayımların kurulduğu ölçeğin (N=5) pivotları hiç değişmedi. Değişen, bacakların içine bakılan ince ölçek (N=2): 106 pivot 123 oldu.
- Bu üç kısa bacağın içi 3 parçayken 5 ya da daha çok parçaya bölündü. Yeni parçalar geçerli hiçbir desene uymuyor (3. dalga en kısa kalıyor ya da 4. dalga 1. ile örtüşüyor), bu yüzden bacak doğrulanamıyor.
- Aynı üç bacak onlarca sayımda ortak olduğu için hepsi birden düşüyor.

**Sonuç:** Bu, PIV-K'nın gürültüyü daha iyi ayırdığını göstermiyor. Üç kısa bacak, bir seçimdeki sayımların çoğunu götürmüş. Kaybolan 38 sayım "doğrulanamadı" listesinde de görünmüyor; o listenin araması bu seçimde adım sınırına takılıyor.

## Uygulanmayan öneriler (sonucu değiştirebilir)

| Öneri | Neden uygulanmadı |
| --- | --- |
| Eşit fitil sınırını (1024) düşürmek | Ölçümde ana listeyi değiştirdi (18 → 16) |
| Sınır aşılınca tek diziye düşmek yerine hepsini denemek | Hızlandırılmış PIV'de 4096 dizi 17,1 sn sürüyor. Ana liste boyu bu istekte aynı kaldı (15), başka isteklerde değişebilir. R-PIV-2 kararı gerekir |

## Yeniden üretim

Git Bash'te, `exp/p42-pivk-speed` dalında. `DIR` boş bir klasör, `P41DIR` P41'in çalışma klasörü, `REQ` P37'nin istek klasörü:

```
export P42_WORK=DIR P40_WORK=P41DIR P37_REQ=REQ
P=".venv312/Scripts/python.exe scripts/experiments/p42_pivk_speed.py"
$P diag PIV-K long__XRP5m__1000.low          # teşhis (V0, PIV için de; 500 için long__XRP5m__500.low)
$P ties long__XRP5m__1000.low                # eşit fitil seçenekleri
$P profile PIV-K long__XRP5m__1000.off       # hangi fonksiyonlar
$P time PIV-K slow|lower|fast long__XRP5m__1000.low    # süre; slow = önce, lower = 1. deneme, fast = ikisi
$P time PIV-K slow long__XRP5m__1000.low 1   # tek dizi sağlaması
$P results PIV-K slow 4; $P results PIV-K fast 4; $P compare PIV-K slow fast    # eşitlik
$P lost 898 415; $P lostlegs 898 415         # kaybolan sayımlar
.venv312/Scripts/python.exe -m pytest -q scripts/experiments/test_p42_fast.py
```

## İnsanın vereceği kararlar

1. **Hızlandırma ürün koduna taşınsın mı?** (PIV-K'dan bağımsız; bugünkü motor da yaklaşık 5 kat hızlanıyor)
   - a) Evet, ayrı bir uygulama fazıyla. Sonuç değişmediği için kural değişikliği gerekmez. **Öneri bu.**
   - b) Yalnız PIV-K kabul edilirse.
   - c) Hayır.
2. **PIV-K**
   - a) Kabul et, P41'de önerilen R-PIV-1 ekiyle. Süre engeli hızlandırmayla kalkıyor (bu yüzden 1a ya da 1b gerekir).
     - Kazanç: yasak yapı üretmiyor; ETH 1m c1 "doğrulanamadı" listesinde 1. sıraya çıkıyor; alt mum varken XRP 1h üçgen aynı listede 2.
     - Bedel: 1m alt mumlu istekte ETH 5m c1 diyagonali bulunamıyor; gürültüde beş seçimin üçünde liste uzuyor.
   - b) Reddet. Gürültü kazancı kanıtlanmadığı için PIV-K'nın yararı P41'de göründüğünden az.
   - c) Kararı daha çok etiket toplanana kadar ertele. **Öneri bu:** elde yalnız 11 etiket isteği var ve sonuçlar iki yönlü.
3. **Eşit fitil sınırı aşılınca (R-PIV-2) ne olsun?**
   - a) Bugünkü gibi tek dizi.
   - b) Hızlandırma taşınırsa sınırı yükseltmek ayrı bir ölçümle denensin.
4. **MONO-O:** P41'deki karar hâlâ bekliyor; bu fazda dokunulmadı.
