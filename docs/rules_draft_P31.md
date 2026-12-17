# Kural taslağı – P31 (kural seti v2)

Tarih: 2026-12-17, kullanıcı kararlarıyla güncellendi. Kitapla farklar bilinçli. Hedef: `docs/elliott_rules.md`; o dosyayı yalnızca insan düzenler.

Dört bölüm var: A) değişiklik listesi, B) yapıştırılacak metin, C) Kararlar, D) Açık sorular. B bölümü C'deki kararları içerir. D'deki sorular açık kaldıkça ilgili maddeler (R-DIA-8, G-FIB-1) değişebilir.

**Yapıştırma zamanı.** `tests/test_rules_contract.py` belge ile koddaki kimliklerin birebir aynı olmasını ister. Yeni kimlikler belgeye girip koda girmezse commit hook'u her commit'i durdurur. Bu yüzden belge düzenlemesi P31.1 ile aynı commit'te olmalı.

## A. Değişiklik listesi

Özet: **19 değişen, 2 kalkan, 18 yeni** kimlik. Kalkan kimlikler başka anlamla yeniden kullanılmaz. Son sütun C bölümündeki karar numarasıdır.

### Değişen (19)

| Kimlik | Eski | Yeni | Karar |
|---|---|---|---|
| R-IMP-3 | 4, 1'in bölgesine giremez | Kural aynı; "fiyat bölgesi" R-MEAS-2'ye bağlandı | 1 |
| R-IMP-4 | 2 ve 4 herhangi bir düzeltme | İzinli yapılar tek tek yazıldı; 2. dalga üçgen ya da üçgenle biten kombo olamaz | 2 |
| R-DIA-1 | Örtüşme serbest + 3 en kısa olamaz | Yalnızca "3 en kısa olamaz"; örtüşme R-DIA-7'ye taşındı | – |
| R-DIA-2 | Daralan ya da genişleyen kama | Tek yapı ve takma adlar aynı; kama şartı kalktı, paralel çizgiler serbest, biçim puana taşındı (G-DIA-2) | 5 |
| R-DIA-4 | 2 ve 4 flat olamaz | 2 ve 4 flat ya da üçgen olamaz; 3'lü 1, 3, 5 için de izinli düzeltmeler yazıldı; üçgenle biten kombo hiçbir bacakta olamaz | 2 |
| R-DIA-5 | 1, 5, A, C | İtkinin 1'i ve 5'i, 5-3-5-3-5 diyagonalin 1'i ve 5'i, zigzagın A'sı, zigzag ve flatın C'si | 6 |
| R-FLT-1 | 3-3-5 | A ve B'nin izinli yapıları yazıldı (üçgen ve üçgenle biten kombo yok); C itki ya da diyagonal | 2 |
| R-FLT-2 | B/A en az 0,80 | B/A en az 0,786; 1,0'a kadar regular | – |
| R-FLT-3 | Tür B ve C'ye göre; B/A en çok 1,38 | Tür yalnızca B/A'ya göre; üst sınır ve C'nin A'nın sonunu geçme koşulu yok | – |
| R-TRI-1 | Her bacak üçlü; yakınsayan çizgiler | Bacak: zigzag, ikili/üçlü zigzag ya da flat. Her yerde yalnızca daralan; bir kenarı yatay olan daralan sayılır | 9 |
| R-TRI-2 | 4, B, X, son Y/Z | İtkinin 4'ü, zigzagın B'si, ikili yapıda X, üçlü yapıda yalnızca XX; son bileşen yalnızca kombonun kendisi bu yerlerden birindeyse | 2 |
| R-WXY-1 | Çift/üçlü düzeltme tek aile | Dört tür, yeni yapı adları; X her düzeltme olabilir | 4c |
| R-WXY-2 | W, Y, Z zigzag/flat, son bileşen üçgen | Aynı ilke; W üçgen olamaz, türü bilinmeyen düzeltici bacak W/Y/Z olamaz; türe göre liste R-MZZ ve R-CMB'de | 3 |
| R-WXY-3 | X, W'nin başını geçemez + aynı yön | Yalnızca aynı yön; X sınırı R-MZZ-2, R-CMB-3, R-CMB-5 ve R-WXY-6'ya bölündü | 4a |
| R-WXY-4 | Geçersizleşme W'nin başı | Zigzag türlerinde aynı; komboda W'nin başı ile X'lerin bitişinden en uçta olanı | 8 |
| R-DEC-1 | Alternasyona uyan önde | Alternasyon yalnızca itkide | – |
| R-DEC-5 | Bitişi aşılan sayım geçerli kalır | Üçlü yapı için R-DIA-8 istisnası eklendi; gerisi aynı | 10 |
| G-ALT-1 | 2 sert ise 4 yatay | Yalnızca itkide; sert ve yatay türler yazıldı, iki kombo da yatay | 4b |
| G-FIB-2 | 3 ve 5 hedefleri | Hedefler aynı; diyagonalde uygulanmaz | 7 |

### Kalkan (2)

| Eski kimlik | Yeni kimlik |
|---|---|
| G-DIA-1 (örtüşme yönergesi) | R-DIA-7 (kural) |
| R-WXY-5 (`wxyxz` üçlü üç) | R-WXY-1, R-WXY-6, R-WXY-7, R-MZZ-1, R-MZZ-2, R-CMB-2, R-CMB-5 |

### Yeni (18)

| Kimlik | Tür | Konu | Nereden | Karar |
|---|---|---|---|---|
| R-MEAS-2 | KURAL | Her yapıda denetim bacağın bitişiyle; "fiyat bölgesi" tanımı | yeni | 1 |
| R-DIA-7 | KURAL | 4, 1'in bölgesine girmek zorunda; tam değme yeterli | G-DIA-1 | 5a |
| R-DIA-8 | KURAL | Bitişi aşılan üçlü yapı olası diyagonal 1. dalgasıdır | yeni | 10 |
| R-DIA-9 | KURAL | 3, 1'in bitişini geçer; 4, 2'nin bitişini geçemez | R-DIA-2 (motorun bugünkü elemesi) | 5b |
| R-FLT-4 | KURAL | Flatın geçersizleşme seviyesi | R-FLT-3 üst sınırı | 8 |
| R-WXY-6 | KURAL | XX, X'in bittiği yeri geçemez | yeni | – |
| R-WXY-7 | KURAL | Kompleks yapının doğrudan bileşenlerinde en fazla 1 üçgen | R-WXY-2 | 4d |
| R-MZZ-1 | KURAL | İkili/üçlü zigzag bileşenleri | R-WXY-2 | – |
| R-MZZ-2 | KURAL | Zigzag türlerinde X, W'nin başını geçemez | R-WXY-3 | – |
| R-CMB-1 | KURAL | İkili kombo bileşenleri | R-WXY-2 | – |
| R-CMB-2 | KURAL | Üçlü kombo bileşenleri, en fazla 1 zigzag; yatay | R-WXY-5 | 4b |
| R-CMB-3 | KURAL | İkili komboda X, W'nin başını geçebilir | R-WXY-3 | 4a |
| R-CMB-4 | KURAL | Kombonun ve üçgenle biten kombonun yerleri | yeni | 2, 4c |
| R-CMB-5 | KURAL | Üçlü komboda X ve XX, W'nin başını geçemez | R-WXY-3 | 4a |
| G-DIA-2 | YÖNERGE | Yakın bacak boyları, daralan yapı | R-DIA-2 | 7 |
| G-FLT-1 | YÖNERGE | Flatta C/A hedefleri | `wave_c_vs_a` ayarı | 7 |
| G-FLT-2 | YÖNERGE | Flatta B/A hedefi ve 1,382 üstü ceza | `wave_b_vs_a` ayarı, R-FLT-3 üst sınırı | 7 |
| G-FLT-3 | YÖNERGE | A ve B'de üçlü yapı zayıf olasılık | yeni | 7 |

İlk taslaktaki R-TRI-3 (kompleks içinde yalnızca daralan üçgen) çıkarıldı: R-TRI-1 artık bunu her yerde istiyor (karar 9).

### Aynen kalan

- R-IMP-1, R-IMP-2, R-DIA-3, R-DIA-6, R-ZZ-1, R-ZZ-2, R-ZZ-3, G-FIB-1 ve G-TIME-1: metin aynı, yalnızca etiket eklendi. R-ZZ-3 (kısalmış c) kararlarda geçmediği için korundu.
- R-MEAS-1, R-PIV-*, R-FRC-*, R-DEC-2 – R-DEC-4, R-DEC-6 ve R-DEC-7: dokunulmadı. "Geometrik olarak bariz 3'lü bacak düzelticidir" kararı zaten R-FRC-2'dir.

## B. Yapıştırılacak metin

### B.1 Başlık bölümü: `TODO(user)` satırının altına ekle

```markdown
Etiketler: **[KURAL]** ihlali sayımı geçersiz kılar; **[YÖNERGE]** yalnızca puanı etkiler. Etiketi yazılmamış maddelerde `R-` kimlikleri KURAL, `G-` kimlikleri YÖNERGE'dir.
```

### B.2 Bölüm 1: R-MEAS-1'in altına ekle

```markdown
- **R-MEAS-2** [KURAL] Her yapıda bir sayımın kendi bacaklarıyla yapılan başlangıcı geçme, örtüşme ve geçersizleşme denetimleri bacağın BİTİŞ pivotunun fiyatıyla yapılır (zigzagın B'si, X ve üçgen bacakları dahil). Bacağın içindeki daha uç bir fiyat ihlal sayılmaz. "1. dalganın fiyat bölgesi", 1. dalganın başlangıç ve bitiş pivotları arasındaki fiyat aralığıdır; 4. dalga bu bölgeye ancak bitiş pivotuyla girer. Sayım bittikten sonraki fiyatla yapılan denetim ayrıdır ve mumların fitiliyle yapılır (R-DEC-5).
```

### B.3 Bölüm 2, 3 ve 4: tamamını değiştir

```markdown
## 2. İtki (5 dalga, iç yapı 5-3-5-3-5)
- **R-IMP-1** [KURAL] 2. dalga 1. dalganın başlangıcını geçemez.
- **R-IMP-2** [KURAL] 3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz.
- **R-IMP-3** [KURAL] 4. dalga 1. dalga fiyat bölgesine giremez (örtüşme yok). Bölge ve ölçüm: R-MEAS-2.
- **R-IMP-4** [KURAL] İzinli iç yapılar:
  - 1. ve 5. dalga: itki ya da diyagonal.
  - 3. dalga: yalnızca itki.
  - 2. dalga: zigzag, flat, ikili/üçlü zigzag ya da ikili/üçlü kombo. Üçgen ya da üçgenle biten kombo olamaz (R-CMB-4).
  - 4. dalga: zigzag, flat, ikili/üçlü zigzag, ikili/üçlü kombo (üçgenle biten dahil) ya da üçgen.

## 3. Diyagonal
- **R-DIA-1** [KURAL] 3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz.
- **R-DIA-2** [KURAL] Diyagonal tek yapıdır (`diagonal`); öncü ve bitiş diyagonali ayrı yapı değildir. Eski adlar (`leading_diagonal`, `ending_diagonal`) API'de ve içe aktarımda `diagonal` için takma ad olarak kabul edilir. Kama şartı yoktur: daralan yapı beklenir, trend çizgileri paralel olabilir, genişleyen diyagonal de kabul edilir. Biçim yalnızca puanı etkiler (G-DIA-2).
- **R-DIA-3** [KURAL] İç yapı 5-3-5-3-5 ya da 3-3-3-3-3 olabilir; karışık olamaz (1., 3. ve 5. dalgaların hepsi 5'li ya da hepsi 3'lü). Hangisi olduğu bilgi olarak tutulur: `diagonal_535` / `diagonal_333`.
- **R-DIA-4** [KURAL] Diyagonalin düzeltici bacakları:
  - 2. ve 4. dalga: zigzag, ikili/üçlü zigzag ya da ikili/üçlü kombo. Flat ya da üçgen olamaz.
  - 3-3-3-3-3 yapıda 1., 3. ve 5. dalga: zigzag, flat, ikili/üçlü zigzag ya da ikili/üçlü kombo. Üçgen olamaz.
  - Üçgenle biten kombo hiçbir diyagonal bacağı olamaz (R-CMB-4).
- **R-DIA-5** [KURAL] Konum: diyagonal itkinin 1. ya da 5. dalgası, 5-3-5-3-5 diyagonalin 1. ya da 5. dalgası, zigzagın A'sı, zigzagın ya da flatın C'si olabilir; 3. dalga olamaz. 5-3-5-3-5 diyagonalde 1. ve 5. dalga itki ya da diyagonal, 3. dalga yalnızca itkidir.
- **R-DIA-6** [KURAL] 2. dalga 1. dalganın başlangıcını geçemez.
- **R-DIA-7** [KURAL] 4. dalga 1. dalganın fiyat bölgesine girmek zorundadır. Bölge ve ölçüm: R-MEAS-2. R-MEAS-1'deki eşitlik kuralına istisna: 4. dalganın bitişi 1. dalganın bitişine tam değerse bölgeye girmiş sayılır.
- **R-DIA-8** [KURAL] Üçlü yapı (üçlü zigzag ya da üçlü kombo) bittikten sonra fiyat onun bitiş noktasını aynı yönde geçerse o yapı düzeltme değildir; 3-3-3-3-3 diyagonalin olası 1. dalgasıdır. Yalnızca en güncel sayımın kökünde uygulanır (recent). Diyagonalin 2–5. dalgaları etiketlenmez; sayım düzeltme sayılmaz ve "olası diyagonal 1. dalgası" işaretiyle döndürülür.
- **R-DIA-9** [KURAL] 3. dalga 1. dalganın bitişini geçer; 4. dalga 2. dalganın bitişini geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)

## 4. Düzeltmeler

### 4.1 Zigzag
- **R-ZZ-1** [KURAL] Zigzag 5-3-5 (a ve c itkisel veya diyagonal, b üçlü).
- **R-ZZ-2** [KURAL] b dalgası a'nın başlangıcını geçemez.
- **R-ZZ-3** [KURAL] c dalgası a'nın sonunu geçer. Kısalmış c (truncated) izin verilir, yalnızca c'nin 5 alt dalgası doğrulanmışsa; puanı düşürülür.

### 4.2 Flat
- **R-FLT-1** [KURAL] Flat 3-3-5. A ve B: zigzag, flat, ikili/üçlü zigzag ya da ikili/üçlü kombo. Üçgen ya da üçgenle biten kombo olamaz (R-CMB-4). C 5'lidir (itki ya da diyagonal).
- **R-FLT-2** [KURAL] B, A'nın en az 0,786'sı kadar geri alır; B/A < 0,786 ise yapı flat değildir. 0,786 ≤ B/A ≤ 1,0 ise flat düzenlidir (regular).
- **R-FLT-3** [KURAL] 1,0 < B/A < 1,236 ise flat koşandır (running); B/A ≥ 1,236 ise genişleyendir (expanded). Tür yalnızca B/A ile belirlenir. B/A için üst sınır yoktur; 1,382'nin üstü puanı düşürür (G-FLT-2).
- **R-FLT-4** [KURAL] Flat sayımının geçersizleşme seviyesi, A'nın başlangıcı ile B'nin bitişinden daha uçta olanıdır.

### 4.3 Üçgen
- **R-TRI-1** [KURAL] Üçgen 3-3-3-3-3 (a-b-c-d-e) ve her yerde yalnızca daralandır: trend çizgileri yakınsar. Bir kenarı yatay olan üçgen (yükselen, alçalan) daralan sayılır; genişleyen üçgen geçersizdir. e dalgası c'nin ötesine geçemez. Her bacak zigzag, ikili/üçlü zigzag ya da flattır; kombo ve üçgen olamaz.
- **R-TRI-2** [KURAL] Üçgenden sonra gelen dalga, bir yapıyı bitiren dalga olmalıdır. İzinli konumlar: itkinin 4. dalgası, zigzagın B'si, ikili yapıda X, üçlü yapıda yalnızca ikinci X (XX). Kombonun son bileşeni (ikilide Y, üçlüde Z) de üçgen olabilir, ama yalnızca kombonun kendisi bu konumlardan birindeyse (R-CMB-4). 2. dalga olamaz. Konumu bilinmeyen kökte üçgene izin verilmez.

### 4.4 Kompleks düzeltmeler: ortak kurallar
- **R-WXY-1** [KURAL] Kompleks düzeltme dört türdür: ikili zigzag (`double_zigzag`), üçlü zigzag (`triple_zigzag`), ikili kombo (`double_combo`), üçlü kombo (`triple_combo`). İkili yapının etiketleri W-X-Y, üçlü yapınınki W-X-Y-XX-Z'dir; daha uzun yapı yoktur. X ve XX bağlantı dalgalarıdır; kompleks yapılar dahil her düzeltme olabilirler. Tek sınır: üçlü yapıda birinci X üçgen ya da üçgenle biten kombo olamaz (R-TRI-2, R-CMB-4).
- **R-WXY-2** [KURAL] W, Y ve Z tekil desendir: zigzag, flat ya da üçgen. Kendileri ikili/üçlü zigzag ya da kombo olamaz. W üçgen olamaz. Yalnızca "düzeltici" olduğu bilinen, türü bilinmeyen bacak W, Y ya da Z olamaz. Türe göre izinli desenler: R-MZZ-1, R-CMB-1, R-CMB-2.
- **R-WXY-3** [KURAL] W, Y ve Z aynı yöndedir.
- **R-WXY-4** [KURAL] Geçersizleşme seviyesi: ikili ve üçlü zigzagda W'nin başlangıcı; komboda W'nin başlangıcı ile X'in (üçlüde X ve XX'in) bitişinden en uçta olanı.
- **R-WXY-6** [KURAL] Üçlü yapılarda ikinci X (XX), birinci X'in bittiği yeri geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)
- **R-WXY-7** [KURAL] Bir kompleks yapının doğrudan bileşenlerinde (W, X, Y, XX, Z) en fazla bir üçgen bulunur; iki X birden üçgen olamaz. Bileşenlerin içindeki üçgenler sayılmaz.

### 4.5 İkili ve üçlü zigzag
- **R-MZZ-1** [KURAL] W, Y ve (üçlüde) Z zigzagdır. Keskin düzeltmedir. Üçgen ve diyagonal bacaklarında da görülebilir.
- **R-MZZ-2** [KURAL] X, W'nin başlangıcını geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)

### 4.6 İkili ve üçlü kombo
- **R-CMB-1** [KURAL] İkili kombo: W zigzag ya da flat; Y zigzag, flat ya da üçgen. Geçerli dizilimler: zigzag-X-flat, zigzag-X-üçgen, flat-X-üçgen, flat-X-zigzag, flat-X-flat. Zigzag-X-zigzag ikili zigzagdır (R-MZZ-1). Yatay düzeltmedir.
- **R-CMB-2** [KURAL] Üçlü kombo: W zigzag ya da flat; Y zigzag ya da flat; Z zigzag, flat ya da üçgen. W, Y ve Z içinde en fazla bir zigzag bulunur. Yatay düzeltmedir.
- **R-CMB-3** [KURAL] İkili komboda X, W'nin başlangıcını geçebilir.
- **R-CMB-4** [KURAL] Kombonun yerleri:
  - Üçgenle bitmeyen kombo: itkinin 2. ve 4. dalgası, zigzagın B'si, flatın A'sı ve B'si, diyagonal bacakları, kompleks yapının X'leri (R-WXY-1).
  - Üçgenle biten kombo: yalnızca itkinin 4. dalgası, zigzagın B'si, ikili yapıda X, üçlü yapıda XX. Üçgen gibi, konumu bilinmeyen kökte de izin verilmez (R-TRI-2).
  - Hiçbir kombo üçgen bacağı olamaz.
- **R-CMB-5** [KURAL] Üçlü komboda X ve XX, W'nin başlangıcını geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)
```

### B.4 Bölüm 6

R-DEC-1 satırını değiştir:

```markdown
- **R-DEC-1** [KURAL] Birden çok geçerli sayım varsa hepsi döndürülür; kuralları en az zorlayan ve alternasyona uyan önde. Alternasyon yalnızca itkide aranır; diyagonale uygulanmaz (G-ALT-1).
```

R-DEC-5 satırının **sonuna** ekle (aynı satırda; satırın gerisi değişmez):

```markdown
 İstisna: en güncel sayımın kökü üçlü zigzag ya da üçlü kombo ise ve fiyat sayım yönünde bitişini aşarsa geçici bitiş uygulanmaz; R-DIA-8 geçerlidir.
```

### B.5 Bölüm 7: tamamını değiştir

```markdown
## 7. Yönergeler (puanlama; ihlal değildir)
G-DIA-2 ve G-FLT maddelerindeki ağırlık, çarpan ve hedefler başlangıç değeridir, Faz 21'de ayarlanacak. Değerler `config/scoring.yaml` dosyasındadır.

- **G-ALT-1** [YÖNERGE] Alternasyon: itkide 2. dalga sert ise 4. dalga yatay (veya tersi). Sert: zigzag, ikili/üçlü zigzag. Yatay: flat, üçgen, ikili/üçlü kombo. Diyagonale uygulanmaz.
- **G-FIB-1** [YÖNERGE] 2. dalga genelde 0.5–0.618; 4. dalga genelde 0.236–0.382 geri alım.
- **G-FIB-2** [YÖNERGE] 3. dalga genelde 1.618 × 1. dalga; uzamış 3. dalgada 2.618 × 1. dalga da yönergedir. 5. dalga ≈ 1. dalga veya 0.618 × (1–3 mesafesi). Yalnızca itkide uygulanır; diyagonalde uygulanmaz.
- **G-TIME-1** [YÖNERGE] Süre oranları puanlamaya girer, ihlal sayılmaz.
- **G-DIA-2** [YÖNERGE] Diyagonalde bacak boyları birbirine yakındır ve yapı daralır. Belirgin genişleyen yapının puanı düşer: 5. dalga 3.'den, 3. dalga 1.'den ve 4. dalga 2.'den uzunsa yapı genişleyendir. Ağırlık 0,20. Ağaçtaki her diyagonal düğüme uygulanır.
- **G-FLT-1** [YÖNERGE] Flatta C/A: düzenli ve koşanda genelde 1,236–1,382; daha kısa C puanı düşürmez. Genişleyende 1,236–1,382 ya da 1,618.
- **G-FLT-2** [YÖNERGE] Genişleyen flatta B/A genelde 1,236–1,382'dir. B/A > 1,382 ise puan 0,8 ile çarpılır; yapı geçersiz olmaz. Düzenli ve koşan flatta B/A puanlanmaz.
- **G-FLT-3** [YÖNERGE] (zayıf) Flatın A'sında ve B'sinde üçlü yapı (üçlü zigzag, üçlü kombo) beklenmez; varsa puan 0,95 ile çarpılır.
```

### B.6 Belge dışı: `config/scoring.yaml` başlangıç değerleri (P31.3)

Belgeye yapıştırılmaz. Anahtar adları öneridir. Kararlarda geçmeyen `sigma` değerleri bugünküyle aynı kalır.

| Ayar | Değer | Yönerge |
|---|---|---|
| `weights.diagonal_shape` (`diagonal_overlap` yerine) | 0,20 | G-DIA-2 |
| `penalties.flat_b_over_max_factor` (eşik 1,382) | 0,8 | G-FLT-2 |
| `penalties.flat_triple_leg_factor` | 0,95 | G-FLT-3 |
| `fibonacci.zigzag_b_vs_a.targets` | 0,5 / 0,618 / 0,8 | – (eski `wave_b_vs_a`) |
| `fibonacci.flat_expanded_b_vs_a.targets` | 1,236 / 1,382 | G-FLT-2 |
| `fibonacci.flat_c_vs_a.targets` (düzenli, koşan) | 1,236 / 1,382; altı cezasız | G-FLT-1 |
| `fibonacci.flat_expanded_c_vs_a.targets` | 1,236 / 1,382 / 1,618 | G-FLT-1 |
| `fibonacci.wave_c_vs_a` | Değişmez, yalnızca zigzag | – |

### B.7 Belge dışı: API alanı önerisi (P31.1, R-DIA-8)

- Alan: `ranked_counts[].possible_role`, değer `"diagonal_wave_1"` ya da `null`. `/analyze` şeması 1.7 → 1.8; yeni yapı adlarıyla aynı artışta.
- Sayımın `structure` değeri (`triple_zigzag` / `triple_combo`) değişmez. `end_provisional` bu sayımda `false` olur, çünkü R-DEC-5 istisnası işler.
- API'de ayrı bir düzeltme listesi yok. Sayım `ranked_counts` içinde kalır; istemci `possible_role` dolu olanı düzeltme olarak göstermez.

## C. Kararlar

Kullanıcı kararları, 2026-12-17. Numaralar ilk taslaktaki soru numaralarıdır.

1. **Ölçüm:** R-MEAS-2 her yapıda geçerli. Bütün başlangıç, örtüşme ve geçersizleşme denetimleri bacağın bitiş pivotuyla yapılır. P11.7'deki iç pivot denetimi ([invalidation.py](../src/elliottlens/parser/invalidation.py)) buna göre değişir. R-DEC-5'in sayım sonrası fitil denetimi aynen kalır.
2. **Üçgenle biten kombo:** yalnızca üçgenin olabileceği yerlerde: itkinin 4'ü, zigzagın B'si, ikili yapıda X, üçlü yapıda XX. Üçlü yapının birinci X'i üçgen olamaz. Sonuç: kökte üçgenle biten kombo sayımı, bugünkünün aksine, kabul edilmez.
3. **Türü bilinmeyen düzeltici bacak** W/Y/Z olamaz (bugünkü gibi).
4. **Kompleks yapılar:**
   - a) Üçlü komboda X ve XX, W'nin başlangıcını geçemez; ikili komboda geçebilir.
   - b) Üçlü kombo da yataydır.
   - c) X kombo olabilir.
   - d) En fazla bir üçgen sınırı yalnızca doğrudan bileşenlerde sayılır.
5. **Diyagonal geometrisi:**
   - a) 4'ün 1'in bitişine tam değmesi "girdi" sayılır. SOL 15m c1 bu kuraldan geçer. Aynı değme itkide de ihlal olmadığı için iki yapı da aday kalır.
   - b) 3, 1'in bitişini geçer; 4, 2'nin bitişini geçemez. Paralel çizgiler serbest; biçim G-DIA-2.
6. **5-3-5-3-5 diyagonal:** 1 ve 5 itki ya da diyagonal, 3 yalnızca itki.
7. **Puanlar:** B.5 ve B.6'daki değerler. Hepsi başlangıç değeri, Faz 21'de ayarlanacak.
8. **Geçersizleşme seviyesi:** flatta A'nın başı ile B'nin bitişinden daha uçta olanı; komboda W'nin başı ile X'lerin bitişinden en uçta olanı. Üçlü komboda X'ler W'nin başını geçemediği için (4a) seviye her zaman W'nin başıdır.
9. **Üçgen** her yerde yalnızca daralan; bir kenarı yatay olan daralan sayılır. R-TRI-3 gereksiz kaldı ve çıkarıldı.
10. **R-DIA-8** üçlü zigzag ve üçlü kombo için geçerli; R-DEC-5'e istisna. Yalnızca en güncel (kök, recent) sayımda uygulanır. 2–5 etiketlenmez; sayım düzeltme sayılmaz ve işaretle döner.

## D. Açık sorular

1. **R-DIA-8: arada geri çekilme şart mı?** Fiyat üçlü yapının bitişini iki yoldan geçebilir: önce bir geri çekilme (olası 2. dalga) olur ve sonra geçer, ya da Z dalgası hiç dönmeden uzar. İkincisinde 2. dalga yoktur ve bitiş noktası henüz gerçek bitiş değildir.
   - Taslak: karardaki gibi ayrım yok; iki durumda da R-DIA-8 işler.
   - Seçenekler: (a) ayrım yok; (b) bitişten sonra karşı yönde en az bir pivot varsa R-DIA-8, yoksa R-DEC-5'in geçici bitişi.
   - Öneri: (b).
2. **G-FIB-1 diyagonalde uygulansın mı?** 4. dalga için 0,236–0,382 hedefi, zorunlu örtüşmeyle (R-DIA-7) çekişiyor. Örnek: 1 = 10, 2 = 5, 3 = 9 birimse 4'ün 1'in bitişine değmesi için en az 4 birim, yani 3'ün 0,44'ü kadar geri alması gerekir. Kural zorunlu kıldığı derinliği puan cezalandırır.
   - Taslak: bugünkü gibi uygulanıyor.
   - Öneri: 2. dalga hedefi kalsın, 4. dalga hedefi diyagonalde puanlanmasın.
