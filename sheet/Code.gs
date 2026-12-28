/**
 * Lượt đọc, lượt thích và lời nhắn của website, lưu trong Google Sheet này.
 * Tab "counts": số liệu từng bài. Tab "thoughts": lời nhắn, tick cột "show" thì lời nhắn mới hiện trên trang,
 * gõ vào cột "reply" thì câu trả lời hiện ngay bên dưới.
 * @OnlyCurrentDoc
 */
const MAX_WAITING = 200;   // quá số lời nhắn chưa duyệt này thì tạm ngừng nhận, để tránh spam
const MAX_POSTS = 1000;

function doGet(e) {
  const post = String((e.parameter || {}).post || '');
  if (!okPost_(post)) return out_({ ok: false });
  const c = tab_('counts').getDataRange().getValues().slice(1).find(r => String(r[0]) === post);
  const thoughts = tab_('thoughts').getDataRange().getValues().slice(1)
    .filter(r => r[0] === true && String(r[2]) === post)
    .map(r => ({ date: new Date(r[1]).toISOString(), name: String(r[3]), text: String(r[4]), reply: String(r[5] || '').trim() }));
  return out_({ ok: true, views: c ? Number(c[1]) : 0, likes: c ? Number(c[2]) : 0, thoughts: thoughts });
}

function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); } catch (err) { return out_({ ok: false }); }
  if (!d) return out_({ ok: false });
  if (d.type === 'admin') return out_(admin_(d));
  if (!okPost_(d.post)) return out_({ ok: false });
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(8000)) return out_({ ok: false });
  try {
    if (d.type === 'view') return out_({ ok: add_(d.post, 2, 1) });
    if (d.type === 'like') return out_({ ok: add_(d.post, 3, 1) });
    if (d.type === 'unlike') return out_({ ok: add_(d.post, 3, -1) });
    if (d.type === 'thought') return out_({ ok: thought_(d) });
    return out_({ ok: false });
  } finally { lock.releaseLock(); }
}

function add_(post, col, by) {
  const s = tab_('counts'), rows = s.getDataRange().getValues();
  const i = rows.findIndex((r, n) => n > 0 && String(r[0]) === post);
  if (i < 0) {
    if (rows.length > MAX_POSTS) return false;
    s.appendRow([text_(post), col === 2 ? 1 : 0, col === 3 && by > 0 ? 1 : 0]);
  } else s.getRange(i + 1, col).setValue(Math.max(0, Number(rows[i][col - 1]) + by));
  return true;
}

function thought_(d) {
  const msg = String(d.text || '').trim().slice(0, 1000), name = String(d.name || '').trim().slice(0, 60);
  if (!msg || d.website) return false;   // "website" là ô ẩn, chỉ máy spam mới điền
  const s = tab_('thoughts');
  if (s.getDataRange().getValues().slice(1).filter(r => r[0] !== true).length >= MAX_WAITING) return false;
  s.appendRow([false, new Date(), text_(d.post), text_(name), text_(msg)]);
  s.getRange(s.getLastRow(), 1).insertCheckboxes();
  notify_(d.post);
  return true;
}

/** Trang viết bài gọi vào đây để xem, duyệt, trả lời, xoá. Phải có đúng khoá do setup() tạo. */
function admin_(d) {
  const key = PropertiesService.getScriptProperties().getProperty('ADMIN_KEY');
  if (!key || d.key !== key) return { ok: false, error: 'key' };
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(8000)) return { ok: false, error: 'busy' };
  try {
    const s = tab_('thoughts'), rows = s.getDataRange().getValues();
    if (d.action !== 'list') {
      const i = rows.findIndex((r, n) => n > 0 && new Date(r[1]).getTime() === d.id && String(r[2]) === d.post);
      if (i < 0) return { ok: false, error: 'gone' };
      if (d.action === 'show') s.getRange(i + 1, 1).setValue(d.value === true);
      else if (d.action === 'reply') { const t = String(d.value || '').trim().slice(0, 2000); s.getRange(i + 1, 6).setValue(t ? text_(t) : ''); }
      else if (d.action === 'delete') s.deleteRow(i + 1);
      else return { ok: false, error: 'action' };
    }
    return { ok: true, rows: s.getDataRange().getValues().slice(1).map(r => ({ id: new Date(r[1]).getTime(), show: r[0] === true, post: String(r[2]), name: String(r[3]), text: String(r[4]), reply: String(r[5] || '') })) };
  } finally { lock.releaseLock(); }
}

/** Báo email cho chủ trang, nhiều nhất một thư mỗi giờ. */
function notify_(post) {
  try {
    const cache = CacheService.getScriptCache();
    if (cache.get('mailed')) return;
    MailApp.sendEmail(Session.getEffectiveUser().getEmail(), 'Có lời nhắn mới trên website', 'Bài: ' + post + '\nMở bảng để duyệt: ' + SpreadsheetApp.getActive().getUrl());
    cache.put('mailed', '1', 3600);
  } catch (err) { console.warn(err); }
}

function tab_(name) {
  const ss = SpreadsheetApp.getActive();
  let s = ss.getSheetByName(name);
  if (!s) {
    s = ss.insertSheet(name);
    s.appendRow(name === 'counts' ? ['post', 'views', 'likes'] : ['show', 'date', 'post', 'name', 'message', 'reply']);
    s.setFrozenRows(1);
  }
  return s;
}

/** Dấu ' ở đầu buộc Sheet coi là chữ, để không ai gửi được công thức vào bảng. */
function text_(t) { return "'" + t; }
function okPost_(p) { return typeof p === 'string' && /^[\p{L}\p{N} _.-]{1,80}$/u.test(p); }
function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

/** Chạy hàm này một lần để cấp quyền, tạo hai tab và lấy khoá quản lý (hiện trong Execution log). */
function setup() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('ADMIN_KEY')) props.setProperty('ADMIN_KEY', Utilities.getUuid() + Utilities.getUuid());
  console.log('Khoá quản lý lời nhắn, dán vào trang viết bài: ' + props.getProperty('ADMIN_KEY'));
  tab_('counts'); tab_('thoughts').getRange(1, 6).setValue('reply'); MailApp.getRemainingDailyQuota(); Session.getEffectiveUser().getEmail();
}
