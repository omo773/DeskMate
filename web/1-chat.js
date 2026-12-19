const msgs = document.getElementById("msgs");
const log = document.getElementById("log");
const input = document.getElementById("input");
const send = document.getElementById("send");
const statusEl = document.getElementById("status");
const NAME = "{{NAME}}";
function icon(name) { return `<svg class="icon" aria-hidden="true"><use href="#${name}"/></svg>`; }

// แปลง markdown แบบง่าย: **ตัวหนา**, `โค้ด`, [ลิงก์](url), ```กล่องโค้ด``` (escape HTML ก่อนเสมอ)
const escHtml = t => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
function render(text) {
  // แยกกล่องโค้ด ```ภาษา ... ``` ออกมาก่อน จะได้ไม่โดนแปลง # หรือ * ข้างในโค้ด
  // (ระหว่างที่เดแม็กยังพิมพ์ไม่จบ กล่องที่ยังไม่ปิดก็แสดงเป็นกล่องไปก่อน)
  const parts = text.split(/```/);
  return `<svg class="face" aria-hidden="true"><use href="#witch"/></svg><div class="bubble">` + parts.map((part, i) => {
    if (i % 2 === 0) return renderText(part);
    const m = part.match(/^([\w#+.-]*)[ \t]*\n?([\s\S]*)$/);
    const lang = m[1] || "โค้ด";
    const code = m[2].replace(/\n+$/, "");
    return `<div class="codebox"><div class="lang"><svg class="icon" aria-hidden="true"><use href="#code"/></svg>${escHtml(lang)}<button type="button" class="copy">คัดลอก</button></div>`
      + `<pre><code>${escHtml(code)}</code></pre></div>`;
  }).join("").replace(/(<\/div>)\n+/g, "$1").replace(/\n+(<div class="codebox">)/g, "$1") + "</div>";
}
function renderText(text) {
  const esc = escHtml(text);
  return esc
    .replace(/^#{1,6}\s*(.+)$/gm, "<b>$1</b>")      // ### หัวข้อ -> ตัวหนา
    .replace(/^\s*[*-]\s+/gm, "• ")                  // * รายการ -> •
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" title="$2">$1</a>')
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/`([^`]+)`/g, (_, c) => `<code${c.length > 32 ? ' class="long"' : ""}>${c}</code>`);
}

// ปุ่ม "คัดลอก" บนกล่องโค้ด
document.addEventListener("click", async e => {
  const b = e.target.closest(".codebox .copy");
  if (!b) return;
  const code = b.closest(".codebox").querySelector("code").textContent;
  let ok = false;
  try { await navigator.clipboard.writeText(code); ok = true; } catch {}
  if (!ok) {  // หน้าเว็บคัดลอกเองไม่ได้: ให้แอปใส่คลิปบอร์ดให้แทน
    try { ok = (await post("/copy", { text: code })).ok; } catch {}
  }
  b.textContent = ok ? "คัดลอกแล้ว ✓" : "คัดลอกไม่ได้";
  setTimeout(() => { b.textContent = "คัดลอก"; }, 1500);
});

// กดลิงก์ -> เปิดในเบราว์เซอร์ปกติ ไม่เปิดทับหน้าแชท
document.addEventListener("click", e => {
  const a = e.target.closest("a[href^='http']");
  if (!a) return;
  e.preventDefault();
  fetch("/open", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: a.href }) });
});

// ปุ่ม 🌐 = โหมดค้นเน็ต (จำค่าไว้ แม้ปิดแอป)
const MINI = new URLSearchParams(location.search).has("mini");  // กล่องแชทข้างร่าง (หน้าต่างเล็ก)
if (MINI) document.body.classList.add("mini");

// ----- ⚙️ สวิตช์เปิด/ปิดฟังก์ชัน (เก็บในเครื่อง ทุกร่างใช้ค่าเดียวกัน) -----
let feat = { web: true, teach: true, eye: true, trans: true, rate: true, notes: true, mini: true };
async function loadFeatures() {
  try { feat = await fetch("/features").then(r => r.json()); } catch {}
  document.querySelectorAll("[data-f]").forEach(el => { el.checked = !!feat[el.dataset.f]; });
  // 18 ธ.ค. โอม: สกิลตามสมอง · สมองในตัว = เหลือแค่แปลเกม · Claude/ChatGPT = เด้งมาครบ
  // 👁️🖱️ งานดูจอ ต้องเป็นสมองที่ดูรูปได้ด้วย (ChatGPT แบบเชื่อมบัญชีในแอปยังดูรูปไม่ได้)
  document.querySelectorAll('[data-f="eye"], [data-f="drive"]').forEach(el => {
    el.closest(".row").hidden = feat.eyes_ok === false;
  });
  document.querySelectorAll('[data-f="web"], [data-f="teach"]').forEach(el => {
    el.closest(".row").hidden = feat.smart === false;
  });
  document.getElementById("brainBtn").hidden = !feat.notes;
  if (!feat.web && webMode) { webMode = false; localStorage.setItem("demak-web", "0"); }
  if (!feat.teach) teachOn = false;
  paintTools();
}
document.querySelectorAll("[data-f]").forEach(el => el.addEventListener("change", async () => {
  feat = await post("/features", { [el.dataset.f]: el.checked });
  await loadFeatures();
  loadHistory();  // เปิด/ปิด 👍👎 ให้เห็นผลทันที
}));

// ----- ＋ เครื่องมือ: 🌐 ค้นเน็ต / 🎓 ครู (เปิดค้างไว้ โชว์เป็นป้ายเหนือช่องพิมพ์) · 👁️ อ่านจอ / 🎮 แปลเกม (กดแล้วทำเลย) -----
let webMode = localStorage.getItem("demak-web") === "1";
let teachOn = false;
let autoDrive = false;  // ⏩ ทำเองจนเสร็จ (เฉพาะเรื่องนี้ จบแล้วกลับมาขออนุญาตเหมือนเดิม)
let driveMode = false;  // 🖱️ ให้ช่วยทำบนจอ (ไม่จำข้ามการเปิดแอป ปลอดภัยกว่า)
let scopeOn = false;  // 🎯 สโคปแปลเกม (รันแยกโปรแกรม เช็กสถานะกับแอปเป็นระยะ)
async function setScope(on) {
  try { await post("/scope", { on }); } catch {}
  syncScope();
}
// ----- 🎯 แท็บแปลเกม: บทพูดที่สโคปเก็บมา (แยกจากแชท กดแปลทีละบท ลบได้) -----
let scopeLast = -1, tab = "chat";
let scopeRevision = -1, scopeBusy = [], scopeSaving = false, scopeRead = 0;
let scopeSaveError = "";
const scopeOptions = document.createElement("div");
scopeOptions.className = "scopeOptions";
scopeOptions.innerHTML = '<label><input type="checkbox" disabled> แปลบทใหม่เอง</label><span role="status"></span>';
document.getElementById("scopeList").before(scopeOptions);
const scopeAuto = scopeOptions.querySelector("input");
const scopeMessage = scopeOptions.querySelector("span");
scopeAuto.addEventListener("change", async () => {
  scopeSaving = scopeAuto.disabled = true;
  try {
    const result = await post("/scope/auto", { on: scopeAuto.checked });
    if (result.auto !== scopeAuto.checked) throw new Error();
    scopeSaveError = "";
  } catch {
    scopeAuto.checked = !scopeAuto.checked;
    scopeSaveError = "บันทึกไม่ได้ ลองอีกครั้ง";
  } finally {
    scopeMessage.textContent = scopeSaveError;
    scopeSaving = scopeAuto.disabled = false;
  }
});
function setTab(t) {
  tab = t;
  document.body.classList.toggle("tab-scope", t === "scope");
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
  if (t === "scope") loadScopeLines(); else input.focus();
}
async function syncScope() {
  let s;
  try { s = await fetch("/scope").then(r => r.json()); } catch { return; }
  if (s.on && !scopeOn) setTab("scope");  // เพิ่งเปิดสโคป: สลับมาแท็บแปลเกม
  if (s.on !== scopeOn) { scopeOn = s.on; paintTools(); }
  document.getElementById("scopeNote").textContent = s.note || (scopeOn ? "สโคปเปิดอยู่" : "กดเปิดสโคป แล้วลากกรอบรอบช่องบทพูดในเกม");
  document.getElementById("scopeCount").textContent = s.count ? `${s.count}` : "";
  const tg = document.getElementById("scopeToggle");
  tg.innerHTML = scopeOn ? icon("stop") + " ปิดสโคป" : icon("target") + " เปิดสโคป";
  tg.classList.toggle("on", scopeOn);
  if (!scopeSaving && typeof s.auto === "boolean") {
    scopeAuto.disabled = false;
    scopeAuto.checked = s.auto;
    scopeMessage.textContent = scopeSaveError || s.autoError || "";
  }
  const busy = s.busy || [];
  const changed = s.revision !== scopeRevision || busy.join() !== scopeBusy.join();
  scopeBusy = busy;
  if ((changed || s.last !== scopeLast) && tab === "scope") loadScopeLines(s.revision);
}
async function loadScopeLines(revision = scopeRevision) {
  const read = ++scopeRead;
  let lines = [];
  try { lines = await fetch("/scope/lines").then(r => r.json()); } catch { return; }
  if (read !== scopeRead) return;
  scopeRevision = revision;
  const box = document.getElementById("scopeList"), wrap = document.getElementById("scopeLog");
  const atBottom = wrap.scrollHeight - wrap.scrollTop - wrap.clientHeight < 60;
  const newer = lines.length && lines[lines.length - 1].id !== scopeLast;
  scopeLast = lines.length ? lines[lines.length - 1].id : 0;
  box.innerHTML = lines.length ? lines.map(l => `
    <div class="sline" data-id="${l.id}">
      <button type="button" class="x" title="ลบบทนี้" aria-label="ลบบทนี้"><svg class="icon" aria-hidden="true"><use href="#close"/></svg></button>
      <div class="en" lang="en">${escHtml(l.en)}</div>
      <div class="th">${l.th ? escHtml(l.th) : scopeBusy.includes(l.id) ? "กำลังแปล…" : `<button type="button" class="sbtn tr">แปล</button>`}</div>
      <div class="t">${escHtml(l.t || "")}</div>
    </div>`).join("")
    : `<div class="sempty">ยังไม่มีบทพูด<br>เปิดสโคปแล้วลากกรอบรอบบทพูดในเกม<br>ถ้าบทไหนยังไม่มีคำแปล กดแปลใต้บทนั้นได้เลย</div>`;
  if (newer || atBottom) wrap.scrollTop = wrap.scrollHeight;
}
document.getElementById("scopeList").addEventListener("click", async e => {
  const line = e.target.closest(".sline");
  if (!line) return;
  const id = Number(line.dataset.id);
  if (e.target.classList.contains("x")) {
    line.remove();
    await post("/scope/del", { id });
    syncScope();
  } else if (e.target.classList.contains("tr")) {
    e.target.disabled = true;
    e.target.textContent = "กำลังแปล…";
    try {
      const r = await post("/scope/th", { id });
      if (r.error) { e.target.disabled = false; e.target.textContent = "แปลอีกครั้ง"; e.target.title = r.th; return; }
      const th = r.th;
      if (line.isConnected) e.target.parentElement.textContent = th;
      else loadScopeLines();
    } catch { e.target.disabled = false; e.target.textContent = "แปลอีกครั้ง"; }
  }
});
document.getElementById("scopeClear").addEventListener("click", async () => {
  if (!confirm("ลบบทพูดในแท็บแปลเกมทั้งหมดไหม?")) return;
  await post("/scope/del", { all: true });
  loadScopeLines(); syncScope();
});
document.getElementById("scopeToggle").addEventListener("click", () => setScope(!scopeOn));
document.getElementById("tabs").addEventListener("click", e => {
  const b = e.target.closest("button[data-tab]");
  if (b) setTab(b.dataset.tab);
});
const plusMenu = document.getElementById("plusMenu");
function paintTools() {
  const tools = [];
  if (feat.drive) tools.push(`<button type="button" data-t="drive" class="${driveMode ? "on" : ""}">${icon("cursor")} ให้ช่วยทำบนจอ</button>`);
  if (feat.web) tools.push(`<button type="button" data-t="web" class="${webMode ? "on" : ""}">${icon("globe")} ค้นเน็ต</button>`);
  if (feat.teach) tools.push(`<button type="button" data-t="teach" class="${teachOn ? "on" : ""}">${icon("cap")} โหมดครู</button>`);
  if (feat.eye) tools.push(`<button type="button" data-t="eye">${icon("eye")} อ่านจอแล้วตอบ</button>`);
  if (feat.trans) tools.push(`<button type="button" data-t="trans">${icon("gamepad")} แปลเกมบนจอ</button>`);
  if (feat.trans) tools.push(`<button type="button" data-t="scope" class="${scopeOn ? "on" : ""}">${icon("target")} สโคปแปลเกม</button>`);
  plusMenu.innerHTML = tools.join("") || `<div class="none">ปิดเครื่องมือหมดแล้ว เปิดได้ที่หน้าตั้งค่า</div>`;
  const chips = [];
  if (driveMode) chips.push(`<span class="chip">${icon("cursor")} ช่วยทำบนจอ<button type="button" data-off="drive" title="ปิด" aria-label="ปิด"><svg class="icon" aria-hidden="true"><use href="#close"/></svg></button></span>`);
  if (webMode) chips.push(`<span class="chip">${icon("globe")} ค้นเน็ต<button type="button" data-off="web" title="ปิด" aria-label="ปิด"><svg class="icon" aria-hidden="true"><use href="#close"/></svg></button></span>`);
  if (teachOn) chips.push(`<span class="chip"><svg class="icon" aria-hidden="true"><use href="#cap"/></svg>โหมดครู<button type="button" data-off="teach" title="ปิด" aria-label="ปิด"><svg class="icon" aria-hidden="true"><use href="#close"/></svg></button></span>`);
  if (scopeOn) chips.push(`<span class="chip">${icon("target")} สโคปเปิดอยู่<button type="button" data-off="scope" title="ปิดสโคป" aria-label="ปิดสโคป"><svg class="icon" aria-hidden="true"><use href="#close"/></svg></button></span>`);
  document.getElementById("scopeMini").classList.toggle("on", scopeOn);
  document.getElementById("scopeMini").hidden = !feat.trans;
  document.getElementById("tabs").hidden = !feat.trans;
  if (!feat.trans && tab === "scope") setTab("chat");
  document.getElementById("chips").innerHTML = MINI ? "" : chips.join("");
  if (!feat.drive) driveMode = false;
  input.placeholder = driveMode ? "บอกว่าจะให้ทำอะไรบนจอ เช่น เปิดเครื่องคิดเลขแล้วกด 12+30" :
    webMode ? "ถามอะไรก็ได้ เดี๋ยวค้นเน็ตให้…" : `พิมพ์ข้อความถึง${NAME}…`;
}
async function setTool(t, on) {
  if (t === "drive") driveMode = on;
  if (t === "web") { webMode = on; localStorage.setItem("demak-web", on ? "1" : "0"); }
  if (t === "teach") { teachOn = on; await post("/teach", { on }); }
  paintTools();
}
document.getElementById("plusBtn").addEventListener("click", e => { e.stopPropagation(); document.body.classList.toggle("plus-open"); });
document.addEventListener("click", e => { if (!plusMenu.contains(e.target)) document.body.classList.remove("plus-open"); });
plusMenu.addEventListener("click", async e => {
  const b = e.target.closest("button[data-t]");
  if (!b) return;
  document.body.classList.remove("plus-open");
  const t = b.dataset.t;
  if (t === "drive") await setTool("drive", !driveMode);
  else if (t === "web") await setTool("web", !webMode);
  else if (t === "teach") await setTool("teach", !teachOn);
  else if (t === "scope") { await setScope(!scopeOn); return; }
  else if (t === "eye") {
    if (send.disabled) return;
    input.value = ("อ่านจอ " + input.value).trim();  // ขึ้นต้นด้วย "อ่านจอ" = ให้เดแม็กดูหน้าจอก่อนตอบ
    sendMessage();
    return;
  } else if (t === "trans") { post("/translate_game"); statusEl.textContent = `กำลังแปลจอ ดูที่ร่าง${NAME}นะ`; setTimeout(() => statusEl.textContent = "พร้อมคุย", 5000); }
  input.focus();
});
document.getElementById("chips").addEventListener("click", e => {
  const b = e.target.closest("button[data-off]");
  if (b && b.dataset.off === "scope") setScope(false);
  else if (b) setTool(b.dataset.off, false);
});
fetch("/teach").then(r => r.json()).then(d => { teachOn = d.on; paintTools(); }).catch(() => {});

function showEmpty() {
  msgs.innerHTML = `<div class="empty"><b>สวัสดีค่ะ เรา${NAME}</b>พิมพ์อะไรก็ได้ด้านล่างเพื่อเริ่มคุย`
    + `<span class="tip">${icon("bulb")} พิมพ์ "จำไว้ว่า ..." ให้เราจด แล้วถามเราทีหลังได้เลย</span></div>`;
  askOwner();
}

// เปิดครั้งแรก (ชิปยังไม่รู้จักเจ้าของ): ถามชื่อเล่นก่อน จะได้เรียกถูก
async function askOwner() {
  let c;
  try { c = await fetch("/chip").then(r => r.json()); } catch { return; }
  const box = msgs.querySelector(".empty");
  if (c.owner_known || !box || box.querySelector(".hello")) return;
  const f = document.createElement("form");
  f.className = "hello";
  f.innerHTML = `<p>ยินดีที่ได้รู้จักนะคะ 😊 เราควรเรียกคุณว่าอะไรดี?</p>`
    + `<input placeholder="ชื่อเล่นของคุณ" maxlength="40"> <button type="submit">บอก${esc(NAME)}</button>`;
  f.addEventListener("submit", async e => {
    e.preventDefault();
    const name = f.querySelector("input").value.trim();
    if (!name) return;
    await post("/owner", { name });
    f.innerHTML = `<p>ยินดีที่ได้รู้จักค่ะคุณ${esc(name)} เราจำไว้ในชิปแล้ว (เล่าเรื่องตัวเองเพิ่มได้ที่ปุ่มสลับชิป)</p>`;
    input.focus();
  });
  box.appendChild(f);
  f.querySelector("input").focus();
}

function add(role, text, pics, docs) {
  msgs.querySelector(".empty")?.remove();
  const div = document.createElement("div");
  div.className = "msg " + (role === "user" ? "me" : "bot");
  div.innerHTML = render(text);
  if (pics && pics.length) {  // 📎 รูปที่แนบมา (ชื่อไฟล์จากความจำ หรือ data URL ตอนเพิ่งส่ง)
    const box = document.createElement("div");
    box.className = "pics";
    pics.forEach(p => {
      const img = document.createElement("img");
      img.src = p.startsWith("data:") ? p : "/chat_image/" + encodeURIComponent(p);
      img.alt = "รูปที่แนบ";
      box.appendChild(img);
    });
    div.prepend(box);
  }
  if (docs && docs.length) {  // 📄 ไฟล์ที่แนบมา (โชว์แค่ชื่อ)
    const box = document.createElement("div");
    box.className = "docs";
    docs.forEach(n => { const s = document.createElement("span"); s.innerHTML = icon("file"); s.append(" ", n); s.title = n; box.appendChild(s); });
    div.prepend(box);
  }
  msgs.appendChild(div);
  log.scrollTop = log.scrollHeight;
  return div;
}

// ----- บทสนทนาให้ตรงกับร่างหุ่น -----
// ร่างหุ่น (Godot / ตัวเดิน) คุยแล้วบันทึกลงความจำเดียวกัน หน้านี้จึงคอยเช็กทุก 3 วินาที ถ้ามีข้อความใหม่ก็แสดงตาม
let histKey = "", syncing = false;
const keyOf = h => h.length + "|" + (h.length ? h[h.length - 1].content : "");
async function showHistory(h) {
  histKey = keyOf(h);
  await loadRatings();
  msgs.innerHTML = "";
  if (!h.length) return showEmpty();
  let q = "";
  h.forEach(m => {
    const div = add(m.role, m.content, m.pics, m.docs);
    if (m.role === "user") q = m.content;
    else if (!m.scope) attachRate(div, q, m.content);  // 🎯 ข้อความจากสโคป ไม่ต้องให้คะแนน
  });
}
async function loadHistory() {
  await showHistory(await fetch("/history").then(r => r.json()));
}

// ----- 👍👎 ให้คะแนนคำตอบ (เดแม็กจะเรียนรู้ว่าชอบแบบไหน) -----
let ratings = new Map();  // คำตอบ -> true (ชอบ) / false (ไม่ชอบ)
async function loadRatings() {
  try { ratings = new Map((await fetch("/feedback").then(r => r.json())).map(f => [f.answer, f.good])); } catch {}
}
function rateAnswer(question, answer, good, why = "") {
  if (good === null) ratings.delete(answer.trim()); else ratings.set(answer.trim(), good);
  return post("/feedback", { question, answer, good, why });
}
function attachRate(div, question, answer) {
  if (!feat.rate || MINI) return;  // ปิด 👍👎 ไว้ใน ⚙️ หรืออยู่ในกล่องแชทเล็ก
  if (!answer.trim() || answer.startsWith("📝")) return;  // ข้อความ "จดแล้ว" ไม่ต้องให้คะแนน
  const row = document.createElement("div");
  row.className = "rate";
  row.innerHTML = `<button type="button" class="up" title="ชอบคำตอบนี้" aria-label="ชอบคำตอบนี้"><svg class="icon" aria-hidden="true"><use href="#thumb"/></svg></button>`
    + `<button type="button" class="down" title="ไม่ชอบคำตอบนี้" aria-label="ไม่ชอบคำตอบนี้"><svg class="icon" aria-hidden="true"><use href="#thumb"/></svg></button>`;
  const up = row.querySelector(".up"), down = row.querySelector(".down");
  const paint = () => {
    const g = ratings.get(answer.trim());
    up.classList.toggle("on", g === true);
    down.classList.toggle("on", g === false);
  };
  const say = text => {
    row.querySelector(".thanks")?.remove();
    row.querySelector(".why")?.remove();
    if (!text) return;
    const t = document.createElement("span");
    t.className = "thanks"; t.textContent = text;
    row.appendChild(t);
  };
  up.addEventListener("click", async () => {
    const was = ratings.get(answer.trim()) === true;
    await rateAnswer(question, answer, was ? null : true);
    paint(); say(was ? "" : "ขอบคุณค่ะ จะตอบแบบนี้อีก");
  });
  down.addEventListener("click", async () => {
    if (ratings.get(answer.trim()) === false) {
      await rateAnswer(question, answer, null); paint(); say(""); return;
    }
    await rateAnswer(question, answer, false);
    paint(); say("");
    // ถามเหตุผล (ไม่ใส่ก็ได้) จะได้รู้ว่าต้องแก้ตรงไหน
    const why = document.createElement("form");
    why.className = "why";
    why.innerHTML = `<input placeholder="ไม่ชอบตรงไหนคะ? เช่น ยาวไป ไม่ตรงคำถาม (ไม่ใส่ก็ได้)" maxlength="200">`
      + `<button type="submit">บอก</button>`;
    why.addEventListener("submit", async e => {
      e.preventDefault();
      const text = why.querySelector("input").value.trim();
      if (text) await rateAnswer(question, answer, false, text);
      say(text ? "ขอบคุณค่ะ จะปรับตามนี้" : "รับทราบค่ะ");
    });
    row.appendChild(why);
    why.querySelector("input").focus();
  });
  paint();
  div.appendChild(row);
}
async function syncHistory() {
  if (syncing || send.disabled) return;  // กำลังคุยในหน้านี้อยู่ ไม่ต้องเช็ก
  syncing = true;
  try {
    const h = await fetch("/history").then(r => r.json());
    if (!send.disabled && keyOf(h) !== histKey) await showHistory(h);
  } catch {}
  syncing = false;
}

