#!/usr/bin/env python3
"""Trang viết bài, chỉ chạy trên máy này.   Mở: bấm đúp write.command"""
import datetime, hashlib, io, json, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time, unicodedata, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from urllib.parse import unquote, urlsplit
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build import arrange, load_order, note_info, tag_key, tag_list
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
POSTS, TRASH, PREVIEW = ROOT / "posts", ROOT / ".trash", ROOT / ".preview"
LANGS = ("vi", "en")
TOKEN = secrets.token_urlsafe(24)
LOCK = threading.RLock()
VERSION = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:8]
ADMIN_KEY = ROOT / ".admin-key"   # khoá quản lý lời nhắn, chỉ nằm trên máy này


class Oops(Exception):
    """Lỗi có thể nói thẳng cho người viết."""


def slugify(text):
    t = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60].strip("-") or "bai-viet"


def unique(parent, name, suffix=""):
    n, out = 2, name + suffix
    while (parent / out).exists():
        out, n = f"{name}-{n}{suffix}", n + 1
    return out


def folder(slug):
    d = POSTS / str(slug)
    if not slug or d.parent != POSTS or str(slug).startswith(".") or not d.is_dir():
        raise Oops("Không tìm thấy bài này.")
    return d


def read(f):
    m = re.match(r"---\s*\n(.*?)\n---[ \t]*\n?(.*)", f.read_text(encoding="utf-8"), re.S)
    try:
        return (yaml.safe_load(m[1]) or {}, m[2].strip("\n")) if m else ({}, f.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise Oops(f"Phần đầu file {f.relative_to(ROOT)} viết sai, cần sửa bằng tay.")


def rev(d):
    return hashlib.sha1(b"|".join((d / f"{l}.md").read_bytes() if (d / f"{l}.md").exists() else b"" for l in LANGS)).hexdigest()


def git(*a, timeout=60, **more):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/true", **more)
    return subprocess.run(["git", *a], cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)


def on_site(d):
    return bool(git("ls-files", "--", f"posts/{d.name}").stdout.strip())


def load(slug):
    d, p = folder(slug), dict(slug=slug, date="", category="", cover="", draft=False, tags=[])
    for l in LANGS:
        f = d / f"{l}.md"
        meta, body = read(f) if f.exists() else ({}, "")
        p[l] = dict(title=str(meta.get("title") or ""), body=body)
        if meta and not p["date"]:
            p.update(date=str(meta.get("date") or ""), category=meta.get("category") or "", cover=meta.get("cover") or "", draft=bool(meta.get("draft")), tags=tag_list(meta.get("tags")))
    return dict(p, rev=rev(d), tracked=on_site(d))


def listing():
    out = []
    for d in POSTS.glob("*"):
        if d.is_dir() and any((d / f"{l}.md").exists() for l in LANGS):
            try:
                p = load(d.name)
                out.append(dict(slug=d.name, title=p["vi"]["title"] or p["en"]["title"], date=p["date"], cover=p["cover"], draft=p["draft"], category=p["category"], tags=p["tags"]))
            except Oops as e:
                out.append(dict(slug=d.name, title=d.name, date="", cover="", draft=False, category="", broken=str(e)))
    return arrange(sorted(out, key=lambda x: (x["date"], x["slug"]), reverse=True), load_order(True)["posts"], "slug")


def to_trash(path):
    TRASH.mkdir(exist_ok=True)
    shutil.move(path, TRASH / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}-{path.parent.name if path.is_file() else ''}{path.name}")


def save(p):
    text = {l: dict(title=str(p[l]["title"]).strip(), body=str(p[l]["body"]).replace("\r\n", "\n").strip("\n")) for l in LANGS}
    first = text["vi"]["title"] or text["en"]["title"]
    if not first:
        raise Oops("Bài cần có tên.")
    for l in LANGS:
        if text[l]["body"].strip() and not text[l]["title"]:
            raise Oops(f"Bản {l.upper()} có nội dung nhưng chưa có tên bài.")
    cats = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))["categories"]
    if p["category"] not in cats:
        raise Oops("Chuyên mục không hợp lệ.")
    try:
        date = datetime.date.fromisoformat(p["date"])
    except ValueError:
        raise Oops("Ngày không hợp lệ.")
    if p.get("slug"):
        d = folder(p["slug"])
        if p.get("rev") != rev(d):
            raise Oops("Bài này vừa được sửa ở nơi khác. Chép lại phần bạn mới gõ, rồi tải lại trang.")
    else:
        d = POSTS / unique(POSTS, slugify(first))
        d.mkdir(parents=True)
    for l in LANGS:
        f = d / f"{l}.md"
        if not text[l]["title"]:
            if f.exists():
                to_trash(f)
            continue
        meta = read(f)[0] if f.exists() else {}
        meta.update(title=text[l]["title"], date=date, category=p["category"])
        for key, val in (("cover", p.get("cover")), ("tags", tag_list(p.get("tags", meta.get("tags")))), ("draft", bool(p.get("draft")))):
            if val:
                meta[key] = val
            else:
                meta.pop(key, None)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(f"---\n{yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=10**6)}---\n{text[l]['body']}\n", encoding="utf-8")
        tmp.replace(f)
    return load(d.name)


def clean_image(data):
    """Nhận JPG, PNG, WebP, HEIC. Thu nhỏ còn 2400px và bỏ thông tin ẩn như vị trí chụp."""
    try:
        im = Image.open(io.BytesIO(data)); im.load()
    except Exception:
        with tempfile.TemporaryDirectory() as t:   # HEIC của iPhone: nhờ công cụ có sẵn của macOS
            a, b = Path(t, "a.heic"), Path(t, "b.jpg")
            a.write_bytes(data)
            try:
                subprocess.run(["sips", "-s", "format", "jpeg", str(a), "--out", str(b)], capture_output=True, timeout=60)
                im = Image.open(b); im.load()
            except (OSError, subprocess.SubprocessError):
                raise Oops("Không đọc được ảnh này. Thử JPG hoặc PNG.")
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    im.thumbnail((2400, 2400))
    clear = ("A" in im.getbands() or "transparency" in im.info) and im.convert("RGBA").getchannel("A").getextrema()[0] < 255
    im = im.convert("RGBA" if clear else "RGB")
    im.info.clear()
    return im, clear, icc


def add_image(slug, name, data):
    d = folder(slug)
    im, clear, icc = clean_image(data)
    out = unique(d, slugify(Path(name).stem), ".png" if clear else ".jpg")
    im.save(d / out, **(dict(format="PNG") if clear else dict(format="JPEG", quality=90)), icc_profile=icc)
    return out


COLORS = ("yellow", "green", "blue", "pink", "purple")
SITE_HEAD = """# Cài đặt của trang. Sửa ở đây, hoặc trong trang viết bài (write.command) → Cài đặt.
# Màu dùng được: yellow, green, blue, pink, purple. "api" là địa chỉ Google Sheet, để trống thì ẩn lượt đọc, thích, lời nhắn.
"""


def site_file():
    return yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))


def settings():
    s = site_file()
    about = {}
    for l in LANGS:
        meta, body = read(ROOT / "pages" / f"about.{l}.md")
        about[l] = dict(title=str(meta.get("title") or ""), body=body)
    count = {}
    for p in listing():
        if not p.get("broken"):
            c = load(p["slug"])["category"]
            count[c] = count.get(c, 0) + 1
    v = s.get("look") or {}
    return dict(name=s["name"], tagline=s["tagline"], notes_color=s.get("notes_color", "blue"), about=about, banner=(ROOT / "banner.jpg").exists(),
                look=dict(heading=v.get("heading", "serif"), radius=v.get("radius", 20), text=v.get("text", 16.5)),
                categories=[dict(key=k, posts=count.get(k, 0), color=c.get("color", "yellow"), **{x: c.get(x, "") for x in ("vi", "en", "about_vi", "about_en")}) for k, c in s["categories"].items()])


def save_settings(d):
    t = lambda x: str(x or "").strip()
    s, now = site_file(), {c["key"]: c for c in settings()["categories"]}
    if not t(d["name"]):
        raise Oops("Trang cần có tên.")
    cats = {}
    for c in d["categories"]:
        vi, en = t(c["vi"]) or t(c["en"]), t(c["en"]) or t(c["vi"])
        if not vi:
            raise Oops("Mỗi chuyên mục cần có tên.")
        key = c.get("key") if c.get("key") in now else ""
        if not key:
            base = key = slugify(en)
            n = 2
            while key in cats or key in now:
                key, n = f"{base}-{n}", n + 1
        cats[key] = dict(s["categories"].get(key) or {}, color=c["color"] if c["color"] in COLORS else "yellow", vi=vi, en=en, about_vi=t(c["about_vi"]), about_en=t(c["about_en"]) or t(c["about_vi"]))
    if not cats:
        raise Oops("Cần ít nhất một chuyên mục.")
    for k, c in now.items():
        if k not in cats and c["posts"]:
            raise Oops(f"Chuyên mục “{c['vi']}” còn {c['posts']} bài. Chuyển các bài đó sang mục khác rồi hãy xoá.")
    try:
        lk = dict(heading="sans" if d["look"]["heading"] == "sans" else "serif", radius=min(40, max(0, int(d["look"]["radius"]))), text=min(22.0, max(14.0, float(d["look"]["text"]))))
    except (ValueError, TypeError):
        raise Oops("Độ bo góc hoặc cỡ chữ không hợp lệ.")
    s.update(name=t(d["name"]), tagline={l: t(d["tagline"][l]) or t(d["tagline"]["vi"]) for l in LANGS}, notes_color=d["notes_color"] if d["notes_color"] in COLORS else "blue", look=lk, categories=cats)
    (ROOT / "site.yaml").write_text(SITE_HEAD + yaml.safe_dump(s, allow_unicode=True, sort_keys=False, width=10**6), encoding="utf-8")
    for l in LANGS:
        f, a = ROOT / "pages" / f"about.{l}.md", d["about"][l]
        meta = dict(read(f)[0], title=t(a["title"]) or {"vi": "Về mình", "en": "About"}[l])
        body = str(a["body"]).replace("\r\n", "\n").strip("\n")
        f.write_text(f"---\n{yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=10**6)}---\n{body}\n", encoding="utf-8")
    return settings()


def set_banner(data):
    im, _, icc = clean_image(data)
    f = ROOT / "banner.jpg"
    if f.exists():
        to_trash(f)
    im.convert("RGB").save(f, "JPEG", quality=90, icc_profile=icc)
    return dict(ok=True)


def publish_settings(d):
    r = save_settings(d)
    build()
    return dict(send(["site.yaml", "pages", "banner.jpg"], "Đổi cài đặt trang"), settings=r)


def build():
    r = subprocess.run([sys.executable, "build.py"], cwd=ROOT, env=dict(os.environ, PREVIEW="1"), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise Oops((r.stderr.strip().splitlines() or ["Không dựng được trang."])[-1])


def publish(p, live):
    """Đưa một bài lên trang (live) hoặc gỡ xuống. Chỉ đụng tới bài này."""
    p = save(dict(p, draft=not live))
    d = folder(p["slug"])
    title = p["vi"]["title"] or p["en"]["title"]
    if not live:
        build()
        return dict(withdraw([f"posts/{d.name}"], f"Gỡ: {title}"), post=load(d.name))
    # bài chưa từng đăng: đặt địa chỉ theo tên cuối cùng. Bài từng gỡ thì giữ địa chỉ cũ, để còn lượt đọc và lời nhắn
    if not on_site(d) and not git("log", "-1", "--format=%s", "--", f"posts/{d.name}").stdout.startswith("Gỡ"):
        want = slugify(p["vi"]["title"] or p["en"]["title"])
        if want != d.name and not ((POSTS / want).exists() and re.fullmatch(re.escape(want) + r"-\d+", d.name)):
            old, d = d.name, d.rename(POSTS / unique(POSTS, want))
            o = load_order(True)
            if old in o["posts"]:
                write_order(".order.yaml", dict(o, posts=[d.name if x == old else x for x in o["posts"]]))
    build()
    # chỉ đưa lên những ảnh có dùng trong bài
    used = {p["cover"]} | {unquote(x) for l in LANGS for x in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", p[l]["body"])}
    paths = [f"posts/{d.name}/{n}" for n in (*(f"{l}.md" for l in LANGS), *sorted(used)) if n and (d / n).is_file() and (d / n).resolve().parent == d.resolve()]
    gone = [x for x in git("ls-files", "--deleted", "-z", "--", f"posts/{d.name}").stdout.split("\0") if x]
    return dict(send(paths + gone + sync_order(), f"Đăng: {title}"), post=load(d.name))


def send(paths, message):
    if git("add", "-f", "--", *paths).returncode:   # -f: posts/ và notes/ nằm trong .gitignore để bản nháp không lọt lên
        raise Oops("Git không nhận được bài này. Bạn mở GitHub Desktop để đăng nhé.")
    if git("diff", "--cached", "--quiet", "--", *paths).returncode:
        r = git("commit", "-m", message, "--", *paths)
        if r.returncode:
            raise Oops("Chưa lưu được vào Git: " + (r.stderr or r.stdout).strip()[-200:])
    return push()


def withdraw(paths, message):
    """Bỏ file khỏi GitHub nhưng giữ nguyên trên máy. Dùng index tạm để không đụng tới thứ khác đang chờ commit."""
    def run(*a, **more):
        r = git(*a, **more)
        if r.returncode:
            raise Oops("Chưa gỡ được khỏi Git: " + (r.stderr or r.stdout).strip()[-200:])
        return r.stdout.strip()
    if run("ls-files", "--", *paths):
        head = run("rev-parse", "HEAD")
        with tempfile.TemporaryDirectory() as t:
            index = dict(GIT_INDEX_FILE=f"{t}/index")
            run("read-tree", head, **index)
            run("rm", "-r", "-f", "-q", "--cached", "--ignore-unmatch", "--", *paths, **index)
            tree = run("write-tree", **index)
        if tree != run("rev-parse", f"{head}^{{tree}}"):
            run("update-ref", "-m", message, "HEAD", run("commit-tree", tree, "-p", head, "-m", message), head)
        run("rm", "-r", "-f", "-q", "--cached", "--", *paths)
    return push()


def push():
    try:
        ok = git("push", "origin", "HEAD:main").returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    if not ok and not os.environ.get("EDITOR_NO_OPEN"):   # máy chưa cho phép push thẳng: mở GitHub Desktop để bấm nốt
        subprocess.run(["open", "-a", "GitHub Desktop", str(ROOT)], capture_output=True)
    return dict(pushed=ok)


def delete(slug):
    d = folder(slug)
    tracked = [x for x in git("ls-files", "-z", "--", f"posts/{d.name}").stdout.split("\0") if x]
    to_trash(d)
    return send(tracked, f"Xoá: {slug}") if tracked else dict(pushed=True)


# ---------- thứ tự bài ----------
def write_order(name, o):
    (ROOT / name).write_text("# Thứ tự bài, nhóm khoá và lời giới thiệu, sửa trong trang viết bài → Sắp xếp bài. Để trống thứ tự thì xếp theo ngày.\n" + yaml.safe_dump(o, allow_unicode=True, sort_keys=False, width=10**6), encoding="utf-8")


def public_order():
    """Thứ tự trên máy, bỏ bản nháp để tên nháp không lọt lên GitHub."""
    o = load_order(True)
    shown = [x for x in notes() if not x["draft"]]
    live = dict(posts={x["slug"] for x in listing() if not x["draft"] and not x.get("broken")}, notes={x["id"] for x in shown})
    names = {x["course"] for x in shown}
    return dict({k: [x for x in o[k] if x in v] for k, v in live.items()}, courses={c: v for c, v in o["courses"].items() if c in names},
                groups=[g for g in o["groups"] if any(v["group"] == g["id"] for c, v in o["courses"].items() if c in names)])


def sync_order():
    if not (ROOT / ".order.yaml").exists():
        return []
    write_order("order.yaml", public_order())
    return ["order.yaml"]


def everything():
    o = load_order(True)
    return dict(posts=listing(), notes=notes(), about=o["courses"], groups=o["groups"], manual={k: bool(o[k]) for k in ("posts", "notes")}, unsent=public_order() != load_order())


def save_order(d):
    """ids rỗng: trở lại xếp theo ngày."""
    if d.get("kind") not in ("posts", "notes") or not isinstance(d.get("ids"), list):
        raise Oops("Thứ tự không hợp lệ.")
    known = [x["slug"] for x in listing()] if d["kind"] == "posts" else [x["id"] for x in notes()]
    write_order(".order.yaml", dict(load_order(True), **{d["kind"]: [x for x in dict.fromkeys(map(str, d["ids"])) if x in known]}))
    return everything()


def save_about(d):
    o, c = load_order(True), str(d["course"])
    if c not in {n["course"] for n in notes()}:
        raise Oops("Không tìm thấy môn này.")
    text = {l: re.sub(r"\n{3,}", "\n\n", str(d.get(l) or "").replace("\r\n", "\n").strip()) for l in LANGS}
    put_course(o, c, **text)
    return everything()


def put_course(o, c, **new):
    v = dict(vi="", en="", group="") | o["courses"].pop(c, {}) | new
    if any(v.values()):
        o["courses"][c] = v
    write_order(".order.yaml", o)


def set_group(d):
    """Xếp một khoá vào nhóm. Có "new" thì tạo nhóm mới tên đó rồi xếp vào."""
    o, c, g, new = load_order(True), str(d["course"]), str(d.get("group") or ""), " ".join(str(d.get("new") or "").split())
    if c not in {n["course"] for n in notes()}:
        raise Oops("Không tìm thấy môn này.")
    if new:
        same = next((x["id"] for x in o["groups"] if new.lower() in (x["vi"].lower(), x["en"].lower())), "")
        g = same or new_group(o, new)
    if g and g not in {x["id"] for x in o["groups"]}:
        raise Oops("Không tìm thấy nhóm này.")
    put_course(o, c, group=g)
    return everything()


def new_group(o, vi, en=""):
    ids, base = {x["id"] for x in o["groups"]}, slugify(vi or en)
    g = next(x for x in (base, *(f"{base}-{n}" for n in range(2, len(ids) + 3))) if x not in ids)
    o["groups"].append(dict(id=g, vi=vi, en=en))
    return g


def save_groups(d):
    """Tên và thứ tự các nhóm. Nhóm không còn trong danh sách là bị xoá, khoá bên trong trở về chưa có nhóm."""
    o, old = load_order(True), load_order(True)["groups"]
    o["groups"] = []
    for g in d["groups"]:
        vi, en = (" ".join(str(g.get(l) or "").split()) for l in LANGS)
        if not vi and not en:
            raise Oops("Nhóm cần có tên.")
        if any(x["id"] == g.get("id") for x in old) and not any(x["id"] == g["id"] for x in o["groups"]):
            o["groups"].append(dict(id=g["id"], vi=vi, en=en))
        elif not g.get("id"):
            o["groups"].append(dict(id="", vi=vi, en=en))
    for x in [x for x in o["groups"] if not x["id"]]:
        o["groups"].remove(x)
        new_group(o, x["vi"], x["en"])
    keep = {x["id"] for x in o["groups"]}
    o["courses"] = {c: dict(v, group=v["group"] if v["group"] in keep else "") for c, v in o["courses"].items()}
    o["courses"] = {c: v for c, v in o["courses"].items() if any(v.values())}
    write_order(".order.yaml", o)
    return everything()


def publish_order():
    build()
    if not (ROOT / ".order.yaml").exists():
        write_order(".order.yaml", load_order())
    return dict(send(sync_order(), "Sắp xếp bài"), **everything())


# ---------- ghi chú HTML ----------
NOTES = ROOT / "notes"


def note(f):
    n = note_info(f, f.read_text(encoding="utf-8"))
    slug = re.sub(r"[^\w]+", "-", f.relative_to(NOTES).with_suffix("").as_posix().lower()).strip("-")
    return dict(id=f.relative_to(NOTES).with_suffix("").as_posix(), slug=slug, title=n["title"], course=n["course"], date=str(n["date"]), draft=n["draft"], tags=n["tags"])


def notes():
    return arrange(sorted((note(f) for f in NOTES.glob("**/*.html")), key=lambda n: (n["date"], n["id"]), reverse=True), load_order(True)["notes"], "id")


def note_file(id):
    for f in NOTES.glob("**/*.html"):
        if f.relative_to(NOTES).with_suffix("").as_posix() == id:
            return f
    raise Oops("Không tìm thấy ghi chú này.")


def html_text(data):
    try:
        t = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Oops("File này không phải HTML dạng UTF-8.")
    if not re.search(r"<(!doctype html|html|body|h1|div|p)\b", t[:200_000], re.I):
        raise Oops("File này không giống HTML. Trong Study Notes, chọn Export → Web page (.html).")
    return t


def save_note(d):
    f = note_file(d["id"])
    title, course = str(d["title"]).strip(), str(d["course"]).strip()
    if not title or not course:
        raise Oops("Ghi chú cần có tên và tên môn.")
    try:
        date = datetime.date.fromisoformat(d["date"])
    except ValueError:
        raise Oops("Ngày không hợp lệ.")
    now = note(f)
    was, tags = now["course"], tag_list(d.get("tags", now["tags"]))
    meta = dict(title=title, course=course, date=date, **({"tags": tags} if tags else {}), **({"draft": True} if d.get("draft") else {}))
    f.with_suffix(".yaml").write_text(yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=10**6), encoding="utf-8")
    o = load_order(True)   # đổi tên cả môn thì lời giới thiệu đi theo
    if was != course and was in o["courses"] and course not in o["courses"] and not any(n["course"] == was for n in notes()):
        o["courses"][course] = o["courses"].pop(was)
        write_order(".order.yaml", o)
    return note(f)


def add_note(name, data):
    t = html_text(data)
    NOTES.mkdir(exist_ok=True)
    tmp = NOTES / unique(NOTES, slugify(Path(name).stem), ".html")
    tmp.write_text(t, encoding="utf-8")
    n = note(tmp)
    if n["title"] == tmp.stem:
        n["title"] = Path(name).stem
    f = tmp.rename(NOTES / unique(NOTES, slugify(n["title"]), ".html")) if slugify(n["title"]) != tmp.stem else tmp
    return save_note(dict(n, id=f.stem, draft=True))


def replace_note(id, data):
    f, t = note_file(id), html_text(data)
    keep = note(f)
    to_trash(f)
    f.write_text(t, encoding="utf-8")
    return save_note(keep)


def publish_note(d, live):
    n = save_note(dict(d, draft=not live))
    f = note_file(n["id"])
    build()
    paths = [str(x.relative_to(ROOT)) for x in (f, f.with_suffix(".yaml"))]
    return dict(send(paths + sync_order(), f"Đăng ghi chú: {n['title']}") if live else withdraw(paths, f"Gỡ ghi chú: {n['title']}"), note=n)


def delete_note(id):
    f = note_file(id)
    files = [x for x in (f, f.with_suffix(".yaml")) if x.exists()]
    tracked = [x for x in git("ls-files", "-z", "--", *(str(x.relative_to(ROOT)) for x in files)).stdout.split("\0") if x]
    for x in files:
        to_trash(x)
    return send(tracked, f"Xoá ghi chú: {id}") if tracked else dict(pushed=True)


# ---------- lời nhắn (nằm trong Google Sheet) ----------
def comments(d):
    api = os.environ.get("EDITOR_API") or str(site_file().get("api") or "")
    if not api:
        raise Oops("Chưa nối Google Sheet. Xem phần Lượt đọc, thích, lời nhắn trong README.")
    key = str(d.get("newkey") or "").strip() or (ADMIN_KEY.read_text().strip() if ADMIN_KEY.exists() else "")
    if not key:
        return dict(setup=True)
    body = dict(type="admin", key=key, action=d.get("action", "list"), id=d.get("id"), post=d.get("post"), value=d.get("value"))
    try:
        with urllib.request.urlopen(urllib.request.Request(api, json.dumps(body).encode(), {"Content-Type": "text/plain"}), timeout=30) as res:
            r = json.load(res)
    except (OSError, ValueError):
        raise Oops("Không liên lạc được với Google Sheet. Bạn kiểm tra mạng rồi thử lại.")
    if not r.get("ok"):
        why = r.get("error")
        if why == "gone":
            raise Oops("Lời nhắn này không còn trong bảng. Bấm Tải lại.")
        if why == "busy":
            raise Oops("Bảng đang bận. Bạn thử lại sau vài giây.")
        return dict(setup=True, wrong=True)
    if d.get("newkey"):
        ADMIN_KEY.touch(mode=0o600)
        ADMIN_KEY.write_text(key)
    return dict(rows=r["rows"])


def site_url():
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", git("remote", "get-url", "origin").stdout.strip())
    if not m:
        return ""
    user, repo = m[1].lower(), m[2]
    return f"https://{user}.github.io/" + ("" if repo.lower() == f"{user}.github.io" else f"{repo}/")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, data, kind="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, default=str).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def ours(self):   # chặn trang web khác gọi vào
        return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if not self.ours():
            return self.reply(403, {})
        if path == "/ping":
            return self.reply(200, dict(app="reposeecho-editor", root=str(ROOT), version=VERSION))
        if path == "/":
            site = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8"))
            boot = json.dumps(dict(token=TOKEN, url=site_url(), name=site["name"], cats={k: c["vi"] for k, c in site["categories"].items()}), ensure_ascii=False).replace("<", "\\u003c")
            return self.reply(200, (ROOT / "editor" / "index.html").read_text(encoding="utf-8").replace("/*BOOT*/", boot).encode(), "text/html; charset=utf-8")
        for prefix, base in (("/theme/", ROOT / "theme"), ("/lib/", ROOT / "editor" / "lib"), ("/preview/", PREVIEW), ("/posts/", POSTS)):
            if path.startswith(prefix):
                f = (base / path[len(prefix):]).resolve()
                if f.is_file() and f.is_relative_to(base.resolve()):
                    return self.reply(200, f.read_bytes(), "font/woff2" if f.suffix == ".woff2" else guess_type(f.name)[0] or "application/octet-stream")
        if path == "/rich.js":
            return self.reply(200, (ROOT / "editor" / "rich.js").read_bytes(), "text/javascript; charset=utf-8")
        if path == "/banner.jpg" and (ROOT / "banner.jpg").exists():
            return self.reply(200, (ROOT / "banner.jpg").read_bytes(), "image/jpeg")
        self.reply(404, {})

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if not self.ours() or not secrets.compare_digest(self.headers.get("X-Token") or "", TOKEN):
            self.close_connection = True
            return self.reply(403, dict(error="Trang này đã cũ. Bạn tải lại trang nhé."))
        if size > 80_000_000:
            self.close_connection = True
            return self.reply(413, dict(error="Ảnh lớn quá (tối đa 80 MB)."))
        raw, path = self.rfile.read(size), urlsplit(self.path).path
        try:
            if path == "/api/comments":   # chờ mạng, nên không giữ khoá
                return self.reply(200, comments(json.loads(raw or b"{}")))
            with LOCK:
                if path == "/api/image":
                    return self.reply(200, dict(name=add_image(unquote(self.headers.get("X-Slug", "")), unquote(self.headers.get("X-Name", "anh")), raw)))
                if path == "/api/banner":
                    return self.reply(200, set_banner(raw))
                if path == "/api/note-add":
                    return self.reply(200, add_note(unquote(self.headers.get("X-Name", "ghi-chu.html")), raw))
                if path == "/api/note-replace":
                    return self.reply(200, replace_note(unquote(self.headers.get("X-Slug", "")), raw))
                d = json.loads(raw or b"{}")
                if path == "/api/list": r = everything()
                elif path == "/api/order-save": r = save_order(d)
                elif path == "/api/about-save": r = save_about(d)
                elif path == "/api/group-set": r = set_group(d)
                elif path == "/api/groups-save": r = save_groups(d)
                elif path == "/api/order-preview":
                    build(); r = {}
                elif path == "/api/order-publish": r = publish_order()
                elif path == "/api/note-save": r = save_note(d)
                elif path == "/api/note-preview":
                    r = save_note(d); build()
                elif path == "/api/note-publish": r = publish_note(d, True)
                elif path == "/api/note-unpublish": r = publish_note(d, False)
                elif path == "/api/note-delete": r = delete_note(d["id"])
                elif path == "/api/load": r = load(d["slug"])
                elif path == "/api/save": r = save(d)
                elif path == "/api/preview":
                    r = save(d); build()
                elif path == "/api/publish": r = publish(d, True)
                elif path == "/api/unpublish": r = publish(d, False)
                elif path == "/api/settings": r = settings()
                elif path == "/api/settings-save": r = save_settings(d)
                elif path == "/api/settings-preview":
                    r = save_settings(d); build()
                elif path == "/api/settings-publish": r = publish_settings(d)
                elif path == "/api/delete": r = delete(d["slug"])
                else: return self.reply(404, {})
            self.reply(200, r)
        except Oops as e:
            self.reply(400, dict(error=str(e)))
        except Exception as e:
            print("Lỗi:", repr(e), file=sys.stderr)
            self.reply(500, dict(error="Có lỗi ngoài ý muốn. Chữ bạn vừa gõ vẫn còn trên màn hình, hãy chép lại cho chắc."))


def main():
    port = int(os.environ.get("EDITOR_PORT", 8765))
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        try:
            other = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/ping", timeout=2))
            if other.get("root") == str(ROOT) and other.get("version") == VERSION:
                return webbrowser.open(f"http://127.0.0.1:{port}/")
        except (OSError, ValueError, AttributeError):
            pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(f"\n  Trang viết bài: {url}\n  Viết xong thì đóng cửa sổ này.\n", flush=True)
    if not os.environ.get("EDITOR_NO_OPEN"):
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
