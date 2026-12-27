"""Convert the Google Forms export of the 6-artwork survey into the project format
(columns of survey_responses_30_v2_template.csv), which survey_analysis_6.py and
ablation/survey_ablation.py read.

Usage: python convert_form_responses.py <form_export.csv> [out_dir]
Writes:
  responses.csv        all respondents, template columns + flag columns at the end
  responses_clean.csv  same, without straight-liners (same rating on all 30 cards)
"""
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
TEMPLATE = HERE / "survey_responses_30_v2_template.csv"
CARDS = HERE / "survey_cards_30_tr_v2.csv"

src = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE

form = pd.read_csv(src)
template_cols = list(pd.read_csv(TEMPLATE, encoding="utf-8-sig", nrows=0).columns)
card_codes = list(pd.read_csv(CARDS, encoding="utf-8-sig")["card_code"])

# map each form column to a template column
rename, comment_n = {}, 0
for col in form.columns:
    m = re.search(r"\[(C\d{2})\]", col)
    if m:
        rename[col] = f"[{m.group(1)}]"
    elif col == "Timestamp":
        rename[col] = "timestamp"
    elif col.startswith("Bu ankete"):
        rename[col] = "consent"
    elif re.match(r"\s*S1\.", col):
        rename[col] = "S1_familiarity"
    elif re.match(r"\s*S2\.", col):
        rename[col] = "S2_movement_quiz"
    elif re.match(r"\s*S3\.", col):
        rename[col] = "S3_depth"
    elif col.startswith("İsteğe bağlı"):
        comment_n += 1
        rename[col] = f"comment_artwork_{comment_n}"
    else:
        raise ValueError(f"Unknown form column: {col!r}")

df = form.rename(columns=rename)
missing = [c for c in template_cols if c not in df.columns]
extra = [c for c in df.columns if c not in template_cols]
if missing or extra:
    raise ValueError(f"Columns do not match the template. Missing: {missing}  Extra: {extra}")
if sorted(c.strip("[]") for c in template_cols if c.startswith("[C")) != sorted(card_codes):
    raise ValueError("Template card codes differ from survey_cards_30_tr_v2.csv")
df = df[template_cols]

# ISO timestamps (form exports dd/mm/yyyy hh:mm:ss)
df["timestamp"] = [datetime.strptime(t, "%d/%m/%Y %H:%M:%S").isoformat(sep=" ") for t in df["timestamp"]]

rating_cols = [c for c in template_cols if c.startswith("[C")]
df[rating_cols] = df[rating_cols].apply(pd.to_numeric, errors="coerce").astype("Int64")
bad = df[rating_cols].isna() | ~df[rating_cols].isin([1, 2, 3, 4, 5])
if bad.any().any():
    print(f"WARNING: {int(bad.sum().sum())} missing or out-of-range ratings")

# respondent id + quality flags (extra columns at the end; analysis scripts ignore them)
df.insert(0, "respondent_id", [f"R{i:03d}" for i in range(1, len(df) + 1)])
df["consented"] = df["consent"].astype(str).str.startswith("Evet")
df["n_distinct_ratings"] = df[rating_cols].nunique(axis=1)
df["straightline"] = df["n_distinct_ratings"] == 1

keep = df[df["consented"]]
out.mkdir(parents=True, exist_ok=True)
keep.to_csv(out / "responses.csv", index=False, encoding="utf-8-sig")
keep[~keep["straightline"]].to_csv(out / "responses_clean.csv", index=False, encoding="utf-8-sig")
print(f"{len(df)} rows, {len(keep)} consented, {int(keep['straightline'].sum())} straight-liners")
print(f"Wrote {out/'responses.csv'} ({len(keep)}) and {out/'responses_clean.csv'} ({int((~keep['straightline']).sum())})")
