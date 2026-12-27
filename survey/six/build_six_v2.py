# Shortened survey v2: 6 artworks x 5 cards, 3 basic cards swapped for deeper material cards.
import json, pandas as pd

KEEP = ["Q45585", "Q151047", "Q1091086", "Q167605", "Q18758802", "Q1219263"]
CSV_1200 = "../../demo/backend/data/phase1_phase2_clean_1200artworks.csv"  # run from survey/six
OIL = ("Yağlı boya", "Yağlı boya, pigment parçacıklarının genellikle keten tohumu yağı olan kuruyan bir yağ "
       "içinde askıda tutulmasıyla elde edilen, yavaş kuruyan bir boya türüdür. Yağlı boya, su geçirmez "
       "olması başta olmak üzere diğer boyalara göre pratik avantajlara da sahiptir.")
CANVAS = ("Tuval", "Tuval, son derece dayanıklı, düz dokunmuş kalın bir kumaştan yapılan bir resim yüzeyidir.")
# artwork, old card replaced, new code, context qid, (label_tr, summary_tr)
SWAPS = [("Q18758802", "C68", "C75", "Q296955", OIL),     # Dance Lesson: Rossini -> oil paint
         ("Q167605",   "C28", "C76", "Q12321255", CANVAS), # Milkmaid: genre art -> canvas
         ("Q1219263",  "C74", "C77", "Q296955", OIL)]      # Sleeping Gypsy: genre art -> oil paint

big = pd.read_csv(CSV_1200)
cards = pd.read_csv("../survey_cards_45_tr_final.csv", encoding="utf-8-sig")
form = json.load(open("../survey_form_data_tr_final.json", encoding="utf-8"))
title = dict(zip(cards.artwork_qid, cards.artwork_title_tr))

for art, old, new, cq, (lab, summ) in SWAPS:
    r = big[(big.artwork_qid == art) & (big.context_qid == cq)].iloc[0]
    rel = f"Bu eserde kullanılan malzeme / teknik: {lab}."
    row = dict(card_code=new, artwork_qid=art, artwork_title_tr=title[art], context_qid=cq,
               label_en=r.context_label, label_tr=lab, relation_type="MaterialTechnique",
               layer=int(r.layer), hop_distance=int(r.hop_distance), S_prior=r.S_prior,
               S_prior_norm=r.S_prior_norm, S_prior_rank=r.S_prior_rank, generic_hub=bool(r.generic_hub),
               relation_tr=rel, summary_tr=summ)
    i = cards.index[cards.card_code == old][0]
    for k, v in row.items():
        cards.at[i, k] = v
    for a in form["artworks"]:
        for j, c in enumerate(a["cards"]):
            if c["code"] == old:
                a["cards"][j] = {"code": new, "label": lab, "summary": rel + "\n\n" + summ}

# Starry Night C62: Wikidata lists Expressionism as a "genre", but it is a later movement (c. 1905)
# that Van Gogh influenced. Keep the card (it is the low-ranked slot) but state the link correctly.
C62_REL = ("Bu eser, kendisinden yaklaşık 15 yıl sonra ortaya çıkan Dışavurumculuk akımıyla ilişkilendirilir: "
           "Van Gogh'un duyguyu öne çıkaran renk ve fırça kullanımı, bu akımın öncüleri arasında sayılır.")
i = cards.index[cards.card_code == "C62"][0]
cards.at[i, "relation_tr"] = C62_REL
for a in form["artworks"]:
    for c in a["cards"]:
        if c["code"] == "C62":
            c["summary"] = C62_REL + "\n\n" + c["summary"].split("\n\n", 1)[1]

order = {q: i for i, q in enumerate(KEEP)}
cards = cards[cards.artwork_qid.isin(KEEP)].copy()
cards["artwork_order"] = cards.artwork_qid.map(order) + 1
cards = cards.sort_values("artwork_order", kind="stable")
assert len(cards) == 30
for c in ["n_raters", "mean_fit_score", "sd", "pct_useful_4_5", "mean_novice", "mean_intermediate", "mean_advanced"]:
    cards[c] = pd.NA
cards.to_csv("survey_cards_30_tr_v2.csv", index=False, encoding="utf-8-sig")

form["artworks"] = sorted([a for a in form["artworks"] if a["qid"] in KEEP], key=lambda a: order[a["qid"]])
json.dump(form, open("survey_form_data_30_v2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

cols = ["timestamp", "consent", "S1_familiarity", "S2_movement_quiz", "S3_depth"]
for k, g in cards.groupby("artwork_order"):
    cols += [f"[{c}]" for c in g.card_code] + [f"comment_artwork_{k}"]
pd.DataFrame(columns=cols).to_csv("survey_responses_30_v2_template.csv", index=False, encoding="utf-8-sig")

# ready-to-run Apps Script with the data pasted in
gs = open("../make_survey_form_nofetch.gs", encoding="utf-8").read()
gs = gs.replace('const FORM_DATA = {"artworks": []};', "const FORM_DATA = " + json.dumps(form, ensure_ascii=False) + ";")
gs = gs.replace("Anket yaklaşık 10-15 dakika sürer.", "Anket yaklaşık 10 dakika sürer.")
assert '"artworks": []' not in gs
open("make_survey_form_6.gs", "w", encoding="utf-8").write(gs)

print(cards.layer.value_counts().sort_index().to_dict(), cards.relation_type.value_counts().to_dict())
