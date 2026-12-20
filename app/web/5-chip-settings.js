// ----- 🔌 ชิปหลัก -----
const chipText = document.getElementById("chipText");
const chipStatus = document.getElementById("chipStatus");
async function openChip() {
  closeSet();
  document.body.classList.add("chip-open");
  chipStatus.textContent = "";
  const c = await fetch("/chip").then(r => r.json());
  chipText.value = c.text;
  document.getElementById("chipSees").textContent = c.sees;
  loadRateList();
  loadChips();
}
// 🔌 ชิปของฉัน: กดชิป = สลับ (เปิดหน้าใหม่ให้ชื่อเปลี่ยนทั้งแอป แล้วให้ตัวละครแนะนำตัว)
async function loadChips() {
  const d = await fetch("/chips").then(r => r.json());
  document.getElementById("chipMenuList").innerHTML = d.chips.map(c => `
    <div class="brain ${c.active ? "on" : ""}" data-chip="${esc(c.id)}" data-name="${esc(c.name)}">
      <span class="tag">${icon("plug")}</span>
      <span><b>${esc(c.name)}</b><small>${c.active ? "ใส่อยู่ · " : ""}${esc(c.role || "ยังไม่ได้บอกว่าเป็นอะไร")}</small></span>
    </div>`).join("");
  document.getElementById("chipList").innerHTML = d.chips.map(c => `
    <div class="brain ${c.active ? "on" : ""}" data-chip="${esc(c.id)}" data-name="${esc(c.name)}">
      <span class="tag">${icon("plug")}</span>
      <span style="flex:1"><b>${esc(c.name)}</b><small>${c.active ? "ใส่อยู่ · " : ""}${esc(c.role || "ยังไม่ได้บอกว่าเป็นอะไร")}</small></span>
      ${c.active ? "" : `<button type="button" class="ghost" data-del="${esc(c.id)}" title="ลบชิปนี้" style="padding:4px 9px">ลบ</button>`}
    </div>`).join("");
}
// ปุ่ม 🔌 บนหัวแอป: กดแล้วเห็นรายการชิป กดชิปเพื่อสลับได้เลย
const chipMenu = document.getElementById("chipMenu");
document.getElementById("chipPick").addEventListener("click", async e => {
  e.stopPropagation();
  if (!chipMenu.hidden) { chipMenu.hidden = true; return; }
  const r = e.currentTarget.getBoundingClientRect();  // อ่านก่อนรอ (หลังรอแล้ว currentTarget ว่าง)
  await loadChips();
  chipMenu.hidden = false;
  // วางเมนูใต้ปุ่ม 🔌 (ไม่ให้ล้นขอบจอ)
  const w = chipMenu.offsetWidth;
  chipMenu.style.top = r.bottom + 8 + "px";
  chipMenu.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + "px";
});
document.addEventListener("click", e => { if (!chipMenu.hidden && !chipMenu.contains(e.target)) chipMenu.hidden = true; });
// กล่องเล็กข้างร่าง (19 ธ.ค. โอมขอปุ่มชิปในกล่องเล็ก): สร้าง/แก้ชิป ไปทำในแอปเต็ม (กล่องเล็กแคบเกินไป)
document.getElementById("chipMenuMore").addEventListener("click", () => {
  chipMenu.hidden = true;
  if (MINI) post("/main/show"); else openChip();
});
document.getElementById("chipMenuList").addEventListener("click", e => chipClick(e));
document.getElementById("chipList").addEventListener("click", e => chipClick(e));
async function chipClick(e) {
  const del = e.target.closest("button[data-del]");
  const row = e.target.closest("[data-chip]");
  if (!row) return;
  if (del) {
    if (!confirm(`ลบชิป "${row.dataset.name}" ไหม? (แชทของชิปนี้หายด้วย แต่ยังเก็บสำรองไว้ในโฟลเดอร์ backups)`)) return;
    const r = await post("/chips/delete", { id: del.dataset.del });
    if (!r.ok) alert(r.error);
    loadChips();
    return;
  }
  if (row.classList.contains("on")) return;
  if (!confirm(`สลับไปใช้ชิป "${row.dataset.name}" ไหม?\nแชทตอนนี้เก็บไว้กับชิปเดิม สลับกลับมาก็ยังอยู่`)) return;
  const r = await post("/chips/switch", { id: row.dataset.chip, from: MINI ? "mini" : "main" });
  if (!r.ok) { alert(r.error); return; }
  location.hash = "intro"; location.reload();  // เปิดหน้าใหม่: ชื่อทั้งแอปเปลี่ยน แล้วแนะนำตัว (#intro ไม่กวนที่อยู่หน้า)
}
document.getElementById("newChipBtn").addEventListener("click", async () => {
  const st = document.getElementById("newChipStatus");
  const r = await post("/chips/create", { name: document.getElementById("newChipName").value, role: document.getElementById("newChipRole").value });
  if (!r.ok) { st.textContent = r.error; return; }
  st.textContent = "สร้างแล้ว กดชิปในรายการเพื่อสลับ";
  document.getElementById("newChipName").value = document.getElementById("newChipRole").value = "";
  loadChips();
});
async function loadRateList() {
  const list = await fetch("/feedback").then(r => r.json());
  const box = document.getElementById("rateList");
  box.innerHTML = list.length
    ? list.slice().reverse().map((f, i) => `<div class="note">${f.good ? "ถูกใจ" : "ไม่ถูกใจ"} · ${esc(f.answer.slice(0, 120))}${f.answer.length > 120 ? "…" : ""}`
      + `<small>ถาม: ${esc(f.question.slice(0, 80))}${f.why ? " · เหตุผล: " + esc(f.why) : ""} · ${esc(f.time)}</small>`
      + `<button type="button" data-i="${list.length - 1 - i}" title="ลืมคะแนนนี้">×</button></div>`).join("")
    : `<p class="muted">ยังไม่มีคะแนน กดให้คะแนน ใต้คำตอบในแชทได้เลย</p>`;
  box.onclick = async e => {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    const f = list[+b.dataset.i];
    await rateAnswer(f.question, f.answer, null);
    loadRateList();
    loadHistory();
  };
}
function closeChip() { document.body.classList.remove("chip-open"); input.focus(); }
document.getElementById("chipBtn").addEventListener("click", openChip);
document.getElementById("closeChip").addEventListener("click", closeChip);
document.getElementById("saveChip").addEventListener("click", async () => {
  const r = await fetch("/chip", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: chipText.value }),
  }).then(r => r.json());
  if (r.ok) document.getElementById("chipSees").textContent = r.sees;
  chipStatus.textContent = r.ok ? `บันทึกแล้ว (${r.name} จะใช้ชิปนี้ตั้งแต่ข้อความถัดไป)` : r.error;
});
document.getElementById("backupBtn").addEventListener("click", async () => {
  const s = document.getElementById("backupStatus");
  s.textContent = "กำลังสำรอง…";
  const r = await fetch("/backup", { method: "POST" }).then(r => r.json());
  s.textContent = `สำรองแล้ว: ${r.file} (อยู่ในโฟลเดอร์ backups ที่เพิ่งเปิดขึ้นมา)`;
});

// ----- สมองที่ 2 -----
const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

async function loadBrain() {
  const d = await fetch("/notes").then(r => r.json());
  document.getElementById("notesTitle").textContent = `โน้ต (${d.notes})`;
  document.getElementById("notesList").innerHTML = d.items.length
    ? d.items.map(n => `<div class="note">${esc(n.text)}<small>${n.date}</small>`
        + `<button data-id="${n.id}" title="ลบโน้ตนี้">×</button></div>`).join("")
    : `<p class="muted">ยังไม่มีโน้ต</p>`;
  document.getElementById("filesList").innerHTML = d.files.length
    ? d.files.map(f => `<div class="file">${icon("file")} ${esc(f)}</div>`).join("")
    : `<p class="muted">ยังไม่มีไฟล์</p>`;
}

function openBrain() { document.body.classList.add("brain-open"); loadBrain(); }
function closeBrain() { document.body.classList.remove("brain-open"); input.focus(); }
document.getElementById("brainBtn").addEventListener("click", openBrain);
document.getElementById("closeBrain").addEventListener("click", closeBrain);
// ----- ⚙️ หน้าตั้งค่า -----
function openSet() { document.body.classList.add("set-open"); loadFeatures(); syncPet(); syncVoice(); loadUsage(); }
// 📊 มิเตอร์โทเคน (รุ่น 1.3): วันนี้ใช้สมองไหนไปเท่าไร · ตัวเลขจาก /usage (นับที่ด่านกลาง brains.stream)
let usageRange = "today";
const fmtTok = n => n >= 1e6 ? (n / 1e6).toFixed(1) + " ล้าน" : n >= 1000 ? (n / 1000).toFixed(1) + " พัน" : String(n);
async function loadUsage() {
  let u;
  try { u = await fetch("/usage/limits").then(r => r.json()); } catch { return; }
  paintUsage(u, usageRange);
  const rows = u[usageRange] || [];
  document.getElementById("usageWhen").textContent = usageRange === "today" ? "วันนี้" : "7 วันล่าสุด";
  document.getElementById("usageWeek").textContent = usageRange === "today" ? "ดู 7 วัน" : "ดูวันนี้";
  const total = rows.filter(r => !r.free).reduce((a, r) => a + r.in + r.out, 0);
  document.getElementById("usageBox").innerHTML = rows.length ? rows.map(r => `
    <div class="row"><span class="tx">${esc(r.label)}
      <small>${r.n} ครั้ง · ส่งไป ${fmtTok(r.in)} · ตอบกลับ ${fmtTok(r.out)} โทเคน${r.estimated ? " (ประมาณ)" : ""}${r.free ? " · ฟรี" : ""}</small></span></div>`).join("")
    + (total ? `<div class="row"><span class="tx"><b>รวมสมองออนไลน์ ${fmtTok(total)} โทเคน</b></span></div>` : "")
    : `<div class="row"><span class="tx"><small>${usageRange === "today" ? "ยังไม่ได้ใช้สมองวันนี้" : "ยังไม่ได้ใช้สมองใน 7 วันนี้"}</small></span></div>`;
}
document.getElementById("usageWeek").addEventListener("click", () => { usageRange = usageRange === "today" ? "week" : "today"; loadUsage(); });
function closeSet() { document.body.classList.remove("set-open"); }
document.getElementById("setBtn").addEventListener("click", openSet);
document.getElementById("closeSet").addEventListener("click", () => { closeSet(); input.focus(); });
// 🎓 สมุดฝึก: บทคุยไว้ฝึกสมองเล็กของตัวละคร (ร่างจากสมองในเครื่องเท่านั้น)
const trainUser = document.getElementById("trainUser"), trainTaem = document.getElementById("trainTaem");
const trainStatus = document.getElementById("trainStatus");
let trainFrom = "owner", trainPicked = "";
async function loadTrain() {
  const d = await fetch("/train").then(r => r.json());
  document.getElementById("trainCount").textContent = d.items.length;
  document.getElementById("trainIdeas").innerHTML = d.ideas.map(s => `<button type="button">${esc(s)}</button>`).join("");
  const box = document.getElementById("trainList");
  box.innerHTML = d.items.length
    ? d.items.map((it, i) => ({ it, i })).reverse().map(({ it, i }) => `<div class="note">${icon("person")} ${esc(it.user)}\n${icon("bubble")} ${esc(it.taem)}`
      + `<small>${it.from === "local" ? "สมองในเครื่องเสนอ" : "เขียนเอง"} · ${esc(it.at)}</small>`
      + `<button type="button" data-i="${i}" title="ลบคู่นี้">×</button></div>`).join("")
    : `<p class="muted">ยังไม่มี ลองพิมพ์คู่แรกดู</p>`;
}
function openTrain() { closeSet(); document.body.classList.add("train-open"); trainStatus.textContent = ""; loadTrain(); }
function closeTrain() { document.body.classList.remove("train-open"); }
document.getElementById("trainBtn").addEventListener("click", openTrain);
document.getElementById("closeTrain").addEventListener("click", closeTrain);
document.getElementById("trainIdeas").addEventListener("click", e => {
  const b = e.target.closest("button"); if (b) { trainUser.value = b.textContent; trainTaem.focus(); }
});
document.getElementById("trainDraft").addEventListener("click", async () => {
  const user = trainUser.value.trim();
  if (!user) { trainStatus.textContent = "พิมพ์ข้อ 1 ก่อนนะ"; return; }
  const btn = document.getElementById("trainDraft"); btn.disabled = true;
  trainStatus.textContent = "สมองในเครื่องกำลังคิด… (ไม่ใช้ Claude Code หรือ Codex)";
  try {
    const r = await fetch("/train/drafts", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user }) }).then(r => r.json());
    if (r.error) throw new Error(r.error);
    document.getElementById("trainDrafts").innerHTML = r.drafts.map(d => `<button type="button" class="draft">${esc(d)}</button>`).join("");
    trainStatus.textContent = "กดเลือกแบบที่ชอบ แล้วแก้ได้ตามใจ";
  } catch (e) { trainStatus.textContent = e.message; }
  btn.disabled = false;
});
document.getElementById("trainDrafts").addEventListener("click", e => {
  const b = e.target.closest(".draft"); if (!b) return;
  trainTaem.value = trainPicked = b.textContent; trainFrom = "local"; trainTaem.focus();
});
document.getElementById("trainSave").addEventListener("click", async () => {
  const user = trainUser.value.trim(), taem = trainTaem.value.trim();
  if (!user || !taem) { trainStatus.textContent = "ต้องมีทั้งข้อ 1 และข้อ 2"; return; }
  // เลือกจากที่สมองเสนอแล้วแก้ = นับว่าเขียนเอง
  const from = trainFrom === "local" && taem === trainPicked ? "local" : "owner";
  const r = await fetch("/train/add", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user, taem, from }) }).then(r => r.json());
  if (r.error) { trainStatus.textContent = r.error; return; }
  trainUser.value = trainTaem.value = ""; trainFrom = "owner"; trainPicked = "";
  document.getElementById("trainDrafts").innerHTML = "";
  trainStatus.textContent = `เก็บแล้ว (${r.count} คู่)`; loadTrain(); trainUser.focus();
});
document.getElementById("trainList").addEventListener("click", async e => {
  const b = e.target.closest("button[data-i]"); if (!b) return;
  await fetch("/train/delete", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ index: +b.dataset.i }) });
  loadTrain();
});
const closeAll = () => { closeTrain(); closeBrain(); closeChip(); closeModel(); closeSet(); document.body.classList.remove("plus-open"); };
document.getElementById("shade").addEventListener("click", closeAll);
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (MINI) post("/mini", { show: false }); else closeAll();
});
// ----- 💬 ปุ่มบนกล่องแชทข้างร่าง -----
document.getElementById("hideMini").addEventListener("click", () => post("/mini", { show: false }));
document.getElementById("fullBtn").addEventListener("click", () => post("/main/show"));
if (MINI) setInterval(syncVoice, 4000);

document.getElementById("addForm").addEventListener("submit", async e => {
  e.preventDefault();
  const box = document.getElementById("noteInput");
  const text = box.value.trim();
  if (!text) return;
  await fetch("/notes/add", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
  box.value = "";
  loadBrain();
});

document.getElementById("notesList").addEventListener("click", async e => {
  const id = e.target.dataset?.id;
  if (!id || !confirm("ลบโน้ตนี้ไหม?")) return;
  await fetch("/notes/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: Number(id) }) });
  loadBrain();
});

document.getElementById("openFolder").addEventListener("click", () => fetch("/notes/open-folder", { method: "POST" }));

document.getElementById("reset").addEventListener("click", async () => {
  if (!confirm(`ล้างบทสนทนาทั้งหมดไหม? (โน้ตในสมองที่ 2 ยังอยู่)`)) return;
  await fetch("/reset", { method: "POST" });
  histKey = keyOf([]);
  showEmpty();
});

loadFeatures().then(loadHistory);
setInterval(syncHistory, 3000);
setInterval(syncScope, 3000);
syncScope();
document.getElementById("scopeMini").addEventListener("click", () => setScope(!scopeOn));
