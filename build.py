#!/usr/bin/env python3
"""Dựng website từ posts/, notes/ và pages/ vào thư mục out/.   Chạy: ./preview.command"""
import datetime, hashlib, html, io, os, re, shutil, sys, unicodedata
from pathlib import Path
from urllib.parse import quote
import markdown, yaml
from markdown.inlinepatterns import InlineProcessor
from markdown.util import AtomicString
from xml.etree import ElementTree
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
PREVIEW = os.environ.get("PREVIEW") == "1"  # trang viết bài dùng: hiện cả bản nháp, dựng vào thư mục riêng
OUT = ROOT / (".preview" if PREVIEW else "out")
LANGS = ("vi", "en")
UI = {
    "vi": dict(home="Trang chủ", like="Thích", reads="lượt đọc", read1="lượt đọc", name="Tên (không bắt buộc)", msg="Lời nhắn", send="Gửi", anon="Ẩn danh", mine="không tính bạn", copy="Chép link", copied="Đã chép link", notify="Báo cho mình khi có trả lời", email="Email của bạn", private="Email không hiện trên trang. Bạn chỉ nhận một thư, sau đó địa chỉ được xoá.",
               thanks="Cảm ơn bạn! Lời nhắn sẽ hiện sau khi được duyệt.", fail="Chưa gửi được. Bạn thử lại sau nhé.",
               full="Xem cả ảnh", latest="Ghi chú gần đây", notes="Ghi chú", about="Về mình", notes_about="Ghi chú các bài mình học, xếp theo môn.",
               only="Chỉ có tiếng Anh", notice="Bài này chỉ có bản tiếng Anh.", more="Bài khác", cats="Chuyên mục",
               prev="Bài trước", next="Bài sau", toc="Mục lục", read="phút đọc", skip="Tới nội dung", other="Khác", lesson="bài", lessons="bài", posts="Bài viết", tagged="Những bài có cùng hashtag này.", empty="Chưa có bài nào.", back="← Tất cả ghi chú"),
    "en": dict(home="Home", like="Like", reads="reads", read1="read", name="Name (optional)", msg="Your message", send="Send", anon="Anonymous", mine="not counting you", copy="Copy link", copied="Link copied", notify="Email me when there is a reply", email="Your email", private="Your email is never shown on the site. You get one email, then the address is deleted.",
               thanks="Thank you! Your message will appear once it is approved.", fail="That didn't send. Please try again later.",
               full="View full image", latest="Recent notes", notes="Notes", about="About", notes_about="Notes from what I study, grouped by course.",
               only="Vietnamese only", notice="This post is only available in Vietnamese.", more="More posts", cats="Categories",
               prev="Previous", next="Next", toc="Contents", read="min read", skip="Skip to content", other="Other", lesson="lesson", lessons="lessons", posts="Posts", tagged="Everything with this hashtag.", empty="Nothing here yet.", back="← All notes"),
}
esc = lambda s: html.escape(str(s), quote=True)
SITE = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
CATS = SITE["categories"]
COLORS = ("yellow", "green", "blue", "pink", "purple")
BANNER = ROOT / "banner.jpg"  # ảnh ngang ở đầu trang; xoá file này thì trang tự bỏ ảnh bìa
NOTES_COLOR = SITE.get("notes_color", "blue")


def look():
    """Kiểu chữ tiêu đề, độ bo góc và cỡ chữ, chỉnh trong site.yaml hoặc trang Cài đặt."""
    v = SITE.get("look") or {}
    font = "--serif:Nunito,sans-serif;" if v.get("heading") == "sans" else ""
    return f"{font}--r:{min(40, max(0, int(v.get('radius', 20))))}px;--fs:{min(22, max(14, float(v.get('text', 16.5))))}px"


def stop(msg):
    sys.exit(f"✗ {msg}")


# đổi theo nội dung file, để trình duyệt không dùng lại bản cũ sau mỗi lần cập nhật
VER = hashlib.sha1(b"".join((ROOT / "theme" / n).read_bytes() for n in ("style.css", "echo.js"))).hexdigest()[:8]
API = str(SITE.get("api") or "").strip()
if API and not re.fullmatch(r"https://script\.google\.com/macros/s/[\w-]+/exec", API):
    stop("site.yaml: api phải có dạng https://script.google.com/macros/s/.../exec")
for _c in (NOTES_COLOR, *(c.get("color", "yellow") for c in CATS.values())):
    if _c not in COLORS:
        stop(f"site.yaml: màu '{_c}' không có. Chọn một trong: {', '.join(COLORS)}")


def day(d, lang):
    return f"{d.day}/{d.month}/{d.year}" if lang == "vi" else f"{d:%b} {d.day}, {d.year}"


def read_md(f):
    m = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)", f.read_text(encoding="utf-8"), re.S)
    if not m:
        stop(f"{f.relative_to(ROOT)}: thiếu phần --- ở đầu file")
    try:
        return yaml.safe_load(m[1]) or {}, m[2]
    except yaml.YAMLError as e:
        stop(f"{f.relative_to(ROOT)}: phần đầu file viết sai.\n{e}")


def save_image(data, dst, size=1600):
    """Thu nhỏ còn tối đa 1600px (ảnh bìa: 2400px), và bỏ thông tin ẩn trong ảnh (vị trí chụp, máy ảnh)."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    icc = im.info.get("icc_profile")  # giữ hệ màu, nếu không ảnh iPhone sẽ bị nhạt
    im.thumbnail((size, size))
    dst.parent.mkdir(parents=True, exist_ok=True)
    clean = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
    clean.info.clear()
    clean.save(dst, "WEBP", quality=84, icc_profile=icc)


def strip_gps():
    """Xoá vị trí chụp ngay trong file ảnh ở thư mục này, vì repo công khai thì ai cũng tải được ảnh gốc."""
    for f in [BANNER, *(p for p in (ROOT / "posts").rglob("*") if p.suffix.lower() in (".jpg", ".jpeg"))]:
        if not f.exists():
            continue
        try:
            im = Image.open(io.BytesIO(f.read_bytes()))
        except OSError:
            stop(f"{f.relative_to(ROOT)}: không đọc được ảnh này")
        exif = im.getexif()
        if 0x8825 in exif:
            del exif[0x8825]
            out = io.BytesIO()
            im.save(out, "JPEG", quality="keep" if im.format == "JPEG" else 95, exif=exif, icc_profile=im.info.get("icc_profile"))
            f.write_bytes(out.getvalue())
            print(f"  đã xoá vị trí chụp trong {f.relative_to(ROOT)}")


class Math(InlineProcessor):
    """$...$ và $$...$$: giữ nguyên TeX, KaTeX vẽ khi mở trang."""
    def handleMatch(self, m, data):
        el = ElementTree.Element("span", {"class": "math block" if m[1] else "math"})
        el.text = AtomicString((m[1] or m[2]).strip())
        return el, m.start(0), m.end(0)


def to_html(text, poem=True):
    """Markdown của ô soạn bài (editor/rich.js) -> HTML. Trả về cả mục lục."""
    conv = markdown.Markdown(extensions=["extra", "sane_lists", "toc", *(["nl2br"] if poem else [])])
    conv.ESCAPED_CHARS = [*conv.ESCAPED_CHARS, *"$~=|:<"]
    conv.inlinePatterns.register(Math(r"(?<!\\)(?:\$\$(.+?)\$\$|\$([^$\n]+?)\$)", conv), "math", 185)   # sau `code`, trước dấu \\
    text = re.sub(r"^((?:> ?)*\s*(?:[-*+]|\d+\.) )\[([ xX])\] ", lambda m: f'{m[1]}<i data-check="{0 if m[2] == " " else 1}"></i>', text, flags=re.M)
    out = conv.convert(text)
    return re.sub(r'<li>(\s*<p>)?<i data-check="(\d)"></i>', r'<li data-check="\2">\1', out), conv.toc_tokens


def media(folder, name, slug):
    src = (folder / name).resolve()
    if not src.is_file() or not src.is_relative_to(folder.resolve()):
        stop(f"posts/{slug}: không thấy ảnh {name}")
    dst = OUT / "media" / slug / (src.name if src.suffix.lower() == ".svg" else src.name + ".webp")
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() == ".svg":
            shutil.copy2(src, dst)
        else:
            try:
                save_image(src.read_bytes(), dst)
            except OSError:
                stop(f"posts/{slug}: không đọc được ảnh {name}. Hãy đổi sang JPG hoặc PNG.")
    return dst.relative_to(OUT).as_posix()


def tag_name(x):
    """Tên hashtag gọn lại: bỏ dấu #, khoảng trắng thành gạch nối."""
    return re.sub(r"[^\w+.&-]", "", re.sub(r"\s+", "-", unicodedata.normalize("NFC", str(x)).strip(" #\t\n"))).strip("-.")[:40].strip("-.")


def tag_key(x):
    """Địa chỉ trang của hashtag. #Thống-kê và #thong-ke là một."""
    return url_key(tag_name(x))


def url_key(x):
    """Bỏ dấu, viết thường, nối bằng gạch: dùng làm địa chỉ trang."""
    t = unicodedata.normalize("NFD", str(x).replace("đ", "d").replace("Đ", "D").replace("+", "plus"))
    return re.sub(r"[^\w]+", "-", "".join(c for c in t if not unicodedata.combining(c)).lower()).strip("-")


def tag_list(v):
    """Danh sách hashtag, bỏ thẻ rỗng và thẻ trùng. Viết tay thì dùng [a, b] hoặc "a, b"."""
    out = {}
    for x in re.split(r"[,#]", v) if isinstance(v, str) else v if isinstance(v, list) else []:
        if tag_key(x):
            out.setdefault(tag_key(x), tag_name(x))
    return list(out.values())[:20]


def tag_links(tags, lang, names, on=""):
    return "".join(f'<a href="@@/{lang}/tags/{quote(k)}/index.html"{" aria-current=page" if k == on else ""}>#{esc(names[k])}</a>' for k in dict.fromkeys(map(tag_key, tags)))


def load_order(local=False):
    """Thứ tự tự sắp và lời giới thiệu môn. order.yaml nằm trên GitHub, chỉ có bài đã đăng; .order.yaml chỉ ở máy này, có cả bản nháp."""
    f = ROOT / ".order.yaml"
    f = f if local and f.exists() else ROOT / "order.yaml"
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None) or {}
    groups = [{"id": str(g["id"]), **{l: str(g.get(l) or "") for l in LANGS}} for g in d.get("groups") or []]
    ids = {g["id"] for g in groups}
    return dict({k: [str(x) for x in d.get(k) or []] for k in ("posts", "notes")}, groups=groups,
                courses={str(c): dict({l: str(v.get(l) or "") for l in LANGS}, group=str(v.get("group") or "") if str(v.get("group") or "") in ids else "") for c, v in (d.get("courses") or {}).items()})


def arrange(items, order, key):
    """items đang xếp mới nhất trước. Bài chưa có trong order: bài viết chen vào theo ngày, ghi chú xuống cuối môn của nó."""
    if not order:
        return items
    pos = {k: i for i, k in enumerate(order)}
    out = sorted((x for x in items if x[key] in pos), key=lambda x: pos[x[key]])
    for x in reversed([x for x in items if x[key] not in pos]):
        if "course" in x:
            at = max((i + 1 for i, y in enumerate(out) if y["course"] == x["course"]), default=0)
        else:
            at = next((i for i, y in enumerate(out) if y["date"] <= x["date"]), len(out))
        out.insert(at, x)
    return out


def load_posts():
    posts = []
    for folder in sorted(p for p in (ROOT / "posts").glob("*") if p.is_dir()):
        v = {}
        for lang in LANGS:
            f = folder / f"{lang}.md"
            if not f.exists():
                continue
            meta, body = read_md(f)
            if meta.get("draft") and not PREVIEW:
                continue
            if not meta.get("title") or meta.get("category") not in CATS or not isinstance(meta.get("date"), datetime.date):
                stop(f"posts/{folder.name}/{lang}.md: cần title, date (vd. 2026-12-29) và category là một trong: {', '.join(CATS)}")
            body, toc = to_html(body)
            body = re.sub(r'(<img[^>]*?src=")(?![a-z]+:|/)([^"]+)"', lambda m: f'{m[1]}@@/{esc(media(folder, html.unescape(m[2]), folder.name))}"', body)
            plain = html.unescape(re.sub(r"<[^>]+>", " ", body)).split()
            # bài không có ảnh: thẻ ngoài trang chủ hiện vài dòng mở đầu, giữ nguyên chỗ xuống dòng
            para = re.search(r"<p>(.*?)</p>", body, re.S)
            lines = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.split(r"<br\s*/?>", para[1])] if para else []
            v[lang] = dict(meta, body=body, lines=[x for x in lines if x][:4], toc=[t for t in toc if t["level"] == 2],
                           cover=media(folder, meta["cover"], folder.name) if meta.get("cover") else "",
                           excerpt=" ".join(plain[:26]) + (" …" if len(plain) > 26 else ""), mins=max(1, round(len(plain) / 220)))
        if v:
            first = next(iter(v.values()))
            posts.append(dict(slug=folder.name, v=v, date=first["date"], cat=first["category"], tags=tag_list(first.get("tags"))))
    return arrange(sorted(posts, key=lambda p: (p["date"], p["slug"]), reverse=True), load_order(PREVIEW)["posts"], "slug")


def note_info(f, t):
    """Tên, môn, ngày của một ghi chú. File .yaml cùng tên (nếu có) được ưu tiên hơn nội dung HTML."""
    pick = lambda rx: html.unescape(re.sub(r"<[^>]+>", "", m[1])).strip() if (m := re.search(rx, t, re.S | re.I)) else ""
    side = f.with_suffix(".yaml")
    meta = (yaml.safe_load(side.read_text(encoding="utf-8")) or {}) if side.exists() else {}
    date = meta.get("date")
    if not isinstance(date, datetime.date):
        try:
            date = datetime.datetime.strptime(re.search(r"[A-Z][a-z]{2} \d{1,2}, \d{4}", pick(r'<div class="meta">(.*?)</div>'))[0], "%b %d, %Y").date()
        except (TypeError, ValueError):
            date = datetime.date.fromtimestamp(f.stat().st_mtime)
    return dict(title=str(meta.get("title") or pick(r"<h1[^>]*>(.*?)</h1>") or pick(r"<title[^>]*>(.*?)</title>") or f.stem),
                course=str(meta.get("course") or pick(r'<span class="course">(.*?)</span>') or "Notes"), date=date, draft=bool(meta.get("draft")), tags=tag_list(meta.get("tags")), named=bool(meta))


def load_notes():
    """File .html trong notes/: xuất từ Study Notes (Export → Web page), hoặc HTML bất kỳ."""
    notes = []
    for f in sorted((ROOT / "notes").glob("**/*.html")):
        t = f.read_text(encoding="utf-8")
        n = note_info(f, t)
        if n["draft"] and not PREVIEW:
            continue
        slug = re.sub(r"[^\w]+", "-", f.relative_to(ROOT / "notes").with_suffix("").as_posix().lower()).strip("-")
        if any(x["slug"] == slug for x in notes):
            stop(f"notes/: hai file trùng tên {slug}")
        if n["named"]:  # đổi tên trong trang viết bài thì đổi luôn trong ghi chú
            for rx, v in ((r"(<title[^>]*>).*?(</title>)", n["title"]), (r"(<h1[^>]*>).*?(</h1>)", n["title"]), (r'(<span class="course">).*?(</span>)', n["course"])):
                t = re.sub(rx, lambda m: m[1] + esc(v) + m[2], t, count=1, flags=re.S | re.I)
        if re.search(r"^\.text\{background:color-mix", t, re.M):  # bản xuất cũ của Study Notes: tên .text trùng với chữ trong công thức KaTeX
            t = re.sub(r"^\.text[{,].*$", lambda m: re.sub(r"\.text(?=[ ,{])", ".note", m[0]), t, flags=re.M).replace('<div class="text">', '<div class="note">')
        notes.append(dict(n, id=f.relative_to(ROOT / "notes").with_suffix("").as_posix(), slug=slug, html=t))
    return arrange(sorted(notes, key=lambda n: (n["date"], n["slug"]), reverse=True), load_order(PREVIEW)["notes"], "id")


# bấm ra ngoài hoặc nhấn Esc thì đóng menu What?
# nút chép link ở trang chuyên mục, khoá, nhóm, hashtag
COPY_JS = """;(()=>{const b=document.querySelector(".cplink"),t=b.textContent;let w;b.onclick=async()=>{const u=location.href.split(/[?#]/)[0].replace(/(https?:.*\\/)index\\.html$/,"$1");try{await navigator.clipboard.writeText(u)}catch{prompt(b.title,u);return}b.textContent=b.dataset.ok;clearTimeout(w);w=setTimeout(()=>b.textContent=t,2000)}})()"""
MENU_JS = """const d=document.querySelector(".bar details");document.addEventListener("click",e=>{if(!d.contains(e.target))d.open=false});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&d.open){d.open=false;d.firstElementChild.focus()}})"""


# kéo trang xuống: ảnh bìa trôi theo một đoạn ngắn rồi dừng. Máy bật "giảm chuyển động" thì ảnh đứng yên.
BANNER_JS = """
;(()=>{const box=document.querySelector(".banner .bg"),img=box.firstElementChild;if(matchMedia("(prefers-reduced-motion:reduce)").matches)return;
let now=null,busy=false;
const goal=()=>{const h=box.offsetHeight,p=Math.min(1,Math.max(0,scrollY/(h*.6)));return(1-(1-p)**2)*(img.offsetHeight-h)};
const step=()=>{const g=goal();now=now===null?g:now+(g-now)*.09;if(Math.abs(g-now)<.2){now=g;busy=false}else requestAnimationFrame(step);img.style.transform=`translate3d(0,${now}px,0)`};
const go=()=>{if(!busy){busy=true;requestAnimationFrame(step)}};
addEventListener("scroll",go,{passive:true});addEventListener("resize",go);go()})()"""


def write(path, text):
    """@@ trong text = đường về thư mục gốc, nên trang chạy được ở mọi địa chỉ."""
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text.replace("@@", os.path.relpath(OUT, f.parent)), encoding="utf-8")


def page(lang, rest, title, head, main, desc="", here="", banner=False, photo="", kind="website"):
    u = UI[lang]
    copy = rest.startswith(("category/", "notes/", "courses/", "topics/", "tags/"))
    if copy:
        back = f'<a href="@@/{lang}/notes/index.html">{u["back"]}</a>' if rest.startswith(("courses/", "topics/")) else ""
        main = f'<div class="linkbar">{back}<button type="button" class="cplink" title="{u["copy"]}" data-ok="{u["copied"]}" aria-live="polite">{u["copy"]}</button></div>' + main
    # thanh menu luôn bằng tiếng Anh, ở cả hai bản
    link = lambda h, t: f'<a href="@@/{lang}/{h}index.html"{" aria-current=page" if h == here else ""}>{esc(t)}</a>'
    what = [("notes/", UI["en"]["notes"])] + [(f"category/{k}/", c["en"]) for k, c in CATS.items()]
    on = ' class="on"' if here in dict(what) else ""
    nav = link("", "Home") + link("about/", "Who?") + f'<details><summary{on}>What?</summary><div>{"".join(link(h, t) for h, t in what)}</div></details>'
    sw = "".join(f'<a href="@@/{l}/{rest}index.html" lang="{l}" hreflang="{l}" aria-label="{n}"{" aria-current=true" if l == lang else ""}>{l.upper()}</a>' for l, n in (("vi", "Tiếng Việt"), ("en", "English")))
    hue = NOTES_COLOR if here == "notes/" else next((c.get("color", "yellow") for k, c in CATS.items() if here == f"category/{k}/"), "yellow")
    # trang chủ: tên trang chỉ hiện một lần, cỡ lớn, ngay trên thanh menu
    brand = f'<h1 class="brand">{esc(SITE["name"])}</h1>' if rest == "" else f'<a class="brand" href="@@/{lang}/index.html">{esc(SITE["name"])}</a>'
    banner = banner and BANNER.exists()
    if banner and rest == "":
        brand = '<span class="brand"></span>'
        head = f'<div class="head"><h1>{esc(SITE["name"])}</h1><p>{esc(SITE["tagline"][lang])}</p></div>'
    cls = "banner" + ("" if rest == "" else " short") if banner else "top"
    pic = '<div class="bg"><img src="@@/media/banner.webp" alt=""></div>' if banner else ""
    full = SITE["name"] if title == SITE["name"] else f'{title} · {SITE["name"]}'
    write(f"{lang}/{rest}index.html", f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title><meta name="description" content="{esc(desc or SITE['tagline'][lang])}">{share(lang, f"{lang}/{rest}index.html", title, desc, photo, kind)}
<link rel="icon" href="@@/theme/icon.svg"><link rel="stylesheet" href="@@/theme/style.css?v={VER}"></head>
<body style="--hl:var(--{hue});{look()}"><a class="skip" href="#main">{u['skip']}</a>
<header class="{cls}">{pic}<div class="wrap"><div class="bar">{brand}<nav lang="en">{nav}</nav><div class="lang">{sw}</div></div>{head}</div></header>
<main id="main" class="wrap">{main}</main><footer class="wrap">© {datetime.date.today().year} {esc(SITE['name'])}</footer><script>{MENU_JS}{BANNER_JS if banner else ""}{COPY_JS if copy else ""}</script></body></html>""")


def site_url():
    """Địa chỉ thật của trang, cần cho ảnh xem trước. GitHub tự cho biết tên repo; muốn khác thì thêm dòng url vào site.yaml."""
    if SITE.get("url"):
        return str(SITE["url"]).rstrip("/") + "/"
    user, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    return f"https://{user.lower()}.github.io/" + ("" if repo.lower() == f"{user.lower()}.github.io" else f"{repo}/") if repo else ""


def share_image(rel):
    """Bản JPEG 1200x630 của một ảnh đã dựng: nhiều ứng dụng nhắn tin không đọc được WebP hay ảnh dọc."""
    src = OUT / rel
    name = f"media/share/{hashlib.sha1(src.read_bytes()).hexdigest()[:12]}.jpg"
    if not (OUT / name).exists():
        im = Image.open(src)
        icc, im = im.info.get("icc_profile"), im.convert("RGBA")
        flat = Image.new("RGB", im.size, "white")
        flat.paste(im, mask=im.getchannel("A"))
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        ImageOps.fit(flat, (1200, 630), Image.LANCZOS).save(OUT / name, "JPEG", quality=78, icc_profile=icc)
    return name


def share(lang, path, title, desc, pic="", kind="website"):
    """Thẻ Open Graph: Zalo, Messenger, iMessage... đọc để hiện ảnh, tên bài và vài dòng mở đầu khi dán link."""
    base = site_url()
    if not pic and (OUT / "media/banner.webp").exists():
        pic = "media/banner.webp"
    tags = [("og:type", kind), ("og:site_name", SITE["name"]), ("og:title", title), ("og:description", desc or SITE["tagline"][lang]), ("og:locale", {"vi": "vi_VN", "en": "en_US"}[lang])]
    if base:
        tags.append(("og:url", base + quote(re.sub(r"index\.html$", "", path))))
        if pic:
            tags += [("og:image", base + quote(share_image(pic))), ("og:image:type", "image/jpeg"), ("og:image:width", 1200), ("og:image:height", 630)]
    return "".join(f'<meta property="{k}" content="{esc(v)}">' for k, v in tags) + f'<meta name="twitter:card" content="{"summary_large_image" if base and pic else "summary"}">'


# chỉ bài có công thức mới tải KaTeX
MATH = """<link rel="stylesheet" href="@@/theme/katex/katex.min.css"><script src="@@/theme/katex/katex.min.js" defer></script>
<script>addEventListener("DOMContentLoaded",()=>document.querySelectorAll(".math").forEach(e=>{const t=e.textContent;try{katex.render(t,e,{displayMode:e.classList.contains("block"),throwOnError:false})}catch{}}))</script>"""


def heading(title, sub=""):
    return f'<div class="head"><h1>{esc(title)}</h1>{f"<p>{esc(sub)}</p>" if sub else ""}</div>'


def post_item(p, lang):
    v = p["v"].get(lang) or next(iter(p["v"].values()))
    return dict(url=f"@@/{lang}/posts/{p['slug']}/index.html", title=v["title"], lines=v["lines"], cover=v["cover"], date=p["date"],
                label=CATS[p["cat"]][lang], only=lang not in p["v"], tl=lang if lang in p["v"] else next(iter(p["v"])))


def grid(items, lang):
    if not items:
        return f'<p class="group">{UI[lang]["empty"]}</p>'
    cols = ["", "", ""]
    for i, x in enumerate(items):
        tl = f' lang="{x["tl"]}"' if x["tl"] else ""
        top = f'<img src="@@/{esc(x["cover"])}" alt="" loading="lazy">' if x["cover"] else f'<p{tl}>{"<br>".join(map(esc, x["lines"]))}</p>'
        cols[i % 3] += f"""<article class="card{'' if x["cover"] else ' words'}" style="order:{i}">{top}
<h2{tl}><a href="{esc(x['url'])}">{esc(x['title'])}</a></h2>
<div class="small">{esc(x['label'])}, {day(x['date'], lang)}{f'<span class="only">{UI[lang]["only"]}</span>' if x["only"] else ""}</div></article>"""
    return '<div class="cols">' + "".join(f'<div class="col">{c}</div>' for c in cols) + "</div>"


def echo(slug, lang):
    """Lượt đọc, thích và lời nhắn. Chỉ hiện khi site.yaml có dòng api."""
    if not API:
        return ""
    u = UI[lang]
    data = "".join(f' data-{k}="{esc(u[k])}"' for k in ("reads", "read1", "anon", "mine", "copied", "thanks", "fail"))
    return f"""<section class="echo" data-api="{esc(API)}" data-post="{esc(slug)}" data-lang="{lang}" data-owner="{esc(SITE['name'])}"{data}>
<div class="react"><button type="button" class="like" aria-pressed="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5S3.5 15.6 3.5 9.4A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 8.5 2.4c0 6.2-8.5 11.1-8.5 11.1z"/></svg>{u['like']} <span class="n"></span></button><button type="button" class="copy" aria-live="polite">{u['copy']}</button><span class="small views"></span></div>
<h2 lang="en">Leave your thoughts</h2><ul></ul>
<form><label>{u['msg']}<textarea name="text" rows="4" maxlength="1000" required></textarea></label><label>{u['name']}<input name="name" maxlength="60" autocomplete="nickname"></label>
<div class="notify" hidden><label class="tick"><input type="checkbox" name="notify">{u['notify']}</label><div class="mail" hidden><label>{u['email']}<input type="email" name="email" maxlength="120" autocomplete="email" disabled required></label><p class="small">{u['private']}</p></div></div>
<label class="trap" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label><button>{u['send']}</button><p class="say" role="status"></p></form></section><script src="@@/theme/echo.js?v={VER}" defer></script>"""


def post_page(posts, i, lang, names):
    p, u = posts[i], UI[lang]
    v = p["v"].get(lang) or next(iter(p["v"].values()))
    tl = lang if lang in p["v"] else next(iter(p["v"]))
    cat, is_long = CATS[p["cat"]], len(v["toc"]) >= 3
    toc = f'<h2>{u["toc"]}</h2><ul class="toc">' + "".join(f'<li><a href="#{esc(t["id"])}">{t["name"]}</a></li>' for t in v["toc"]) + "</ul>" if is_long else ""
    others = [post_item(q, lang) for q in posts if q is not p][:3]
    more = f'<h2>{u["more"]}</h2><ul>' + "".join(f'<li><a href="{esc(o["url"])}">' + f'{esc(o["title"])}</a></li>' for o in others) + "</ul>" if others else ""
    cats = f'<h2>{u["cats"]}</h2><ul>' + "".join(f'<li><a href="@@/{lang}/category/{k}/index.html">{esc(c[lang])}</a></li>' for k, c in CATS.items()) + "</ul>"
    side = toc or f'<h2>{esc(cat[lang])}</h2><p>{esc(cat["about_" + lang])}</p>{more}{cats}'
    pn = ""
    if i + 1 < len(posts):
        o = post_item(posts[i + 1], lang); pn += f'<a href="{esc(o["url"])}"><span class="small">{u["prev"]}</span><b>{esc(o["title"])}</b></a>'
    if i:
        o = post_item(posts[i - 1], lang); pn += f'<a class="next" href="{esc(o["url"])}"><span class="small">{u["next"]}</span><b>{esc(o["title"])}</b></a>'
    hashes = f'<p class="hashes">{tag_links(p["tags"], lang, names)}</p>' if p["tags"] else ""
    main = f"""<div class="post{' long' if is_long else ''}"><div><article class="paper">{f'<a class="cover" href="@@/{esc(v["cover"])}" aria-label="{u["full"]}"><img src="@@/{esc(v["cover"])}" alt="{esc(v.get("cover_alt", ""))}"></a>' if v["cover"] else ""}
<div class="text">{f'<p class="notice">{u["notice"]}</p>' if tl != lang else ""}<div lang="{tl}">{v['body']}</div></div>{hashes}</article>{echo(p["slug"], lang)}<div class="pn">{pn}</div></div><aside class="side">{side}</aside></div>{MATH if 'class="math' in v["body"] else ""}"""
    page(lang, f"posts/{p['slug']}/", v["title"], heading(v["title"], f"{cat[lang]}, {day(p['date'], lang)}, {v['mins']} {u['read']}"), main, v["excerpt"], f"category/{p['cat']}/",
         photo=next((x for x in [v["cover"], *map(html.unescape, re.findall(r'<img[^>]*?src="@@/(media/[^"]+)"', v["body"]))] if x.endswith(".webp")), ""), kind="article")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    shutil.copytree(ROOT / "theme", OUT / "theme")
    strip_gps()
    if BANNER.exists():
        save_image(BANNER.read_bytes(), OUT / "media" / "banner.webp", 2400)
    posts, notes = load_posts(), load_notes()
    order = load_order(PREVIEW)
    about = order["courses"]
    course_url = {}  # khoá → địa chỉ trang riêng
    for c in sorted({n["course"] for n in notes}):
        base = url_key(c) or "khoa"
        course_url[c] = next(x for x in (base, *(f"{base}-{i}" for i in range(2, 999))) if x not in course_url.values())
    names = {}  # hashtag: địa chỉ → tên hiện ra
    for x in (*posts, *notes):
        for t in x["tags"]:
            names.setdefault(tag_key(t), t)
    names = dict(sorted(names.items()))
    has = lambda x, k: k in map(tag_key, x["tags"])
    newest = {n["id"] for n in sorted(notes, key=lambda n: n["date"], reverse=True)[:5]}  # trang chủ: 5 ghi chú mới nhất, theo thứ tự đã sắp
    for lang in LANGS:
        u = UI[lang]
        recent = "".join(f'<li><a href="@@/{lang}/notes/{esc(n["slug"])}.html">{esc(n["title"])}</a><span class="small">{esc(n["course"])}</span><span class="small">{day(n["date"], lang)}</span></li>' for n in notes if n["id"] in newest)
        recent = f'<section class="home-notes"><h2>{u["latest"]}</h2><ul>{recent}</ul></section>' if notes else ""
        page(lang, "", SITE["name"], f'<p class="tagline">{esc(SITE["tagline"][lang])}</p>', grid([post_item(p, lang) for p in posts], lang) + recent, banner=True)
        for k, c in CATS.items():
            page(lang, f"category/{k}/", c[lang], heading(c[lang], c["about_" + lang]), grid([post_item(p, lang) for p in posts if p["cat"] == k], lang), c["about_" + lang], f"category/{k}/", True)
        for i in range(len(posts)):
            post_page(posts, i, lang, names)
        box = {}  # nhóm → các khoá trong nhóm
        in_group = lambda c: (about.get(c) or {}).get("group", "")
        tag = "h3" if any(in_group(n["course"]) for n in notes) else "h2"
        for course in dict.fromkeys(n["course"] for n in notes):
            say = about.get(course) or {}
            say = say.get(lang) or next((say[l] for l in LANGS if say.get(l)), "")
            mine = [n for n in notes if n["course"] == course]
            inside = (f'<p class="about">{esc(say)}</p>' if say else "") + '<ul>' + "".join(f'<li><a href="@@/{lang}/notes/{esc(n["slug"])}.html">{esc(n["title"])}</a><span class="small">{day(n["date"], lang)}</span></li>' for n in mine) + "</ul></section>"
            at = f"courses/{course_url[course]}/"
            box[in_group(course)] = box.get(in_group(course), "") + f'<section class="group"><{tag}><a href="@@/{lang}/{quote(at)}index.html">{esc(course)}</a></{tag}>' + inside
            short = " ".join(say.split()) or ", ".join(n["title"] for n in mine)
            page(lang, at, course, heading(course, f"{len(mine)} {u['lesson'] if len(mine) == 1 else u['lessons']}"), '<section class="group">' + inside, short if len(short) <= 180 else short[:180].rsplit(" ", 1)[0] + " …", "notes/", True)
        # chưa xếp nhóm nào thì trang như cũ, không có tiêu đề nhóm
        groups = ""
        for g in order["groups"]:
            if g["id"] in box:
                title, inner = g[lang] or g["vi"] or g["en"], [c for c in dict.fromkeys(n["course"] for n in notes) if in_group(c) == g["id"]]
                groups += f'<h2 class="topic"><a href="@@/{lang}/topics/{quote(g["id"])}/index.html">{esc(title)}</a></h2>' + box[g["id"]]
                page(lang, f"topics/{g['id']}/", title, heading(title), box[g["id"]].replace("<h3>", "<h2>").replace("</h3>", "</h2>"), ", ".join(inner), "notes/", True)
        groups += (f'<h2 class="topic">{u["other"]}</h2>' if groups and "" in box else "") + box.get("", "")
        used = [k for k in names if any(has(n, k) for n in notes)]
        cloud = f'<p class="hashes">{tag_links(used, lang, names)}</p>' if used else ""
        for k, name in names.items():
            ps, ns = [post_item(p, lang) for p in posts if has(p, k)], [n for n in notes if has(n, k)]
            rows = "".join(f'<li><a href="@@/{lang}/notes/{esc(n["slug"])}.html">{esc(n["title"])}</a><span class="small">{esc(n["course"])}</span><span class="small">{day(n["date"], lang)}</span></li>' for n in ns)
            body = f'<p class="hashes">{tag_links(names, lang, names, k)}</p>' + (f'<section class="home-notes tagged"><h2>{u["notes"]}</h2><ul>{rows}</ul></section>' if ns else "")
            body += (f'<h2 class="topic">{u["posts"]}</h2>' if ns else "") + grid(ps, lang) if ps else ""
            page(lang, f"tags/{k}/", "#" + name, heading("#" + name, u["tagged"]), body, u["tagged"], "tags/", True)
        page(lang, "notes/", u["notes"], heading(u["notes"], u["notes_about"]), cloud + groups or grid([], lang), u["notes_about"], "notes/", True)
        for n in notes:  # giữ nguyên file của app, chỉ thêm link quay lại
            hashes = "".join(f'<a style="color:#5d6070;text-decoration:none" href="../tags/{quote(k)}/index.html">#{esc(names[k])}</a>' for k in map(tag_key, n["tags"]))
            bar = f'<div style="display:flex;flex-wrap:wrap;gap:4px 16px;padding:14px 28px;border-bottom:1px solid #e6e6e6;font-size:14.5px"><a style="color:#111" href="index.html">{u["back"]}</a>{hashes}</div>'
            f = OUT / lang / "notes" / f"{n['slug']}.html"
            page_, hit = re.subn(r"<body[^>]*>", lambda m: m[0] + bar, n["html"], count=1, flags=re.I)
            tags = share(lang, f"{lang}/notes/{n['slug']}.html", n["title"], n["course"], kind="article")
            page_ = re.sub(r"<head(?:\s[^>]*)?>(?:\s*<meta charset[^>]*>)?", lambda m: m[0] + tags, page_ if hit else page_ + bar, count=1, flags=re.I)
            f.write_text(page_, encoding="utf-8")
        meta, body = read_md(ROOT / "pages" / f"about.{lang}.md")
        page(lang, "about/", meta["title"], heading(meta["title"]), f'<div class="paper"><div class="text">{to_html(body, poem=False)[0]}</div></div>', here="about/", banner=True)
    write("index.html", '<!DOCTYPE html><html lang="vi"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=vi/index.html"><title>' + esc(SITE["name"]) + '</title>' + share("vi", "index.html", SITE["name"], "") + '<a href="vi/index.html">Tiếng Việt</a> <a href="en/index.html">English</a></html>')
    (OUT / ".nojekyll").touch()
    print(f"✓ {len(posts)} bài viết, {len(notes)} ghi chú → {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
