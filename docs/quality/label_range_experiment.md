# Deney: motor yalnızca etiketin aralığında

Tarih: 2026-12-20. Dal `exp/label-range`. Betik: `scripts/experiments/label_range.py`. Kural belgesi, config ve `src/` değişmedi.

## Özet

**Aralık analizi etiketlerin çoğunu bulamıyor, çünkü oto N kısa aralıkta etiketin pivotlarını görmüyor.** İç yapı denetimini kapatmak ve kökte üçgene izin vermek, pivotları görünen birkaç sayımda işe yarıyor.

crypto-chart'ın aralık analizinde pay yoktur. Bu yüzden iki pay ölçüldü:

- **Pay 0:** crypto-chart'ın bugün yaptığı. Etiketin ilk ve son pivotu verinin kenarında kalır ve R-PIV-1 gereği pivot olamaz. **Dört koşulda da 0/32 sayım bulundu.**
- **Pay N:** iki uç pivot olabilsin diye eklenen en küçük pay (5–18 mum). Sonuçları aşağıda.

| Pay N | Küme | a) Normal | b) İç yapı kapalı | c) a + kök üçgen | d) b + kök üçgen |
|---|---|---|---|---|---|
| Bulunan, ±2 mum (birebir) | güncel, 23 | 0 | 4 (3) | 0 | 5 (4) |
| | P31, 9 | 0 | 1 (1) | 0 | 1 (1) |
| #1 | güncel | 0 | 2 | 0 | 3 |
| | P31 | 0 | 0 | 0 | 0 |
| İlk 5 | güncel | 0 | 2 | 0 | 3 |
| | P31 | 0 | 0 | 0 | 0 |
| Toplam aday | güncel / P31 | 3 / 0 | 1452 / 79 | 4 / 0 | 1469 / 79 |
| Sahte pozitif | 13 fikstür | 0 | 4 | 0 | 4 |

- **En sık engel:** pivotlar ölçekte yok. Pay N ile normal motorda 32 sayımın 27'si burada takılıyor. Kalan beşinden dördü iç yapıda (R-FRC-3), biri bacak türünde (R-ZZ-1) takılıyor.
- **Puan farkının en sık kaynağı:** Fibonacci. Bulunan ama #1 olmayan sayımların hepsinde (güncel 2, P31 1) öne geçen bir zigzag ve en büyük fark Fibonacci'den geliyor.
- **Fiyat kuralı engel değil:** 32 sayımın hiçbirinde fiyat kuralı ihlali yok.

## Yöntem

- **Etiketler:** güncel kümede 9 dosya, 23 sayım (3'ü iç sayım); P31'de 9 sayım (1'i iç sayım). İki SOL dosyası iki kümede de var, bu yüzden kümeler toplanmadan verildi. Her sayım kendi zaman diliminin mumlarında ölçüldü.
- **Yol:** `POST /analyze` varsayılanları: `recent`, oto N, derinlik 2. crypto-chart alt zaman dilimi verisi göndermediği için burada da yok. Üç sayımda sonuç `run_analysis` ile karşılaştırıldı, aynı çıktı.
- **Alt sınır:** crypto-chart 150 mumdan kısa aralıkta istek göndermiyor. Güncel 23 sayımdan 21'i, P31'deki 9 sayımdan 8'i bu sınırın altında. Deney sınırı uygulamadı.
- **Pay N:** kesilen aralığın oto N'inden küçük olmayan en küçük pay. P31'de üç etiketten sonra yalnızca 0–1 mum var; sağ pay orada eksik kaldı.
- **b ve d:** her bacak doğrulanmış sayıldı. Aralık başına 32 aday sınırı da kaldırıldı.
- **c ve d:** R-TRI-2 yalnızca kökte gevşedi. Üçgenle biten kombo kökte yine yasak (R-CMB-4).

## 1. Neden pivot yok?

Oto N (R-PIV-5) 1000 mumda 20–60 pivot hedefler. Bu, 50 mumda 1–3 pivot demektir; bir etiketin ise 4–6 pivotu var. Pay N ile temel ölçekteki pivot sayısı güncel 23 sayımın 14'ünde, P31'deki 9 sayımın 7'sinde etiketin pivot sayısından az. Bu sayımlarda etiketin bulunması baştan mümkün değil.

## 2. Bulunamayanlarda ilk engel

| Engel | Güncel a, c | Güncel b | Güncel d | P31 a, c | P31 b, d |
|---|---|---|---|---|---|
| Pivot ölçekte yok: iç pivotlar | 15 | 14 | 14 | 6 | 6 |
| Pivot ölçekte yok: yalnızca uç | 4 | 4 | 4 | 2 | 2 |
| R-FRC-3 (iç yapı doğrulanmadı) | 3 | – | – | 1 | – |
| R-ZZ-1 (bacak türü tutmuyor) | 1 | – | – | 0 | – |
| R-TRI-2 (kök üçgen) | 0 | 1 | 0 | 0 | 0 |
| **Bulunan (±2 mum)** | 0 | 4 | 5 | 0 | 1 |

Pay 0'da bütün sayımlar "pivot ölçekte yok" satırında. Güncel kümede 15'inde iç pivotlar da eksik, 8'inde yalnızca uçlar; P31'de 6 ve 3.

## 3. Pivotları görünen sayımlar (pay N)

Sıra: birebir / ±2 mum, parantez içinde toplam aday. Yalnızca bir koşulda bulunan ya da kurala takılan sayımlar.

| Sayım | Yapı | a ve c: engel (bacak) | b | d |
|---|---|---|---|---|
| ETH 5m c1 | diyagonal | R-FRC-3 (3); ayrıca R-FRC-3 (4), R-DIA-3 | 21 / 21 (29) | 21 / 21 (29) |
| ETH 5m c2 | flat | A ölçekte yok | – / 1 (6) | – / 1 (6) |
| SOL 1m 15:45 c2 (iki kümede) | diyagonal | R-FRC-3 (4); ayrıca R-FRC-3 (5), R-DIA-3 | 11 / 11 (64) | 11 / 11 (64) |
| SOL 5m (07 Aralık 05:15'e kadar) c4 | zigzag | R-ZZ-1 (B); ayrıca R-ZZ-1 (C) | 1 / 1 (5) | 1 / 1 (5) |
| XRP 1h c1 | üçgen | R-FRC-3 (A); a'da ayrıca R-TRI-2 | yok (1295), R-TRI-2 | 1 / 1 (1312) |

Öteki sayımların hepsi dört koşulda da "pivot ölçekte yok":

| Eksik pivot | Güncel | P31 |
|---|---|---|
| Uçlar dışında hepsi | AVAX 1h c1; ETH 1m c1, c2; ETH 5m dosyası c3 (3m); SOL 15m c1; SOL 1m 15:45 c1; SOL 5m c1, c2, c3 (iki dosyada da), c6, c7 | SOL 1m 15:45 c1; SOL 5m c1, c2, c3 |
| İç pivotlar ve son pivot | – | SOL 15m c1 (1–5); SOL 1m 18:30 c1 (X, Y) |
| Yalnızca ilk pivot | ETH 5m dosyası c4 (1m); SOL 1m 15:45 c3; SOL 5m c5 | SOL 1m 15:45 c3 |
| Yalnızca son pivot | SOL 1m 18:30 c1 (Y) | AVAX 1h c1 (C) |

## 4. #1 aday etiket değilse (pay N)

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

## 5. Süre

Bütün deney (256 analiz) 10 saniye sürdü. En yavaş tek analiz 0,6 CPU sn (XRP 1h, b ve d). Ötekilerin çoğu 0,05 saniyenin altında; saat çözünürlüğü daha ince bir karşılaştırmaya yetmiyor.

## 6. Sahte pozitif

`tests/` altındaki fikstürlerden, yasak yapısı tanımlı 13 örnek; üçü geçersiz üçgen. Fiyatlar mum serisine çevrildi. Sahte pozitif: fikstürün aralığında yasak yapının bulunması.

| Fikstür | Yasak yapı | a, c | b, d |
|---|---|---|---|
| `w2_exceeds_w1_start_forbids_motive` | itki, diyagonal | yok | itki |
| `bearish_expanded_flat_forbids_zigzag` | itki, zigzag | yok | zigzag |
| 1. dalgası 3'lü (`test_fractal_verification`) | itki, diyagonal | yok | itki, diyagonal |
| 1. dalgası 3'lü (`test_parser_recursive`) | itki | yok | itki |
| Geçersiz üçgenler: genişleyen, paralel, E'si C'yi geçen | üçgen | yok | yok |
| Öteki altı fikstür | çeşitli | yok | yok |
| **Toplam** | | **0/13** | **4/13** |

- Kök üçgen izni (c ve d) yeni sahte pozitif eklemedi; üç geçersiz üçgen yine reddedildi.
- Kontrol: iki geçerli üçgen yalnızca c ve d'de bulundu. Beklenen yapısı olan öteki dört golden fikstür dört koşulda da bulundu.
