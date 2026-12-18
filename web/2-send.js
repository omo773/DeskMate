// ----- 📎 แนบรูป: ปุ่ม / ลากมาวาง / Ctrl+V (สูงสุด 4 รูปต่อข้อความ) -----
let pending = [];  // data URL ของรูปที่รอส่ง
let pendingDocs = [];  // ไฟล์เอกสารที่รอส่ง {name, data}
const DOC_RE = /\.(pdf|txt|md|csv|json|log|py|gd|js|ts|html|css|cs|lua|cpp|c|h|java|xml|ya?ml|ini|srt)$/i;
const pendingEl = document.getElementById("pending");
const picFile = document.getElementById("picFile");
function drawPending() {
  pendingEl.innerHTML = "";
  pending.forEach((u, i) => {
    const d = document.createElement("div");
    d.className = "p";
    d.innerHTML = `<img alt="รูปที่จะส่ง"><button type="button" title="เอารูปนี้ออก" aria-label="เอารูปนี้ออก">×</button>`;
    d.querySelector("img").src = u;
    d.querySelector("button").onclick = () => { pending.splice(i, 1); drawPending(); };
    pendingEl.appendChild(d);
  });
  pendingDocs.forEach((f, i) => {
    const d = document.createElement("div");
    d.className = "doc"; d.title = f.name;
    d.innerHTML = `<span></span><button type="button" title="เอาไฟล์นี้ออก" aria-label="เอาไฟล์นี้ออก">×</button>`;
    const label = d.querySelector("span"); label.innerHTML = icon("file"); label.append(" ", f.name);
    d.querySelector("button").onclick = () => { pendingDocs.splice(i, 1); drawPending(); };
    pendingEl.appendChild(d);
  });
}
function addPics(files) {
  [...files].filter(f => !f.type.startsWith("image/") && DOC_RE.test(f.name)).slice(0, 3 - pendingDocs.length).forEach(f => {
    if (f.size > 20e6) { statusEl.textContent = "ไฟล์ใหญ่เกินไป (เกิน 20 MB)"; return; }
    const r = new FileReader();
    r.onload = () => { if (pendingDocs.length < 3) { pendingDocs.push({ name: f.name, data: r.result }); drawPending(); } };
    r.readAsDataURL(f);
  });
  [...files].filter(f => f.type.startsWith("image/")).slice(0, 4 - pending.length).forEach(f => {
    if (f.size > 25e6) { statusEl.textContent = "รูปใหญ่เกินไป (เกิน 25 MB)"; return; }
    const r = new FileReader();
    r.onload = () => { if (pending.length < 4) { pending.push(r.result); drawPending(); } };
    r.readAsDataURL(f);
  });
  input.focus();
}
document.getElementById("picBtn").addEventListener("click", () => picFile.click());
picFile.addEventListener("change", () => { addPics(picFile.files); picFile.value = ""; });
document.addEventListener("paste", e => {
  const files = [...(e.clipboardData?.items || [])].filter(i => i.type.startsWith("image/")).map(i => i.getAsFile());
  if (files.length) { e.preventDefault(); addPics(files); }
});
let dragDepth = 0;
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
document.addEventListener("dragenter", e => { if (hasFiles(e)) { dragDepth++; document.body.classList.add("dragging"); } });
document.addEventListener("dragleave", e => { if (hasFiles(e) && --dragDepth <= 0) { dragDepth = 0; document.body.classList.remove("dragging"); } });
document.addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
document.addEventListener("drop", e => {
  if (!hasFiles(e)) return;
  e.preventDefault(); dragDepth = 0; document.body.classList.remove("dragging");
  addPics(e.dataTransfer.files);
});
const lightbox = document.getElementById("lightbox");
msgs.addEventListener("click", e => {
  if (e.target.matches(".pics img")) { lightbox.querySelector("img").src = e.target.src; lightbox.classList.add("on"); }
});
lightbox.addEventListener("click", () => lightbox.classList.remove("on"));

// ----- 🖱️ ให้ช่วยทำบนจอ: แต้มเสนอทีละท่า โชว์จุดที่จะกด เจ้าของกด ✅ ถึงจะทำ -----
function driveCard(r) {
  const bot = add("assistant", "");
  bot.classList.add("drive");
  if (r.error) { bot.innerHTML = render(r.error); return bot; }
  const done = r.action === "done";
  bot.innerHTML = `<div class="step"></div><div class="what"></div><div class="say"></div>`
    + (r.preview ? `<img alt="จุดที่จะทำ">` : "")
    + (done ? "" : `<div class="step">${autoDrive ? "ทำเองอยู่ · หยุดฉุกเฉิน: กด Esc หรือเอาเมาส์ไปมุมซ้ายบนสุดของจอ" : "ดูวงแดง/ท่าทางให้ถูกก่อนกด ถ้าไม่ตรง กด หยุด"}</div>`)
    + (done ? "" : `<div class="btns"><button type="button" class="ok">${icon("check")} ทำเลย</button>`
      + (autoDrive ? "" : `<button type="button" class="auto" title="ทำต่อเองทุกท่าจนเสร็จ ไม่ต้องกดอนุญาต">${icon("forward")} ทำเองจนเสร็จ</button>`)
      + `<button type="button" class="no">${icon("stop")} หยุด</button></div>`);
  bot.querySelector(".step").textContent = done ? "จบแล้ว" : `ท่าที่ ${r.step}`;
  bot.querySelector(".what").textContent = done ? "" : r.label;
  bot.querySelector(".say").textContent = r.say || "";
  if (r.preview) bot.querySelector("img").src = r.preview;
  if (done) { autoDrive = false; send.disabled = false; statusEl.textContent = "พร้อมคุย"; histKey = ""; return bot; }
  const ok = bot.querySelector(".ok"), no = bot.querySelector(".no"), auto = bot.querySelector(".auto");
  if (auto) auto.onclick = () => { autoDrive = true; ok.click(); };
  ok.onclick = async () => {
    if (ok.disabled) return;
    ok.disabled = no.disabled = true; if (auto) auto.disabled = true; ok.textContent = "กำลังทำ…";
    statusEl.textContent = "กำลังทำบนจอ…";
    let nx;
    try { nx = await fetch("/drive/go", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: r.id, auto: autoDrive }) }).then(x => x.json()); }
    catch { nx = { error: "เชื่อมต่อ DeskMate ไม่ได้" }; }
    ok.textContent = "✓ ทำแล้ว";
    driveCard(nx);
    if (nx.error) { autoDrive = false; send.disabled = false; statusEl.textContent = "พร้อมคุย"; }
  };
  no.onclick = async () => {
    autoDrive = false;
    ok.disabled = no.disabled = true; if (auto) auto.disabled = true; no.textContent = "หยุดแล้ว";
    await post("/drive/stop", {}).catch(() => {});
    send.disabled = false; statusEl.textContent = "พร้อมคุย"; histKey = "";
  };
  log.scrollTop = log.scrollHeight;
  if (autoDrive) setTimeout(() => { if (autoDrive && !ok.disabled) ok.click(); }, 1200);  // ⏩ ทำท่าต่อไปเอง
  return bot;
}
async function startDrive(goal) {
  autoDrive = false;
  input.value = ""; autosize();
  add("user", goal);
  const wait = add("assistant", "กำลังดูจอ…");
  wait.classList.add("thinking");
  send.disabled = true;
  statusEl.textContent = "กำลังดูจอ…";
  let r;
  try { r = await fetch("/drive/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ goal }) }).then(x => x.json()); }
  catch { r = { error: "เชื่อมต่อ DeskMate ไม่ได้" }; }
  wait.remove();
  driveCard(r);
  if (r.error) { send.disabled = false; statusEl.textContent = "พร้อมคุย"; }
}

async function sendMessage(intro = false) {  // intro = เพิ่งสลับชิป: ให้ตัวละครแนะนำตัวก่อน
  const text = intro ? "" : input.value.trim();
  if (driveMode && text && !pending.length && !pendingDocs.length) { if (!send.disabled) startDrive(text); return; }
  const images = pending, files = pendingDocs;
  if ((!intro && !text && !images.length && !files.length) || send.disabled) return;
  if (!intro) {
  input.value = ""; autosize();
  pending = []; pendingDocs = []; drawPending();
  add("user", text || (images.length ? "ช่วยดูรูปนี้ให้หน่อย" : "ช่วยสรุปไฟล์นี้ให้หน่อย"), images, files.map(f => f.name));
  }
  const bot = add("assistant", "กำลังคิด…");
  bot.classList.add("thinking");
  send.disabled = true;
  statusEl.textContent = "กำลังพิมพ์…";
  if (MINI) post("/body_event", { type: "mini_thinking" }).catch(() => {});  // ร่างทำหน้ากำลังคิด

  let reply = "", sid = null;
  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(intro ? { intro: true, short: MINI } : { text, images, files, web: webMode && feat.web && !MINI, short: MINI }),
    });
    // 🔊 สายพาน: เดแม็กเริ่มทำเสียงประโยคแรกระหว่างที่ยังคิดอยู่ ขอเสียงได้เลยไม่ต้องรอคำตอบจบ
    sid = res.headers.get("X-Speech-Id");
    if (sid) {
      if (MINI) post("/body_event", { type: "mini_live", text: sid }).catch(() => {});  // ร่างเหมาเป็นคนพูด
      else speakLive(sid);
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      reply += dec.decode(value, { stream: true });
      // เดแม็กแก้คำที่หลุดเป็นภาษาจีน: ใช้ข้อความฉบับแก้แทนของเดิม
      if (reply.includes("REPLACE")) reply = reply.split("REPLACE").pop();
      bot.classList.remove("thinking");
      bot.innerHTML = render(reply);
      log.scrollTop = log.scrollHeight;
    }
  } catch (e) {
    reply += "\n[เชื่อมต่อ DeskMate ไม่ได้ — ลองปิดแล้วเปิดแอปใหม่]";
    bot.innerHTML = render(reply);
  }
  send.disabled = false;
  statusEl.textContent = "พร้อมคุย";
  if (!intro && !/^\[/.test(reply.trim()) && !reply.includes("[เชื่อมต่อ DeskMate ไม่ได้")) attachRate(bot, text, reply);
  fetch("/history").then(r => r.json()).then(h => { histKey = keyOf(h); }).catch(() => {});  // จำว่าเห็นข้อความนี้แล้ว
  const said = reply.replace(/^🔎[^\n]*\n+/, "");  // พูดคำตอบ (ข้ามบรรทัด "ค้นเน็ต: ...")
  // กล่องแชทข้างร่าง: ให้ร่างเป็นคนพูด ปากกับสีหน้าจะได้ขยับตาม
  // (sid = พูดแบบสายพานไปแล้ว ไม่ต้องพูดซ้ำ ร่างแค่ทำหน้าตามอารมณ์)
  if (MINI) post("/body_event", { type: sid ? "mini_reply_live" : "mini_reply", text: said }).catch(() => {});
  else if (!sid) speak(said);
  input.focus();
}

function autosize() {
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}

document.getElementById("form").addEventListener("submit", e => { e.preventDefault(); sendMessage(); });
// 🔌 เพิ่งสลับชิป (#intro): รอแชทของชิปนี้ขึ้นก่อน แล้วให้ตัวละครแนะนำตัว
if (location.hash === "#intro") {
  history.replaceState(null, "", location.pathname + location.search);
  setTimeout(() => sendMessage(true), 1200);
}

input.addEventListener("input", autosize);
input.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendMessage(); }
});
