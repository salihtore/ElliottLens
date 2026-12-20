# Deney: yukarıdan aşağıya pivot yöntemi

Tarih: 2026-12-20. Dal `exp/top-down-pivots`. Betik: `scripts/experiments/top_down_pivots.py`. Kural belgesi, config ve `src/` değişmedi.

## Özet

**Yukarıdan aşağıya yöntem sorunu düzeltmiyor.** Etiket pivotlarının çoğu bugünkü ölçeklerde zaten var. T1 ve T2 normal denetimde, A gibi, hiçbir etiketi bulmuyor.

| | Küme | A | T1 (ZigZag) | T2 (belirginlik) |
|---|---|---|---|---|
| Kapsama, aynı mum (±1 mum) | güncel, 102 pivot | 98 (99) | 98 (99) | 100 (101) |
| | P31, 50 pivot | 46 (46) | 49 (49) | 49 (49) |
| Bütün pivotları tek seviyede olan sayım | güncel, 19 sayım | 16 | 16 | 17 |
| | P31, 9 sayım | 5 | 8 | 8 |
| Motor buldu, normal denetim (#1 / ilk 5) | ikisi de | 0 / 0 | 0 / 0 | 0 / 0 |
| Motor buldu, iç yapı kapalı (#1 / ilk 5) | ikisi de | 0 / 0 | 0 / 0 | 0 / 0 |
| Aday oranı, normal denetim | güncel / P31 | 1 / 1 | 0,40 / 0,61 | 1,29 / 3,84 |
| Aday oranı, iç yapı kapalı | güncel / P31 | 1 / 1 | 3,7 / 25 | 4,1 / 26 |
| Süre, dosya başına (CPU sn, normal denetim) | güncel / P31 | 2,4 / 0,5 | 13,6 / 13,9 | 10,7 / 11,9 |
| Sahte pozitif, normal / iç yapı kapalı | 10 fikstür | 0 / 4 | 0 / 6 | 0 / 6 |

- **T'nin kapsama kazancı çoğunlukla veri sonundan geliyor.** P31'de kazanılan üç pivot son iki mumda. A bir pivot için sonrasında en az 2 mum ister; T son açık salınımın ucunu da pivot sayar. T'nin bu pivotları yeni mumla yer değiştirebilir.
- **Aynı yoğunlukta T, A'dan iyi değil.** A'nın en ince ölçeği mumların %22'sini pivot yapıp etiket pivotlarının %96'sını buluyor. T1 aynı %96 için %34'e çıkıyor.
- **Motorun etiketi bulmasını iki ayrı şey engelliyor.** Etiketlerin çoğu verinin ortasında bitiyor, `recent` ise yalnızca son iki pivotta biten sayımı arıyor. Ulaşılabilen etiketler de iç yapı denetiminde eleniyor (tek istisna XRP'nin kök üçgeni, R-TRI-2).

## Yöntem

- **Etiketler:** güncel kümede 8 dosya, 19 sayım; P31'de 5 dosya, 9 sayım. İki dosyanın mumları iki kümede aynı, bu yüzden kümeler toplanmadı. `XRPUSDT_1h` etiketi deney sürerken `data/labels`'a eklendi ve sonuçlara dahil.
- **A:** oto N ile 4N, 2N, N, N/2, N/4.
- **T1 ve T2:** 7 seviye. Eşik, toplam fiyat aralığının %25'inden başlayıp her seviyede yarıya iniyor (son seviye %0,39). T2'de bu, aralık / 2^k için k = 2…8 demek; iki yöntem aynı eşiklerle karşılaştırıldı.
- **Veri kenarı:** iki T yönteminde de kenardaki açık salınımın ucu pivottur.
- **Alt zaman dilimi:** üç koşulda da A'nınki kullanıldı. Fark yalnızca etiketin kendi zaman dilimindeki pivotlardan geliyor.
- **İç yapı kapalı:** her bacak doğrulanmış sayıldı, yalnızca fiyat kuralları kaldı. Aralık başına 32 aday sınırı da kaldırıldı (A dahil).

**Sınırlar**
- 45'ten çok pivotlu T seviyelerinde sayım aranmadı; bunlar yalnızca bacak doğrulamada kullanıldı. 5m ve 15m etiketlerin çoğu bu yoğun seviyelerde duruyor.
- 132 analizin 10'u 60 saniyeyi aştı, hepsi iki SOL 1m dosyasında (eşit fitil varyantları). Bunlar en çok 25 pivotlu seviyelerle yeniden koşuldu. T süreleri ve aday sayıları bu yüzden alt sınırdır.
- T2'nin normal denetimdeki aday fazlası tek dosyadan geliyor: SOL 1m 15:45'te 72 aday. T1 aynı dosyada zaman aşımına uğradığı için iki oran doğrudan karşılaştırılamaz.
- İç sayımlar motorda yalnızca kök sayım olarak arandı, üst sayımın ağacı içinde aranmadı.

## 1. Kapsama

`LBL-PIVOT-SCALE` uyarısı alan pivotlar:

| Küme | Uyarılı | A | T1 aynı (±1) | T2 aynı (±1) |
|---|---|---|---|---|
| Güncel | 4 | 0 (±1: 1) | 0 (1) | 2 (3) |
| P31 | 4 | 0 (±1: 0) | 3 (3) | 3 (3) |

- Güncel kümede T2'nin kazandığı iki pivot ETH 1m c2'nin 3. ve 4. pivotu.
- SOL 1m 15:45 c3'ün başlangıcı (17:31, H) hiçbir yöntemde pivot değil.
- SOL 1m 18:30 c1'in Y ucu P31'de veri sonu olduğu için T'de var. Güncel dosyada veri uzadı ve aynı uç üç yöntemde de pivot değil.

Seviye seviye (kabadan inceye). Hücre: pivot olan mum % / bulunan etiket pivotu % / tam bulunan sayım.

| Küme | Yöntem | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Güncel | A | 1/26/1 | 3/41/2 | 5/52/3 | 13/83/12 | 22/96/16 | | |
| | T1 | 2/32/1 | 6/43/4 | 15/60/6 | 29/86/13 | 34/96/16 | 34/96/16 | 34/96/16 |
| | T2 | 2/32/1 | 6/45/4 | 16/62/7 | 32/88/14 | 39/98/17 | 39/98/17 | 39/98/17 |
| P31 | A | 1/12/0 | 3/30/0 | 5/52/1 | 11/82/4 | 20/92/5 | | |
| | T1 | 4/52/3 | 9/58/4 | 18/64/4 | 30/90/7 | 34/98/8 | 35/98/8 | 35/98/8 |
| | T2 | 4/52/3 | 9/58/4 | 20/64/4 | 33/90/7 | 39/98/8 | 39/98/8 | 39/98/8 |

T1 ve T2 ilk iki seviyede neredeyse aynı pivotları veriyor. 5. seviyeden sonra ikisi de pek yeni pivot eklemiyor.

## 2. Motor etiketi buluyor mu?

Ulaşılabilir: bütün pivotları sayım aranan tek bir seviyede olan ve o seviyenin son iki pivotundan birinde biten sayım (eşit fitiller tek pivot sayılır).

| Küme | | A | T1 | T2 |
|---|---|---|---|---|
| Güncel (19) | Ulaşılabilir | 2 | 2 | 2 |
| | Normal denetim, `full` ve `recent` | 0 | 0 | 0 |
| | İç yapı kapalı, `full` | 0 | 0 | 0 |
| | İç yapı kapalı, `recent`: birebir / ±2 mum | 1 / 1 | 1 / 2 | 1 / 2 |
| P31 (9) | Ulaşılabilir | 1 | 3 | 3 |
| | Normal denetim, `full` ve `recent` | 0 | 0 | 0 |
| | İç yapı kapalı, `full` | 0 | 0 | 0 |
| | İç yapı kapalı, `recent`: birebir / ±2 mum | 1 / 1 | 3 / 4 | 3 / 4 |

Güncel kümede ulaşılabilen iki sayımdan XRP 1h c1 hiçbir koşulda bulunmuyor: etiket kök üçgen, motor konumu bilinmeyen kökte üçgene izin vermiyor (R-TRI-2). Ulaşılabilen öteki sayımların hepsi iç yapı kapatılınca bulunuyor.

İç yapı kapalıyken sıralar (`recent`, birebir / ±2 mum):

| Sayım | Küme | A | T1 | T2 |
|---|---|---|---|---|
| SOL 1m 15:45 c2 | ikisi de | 11 / 11 | 385 / 385 | 385 / 385 |
| SOL 1m 15:45 c3 | ikisi de | yok | yok / 551 | yok / 551 |
| AVAX 1h c1 | P31 | yok | 35175 / 35175 | 38262 / 38262 |
| SOL 1m 18:30 c1 | P31 | yok | 4614 / 4597 | 1507 / 1503 |

## 3. Aday sayısı ve yapı dağılımı

`full` + `recent` toplamı.

| Küme | Denetim | Yöntem | Aday | Dosya başına | A'ya oran | En sık yapılar |
|---|---|---|---|---|---|---|
| Güncel | normal | A | 77 | 10 | 1 | flat %36, zigzag %36, diyagonal %13 |
| | | T1 | 31 | 4 | 0,40 | flat %55, zigzag %32, diyagonal %13 |
| | | T2 | 99 | 12 | 1,29 | diyagonal %77, flat %13, zigzag %10 |
| | iç yapı kapalı | A | 36.311 | 4.539 | 1 | üçlü kombo %54, üçlü zigzag %14, ikili kombo %10 |
| | | T1 | 135.594 | 16.949 | 3,7 | üçlü kombo %60, üçlü zigzag %15, itki %11 |
| | | T2 | 148.164 | 18.521 | 4,1 | üçlü kombo %60, üçlü zigzag %15, itki %12 |
| P31 | normal | A | 31 | 6 | 1 | flat %45, zigzag %42, itki %13 |
| | | T1 | 19 | 4 | 0,61 | flat %84, zigzag %16 |
| | | T2 | 119 | 24 | 3,84 | diyagonal %61, flat %31, zigzag %8 |
| | iç yapı kapalı | A | 3.185 | 637 | 1 | üçlü kombo %46, ikili kombo %17, üçlü zigzag %11 |
| | | T1 | 79.871 | 15.974 | 25 | üçlü kombo %57, üçlü zigzag %14, itki %11 |
| | | T2 | 82.527 | 16.505 | 26 | üçlü kombo %58, üçlü zigzag %14, itki %11 |

## 4. Süre

`full` + `recent`, dosya başına ortalama (en yavaş dosya), CPU saniyesi. Altı analiz aynı anda koştu.

| Küme | Denetim | A | T1 | T2 |
|---|---|---|---|---|
| Güncel | normal | 2,4 (11,5) | 13,6 (52,9) | 10,7 (43,4) |
| | iç yapı kapalı | 3,5 (15,2) | 14,3 (43,5) | 15,4 (51,1) |
| P31 | normal | 0,5 (1,5) | 13,9 (31,5) | 11,9 (43,4) |
| | iç yapı kapalı | 0,6 (1,9) | 17,0 (29,5) | 14,2 (34,7) |

## 5. Sahte pozitif

`tests/` altındaki fikstürlerden, yasak yapısı tanımlı 10 örnek. Fiyatlar mum serisine çevrildi. Sahte pozitif: fikstürün aralığında yasak yapının bulunması.

| Fikstür | Yasak yapı | Normal (A, T1, T2) | İç yapı kapalı: A | T1 ve T2 |
|---|---|---|---|---|
| `overlapping_w4_diagonal_not_impulse` | itki | yok | yok | itki |
| `w2_exceeds_w1_start_forbids_motive` | itki, diyagonal | yok | itki | itki, diyagonal |
| `w3_shortest_forbids_motive` | itki, diyagonal | yok | yok | itki |
| `bearish_expanded_flat_forbids_zigzag` | itki, zigzag | yok | zigzag | itki, zigzag |
| 1. dalgası 3'lü olan iki örnek (`test_fractal_verification`, `test_parser_recursive`) | itki (ilkinde diyagonal da) | yok | ikisinde de itki | ikisinde de itki |
| `converging_triangle_wave4` | itki | yok | yok | yok |
| `too_few_pivots_uncertain_fallback` ve API'nin iki bacaklı örneği | bütün itkisel yapılar (ilkinde flat ve zigzag da) | yok | yok | yok |
| Nested `d3` (R-DIA-7) | diyagonal | yok | yok | yok |
| **Toplam** | | **0/10** | **4/10** | **6/10** |

Kontrol: beklenen yapısı olan 6 fikstürün 5'inde üç yöntem de o yapıyı buldu. Bulunamayan, 4. dalga konumu isteyen üçgen; motor konumu bilinmeyen kökte üçgene izin vermiyor (R-TRI-2).
