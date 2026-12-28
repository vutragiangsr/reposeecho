// Lượt đọc, thích và lời nhắn. Dữ liệu nằm trong Google Sheet (xem sheet/Code.gs).
(() => {
  const box = document.querySelector(".echo"); if (!box) return;
  const { api, post, lang } = box.dataset, $ = s => box.querySelector(s);
  const store = { get(s, k) { try { return s().getItem(k); } catch { return null; } }, set(s, k, v) { try { v === null ? s().removeItem(k) : s().setItem(k, v); } catch {} } };
  const local = () => localStorage, session = () => sessionStorage;
  const send = async data => { const r = await fetch(api, { method: "POST", body: JSON.stringify({ post, ...data }) }), j = await r.json(); if (!j.ok) throw new Error("refused"); };
  const like = $(".like"), form = $("form"), say = $(".say"), likedKey = "liked:" + post;
  let likes = null, busy = false;
  const paint = () => { const on = !!store.get(local, likedKey); like.setAttribute("aria-pressed", on); $(".n").textContent = likes === null ? "" : likes; };

  like.onclick = async () => {
    if (busy) return; busy = true;
    const on = !store.get(local, likedKey), before = likes;
    store.set(local, likedKey, on ? "1" : null); if (likes !== null) likes = Math.max(0, likes + (on ? 1 : -1)); paint();
    try { await send({ type: on ? "like" : "unlike" }); }
    catch { store.set(local, likedKey, on ? null : "1"); likes = before; paint(); }
    busy = false;
  };

  const copy = $(".copy"), copyText = copy.textContent; let copyTimer;
  copy.onclick = async () => {
    const link = location.origin + location.pathname.replace(/index\.html$/, "");
    try { await navigator.clipboard.writeText(link); } catch { prompt(copyText, link); return; }
    copy.textContent = box.dataset.copied; clearTimeout(copyTimer); copyTimer = setTimeout(() => copy.textContent = copyText, 2000);
  };

  // ô email chỉ mở ra (và chỉ bắt buộc) khi người viết tick
  const tick = form.elements.notify, mail = form.elements.email;
  const ask = () => { $(".mail").hidden = mail.disabled = !tick.checked; };
  tick.onchange = () => { ask(); if (tick.checked) mail.focus(); };
  ask();

  form.onsubmit = async e => {
    e.preventDefault();
    const f = new FormData(form), btn = form.querySelector("button"), text = f.get("text").trim(); if (!text) return;
    btn.disabled = true; say.textContent = "";
    try { await send({ type: "thought", name: f.get("name"), text, website: f.get("website"), email: (f.get("email") || "").trim(), lang }); form.reset(); ask(); say.textContent = box.dataset.thanks; }
    catch { say.textContent = box.dataset.fail; }
    btn.disabled = false;
  };

  const show = list => list.forEach(t => {
    const li = document.createElement("li"), p = document.createElement("p"), by = document.createElement("div");
    p.textContent = t.text; by.className = "small"; const d = new Date(t.date);
    by.textContent = `${t.name || box.dataset.anon}, ${lang === "vi" ? `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}` : d.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" })}`;
    li.append(p, by);
    if (t.reply) {
      const r = document.createElement("div"), who = document.createElement("div"), txt = document.createElement("p");
      r.className = "reply"; who.className = "small"; who.textContent = box.dataset.owner; txt.textContent = t.reply;
      r.append(txt, who); li.append(r);
    }
    $("ul").append(li);
  });

  (async () => {
    paint();
    // chủ trang mở một bài kèm #khong-tinh-toi một lần trên mỗi trình duyệt thì từ đó không bị đếm; #tinh-toi để đếm lại
    if (location.hash === "#khong-tinh-toi") store.set(local, "mine", "1");
    if (location.hash === "#tinh-toi") store.set(local, "mine", null);
    const mine = !!store.get(local, "mine");
    // mỗi lần ghé chỉ tính một lượt đọc cho mỗi bài; xem thử trên máy thì không tính
    const key = "read:" + post, fresh = !mine && location.protocol !== "file:" && !/^(127\.0\.0\.1|localhost)$/.test(location.hostname) && !store.get(session, key);
    try {
      const r = await (await fetch(`${api}?post=${encodeURIComponent(post)}`)).json(); if (!r.ok) return;
      $(".notify").hidden = !r.mail; // Code.gs bản cũ chưa biết gửi thư thì không mời điền email
      likes = r.likes; paint(); show(r.thoughts);
      const v = $(".views"), n = r.views + (fresh ? 1 : 0); v.textContent = `${n} ${n === 1 ? box.dataset.read1 : box.dataset.reads}${mine ? ` (${box.dataset.mine})` : ""}`;
      if (fresh) { store.set(session, key, "1"); await send({ type: "view" }); }
    } catch {}
  })();
})();
