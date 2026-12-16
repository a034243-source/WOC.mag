"""WOC 카드뉴스 생성기.  사용법: python make.py            (전체)
                              python make.py 001        (001로 시작하는 폴더만)
폴더에 1.jpg, 2.jpg ... 를 넣으면 같은 번호 카드의 그림이 그 사진으로 바뀝니다."""
import sys, json, math, html, random, subprocess, tempfile, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
W, H = 1080, 1350
INK, PAPER = "#17211E", "#EDF0EE"
AXES = {  # 축: (색, 한 줄 설명)
    "CLUB": ("#C9402B", "멤버 인터뷰, 모임, 행사"),
    "NEWS": ("#2B3038", "업계 소식, 신제품, 대회"),
    "PLAY": ("#0E6A88", "서핑, 캠핑, 트레킹, 다이빙"),
    "MOVE": ("#B4620A", "러닝, 요가, 스트레칭"),
    "OUT THERE": ("#2C6142", "코스, 스팟, 시즌별 가볼 곳"),
    "KIT": ("#38597C", "장비 리뷰, 입문 장비, 브랜드"),
    "F&B": ("#97304A", "아웃도어 먹거리, 회복 식단"),
    "RESET": ("#5F5D92", "쉼, 호흡, 수면, 디지털 디톡스"),
}
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]

def rgb(h): return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], float)

# ---------- 사진이 없을 때 쓰는 풍경 그림 ----------
def noise1d(n, rng, rough=0.5, base=3):
    y, amp, f = np.zeros(n), 1.0, base
    while f < n / 3:
        y += amp * np.interp(np.linspace(0, f, n), np.arange(f + 1), rng.uniform(-1, 1, f + 1))
        amp *= rough; f *= 2
    return y

def sky(top, mid, low, horizon):
    t = np.arange(H) / H
    stops = [0, horizon * .6, horizon, 1]
    cols = np.stack([rgb(top), rgb(mid), rgb(low), rgb(low)])
    return np.repeat(np.stack([np.interp(t, stops, cols[:, c]) for c in range(3)], 1)[:, None], W, 1)

def grain(a, rng, s=5): return np.clip(a + rng.normal(0, s, (H, W, 1)), 0, 255).astype("uint8")

def ridges(seed, top, mid, low, near, sun=None, tent=False, snow=False, horizon=.56):
    rng = np.random.default_rng(seed); a = sky(top, mid, low, horizon)
    yy, xx = np.mgrid[0:H, 0:W]
    if sun:
        x, y, r, c = sun; d = np.hypot(xx - x, yy - y)
        a += (rgb(c) - a) * (np.exp(-d / (r * 3.2)) * .55)[..., None]
        a += (rgb(c) - a) * np.clip(r - d, 0, 1)[..., None]
    n = 6; last = None
    for i in range(n):
        k = i / (n - 1)
        line = H * (horizon + .02 + .36 * k ** 1.15) + noise1d(W, rng, .47, 3 + i % 2) * (75 - 14 * k)
        col = rgb(low) * (1 - k) ** 1.1 + rgb(near) * (1 - (1 - k) ** 1.1)
        depth = np.clip((yy - line) / 300, 0, 1)[..., None]
        body = col + (rgb(low) - col) * depth * (.6 * (1 - k))
        a += (body - a) * np.clip(yy - line, 0, 1)[..., None]
        last = line if i < n - 1 else last
    img = Image.fromarray(grain(a, rng)); d = ImageDraw.Draw(img, "RGBA")
    if tent:
        x = 800; y = int(last[x]) + 26
        glow = Image.new("RGBA", (W, H)); g = ImageDraw.Draw(glow)
        g.ellipse([x - 120, y - 110, x + 120, y + 60], fill=(255, 190, 110, 120))
        img.paste(glow.filter(ImageFilter.GaussianBlur(45)), (0, 0), glow.filter(ImageFilter.GaussianBlur(45)))
        d = ImageDraw.Draw(img, "RGBA")
        d.polygon([(x - 48, y), (x, y - 56), (x + 48, y)], fill=(255, 205, 135))
        d.polygon([(x - 9, y), (x, y - 56), (x + 13, y)], fill=(150, 84, 48))
    if snow:
        for _ in range(230):
            x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 3.4)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(rng.uniform(70, 190))))
    return img

def forest(seed, top, low, near):
    rng = np.random.default_rng(seed); rnd = random.Random(seed)
    img = Image.fromarray(np.clip(sky(top, low, low, .8), 0, 255).astype("uint8")); S = 2
    def branch(d, x, y, ang, ln, w, col, depth):
        x2, y2 = x + math.cos(ang) * ln, y - math.sin(ang) * ln
        d.line([x, y, x2, y2], fill=col, width=max(1, int(w)))
        if depth:
            for _ in range(2):
                branch(d, x2, y2, ang + rnd.uniform(-.55, .55), ln * rnd.uniform(.6, .85), w * .6, col, depth - 1)
    for layer in range(5):
        k = layer / 4
        col = tuple(int(v) for v in rgb(low) * (1 - k) * .93 + rgb(near) * k) if k else tuple(int(v * .94) for v in rgb(low))
        big = img.resize((W * S, H * S)); d = ImageDraw.Draw(big)
        ground = (.80 + .13 * k) * H
        for _ in range([22, 16, 11, 6, 3][layer]):
            x = rnd.uniform(-20, W + 20); w = (5 + 30 * k ** 1.6) * rnd.uniform(.75, 1.25); lean = rnd.uniform(-35, 35)
            d.polygon([((x - w * .62) * S, ground * S), ((x + w * .62) * S, ground * S),
                       ((x + lean + w * .3) * S, 0), ((x + lean - w * .3) * S, 0)], fill=col)
            for _ in range(7):
                t = rnd.uniform(.15, .72); side = rnd.choice([0, 1])
                branch(d, (x + lean * (1 - t)) * S, ground * t * S, (.75 if side else math.pi - .75) + rnd.uniform(-.25, .3),
                       (46 + 70 * k) * S * rnd.uniform(.6, 1.1), w * .26 * S + 1, col, 3)
        img = big.resize((W, H), Image.LANCZOS)
        a = np.asarray(img).astype(float); yy = np.arange(H)[:, None]
        g = ground - 12 + noise1d(W, rng, .4, 3) * 15
        tone = rgb("#F4F5FA") * (.90 + .08 * k)
        a += (tone - a) * np.clip((yy - g) / 16, 0, 1)[..., None]
        fog = np.exp(-((yy - ground) / 190.0) ** 2) * .42 * (1 - k)
        a += (rgb(low) - a) * np.broadcast_to(fog, (H, W))[..., None]
        img = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    return Image.fromarray(grain(np.asarray(img).astype(float), rng, 4))

SCENES = {
    "sunrise": lambda: ridges(11, "#2E4A63", "#C9836B", "#F3C9A0", "#14211F", sun=(735, 690, 62, "#FFF0D2")),
    "day": lambda: ridges(27, "#7FA3AE", "#B9CFD0", "#E4EBE6", "#1F3D33"),
    "winter-forest": lambda: forest(8, "#4A4B78", "#C3C3DC", "#2A2A44"),
    "snow-dawn": lambda: ridges(63, "#3A4F6E", "#B79AA8", "#F0D9D2", "#3B4C63", sun=(300, 742, 46, "#FFF6EA"), snow=True),
    "winter-night": lambda: ridges(40, "#16263B", "#3C5A7C", "#9DB3C9", "#0E1826", tent=True, snow=True),
}

# ---------- 카드 ----------
def esc(s): return html.escape(s or "").replace("\n", "<br>")

def profile(i, total, seed):
    """모든 카드를 가로지르는 하나의 고도 곡선. 넘길 때마다 길이 이어진다."""
    y = noise1d(W * total + 1, np.random.default_rng(seed + 500), .42, total * 2)
    y = 1238 - (y - y.min()) / (y.max() - y.min()) * 88
    pts = " ".join(f"{x},{y[i * W + x]:.1f}" for x in range(0, W + 1, 4))
    mx = round(90 + 900 * i / max(1, total - 1))
    return (f'<svg class="trail" viewBox="0 0 {W} {H}"><polyline points="{pts}"/>'
            f'<circle cx="{mx}" cy="{y[i * W + mx]:.1f}" r="11"/></svg>')

def slide(s, i, total, post, seed, img):
    color, _ = AXES[post["axis"]]; t = s["type"]
    photo = f'<div class="photo" style="background-image:url({img})"></div>' if img else ""
    title = f'<h2>{esc(s.get("title"))}</h2>' if s.get("title") else ""
    body = f'<p class="body">{esc(s["body"])}</p>' if s.get("body") else ""
    note = f'<p class="note">{esc(s["note"])}</p>' if s.get("note") else ""
    if t == "cover":
        inner = f'{photo}<div class="veil"></div><div class="covertext"><h1>{esc(s["title"])}</h1><p class="sub">{esc(s.get("sub"))}</p></div>'
    elif t == "text":
        inner = f'{photo}<div class="box {"under" if img else "full"}">{title}{body}{note}</div>'
    elif t == "steps":
        rows = "".join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a, b in s["items"])
        inner = f'<div class="box full">{title}<ul class="l-steps">{rows}</ul>{note}</div>'
    elif t == "event":
        rows = "".join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a, b in s["rows"])
        inner = f'<div class="box full"><p class="tag">{esc(s["tag"])}</p>{title}<ul class="l-event">{rows}</ul>{note}</div>'
    elif t == "index":
        rows = "".join(f'<li style="background:{c}"><b>{html.escape(k)}</b><span>{d}</span></li>' for k, (c, d) in AXES.items())
        inner = f'<div class="box idx">{title}<ul class="l-index">{rows}</ul></div>'
    elif t == "bands":
        rows = "".join(f'<li><em>{esc(a)}</em><b>{esc(b)}</b><span>{esc(c)}</span></li>' for a, b, c in s["items"])
        inner = f'<div class="box full">{title}<ul class="l-bands">{rows}</ul>{note}</div>'
    elif t == "breath":
        a, b = s["inhale"], s["exhale"]; px = 900 / (a + b); xa = 90 + a * px
        inner = f'''<div class="box full">{title}</div><svg class="wave" viewBox="0 0 {W} {H}">
          <path d="M90 770 C{90+a*px*.45} 770 {xa-a*px*.4} 470 {xa} 470 C{xa+b*px*.35} 470 {990-b*px*.5} 770 990 770" />
          <line x1="{xa}" y1="485" x2="{xa}" y2="800"/></svg>
          <div class="wl" style="left:90px"><b>{a}초</b>들이쉬기</div><div class="wl" style="left:{xa+24}px"><b>{b}초</b>내쉬기</div>
          <div class="wn">{note}</div>'''
    else:
        inner = f'<div class="box end">{title}{body}<div class="ask">{esc(s["ask"])}</div></div>'
    dark = t in ("cover", "end", "breath") or s.get("dark")
    cls = f'card {t} {"dark" if dark else "light"} {"hasimg" if img else ""}'
    return (f'<section class="{cls}" style="--c:{color}">{inner}'
            f'<header><span class="axis">{html.escape(post["axis"])}</span><span>{i+1} / {total}</span></header>'
            f'{profile(i, total, seed)}<footer><span>WELLNESS OUTDOOR CLUB</span><span>{esc(s.get("foot", "WOC.mag"))}</span></footer></section>')

CSS = """
*{box-sizing:border-box;margin:0;padding:0}body{width:1080px}ul{list-style:none}
.card{position:relative;width:1080px;height:1350px;overflow:hidden;font-family:'Noto Sans KR';word-break:keep-all;font-size:40px;line-height:1.65}
.light{background:#EDF0EE;color:#17211E;--l:var(--c)}.dark{background:var(--c);color:#fff;--l:#fff}
header,footer{position:absolute;left:90px;right:90px;display:flex;justify-content:space-between;font-size:27px;line-height:1;font-weight:600}
header{top:84px}footer{bottom:58px;font-size:24px}
.light .axis{color:var(--c)}.axis{font-weight:800}
.hasimg.text header{color:#fff}.hasimg.text .axis{color:#fff}
.trail,.wave{position:absolute;inset:0;width:1080px;height:1350px}
.trail polyline{fill:none;stroke:var(--l);stroke-width:3;stroke-linejoin:round}.trail circle{fill:var(--l)}
h1,h2{font-family:'Noto Serif KR';font-weight:600;letter-spacing:-.025em}
h1{font-size:116px;line-height:1.24}h2{font-size:68px;line-height:1.36}
.photo{position:absolute;inset:0;background-size:cover;background-position:center 72%}
.text .photo{height:600px;bottom:auto}
.text .photo::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,24,30,.62),rgba(10,24,30,0) 48%)}
.covertext{text-shadow:0 0 14px rgba(12,16,34,.75),0 0 44px rgba(12,16,34,.6)}
.veil{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,18,24,.5),rgba(10,18,24,.3) 34%,rgba(10,18,24,0) 50%,rgba(10,18,24,0) 70%,rgba(10,18,24,.42))}
.covertext{position:absolute;left:90px;right:90px;top:196px}.sub{font-size:42px;margin-top:34px;font-weight:500;line-height:1.5}
.text:not(.hasimg) h2{font-size:82px}.text:not(.hasimg) .body{font-size:46px;margin-top:48px}
.box{position:absolute;left:90px;right:90px}.full{top:196px}.under{top:664px}.under h2{font-size:60px}.idx{top:176px}
.body{margin-top:34px}.under .body{margin-top:22px;font-size:38px;line-height:1.62}
.note{margin-top:40px;font-size:33px;line-height:1.6;opacity:.82}
.l-steps{margin-top:44px}.l-steps li{padding:27px 0;border-top:2px solid color-mix(in srgb,currentColor 22%,transparent)}
.l-steps b{display:block;font-size:42px;font-weight:700;color:var(--c);line-height:1.4}.dark .l-steps b{color:#fff}
.l-steps span{display:block;font-size:36px;line-height:1.5;margin-top:6px}
.l-index{margin:34px -90px 0}.l-index li{display:flex;align-items:center;height:94px;padding:0 90px;color:#fff;line-height:1}
.l-index b{width:290px;font-size:36px;font-weight:800}.l-index span{font-size:32px}
.l-bands{margin:44px -90px 0 0}.l-bands li{color:#fff;padding:26px 44px 28px;line-height:1.4}
.l-bands li:nth-child(1){background:color-mix(in srgb,var(--c) 62%,#fff);margin-left:200px;color:#17211E}
.l-bands li:nth-child(2){background:var(--c);margin-left:100px}.l-bands li:nth-child(3){background:color-mix(in srgb,var(--c) 55%,#0b1118)}
.l-bands em{font-style:normal;font-size:30px;font-weight:600;display:block}.l-bands b{font-family:'Noto Serif KR';font-size:50px;font-weight:600;display:block}
.l-bands span{font-size:32px}
.wave path{fill:none;stroke:#fff;stroke-width:9;stroke-linecap:round}.wave line{stroke:#fff;stroke-width:2;opacity:.5}
.wl{position:absolute;top:815px;font-size:36px;line-height:1.3}.wl b{display:block;font-family:'Noto Serif KR';font-size:76px;font-weight:600}
.wn{position:absolute;left:90px;right:90px;top:1010px}.wn .note{margin:0;opacity:1}
.tag{font-size:36px;font-weight:700;line-height:1.3;margin-bottom:18px}
.l-event{margin-top:40px}.l-event li{display:flex;padding:22px 0;border-top:2px solid rgba(23,33,30,.22);line-height:1.5}
.l-event b{flex:0 0 170px;font-size:36px;font-weight:700}.l-event span{font-size:38px}.event .note{margin-top:22px}
.end .box{top:270px}.end h2{font-size:84px;line-height:1.34}.end .ask{margin-top:70px;padding-top:36px;border-top:2px solid rgba(255,255,255,.45);font-size:40px;font-weight:600;line-height:1.55}
"""

def build(folder):
    post = json.loads((folder / "post.json").read_text("utf-8")); slides = post["slides"]; n = len(slides)
    seed = int(folder.name[:3]); tmp = Path(tempfile.mkdtemp()); out = folder / "cards"; out.mkdir(exist_ok=True)
    for old in out.glob("*.png"): old.unlink()
    parts = []
    for i, s in enumerate(slides):
        own = next((p for e in ("jpg", "jpeg", "png", "webp") if (p := folder / f"{i+1}.{e}").exists()), None); img = None
        if own: img = own.as_uri()
        elif s.get("scene"):
            SCENES[s["scene"]]().save(tmp / f"{i}.png"); img = (tmp / f"{i}.png").as_uri()
        parts.append(slide(s, i, n, post, seed, img))
    (tmp / "p.html").write_text(f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>' + "".join(parts), "utf-8")
    exe = next(b for b in BROWSERS if Path(b).exists()); shot = tmp / "all.png"
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", "--force-device-scale-factor=1",
                    f"--user-data-dir={tmp/'u'}", f"--window-size={W},{H*n}", "--virtual-time-budget=4000",
                    f"--screenshot={shot}", (tmp / "p.html").as_uri()], check=True, capture_output=True, timeout=120)
    full = Image.open(shot).convert("RGB"); assert full.size == (W, H * n), full.size
    sheet = Image.new("RGB", (n * 560 + 20, 715), "#ffffff")
    for i in range(n):
        c = full.crop((0, i * H, W, (i + 1) * H)); c.save(out / f"{i+1:02d}.png")
        sheet.paste(c.resize((540, 675), Image.LANCZOS), (20 + i * 560, 20))
    sheet.save(folder / "preview.png"); (folder / "caption.txt").write_text(post["caption"], "utf-8")
    shutil.rmtree(tmp, ignore_errors=True); print(folder.name, n, "cards")

if __name__ == "__main__":
    pre = sys.argv[1] if len(sys.argv) > 1 else ""
    for f in sorted((ROOT / "posts").iterdir()):
        if f.name.startswith(pre) and (f / "post.json").exists(): build(f)
