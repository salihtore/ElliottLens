# P51 – İç ölçek ve liste ölçümü

**Sonuç: "doğrulanamadı" listesinde aynı uçlu, aynı türden 3 sayım göstermek (K=3) bir çizim kazandırıyor ve hiçbir şey bozmuyor; iç ölçek ayarlarından ölçütü yalnızca A1 geçiyor, ama onu ürüne almayı önermiyorum.**

Yalnızca deney. Ürün kodu ve kural belgesi değişmedi. Saatler UTC+3.

**Sınır:** 12 çizimin 8'i SOL ve ayarlar aynı çizimlerle seçildi. Bir çizimlik fark yön gösterir, kanıt değildir.

## Ayarlar

| Ayar | Bacağın içi nasıl okunuyor |
|---|---|
| A0 | Bugünkü motor |
| A1 | Oranlı N (bacağın mumu / 10, en az 2), bugünkü ölçeklerin yerine |
| A2 | Oranlı N, bugünkü ölçeklere ek |
| A3 | Derece yöntemi (süre %20 ya da derinlik %20), bugünkünün yerine |
| A4 | Derece yöntemi, bugünküne ek |
| A5 | A4, ayrıca hiçbir yapı kurulamazsa süre %10 |

## Ölçüte göre

Ölçüt önceden sabitti: bulunan çizim artacak, bugün bulunan hiçbiri kaybolmayacak, gürültü bugünkünün en çok 1,5 katı olacak.

| Ayar | Bulunan çizim, alt mumsuz (12) | Alt mumlu (8) | Kaybolan çizim | Gürültü, kat | Sonuç |
|---|---:|---:|---:|---:|---|
| A0 (bugün) | 5 | 4 | – | 1 | – |
| **A1** | **6** | **5** | 0 | 0,07 | **geçti** |
| A2 | 5 | 4 | 0 | 1,2 | geçmedi: çizim artmıyor |
| A3 | 2 | 0 | 4 | 0,3 | geçmedi |
| A4 | 4 | 1 | 4 | 5,9 | geçmedi |
| A5 | 2 | 0 | 5 | 17,8 | geçmedi |
| K=2 | 5 | 4 | 0 | 1 | geçmedi: çizim artmıyor |
| **K=3** | **6** | **5** | 0 | 1 | **geçti** |
| K=5 | 6 | 5 | 0 | 1 | geçti, K=3'ten fazlası yok |
| A1 + K=3 | 6 | 5 | 0 | 0,07 | geçti, tek başına A1'den fazlası yok |

**A1'i neden önermiyorum:**
- Doğru okunan bacak 19'dan 13'e iniyor.
- Boş canlı pencere 10'dan 20'ye çıkıyor.
- Gürültüsü az, çünkü daha çok bacağı hiç okuyamıyor (50 bacakta 28 yerine 35).
- Kazancı tek bir çizim ve o da ana listede değil.

## Tablo 1: Her ayar

**Çizimin sırası.** "ana" ana listeyi, düz sayı "doğrulanamadı" listesini gösterir. Eğik çizgiden önce alt mumsuz, sonra alt mumlu. K=1.

| Çizim | A0 | A1 | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|---|
| AVAX 1h flat | 1 / 1 | 1 / 1 | 1 / 1 | – / – | – / – | – / – |
| ETH 1m zigzag | – / – | – / – | – / – | 1 / – | – / – | – / – |
| SOL 1m diyagonal | – / – | – / – | – / – | – / – | – / – | – / – |
| SOL 1m zigzag | 1 / 1 | 1 / 1 | 1 / 1 | – / – | 1 / – | 1 / – |
| SOL 5m flat | 1 / 1 | 1 / **ana 1** | 1 / **ana 1** | – / – | – / – | – / – |
| SOL 8h diyagonal (06.06) | – | – | – | – | – | – |
| SOL 8h diyagonal (15.09) | 3 | 3 | 3 | 1 | 2 | – |
| SOL 8h zigzag | – / – | – / – | – / – | – / – | 4 / 4 | – / – |
| SOL 8h itki | – / – | 4 / 3 | – / – | – / – | – / – | – / – |
| SOL 1h diyagonal | – | – | – | – | **ana 1** | **ana 5** |
| SOL 1h itki | – | – | – | – | – | – |
| XRP 1h üçgen | 1 / 1 | 1 / 1 | 1 / 1 | – / – | – / – | – / – |

**Sayılar.** Gürültü, ana listedeki geçerli sayımdır.

| | A0 | A1 | A2 | A3 | A4 | A5 |
|---|---:|---:|---:|---:|---:|---:|
| Eski gürültü (5 aralık) | 44 | 3 | 59 | 5 | 276 | 961 |
| Yeni gürültü (20 aralık) | 62 | 4 | 69 | 24 | 351 | 924 |
| Boş pencere (30 canlı) | 10 | 20 | 6 | 18 | 4 | 1 |
| Toplam sayım (30 canlı) | 165 | 41 | 320 | 92 | 1611 | 5323 |
| Geçerli itki (75 istek) | 0 | 0 | 3 | 0 | 44 | 50 |
| İtki çıkan istek | 0 | 0 | 1 | 0 | 2 | 4 |
| Süre, 75 istek toplamı (sn) | 176 | 57 | 290 | 83 | 675 | 3695 |
| Süre, en uzun istek (sn) | 18 | 5 | 13 | 6 | 49 | 309 |
| En yüksek bellek (MB) | 188 | 155 | 264 | 221 | 509 | 1274 |

- Hiçbir ayarda senin itki çizimlerin ana listeye çıkmıyor. A4 ve A5'teki itkiler birkaç istekte yığılıyor.
- Süreler iki işlem yan yana koşarken ölçüldü. A5'te bellek sıkışıktı; süresi biraz şişmiş olabilir.

## Tablo 2: Bacaklar

| | A0 | A1 | A2 | A3 | A4 | A5 |
|---|---:|---:|---:|---:|---:|---:|
| **Alt mumsuz, 50 bacak:** doğru okunan | 19 | 13 | 20 | 22 | 30 | 31 |
| bugün geçerliyken bozulan | – | 8 | 0 | 11 | 0 | 0 |
| yeni kazanılan | – | 2 | 1 | 14 | 11 | 12 |
| ters türde okunan | 3 | 2 | 3 | 9 | 7 | 9 |
| **Alt mumlu, 30 bacak:** doğru okunan | 10 | 9 | 13 | 14 | 19 | 19 |
| bozulan | – | 5 | 0 | 8 | 0 | 0 |
| kazanılan | – | 4 | 3 | 12 | 9 | 9 |
| ters türde okunan | 3 | 3 | 4 | 10 | 8 | 9 |
| **Çizim olmayan 300 bacak:** 5'li okunan | 26 | 18 | 24 | 54 | 54 | 62 |
| 3'lü okunan | 95 | 84 | 100 | 130 | 179 | 180 |
| okunamayan | 179 | 198 | 176 | 116 | 67 | 58 |

**A4 en çok bacağı doğru okuyor ama çizim kaybettiriyor.** Bugün okunamayan bir bacak "doğrulanamadı" listesinde kalabiliyor. A4 onu ters türde okuyunca aday tamamen eleniyor (R-DEC-2a). Ayrıca çizim olmayan bacakları da çok daha sık okuyor: 121 yerine 233.

## Tablo 3: K'nın etkisi (A0 ile)

| K | Gelen çizim | 10 sınırı yüzünden düşen | Yer değiştiren |
|---:|---|---|---|
| 1 (bugün) | – | – | – |
| 2 | yok | yok | SOL 8h diyagonal (15.09) 3 → 4 |
| 3 | SOL 8h zigzag, 3. sırada (alt mumlu da) | yok | aynı |
| 5 | K=3 ile aynı | yok | aynı |

- **Hâlâ gelmeyenler:** SOL 1h diyagonal K=5'te 14. sırada kalıyor. SOL 8h diyagonal (06.06) bütün adaylarda 79., SOL 1h itki 5329. sırada.
- **Ana liste değişmiyor.** Gürültü aralıklarında "doğrulanamadı" listesi zaten 10 sayımla dolu; K onu uzatmıyor.
- **A1 ile birlikte:** SOL 8h itki 4. sıradan 8.'ye iniyor, SOL 8h zigzag K=3'te gelmiyor. K=5'te zigzag 9. sırada geliyor, ama alt mumsuz itki 12. sıraya düşüp listeden çıkıyor.

## Tablo 4: SOL 8h itkinin 1. dalgası

01.08 21:00 70,58 → 05.08 21:00 74,83. Çiziminde bu dalga 5'li.

| Ayar | 1 saatlik mumda | 8 saatlik mumda, alt mumsuz | 8 saatlik mumda, 1 saatlik alt mumla |
|---|---|---|---|
| A0 | okunamıyor | okunamıyor | okunamıyor |
| A1, A2 | okunamıyor | okunamıyor | okunamıyor |
| A3, A4 | okunamıyor | okunamıyor | **5'li, diyagonal (3-3-3-3-3)** |
| A5 | 5'li, diyagonal | okunamıyor | 5'li, diyagonal |

- A3 ve A4'ün bulduğu noktalar senin SOL 1h diyagonal çiziminle aynı: 70,58 → 74,33 → 71,98 → 74,49 → 73,27 → 74,83.
- **Oranlı N kıl payı kaçırıyor.** Dalga 97 mum, N = 9 oluyor ve 5 yerine 9 parça çıkıyor. P50'de tam oturan ölçek N = 12'ydi.

## Üç örnek

1. **A1'in kazandırdığı.** SOL 8h itkinin 5. dalgası, 15.09 19:00 95,82 → 27.09 11:00 124,95. Bugün N=5 ile 3'lü okunuyor ve itki eleniyor. A1'de N=3 ile 5'li okunuyor; itki "doğrulanamadı" listesine 4. sıradan giriyor.
2. **A1'in bozduğu.** XRP üçgeninin A dalgası, 21.11 09:00 0,86 → 23.11 17:00 1,026. Bugün N=18 ile 3'lü okunuyor. A1'de N=5'e iniyor ve hiçbir yapı kurulamıyor. C ve E dalgaları da aynı şekilde bozuluyor.
3. **A4'ün kaybettirdiği.** AVAX flat'in A dalgası, 05.12 02:00 5 → 11:00 5,54. Bugün okunamıyor, çizim listede 1. sırada. A4 dalgayı 5'li okuyor; flat'in A dalgası 3'lü olmak zorunda olduğu için çizim listeden düşüyor.

## Değişmesi gereken kural maddeleri

| Seçersen | Madde | Değişecek yer |
|---|---|---|
| K=3 | R-DEC-2a | "Yalnızca ilk gelen aday kalır" yerine "ilk üç aday kalır" |
| A1 | R-FRC-4, R-FRC-5 | N/2 ve N/4 ölçekleri yerine bacağın uzunluğuna bağlı N, alt mumda da |

Derece yöntemini almazsan R-PIV-1 ve R-PIV-6 için değişiklik gerekmez.

## Sana kalan kararlar

1. **K=3 ürüne girsin mi?** Önerim: evet. Yalnızca "doğrulanamadı" listesini etkiliyor.
2. **A1 ürüne girsin mi?** Ölçütü geçiyor, ama önerim: hayır. Bugün doğru okunan 8 bacağı bozuyor ve canlı pencerelerin üçte ikisini boş bırakıyor.
3. **İç ölçek işi nasıl sürsün?** Önerim: SOL dışında yeni çizimler birikene kadar beklesin. Sonra ilk aday A2 olsun: bugün geçerli hiçbir bacağı bozmuyor, SOL 5m flat'i 1 dakikalık mumla ana listeye çıkarıyor ve gürültüsü sınırın içinde; yalnızca bulunan çizim sayısı artmıyor.

## Ölçümde kullanılan tanımlar

- **Senin cevapların:** derece yöntemi yalnızca bugünkü ölçekler yapı bulamazsa sorulur (A4, A5). Ucu geçen mum aynı zamanda bacağın ucu ya da sonraki uçsa, bitiş ondan önceki mumlarda aranır; orada yoksa düzeltme sayılmaz (A3–A5).
- **A5'te süre %10 en son sorulur,** alt mumlardan da sonra. Alt mumlardan önce sorulduğunda bacak sayıları aynı çıktı.
- **A2'de** iki okuma da yapı verirse büyük N geçerlidir (R-FRC-4, kabadan inceye).
- **Yeni gürültü:** 20 aralık, her coin ve zaman diliminden bir tane, tohum 51; koşulardan önce seçildi.
- **A1 + K=3** ayrıca koşulmadı. K yalnızca listelemeyi değiştirdiği için A1 koşusunun aday listesinden hesaplandı.

## Yeniden üretim

Kod `exp/p51-scale` dalında, `scripts/experiments/` altında. Sonuçlar `data/p51/` altında, git dışı; P45, P49 ve P50 verilerini de kullanır.

```powershell
$py = ".venv312/Scripts/python.exe"
& $py scripts/experiments/p51_run.py run A0 A1 A2 A3 A4 A5   # iki işlem, yaklaşık 50 dk; biten koşuyu atlar
& $py scripts/experiments/p51_run.py table                   # tablo 1 ve 3
& $py scripts/experiments/p51_run.py legs                    # tablo 2, çizim bacakları
& $py scripts/experiments/p51_run.py random                  # tablo 2, 300 bacak
& $py scripts/experiments/p51_wave.py                        # tablo 4
& $py -m pytest -q scripts/experiments/test_p51_scale.py
```
