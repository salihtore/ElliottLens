# P50 – Doğrulama neden başarısız, derece nasıl ölçülmeli?

Yalnızca inceleme. Ürün kodu ve kural belgesi değişmedi. Saatler UTC+3.

## Özet

- **Noktalar eksik değil.** 12 çizimin bütün noktalarını motor en az bir ölçekte buluyor. Kayıp daha sonra oluyor.
- **Bacakların içi doğrulanamıyor.** Alt mum yokken 50 bacağın 31'i geçerli sayılmıyor. En sık neden, bacağın içinde hiç nokta bulunmaması (17). İkincisi, içinde yanlış sayıda parça bulunması (10).
- **Alt mum tek başına hiçbir bacağı kurtarmadı.** Motor 1 saatlik ya da 1 dakikalık mumlarda da aynı küçük ölçeği (N = 2 ya da 4) kullanıyor ve 5 yerine 19–118 parça görüyor.
- **Dört çizim listeleme adımında kayboluyor.** Aynı uçlu, aynı türden sayımların yalnızca biri listeye giriyor.
- **Derece yöntemi sorunu çözer mi? Kısmen.** Geçmeyen 31 bacağın 13'ü doğru okunuyor, ama bugün geçerli 19 bacağın 5'i bozuluyor. Bütün bacakları doğru okunan çizim 0'dan en çok 2'ye çıkıyor.

**Sınır:** 12 çizimin 8'i SOL ve bazıları aynı dalganın içi. Sayılar yön gösterir, genelleme için yetmez.

## A) 12 çizim nerede kayboluyor?

Bacaklar sırayla yazıldı. ✓ geçerli, **b** içinde nokta yok, **c** nokta var ama yapı kurulamadı, **a** çok az mum, **ters** 5 gerekirken 3 bulundu, **dış** aynı mum hem tepe hem dip (R-PIV-6).

| Çizim | Kaybolduğu adım | Alt mum yok | Alt mum var |
|---|---|---|---|
| AVAX 1h flat | Doğrulama | b b c | c c c |
| ETH 1m zigzag | Kural: C 3'lü okundu (R-ZZ-1) | b b ters | dış dış ters |
| SOL 1m diyagonal | Kural: 1 3'lü, 3 ve 5 5'li okundu (R-DIA-3) | ters ✓ ✓ b ✓ | ters ✓ ✓ dış ✓ |
| SOL 1m zigzag | Doğrulama | ✓ b b | ✓ dış dış |
| SOL 5m flat | Doğrulama | ✓ ✓ b | ✓ ✓ c |
| SOL 8h diyagonal (06.06) | Sıralama: 171 adayda 79. | b b ✓ ✓ ✓ | – |
| SOL 8h diyagonal (15.09) | Doğrulama | b b b b ✓ | – |
| SOL 8h zigzag | Sıralama: 4794 adayda 3. | c ✓ c | c ✓ c |
| SOL 8h itki | Kural: 5. dalga 3'lü okundu (R-IMP-4) | c b c c ters | c c c c ters |
| SOL 1h diyagonal | Sıralama: 139 adayda 14. | ✓ b ✓ ✓ b | – |
| SOL 1h itki | Sıralama: 6177 adayda 5329. | ✓ c c a ✓ | – |
| XRP 1h üçgen | Doğrulama | ✓ c ✓ c ✓ | ✓ c ✓ c ✓ |

- "Doğrulama" satırlarındaki 5 çizim, "doğrulanamadı" listesinde çıkanlardır.
- Arama sınırı yalnızca SOL 1h itkide, N=5'te devreye girdi.
- Uç kuralı (R-UC-5) hiçbir bacağı elemedi.

| Neden | Alt mum yok (50 bacak) | Alt mum var (30 bacak, 8 çizim) |
|---|---:|---:|
| Geçerli | 19 | 10 |
| b) İçinde nokta yok | 17 | 0 |
| c) Yapı kurulamadı | 10 | 12 |
| Ters tür | 3 | 3 |
| Dış mum | 0 | 5 |
| a) Çok az mum | 1 | 0 |

- **b** bacakları kısa: 4–14 mum.
- **Alt mum, b'yi c'ye ya da dış muma çeviriyor.** Bu 8 çizimde geçerli bacak sayısı alt mumla da, alt mumsuz da 10.
- **Dış mum yüzünden düşen 5 bacağın hepsi 1 saniyelik veride.** Yüzlerce mumun içinde tek bir dış mum, o ölçeğin tamamını kapatıyor.

**Örnek 1, kurala takılan bacak.** SOL 8h itkinin 1. dalgası, N=2'de tam 5 parça: 01.08 19:00 70.58 → 02.08 19:00 74.33 → 03.08 11:00 71.98 → 03.08 19:00 74.28 → 05.08 11:00 73.27 → 05.08 19:00 74.83. 4. parçanın bitişi (73.27), 1. parçanın bitişinin (74.33) altında kaldığı için itki kurulmuyor (R-IMP-3).

10 c bacağının dağılımı (alt mum yok):
- **5'inde fazla parça:** SOL 8h zigzagın A ve C'si, SOL 1h itkinin 2 ve 3'ü, XRP B. 7–43 parça var, 3 ya da 5'e indirilemiyor.
- **3'ünde 5 parça var ama fiyat kuralı tutmuyor:** AVAX C, SOL 8h itkinin 1 ve 3'ü.
- **2'sinde 3 parça gerekirken 5 parça var:** SOL 8h itkinin 4'ü, XRP D.

## B) Sen ve motor nerede ayrılıyorsunuz?

Her bacak kendi aralığı olarak motora verildi. "İlk fark", senin noktalarına en yakın ölçektedir.

| Bacak | En yakın ölçek | İlk fark |
|---|---|---|
| c3 A | 8h, N=6 ve 9 | Altı noktan da var. Motor 3 ile 4 arasına bir çift ekliyor: 19.06 11:00 67.92 → 22.06 11:00 75. Parça sayısı 7 oluyor |
| c3 C | 8h, N=5 | Altı noktan da var. İlk fazla nokta 09.08 19:00 77.84. N=9 ve üstünde senin 1 ve 2'n (05.08 74.83, 06.08 72.34) kayboluyor |
| c5 1 | 1h, N=12 | **Fark yok:** tam senin altı noktan |
| c5 3 | 1h, N=20 | Altı noktan da var. İlk fazla çift 2. dalganın içinde: 11.08 18:00 74.63 → 12.08 15:00 77.33 |
| c5 5 | 8h, N=4 | **Fark yok:** tam senin altı noktan. Ama bu parçaların 4'ünün içinde nokta yok |

**Örnek 2, doğru ölçek var ama denenmiyor.** c5 1. dalga (01.08 21:00 70.58 → 05.08 21:00 74.83), 1 saatlik mumda N=12 ile tam senin çizimin. Motor c5'i doğrularken 1 saatlik mumda yalnızca N=2'ye bakıyor, 19 parça görüyor ve bırakıyor. R-FRC-5, alt mumda da sayım ölçeğinin yarısını ve çeyreğini istiyor; bacağın uzunluğuna bakmıyor.

## C) İtki neden çıkmıyor?

167 istek: 30 canlı, 5 gürültü, 12 çizim, 120 P49 penceresi. "~290 aralık" sayısının kaynağını bulamadım; sayılar bu 167 isteğindir. Eski motor `3fd7466`; bugünküyle arasında R-UC-5 dışında farklar da var (ör. eklenen N=9 koşusu).

| Tür | Geçerli, bugün | Geçerli, eski | Doğrulanamayan, bugün | Doğrulanamayan, eski |
|---|---:|---:|---:|---:|
| İtki | **1** | **7** | 59 | 759 |
| Diyagonal | 82 | 627 | 128 | 1398 |
| Zigzag | 64 | 260 | 522 | 1590 |
| Flat | 229 | 601 | 1714 | 2970 |
| Üçgen | 26 | 26 | 63 | 57 |
| İkili zigzag / kombo | 1 / 26 | 6 / 58 | 1945 / 1984 | 1904 / 1962 |
| Üçlü zigzag / kombo | 0 / 1 | 0 / 4 | 1149 / 1181 | 1127 / 1171 |
| Sayımı olan istek | 83 | 131 | | |

Doğrulanamayanlar ürünün listelediği gibi sayıldı: tür, ilk ve son nokta başına bir tane. 167 isteğin 30'unda aday araması sınıra takıldı; bu sütunlar alt sınırdır.

**İtki adayları neden düşüyor?** 47 istekte (120 pencere hariç) bugünkü motorda fiyat kurallarını geçen 128.208 aday var; hiçbirinde beş bacak birden doğrulanmıyor:

| İlk neden | Pay |
|---|---:|
| 5 gereken bacak 3 ya da 3 gereken bacak 5 okundu (en çok 5. ve 1. dalga) | %54 |
| Ters bacak yok, ama en az bir bacak doğrulanamıyor ve uç kuralı da tutmuyor | %45 |
| Tek sorun doğrulanamayan bacak | %0,4 |

- Adayların %98'i uç kuralına (R-UC-5) da takılıyor. Uç kuralı ters tür adaylarıyla örtüştüğü için yukarıdaki tabloda ayrı satır değil.
- 3. dalga, adayların %85'inde doğrulanamıyor.
- **R-UC-5 iyi itkileri elemiş görünmüyor.** Eski motorun 7 itkisinden 6'sında 1., 3. ya da 5. dalga veya itkinin bütünü uçta başlayıp bitmiyor. Kalan 1 itki bugün de geçerli (XRP 1h, 23.04 19:00 0.7167 → 09.05 21:00 0.47).

**Örnek 3, haklı eleme.** Eski motor SOL 1h itki çiziminin aralığında 2 itki buluyordu, ikisi de senin çizimin değil. Birinde 1. dalga 16.08 00:00 75.74'te bitiyor; oysa fiyat 08.08 17:00'de 76.62'yi görmüş.

## D) Derece denemesi

12 çizim ve 3 kısa çizim: 15 bacak, 46 iç nokta. Bir nokta en çok 2 mum uzaktaysa yakalanmış sayıldı.

| Yöntem | Yakalanan | Bacak başına fazla nokta | Bütün noktaları bulunan çizim | Bunlardan fazlasız |
|---|---:|---:|---:|---:|
| Bugün, temel N (2–5) | 44 | 10,9 | 14 | 0 |
| Bugün, temel N × 2 | 34 | 4,8 | 10 | 2 |
| Bugün, temel N × 4 | 30 | 1,3 | 8 | 5 |
| Bugün, N=9 | 28 | 4,5 | 8 | 3 |
| Bugün, N=18 | 22 | 1,7 | 4 | 1 |
| Oranlı N (mum/10) | 40 | 2,1 | 12 | 3 |
| **Süre %10** | **42** | 1,9 | 13 | 2 |
| **Süre %20** | 33 | **0,2** | 8 | **8** |
| Süre %30 | 25 | 0,1 | 5 | 5 |
| Derinlik %20 | 35 | 1,8 | 9 | 3 |
| Derinlik %30 | 20 | 0,3 | 4 | 2 |
| Derinlik %40 | 14 | 0,0 | 3 | 3 |
| Süre %10 ya da derinlik %20 | 42 | 2,5 | 13 | 2 |
| Süre %10 ya da derinlik %30 / %40 | 42 | 1,9 | 13 | 2 |
| Süre %20 ya da derinlik %20 | 40 | 1,9 | 12 | 5 |
| Süre %20 ya da derinlik %30 | 35 | 0,5 | 9 | 7 |
| Süre %20 ya da derinlik %40 | 33 | 0,2 | 8 | 8 |
| Süre %30 ya da derinlik %20 | 38 | 1,9 | 11 | 4 |
| Süre %30 ya da derinlik %30 | 31 | 0,3 | 7 | 5 |
| Süre %30 ya da derinlik %40 | 27 | 0,1 | 6 | 6 |

Seçilmiş yöntemlerde çizim çizim (yakalanan/toplam + fazla):

| Çizim | Bugün, temel N | Oranlı N | Süre %10 | Süre %20 | Derinlik %20 | Süre %20 ya da derinlik %20 |
|---|---|---|---|---|---|---|
| AVAX 1h flat | 2/2+4 | 2/2+2 | 2/2+2 | 2/2+0 | 2/2+2 | 2/2+2 |
| ETH 1m zigzag | 2/2+2 | 2/2+2 | 2/2+2 | 2/2+0 | 2/2+2 | 2/2+2 |
| ETH 1m itki (kısa) | 2/4+0 | 2/4+0 | 4/4+0 | 4/4+0 | 2/4+0 | 4/4+0 |
| SOL 1m diyagonal | 4/4+11 | 4/4+0 | 4/4+2 | 4/4+0 | 4/4+2 | 4/4+2 |
| SOL 1m zigzag c2 (kısa) | 2/2+1 | 2/2+1 | 2/2+2 | 1/2+1 | 1/2+1 | 2/2+2 |
| SOL 1m zigzag c3 | 2/2+6 | 2/2+3 | 2/2+2 | 2/2+0 | 2/2+0 | 2/2+0 |
| SOL 1m ikili zigzag (kısa) | 2/2+2 | 2/2+2 | 2/2+2 | 0/2+2 | 0/2+2 | 0/2+2 |
| SOL 5m flat | 2/2+6 | 2/2+5 | 2/2+2 | 2/2+0 | 2/2+6 | 2/2+6 |
| SOL 8h diyagonal (06.06) | 4/4+8 | 4/4+2 | 4/4+0 | 2/4+0 | 4/4+0 | 4/4+0 |
| SOL 8h diyagonal (15.09) | 4/4+2 | 4/4+0 | 4/4+2 | 4/4+0 | 4/4+0 | 4/4+0 |
| SOL 8h zigzag | 2/2+32 | 2/2+4 | 2/2+4 | 2/2+0 | 2/2+2 | 2/2+2 |
| SOL 8h itki | 4/4+10 | 2/4+4 | 2/4+2 | 2/4+0 | 2/4+2 | 2/4+2 |
| SOL 1h diyagonal | 4/4+8 | 4/4+4 | 4/4+2 | 2/4+0 | 4/4+4 | 4/4+4 |
| SOL 1h itki | 4/4+50 | 2/4+3 | 4/4+2 | 2/4+0 | 2/4+0 | 4/4+0 |
| XRP 1h üçgen | 4/4+22 | 4/4+0 | 2/4+2 | 2/4+0 | 2/4+4 | 2/4+4 |

Bütün yöntemler `data/p50/points.txt` içinde.

**Senin 23 düzeltmen** (sınır: süre %20, derinlik %20):

| | Derin | Sığ |
|---|---|---|
| **Uzun** | 15 | 3: ETH 1m itki 2. dalga, SOL 1m zigzag c2'nin B'si, SOL 1h itki 2. dalga |
| **Kısa** | 3: SOL 8h diyagonal (06.06) 2, SOL 1h diyagonal 4, SOL 1h itki 4 | 2: SOL 1m ikili zigzagın X'i (süre %16, derinlik %14), SOL 8h itki 2. dalga (süre %4, derinlik %6) |

- Yalnızca süre %20, kısa ama derin 3 düzeltmeyi kaçırıyor. Yalnızca derinlik %20, uzun ama sığ 3 düzeltmeyi kaçırıyor. "Süre ya da derinlik" (%20/%20) altısını da yakalıyor. **İlken bu verilerde tutuyor**, bedeli bacak başına yaklaşık 2 fazla nokta.
- Süre %10 tek başına bundan geri kalmıyor (42'ye 40, aynı fazlalık). Derinlik eklemek süre %10'a nokta kazandırmıyor.
- SOL 8h itkinin 2. dalgası (05.08 74.83 → 06.08 72.34) bu yöntemin hiçbir eşiğinde yakalanmıyor.

**Örnek 4, istediğin kontrol.** SOL 1h, 22.08.2026 07:00 102.74 → 08:00 87.72. Süre %13, derinlik %37: kısa ama derin. Yalnızca süre %20 kaçırıyor. Süre %10, derinlik %20 ve %30 yakalıyor; derinlik %40 kaçırıyor.

**En derin nokta senin bitişini nerede kaçırıyor?** 23 düzeltmenin 3'ünde:
- **XRP üçgeni, C → D:** C, A'nın tepesini geçmediği için yöntem onu ayrı bir uç saymıyor. Daralan üçgende bu hep olur; üçgen için ayrı yol gerekir.
- **SOL 1m zigzag c2:** aynı fiyat (57.41) iki mumda; yöntem ilkini (04:42), sen ikincisini (04:45) aldın.
- **SOL 1m ikili zigzag:** yöntem 06:01'i, sen 06:03'ü aldın. 06:03 mumu hem en derin dibi yapıyor hem de önceki tepeyi geçiyor (soru 1).

İki flat'te (AVAX, SOL 5m) en derin nokta senin bitişinle aynı.

## E) Sonuç

### Nedenler, etkilediği çizim sayısına göre (alt mum yok)

Bir çizim birden çok satırda olabilir.

| Sıra | Neden | Bacak | Çizim |
|---:|---|---:|---:|
| 1 | Bacağın içinde nokta yok | 17 | 9 |
| 2 | Yapı kurulamadı, çoğunlukla fazla parça | 10 | 5 |
| 3 | Aynı uçlu sayımlardan yalnızca biri listeleniyor | – | 4 |
| 4 | Ters tür: 5 gerekirken 3 okundu | 3 | 3 |
| 5 | Çok az mum | 1 | 1 |

Alt mum verilince dış mum da 5 bacağı ve 3 çizimi etkiliyor.

### En sık 3 neden için seçenekler

**1. İçinde nokta yok**
- **Seçenek:** iç noktaları N yerine süre ya da derinlik oranıyla bul.
- **Ölçüm:** süre %20 ile 17 bacağın 7'si doğru okunuyor. Yalnızca alt mum vermek 0 bacak kurtarıyor.
- **Tahmin:** tek başına 0–1 çizim.
- **Gürültü riski:** orta. Çizim olmayan 300 bacakta "5" okunan 26'dan 44'e, "3" okunan 95'ten 141'e çıkıyor. Karşılaştırma tam eşit değil: motor bir kat daha derine bakıyor.
- **Kural:** R-PIV-1, R-FRC-4.

**2. Fazla parça**
- **Seçenek:** iç ölçek bacağın uzunluğuna bağlansın, alt mumda da. PROGRESS.md'deki açık "iç yapı doğrulaması" sorusunun aynısı.
- **Ölçüm:** süre %20 ile 10 bacağın 4'ü, alt mumla 12 bacağın 4'ü doğru okunuyor. Oranlı N noktaların 40/46'sını buluyor; bacak doğrulamasına etkisi ölçülmedi.
- **Tahmin:** 1. seçenekle birlikte 1–2 çizim.
- **Gürültü riski:** orta. Bugün geçerli 19 bacağın 5'i farklı okunuyor.
- **Kural:** R-FRC-4, R-FRC-5.

**3. Tek sayım listeleniyor**
- **Seçenek:** aynı uçlu, aynı türden ilk birkaç aday "doğrulanamadı" listesinde birlikte gösterilsin.
- **Ölçüm:** kaybolan 4 çizimin sırası 3, 14, 79 ve 5329.
- **Tahmin:** 1–2 çizim (SOL 8h zigzag, SOL 1h diyagonal), ana listeye değil "doğrulanamadı"ya.
- **Gürültü riski:** doğrulama için yok, liste uzar.
- **Kural:** R-DEC-2a listesinin gösterimi; dalga kuralına dokunmaz.

### Derece yöntemi doğrulama sorununu çözer mi?

**Kısmen.** Süre %20 ile:

| | Bugün | Derece yöntemi |
|---|---:|---:|
| Doğru okunan bacak (50'de) | 19 | 27 |
| Bütün bacakları doğru okunan çizim (12'de) | 0 | 2'ye kadar |

- İki çizim SOL 1m diyagonal ve XRP üçgeni. SOL 1m diyagonal yalnızca 3-3-3-3-3 olarak tamamlanıyor; bugün denenen 5-3-5-3-5 dizisiyle sayılırsa çizim sayısı 1.
- "Doğru okundu" yalnızca parça sayısına ve fiyat kurallarına bakar. Parçaların kendi içi denetlenmedi; gerçek kazanç daha az olabilir.
- Tek eşik her işe yetmiyor: %10 noktaları buluyor ama bacaklarda fazla parça bırakıyor, %20 temiz ama kısa düzeltmeleri kaçırıyor.
- Yöntem listelemeyi (4 çizim) ve dış mumu çözmez.

**Önerim:** bir sonraki adım, 2. seçeneğin tam motorda ölçülmesi. Hem en somut hatayı (Örnek 2) hedefliyor hem de alt mumların işe yaramasının ön şartı.

## Sana kalan sorular

1. **Ucu geçen mumun kendi dibi düzeltmeye dahil mi?** Örnek: SOL 1m, 22.12. Tepe 06:00 57.95; 06:03 mumu hem 57.88'e iniyor hem 57.96 ile tepeyi geçiyor. Hangisinin önce olduğu mumdan bilinmiyor.
   - a) Dahil olmasın (raporda böyle).
   - b) **Dahil olsun (önerilen).** 23 düzeltmenin yalnızca bunda bitiş değişiyor ve seninkine (06:03) oturuyor. Denediğim 5 eşikte yakalanan ve fazla nokta sayısı aynı kalıyor.
2. **Aynı fiyatlı iki dipten hangisi bitiş?** Örnek: SOL 1m, 57.41, 22.12 04:42 ve 04:45.
   - a) İlki (raporda böyle).
   - b) Sonuncusu (senin çizimin).
   - c) **İç yapıya göre (önerilen);** eşit fitil kararınla aynı.
3. **Sıradaki adım hangisi?**
   - a) **2. seçeneği ölçmek (önerilen).**
   - b) 3. seçeneği ölçmek.
   - c) Önce SOL dışında daha çok çizim toplamak.

### Kararlar (insan, 2026-12-22)

1. **Ucu geçen mum:** kendi dibi ya da tepesi düzeltmenin bitişi sayılabilir.
2. **Aynı fiyatlı iki uç:** bitiş iç yapıya göre seçilir.
3. **Sıradaki adım:** 2. ve 3. seçenek birlikte ölçüldü, sonuç [P51_olcum.md](P51_olcum.md).

## Yeniden üretim

Betikler ve çıktılar `data/p50/` altında, git dışı. Bacakların parça sayıları `why.txt`, denenen kural, mum ve fiyatlar `legs_a.txt` ile `legs_b.txt` içinde.

```powershell
$py = ".venv312/Scripts/python.exe"
& $py data/p50/legs.py steps     # A: kaybolduğu adım
& $py data/p50/why.py            # A: bacak nedenleri
& $py data/p50/legs.py inner     # B
& $py data/p50/roots.py requests
& $py data/p50/roots.py run src new                 # C, yaklaşık 10 dk
& $py data/p50/roots.py run <3fd7466 kopyası>/src old
& $py data/p50/roots.py table new old
& $py data/p50/degree.py points  # D: noktalar
& $py data/p50/degree.py legs    # D ve E: bacaklar
```
