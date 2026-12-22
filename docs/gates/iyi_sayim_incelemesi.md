# Motor iyi bir sayımı nasıl buldu? (SOLUSDT 1h, Flat, #5)

Tarih: 2026-12-22. Dal: `exp/good-count-trace`. Yalnızca inceleme: ürün kodu, kural belgesi ve ROADMAP değişmedi. Bütün saatler UTC+3.

## Kısa cevap
- **Sayım birebir yeniden üretildi:** N=9, 7 geçerli sayım, #5 Flat, puan 0,826.
- **Nasıl buldu:** Motor grafiğe üç büyüteçle bakıyor (N, 2N, 4N). Bu sayım yalnızca 16, 17 ve 18 büyüklüğünde okunuyor. N=9 olduğu için 2N = 18 tam sınırda denk geldi.
- **Neden 5. sırada:** Sıralama önce en uzun sayımı öne alıyor, puana sonra bakıyor. Öndeki dört sayımın hepsi "geçici bitişli". Geçici bitişliler arkaya alınsa bu sayım **1.** olurdu.
- **Aralık analizi bugün bulamıyor:** N en çok 5 olduğu için 5, 10 ve 20'ye bakıyor, 16–18'i atlıyor. N = 4, 8 ya da 9 zorlanınca **1. sırada** buluyor.
- **Genelleme zayıf:** Bütün çizimleri bulan tek bir N yok. Büyük N tek başına çözüm değil.

## Veri
| Dosya (`data/iyi_sayim`, git dışı) | Mum | Son mumun açılışı | sha256 |
| --- | --- | --- | --- |
| `SOLUSDT_1h.json` | 1225 | 22.12 03:00 | `82e58d99…` |
| `SOLUSDT_15m.json` | 1735 | 22.12 04:30 | `74ed9592…` |
| `SOLUSDT_5m.json` | 5205 | 22.12 04:40 | `9be06d6c…` |

Canlı Elliott 1000 mum istiyor ve kapanmamış son mumu göndermiyor; burada 999 mum kullanıldı. Gerçek oturumun kaç mum tuttuğu bilinmiyor. 990 ile 1020 mum arasında denenen dokuz pencerede de N, sayım adedi, sıra ve puan aynı çıktı.

## 1. Nasıl buldu

### Kesin noktalar
| Nokta | Saat | Fiyat | | C'nin içi | Saat | Fiyat |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 5 Ara 02:00 | 52,00 | | ((i)) | 17 Ara 20:00 | 58,65 |
| A | 9 Ara 17:00 | 63,27 | | ((ii)) | 18 Ara 16:00 | 54,66 |
| B | 16 Ara 21:00 | 52,97 | | ((iii)) | 19 Ara 18:00 | 60,69 |
| C | 20 Ara 16:00 | 61,58 | | ((iv)) | 20 Ara 06:00 | 58,89 |

### N=9 nasıl seçildi
Kural (R-PIV-5): 1000 mumda 20–60 dönüş noktası veren en küçük N. N=8 fazla nokta veriyor (64), N=9 ilk uygun değer (53).

### İç yapılar
| Bacak | Gereken | Bulunan | Ölçek |
| --- | --- | --- | --- |
| A | 3 parça | 3 parça: 52,00 → 63,00 → 58,58 → 63,27 | 18 |
| B | 3 parça | 3 parça: 63,27 → 55,96 → 58,71 → 52,97 | 18 |
| C | 5 parça | 5 dalgalı itki | 18 |

A ve B "biçimce 3 parça" olduğu için kabul edildi (R-FRC-2). Bu küçük parçaların kendi içleri doğrulanmış değil.

### Neden tam 16–18
| Ölçek | A'nın parçası | B'nin parçası | C'nin parçası | Sonuç |
| --- | --- | --- | --- | --- |
| 12–15 | 3 | 5–9 (fazla kırık) | 5 | B doğrulanamıyor |
| **16–18** | **3** | **3** | **5** | **Flat bulunuyor** |
| 19–24 | 3 | 3 | 3 | C 5'li görünmüyor |

19'dan itibaren C'nin ((iii))–((iv)) dönüşü kayboluyor: 58,89 dibi yalnızca 19 mum sonra aşılıyor.

### Geçtiği kurallar
| Kural | Ölçü | Durum |
| --- | --- | --- |
| B, A'nın en az 0,786'sını geri alır (R-FLT-2) | 0,914 | Rahat |
| 2. dalga başlangıcı geçmez (R-IMP-1) | 54,66 > 52,97 | Rahat |
| 3. dalga en kısa olamaz (R-IMP-2) | 5,68 / 6,03 / 2,69 | Rahat |
| 4. dalga 1. dalganın bölgesine girmez (R-IMP-3) | 58,89 ile 58,65; fark 0,24 | **Kıl payı** |
| Dönüşün ölçekte görünmesi (R-PIV-1) | 18 var, 19 yok | **Kıl payı** |
| Dönüşün anlamlı büyüklükte olması (R-PIV-4) | en küçüğü 1,80; sınır 1,08 | Rahat |

C, A'nın tepesini geçmiyor (61,58 < 63,27). Kurallar buna izin veriyor.

## 2. Neden 5. sırada
| | #1 Zigzag | #2 Zigzag | #3 Flat | #4 Diyagonal | **#5 Flat** |
| --- | --- | --- | --- | --- | --- |
| Başlangıç | 11 Kas 20:00 | 13 Kas 16:00 | 26 Kas 03:00 | 1 Ara 15:00 | **5 Ara 02:00** |
| Bitiş | 20 Ara 06:00 | 20 Ara 06:00 | 20 Ara 06:00 | 20 Ara 06:00 | **20 Ara 16:00** |
| Kapsam (saat) | 922 | 878 | 579 | 447 | **374** |
| Puan | 0,828 | 0,841 | 0,378 | 0,631 | **0,826** |
| – Fibonacci | 0,921 | 0,959 | 0,234 | 0,500 | **1,000** |
| – Almaşma | 0,500 | 0,500 | 0,500 | 0,500 | **0,500** |
| – Süre | 0,918 | 0,899 | 0,500 | 0,788 | **0,706** |
| – Diyagonal biçimi | 1,000 | 1,000 | 1,000 | 1,000 | **1,000** |
| Ceza çarpanı | yok | yok | 0,8 | yok | **yok** |
| Geçici bitiş | evet | evet | evet | evet | **hayır** |
| Geçersizlik | 85,85 | 82,38 | 74,25 | 74,25 | **52,00** |
| Dalga uçları gerçek dip/tepe mi | hayır | hayır | hayır | hayır | **evet** |

- **Sırayı kapsam belirliyor** (R-DEC-6). Puanı 0,378 olan #3 bu yüzden #5'in önünde.
- **#5'in puanı çok şey söylemiyor.** Almaşma ve diyagonal bileşenleri bu yapıda ayırt etmiyor. Fibonacci de otomatik 1,000: düzenli flatta kısa C'nin puanı düşürülmüyor (G-FLT-1).
- **#1–#4 aynı zayıf parçaya dayanıyor:** 1 Aralık'tan 20 Aralık'a inen bir diyagonal. İlk dalgası 58,58'de bitiyor, oysa içinde 52,00 dibi var. Kural buna izin veriyor (R-MEAS-2), ama göze doğal gelmiyor.

| Sıralama denemesi | Yeni sıra |
| --- | --- |
| Bugün | 1, 2, 3, 4, **5**, 6, 7 |
| Geçici bitişliler arkaya | **5**, 6, 7, 1, 2, 3, 4 |
| Uçları gerçek dip/tepe olanlar öne | **5**, 6, 1, 2, 3, 4, 7 |

## 3. Aralık analizi aynısını buluyor mu
Seçim 0 → C, 375 mum, iki yanda 20 pay. "1/3" = 3 sayımlık ana listede 1. sırada. Bulunamadığı hiçbir durumda "doğrulanamadı" listesinin ilk 10'unda da yok.

| N | Baktığı ölçekler | Alt mumsuz | 15m ile | 5m ile | Engel |
| --- | --- | --- | --- | --- | --- |
| **5 (bugünkü)** | 5, 10, 20 | yok | yok | yok | 20'de C, 5 değil 3 parça görünüyor |
| 6 | 6, 12, 24 | yok | yok | yok | 12'de B doğrulanamıyor |
| 7 | 7, 14, 28 | yok | yok | yok | 14'te B doğrulanamıyor |
| **8** | 8, **16**, 32 | **1/4** | **1/5** | **1/4** | – |
| **9** | 9, **18**, 36 | **1/3** | **1/5** | **1/3** | – |
| 10 | 10, 20, 40 | yok | yok | yok | 20'de C 3 parça |

N=4 de buluyor (4 × 4 = 16): 1/4, 1/6, 1/4. Yani mesele N'nin büyüklüğü değil, 16–18 ölçeğine denk gelmesi. Alt mumlar sonucu değiştirmiyor.

## 4. Diğer çizimlerde durum
Tekrarlar çıkarılınca 21 farklı çizim var. 6'sı 20 mumdan kısa olduğu için aralık analizi onları kabul etmiyor. Kalan 15'i N = 2…12 ile denendi.

"Ana" = geçerli sayımlar; "D" = "iç yapısı doğrulanamadı" listesi. Sayı, sıradır; alt mumsuz sonuçlar.

| Çizim | Mum | Bugünkü N | Bugün | En iyi | Bulunduğu N'ler |
| --- | --- | --- | --- | --- | --- |
| ETH 5m diyagonal (c1) | 102 | 4 | Ana 1 | Ana 1 | 2, 4, 5, 8–11 |
| SOL 5m zigzag (c4) | 75 | 3 | yok | **Ana 1** | 4, 5, 8–11 |
| XRP 1h üçgen | 246 | 5 | yok | **D 1** | 2–4, 6–9, 12 |
| ETH 5m flat (c2) | 50 | 2 | yok | **D 1** | 4–6, 9–12 |
| SOL 1m diyagonal (c1) | 72 | 2 | yok | **D 2** | 12 |
| SOL 1m diyagonal (c2) | 166 | 5 | yok | **D 5** | 9–11 |
| ETH 1m diyagonal (c4) | 107 | 4 | D 7 | D 2 | 2–12 |
| SOL 5m diyagonal (c1) | 34 | 2 | D 3 | D 1 | 2–5 |
| AVAX 1h flat | 42 | 2 | D 1 | D 1 | 2, 3, 5–7 |
| SOL 5m itki (c7) | 27 | 2 | D 1 | D 1 | 2 |
| SOL 15m diyagonal | 35 | 2 | D 4 | D 4 | 2–6 |
| ETH 1m zigzag; SOL 1m diyagonal (c3); SOL 1m ikili zigzag; SOL 5m WXY | 27–110 | 2–4 | yok | yok | hiçbiri |

Kısa okuma: bugün 15 çizimin 6'sı bulunuyor (1'i ana listede). Her çizim için en iyi N seçilebilse 11'i bulunurdu (2'si ana listede). Bu bir üst sınır; en iyi N önceden bilinmiyor.

| N | Bulunan çizim (15) | Ana listede | Bu sayım | XRP 5m'de ana liste (5 seçim) |
| --- | --- | --- | --- | --- |
| Bugünkü kural | 6 | 1 | yok | 90 |
| 2 | 7 | 1 | yok | 100 |
| 3 | 5 | 0 | yok | 122 |
| 4 | 7 | 2 | **var** | 80 |
| 5 | 7 | 2 | yok | 90 |
| 6 | 5 | 0 | yok | 158 |
| 7 | 3 | 0 | yok | 95 |
| 8 | 4 | 2 | **var** | 62 |
| 9 | 6 | 2 | **var** | 61 |
| 10 | 5 | 2 | yok | 43 |
| 11 | 5 | 2 | yok | 30 |
| 12 | 4 | 0 | yok | 54 |
| Bugünkü + 9 birlikte | 10 | 2 | **var** | ölçülmedi |
| Bugünkü + 4 birlikte | 9 | 2 | **var** | ölçülmedi |

- **Alt mumlu isteklerde** tablo benzer: 14 çizimin 3'ü bugün, 6'sı "bugünkü + 9" ya da "bugünkü + 4" ile bulunuyor.
- **Gürültü:** N ≥ 8'de liste genelde kısalıyor; 6 en kötüsü. XRP seçimlerinde çizim yok, bu yüzden listenin doğruluğu değil yalnızca uzunluğu ölçüldü.
- **Fikstürler:** 13 yasaklı örnekte hiçbir N yasak yapı üretmedi. 3 kontrol dahil beklenen 6 yapının hepsi her N'de bulundu.

## 5. Bulunanları ayıran özellikler
**Örnek çok az:** ana listede bulunan yalnızca 3 sayım var (ikisi çizim, biri bu sayım). Üstelik SOL çizimlerinin bir kısmı aynı hareketin farklı zaman dilimi. Aşağıdakiler ipucu, kanıt değil.

| Özellik | Görünen | Güven |
| --- | --- | --- |
| Her bacağın içinde en az 2 dönüş (N=2'de) | Olan 7 sayımın 3'ü ana listede; olmayan 9'un hiçbiri değil | Mantıklı: 3 parça için en az 2 iç dönüş gerekir |
| Doğru ölçeğe denk gelme | Bu sayım yalnızca 16–18'de; çizimler dağınık N'lerde bulunuyor | Orta |
| Dalga uçlarının gerçek dip/tepe olması | Çizimlerin 21'inde 17; XRP listesindeki 90 sayımda yalnızca 3; bu sayımda evet | En güçlü ayırıcı görünüyor, ama yalnızca 5 XRP seçiminde ölçüldü |
| Zaman dilimi | Ana listedekiler 5m, 5m ve 1h | Söylenemez |
| En kısa bacak | Ana listede 11, 15 ve 91 mum; bulunamayanlarda da 15'e varan var | Tek başına ayırmıyor |

## Öneriler
1. **Sıralama:** Geçici bitişli sayımları kesin bitişlilerin arkasına almak umut verici, ama burada tek örnekte görüldü. Önce başka canlı pencerelerde ölçülmeli.
2. **Dalga uçları:** "Uçlar gerçek dip/tepe" bilgisi sıralamada ya da işaret olarak denenmeli. Eleme kuralı olmamalı: 21 çizimin 4'ü buna uymuyor.
3. **Aralık analizi:** Tek N yerine bugünkü N'ye ikinci bir N (4 ya da 9) eklemek ölçülmeli. 4 ve 9 bu verilere bakılarak seçildi; yeni çizimlerle sınanmadan ürüne girmemeli.

## İnsanın kararları
1. **Geçici bitişli sayımlar**
   - a) Önce 20–30 canlı pencerede ölçülsün. *(önerilen)*
   - b) Hemen arkaya alınsın (R-DEC-5 ve R-DEC-6 metni değişir).
   - c) Bugünkü gibi kalsın.
2. **Dalga uçları gerçek dip/tepe mi**
   - a) Sıralama ölçütü olarak ölçülsün, 1. kararla aynı ölçümde. *(önerilen)*
   - b) Yalnızca bilgi işareti olarak gösterilsin.
   - c) Kullanılmasın.
3. **Aralık analizinde N**
   - a) Bugünkü N + ikinci bir N ölçülsün: liste uzunluğu, süre, bulunan çizim. *(önerilen)*
   - b) Kullanıcı N'yi elle seçebilsin; motor bunu zaten kabul ediyor, grafik uygulamasına seçenek gerekir.
   - c) Bugünkü gibi kalsın (en çok 5).
4. **Bu sayım etiket kümesine eklensin mi**
   - a) Evet, sen çizip kaydedersen. *(önerilen: 1h'de az örnek var)*
   - b) Hayır.

## Yeniden üretme
```powershell
$py = ".venv312/Scripts/python.exe"
& $py scripts/experiments/good_count.py fetch     # mumlar ve sha256
& $py scripts/experiments/good_count.py trace     # bölüm 1 ve 2
& $py scripts/experiments/good_count.py range     # bölüm 3
& $py scripts/experiments/good_count.py labels    # bölüm 4, çizimler (birkaç dakika)
& $py scripts/experiments/good_count.py noise     # bölüm 4, XRP 5m (data/p43 gerekir)
& $py scripts/experiments/good_count.py fixtures  # bölüm 4, fikstürler
& $py scripts/experiments/good_count.py ends      # bölüm 2 ve 5, dalga uçları
```
"Bulundu" ölçütü: aynı yapı ve her nokta en çok 2 mum uzakta. SOL 15m çizimi arşivde yalnızca yedek olarak durduğu için aynı içerikli `data/labels_snapshots/P31_tam` kopyasından okundu.
