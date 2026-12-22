# ElliottLens – Elliott Kural Belgesi (tek doğruluk kaynağı)

Sürüm: v1 (taslak). Düzenleyen: YALNIZCA insan. Ajan bu dosyayı değiştirmez; eksik veya belirsiz bulursa `PROGRESS.md` > "Kural soruları"na yazar.
`TODO(user)` = varsayılan değer önerilmiştir, onayın veya düzeltmen gerekir.
Etiketler: **[KURAL]** ihlali sayımı geçersiz kılar; **[YÖNERGE]** yalnızca puanı etkiler. Etiketi yazılmamış maddelerde `R-` kimlikleri KURAL, `G-` kimlikleri YÖNERGE'dir.
Fiyat yönü: "yukarı" = fiyat artışı. Tüm karşılaştırmalar fiyat üzerinden yapılır (piksel y'si değil).

## 1. Ölçüm ve pivot
- **R-MEAS-1** Karşılaştırmalarda yalnızca fitil (high/low) kullanılır, tolerans yoktur. Tam eşitlik ihlal sayılmaz; yalnızca aşma ihlaldir.
- **R-MEAS-2** [KURAL] Her yapıda bir sayımın kendi bacaklarıyla yapılan başlangıcı geçme, örtüşme ve geçersizleşme denetimleri bacağın BİTİŞ pivotunun fiyatıyla yapılır (zigzagın B'si, X ve üçgen bacakları dahil). Bacağın içindeki daha uç bir fiyat ihlal sayılmaz (5 dalgalı bacakta, aralık analizinde 3 dalgalı bacakta da, ayrıca R-UC-5 uygulanır). "1. dalganın fiyat bölgesi", 1. dalganın başlangıç ve bitiş pivotları arasındaki fiyat aralığıdır; 4. dalga bu bölgeye ancak bitiş pivotuyla girer. Sayım bittikten sonraki fiyatla yapılan denetim ayrıdır ve mumların fitiliyle yapılır (R-DEC-5).
- **R-UC-5** [KURAL] 5 dalgalı bir bacak (itki, diyagonal ya da 5 dalga gereken yerdeki doğrulanmamış bacak) uçta başlar ve uçta biter. 5 dalgalı kök de buna uyar. 3 dalgalı bacaklarda bu şart yoktur. Bir bacak, iki uç mumu arasındaki hiçbir mumun fitili başlangıç ya da bitiş fiyatını geçmiyorsa uçta başlar ve biter; eşitlik geçme sayılmaz.
  - Kapsam: Bacak bittikten sonraki hareket bu kurala girmez; 5. dalgadan sonraki flat'in B dalgası 5'in ucunu aşabilir.
  - İstisna: İtkide 4. dalga flat ise, bu flat'in B dalgası 5. dalganın ucunu aşabilir; 5. dalganın 3. dalganın ucunu geçmesi şarttır. İstisna yalnızca iç yapısı görülen itkide uygulanır.
  - Aralık analizinde bu şart 3 dalgalı bacaklarda da aranır. İstisna yalnızca iç yapısı görülen bacaktadır: flat'in B dalgası bacağın başlangıcını, üçgenin iç dalgaları bacağın bitişini aşabilir.
- **R-PIV-1** Bir mum, çevresindeki N muma (her iki yan) göre en uç high ise tepe, en uç low ise dip pivotudur. Birden çok N ile çok ölçekli pivot çıkarılır.
- **R-PIV-2** Fitilleri tam eşit ikili tepe/dip: pivot motoru ikisini de aday olarak işaretler (`tie_group`). Seçim sayım katmanında, iç sayıma veya önceki yapının parçası olup olmamasına göre yapılır. Bir sayım ölçeğinde eşit fitil seçeneklerinin çarpımı 1024'ü aşarsa, her eşit fitil grubunda komşu iki bacağından daha çoğunun iç yapısı doğrulanan mum seçilir; eşitlikte ilk mum alınır. Sonuç 'varyantlar kesildi' diye işaretlenir.
- **R-PIV-3** Pivotlar sırayla tepe/dip olarak değişir. Ardışık aynı tip pivotta uç olan korunur.
- **R-PIV-4** Anlamlılık: pivotlar arası salınım 2 × ATR(14)'ten küçükse üst derece pivotu sayılmaz, alt dereceye ait kalır. Çok ölçek (N) mantığı korunur. ATR(14), salınımın bitiş pivotunun barında ölçülür. Küçük salınımda her iki uç pivot birden düşer (tepe/dip sırası bozulmaz, R-PIV-3). Filtre yalnızca üst ölçeklere (2N, 4N) uygulanır; temel N filtresiz kalır. ATR(14) tanımsız olan ilk 13 barda salınım filtrelenmez, korunur.
- **R-PIV-5** Otomatik ölçek seçimi: kullanıcı N vermediyse N adayları 5–30 arasından seçilir; temel ölçekte 1000 mum başına 20–60 pivot veren en küçük N kullanılır. Kullanıcı N verirse otomatik seçim yapılmaz. Hiçbir N adayı 20–60/1000 aralığına girmezse, aralığa en yakın yoğunluğu veren N seçilir (eşitlikte küçük N). Adaylar 5–30 arasındaki tüm tam sayılardır. Aralık analizi istisnası: kullanıcının seçtiği aralık analiz edilirken (kullanıcı N vermediyse) N = max(2, ⌊seçimin mum sayısı / 25⌋), en çok 5 kullanılır. Seçimin iki yanındaki pay mumları bu sayıya girmez. Seçim en az 20 mumdur; daha kısa seçim analiz edilmez. Canlı analiz ve oturumlarda istisna uygulanmaz. Aralık analizi otomatik N'ye ek olarak N = 9 ile de yapılır; aynı yapı ve noktalar tek sayımdır, liste R-DEC-6 ile sıralanır. Aralık analizinde başlangıç ve bitiş seçimin dışına çıkmaz. Başlangıç, seçilen başa en yakın gerçek dönüştür ve yönü belirler: dipse yukarı, tepeyse aşağı sayılır. Bitiş, seçimin son %10'undaki ters uçtur; orada gerçek dönüş yoksa son %25'ine bakılır. Bitiş, yukarı sayımda başlangıçtan yüksek, aşağı sayımda alçak olmalıdır; son %25'te böyle bir gerçek dönüş yoksa bu başlangıç atlanır, sonraki gerçek dönüşe geçilir. Her sayım bu başlangıçtan başlamak zorundadır. Bitişe varmadan biten sayımlar ayrı bölümde verilir.
- **R-PIV-6** Aynı mumda hem tepe hem dip pivotu oluşuyorsa mum içi sıra bilinmez. O ölçekte bu mumdan başlayan veya biten bacaklar doğrulanmaz (başka bir ölçekte doğrulanabilir). Engel, dış mumu uç olarak taşıyan ya da içinden geçen bacağa uygulanır. Pivotlar değiştirilmez.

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
- **R-DIA-8** [KURAL] Üçlü yapı (üçlü zigzag ya da üçlü kombo) bittikten sonra fiyat onun bitiş noktasını aynı yönde geçerse o yapı düzeltme değildir; 3-3-3-3-3 diyagonalin olası 1. dalgasıdır. Koşul: bitiş ile aşma arasında karşı yönde en az bir pivot oluşmuştur. Oluşmamışsa Z dalgası uzuyordur ve geçici bitiş geçerlidir (R-DEC-5). Yalnızca en güncel sayımın kökünde uygulanır (recent). Diyagonalin 2–5. dalgaları etiketlenmez; sayım düzeltme sayılmaz ve "olası diyagonal 1. dalgası" işaretiyle döndürülür.
- **R-DIA-9** [KURAL] 3. dalga 1. dalganın bitişini geçer; 4. dalga 2. dalganın bitişini geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)

## 4. Düzeltmeler

### 4.1 Zigzag
- **R-ZZ-1** [KURAL] Zigzag 5-3-5 (a ve c itkisel veya diyagonal, b üçlü).
- **R-ZZ-2** [KURAL] b dalgası a'nın başlangıcını geçemez.
- **R-ZZ-3** [KURAL] c dalgası a'nın sonunu geçer. Kısalmış c (truncated) izin verilir, yalnızca c'nin 5 alt dalgası doğrulanmışsa; puanı düşürülür.

### 4.2 Flat
- **R-FLT-1** [KURAL] Flat 3-3-5. A ve B: zigzag, flat, ikili/üçlü zigzag ya da ikili/üçlü kombo. Üçgen ya da üçgenle biten kombo olamaz (R-CMB-4). C 5'lidir (itki ya da diyagonal).
- **R-FLT-2** [KURAL] B, A'nın en az 0,786'sı kadar geri alır; B/A < 0,786 ise yapı flat değildir. 0,786 ≤ B/A ≤ 1,0 ise flat düzenlidir (regular); B/A < 0,80 ise geçerli kalır ama puanı düşer (G-FLT-4).
- **R-FLT-3** [KURAL] 1,0 < B/A < 1,236 ise flat koşandır (running); B/A ≥ 1,236 ise genişleyendir (expanded). Tür yalnızca B/A ile belirlenir. B/A için üst sınır yoktur; 1,382'nin üstü puanı düşürür (G-FLT-2).
- **R-FLT-4** [KURAL] Flat sayımının geçersizleşme seviyesi, A'nın başlangıcı ile B'nin bitişinden daha uçta olanıdır.

### 4.3 Üçgen
- **R-TRI-1** [KURAL] Üçgen 3-3-3-3-3 (a-b-c-d-e) ve her yerde yalnızca daralandır: trend çizgileri yakınsar. Bir kenarı yatay olan üçgen (yükselen, alçalan) daralan sayılır; genişleyen üçgen geçersizdir. e dalgası c'nin ötesine geçemez. Her bacak zigzag, ikili/üçlü zigzag ya da flattır; kombo ve üçgen olamaz.
- **R-TRI-2** [KURAL] Üçgenden sonra gelen dalga, bir yapıyı bitiren dalga olmalıdır. İzinli konumlar: itkinin 4. dalgası, zigzagın B'si, ikili yapıda X, üçlü yapıda yalnızca ikinci X (XX). Kombonun son bileşeni (ikilide Y, üçlüde Z) de üçgen olabilir, ama yalnızca kombonun kendisi bu konumlardan birindeyse (R-CMB-4). 2. dalga olamaz. Konumu bilinmeyen kökte üçgene izin verilmez. İki istisna: (1) aralık analizinde kökteki üçgen geçerlidir ve "olası 4/B/X" olarak işaretlenir; (2) etiket denetiminde kullanıcının kökteki üçgen etiketi ihlal sayılmaz. Canlı analiz ve oturumlarda istisna uygulanmaz. Üçgenle biten kombo kökte her yerde yasaktır (R-CMB-4).

### 4.4 Kompleks düzeltmeler: ortak kurallar
- **R-WXY-1** [KURAL] Kompleks düzeltme dört türdür: ikili zigzag (`double_zigzag`), üçlü zigzag (`triple_zigzag`), ikili kombo (`double_combo`), üçlü kombo (`triple_combo`). İkili yapının etiketleri W-X-Y, üçlü yapınınki W-X-Y-XX-Z'dir; daha uzun yapı yoktur. X ve XX bağlantı dalgalarıdır; kompleks yapılar dahil her düzeltme olabilirler. Tek sınır: üçlü yapıda birinci X üçgen ya da üçgenle biten kombo olamaz (R-TRI-2, R-CMB-4).
- **R-WXY-2** [KURAL] W, Y ve Z tekil desendir: zigzag, flat ya da üçgen. Kendileri ikili/üçlü zigzag ya da kombo olamaz. W üçgen olamaz. Yalnızca "düzeltici" olduğu bilinen, türü bilinmeyen bacak W, Y ya da Z olamaz. Türe göre izinli desenler: R-MZZ-1, R-CMB-1, R-CMB-2.
- **R-WXY-3** [KURAL] W, Y ve Z aynı yöndedir.
- **R-WXY-4** [KURAL] Geçersizleşme seviyesi dört türde de W'nin başlangıcıdır.
- **R-WXY-6** [KURAL] Üçlü yapılarda ikinci X (XX), birinci X'in bittiği yeri geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)
- **R-WXY-7** [KURAL] Bir kompleks yapının doğrudan bileşenlerinde (W, X, Y, XX, Z) en fazla bir üçgen bulunur; iki X birden üçgen olamaz. Bileşenlerin içindeki üçgenler sayılmaz.

### 4.5 İkili ve üçlü zigzag
- **R-MZZ-1** [KURAL] W, Y ve (üçlüde) Z zigzagdır. Keskin düzeltmedir. Üçgen ve diyagonal bacaklarında da görülebilir.
- **R-MZZ-2** [KURAL] X (üçlüde X ve XX), W'nin başlangıcını geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)

### 4.6 İkili ve üçlü kombo
- **R-CMB-1** [KURAL] İkili kombo: W zigzag ya da flat; Y zigzag, flat ya da üçgen. Geçerli dizilimler: zigzag-X-flat, zigzag-X-üçgen, flat-X-üçgen, flat-X-zigzag, flat-X-flat. Zigzag-X-zigzag ikili zigzagdır (R-MZZ-1). Yatay düzeltmedir.
- **R-CMB-2** [KURAL] Üçlü kombo: W zigzag ya da flat; Y zigzag ya da flat; Z zigzag, flat ya da üçgen. W, Y ve Z içinde en fazla bir zigzag bulunur. Yatay düzeltmedir.
- **R-CMB-3** [KURAL] X (üçlüde X ve XX), W'nin başlangıcını geçemez. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)
- **R-CMB-4** [KURAL] Kombonun yerleri:
  - Üçgenle bitmeyen kombo: itkinin 2. ve 4. dalgası, zigzagın B'si, flatın A'sı ve B'si, diyagonal bacakları, kompleks yapının X'leri (R-WXY-1).
  - Üçgenle biten kombo: yalnızca itkinin 4. dalgası, zigzagın B'si, ikili yapıda X, üçlü yapıda XX. Üçgen gibi, konumu bilinmeyen kökte de izin verilmez (R-TRI-2).
  - Hiçbir kombo üçgen bacağı olamaz.

## 5. Fraktal tutarlılık
- **R-FRC-1** İtkisel bacak 5, düzeltici bacak 3 alt dalgaya bölünür.
- **R-FRC-2** İç yapı net seçilemiyorsa ve geometrik olarak bariz 3'lü görünüyorsa, bacak düzeltici sayılır (herhangi bir düzeltici yapı).
- **R-FRC-3** İç yapısı doğrulanmamış bir bacak "5'li" etiketlenemez; sonuç "belirsiz" olur.
- **R-FRC-4** Bir bacak, bir alt ölçeğin pivotlarıyla doğrulanır. Alt ölçekte 3 bacak görünüyorsa düzeltici sayılır; 5 görünüyorsa 5'li olarak doğrulanır. En alt ölçekte iç pivot yoksa bacak "taban derece, doğrulanmamış" diye işaretlenir. Üst derecedeki hiçbir bacak, doğrulanmadan itkisel (5'li) etiketlenemez. Doğrulama için kullanılan alt ölçekler temel N'in altına da inebilir (N/2, N/4, en az N=2). N/2 ve N/4 tam sayı bölmesiyle hesaplanır (aşağı yuvarlama; N=15 → 7 ve 3), en az 2. Bu ince ölçekler yalnızca bacak doğrulaması içindir; sayım ağacındaki üst derece yapısını değiştirmez. Alt ölçeğe iniş: bacak, atomik olmadığı ilk ölçekte doğrulanamazsa ya da o ölçekte R-PIV-6 engeli varsa, R-FRC-4 kümesindeki (N/2, N/4, aşağı yuvarlama, en az 2) bir sonraki ince ölçekte denenir. Küme dışına inilmez, sayım derecesi değişmez. Bacak doğrulandığı ölçeği `verified_scale` olarak taşır.
- **R-FRC-5** (alt zaman dilimiyle doğrulama): Bir bacak R-FRC-4'ün ölçeklerinin hiçbirinde doğrulanamazsa ya da R-PIV-6 engeli varsa ve girdide alt zaman dilimi mumları bulunuyorsa, bacak bu mumlarla doğrulanır.
  - Alt zaman dilimi, analiz edilen zaman diliminin tam böleni olmalıdır. Yalnızca bir alt zaman dilimi kullanılır.
  - Bacağın uçları, ilgili mumun içinde alt verideki uç fiyatın (H için en yüksek high, L için en düşük low) bulunduğu mumdur. Aynı uç fiyat birden çok alt mumda varsa en erken olanı seçilir.
  - İç yapı bu iki uç arasında doğrulanır: 5'li bacağın içi 5, 3'lü bacağın içi 3. Ölçekler alt mum birimindedir ve R-FRC-4 dizisiyle aynı sayılardır (N/2, N/4, aşağı yuvarlama, en az 2; N sayım ölçeği).
  - Doğrulanan bacak verified_timeframe ve verified_scale taşır. Sayım derecesi ve etiketler değişmez.
  - R-PIV-6 engeli yalnızca o mumdaki tepe ve dibe bağlı bacaklar için, alt veri tepe ile dibin sırasını gösteriyorsa kalkar. Sıra sayımın gerektirdiğinin tersiyse bacak doğrulanmaz. Tepe ve dip alt veride de aynı mumdaysa engel sürer.
  - Alt veri yoksa ya da bacak alt veride de doğrulanamazsa R-FRC-3 geçerlidir.

## 6. Karar prosedürü
- **R-DEC-1** [KURAL] Birden çok geçerli sayım varsa hepsi döndürülür; kuralları en az zorlayan ve alternasyona uyan önde. Alternasyon yalnızca itkide aranır; diyagonale uygulanmaz (G-ALT-1).
- **R-DEC-2** Hiçbir sayım kurallara uymuyorsa yapı düzeltici/belirsizdir; itkiye sığdırılmaz.
- **R-DEC-2a** [KURAL] İsteğe bağlı tanı listesi: tek ihlali R-FRC-3 olan aday (bütün fiyat kurallarına uyar, en az bir bacağının iç yapısı doğrulanamaz) "iç yapısı doğrulanamadı" listesinde ayrıca gösterilebilir. Bu aday sayım değildir: kesin etiketle gösterilmez, etiket kümesine kaydedilmez; sayım listesine, puanlara ve sıraya girmez. Seçildiğinde soluk ve soru işaretli (ör. W?, 3?) taslak etiketle gösterilebilir. Doğrulanmış ama ters türde olan bacak (5 gereken yerde 3) eksik doğrulama sayılmaz; o aday listeye girmez. Aynı ilk pivot, son pivot ve yapıda sayımlarla aynı sıralamada (R-DEC-5, R-DEC-6) en çok ilk 3 aday kalır; liste bu sırayla verilir ve en çok 10 adaydır. Aynı ilk ve son pivotta geçerli bir sayım varsa aday "aynı uçlarda doğrulanmış sayım var" uyarısını taşır. Her doğrulanamayan bacak nedenini taşır: bacak çok kısa (R-FRC-4), ölçekte iç pivot yok (R-FRC-4), dış mum (R-PIV-6), iç sayım doğrulanmadı (R-FRC-3).
- **R-DEC-3** Pivot sayıma uydurulmaz; sayım pivotlara uydurulur.
- **R-DEC-4** Veri kesikse (başlangıç görünmüyorsa) ilgili kısım "olası" işaretlenir. Yalnızca BAŞLANGIÇ kesikliği için geçerlidir.
- **R-DEC-5** Devam eden son dalga: veri son mumda bitiyorsa son bacak tamamlanmamış olabilir. Kurallar tamamlanmış kısımda uygulanır, son dalga `in_progress` işaretlenir ve geçersizleşme seviyesi son fiyatla karşılaştırılır (aşılmışsa sayım geçersiz uyarısı). Geçersizleşme seviyesinin 'aşılması': sayım bittikten sonraki herhangi bir mumun fitilinin seviyeyi geçmesidir (eşitlik hariç, R-MEAS-1). Recent bitişi: recent modunda sayım son pivotta ya da bir önceki pivotta bitebilir; koşul, bitiş pivotunun türünün sayımın son hareket yönüyle uyumlu olmasıdır (aşağı → L, yukarı → H). Bitişten sonraki salınım `in_progress` kuyruğudur: etiketlenmez, doğrulanmaz, sayım düğümü değildir. Fiyat geçersizleşmesi yine son muma kadar tüm mumlarla kontrol edilir. Geçici bitiş: bitiş pivotundan sonra fiyat, sayım yönünde bitiş pivotunu aşmışsa (aşağı sayımda daha düşük low, yukarı sayımda daha yüksek high) son dalga açık sayılır. Sayım geçerli kalır ve bu durum geçersizleşme sayılmaz; sayım `end_provisional: true` taşır. Arayüzde son etiket soru işaretiyle gösterilir (ör. "5?", "C?"). İstisna: en güncel sayımın kökü üçlü zigzag ya da üçlü kombo ise ve fiyat, arada karşı yönde en az bir pivot oluştuktan sonra sayım yönünde bitişini aşarsa geçici bitiş uygulanmaz; R-DIA-8 geçerlidir.
- **R-DEC-6** Geçerli sayımlar önce kapsama (kapsadığı pivot/zaman aralığı, geniş olan önde), sonra puana göre sıralanır. Kısa alt aralıklar alternatif olarak kalır. Kapsam = sayım başlangıcı → sayım bitişi (`in_progress` kuyruğu kapsama girmez, R-DEC-5). Kapsam ve puan eşitse son pivotta biten önce gelir. `end_provisional` sıralamayı etkilemez (R-DEC-5).
- **R-DEC-7** Sayım bir ağaçtır. Her bacak için doğrulanmış alt derece sayımı varsa o da çizilir. Doğrulanamayan alt yapı etiketsiz bırakılır (R-FRC-3, R-FRC-4).
- **R-DEC-8** Kurallara uyan hiç sayım yoksa, yalnızca R-UC-5 yüzünden elenen sayımların en iyisi yedek sayım olarak ayrıca verilir. En iyisi R-DEC-6 sırasıyla seçilir. Yedek sayım geçerli sayılmaz ve R-UC-5 uyarısıyla gösterilir. Canlı analizde ve aralık analizinde uygulanır. Fiyatla geçersizleşmiş bir sayım yedek olamaz. Aralık analizinde baştan sona uyan sayım yoksa, bitişe varmayan geçerli sayımlar olsa bile yedek sayım verilir. Aralık analizinde yedek sayımın 3 dalgalı bacakları R-UC-5'e uymak zorundadır.

## 7. Yönergeler (puanlama; ihlal değildir)
G-DIA-2 ve G-FLT maddelerindeki ağırlık, çarpan ve hedefler başlangıç değeridir, Faz 21'de ayarlanacak. Değerler `config/scoring.yaml` dosyasındadır.

- **G-ALT-1** [YÖNERGE] Alternasyon: itkide 2. dalga sert ise 4. dalga yatay (veya tersi). Sert: zigzag, ikili/üçlü zigzag. Yatay: flat, üçgen, ikili/üçlü kombo. Diyagonale uygulanmaz.
- **G-FIB-1** [YÖNERGE] 2. dalga genelde 0.5–0.618; 4. dalga genelde 0.236–0.382 geri alım. Yalnızca itkide uygulanır; diyagonalde uygulanmaz.
- **G-FIB-2** [YÖNERGE] 3. dalga genelde 1.618 × 1. dalga; uzamış 3. dalgada 2.618 × 1. dalga da yönergedir. 5. dalga ≈ 1. dalga veya 0.618 × (1–3 mesafesi). Yalnızca itkide uygulanır; diyagonalde uygulanmaz.
- **G-TIME-1** [YÖNERGE] Süre oranları puanlamaya girer, ihlal sayılmaz.
- **G-DIA-2** [YÖNERGE] Diyagonalde bacak boyları birbirine yakındır ve yapı daralır. Belirgin genişleyen yapının puanı düşer: 5. dalga 3.'den, 3. dalga 1.'den ve 4. dalga 2.'den uzunsa yapı genişleyendir. Ağırlık 0,20. Ağaçtaki her diyagonal düğüme uygulanır.
- **G-FLT-1** [YÖNERGE] Flatta C/A: düzenli ve koşanda genelde 1,236–1,382; daha kısa C puanı düşürmez. Genişleyende 1,236–1,382 ya da 1,618.
- **G-FLT-2** [YÖNERGE] Genişleyen flatta B/A genelde 1,236–1,382'dir. B/A > 1,382 ise puan 0,8 ile çarpılır; yapı geçersiz olmaz. Düzenli ve koşan flatta B/A puanlanmaz (istisna: G-FLT-4).
- **G-FLT-3** [YÖNERGE] (zayıf) Flatın A'sında ve B'sinde üçlü yapı (üçlü zigzag, üçlü kombo) beklenmez; varsa puan 0,95 ile çarpılır.
- **G-FLT-4** [YÖNERGE] Düzenli flatta B/A genelde en az 0,80'dir. 0,786 ≤ B/A < 0,80 ise puan 0,9 ile çarpılır; yapı geçersiz olmaz. 0,80 ≤ B/A ≤ 1,0 ise çarpan uygulanmaz. G-FLT-2'deki "düzenli flatta B/A puanlanmaz" hükmünün tek istisnasıdır.
- **G-HRM-1** Geometrik uyum oranı sayımın yanında bilgi olarak gösterilir; sıraya, puana ve elemeye girmez.

## 8. Kullanıcı eklemeleri
(Buraya yaz; kimlik ver: R-USR-1, R-USR-2 ...)
