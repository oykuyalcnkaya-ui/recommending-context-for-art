/**
 * Builds the calibration survey as a Google Form (Turkish), with a linked response Sheet.
 * This version never downloads anything from the internet, so it does not need the
 * "external request" permission that failed before.
 *
 * Images, two options:
 *   A) Default (DRIVE_FOLDER_ID = ''): each artwork page shows a clickable link to its image.
 *      You can then add the pictures by hand in the form editor: click the image icon in the
 *      right toolbar -> "By URL" -> paste the link (10 images, a few minutes).
 *   B) Put the images in a Google Drive folder, named by artwork id (Q45585.jpg, ..., quiz.jpg;
 *      cell L2 downloads them for you) and paste the folder id into DRIVE_FOLDER_ID below.
 *      The images then appear in the form automatically.
 *      (Folder id = the part after /folders/ in the folder's address.)
 *
 * How to run:
 *   1. script.google.com -> New project. Delete the sample code and paste this file.
 *   2. If you added "oauthScopes" to appsscript.json earlier, delete that block again.
 *   3. Replace FORM_DATA below with the full contents of survey_form_data.json.
 *   4. Pick createSurveyForm, press Run, and accept the permissions (Forms, Sheets, Drive).
 *   5. The Execution log shows the link to send, the edit link and the response Sheet.
 */

// ---- PASTE survey_form_data.json HERE (replace everything between = and ;) ----
const FORM_DATA = {"artworks": [{"qid": "Q45585", "title": "Yıldızlı Gece", "artist": "Vincent van Gogh", "year": "1889", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg?width=960", "cards": [{"code": "C10", "label": "Post-empresyonizm", "summary": "Bu eser, Post-empresyonizm akımı içinde yer alır.\n\nPost-empresyonizm, kabaca 1886 ile 1905 arasında, son İzlenimci sergiden Fovizmin doğuşuna kadar gelişen, ağırlıklı olarak Fransız bir sanat akımıdır. Post-empresyonizm, İzlenimcilerin ışık ve rengi doğal biçimde tasvir etme kaygısına bir tepki olarak ortaya çıkmıştır."}, {"code": "C61", "label": "Anton Mauve", "summary": "Bu eserin ressamı Vincent van Gogh, Wikidata'ya göre Anton Mauve adlı sanatçıdan etkilenmiştir.\n\nAnthonij \"Anton\" Rudolf Mauve, Lahey Okulu'nun önde gelen üyelerinden olan Hollandalı realist bir ressamdır. Resimlerini 'A. Mauve' ya da 'A.M.' monogramıyla imzalardı."}, {"code": "C30", "label": "Vincent van Gogh", "summary": "Bu eseri yapan sanatçı: Vincent van Gogh.\n\nVincent Willem van Gogh, Batı sanat tarihinin en ünlü ve en etkili isimlerinden biri olan Hollandalı post-empresyonist bir ressamdır. On yıldan biraz fazla bir sürede, çoğu hayatının son iki yılında olmak üzere, yaklaşık 860'ı yağlı boya resim olan 2.100 kadar eser üretmiştir."}, {"code": "C62", "label": "Dışavurumculuk (Ekspresyonizm)", "summary": "Bu eser, kendisinden yaklaşık 15 yıl sonra ortaya çıkan Dışavurumculuk akımıyla ilişkilendirilir: Van Gogh'un duyguyu öne çıkaran renk ve fırça kullanımı, bu akımın öncüleri arasında sayılır.\n\nDışavurumculuk, 20. yüzyılın başlarında Kuzey Avrupa'da önce şiir ve resimde ortaya çıkan modernist bir akımdır. Temel özelliği, dünyayı yalnızca öznel bir bakış açısından sunmak ve duygu ya da fikir uyandırmak için onu duygusal etki uğruna köklü biçimde çarpıtmaktır."}, {"code": "C20", "label": "Manzara resmi", "summary": "Bu eserin türü: Manzara resmi.\n\nManzara resmi ya da manzara sanatı, dağlar, vadiler, nehirler, ağaçlar ve ormanlar gibi doğal manzaraların resimde tasviridir; özellikle ana konunun, öğeleri tutarlı bir kompozisyon içinde düzenlenmiş geniş bir görünüm olduğu durumlarda kullanılır. Başka eserlerde de figürlerin arkasındaki manzara arka planları eserin önemli bir parçası olabilir."}]}, {"qid": "Q151047", "title": "Venüs'ün Doğuşu", "artist": "Sandro Botticelli", "year": "1480", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Sandro_Botticelli_-_La_nascita_di_Venere_-_Google_Art_Project_-_edited.jpg?width=960", "cards": [{"code": "C06", "label": "Lorenzo di Pierfrancesco de' Medici", "summary": "Bu eserin tarihsel bağlamı: Lorenzo di Pierfrancesco de' Medici.\n\n\"Popolano\" lakaplı Lorenzo di Pierfrancesco de' Medici, Giovanni il Popolano'nun kardeşi olan İtalyan bir bankacı ve politikacıdır. Floransa'daki Medici ailesinin küçük koluna mensuptur."}, {"code": "C24", "label": "Tempera", "summary": "Bu eserde kullanılan malzeme / teknik: Tempera.\n\nTempera, pigmentlerin suda çözünen, genellikle yumurta sarısı gibi yapışkan bir bağlayıcıyla karıştırılmasıyla elde edilen, kalıcı ve hızlı kuruyan bir boya ortamıdır. Birkaç tür tempera boya vardır; yumurta sarısı içeren türe yumurta temperası denir."}, {"code": "C21", "label": "Sandro Botticelli", "summary": "Bu eseri yapan sanatçı: Sandro Botticelli.\n\nAsıl adı Alessandro di Mariano di Vanni Filipepi olan ve Sandro Botticelli ya da kısaca Botticelli olarak bilinen sanatçı, Erken Rönesans dönemi İtalyan ressamıdır. Botticelli'nin ölümünden sonraki ünü 19. yüzyılın sonlarına kadar sönük kalmış; o dönemde onu yeniden keşfeden Prerafaelitler eserlerinin yeniden değerlendirilmesini sağlamıştır."}, {"code": "C63", "label": "Floransa Okulu", "summary": "Bu eser, Floransa Okulu akımı içinde yer alır.\n\nFloransa resmi ya da Floransa okulu, 14. yüzyılda büyük ölçüde Giotto di Bondone'nin çabalarıyla Floransa'da gelişen ve 15. yüzyılda Batı resminin önde gelen okulu olan natüralist üsluptaki, bu üsluptan gelen ya da ondan etkilenen sanatçıları ifade eder. Erken Floransa Okulu'nun en bilinen ressamları arasında Fra Angelico, Botticelli, Filippo Lippi, Ghirlandaio ailesi, Masolino ve Masaccio vardır."}, {"code": "C40", "label": "Venus Anadyomene", "summary": "Bu eserin konusuyla ilgili: Venus Anadyomene.\n\nVenus Anadyomene, tanrıça Venüs'ün simgeleşmiş tasvirlerinden biridir. Bugün kayıp olan ama Plinius'un Doğa Tarihi'nde anlatılan, Apelles'in çok beğenilen bir resmiyle ünlenmiştir; anlatıya göre büyük ressam Apelles, model olarak Büyük İskender'in metresi Kampaspe'yi kullanmıştır."}]}, {"qid": "Q1091086", "title": "3 Mayıs 1808", "artist": "Francisco Goya", "year": "1814", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/El_Tres_de_Mayo%2C_by_Francisco_de_Goya%2C_from_Prado_in_Google_Earth.jpg?width=960", "cards": [{"code": "C64", "label": "Hieronymus Bosch", "summary": "Bu eserin ressamı Francisco Goya, Wikidata'ya göre Hieronymus Bosch adlı sanatçıdan etkilenmiştir.\n\nHieronymus Bosch, Brabant bölgesinden Hollandalı bir ressamdır ve Erken Hollanda resim okulunun en önemli temsilcilerinden biridir. Genellikle meşe ahşap üzerine yağlı boya olan eserleri, ağırlıklı olarak dinî kavram ve anlatıların fantastik tasvirlerini içerir."}, {"code": "C16", "label": "2 Mayıs Ayaklanması (Dos de Mayo)", "summary": "Bu eserin konusuyla ilgili: 2 Mayıs Ayaklanması (Dos de Mayo).\n\nDos de Mayo ya da 2 Mayıs Ayaklanması, 2–3 Mayıs 1808'de İspanya'nın Madrid kentinde yaşanmıştır. Çoğunlukla sivillerin katıldığı ve bazı genç subayların münferit askeri eylemlerinin de görüldüğü bu isyan, kentin Fransız birlikleri tarafından işgaline karşıydı ve Fransız İmparatorluk kuvvetlerince yüzlerce kişinin herkesin önünde idam edilmesiyle şiddetle bastırıldı."}, {"code": "C65", "label": "Romantizm", "summary": "Bu eserin tarihsel bağlamı: Romantizm.\n\nRomantizm, 18. yüzyılın sonlarına doğru Avrupa'da ortaya çıkan sanatsal ve düşünsel bir akımdır. Akımın amacı, Aydınlanma Çağı'na ve Sanayi Devrimi'ne tepki olarak toplumda ve kültürde öznelliğin, hayal gücünün ve doğa sevgisinin önemini savunmaktı."}, {"code": "C34", "label": "Francisco Goya", "summary": "Bu eseri yapan sanatçı: Francisco Goya.\n\nFrancisco José de Goya y Lucientes, İspanyol romantik ressam ve baskı sanatçısıdır. 18. yüzyılın sonu ile 19. yüzyılın başının en önemli İspanyol sanatçısı kabul edilir."}, {"code": "C17", "label": "Yarımada Savaşı", "summary": "Bu eserin tarihsel bağlamı: Yarımada Savaşı.\n\nYarımada Savaşı, Napolyon Savaşları sırasında İber Yarımadası'nda, İber ülkeleri İspanya ve Portekiz ile Birleşik Krallık'ın, Birinci Fransız İmparatorluğu'nun işgalci kuvvetlerine karşı verdiği savaştır. İspanya'da bu savaşın İspanyol Bağımsızlık Savaşı ile örtüştüğü kabul edilir."}]}, {"qid": "Q167605", "title": "Sütçü Kız", "artist": "Johannes Vermeer", "year": "1660", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Johannes_Vermeer_-_Het_melkmeisje_-_Google_Art_Project.jpg?width=960", "cards": [{"code": "C66", "label": "Barok resim", "summary": "Bu eser, Barok resim akımı içinde yer alır.\n\nBarok resim, Barok kültürel akımıyla ilişkilendirilen resim sanatıdır. Akım çoğunlukla Mutlakiyetçilik, Karşı Reform ve Katolik canlanmayla özdeşleştirilir; ancak Batı Avrupa'daki mutlakiyetçi olmayan ve Protestan devletlerde de önemli Barok sanat ve mimarinin bulunması, akımın ne kadar yaygın olduğunu gösterir."}, {"code": "C76", "label": "Tuval", "summary": "Bu eserde kullanılan malzeme / teknik: Tuval.\n\nTuval, son derece dayanıklı, düz dokunmuş kalın bir kumaştan yapılan bir resim yüzeyidir."}, {"code": "C67", "label": "Carel Fabritius", "summary": "Bu eserin ressamı Johannes Vermeer, Wikidata'ya göre Carel Fabritius adlı sanatçıdan etkilenmiştir.\n\nCarel Pieterszoon Fabritius, Hollandalı bir ressamdır. Rembrandt'ın öğrencisi olmuş, Delft'te çalışmış ve 1654'teki Delft barut deposu patlamasında genç yaşta hayatını kaybetmiştir."}, {"code": "C31", "label": "Johannes Vermeer", "summary": "Bu eseri yapan sanatçı: Johannes Vermeer.\n\nJohannes Vermeer, orta sınıf yaşamından ev içi sahneleri konusunda uzmanlaşmış Hollandalı bir ressamdır. Hollanda Altın Çağı'nın en büyük ressamlarından biri kabul edilir."}, {"code": "C12", "label": "Hollanda Altın Çağı resmi", "summary": "Bu eser, Hollanda Altın Çağı resmi akımı içinde yer alır.\n\nHollanda Altın Çağı resmi, Hollanda tarihinde kabaca 17. yüzyılı kapsayan, Hollanda'nın bağımsızlığı için verilen Seksen Yıl Savaşı'nın son dönemi ve sonrasına denk gelen Hollanda Altın Çağı'nın resim sanatıdır. Yeni kurulan Hollanda Cumhuriyeti, Avrupa'nın en zengin ülkesiydi ve Avrupa ticaretine ve bilimine öncülük ediyordu."}]}, {"qid": "Q18758802", "title": "Dans Dersi", "artist": "Edgar Degas", "year": "1874", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Edgar_Degas_The_Dance_Class.jpg?width=960", "cards": [{"code": "C75", "label": "Yağlı boya", "summary": "Bu eserde kullanılan malzeme / teknik: Yağlı boya.\n\nYağlı boya, pigment parçacıklarının genellikle keten tohumu yağı olan kuruyan bir yağ içinde askıda tutulmasıyla elde edilen, yavaş kuruyan bir boya türüdür. Yağlı boya, su geçirmez olması başta olmak üzere diğer boyalara göre pratik avantajlara da sahiptir."}, {"code": "C38", "label": "Edgar Degas", "summary": "Bu eseri yapan sanatçı: Edgar Degas.\n\nEdgar Degas, pastel çizimleri ve yağlı boya resimleriyle ünlü Fransız İzlenimci sanatçıdır. Degas ayrıca balmumu heykeller, baskılar ve çizimler de üretmiştir."}, {"code": "C69", "label": "Belle Époque", "summary": "Bu eserin tarihsel bağlamı: Belle Époque.\n\nBelle Époque (Fransızca 'Güzel Dönem'), 1871'de Fransa-Prusya Savaşı'nın sona ermesinden sonra başlayıp 1914'te Birinci Dünya Savaşı'nın patlak vermesine kadar süren bir Fransız ve Avrupa tarihi dönemidir. Üçüncü Fransız Cumhuriyeti döneminde yaşanan bu dönem; iyimserlik, aydınlanma, bölgesel barış, ekonomik refah ve milliyetçilikle öne çıkar."}, {"code": "C42", "label": "Jules Perrot", "summary": "Bu eserin konusuyla ilgili: Jules Perrot.\n\nJules-Joseph Perrot, daha sonra Rusya'nın St. Petersburg kentindeki İmparatorluk Balesi'nin bale ustası olan Fransız dansçı ve koreograftır."}, {"code": "C25", "label": "İzlenimcilik (Empresyonizm)", "summary": "Bu eser, İzlenimcilik (Empresyonizm) akımı içinde yer alır.\n\nİzlenimcilik; görünür fırça darbeleri, açık kompozisyon, ışığın değişen niteliklerinin doğru tasvirine verilen önem (çoğu zaman zamanın geçişinin etkilerini vurgular), sıradan konular, alışılmadık bakış açıları ve hareketin insan algısının ve deneyiminin temel bir öğesi olarak işlenmesiyle tanınan 19. yüzyıl sanat akımıdır. İzlenimcilik, Paris merkezli bir grup sanatçıyla ortaya çıkmıştır."}]}, {"qid": "Q1219263", "title": "Uyuyan Çingene", "artist": "Henri Rousseau", "year": "1897", "image_url": "https://commons.wikimedia.org/wiki/Special:FilePath/La_Boh%C3%A9mienne_endormie.jpg?width=960", "cards": [{"code": "C77", "label": "Yağlı boya", "summary": "Bu eserde kullanılan malzeme / teknik: Yağlı boya.\n\nYağlı boya, pigment parçacıklarının genellikle keten tohumu yağı olan kuruyan bir yağ içinde askıda tutulmasıyla elde edilen, yavaş kuruyan bir boya türüdür. Yağlı boya, su geçirmez olması başta olmak üzere diğer boyalara göre pratik avantajlara da sahiptir."}, {"code": "C33", "label": "Henri Rousseau", "summary": "Bu eseri yapan sanatçı: Henri Rousseau.\n\nHenri Julien Félix Rousseau, Naif ya da İlkel üslupta çalışan Fransız post-empresyonist ressamdır. Vergi ve gümrük tahsildarı olarak yaptığı işe esprili bir göndermeyle Le Douanier (Gümrükçü) olarak da bilinirdi."}, {"code": "C15", "label": "Belle Époque", "summary": "Bu eserin tarihsel bağlamı: Belle Époque.\n\nBelle Époque (Fransızca 'Güzel Dönem'), 1871'de Fransa-Prusya Savaşı'nın sona ermesinden sonra başlayıp 1914'te Birinci Dünya Savaşı'nın patlak vermesine kadar süren bir Fransız ve Avrupa tarihi dönemidir. Üçüncü Fransız Cumhuriyeti döneminde yaşanan bu dönem; iyimserlik, aydınlanma, bölgesel barış, ekonomik refah ve milliyetçilikle öne çıkar."}, {"code": "C39", "label": "Manzara resmi", "summary": "Bu eserin türü: Manzara resmi.\n\nManzara resmi ya da manzara sanatı, dağlar, vadiler, nehirler, ağaçlar ve ormanlar gibi doğal manzaraların resimde tasviridir; özellikle ana konunun, öğeleri tutarlı bir kompozisyon içinde düzenlenmiş geniş bir görünüm olduğu durumlarda kullanılır. Başka eserlerde de figürlerin arkasındaki manzara arka planları eserin önemli bir parçası olabilir."}, {"code": "C14", "label": "Naif sanat", "summary": "Bu eser, Naif sanat akımı içinde yer alır.\n\nNaif sanat genellikle, profesyonel bir sanatçının aldığı resmî eğitimden (anatomi, sanat tarihi, teknik, perspektif ve görme biçimleri konusunda) yoksun olan ya da bu eğitimi kullanmamayı seçen bir kişinin ürettiği görsel sanat olarak tanımlanır. Bu estetik eğitimli bir sanatçı tarafından taklit edildiğinde, sonuca bazen primitivizm ya da sahte naif sanat denir."}]}]};

const FORM_TITLE = 'Sanatı Anlamak: Bu bilgi ne kadar faydalı?';
const SHUFFLE_ARTWORK_ORDER = false;   // true = artworks appear in a different order per run (not per person)
const MOVEMENT_QUIZ = {
  image: 'https://commons.wikimedia.org/wiki/Special:FilePath/Monet_-_Impression,_Sunrise.jpg?width=960',
  correct: 'İzlenimcilik (Empresyonizm)',
  choices: ['Barok', 'İzlenimcilik (Empresyonizm)', 'Kübizm', 'Rönesans'],
};

function createSurveyForm() {
  if (!FORM_DATA.artworks || FORM_DATA.artworks.length === 0) {
    throw new Error('FORM_DATA is empty: paste the contents of survey_form_data.json first.');
  }
  const form = FormApp.create(FORM_TITLE);
  form.setDescription(
    'Bu kısa anket, sanat eserleri için arka plan bilgisi ("bağlam kartları") önermeyi amaçlayan ' +
    'bir üniversite ders projesinin parçasıdır.\n\n' +
    'Toplam ' + FORM_DATA.artworks.length + ' sanat eseri göreceksiniz. Her eser için 5 kısa kart ' +
    'okuyacak ve her kartın o eseri anlamanız için ne kadar faydalı olduğunu puanlayacaksınız. ' +
    'Doğru ya da yanlış cevap yoktur. Anket yaklaşık 10 dakika sürer.\n\n' +
    'Katılım gönüllü ve anonimdir: adınızı veya e-posta adresinizi toplamıyoruz ve istediğiniz ' +
    'zaman anketi bırakabilirsiniz. Yanıtlar yalnızca bu ders projesi için kullanılacaktır.');
  form.setProgressBar(true);
  form.setShuffleQuestions(false);
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setConfirmationMessage('Teşekkürler! Yanıtlarınız kaydedildi.');

  // ---------------- Section 1: consent + background (mirrors the onboarding assessment) -------
  form.addMultipleChoiceItem()
    .setTitle('Bu ankete katılmayı kabul ediyor musunuz?')
    .setChoiceValues(['Evet, kabul ediyorum'])
    .setRequired(true);

  form.addPageBreakItem()
    .setTitle('Hakkınızda')
    .setHelpText('Sanatla ilgili geçmişiniz hakkında üç kısa soru.');

  form.addMultipleChoiceItem()
    .setTitle('S1. Sanat tarihine ne kadar aşinasınız?')
    .setChoiceValues([
      '1 - Yeniyim (sanat eserlerine nadiren bakar, sanat hakkında nadiren okurum)',
      '2 - Biraz (ara sıra müze gezer ya da sanat hakkında okurum)',
      '3 - Çok (sanat eğitimi aldım ya da sanatı yakından takip ediyorum)',
    ])
    .setRequired(true);

  addImage_(form, 'quiz', MOVEMENT_QUIZ.image, 'Bu tabloya bakın.');
  form.addMultipleChoiceItem()
    .setTitle('S2. Yukarıdaki tablo hangi sanat akımına aittir?')
    .setChoiceValues(MOVEMENT_QUIZ.choices.concat(['Bilmiyorum']))
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('S3. Bir sanat eserine baktığınızda önce ne öğrenmek istersiniz?')
    .setChoiceValues([
      '1 - Temel bilgiler: eseri kimin yaptığı ve neyi gösterdiği',
      '2 - Bağlam: sanat akımı ve eserin ortaya çıktığı tarihsel dönem',
      '3 - Ayrıntılar: teknik, malzemeler ve etkiler',
    ])
    .setRequired(true);

  // ---------------- One section per artwork ----------------
  const artworks = FORM_DATA.artworks.slice();
  if (SHUFFLE_ARTWORK_ORDER) shuffle_(artworks);
  artworks.forEach(function (a, i) {
    const header = a.title + (a.artist ? ' - ' + a.artist : '') + (a.year ? ' (' + a.year + ')' : '');
    form.addPageBreakItem()
      .setTitle('Eser ' + (i + 1) + ' / ' + artworks.length + ': ' + a.title)
      .setHelpText('Esere bakın, ardından aşağıdaki her kartı okuyup puanlayın: ' +
                   '"Bu bilgi, eseri anlamak için ne kadar faydalı?"\n' +
                   '1 = hiç faydalı değil, 5 = çok faydalı.');
    addImage_(form, a.qid, a.image_url, header);

    a.cards.forEach(function (c) {
      form.addScaleItem()
        .setTitle(c.label + '  [' + c.code + ']')   // the code links answers back to cards; no type shown
        .setHelpText(c.summary)
        .setBounds(1, 5)
        .setLabels('Hiç faydalı değil', 'Çok faydalı')
        .setRequired(true);
    });

    form.addParagraphTextItem()
      .setTitle('İsteğe bağlı: Bu eserin kartlarında eksik ya da kafa karıştırıcı bir şey var mıydı?')
      .setRequired(false);
  });

  // ---------------- Response sheet ----------------
  const ss = SpreadsheetApp.create(FORM_TITLE + ' (yanıtlar)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());

  Logger.log('SEND THIS LINK:  ' + form.getPublishedUrl());
  Logger.log('Edit the form:   ' + form.getEditUrl());
  Logger.log('Response sheet:  ' + ss.getUrl());
}

const DRIVE_FOLDER_ID = '';   // option B: paste the Drive folder id here, e.g. '1AbC...xyz'

/** Image from the Drive folder if there is one, otherwise a clickable link to the image. */
function addImage_(form, key, url, title) {
  if (DRIVE_FOLDER_ID) {
    try {
      const files = DriveApp.getFolderById(DRIVE_FOLDER_ID).getFiles();
      while (files.hasNext()) {
        const f = files.next();
        if (f.getName().replace(/\.[^.]+$/, '') === key) {
          form.addImageItem().setImage(f.getBlob()).setTitle(title);
          return;
        }
      }
      Logger.log('No file named ' + key + '.* in the Drive folder, using a link for: ' + title);
    } catch (e) {
      Logger.log('Drive image error for ' + key + ': ' + e);
    }
  }
  form.addSectionHeaderItem()
    .setTitle(title)
    .setHelpText(url ? 'Görseli görmek için bağlantıyı açın:\n' + url : '(görsel yok)');
}

function shuffle_(arr) {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const t = arr[i]; arr[i] = arr[j]; arr[j] = t;
  }
  return arr;
}
