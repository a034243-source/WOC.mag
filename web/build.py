"""편성표, posts, 원고를 읽어 디자이너와 함께 보는 작업판(web/site)을 만든다."""
import json, re, shutil, sys
from datetime import date as Date
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from make import AXES
site = R / "web/site"; shutil.rmtree(site, ignore_errors=True); (site / "img").mkdir(parents=True, exist_ok=True)

def from_json(d, pid):
    j = json.loads((d / "post.json").read_text("utf-8")); cards, imgs = [], []
    for s in j["slides"]:
        items = [" : ".join(x[:2]) + (f" ({x[2]})" if len(x) > 2 else "") for x in s.get("items", s.get("rows", []))]
        items = [i.replace("\n", ", ") for i in items]
        if s["type"] == "index": items = [f"{k} : {v[1]}" for k, v in AXES.items()]
        if s["type"] == "breath": items = [f"{s['inhale']}초 들이쉬기", f"{s['exhale']}초 내쉬기"]
        cards.append({"title": s["title"], "sub": s.get("sub") or s.get("tag"), "body": "\n".join(filter(None, [s.get("body"), s.get("ask")])) , "items": items + ([s["note"]] if s.get("note") else [])})
    for f in sorted((d / "cards").glob("*.png")):
        n = f"img/{pid}-{f.stem}.jpg"; Image.open(f).convert("RGB").save(site / n, quality=86); imgs.append(n)
    return {"cards": cards, "imgs": imgs, "caption": j["caption"], "checks": j.get("checks", []), "why": j.get("why", "")}

def from_md(f):
    t = f.read_text("utf-8"); cards = []
    body, rest = t.split("## 캡션", 1); cap, tail = rest.split("\n---", 1)
    for b in re.split(r"\n\*\*\d+장[^\n]*\*\*\n", body)[1:]:
        c = {"items": []}
        for l in b.splitlines():
            if m := re.match(r"- (제목|부제|본문|사진 제안): (.+)", l): c[{"제목": "title", "부제": "sub", "본문": "body", "사진 제안": "photo"}[m[1]]] = m[2].replace(" / ", "\n")
            elif l.startswith("  "): c["items"].append(re.sub(r"^- ", "", l.strip()))
        cards.append(c)
    chk = re.search(r"\*\*확인할 것\*\*:? ?(.*?)(?=\n\n\*\*|\Z)", tail, re.S)
    why = re.search(r"\*\*판단 기준\*\*: (.+)", t)
    return {"cards": cards, "imgs": [], "caption": cap.strip(), "checks": [x.strip(" -") for x in chk[1].splitlines() if x.strip()] if chk else [], "why": why[1] if why else ""}

posts, mon = [], 1
for l in (R / "편성표.md").read_text("utf-8").splitlines():
    if m := re.match(r"## (\d+)월 발행", l): mon = int(m[1])
    r = [x.strip() for x in l.strip().strip("|").split("|")] if l.startswith("|") else []
    if len(r) != 6 or not r[0].isdigit(): continue
    n, date, ax, topic, st, where = r; day, wd = date.split(); pid = f"p{int(n):02d}"
    base = {"id": pid, "month": mon, "day": int(day), "n": (Date(2027, mon, int(day)) - Date(2027, 1, 1)).days + 1, "wd": wd, "axis": ax, "topic": topic, "need": "" if st == "완료" else st, "cards": [], "imgs": [], "caption": "", "checks": [], "why": ""}
    if where.startswith("posts/"): base |= from_json(next(R.glob(where + "*")), pid)
    elif st == "완료": base |= from_md(next((R / "원고").glob(f"2027-{mon:02d}-{int(day):02d}-*.md")))
    posts.append(base)
posts.sort(key=lambda p: p["n"])
PEOPLE = json.loads((R / "web/config.json").read_text("utf-8"))["people"]
def data(local): return json.dumps({"local": local, "api": "https://api.github.com", "people": PEOPLE, "site": "https://a034243-source.github.io/WOC.mag/", "axes": {k: v[0] for k, v in AXES.items()}, "posts": posts}, ensure_ascii=False).replace("<", "\\u003c")
tpl = (R / "web/template.html").read_text("utf-8")
(site / "index.html").write_text(tpl.replace("__DATA__", data(False)), "utf-8")
# 로그인 없이 여는 공유용 (깃허브 페이지)
pub = R / "docs"; (pub / "img").mkdir(parents=True, exist_ok=True)
for f in (pub / "img").glob("*.jpg"): f.unlink()
for f in (site / "img").glob("*.jpg"): shutil.copy(f, pub / "img" / f.name)
(pub / "index.html").write_text(tpl.replace("<title>WOC 편집실", '<meta name="robots" content="noindex,nofollow"><title>' + "WOC 편집실", 1).replace("__DATA__", data(True)), "utf-8")
con = (R / "web/concept.html").read_text("utf-8").replace("__AXES__", "".join(f'<div style="--c:{v[0]}"><b>{k.replace("&", "&amp;")}</b><span>{v[1]}</span><small>{v[0]}</small></div>' for k, v in AXES.items()))
(pub / "concept.html").write_text(con, "utf-8")
(pub / ".nojekyll").write_text("")
for p in posts: print(p["id"], p["month"], p["day"], p["axis"], len(p["cards"]), len(p["imgs"]), len(p["checks"]), all(c.get("title") for c in p["cards"]))
