# P49 — SOL bağları ve birleşik ölçüm

Tarih: 2026-12-22. Dal: `feat/p49-measure` (`main` ucundan, `4046ed6`; PR #25 main'de). Bütün saatler UTC+3. Ürün kodu ve kural belgesi değişmedi.

## Kısa sonuç

| Fikir | Sonuç | Neden |
| --- | --- | --- |
| Dönüş süresi (GÜÇLENİYOR, GÜÇLÜ) | **Kanıt yok** | Aynı süre dayanmış rastgele pivotlardan farkı −1 ile +5 puan; bütün aralıklar sıfırı içeriyor |
| Son 5'linin iç yapısı tamam | **Kanıt yok** | Fark +3 ile +4 puan; aralıklar sıfırı içeriyor |
| İkisi birlikte | **Kanıt yok** | Fark 0 ile +4 puan |
| PIV-K tek başına | **Zararlı** | "Doğrulanamadı" listesinde iki çizim kayboluyor, bir çizim geliyor; ana listeye çizim gelmiyor |
| Bugünkü pivotlar + PIV-K | **Kanıt yok** | En iyisi %33: bir çizim geliyor, biri kayboluyor |
| Joker | **Ana liste için zararlı** | Çizimlerini buluyor (12'de 1, 4 ya da 5), ama gürültüyü 2,7, 4,5 ya da 8 katına çıkarıyor |
| Eşit fitili iç yapıya göre seçmek | **Kanıt yok** | 55 isteğin yalnızca 1'inde devreye girdi, sayımlar aynı kaldı |

**P46'daki +21 puanlık işaret yeni veride tekrarlanmadı:** şimdi +4,9, aralık −3,8 ile +13,5.

## 1) SOL 8h bağları

- c1 → c3'ün A'sı, c5 → c3'ün C'si, c2 → c5'in 5'i. c3 micro, c5 `is_primary: true`. Hiçbir nokta değişmedi.
- Denetim: hata yok. Üç bacak da iç sayımla geçerli. Beş `LBL-SHORT-LEG` uyarısı var; bağlardan önce de vardı, kaydı engellemiyor.
- Yedek aynı klasörde (`.json.bak`). Parmak izleri: `tests/data/labels_snapshot_P49.json` (33 dosya; P47 listesi ve SOL 8h'in 5 dosyası). Etiket commit'lenmedi.

## 2) Süre tahmini

İki pencereyle ölçüldü, toplam yaklaşık 40 dakika çıktı. 3 saat sınırına yaklaşmadığı için kısaltma yapılmadı.

## 3) Zaman ve bitiş ölçüsü

**Nasıl ölçüldü?**

- 120 pencere: 5 coin × 4 zaman dilimi × 6 tarih, sabit tohum 49. Tarihler motor koşmadan yazıldı. Hepsi Ekim 2020 – Kasım 2024 arasında, yani P46'nın bütün pencerelerinden önce.
- Aynı coin ve zaman diliminde pencereler çakışmıyor. Farklı zaman dilimleri aynı tarihe denk gelebilir.
- Her pencerede P46'daki gibi üç karar anı (360 analiz). Motor yalnızca o ana kadarki 500 mumu gördü. Yedek sayımlar dahil değil.
- Durum ve "dayandı" tanımı P46'nınki. Aynı noktada biten sayımlar tek örnek.
- **Kontrol:** aynı zaman diliminde, aynı büyüklükte ve aynı süre dayanmış bütün pivotlar.
- **Son 5'li:** itkinin 5'i, zigzag ve flat'in C'si. "Tamam" = iç yapısı doğrulanmış.

**Sonuç.** Süre sütunu, sayımın kendi süresinin katıdır. Fark puan olarak, köşeli ayraçta %95 aralık.

| Ölçü | Süre | Örnek | Dayandı | Kontrol | Fark | Sonuç |
| --- | --- | --- | --- | --- | --- | --- |
| a) GEÇİCİ | 0,5 | 104 | %51 | %46 | +4,9 [−3,8, +13,5] | kanıt yok |
| | 1 | 86 | %40 | %35 | +4,2 [−4,7, +13,2] | kanıt yok |
| | 2 | 44 | %33 | %28 | +4,7 [−7,6, +16,8] | kanıt yok |
| a) GÜÇLENİYOR | 0,5 | 100 | %58 | %59 | −1,2 [−9,9, +7,4] | kanıt yok |
| | 1 | 90 | %49 | %47 | +1,7 [−8,0, +11,7] | kanıt yok |
| | 2 | 58 | %41 | %37 | +4,3 [−7,3, +16,9] | kanıt yok |
| a) GÜÇLÜ | 0,5 | 99 | %59 | %60 | −1,0 [−9,7, +8,0] | kanıt yok |
| | 1 | 90 | %49 | %48 | +1,6 [−8,1, +11,5] | kanıt yok |
| | 2 | 56 | %42 | %37 | +5,2 [−6,9, +17,9] | kanıt yok |
| b) Son 5'li tamam (GEÇİCİ) | 0,5 | 103 | %46 | %44 | +2,5 [−5,5, +10,3] | kanıt yok |
| | 1 | 83 | %39 | %35 | +3,9 [−5,3, +13,4] | kanıt yok |
| | 2 | 40 | %31 | %28 | +2,8 [−9,2, +15,1] | kanıt yok |
| b) Son 5'li tamam değil (GEÇİCİ) | 0,5 | 197 | %37 | %33 | +3,3 [−2,9, +9,5] | kanıt yok |
| | 1 | 92 | %34 | %25 | +9,0 [−0,5, +19,4] | kanıt yok |
| c) Tamam + GÜÇLENİYOR | 0,5 | 91 | %59 | %60 | −1,1 [−10,1, +7,6] | kanıt yok |
| | 1 | 80 | %48 | %48 | +0,7 [−9,8, +10,3] | kanıt yok |
| | 2 | 48 | %41 | %38 | +3,6 [−9,3, +17,4] | kanıt yok |
| c) Tamam + GÜÇLÜ | 0,5 | 91 | %59 | %60 | −1,3 [−10,3, +7,4] | kanıt yok |
| | 1 | 79 | %48 | %48 | −0,1 [−10,5, +9,5] | kanıt yok |
| | 2 | 48 | %41 | %38 | +3,6 [−9,3, +17,4] | kanıt yok |

- a) P46'daki gibi ana liste; bu sayımların iç yapısı zaten doğrulanmış. İç yapıya bakmadan, "doğrulanamadı" listesindekilerle birlikte ölçünce de sonuç aynı (GÜÇLÜ, 0,5 kat: −1,3).
- b) ve c) "doğrulanamadı" listesinde olup son 5'lisi tamam olanları da içerir. Yalnızca ana listeyle sonuç aynı.
- "Tamam değil" satırının 2 katında 2 örnek var; tabloya alınmadı.
- Zaman dilimlerine ayrı ayrı bakınca da hiçbiri kontrolü geçmiyor.
- **Kanıt yok, "etkisi yok" demek değil.** Bu örnek sayısıyla yaklaşık 9 puandan küçük bir üstünlük görülemez.

## 4) PIV-K, joker, eşit fitil

**Tanımlar** (dördü de senin 22.12.2026 cevapların; raporlarda yoktu):

- **Birleşim eşiği:** bugünkü pivotların hepsi kalır. PIV-K'nın eklediği tepe-dip çifti, önceki hareketin en az %20/25/33'ünü geri aldıysa eklenir.
- **Joker:** içinde hiçbir ölçekte (alt mumlar dahil) pivot olmayan, en az 4 mumluk bacak. Tipi yerinden gelir. Sınır, alt dalgalar dahil bütün sayımda.
- **Eşit fitil:** 1024 sınırı aşılınca her grupta, iki komşu bacağından daha çoğu doğrulanan mum; eşitlikte ilk mum.

**Veri:** 30 pencere, 5 gürültü seçimi ve en az 20 mumluk 12 geçerli çizim. Çizimlerin 8'inde alt mum da var. 20 mumdan kısa üç çizim aralık analizine giremiyor: ETH 1m itki c2, SOL 1m zigzag c2 ve ikili zigzag c4.

"Ana" = çizim geçerli sayımlar listesinde. "D" = "doğrulanamadı" listesinin ilk 10'unda.

| Ayar | Alt mumsuz (12): ana / D | Alt mumlu (8): ana / D | Gürültü | Boş pencere (30) | Toplam sayım | Süre | Bellek |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Bugünkü motor** | 0 / 5 | 0 / 4 | 44 | 10 | 165 | 42 / 35 sn | 510 MB |
| PIV-K | 0 / 5 | 0 / 3 | 48 | 9 | 155 | 51 sn | 510 MB |
| Birleşim %20 | 0 / 5 | 0 / 3 | 46 | 9 | 156 | 46 sn | 790 MB |
| Birleşim %25 | 0 / 5 | 0 / 3 | 46 | 9 | 156 | 48 sn | 756 MB |
| Birleşim %33 | 0 / 6 | 0 / 4 | 46 | 9 | 154 | 48 sn | 725 MB |
| Joker, en çok 1 | 1 / 4 | 0 / 4 | 120 | 1 | 276 | 79 sn | 605 MB |
| Joker, en çok 2 | 4 / 3 | 0 / 4 | 200 | 1 | 401 | 79 sn | 594 MB |
| Joker, sınırsız | 5 / 2 | 0 / 4 | 354 | 1 | 546 | 122 sn | 461 MB |
| Eşit fitil | 0 / 5 | 0 / 4 | 44 | 10 | 165 | 39 sn | 522 MB |
| **Birleşik:** %33 + sınırsız joker + eşit fitil | 6 / 2 | 0 / 4 | 341 | 0 | 478 | 115 sn | 838 MB |

- **Süre ve bellek:** XRP 5m, 1000 mum + 1m, her ayar tek başına bir kez (bugünkü motor iki kez). Makine bu ölçümde yavaştı: P47'de aynı istek 22 sn sürmüştü. Yalnızca satırları birbiriyle karşılaştır; birkaç saniyelik farklar anlamlı değil.
- Bugünkü motorun gürültü, boş pencere ve toplam değerleri P47 raporuyla aynı.

### Bulunan çizimlerin sırası

Alt mumsuz istekler. Sayı, listedeki sıra; "–" bulunamadı.

| Çizim | Bugün | PIV-K | %20 ve %25 | %33 | Joker 1 | Joker 2 | Joker sınırsız | Birleşik |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AVAX 1h flat, 05.12 02:00 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 |
| ETH 1m zigzag, 19.12 20:04 | – | D 1 | D 1 | D 1 | – | – | – | **ana 1** |
| SOL 1m diyagonal, 22.12 04:38 | – | – | – | – | – | – | – | **ana 3** |
| SOL 1m zigzag, 22.12 05:15 | D 1 | – | – | D 1 | D 1 | **ana 1** | **ana 1** | **ana 1** |
| SOL 5m flat, 22.12 01:35 | D 1 | D 1 | D 1 | D 1 | **ana 1** | **ana 1** | **ana 1** | **ana 1** |
| SOL 8h diyagonal, 06.06 03:00 | – | – | – | – | – | **ana 3** | **ana 6** | **ana 6** |
| SOL 8h diyagonal, 15.09 19:00 | D 3 | D 3 | D 3 | D 3 | D 3 | D 3 | **ana 3** | **ana 3** |
| SOL 1h diyagonal, 01.08 21:00 | – | – | – | – | – | **ana 6** | **ana 8** | – |
| XRP 1h üçgen, 21.11 09:00 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 | D 1 |

- Hiçbir ayarda bulunamayan üç çizim: SOL 8h zigzag (06.06 03:00), SOL 8h itki (01.08 19:00), SOL 1h itki (07.08 02:00).
- Eşit fitil ayarı bugünküyle aynı.
- **Alt mum verilince** hiçbir ayar ana listeye çizim getirmiyor. Bugün "doğrulanamadı"da 1. sırada olan dört çizim AVAX flat, SOL 1m zigzag, SOL 5m flat ve XRP üçgen. PIV-K'lı bütün ayarlarda AVAX 3. sıraya düşüyor, ETH 1m zigzag 1. sırada geliyor.

### Kaybolan çizimler

Yalnızca "doğrulanamadı" listesinden; ana listede bugün zaten çizim yok.

| Çizim | Noktalar | Nerede kayboluyor |
| --- | --- | --- |
| SOL 1m zigzag | 22.12 05:15 57,47 → 05:34 58,20 → 05:37 57,94 → 05:46 58,21 | PIV-K, %20, %25; alt mumlu ve alt mumsuz |
| SOL 5m flat | 22.12 01:35 58,26 → 02:30 57,79 → 03:30 58,29 → 04:35 57,40 | PIV-K, %20, %25, %33 ve birleşik; yalnızca 1m alt mumla |

Joker ve eşit fitil hiçbir çizimi kaybettirmiyor. Joker'de bugünkü sayımların hepsi kalıyor, joker'liler arkaya ekleniyor.

## Üç örnek

1. **GÜÇLÜ yetmedi.** ETH 4h flat: 25.02.2023 23:00 1557,33 → 02.03 03:00 1677,86 → 10.03 11:00 1368,39 → 23.03 15:00 1857,16. Son 5'lisi tamam, 01.04 03:00'te GÜÇLÜ oldu. 04.04.2023 11:00 mumu 1875,00'e çıkıp bitişi geçti.
2. **Joker buluyor, 1m doğrulamıyor.** SOL 5m flat'in (yukarıdaki noktalar) tek joker'le ana listede 1. sırada. 1m mumlar verilince bacağın içi görünüyor ama doğrulanmıyor; çizim yine "doğrulanamadı"da kalıyor.
3. **Eşit fitil bir mumu değiştirdi, sonuç değişmedi.** AVAX 15m, iki dip de 9,50: 15.05.2026 23:00 ve 16.05.2026 00:45. Yeni seçim ikincisini aldı; sayımlar aynı kaldı.

## Ölçümün sınırları

- Coinler çoğu zaman birlikte hareket eder. Aralıklar pencereleri bağımsız saydığı için gerçekte biraz daha geniş olabilir.
- 120 pencere 2020–2024'ten; son iki yıl P46'da kullanıldığı için bilerek dışarıda.
- 12 çizimin 8'i SOL. Gürültü tek dosyadan (XRP 5m).
- 12 pencerede Binance'in kendi verisinde bir ya da iki boşluk var; pencereler olduğu gibi kullanıldı.

## Sana kalan kararlar

1. **Süre ve bitiş ölçüsü**
   - a) **Kapatılsın (önerilen).** İki ayrı ölçümde de kontrolü geçmedi.
   - b) Daha çok pencereyle yeniden ölçülsün. 5 puanlık bir farkı görmek için kabaca üç dört kat pencere gerekir.
2. **PIV-K**
   - a) **Kapatılsın (önerilen).**
   - b) %33 birleşimi, daha çok çizim birikince yeniden ölçülsün.
3. **Joker**
   - a) **Ana listeye girmesin (önerilen).**
   - b) Yalnızca geçerli sayım yokken, en çok 1 joker'le ve ayrı işaretle gösterilsin. Boş 10 pencerenin 9'u dolar. Bu haliyle ölçülmedi, yedek sayımla (R-DEC-8) ilişkisi de kararlaştırılmalı.
   - c) Ana listeye girsin. R-FRC-3 ve R-FRC-4 ile çelişir; kural metninin değişmesi gerekir.
4. **Eşit fitil**
   - a) **Bugünkü gibi ilk mum kalsın (önerilen).**
   - b) İç yapıya göre seçim eklensin. Zararı da yararı da görülmedi.

### Kararlar (insan, 2026-12-22)

1. **Süre ve bitiş ölçüsü** motora girmez.
2. **PIV-K** rafta. 30 temiz çizim birikince yeniden bakılır.
3. **Joker** bekler.
4. **Eşit fitil:** 1024 sınırının üstünde de iç yapıya göre seçim onaylandı. Bir sonraki motor fazında uygulanacak, şimdi değil.

## Yeniden üretim

Betikler, mumlar ve sonuçlar `data/p49/` altında, git dışı (P47 ve P48'deki gibi).

```powershell
$py = ".venv312/Scripts/python.exe"
& $py data/p49/ends.py run                      # 3. madde, yaklaşık 4 dk
& $py data/p49/ends.py table
& $py data/p49/ideas.py run base ties pivk u20 u25 u33 j1 j2 jx u33+jx+ties   # 4. madde, yaklaşık 25 dk
& $py data/p49/ideas.py table base ties pivk u20 u25 u33 j1 j2 jx u33+jx+ties
& $py data/p49/ideas.py solo base               # süre ve bellek, ayar başına
& $py data/p49/examples.py
& $py -m pytest -q data/p49/test_engine.py
```

`run` biten koşuları atlar; baştan ölçmek için `ends.jsonl` ve `ideas.jsonl` başka yere taşınmalı.
