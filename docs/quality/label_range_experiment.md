# Deney: motor yalnızca etiketin aralığında

Tarih: 2026-12-20. Dal `exp/label-range`. Betik: `scripts/experiments/label_range.py`. Kural belgesi, config ve `src/` değişmedi.

## Özet

**Küçük N etiketlerin pivotlarını görünür yapıyor, ama etiketler ancak iç yapı denetimi de kapalıyken bulunuyor.** Oto N'de en sık engel "pivot ölçekte yok"tu; küçük N'de bunun yerini iç yapı denetimi (R-FRC-3) alıyor.

- **En çok etiketi bulan:** b-N1 ve b-N2 başa baş. İkisi de güncel 23 sayımın 19'unu, P31'deki 9 sayımın 5'ini ±2 mumla buluyor. b-N2'nin artısı her kümede bir birebir eşleşme; bedeli 7 kat aday ve yaklaşık 23 kat süre (güncel küme).
- **Normal motorda küçük N yetmiyor:** a-N1 hiçbir sayımı, a-N2 yalnızca birini buluyor (SOL 5m c4, #1).
- **Bulunan etiket çoğunlukla öne çıkmıyor:** b-N1'de güncel 19 sayımın 3'ü #1, 7'si ilk 5'te. Öne geçen neredeyse hep aynı aralıktaki bir zigzag, farkın kaynağı çoğunlukla Fibonacci.
- **Sahte pozitif:** iç yapı açıkken 0/13. Kapalıyken oto N'de 4, b-N1'de 7, b-N2'de 8.

Hepsi pay N ile. Küçük N koşullarında kök üçgen izni açık; bu yüzden a-N1 ve a-N2 c ile, b-N1 ve b-N2 d ile karşılaştırılmalı.

| | Küme | a | b | c | d | a-N1 | b-N1 | a-N2 | b-N2 |
|---|---|---|---|---|---|---|---|---|---|
| İç yapı denetimi | | açık | kapalı | açık | kapalı | açık | kapalı | açık | kapalı |
| Kök üçgen | | – | – | izinli | izinli | izinli | izinli | izinli | izinli |
| N | | oto | oto | oto | oto | 2–5, uzunluktan | 2–5, uzunluktan | 2, 3, 4, 5 | 2, 3, 4, 5 |
| Bulunan, ±2 mum (birebir) | güncel, 23 | 0 | 4 (3) | 0 | 5 (4) | 0 | **19 (17)** | 1 (1) | **19 (18)** |
| | P31, 9 | 0 | 1 (1) | 0 | 1 (1) | 0 | **5 (4)** | 0 | **5 (5)** |
| #1 | güncel | 0 | 2 | 0 | 3 | 0 | 3 | 1 | 2 |
| | P31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| İlk 5 | güncel | 0 | 2 | 0 | 3 | 0 | 7 | 1 | 6 |
| | P31 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| Toplam aday | güncel | 3 | 1452 | 4 | 1469 | 10 | 29.387 | 30 | 203.902 |
| | P31 | 0 | 79 | 0 | 79 | 0 | 8829 | 7 | 80.341 |
| Süre, a'ya oran | güncel | 1 | 1,1 | 1,0 | 1,3 | 1,1 | 6,7 | 27 | 156 |
| | P31 | 1 | 1,0 | 0,9 | 1,1 | 1,8 | 4,4 | 59 | 162 |
| Sahte pozitif | 13 fikstür | 0 | 4 | 0 | 4 | 0 | 7 | 0 | 8 |

**Pay 0** (crypto-chart'ın bugün yaptığı) yalnızca a–d ile ölçüldü: etiketin iki ucu verinin kenarında kalır, R-PIV-1 gereği pivot olamaz ve dört koşulda da 0/32 sayım bulunur. Küçük N bunu değiştirmez; uçların pivot olabilmesi için N kadar pay gerekir.

## Yöntem

- **Etiketler:** güncel kümede 9 dosya, 23 sayım (3'ü iç sayım); P31'de 9 sayım (1'i iç sayım). İki SOL dosyası iki kümede de var, bu yüzden kümeler toplanmadan verildi. Her sayım kendi zaman diliminin mumlarında ölçüldü.
- **Yol:** `POST /analyze` varsayılanları: `recent`, oto N, derinlik 2. crypto-chart alt zaman dilimi verisi göndermediği için burada da yok. Üç sayımda sonuç `run_analysis` ile karşılaştırıldı, aynı çıktı.
- **Alt sınır:** crypto-chart 150 mumdan kısa aralıkta istek göndermiyor. Güncel 23 sayımdan 21'i, P31'deki 9 sayımdan 8'i bu sınırın altında. Deney sınırı uygulamadı.
- **Pay N:** a–d'de kesilen aralığın oto N'inden küçük olmayan en küçük pay (5–18 mum); küçük N koşullarında N'in kendisi (2–5 mum). P31'de üç etiketten sonra yalnızca 0–1 mum var; sağ pay orada eksik kaldı.
- **N1:** N = max(2, ⌊etiketin mum sayısı / 25⌋), en çok 5. Güncel 23 sayımın 16'sında, P31'deki 9 sayımın 7'sinde N = 2 çıkıyor.
- **N2:** N = 2, 3, 4, 5 ayrı ayrı koşuldu, her biri kendi payıyla. Aynı yapıda ve aynı pivotlu sayım bir kez alındı (güncel b-N2'de 553.246 sayımdan 203.902'si kaldı); liste motorun sıralama anahtarıyla yeniden sıralandı. Öteki koşullarda motorun listesi olduğu gibi duruyor: orada pivotları aynı, bacak türleri farklı sayımlar ayrı satırdır. Aynı birleştirme b-N1'e uygulansa güncel kümede ilk 5'te 7 yerine 8 sayım olurdu; #1 sayısı değişmezdi.
- **b, d, b-N1, b-N2:** her bacak doğrulanmış sayıldı. Aralık başına 32 aday sınırı da kaldırıldı.
- **c, d ve küçük N koşulları:** R-TRI-2 yalnızca kökte gevşedi. Üçgenle biten kombo kökte yine yasak (R-CMB-4).

## 1. Oto N'de neden pivot yok?

Oto N (R-PIV-5) 1000 mumda 20–60 pivot hedefler. Bu, 50 mumda 1–3 pivot demektir; bir etiketin ise 4–6 pivotu var. Pay N ile temel ölçekteki pivot sayısı güncel 23 sayımın 14'ünde, P31'deki 9 sayımın 7'sinde etiketin pivot sayısından az. Bu sayımlarda etiketin bulunması baştan mümkün değil.

## 2. Bulunamayanlarda ilk engel

N2'de dört N'den etikete en çok yaklaşanın engeli alındı.

| Engel | Küme | a, c | b | d | a-N1 | b-N1 | a-N2 | b-N2 |
|---|---|---|---|---|---|---|---|---|
| Pivot ölçekte yok | güncel | 19 | 18 | 18 | 6 | 4 | 5 | 4 |
| | P31 | 8 | 8 | 8 | 5 | 4 | 4 | 4 |
| R-FRC-3 (iç yapı doğrulanmadı) | güncel | 3 | – | – | **16** | – | **17** | – |
| | P31 | 1 | – | – | 4 | – | **5** | – |
| Diğer | güncel | 1 (R-ZZ-1) | 1 (R-TRI-2) | 0 | 1 (R-ZZ-1) | 0 | 0 | 0 |
| | P31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Bulunan (±2 mum)** | güncel | 0 | 4 | 5 | 0 | 19 | 1 | 19 |
| | P31 | 0 | 1 | 1 | 0 | 5 | 0 | 5 |

- **R-FRC-3 neden öne çıkıyor:** iç yapıyı doğrulayan ince ölçekler N/2 ve N/4'tür, en az 2 (R-FRC-4). N = 2'de daha ince ölçek kalmıyor, N = 3'te yalnızca 2 var. a-N1'de R-FRC-3'e takılan 20 sayımın (iki küme) 14'ü N = 2'de.
- **a-N2'nin bulduğu tek sayım** SOL 5m c4 (zigzag). N = 4 ve 5'te bulunuyor; N1'in seçtiği N = 3'te R-ZZ-1'e (B bacağı) takılıyor.
- **Hiçbir küçük N koşulunun bulamadığı güncel dört sayım:**
  - ETH 1m c2: 3 ve 4 N = 2'de bile pivot değil.
  - ETH 5m dosyası c3 (3m): 1–4 N = 2'de bile pivot değil.
  - SOL 1m 15:45 c3: ilk pivot eksik.
  - SOL 1m 18:30 c1: son pivot (Y) eksik.
- **P31'deki dört sayımda** yalnızca bir uç eksik: SOL 1m 15:45 c3, AVAX 1h c1, SOL 15m c1 ve SOL 1m 18:30 c1. Son üçünde etiketten sonra 0–1 mum var; son pivot bu veriyle doğrulanamaz.

Pay 0'da bütün sayımlar "pivot ölçekte yok" satırında. Güncel kümede 15'inde iç pivotlar da eksik, 8'inde yalnızca uçlar; P31'de 6 ve 3.

## 3. Oto N'de pivotları görünen sayımlar (pay N)

Sıra: birebir / ±2 mum, parantez içinde toplam aday. Yalnızca bir koşulda bulunan ya da kurala takılan sayımlar.

| Sayım | Yapı | a ve c: engel (bacak) | b | d |
|---|---|---|---|---|
| ETH 5m c1 | diyagonal | R-FRC-3 (3); ayrıca R-FRC-3 (4), R-DIA-3 | 21 / 21 (29) | 21 / 21 (29) |
| ETH 5m c2 | flat | A ölçekte yok | – / 1 (6) | – / 1 (6) |
| SOL 1m 15:45 c2 (iki kümede) | diyagonal | R-FRC-3 (4); ayrıca R-FRC-3 (5), R-DIA-3 | 11 / 11 (64) | 11 / 11 (64) |
| SOL 5m (07 Aralık 05:15'e kadar) c4 | zigzag | R-ZZ-1 (B); ayrıca R-ZZ-1 (C) | 1 / 1 (5) | 1 / 1 (5) |
| XRP 1h c1 | üçgen | R-FRC-3 (A); a'da ayrıca R-TRI-2 | yok (1295), R-TRI-2 | 1 / 1 (1312) |

Öteki sayımların hepsi a–d koşullarında "pivot ölçekte yok":

| Eksik pivot | Güncel | P31 |
|---|---|---|
| Uçlar dışında hepsi | AVAX 1h c1; ETH 1m c1, c2; ETH 5m dosyası c3 (3m); SOL 15m c1; SOL 1m 15:45 c1; SOL 5m c1, c2, c3 (iki dosyada da), c6, c7 | SOL 1m 15:45 c1; SOL 5m c1, c2, c3 |
| İç pivotlar ve son pivot | – | SOL 15m c1 (1–5); SOL 1m 18:30 c1 (X, Y) |
| Yalnızca ilk pivot | ETH 5m dosyası c4 (1m); SOL 1m 15:45 c3; SOL 5m c5 | SOL 1m 15:45 c3 |
| Yalnızca son pivot | SOL 1m 18:30 c1 (Y) | AVAX 1h c1 (C) |

## 4. #1 aday etiket değilse (pay N)

### Küçük N

Bulunan ama #1 olmayan sayımlar. Hepsinde #1 aday etiketle aynı aralığı kaplıyor; yani sıra yalnızca puanla belirleniyor.

| | b-N1 güncel | b-N1 P31 | b-N2 güncel | b-N2 P31 |
|---|---|---|---|---|
| Bulunan, #1 değil | 16 | 5 | 17 | 5 |
| #1 zigzag / flat | 15 / 1 | 5 / 0 | 16 / 1 | 5 / 0 |
| En büyük fark: Fibonacci | 13 | 5 | 14 | 5 |
| En büyük fark: süre | 3 | 0 | 3 | 0 |

- **Fibonacci** farkı diyagonallerde ve üçlü/ikili kombolarda 0,17–0,21; ETH 5m c1 dışında puan farkının neredeyse tamamı. SOL 5m c4 (zigzag) ve XRP 1h c1 (üçgen, yalnızca b-N2) 0,01 farkla geride.
- **Süre** AVAX 1h c1 (+0,08), ETH 5m c2 (+0,14) ve SOL 5m c7'de (+0,06) en büyük bileşen. SOL 5m c7'de Fibonacci payı neredeyse eşit.
- **Diyagonal biçimi** yalnızca ETH 5m c1'de fark yaratıyor (+0,17). Alternasyon hiçbir satırda en büyük bileşen değil.

Etiketin sırası (±2 mum) / toplam aday, güncel küme. İki SOL 5m dosyasındaki c1–c3 aynı pivotlara sahip.

| Sayım | Yapı | N1 | d | b-N1 | b-N2 |
|---|---|---|---|---|---|
| ETH 1m c1 | zigzag | 2 | – | 1 / 30 | 1 / 17 |
| SOL 5m c6 | zigzag | 2 | – | 1 / 6 | 1 / 4 |
| XRP 1h c1 | üçgen | 5 | 1 / 1312 | 1 / 12.374 | 6 / 106.937 |
| AVAX 1h c1 | flat | 2 | – | 3 / 101 | 3 / 57 |
| SOL 5m c2 (iki dosya) | diyagonal | 2 | – | 4 / 28 | 4 / 16 |
| SOL 5m c4 | zigzag | 3 | 1 / 5 | 5 / 630 | 8 / 1160 |
| SOL 5m c7 | itki | 2 | – | 6 / 22 | 4 / 13 |
| SOL 5m c3 (iki dosya) | üçlü kombo | 2 | – | 7 / 39 ve 6 / 39 | 7 / 23 ve 6 / 23 |
| SOL 15m c1 | diyagonal | 2 | – | 13 / 25 | 8 / 14 |
| ETH 5m c2 | flat | 2 | 1 / 6 | 16 / 857 | 16 / 447 |
| SOL 5m c1 (iki dosya) | diyagonal | 2 | – | 24 / 223 | 17 / 118 |
| ETH 5m c4 (1m) | diyagonal | 4 | – | 154 / 3331 | 377 / 6628 |
| SOL 5m c5 | WXY | 3 | – | 159 / 1143 | 668 / 4457 |
| SOL 1m 15:45 c1 | diyagonal | 2 | – | 201 / 1833 | 121 / 1007 |
| SOL 1m 15:45 c2 | diyagonal | 5 | 11 / 64 | 446 / 6041 | 1653 / 72.208 |
| ETH 5m c1 | diyagonal | 4 | 21 / 29 | 839 / 1852 | 1179 / 3743 |

### Oto N

Puan farkı = #1 − etiket, ağırlıklı bileşenler. Etiketi bulunmayan satırlarda etiketin puanı, bacakları doğrulanmış varsayılarak hesaplandı.

| Sayım | Koşul | #1 | Puan: #1 / etiket | Fib | Alternasyon | Süre | Diyagonal biçimi | Öne geçme nedeni |
|---|---|---|---|---|---|---|---|---|
| ETH 5m c1 | b, d | zigzag, aynı aralık | 0,845 / 0,490 | +0,196 | 0 | −0,007 | +0,167 | Fibonacci, sonra diyagonal biçimi |
| SOL 1m 15:45 c2 (iki kümede) | b, d | zigzag, aynı aralık | 0,758 / 0,650 | +0,093 | 0 | +0,015 | 0 | Fibonacci |
| ETH 5m c4 (1m) | b, d | zigzag, 43 mum kısa | 0,871 / 0,654 | +0,206 | 0 | +0,011 | 0 | Etiket bulunmadı |
| SOL 1m 15:45 c3 (iki kümede) | b, d | zigzag, 36 mum kısa | 0,821 / 0,658 | +0,158 | 0 | +0,004 | 0 | Etiket bulunmadı |
| SOL 5m c5 | b, d | zigzag, 42 mum kısa | 0,769 / 0,633 | +0,116 | 0 | +0,019 | 0 | Etiket bulunmadı |
| XRP 1h c1 | a, c | diyagonal, aynı aralık | 0,653 / 0,853 | −0,192 | 0 | −0,007 | 0 | Etiket bulunmadı, puanı daha yüksek |
| XRP 1h c1 | b | flat, aynı aralık | 0,804 / 0,853 | +0,016 | 0 | −0,065 | 0 | Etiket bulunmadı, puanı daha yüksek |

- a ve c koşullarında XRP dışında hiçbir sayımda #1 aday yok; motor o aralıklarda geçerli sayım bulmuyor.
- Alternasyon hiçbir satırda fark yaratmıyor: yalnızca itkide puanlanıyor ve bu satırlarda itki yok.

Pay 0'da #1 aday hep etiketten kısa, çünkü uçlar pivot değil:

| Küme | a, c | b, d |
|---|---|---|
| Güncel | 1 flat | 3 flat, 2 zigzag, 1 ikili zigzag |
| P31 | yok | 1 flat, 1 zigzag |

## 5. Aday sayısı ve süre

| Güncel küme, 23 sayım | a | d | a-N1 | b-N1 | a-N2 | b-N2 |
|---|---|---|---|---|---|---|
| Aday | 3 | 1469 | 10 | 29.387 | 30 | 203.902 |
| Aday, a'ya oran | 1 | 490 | 3 | 9800 | 10 | 68.000 |
| Toplam süre (sn) | 2,3 | 2,9 | 2,6 | 15,5 | 62 | 359 |
| En yavaş sayım (sn) | 0,7 | 1,1 | 1,5 | 7,6 | 54 | 177 |
| Ortanca (sn) | 0,02 | 0,02 | 0,003 | 0,03 | 0,01 | 0,09 |

P31'de a hiç aday vermediği için aday oranı tanımsız; sayılar özet tablosunda. Bütün koşu (256 iş, 6 süreç) 3 dakika sürdü.

- **Süreyi iki uzun etiket belirliyor:** SOL 1m 15:45 c2 (166 mum) ve XRP 1h c1 (246 mum). b-N2 süresinin %89'u bu ikisinde.
- **SOL 1m 15:45 c2'de eşit fitiller var:** N = 2'de 192 ayrı pivot dizisi (R-PIV-2) çıkıyor ve motor her birini baştan arıyor. a-N2'deki 54 saniyenin nedeni bu.
- **b ve d koşullarının süreleri motorunkinden kısa.** Betik bu koşullarda aynı gruplamayı eşit fitil dizileri arasında bir kez değerlendiriyor. Altı analizde bu kısaltma olmadan da koşuldu; sayımlar, puanlar ve sıralama birebir aynı. Kısaltma olmadan SOL 1m 15:45 c2 N = 4'te 36 sn sürdü (kısaltmayla 5 sn), N = 2'de 9 dakikada bitmedi (kısaltmayla yaklaşık 90 sn).

## 6. Sahte pozitif

`tests/` altındaki fikstürlerden, yasak yapısı tanımlı 13 örnek; üçü geçersiz üçgen. Fiyatlar mum serisine çevrildi. Sahte pozitif: fikstürün aralığında yasak yapının bulunması.

| Fikstür | Yasak yapı | a, c, a-N1, a-N2 | b, d | b-N1 | b-N2 |
|---|---|---|---|---|---|
| `w2_exceeds_w1_start_forbids_motive` | itki, diyagonal | yok | itki | itki, diyagonal | itki, diyagonal |
| `bearish_expanded_flat_forbids_zigzag` | itki, zigzag | yok | zigzag | itki, zigzag | itki, zigzag |
| 1. dalgası 3'lü (`test_fractal_verification`) | itki, diyagonal | yok | itki, diyagonal | itki, diyagonal | itki, diyagonal |
| 1. dalgası 3'lü (`test_parser_recursive`) | itki | yok | itki | itki | itki |
| `overlapping_w4_diagonal_not_impulse` | itki | yok | yok | itki | itki |
| `w3_shortest_forbids_motive` | itki, diyagonal | yok | yok | itki | itki |
| Paralel üçgen | üçgen | yok | yok | üçgen | üçgen |
| İç içe etiket d3 (R-DIA-7) | diyagonal | yok | yok | yok | diyagonal |
| Öteki beş fikstür | çeşitli | yok | yok | yok | yok |
| **Toplam** | | **0/13** | **4/13** | **7/13** | **8/13** |

- b-N1 ve b-N2'nin eklediği yanlışlar fikstürün kendi pivotlarında değil, küçük N'in açtığı iç pivotlarda kurulan sayımlar.
- Genişleyen üçgen ve E'si C'yi geçen üçgen her koşulda reddedildi. Paralel üçgenin kendi pivotlarıyla sayımı da her koşulda reddedildi.
- Kontrol: iki geçerli üçgen kök izni olan altı koşulda bulundu, a ve b'de bulunmadı. Beklenen yapısı olan öteki dört golden fikstür bütün koşullarda bulundu.
- Küçük N koşullarında fikstür de etiket gibi kendi aralığı + N mumla kesildi; a–d'de iki yanda 40 mum pay var.
