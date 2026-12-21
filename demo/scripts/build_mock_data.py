"""Build the frontend's mock data (src/data/mock.json) from the project's survey + 1,200-artwork CSVs.

Cards: the 45 Turkish survey cards (latest fixes from survey/six for the 6 artworks there,
survey_cards_45_tr_final.csv for the other 3). Graph: each artwork's top KG neighbours from the
1,200-artwork CSV (English labels, used only for the explore view).
"""
import json, pathlib
import pandas as pd

ROOT = pathlib.Path("/mnt/project-files")
CSV_1200 = ROOT / "uploads/hearth/f0c68a82-66ac-43ab-8948-8953133717b6"   # phase1_phase2_clean_1200artworks.csv
OUT = ROOT / "demo/frontend/src/data/mock.json"
GRAPH_NODES = 999          # all KG neighbours, so every card the live model picks is on the graph

six = pd.read_csv(ROOT / "survey/six/survey_cards_30_tr_v2.csv", encoding="utf-8-sig")
full = pd.read_csv(ROOT / "survey/survey_cards_45_tr_final.csv", encoding="utf-8-sig")
cards = pd.concat([six, full[~full.artwork_qid.isin(six.artwork_qid)]], ignore_index=True)
form = json.load(open(ROOT / "survey/survey_form_data_tr_final.json", encoding="utf-8"))
meta = {a["qid"]: a for a in form["artworks"]}
big = pd.read_csv(CSV_1200)

artworks = []
for qid in meta:  # keep survey order
    a, g = meta[qid], cards[cards.artwork_qid == qid]
    kg = big[big.artwork_qid == qid].sort_values("S_prior", ascending=False)
    card_ids = set(g.context_qid)
    nodes = kg.head(GRAPH_NODES)
    nodes = pd.concat([nodes, kg[kg.context_qid.isin(card_ids) & ~kg.context_qid.isin(nodes.context_qid)]])
    artworks.append(dict(
        qid=qid, title=a["title"], title_en=kg.artwork_label.iloc[0] if len(kg) else a["title"],
        artist=a["artist"], year=a["year"], image=a["image_url"], local=True, n_context=int(len(kg)),
        cards=[dict(code=r.card_code, context_qid=r.context_qid, label=r.label_tr, label_en=r.label_en,
                    type=r.relation_type, layer=int(r.layer), hop=int(r.hop_distance),
                    prior=round(float(r.S_prior_norm), 4), hub=bool(r.generic_hub),
                    relation=r.relation_tr, summary=r.summary_tr) for r in g.itertuples()],
        graph=[dict(id=r.context_qid, label=r.context_label, type=r.relation_type, layer=int(r.layer),
                    hop=int(r.hop_distance), prior=round(float(r.S_prior_norm), 4),
                    is_card=r.context_qid in card_ids) for r in nodes.itertuples()],
    ))

quiz = dict(image="https://commons.wikimedia.org/wiki/Special:FilePath/Monet_-_Impression,_Sunrise.jpg?width=960",
            correct="İzlenimcilik (Empresyonizm)", choices=["Barok", "İzlenimcilik (Empresyonizm)", "Kübizm", "Rönesans"])
OUT.write_text(json.dumps(dict(artworks=artworks, quiz=quiz), ensure_ascii=False, indent=1), encoding="utf-8")
print(len(artworks), "artworks,", sum(len(a["cards"]) for a in artworks), "cards,",
      sum(len(a["graph"]) for a in artworks), "graph nodes")
