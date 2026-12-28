// Ô soạn bài kiểu app Study Notes: thấy sao ra vậy, lưu thành Markdown (build.py đọc lại đúng các định dạng này).
const HUES = { yellow: "Vàng", green: "Xanh lá", blue: "Xanh dương", pink: "Hồng", purple: "Tím" };
const INKS = { red: "Đỏ", orange: "Cam", green: "Xanh lá", blue: "Xanh dương", purple: "Tím" };
const ESC = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const Rich = (() => {
  // ---------- Markdown -> HTML ----------
  if (window.marked) marked.use({ gfm: true, breaks: true, tokenizer: { url() { return undefined; } } });   // link trần do serialize lo, giống build.py
  const P0 = "\ue000", P1 = "\ue001";
  const atomHTML = (t, block) => { let k; try { k = katex.renderToString(t, { displayMode: !!block, throwOnError: false }); } catch { k = ESC(t); } return `<span class="math${block ? " block" : ""}" contenteditable="false" data-tex="${ESC(t)}">${k}</span>`; };
  const LISTY = /^(UL|OL)$/, BLOCK = /^(P|DIV|UL|OL|LI|H[1-6]|BLOCKQUOTE|PRE|HR|TABLE)$/;
  const isBlock = n => n.nodeType === 1 && (BLOCK.test(n.tagName) || n.classList.contains("raw") || (n.classList.contains("math") && n.classList.contains("block")));
  const rename = (n, tag) => { const x = document.createElement(tag); for (const a of n.attributes) x.setAttribute(a.name, a.value); x.append(...n.childNodes); n.replaceWith(x); return x; };
  const unwrap = n => n.replaceWith(...n.childNodes);

  function tidy(box) {   // đưa HTML của marked về đúng dạng ô soạn dùng
    for (const [a, b] of [["b", "strong"], ["i", "em"], ["s", "del"], ["strike", "del"], ["u", "ins"]]) box.querySelectorAll(a).forEach(n => rename(n, b));
    box.querySelectorAll("li > input[type=checkbox], li > p > input[type=checkbox]").forEach(c => { const li = c.closest("li"); li.dataset.check = c.checked ? "1" : "0"; const f = c.nextSibling; c.remove(); if (f?.nodeType === 3) f.data = f.data.replace(/^ +/, ""); });
    box.querySelectorAll("li > p").forEach(p => { if (p.previousSibling && (p.previousSibling.nodeType !== 3 || p.previousSibling.data.trim())) p.before(document.createElement("br")); unwrap(p); });
    box.querySelectorAll("img").forEach(i => { let s = i.getAttribute("src") || ""; try { s = decodeURI(s); } catch {} i.dataset.src = s; });
    const tw = document.createTreeWalker(box, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_COMMENT), junk = [];
    while (tw.nextNode()) {
      const t = tw.currentNode, up = t.parentNode; if (t.nodeType === 8) { junk.push(t); continue; }
      if (up.closest?.("pre")) continue;
      t.data = t.data.replace(/\n/g, up.tagName === "LI" && !t.nextSibling ? "" : " ");
      if (t.data === "" || (/^[ ]*$/.test(t.data) && (up === box || /^(UL|OL|BLOCKQUOTE)$/.test(up.tagName) || (up.tagName === "LI" && (!t.previousSibling || !t.nextSibling || isBlock(t.nextSibling) || isBlock(t.previousSibling)))))) junk.push(t);
    }
    junk.forEach(t => t.remove()); box.normalize();
    // dấu cách ngay trước danh sách con
    box.querySelectorAll("li > ul, li > ol").forEach(l => { const t = l.previousSibling; if (t?.nodeType === 3) t.data = t.data.replace(/ +$/, ""); });
    return box;
  }
  const KEEP = { paragraph: 1, heading: 1, list: 1, blockquote: 1, code: 1, text: 1 };
  function parse(src, guard) {
    const math = [], put = (t, b) => { math.push([t, b]); return P0 + (math.length - 1) + P1; };
    const s = (src || "").replace(/\\[^]|(`+)(?!`)[^]*?[^`]\1(?!`)|\$\$([^]+?)\$\$|\$([^$\n]+?)\$/g, (all, _, b, i) => b !== undefined ? put(b.trim(), 1) : i !== undefined ? put(i, 0) : all);
    const back = (h, f) => h.replace(/\ue000(\d+)\ue001/g, (_, i) => f(...math[+i]));
    const out = document.createElement("div");
    for (const tok of marked.lexer(s)) {
      if (tok.type === "space" || (tok.type === "html" && /^\s*<!--\s*-->\s*$/.test(tok.raw))) continue;
      const box = document.createElement("template"), html = back(marked.parser([tok]), atomHTML); box.innerHTML = `<div>${html}</div>`;
      const div = box.content.firstChild, raw = back(tok.raw, (t, b) => b ? `$$${t}$$` : `$${t}$`).replace(/\n+$/, "");
      div.querySelectorAll("script,iframe,style,object,embed").forEach(x => x.remove()); div.querySelectorAll("*").forEach(x => [...x.attributes].forEach(a => /^on/i.test(a.name) && x.removeAttribute(a.name)));
      tidy(div);
      let good = KEEP[tok.type] && !(tok.type === "heading" && ![2, 3].includes(tok.depth)) && !/\[\^|\{:|^\*\[/m.test(tok.raw.replace(/\\./g, "x"));
      if (good && guard) { const flat = x => x.innerHTML.replace(/(?:&nbsp;|\s)+/g, " ").replace(/ ?(<[^>]*>) ?/g, "$1"); good = flat(parse(serialize(div), false)) === flat(div); }
      if (good || !guard) { out.append(...div.childNodes); continue; }
      // bảng, chú thích, HTML viết tay...: ô soạn không sửa được, nên giữ nguyên từng chữ
      const keep = document.createElement("div"); keep.className = "raw"; keep.contentEditable = "false"; keep.dataset.md = raw; keep.title = "Phần viết tay, được giữ nguyên"; keep.append(...div.childNodes);
      if (!keep.textContent.trim() && !keep.querySelector("img,hr")) keep.textContent = raw; out.append(keep);
    }
    return out;
  }

  // ---------- HTML -> Markdown ----------
  const URLS = /https?:\/\/[^\s<>"'`\\()[\]{}|*$]*[^\s<>"'`\\()[\]{}|*$.,;:!?]/g;
  const plainText = s => s.replace(/[\u200b\ue000\ue001]/g, "").replace(/&(?=#?\w+;)/g, "&amp;").replace(/([\\*_`~$\[\]{}|])/g, "\\$1").replace(/</g, "&lt;");
  const escText = (s, inLink) => { s = s.replace(/\n/g, " "); if (inLink) return plainText(s); let o = "", at = 0; for (const m of s.matchAll(URLS)) { o += plainText(s.slice(at, m.index)) + `<${m[0].replace(/\$/g, "%24")}>`; at = m.index + m[0].length; } return o + plainText(s.slice(at)); };
  // dấu cách thường thì gộp lại; dấu cách cố ý gõ nhiều cái liền nhau thì giữ
  const spaces = s => s.replace(/[ \u00a0]{2,}/g, m => "&nbsp;".repeat(m.length - 1) + " ").replace(/\u00a0/g, " ");
  function wrap(open, inner, close) {
    const m = inner.match(/^((?:\s|&nbsp;)*)([^]*?)((?:\s|&nbsp;)*)$/); return m[2] ? m[1] + open + m[2] + close + m[3] : inner;
  }
  // ** và * chỉ dùng khi chắc chắn mọi nơi đều hiểu; chỗ khó (dính dấu câu, lồng nhau) thì dùng thẻ
  const strong = (mark, tag, inner, before) => { const t = inner.replace(/^(\s|&nbsp;)+|(\s|&nbsp;)+$/g, ""); return /^[\p{L}\p{N}]/u.test(t) && /[\p{L}\p{N}]$/u.test(t) && !/[*\\<`]/.test(t) && !/[*\\]$/.test(before) ? wrap(mark, inner, mark) : wrap(`<${tag}>`, inner, `</${tag}>`); };
  function inline(nodes, link) {
    let o = "";
    for (const n of nodes) { const x = one(n, o, link); if (x[0] === "[" && /!$/.test(o)) o = o.slice(0, -1) + "\\!"; o += (/[$\\]$/.test(o) && x[0] === "$" || /`$/.test(o) && x[0] === "`" ? "<!-- -->" : "") + x; }
    return o;
  }
  const hrefMd = u => u.replace(/[ $()<>\\*_`\[\]]/g, c => "%" + c.charCodeAt(0).toString(16).toUpperCase().padStart(2, "0"));
  function one(n, before, link) {
    if (n.nodeType === 3) return spaces(escText(n.data, link)); if (n.nodeType !== 1) return "";
    const t = n.tagName, inner = () => inline(n.childNodes, link), c = n.dataset.c;
    if (n.classList.contains("math")) { const x = n.dataset.tex.replace(/\$/g, "").replace(/\s*\n\s*/g, " ").replace(/</g, "\\lt ").replace(/>/g, "\\gt ").trim(); return !x ? "" : n.classList.contains("block") ? `$$${x}$$` : `$${x}$`; }
    if (t === "BR") return "\n"; if (t === "INPUT") return "";
    if (t === "IMG") { const s = n.dataset.src || ""; return s ? `![${plainText(n.alt || "")}](${/[\s()]/.test(s) ? `<${s}>` : s})` : ""; }
    if (t === "B" || t === "STRONG") return strong("**", "strong", inner(), before);
    if (t === "I" || t === "EM") return strong("*", "em", inner(), before);
    if (t === "S" || t === "STRIKE" || t === "DEL") return wrap("<del>", inner(), "</del>");
    if (t === "U" || t === "INS") return wrap("<ins>", inner(), "</ins>");
    if (t === "CODE") { const x = n.textContent.replace(/[`\u200b]/g, m => m === "`" ? "'" : "").replace(/\s+/g, " ").trim(); return x ? "`" + x + "`" : ""; }
    if (t === "A") { const u = n.getAttribute("href") || ""; if (!/^(https?:|mailto:|#|[\w./-]+$)/i.test(u)) return inner(); let d = u; try { d = decodeURI(u); } catch {} return (u === n.textContent || d === n.textContent) && /^https?:[^\s<>\\$]+$/.test(n.textContent) ? `<${n.textContent}>` : wrap("[", inline(n.childNodes, true), `](${hrefMd(u)})`); }
    if (t === "MARK") return wrap(`<mark data-c="${c in HUES ? c : "yellow"}">`, inner(), "</mark>");
    if (t === "SPAN" && c in INKS) return wrap(`<span data-c="${c}">`, inner(), "</span>");
    if (/^(SUB|SUP|KBD|SMALL)$/.test(t)) return wrap(`<${t.toLowerCase()}>`, inner(), `</${t.toLowerCase()}>`);
    if (t === "P" || t === "DIV") return inner() + "\n";
    let s = inner(); const st = n.style;
    if (parseInt(st.fontWeight) >= 600 || st.fontWeight === "bold") s = wrap("<strong>", s, "</strong>");
    if (st.fontStyle === "italic") s = wrap("<em>", s, "</em>");
    if (/line-through/.test(st.textDecoration)) s = wrap("<del>", s, "</del>");
    return s;
  }
  // chữ gõ thường nhưng trông giống ký hiệu Markdown ở đầu dòng thì chặn lại, để không tự biến thành danh sách, mục...
  const line = l => l.replace(/ +$/, "").replace(/^ +/, m => "&nbsp;".repeat(m.length)).replace(/^(?:#|>|[-+](?=\s|$)|[-=]{2,}|:(?=\s))/, m => "\\" + m).replace(/^(\d+)([.)])(?=\s|$)/, "$1\\$2");
  const lines = s => s.replace(/\s*\n\s*$/, "").split("\n").map(line);
  function listMd(list, depth) {
    const out = [], ind = "    ".repeat(depth), ord = list.tagName === "OL"; let i = list.start || 1;
    for (const c of list.children) {
      if (LISTY.test(c.tagName)) { const s = listMd(c, out.length ? depth + 1 : depth); if (s) out.push(s); continue; }
      if (c.tagName !== "LI") continue;
      const inl = [], subs = []; for (const x of c.childNodes) (x.nodeType === 1 && LISTY.test(x.tagName) ? subs : inl).push(x);
      const text = lines(inline(inl)).filter(x => x).join("\n" + ind + "    "), k = c.dataset.check;
      if (!text && !subs.length) continue;
      out.push(ind + (ord ? `${i++}. ` : "- ") + (k != null ? (k === "1" ? "[x] " : "[ ] ") : "") + (text || "&nbsp;"));
      for (const s of subs) { const x = listMd(s, depth + 1); if (x) out.push(x); }
    }
    return out.join("\n");
  }
  function serialize(root) {
    const out = []; let inl = [], last = "";
    const push = (kind, b) => { if (!b.trim()) return; const k = kind !== "raw" ? kind : /^\s*[-*+] /.test(b) ? "UL" : /^\s*\d+[.)] /.test(b) ? "OL" : /^\s*>/.test(b) ? "quote" : "raw"; if (last === k && /UL|OL|quote/.test(k)) out.push("<!-- -->"); out.push(b); last = k; };
    const para = nodes => push("p", lines(inline(nodes)).join("\n").replace(/^\n+/, "").replace(/\n{2,}/g, "\n\n"));
    const flush = () => { if (inl.length) para(inl); inl = []; };
    for (const c of root.childNodes) {
      if (!isBlock(c)) { inl.push(c); continue; }
      flush(); const t = c.tagName;
      if (c.classList.contains("raw")) push("raw", c.dataset.md);
      else if (c.classList.contains("math")) push("p", inline([c]));
      else if (LISTY.test(t)) push(t, listMd(c, 0));
      else if (t === "HR") push("raw", "---");
      else if (/^H\d$/.test(t)) { const x = inline(c.childNodes).replace(/\n/g, " ").trim(); if (x) push("h", (t < "H3" ? "## " : "### ") + x.replace(/(#+)$/, "\\$1")); }
      else if (t === "PRE") push("raw", "```" + ((c.querySelector("code")?.className.match(/language-(\S+)/) || [])[1] || "") + "\n" + c.textContent.replace(/\n$/, "") + "\n```");
      else if (t === "BLOCKQUOTE") push("quote", serialize(c).split("\n").map(l => ("> " + l).trimEnd()).join("\n"));
      else if ([...c.children].some(isBlock)) { const s = serialize(c); if (s) { out.push(s); last = ""; } }
      else para(c.childNodes);
    }
    flush(); return out.join("\n\n");
  }
  const toHTML = src => parse(src, true).innerHTML || "<p><br></p>";

  // ---------- định dạng ----------
  let el, imgUrl = s => s, onChange = () => {}, last = null;
  const $id = s => document.getElementById(s), at = n => n && (n.nodeType === 1 ? n : n.parentElement);
  const sel = () => { const s = getSelection(); return s.rangeCount && el.contains(s.anchorNode) && el.contains(s.focusNode) ? s.getRangeAt(0) : null; };
  const setSel = r => { const s = getSelection(); s.removeAllRanges(); s.addRange(r); };
  const changed = () => el.dispatchEvent(new Event("input"));
  const collapse = (n, o) => { const r = document.createRange(); r.setStart(n, o); r.collapse(true); setSel(r); };
  function focus() { el.focus(); if (!sel()) { if (last && el.contains(last.startContainer)) setSel(last); else { const r = document.createRange(); r.selectNodeContents(el.lastElementChild || el); r.collapse(false); setSel(r); } }
    const r = sel(); if (r?.collapsed && r.startContainer === el) {   // con trỏ nằm giữa hai khối: đưa vào trong khối
      let b = el.childNodes[r.startOffset - 1] || el.firstChild; const end = r.startOffset > 0; while (b && /^(UL|OL|BLOCKQUOTE|LI)$/.test(b.tagName) && isBlock(b.lastElementChild || {})) b = end ? b.lastElementChild : b.firstElementChild;
      if (b?.nodeType === 1 && !b.isContentEditable === false && b.tagName !== "HR") { const x = document.createRange(); x.selectNodeContents(b); x.collapse(!end); setSel(x); }
    } return sel(); }
  const within = (n, q) => { const x = at(n)?.closest(q); return x && el.contains(x) && x !== el ? x : null; };
  function color(kind, name) {
    const r = focus(), q = kind === "hl" ? "mark" : "span[data-c]", names = Object.keys(kind === "hl" ? HUES : INKS); if (!r) return;
    const a = within(r.startContainer, q), whole = a && a.contains(r.endContainer) && (r.collapsed || r.toString() === a.textContent) ? a : null;
    if (name === "none") { el.querySelectorAll(q).forEach(x => r.intersectsNode(x) && unwrap(x)); return changed(); }
    if (whole || (a && a.contains(r.endContainer) && a.dataset.c === name)) { const w = whole || a; w.dataset.c === name ? unwrap(w) : w.dataset.c = name; return changed(); }
    if (r.collapsed) return;
    // nhờ trình duyệt tô bằng một màu đánh dấu, rồi đổi chỗ vừa tô thành thẻ của mình
    const id = kind === "hl" ? 2 : 3;
    document.execCommand("styleWithCSS", false, true); document.execCommand(kind === "hl" ? "hiliteColor" : "foreColor", false, `rgb(1, ${id}, ${names.indexOf(name)})`); document.execCommand("styleWithCSS", false, false);
    const fresh = [];
    el.querySelectorAll("[style], font[color]").forEach(x => {
      const hit = v => (v || "").replace(/\s/g, "").match(/^rgb\(1,(2|3),(\d+)\)$/);
      const css = kind === "hl" ? "backgroundColor" : "color";
      if (hit(x.style[css]) || (x.tagName === "FONT" && hit(x.getAttribute("color")))) {
        const w = document.createElement(kind === "hl" ? "mark" : "span"); w.dataset.c = name; w.append(...x.childNodes); x.append(w); fresh.push(w); x.style[css] = ""; x.removeAttribute("color");
      }
      if (!x.getAttribute("style")) x.removeAttribute("style");
      if (/^(SPAN|FONT)$/.test(x.tagName) && !x.attributes.length) unwrap(x);
    });
    for (const w of fresh) {   // màu mới nằm trong màu cũ cùng loại: tách màu cũ ra hai bên
      w.querySelectorAll(q).forEach(unwrap);
      for (let old; (old = w.parentElement?.closest(q)) && el.contains(old);) {
        const tail = document.createRange(); tail.setStartAfter(w); tail.setEndAfter(old.lastChild); const rest = tail.extractContents(); old.after(w);
        if (rest.textContent) { const z = old.cloneNode(false); z.append(rest); w.after(z); } if (!old.textContent) old.remove();
      }
    }
    if (fresh.length) { const z = document.createRange(); z.setStart(fresh[0], 0); z.setEnd(fresh.at(-1), fresh.at(-1).childNodes.length); setSel(z); }
    changed();
  }
  function clear() { const r = focus(); if (!r) return; document.execCommand("removeFormat"); el.querySelectorAll("mark, span[data-c], code, ins, del, strong, em").forEach(x => !x.closest(".raw,pre,.math") && r.intersectsNode(x) && r.toString() && unwrap(x)); changed(); }
  const liAt = () => within(getSelection().anchorNode, "li");
  function check() {
    focus(); let li = liAt(); if (!li) { document.execCommand("insertUnorderedList"); li = liAt(); } if (!li) return;
    const on = li.dataset.check == null; for (const x of li.parentElement.children) if (x.tagName === "LI") { if (on) x.dataset.check ||= "0"; else delete x.dataset.check; } changed();
  }
  function code() {
    const r = focus(); if (!r) return; const c = within(r.startContainer, "code"); if (c && !c.closest("pre")) { unwrap(c); return changed(); }
    const blk = n => at(n).closest("p,li,h2,h3,blockquote,div"); if (r.collapsed || blk(r.startContainer) !== blk(r.endContainer)) return;
    const n = document.createElement("code"); n.textContent = r.toString(); r.deleteContents(); r.insertNode(n); const z = document.createTextNode("\u200b"); n.after(z); collapse(z, 1); changed();
  }
  function block(tag) { focus(); const on = within(getSelection().anchorNode, tag); if (tag === "blockquote" && on) document.execCommand("outdent"); else document.execCommand("formatBlock", false, on ? "p" : tag); fix(); changed(); }
  function fix() { el.querySelectorAll("blockquote").forEach(b => { if (![...b.children].some(isBlock) && !b.closest(".raw")) { const p = document.createElement("p"), a = sel(), o = a && [a.startContainer, a.startOffset]; p.append(...b.childNodes); b.append(p); if (o && o[0] !== b && el.contains(o[0])) collapse(o[0], Math.min(o[1], (o[0].data ?? o[0].childNodes).length)); else if (o?.[0] === b) collapse(p, 0); } }); }
  function link() {
    const r = focus(); if (!r) return; const a = within(r.startContainer, "a"), keep = r.cloneRange(), u = prompt(a ? "Sửa link (để trống là bỏ link):" : "Dán link vào đây:", a?.getAttribute("href") || "https://"); if (u === null) return;
    let x = u.trim(); if (a && !x) { unwrap(a); return changed(); } if (!x || x === "https://") return; if (!/^(https?:\/\/|mailto:)/i.test(x)) x = "https://" + x.replace(/^\/+/, "");
    if (a) { a.href = x; return changed(); } el.focus(); setSel(keep);
    if (keep.collapsed) document.execCommand("insertHTML", false, `<a href="${ESC(x)}">${ESC(x)}</a>`); else document.execCommand("createLink", false, x); changed();
  }
  const topBlock = n => { while (n && n.parentNode !== el) n = n.parentNode; return n; };
  function images(names) {
    const r = focus(), p = document.createElement("p"), z = document.createElement("p"); z.innerHTML = "<br>";
    names.forEach((n, i) => { if (i) p.append(document.createElement("br")); const g = document.createElement("img"); g.dataset.src = n; g.src = imgUrl(n); g.alt = ""; p.append(g); });
    const b = topBlock(r?.startContainer); if (!b) el.append(p); else if (b.nodeType === 1 && !b.textContent.trim() && !b.querySelector("img,.math,li")) b.replaceWith(p); else b.after(p);
    if (p.nextElementSibling) collapse(p.nextElementSibling, 0); else { p.after(z); collapse(z, 0); } changed();
  }
  const show = () => el.querySelectorAll("img[data-src]").forEach(i => { const s = i.dataset.src, u = /^[a-z]+:|^\//i.test(s) ? s : imgUrl(s); if (i.getAttribute("src") !== u) i.src = u; });

  // ---------- công thức ----------
  function atom(tex, blk, range, old) {
    const t = document.createElement("span"); t.innerHTML = atomHTML(tex, blk); const n = t.firstChild;
    if (old?.isConnected) old.replaceWith(n); else { el.focus(); if (range && el.contains(range.startContainer)) setSel(range); const r = focus(); r.deleteContents(); const e = within(r.startContainer, "mark, span[data-c], code"); if (e && e.tagName === "CODE") e.after(n); else r.insertNode(n); if (n.nextSibling?.nodeName === "BR" && !n.nextSibling.nextSibling) n.nextSibling.remove(); }
    let z = n.nextSibling; if (!z || z.nodeType !== 3 || !z.data) { z = document.createTextNode("\u200b"); n.after(z); } el.focus(); collapse(z, z.data[0] === "\u200b" ? 1 : 0); changed();
  }
  const holes = t => t.replace(/\{\}/g, "{\\placeholder{}}").replace(/  /g, " \\placeholder{} ");
  const insertTex = t => /\{\}|  /.test(t) ? openMath(null, holes(t)) : atom(t, false, sel());
  let M = null; const mf = () => $id("mf"), kb = () => window.mathVirtualKeyboard;
  function openMath(old, init) { if (!old) focus(); M = { old: old || null, range: sel()?.cloneRange() || null }; mf().value = old ? old.dataset.tex : init || ""; $id("mfBlock").checked = !!old?.classList.contains("block"); $id("mathPop").hidden = false; setTimeout(() => { mf().focus(); if (localStorage.mathkb !== "off") kb()?.show(); }, 30); }
  function closeMath() { $id("mathPop").hidden = true; kb()?.hide(); if (el.isConnected) { el.focus(); if (M?.range && el.contains(M.range.startContainer)) setSel(M.range); } }
  function commitMath() { const t = mf().value.replace(/\\placeholder\{\}/g, "").trim(), m = M; closeMath(); M = null; if (!m) return; if (t) atom(t, $id("mfBlock").checked, m.range, m.old); else if (m.old) { m.old.remove(); changed(); } }
  function autoMath() {   // gõ $x^2$ thì thành công thức
    const s = getSelection(), n = s.anchorNode, o = s.anchorOffset; if (!s.isCollapsed || n?.nodeType !== 3 || !el.contains(n) || within(n, "code,pre")) return false;
    const m = n.data.slice(0, o).match(/(?:^|[^\\$])\$([^$\n]+?)\$$/); if (!m || !m[1].trim() || /^\s|\s$/.test(m[1])) return false;
    const r = document.createRange(); r.setStart(n, o - m[1].length - 2); r.setEnd(n, o); atom(m[1], false, r); return true;
  }

  // ---------- gợi ý khi gõ \ ----------
  let ac = [], acI = 0, acN = null, acAt = 0; const acOn = () => !$id("ac").hidden, acHide = () => { $id("ac").hidden = true; };
  function acUpdate() {
    const s = getSelection(), n = s.anchorNode, m = s.isCollapsed && n?.nodeType === 3 && el.contains(n) && !within(n, "code,pre") && n.data.slice(0, s.anchorOffset).match(/\\([a-zA-Z]*)$/); if (!m) return acHide();
    ac = CMDS.filter(([c]) => c.toLowerCase().startsWith(m[1].toLowerCase())).slice(0, 12); if (!ac.length) return acHide();
    acN = n; acAt = s.anchorOffset - m[0].length; acI = 0; const r = s.getRangeAt(0).getClientRects()[0] || el.getBoundingClientRect(), b = $id("ac"); b.hidden = false; acDraw(); b.style.left = Math.min(r.left, innerWidth - 260) + "px"; b.style.top = (r.bottom + 4 + b.offsetHeight > innerHeight ? Math.max(4, r.top - 4 - b.offsetHeight) : r.bottom + 4) + "px";
  }
  function acDraw() { $id("ac").innerHTML = ac.map(([c, s], k) => `<div class="${k === acI ? "sel" : ""}" data-k="${k}"><span>${ESC(s)}</span><code>\\${ESC(c)}</code></div>`).join(""); $id("ac").querySelector(".sel")?.scrollIntoView({ block: "nearest" }); }
  function acPick(k) { const [c] = ac[k], s = getSelection(), r = document.createRange(); acHide(); r.setStart(acN, acAt); r.setEnd(acN, s.anchorNode === acN ? s.anchorOffset : acN.length); r.deleteContents(); setSel(r); insertTex("\\" + c); }

  // ---------- gõ nhanh đầu dòng ----------
  function shortcut(e) {
    const s = getSelection(), n = s.anchorNode; if (!s.isCollapsed || !el.contains(n)) return false;
    const b = at(n).closest("p, div, li"); if (!b || !el.contains(b) || b === el) return false;
    const r = document.createRange(); r.setStart(b, 0); r.setEnd(n, s.anchorOffset);
    const cmd = { "-": "ul", "*": "ul", "1.": "ol", "[]": "check", "[ ]": "check", "#": "h2", "##": "h2", "###": "h3", ">": "blockquote" }[r.toString().replace(/\u200b/g, "")]; if (!cmd || (b.tagName === "LI" && cmd !== "check")) return false;
    e.preventDefault(); r.deleteContents(); if (!b.textContent.replace(/\u200b/g, "") && !b.querySelector("br, .math, img")) b.append(document.createElement("br")); collapse(b, 0);
    if (cmd === "ul") document.execCommand("insertUnorderedList"); else if (cmd === "ol") document.execCommand("insertOrderedList"); else if (cmd === "check") return check(), true; else return block(cmd), true;
    changed(); return true;
  }

  // ---------- hoàn tác: tự giữ, vì hoàn tác của trình duyệt không biết các thẻ do mình đổi ----------
  let undo = [], redo = [], when = 0;
  const caret = () => { const r = sel(); if (!r) return [0, 0]; const a = document.createRange(); a.selectNodeContents(el); a.setEnd(r.startContainer, r.startOffset); const n = a.toString().length; return [n, n + r.toString().length]; };
  function place([a, b]) {
    const find = o => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let n, z = null; while ((n = w.nextNode())) { z = n; if (o <= n.length) break; o -= n.length; } if (!z || at(z).closest(".math,.raw")) { const m = z && at(z).closest(".math,.raw"); return m ? [m.parentNode, [...m.parentNode.childNodes].indexOf(m) + 1] : [el, 0]; } return [z, Math.min(o, z.length)]; };
    el.focus(); const r = document.createRange(); r.setStart(...find(a)); r.setEnd(...find(b)); setSel(r);
  }
  const snap = () => ({ h: el.innerHTML, c: caret() });
  function record() { const now = Date.now(), s = snap(); if (undo.length && s.h === undo.at(-1).h) return void (undo.at(-1).c = s.c); if (undo.length > 1 && now - when < 500 && !redo.length) undo[undo.length - 1] = s; else undo.push(s); if (undo.length > 200) undo.shift(); redo = []; when = now; }
  function step(from, to) { if (from === undo ? undo.length < 2 : !redo.length) return; to.push(from.pop()); const s = from === undo ? undo.at(-1) : to.at(-1); el.innerHTML = s.h; place(s.c); when = 0; acHide(); onChange(serialize(el)); }

  function set(md) { el.innerHTML = toHTML(md); show(); undo = [snap()]; redo = []; when = 0; last = null; acHide(); if ($id("mathPop") && !$id("mathPop").hidden) { $id("mathPop").hidden = true; kb()?.hide(); M = null; } }
  function bar(root) {
    const pop = $id("colorPop"), C = { h2: () => block("h2"), h3: () => block("h3"), quote: () => block("blockquote"), check, code, clear, link, math: () => openMath() };
    root.onmousedown = e => e.preventDefault(); pop.onmousedown = e => e.preventDefault();
    root.onclick = e => {
      const b = e.target.closest("button"); if (!b) return; const { cmd, pop: kind, tex } = b.dataset;
      if (tex) { focus(); return insertTex(tex); }
      if (kind) {
        pop.innerHTML = Object.entries(kind === "hl" ? HUES : INKS).map(([k, n]) => `<button type="button" data-c="${k}" title="${n}" aria-label="${n}">${kind === "hl" ? `<i style="background:var(--${k})"></i>` : `<span data-c="${k}">A</span>`}</button>`).join("") + `<button type="button" data-c="none" title="Bỏ màu" aria-label="Bỏ màu">⊘</button>`;
        const r = b.getBoundingClientRect(); pop.hidden = false; pop.style.left = Math.min(r.left, innerWidth - pop.offsetWidth - 8) + "px"; pop.style.top = r.bottom + 6 + "px"; pop.onclick = x => { const c = x.target.closest("button")?.dataset.c; if (c) { pop.hidden = true; color(kind, c); } }; return;
      }
      if (C[cmd]) C[cmd](); else if (cmd) { focus(); document.execCommand(cmd); changed(); }
    };
    addEventListener("mousedown", e => { if (!e.target.closest("#colorPop, [data-pop]")) pop.hidden = true; }, true); addEventListener("scroll", () => pop.hidden = true, { passive: true });
  }

  function setup(node, o) {
    el = node; imgUrl = o.imgUrl; onChange = o.onChange; el.contentEditable = "true"; try { document.execCommand("defaultParagraphSeparator", false, "p"); } catch {}
    let composing = false; el.addEventListener("compositionstart", () => composing = true); el.addEventListener("compositionend", () => { composing = false; });
    el.addEventListener("input", () => { if (!composing) { if (!el.firstChild) { el.innerHTML = "<p><br></p>"; collapse(el.firstChild, 0); } if (autoMath()) return; acUpdate(); } record(); onChange(serialize(el)); });
    document.addEventListener("selectionchange", () => { const r = sel(); if (r) last = r.cloneRange(); });
    el.addEventListener("beforeinput", e => {
      if (e.inputType === "historyUndo" || e.inputType === "historyRedo") { e.preventDefault(); return e.inputType === "historyUndo" ? step(undo, redo) : step(redo, undo); }
      // gõ tiếp ngay sau chữ có màu thì chữ mới không bị dính màu
      if (e.inputType !== "insertText" && e.inputType !== "insertCompositionText") return; if (composing && e.inputType === "insertCompositionText") return;
      const s = getSelection(); let t = s.anchorNode; if (!s.isCollapsed || !t || !el.contains(t)) return;
      if (t.nodeType === 1) { t = t.childNodes[s.anchorOffset - 1]; while (t?.lastChild) t = t.lastChild; if (t?.nodeType !== 3 || at(t).closest(".math,.raw")) return; } else if (s.anchorOffset !== t.length) return;
      const w = within(t, "mark, span[data-c], code"); if (!w || w.closest("pre")) return; const r = document.createRange(); r.selectNodeContents(w); r.setStart(t, t.length); if (r.toString()) return;
      let z = w.nextSibling; if (z?.nodeType !== 3) { z = document.createTextNode("\u200b"); w.after(z); } collapse(z, z.data[0] === "\u200b" ? 1 : 0);
    });
    el.addEventListener("mousedown", e => { const li = e.target.closest("li[data-check]"); if (li && e.target === li && e.clientX - li.getBoundingClientRect().left < 26) { e.preventDefault(); li.dataset.check = li.dataset.check === "1" ? "0" : "1"; changed(); } });
    el.addEventListener("click", e => { const m = e.target.closest(".math"); if (m && !m.closest(".raw")) return openMath(m); if (e.target.tagName === "IMG") { const r = document.createRange(); r.selectNode(e.target); setSel(r); } if (e.target.closest("a")) e.preventDefault(); });
    el.addEventListener("paste", e => { const d = e.clipboardData; if (d.files.length) return; e.preventDefault(); document.execCommand("insertText", false, d.getData("text/plain")); });
    el.addEventListener("keydown", e => {
      if (acOn()) { const k = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (k) { e.preventDefault(); acI = (acI + k + ac.length) % ac.length; return acDraw(); } if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); return acPick(acI); } if (e.key === "Escape") { e.preventDefault(); return acHide(); } }
      if (e.isComposing) return; const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase(), go = f => { e.preventDefault(); f(); }, ex = c => go(() => { document.execCommand(c); changed(); });
      if (mod && !e.altKey && k === "z") return go(() => e.shiftKey ? step(redo, undo) : step(undo, redo)); if (e.ctrlKey && k === "y") return go(() => step(redo, undo));
      if (e.ctrlKey && k === "m") return go(() => openMath()); if (mod && !e.shiftKey && k === "k") return go(link);
      if (mod && e.shiftKey) { if (k === "x") return ex("strikeThrough"); if (k === "h") return go(() => color("hl", "yellow")); if (e.code === "Digit7") return ex("insertOrderedList"); if (e.code === "Digit8") return ex("insertUnorderedList"); if (k === "l") return go(check); }
      if (e.key === "Tab" && liAt()) return ex(e.shiftKey ? "outdent" : "indent");
      if (e.key === " " && shortcut(e)) return;
      if (e.key === "Enter" && !e.shiftKey) {
        const li = within(getSelection().anchorNode, "li[data-check]"), h = within(getSelection().anchorNode, "h2,h3"), q = within(getSelection().anchorNode, "blockquote"), p = within(getSelection().anchorNode, "blockquote > p");
        if (q && p && !p.textContent.trim() && !p.nextElementSibling) { e.preventDefault(); q.after(p); if (!q.textContent.trim()) q.remove(); collapse(p, 0); return changed(); }   // Enter ở dòng trống: ra khỏi trích dẫn
        if (li) setTimeout(() => { const n = liAt(); if (n && n !== li && n.dataset.check) { n.dataset.check = "0"; changed(); } });
        if (h) setTimeout(() => { const n = within(getSelection().anchorNode, "h2,h3"); if (n && n !== h && !n.textContent) { document.execCommand("formatBlock", false, "p"); changed(); } });
      }
    });
    el.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== el) acHide(); }, 150));
    $id("ac").onmousedown = e => { e.preventDefault(); const d = e.target.closest("[data-k]"); if (d) acPick(+d.dataset.k); };
    $id("mfInsert").onclick = commitMath; $id("mpClose").onclick = closeMath; $id("mfKb").onclick = () => { const v = kb().visible; localStorage.mathkb = v ? "off" : "on"; v ? kb().hide() : kb().show(); mf().focus(); };
    mf().addEventListener("keydown", e => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (mf().mode === "latex") { e.stopPropagation(); try { mf().executeCommand("complete"); } catch {} return void setTimeout(commitMath); } commitMath(); }
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeMath(); }
    }, true);
    mathKeys(); bar(o.bar);
  }
  return { setup, set, images, show, parse, serialize, toHTML, get md() { return serialize(el); } };
})();

// bàn phím toán và bảng ký hiệu: giống hệt app Study Notes
function mathKeys() {
  document.getElementById("mf").mathVirtualKeyboardPolicy = "manual";
  try { MathfieldElement.soundsDirectory = null; } catch {}
  /* Bàn phím toán gọn: chỉ ký hiệu (số và chữ đã có bàn phím thật), gom vào một trang.
     Giữ Shift → chữ Hy Lạp hoa. Nhấn giữ một phím → thêm biến thể. */
  try {
    const k = (latex, extra = {}) => ({ latex, ...extra });
    const ins = (latex, insert, extra = {}) => ({ latex, insert, ...extra });
    window.mathVirtualKeyboard.layouts = [{
      label: "Math symbols", displayEditToolbar: false, displayShiftedKeycaps: false,
      rows: [
        [ "\\frac{#@}{#?}", "#@^{#?}", "#@_{#?}", "\\sqrt{#0}", ins("A^{T}", "#@^{T}"), ins("A^{-1}", "#@^{-1}"),
          ins("\\|x\\|", "\\left\\|#0\\right\\|"), ins("(\\,)", "\\left(#0\\right)"),
          ins("\\begin{bmatrix}\\cdot&\\cdot\\\\\\cdot&\\cdot\\end{bmatrix}", "\\begin{bmatrix}#0 & #? \\\\ #? & #?\\end{bmatrix}", { class: "small",
              variants: [ { latex: "\\begin{pmatrix}\\cdot\\\\\\cdot\\end{pmatrix}", insert: "\\begin{pmatrix}#0 \\\\ #?\\end{pmatrix}" },
                          { latex: "\\begin{bmatrix}\\cdot&\\cdot&\\cdot\\\\\\cdot&\\cdot&\\cdot\\\\\\cdot&\\cdot&\\cdot\\end{bmatrix}", insert: "\\begin{bmatrix}#0 & #? & #? \\\\ #? & #? & #? \\\\ #? & #? & #?\\end{bmatrix}" } ] }),
          ins("\\vec{x}", "\\vec{#@}", { variants: [ { latex: "\\hat{x}", insert: "\\hat{#@}" }, { latex: "\\bar{x}", insert: "\\bar{#@}" }, { latex: "\\tilde{x}", insert: "\\tilde{#@}" }, { latex: "\\mathbf{x}", insert: "\\mathbf{#@}" } ] }),
          ins("\\sum", "\\sum_{#?}^{#?}", { variants: [ { latex: "\\prod", insert: "\\prod_{#?}^{#?}" } ] }),
          ins("\\int", "\\int_{#?}^{#?}", { variants: ["\\iint", "\\oint"] }) ],
        [ k("\\alpha"), k("\\beta"), k("\\gamma", { shift: "\\Gamma" }), k("\\delta", { shift: "\\Delta" }), k("\\epsilon", { variants: ["\\varepsilon"] }),
          k("\\theta", { shift: "\\Theta" }), k("\\lambda", { shift: "\\Lambda" }), k("\\mu", { variants: ["\\nu", "\\eta"] }),
          k("\\sigma", { shift: "\\Sigma" }), k("\\pi", { shift: "\\Pi" }), k("\\phi", { shift: "\\Phi", variants: ["\\varphi", "\\psi", "\\Psi", "\\chi"] }),
          k("\\omega", { shift: "\\Omega", variants: ["\\rho", "\\tau", "\\xi", "\\kappa", "\\zeta"] }) ],
        [ "\\partial", "\\nabla", "\\infty", "\\cdot", "\\times", k("\\otimes", { variants: ["\\oplus", "\\circ"] }), "\\pm",
          "\\neq", k("\\approx", { variants: ["\\equiv", "\\sim", "\\cong"] }), "\\le", "\\ge", k("\\propto", { variants: ["\\ll", "\\gg"] }) ],
        [ "\\in", "\\notin", k("\\subseteq", { variants: ["\\subset", "\\supseteq"] }), "\\cup", "\\cap", "\\emptyset",
          k("\\perp", { variants: ["\\parallel"] }), "\\forall", "\\exists", k("\\to", { variants: ["\\mapsto", "\\leftarrow"] }), "\\Rightarrow", "\\Leftrightarrow" ],
        [ k("\\mathbb{R}", { variants: [ { latex: "\\mathbb{R}^n", insert: "\\mathbb{R}^{#?}" }, "\\mathbb{C}", "\\mathbb{N}", "\\mathbb{Z}", "\\mathbb{E}", "\\mathcal{N}" ] }),
          ins("\\det", "\\det"), ins("\\mathrm{tr}", "\\operatorname{tr}"), ins("\\mathrm{rank}", "\\operatorname{rank}", { class: "small" }),
          ins("\\log", "\\log", { variants: ["\\ln", "\\exp"] }), ins("\\lim", "\\lim_{#?}", { variants: [ { latex: "\\max", insert: "\\max_{#?}" }, { latex: "\\min", insert: "\\min_{#?}" }, { latex: "\\arg\\max", insert: "\\arg\\max_{#?}" } ] }),
          ins("\\ldots", "\\ldots", { variants: ["\\cdots", "\\vdots", "\\ddots"] }),
          "[shift]", "[left]", "[right]", "[backspace]" ],
      ],
    }];
    window.mathVirtualKeyboard.editToolbar = "none";
  } catch (e) { console.warn("Could not set up the compact keyboard:", e); }
}
const CMDS = [
  ["alpha","α"],["beta","β"],["gamma","γ"],["delta","δ"],["epsilon","ε"],["theta","θ"],["lambda","λ"],["mu","μ"],["sigma","σ"],["pi","π"],["phi","φ"],["omega","ω"],["eta","η"],["rho","ρ"],["tau","τ"],
  ["Gamma","Γ"],["Delta","Δ"],["Lambda","Λ"],["Sigma","Σ"],["Phi","Φ"],["Omega","Ω"],
  ["frac{}{}","a⁄b"],["sqrt{}","√"],["sum_{i=1}^{n}","∑"],["prod","∏"],["int_{a}^{b}","∫"],["lim_{x \\to }","lim"],["partial","∂"],["nabla","∇"],["infty","∞"],
  ["in","∈"],["notin","∉"],["subset","⊂"],["subseteq","⊆"],["cup","∪"],["cap","∩"],["emptyset","∅"],["forall","∀"],["exists","∃"],
  ["perp","⊥"],["parallel","∥"],["neq","≠"],["le","≤"],["ge","≥"],["approx","≈"],["equiv","≡"],["sim","∼"],["propto","∝"],
  ["to","→"],["Rightarrow","⇒"],["Leftrightarrow","⇔"],["mapsto","↦"],["times","×"],["cdot","·"],["otimes","⊗"],["pm","±"],
  ["mathbb{R}","ℝ"],["mathbb{R}^n","ℝⁿ"],["mathbb{C}","ℂ"],["mathbb{E}","𝔼"],["mathcal{N}","𝒩"],
  ["hat{}","x̂"],["bar{}","x̄"],["vec{}","x⃗"],["tilde{}","x̃"],["mathbf{}","𝐱"],["operatorname{rank}","rank"],["det","det"],["operatorname{tr}","tr"],["log","log"],["exp","exp"],
  ["begin{bmatrix}  \\end{bmatrix}","[ ]"],["begin{pmatrix}  \\end{pmatrix}","( )"],["begin{cases}  \\end{cases}","{"],["left(  \\right)","( )"],["ldots","…"],["vdots","⋮"],["ddots","⋱"],
];
