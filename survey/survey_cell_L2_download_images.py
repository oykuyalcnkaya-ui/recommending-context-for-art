# ==============================================================================
# CELL L2 — DOWNLOAD THE SURVEY IMAGES (only for option B of make_survey_form_nofetch.gs)
# Saves survey_images/Q45585.jpg ... and survey_images/quiz.jpg from survey_form_data.json.
# Then drag the survey_images folder into Google Drive and paste its id into DRIVE_FOLDER_ID.
# ==============================================================================
import json, os, time, requests

QUIZ_URL = "https://commons.wikimedia.org/wiki/Special:FilePath/Monet_-_Impression,_Sunrise.jpg?width=960"
HEADERS = {"User-Agent": "art-context-survey/0.1 (course project)"}
os.makedirs("survey_images", exist_ok=True)
data = json.load(open("survey_form_data.json", encoding="utf-8"))
todo = [("quiz", QUIZ_URL)] + [(a["qid"], a["image_url"]) for a in data["artworks"]]
for key, url in todo:
    for width in ("960", "500"):
        r = requests.get(url.replace("width=960", f"width={width}"), headers=HEADERS, timeout=60)
        if r.ok and r.headers.get("Content-Type", "").startswith("image"):
            ext = ".png" if "png" in r.headers["Content-Type"] else ".jpg"
            with open(os.path.join("survey_images", key + ext), "wb") as f:
                f.write(r.content)
            print(f"OK   {key}{ext}  {len(r.content) // 1024} KB")
            break
        time.sleep(2)
    else:
        print(f"FAIL {key}: HTTP {r.status_code}  {url}")
print("Now upload the survey_images folder to Google Drive.")
