import React, { useEffect } from "react";
import { Link } from "react-router-dom";

const UPDATED = "11 Aralık 2026";

const Section = ({ n, title, children }) => (
  <section className="mt-10">
    <h2 className="font-serif text-2xl text-[#0F1B2D]">{n}. {title}</h2>
    <div className="mt-3 space-y-3 text-[15px] leading-relaxed text-[#3a3a3a]">{children}</div>
  </section>
);

const Row = ({ a, b, c }) => (
  <tr className="border-t border-[#0F1B2D]/10 align-top">
    <td className="py-3 pr-4 font-medium text-[#0F1B2D]">{a}</td>
    <td className="py-3 pr-4">{b}</td>
    <td className="py-3">{c}</td>
  </tr>
);

export default function Kvkk() {
  useEffect(() => { document.title = "KVKK Aydınlatma Metni | EduVinci"; }, []);
  return (
    <div className="bg-[#F7F5F0]">
      <article className="mx-auto max-w-3xl px-5 py-14 md:py-20" data-testid="kvkk-page">
        <div className="overline">6698 sayılı Kanun · Madde 10</div>
        <h1 className="mt-3 font-serif text-4xl tracking-tight text-[#0F1B2D] md:text-5xl">
          Kişisel Verilerin Korunması Aydınlatma Metni
        </h1>
        <p className="mt-4 text-sm text-[#5A5A5A]">
          Son güncelleme: {UPDATED} · Bu metin, ücretsiz SAT seviye belirleme sınavı (
          <Link to="/sat-deneme" className="underline">/sat-deneme</Link>) ve web sitemiz üzerinden toplanan veriler içindir.
          Danışmanlık hizmet sözleşmesi kapsamındaki veriler için ayrıca verilen aydınlatma metni geçerlidir.
        </p>

        <Section n={1} title="Veri sorumlusu">
          <p>
            <b>Edu Vinci – Yurt Dışı Eğitim Danışmanlığı</b> (yetkili: Sevilay Boğatemur)<br />
            Cemalpaşa Mah. Gazipaşa Blv. No: 20 İç Kapı No: 11, Seyhan/Adana<br />
            Telefon: +90 532 580 06 56 · E-posta: <a className="underline" href="mailto:eduvincitaly@gmail.com">eduvincitaly@gmail.com</a>
          </p>
        </Section>

        <Section n={2} title="İşlenen kişisel veriler">
          <ul className="list-disc space-y-1.5 pl-5">
            <li><b>Kimlik:</b> ad soyad.</li>
            <li><b>İletişim:</b> e-posta adresi, telefon numarası.</li>
            <li><b>Sınav verisi:</b> verdiğin cevaplar, modül süreleri, hesaplanan puanlar ve konu analizi.</li>
            <li>
              <b>İşlem güvenliği:</b> IP adresin yalnızca geri döndürülemez (tuzlanmış özet) biçimde saklanır; ayrıca denemenin
              başlangıç zamanı ve tarayıcıya kaydedilen oturum numarası tutulur.
            </li>
            <li><b>Tercih:</b> ticari elektronik ileti izni verip vermediğin ve zamanı.</li>
          </ul>
          <p>Özel nitelikli kişisel veri (sağlık, biyometrik vb.) işlenmez. Sınav sırasında kamera, mikrofon veya konum verisi alınmaz.</p>
        </Section>

        <Section n={3} title="İşleme amaçları ve hukuki sebepler">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr className="text-[11px] uppercase tracking-[0.14em] text-[#5A5A5A]">
                  <th className="pb-2 pr-4">Amaç</th><th className="pb-2 pr-4">Hukuki sebep (KVKK m.5)</th><th className="pb-2">Açıklama</th>
                </tr>
              </thead>
              <tbody>
                <Row a="Sınavın yürütülmesi, puanın hesaplanması ve sonucun e-postana iletilmesi"
                     b="m.5/2-c — sözleşmenin kurulması veya ifası"
                     c="Ücretsiz sınav hizmetini sunmak için bu verilerin işlenmesi gerekir." />
                <Row a="Aynı kişinin sınavı tekrar tekrar çözmesinin önlenmesi, kötüye kullanımın ve güvenlik ihlallerinin engellenmesi"
                     b="m.5/2-f — meşru menfaat"
                     c="Hizmetin adil ve sınırlı kullanılması için e-posta, telefon ve IP özeti karşılaştırılır; temel hak ve özgürlüklerine zarar vermeyecek ölçüdedir." />
                <Row a="Uyuşmazlık halinde hakkın tesisi, kullanılması veya korunması" b="m.5/2-e" c="Hizmetin kullanıldığına dair kayıtlar bu amaçla saklanabilir." />
                <Row a="Bu sınavın sonucu hakkında seni arayarak veya yazarak bilgilendirmek, yurt dışı eğitim danışmanlığı tanıtımı yapmak"
                     b="Açık rıza (m.5/1) ve 6563 sayılı Kanun kapsamındaki ticari elektronik ileti onayı"
                     c="Yalnızca formdaki isteğe bağlı kutuyu işaretlersen. Onay vermemen sınavı kullanmanı veya sonucunu almanı etkilemez." />
              </tbody>
            </table>
          </div>
          <p>
            Sonucun e-postana gönderilmesi, sınavın kendisinin bir parçasıdır ve ticari elektronik ileti sayılmaz. Tanıtım
            niteliğindeki iletiler yalnızca onay vermen halinde gönderilir.
          </p>
        </Section>

        <Section n={4} title="Verilerin toplanma yöntemi">
          <p>Veriler, web sitemizdeki sınav formu ve sınav arayüzü aracılığıyla, tamamen elektronik ve kısmen otomatik yollarla doğrudan senden toplanır.</p>
        </Section>

        <Section n={5} title="Verilerin aktarıldığı kişiler ve yurt dışına aktarım">
          <p>
            Verilerin, yukarıdaki amaçlarla ve KVKK m.8 ile m.9’a uygun olarak, hizmetin teknik altyapısını sağlayan aşağıdaki
            hizmet sağlayıcılara (veri işleyen) aktarılır. Bu sağlayıcıların sunucuları yurt dışında bulunduğundan, verilerin yurt
            dışına aktarılması söz konusudur. Aktarım, Kanun’un 9. maddesindeki rejime uygun biçimde (yeterlilik kararı,
            standart sözleşme veya diğer uygun güvenceler) yapılır.
          </p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead>
                <tr className="text-[11px] uppercase tracking-[0.14em] text-[#5A5A5A]">
                  <th className="pb-2 pr-4">Hizmet</th><th className="pb-2 pr-4">Sağlayıcı</th><th className="pb-2">Konum</th>
                </tr>
              </thead>
              <tbody>
                <Row a="Web sitesi barındırma" b="Vercel Inc." c="ABD / küresel" />
                <Row a="Uygulama sunucusu" b="Render Services, Inc." c="ABD / AB" />
                <Row a="Veritabanı" b="MongoDB, Inc. (Atlas)" c="Bulut bölgesine bağlı (ABD/AB)" />
                <Row a="Sonuç e-postası gönderimi" b="Brevo (Sendinblue SAS)" c="Fransa / AB" />
              </tbody>
            </table>
          </div>
          <p>
            Bunun dışında verilerin; yasal zorunluluk halinde yetkili kamu kurum ve kuruluşlarına aktarılabilir. Açık rızan
            olmadan üçüncü kişilere pazarlama amacıyla aktarılmaz veya satılmaz.
          </p>
        </Section>

        <Section n={6} title="Saklama süresi">
          <p>
            Sınav ve iletişim verilerin, sınav tarihinden itibaren en fazla <b>2 (iki) yıl</b> saklanır; sürenin sonunda silinir,
            yok edilir veya kişiyi tanımlamayacak biçimde anonim hale getirilir. İstatistiksel amaçlı anonim veriler bu süreyle
            sınırlı değildir. Ticari ileti izni verdiysen, izni geri alana kadar iletişim bilgilerin bu amaçla da kullanılabilir.
            Yasal saklama yükümlülükleri saklıdır.
          </p>
        </Section>

        <Section n={7} title="Otomatik değerlendirme">
          <p>
            Puanın ve konu analizin, cevaplarına göre otomatik hesaplanan <b>tahmini</b> bir değerdir; hakkında hukuki sonuç doğuran
            veya seni önemli ölçüde etkileyen bir karar için kullanılmaz. Sonuca itiraz etmek için aşağıdaki iletişim bilgilerinden bize ulaşabilirsin.
          </p>
        </Section>

        <Section n={8} title="Çerezler ve tarayıcı depolaması">
          <p>
            Sınav sırasında devam edebilmen için tarayıcının yerel depolamasında (localStorage) yalnızca oturum numaran ve
            cevap taslağın saklanır; bu, hizmetin çalışması için zorunludur. Reklam veya izleme amaçlı çerez kullanılmaz.
            Sınav hakkının kullanılıp kullanılmadığı tarayıcıya değil, sunucudaki kayıtlara göre belirlenir.
          </p>
        </Section>

        <Section n={9} title="Haklarının kullanımı">
          <p>
            KVKK m.11 kapsamındaki haklarını kullanmak için talebini yazılı olarak, kayıtlı elektronik posta (KEP), güvenli
            elektronik imza, mobil imza veya sistemimizde kayıtlı e-posta adresinle <a className="underline" href="mailto:eduvincitaly@gmail.com">eduvincitaly@gmail.com</a>{" "}
            adresine veya yukarıdaki posta adresine iletebilirsin. Talebin, niteliğine göre en kısa sürede ve en geç{" "}
            <b>30 gün</b> içinde sonuçlandırılır. Başvurun yanıtsız kalırsa veya yanıtı yetersiz bulursan, Kişisel Verileri
            Koruma Kurulu’na şikâyette bulunma hakkın saklıdır (<a className="underline" href="https://www.kvkk.gov.tr" target="_blank" rel="noreferrer">kvkk.gov.tr</a>).
          </p>
        </Section>

        <Section n={10} title="18 yaşından küçükler">
          <p>
            18 yaşından küçükseniz, ücretsiz sınavı kullanmadan ve özellikle ticari elektronik ileti iznini vermeden önce
            velinizin veya yasal temsilcinizin bilgisini ve onayını almanız gerekir.
          </p>
        </Section>

        <hr className="my-12 border-[#0F1B2D]/15" />

        <section>
          <div className="overline">Ayrı metin</div>
          <h2 className="mt-2 font-serif text-2xl text-[#0F1B2D]">Açık Rıza Metni — Ticari Elektronik İleti</h2>
          <div className="mt-3 space-y-3 text-[15px] leading-relaxed text-[#3a3a3a]">
            <p>
              Sınav formundaki <i>isteğe bağlı</i> kutuyu işaretlediğinde; ad soyad, telefon ve e-posta bilgilerinin, Edu Vinci –
              Yurt Dışı Eğitim Danışmanlığı tarafından yurt dışı eğitim danışmanlığı hizmetleri hakkında seni bilgilendirmek, tanıtım ve
              kampanya iletileri göndermek ve seninle iletişime geçmek amacıyla; e-posta, kısa mesaj, WhatsApp ve telefon aracılığıyla
              işlenmesine ve bu kanallarla ticari elektronik ileti gönderilmesine açık rıza vermiş olursun.
            </p>
            <p>
              Bu rıza özgür iradene dayanır; vermemen sınavı çözmeni ve sonucunu almanı etkilemez. Rızanı dilediğin zaman,
              herhangi bir gerekçe göstermeden, <a className="underline" href="mailto:eduvincitaly@gmail.com">eduvincitaly@gmail.com</a>{" "}
              adresine yazarak veya iletilerdeki ret yöntemiyle geri alabilirsin; geri alma, öncesindeki işlemelerin hukuka
              uygunluğunu etkilemez.
            </p>
          </div>
        </section>
      </article>
    </div>
  );
}
