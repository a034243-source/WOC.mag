/**
 * WOC 편집실 저장소. 구글 시트의 확장 프로그램 > Apps Script 에 붙여넣습니다.
 * @OnlyCurrentDoc
 */
const PASS = '여기에암호'; // 둘이 함께 쓸 암호로 바꾸세요. 다른 곳에서 쓰는 비밀번호는 쓰지 마세요.

const LISTS = ['work', 'notes', 'checks', 'ideas'];

function doPost(e) {
  let q;
  try { q = JSON.parse(e.postData.contents); } catch (x) { return out({ ok: false, error: 'bad' }); }
  if (PASS === '여기에' + '암호') return out({ ok: false, error: 'setup' });
  if (String(q.pass) !== PASS) { Utilities.sleep(1000); return out({ ok: false, error: 'pass' }); }
  const lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    const s = sheet(), rows = s.getDataRange().getValues().slice(1);
    if (q.op === 'list') {
      const data = {};
      LISTS.forEach(c => data[c] = {});
      rows.forEach(r => { const k = String(r[0]).split('/'); if (data[k[0]]) try { data[k[0]][k[1]] = JSON.parse(r[1]); } catch (x) {} });
      return out({ ok: true, data: data });
    }
    if (LISTS.indexOf(q.c) < 0 || !/^[A-Za-z0-9-]{1,60}$/.test(q.id)) return out({ ok: false, error: 'bad' });
    const key = q.c + '/' + q.id, i = rows.findIndex(r => r[0] === key);
    if (q.op === 'delete') { if (i >= 0) s.deleteRow(i + 2); return out({ ok: true }); }
    const json = JSON.stringify(q.d);
    if (q.op !== 'set' || !q.d || typeof q.d !== 'object' || json.length > 8000 || (i < 0 && rows.length >= 5000)) return out({ ok: false, error: 'bad' });
    s.getRange(i < 0 ? rows.length + 2 : i + 2, 1, 1, 3).setValues([[key, json, new Date()]]);
    return out({ ok: true });
  } finally { lock.releaseLock(); }
}

function sheet() {
  const b = SpreadsheetApp.getActiveSpreadsheet();
  let s = b.getSheetByName('WOC');
  if (!s) { s = b.insertSheet('WOC'); s.getRange(1, 1, 1, 3).setValues([['항목', '내용', '바뀐 때']]); }
  return s;
}

function out(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
