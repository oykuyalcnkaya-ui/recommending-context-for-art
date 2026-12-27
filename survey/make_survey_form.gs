/**
 * Builds the calibration survey as a Google Form, with a linked response Sheet.
 *
 * How to run:
 *   1. Go to https://script.google.com -> New project. Delete the sample code, paste this file.
 *   2. Replace FORM_DATA below with the full contents of survey_form_data.json (from cell L).
 *   3. Optional: run testImages first to check every image (no form is made).
 *      Then pick createSurveyForm in the toolbar and press Run. Allow the permissions it asks for
 *      (Forms, Sheets, and external requests for the images).
 *   4. View -> Logs (or Execution log) shows the link to send, the edit link and the Sheet link.
 * Running it again makes a new form; it never changes an old one.
 *
 * If the log says "You do not have permission to call UrlFetchApp.fetch": Project Settings ->
 * tick "Show appsscript.json manifest file in editor", open appsscript.json and add ALL of these
 * scopes (listing only one removes the others), then Run again and accept the new permission:
 *   "oauthScopes": [
 *     "https://www.googleapis.com/auth/forms",
 *     "https://www.googleapis.com/auth/spreadsheets",
 *     "https://www.googleapis.com/auth/script.external_request"
 *   ]
 */

// ---- PASTE survey_form_data.json HERE (replace everything between = and ;) ----
const FORM_DATA = {"artworks": []};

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
    'Doğru ya da yanlış cevap yoktur. Anket yaklaşık 10-15 dakika sürer.\n\n' +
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

  addImage_(form, MOVEMENT_QUIZ.image, 'Bu tabloya bakın.', '');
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
    addImage_(form, a.image_url, header, '');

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

// Wikimedia refuses requests without a descriptive User-Agent and only serves standard
// thumbnail widths, so images are resolved through the Commons API first.
const WM_HEADERS = { 'User-Agent': 'ArtContextSurvey/1.1 (university course project; Google Apps Script)' };
const THUMB_WIDTHS = [960, 500, 330];       // standard Wikimedia thumbnail sizes, largest first
const MAX_IMAGE_BYTES = 2 * 1024 * 1024;     // keep form images small

/** Run this alone first to check every image without creating a form (View -> Logs). */
function testImages() {
  const urls = [MOVEMENT_QUIZ.image].concat(FORM_DATA.artworks.map(function (a) { return a.image_url; }));
  urls.forEach(function (u) {
    const blob = fetchImageBlob_(u);
    Logger.log((blob ? 'OK   ' + blob.getBytes().length + ' bytes  ' : 'FAIL ') + u);
  });
}

/** Commons file name from a Special:FilePath URL (or a plain upload.wikimedia.org URL). */
function commonsFileName_(url) {
  const m = String(url).match(/Special:FilePath\/([^?#]+)/);
  if (m) return decodeURIComponent(m[1]).replace(/_/g, ' ');
  const u = String(url).match(/upload\.wikimedia\.org\/.+\/([^\/?#]+)$/);
  return u ? decodeURIComponent(u[1]).replace(/_/g, ' ').replace(/^\d+px-/, '') : null;
}

/** Direct thumbnail URL for a Commons file at the given width, via the Commons API. */
function commonsThumbUrl_(fileName, width) {
  const api = 'https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo' +
              '&iiprop=url%7Csize%7Cmime&iiurlwidth=' + width +
              '&titles=' + encodeURIComponent('File:' + fileName);
  const resp = UrlFetchApp.fetch(api, { headers: WM_HEADERS, muteHttpExceptions: true });
  if (resp.getResponseCode() !== 200) {
    Logger.log('  Commons API HTTP ' + resp.getResponseCode() + ' for ' + fileName);
    return null;
  }
  const pages = JSON.parse(resp.getContentText()).query.pages;
  const page = pages[Object.keys(pages)[0]];
  if (!page.imageinfo) {
    Logger.log('  Commons has no file named "' + fileName + '"');
    return null;
  }
  return page.imageinfo[0].thumburl || page.imageinfo[0].url;
}

/** Returns an image Blob or null, trying smaller sizes if needed. Logs every failure reason. */
function fetchImageBlob_(url) {
  if (!url) return null;
  const name = commonsFileName_(url);
  const candidates = [];
  if (name) {
    THUMB_WIDTHS.forEach(function (w) {
      try {
        const t = commonsThumbUrl_(name, w);
        if (t && candidates.indexOf(t) < 0) candidates.push(t);
      } catch (e) {
        Logger.log('  Commons API error for ' + name + ': ' + e);
      }
    });
  }
  candidates.push(url);  // last resort: the original link
  for (let i = 0; i < candidates.length; i++) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const resp = UrlFetchApp.fetch(candidates[i],
          { headers: WM_HEADERS, muteHttpExceptions: true, followRedirects: true });
        const code = resp.getResponseCode();
        const blob = resp.getBlob();
        const type = String(blob.getContentType() || '');
        const size = blob.getBytes().length;
        if (code === 200 && type.indexOf('image') === 0 && size <= MAX_IMAGE_BYTES) return blob;
        Logger.log('  HTTP ' + code + ', ' + type + ', ' + size + ' bytes: ' + candidates[i]);
        if (code !== 429 && code < 500) break;   // only retry rate limits / server errors
      } catch (e) {
        Logger.log('  Fetch error: ' + e + ' for ' + candidates[i]);
      }
      Utilities.sleep(3000 * (attempt + 1));
    }
  }
  return null;
}

/** Adds an image item; if every try fails, adds the link as text so the form still works. */
function addImage_(form, url, title, help) {
  const blob = fetchImageBlob_(url);
  if (blob) {
    try {
      form.addImageItem().setImage(blob).setTitle(title).setHelpText(help);
      return;
    } catch (e) {
      Logger.log('  Form refused the image (' + e + ') for ' + url);
    }
  }
  Logger.log('WARNING: no image for "' + title + '", added a link instead: ' + url);
  form.addSectionHeaderItem().setTitle(title)
    .setHelpText(url ? 'Görseli açın: ' + url : '(görsel yok)');
}

function shuffle_(arr) {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const t = arr[i]; arr[i] = arr[j]; arr[j] = t;
  }
  return arr;
}
