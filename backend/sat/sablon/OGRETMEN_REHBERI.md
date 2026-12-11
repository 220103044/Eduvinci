# Soru yükleme rehberi (hocalar için)

> **Tam sınav (şema 1.1):** Okuma-Yazma (`"section": "rw"`, modül başına 27 soru, 32 dk) ve Matematik (`"section": "math"`, modül başına 22 soru, 35 dk) aynı dosyada yüklenir. Okuma-Yazma sorularında metin `passage` alanına, soru kökü `stem` alanına yazılır; boşluk `______`, altı çizili kısım `<u>...</u>`, kalın `**...**`, madde işareti `• ` ile gösterilir. Okuma-Yazma'da yalnız `mcq` olur ve alanlar `craft_and_structure`, `information_and_ideas`, `standard_english_conventions`, `expression_of_ideas`'dır. Matematikte herkes aynı Modül 2'yi çözecekse modül adı `m2` (sabit) olur; zor/kolay ayrımı için `m2_easy`/`m2_hard` kullanılır. Bölüm süresi ve Okuma-Yazma yönlendirme eşiği dosyanın başındaki `sections` ayarından gelir. Aşağıdaki anlatım Matematik içindir; `section` yazılmayan sorular Matematik sayılır (şema 1.0 hâlâ geçerli).

Her test için **tek bir .json dosyası** ve şekiller için **figures/** klasörü hazırlanır. `soru_sablonu.json` dosyasındaki örnekleri kopyalayıp doldurun.

## Bir modül = 22 soru
- `m1`: Modül 1 (kolay, orta, zor karışık; kolaydan zora sıralı)
- `m2_easy`: Modül 1'de zayıf kalanlara gelecek **daha kolay** Modül 2
- `m2_hard`: Modül 1'de güçlü olanlara gelecek **daha zor** Modül 2
Her modülde yaklaşık 17 çoktan seçmeli (`mcq`) + 5 sayı yazılan (`spr`) soru olsun.

## Alanlar
| Alan | Anlamı |
|---|---|
| `id` | Benzersiz kod, örn. `T03-M1-05` |
| `module` / `position` | Hangi modül ve kaçıncı soru (1–22) |
| `type` | `mcq` (A–D) veya `spr` (sayı yazılır) |
| `domain` | `algebra`, `advanced_math`, `problem_solving_data_analysis`, `geometry_trigonometry` |
| `teacher_difficulty` | `easy`, `medium`, `hard` (sizin tahmininiz) |
| `stem` | Soru metni. Matematik için `$...$` içinde LaTeX: `$x^2$`, `$\frac{3}{4}$`, `$\sqrt{2x+9}$` |
| `figure` / `figure_alt` | Şekil/grafik dosya adı ve 1 cümle açıklaması. Şekil yoksa `null` |
| `choices` | Sadece `mcq`: `A, B, C, D`. `spr` için `null` |
| `answer` | `mcq`: harf (`"C"`). `spr`: sayı (`"1.5"`, `"3/2"`, `"-49"`) |
| `extra_accepted` | İsteğe bağlı: kabul edilecek ek biçimler |
| `explanation` | Kısa çözüm |

## Kurallar
- `spr` cevabı tamsayı, ondalık veya `a/b` kesri olmalı. Sistem 1.5 = 3/2 = 1,5 eşdeğerliğini kendisi tanır; birim, % veya virgül ayracı yazmayın.
- Tablo/grafik varsa **şekil dosyası olarak** (PNG, en az 1000 piksel genişlik) ekleyin; metin içine yapıştırmayın.
- `answer` her zaman bir şıkla eşleşmeli, aynı metinli iki şık olmamalı.
- Tüm sorular **özgün** olmalı. College Board'un resmî soruları kopyalanamaz.
- Dosyayı kontrol etmek için: `python -I backend/sat/validate_questions.py dosya.json figures/`
