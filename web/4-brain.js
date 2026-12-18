// ----- 🧩 เลือกสมอง -----
const ICON = { local: icon("laptop"), cloud: icon("cloud"), claude: icon("spark") };
const post = (url, data) => fetch(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}),
}).then(r => r.json());

async function loadBrains() {
  const d = await fetch("/brains").then(r => r.json());
  let account;
  try {
    account = await fetch("/chatgpt/status").then(r => r.json());
    const ready = account.status === "connected" && account.sharing;
    document.getElementById("chatgptLogin").hidden = ready || account.status === "connecting" || account.status === "unavailable";
    document.getElementById("chatgptLogout").hidden = account.status !== "connected";
    document.getElementById("chatgptStatus").textContent = ready ? "เชื่อมบัญชีแล้ว" + (account.name ? " · " + account.name : "") + " · ใช้แพ็กเกจ ChatGPT"
      : account.status === "connecting" ? "กำลังรอลงชื่อเข้าใช้ในเบราว์เซอร์…"
      : account.status === "unavailable" ? "ตัวเชื่อม ChatGPT ยังไม่พร้อม"
      : account.error ? "เชื่อมไม่สำเร็จ ลองลงชื่อเข้าใช้อีกครั้ง"
      : account.status === "connected" ? "ลงชื่อเข้าใช้แล้ว แต่ยังไม่ได้อนุญาตใช้แพ็กเกจ"
      : "ลงชื่อเข้าใช้และอนุญาตใช้แพ็กเกจก่อนเลือกสมอง";
    if (ready) {
      const response = await fetch("/chatgpt/models");
      if (response.ok) {
        const models = await response.json();
        d.brains.push(...models.map(m => ({id: "chatgpt:" + m.slug, label: m.displayName + " (บัญชีที่เชื่อม)", kind: "cloud", note: "ใช้แพ็กเกจ ChatGPT · ข้อความ"})));
      } else {
        document.getElementById("chatgptStatus").textContent = "เชื่อมบัญชีแล้ว แต่โหลดรายชื่อสมองไม่ได้ ลองใหม่อีกครั้ง";
      }
    }
    if (account.status === "connecting") setTimeout(() => { if (document.body.classList.contains("model-open")) loadBrains(); }, 3000);
  } catch { document.getElementById("chatgptStatus").textContent = "ตรวจการเชื่อมต่อไม่ได้"; }
  // แพ็กเกจรายเดือน (Claude Code / Codex): ซ่อนสมองจนกว่าจะกดใช้ · กล่องโชว์เสมอพร้อมบอกเงื่อนไข (18 ธ.ค. โอมขอ)
  // วิธีทำทีละขั้น (เช็กกับเว็บทางการ 18 ธ.ค.: claude.ai/install.ps1 · winget OpenAI.Codex)
  const PLAN = {
    claudecode: { name: "Claude", app: "Claude Code", need: "ต้องมีแพ็กเกจ Claude Pro หรือ Max ขึ้นไป (แบบฟรีใช้ไม่ได้) + ติดตั้ง Claude Code",
      install: "irm https://claude.ai/install.ps1 | iex", run: "claude",
      login: "เลือกล็อกอินด้วยบัญชี Claude แล้วกดอนุญาตในหน้าเว็บที่เด้งขึ้นมา" },
    codex: { name: "ChatGPT", app: "Codex", need: "ต้องมีแพ็กเกจ ChatGPT แบบเสียเงิน (เช่น Plus) + ติดตั้ง Codex",
      install: "winget install --id OpenAI.Codex --source winget", run: "codex",
      login: "เลือก Sign in with ChatGPT แล้วล็อกอินในหน้าเว็บที่เด้งขึ้นมา" },
  };
  const howTo = (k, i) => i.installed && i.logged_in ? "" : `
      <details style="margin-top:4px"><summary class="muted" style="cursor:pointer">วิธีทำทีละขั้น</summary>
        <ol class="muted" style="margin:6px 0;padding-left:20px;line-height:1.7">
          ${i.installed ? "" : `<li>กดปุ่ม Start พิมพ์ <b>PowerShell</b> แล้วเปิด</li>
          <li>วางคำสั่งนี้แล้วกด Enter รอจนเสร็จ (บางทีไม่มีแถบโหลด รอสักพัก)<br>
            <code style="user-select:all">${PLAN[k].install}</code> <button type="button" class="ghost" data-copy="${esc(PLAN[k].install)}">คัดลอก</button></li>
          <li>ปิด PowerShell แล้วเปิดใหม่</li>`}
          <li>พิมพ์ <code>${PLAN[k].run}</code> แล้วกด Enter · ${PLAN[k].login}</li>
          <li>กลับมาที่นี่ กด "ตรวจอีกครั้ง" แล้วกด "ใช้"</li>
        </ol>
      </details>`;
  const links = Object.entries(d.links || {});
  document.getElementById("planLinks").hidden = !links.length;
  document.getElementById("planLinkList").innerHTML = links.map(([k, i]) => {
    const st = !i.installed ? `ยังไม่มี ${PLAN[k].app} ในเครื่องนี้`
      : i.on ? (i.logged_in ? "ใช้อยู่" : `ล็อกอินหลุด เปิด ${PLAN[k].app} แล้วล็อกอินใหม่`)
      : (i.logged_in ? "ล็อกอินแล้ว กดใช้ได้เลย" : `ยังไม่ได้ล็อกอิน ${PLAN[k].app}`);
    return `
    <div style="display:flex;align-items:flex-start;gap:10px;margin:8px 0">
      <span style="flex:1"><b>${PLAN[k].name}</b> <small class="muted">· ${st}</small><br><small class="muted">${PLAN[k].need}</small>${howTo(k, i)}</span>
      ${i.installed ? `<button type="button" class="${i.on ? "ghost" : ""}" data-link="${k}" data-on="${i.on ? "" : "1"}">${i.on ? "เลิกใช้" : "ใช้"}</button>` : ""}
    </div>`;
  }).join("");
  document.getElementById("brainName").textContent = d.current_label;
  document.getElementById("brainName2").textContent = "ตอนนี้: " + d.current_label;
  document.getElementById("brainList").innerHTML = d.brains.map(b => `
    <div class="brain ${b.id === d.current ? "on" : ""}" data-id="${esc(b.id)}">
      <span class="tag">${ICON[b.kind] || icon("brain")}</span>
      <span><b>${esc(b.label)}</b><small>${esc(b.note)}${b.id.startsWith("claude:") && !d.has_key ? " · ต้องใส่รหัสก่อน" : ""}</small></span>
    </div>`).join("");
  document.getElementById("keyStatus").textContent = d.has_key ? "ใส่กุญแจแล้ว (วางอันใหม่แล้วกดบันทึกเพื่อเปลี่ยน)" : "ยังไม่ได้ใส่กุญแจ";
  document.getElementById("delKey").hidden = !d.has_key;
  document.getElementById("transBrain").innerHTML = d.brains.filter(b => !b.id.startsWith("chatgpt:")).map(b =>
    `<option value="${esc(b.id)}" ${b.id === d.translate_brain ? "selected" : ""}>${esc(b.label)}</option>`).join("");
  const pet = await fetch("/pet").then(r => r.json());
  document.getElementById("noGodot").hidden = pet.godot;
  const SIZES = [[0.5, "เล็กมาก"], [0.65, "เล็ก"], [0.8, "กลาง"], [1, "ใหญ่ (เดิม)"]];
  const size = Number(pet.size || 1);
  document.getElementById("sizeList").innerHTML = SIZES.map(([v, l]) =>
    `<button type="button" class="${Math.abs(v - size) < 0.01 ? "" : "ghost"}" data-size="${v}">${l}</button>`).join("");
  const p = Object.entries(d.pulling || {}).map(([n, s]) => `${n}: ${s}`).join(" · ");
  document.getElementById("pullStatus").textContent = p;
  return d;
}
function openModel() { closeSet(); document.body.classList.add("model-open"); loadBrains(); loadVoices(); }
function closeModel() { document.body.classList.remove("model-open"); input.focus(); }
document.getElementById("brainPick").addEventListener("click", openModel);
document.getElementById("closeModel").addEventListener("click", closeModel);
document.getElementById("chatgptLogin").addEventListener("click", async () => {
  await post("/chatgpt/login", {});
  loadBrains();
});
document.getElementById("chatgptLogout").addEventListener("click", async () => {
  if (!confirm("ยกเลิกการเชื่อมบัญชี ChatGPT นี้ไหม?")) return;
  const result = await post("/chatgpt/logout", {});
  if (!result.ok) alert("ยกเลิกการเชื่อมไม่สำเร็จ ตรวจสอบการเชื่อมต่อแล้วลองอีกครั้ง");
  loadBrains();
});
document.getElementById("planRecheck").addEventListener("click", async () => {
  document.getElementById("planLinkMsg").textContent = "";
  await loadBrains();
  document.getElementById("planLinkMsg").textContent = "ตรวจแล้ว ✓";
});
document.getElementById("planLinkList").addEventListener("click", async e => {
  const cp = e.target.closest("button[data-copy]");
  if (cp) {
    try { await navigator.clipboard.writeText(cp.dataset.copy); cp.textContent = "คัดลอกแล้ว ✓"; }
    catch { cp.textContent = "คัดลอกไม่ได้ ลากคลุมแล้ว Ctrl+C"; }
    return;
  }
  const btn = e.target.closest("button[data-link]");
  if (!btn) return;
  const r = await post("/brains/link", { kind: btn.dataset.link, on: !!btn.dataset.on });
  document.getElementById("planLinkMsg").textContent = r.msg || "";
  loadBrains();
  loadFeatures();
});
document.getElementById("brainList").addEventListener("click", async e => {
  const el = e.target.closest(".brain");
  if (!el) return;
  await post("/brains", { id: el.dataset.id });
  loadBrains();
  loadFeatures();  // เปลี่ยนสมองแล้ว งานดูจออาจล็อก/ปลดล็อก
  checkEngine(false);  // เลือกสมองในตัวที่ยังไม่ได้โหลด: โชว์แถบโหลด
});
// ----- เลือกเสียง -----
async function loadVoices() {
  const v = await fetch("/voice").then(r => r.json());
  const e = v.eleven;
  document.getElementById("elevenState").textContent = "· " + e.status;
  document.getElementById("elevenVoice").value = e.voice_id;
  document.getElementById("elevenKey").placeholder = e.has_key ? "มีรหัสแล้ว (ใส่ใหม่เพื่อเปลี่ยน)" : "รหัส API ของ ElevenLabs";
  document.getElementById("elevenModel").innerHTML = e.models.map(m =>
    `<option value="${esc(m.id)}" ${m.id === e.model ? "selected" : ""}>${esc(m.label)}</option>`).join("");
  document.getElementById("voicePick").innerHTML = v.voices.map(x =>
    `<option value="${esc(x.id)}" ${x.id === v.voice ? "selected" : ""}>${esc(x.label)}</option>`).join("");
}
document.getElementById("goModel").addEventListener("click", openModel);
async function testVoice() {
  // เล่นเสียงตัวอย่าง และบอกตรง ๆ ถ้าเสียงที่เลือกใช้ไม่ได้ (แอปจะใช้เสียงภัทรแทน)
  const pick = document.getElementById("voicePick");
  const status = document.getElementById("voiceStatus");
  const name = pick.options[pick.selectedIndex].text.split(" (")[0];
  status.textContent = `กำลังทำเสียง${name}...`;
  try {
    const r = await fetch("/speak", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: `สวัสดีค่ะ เรา${NAME} เสียงนี้เป็นยังไงบ้างคะ`, voice: pick.value }) });
    if (r.status !== 200) { status.textContent = "ทำเสียงไม่ได้ ลองใหม่อีกครั้ง"; return; }
    const used = r.headers.get("X-Voice-Used") || pick.value;
    const usedName = ([...pick.options].find(o => o.value === used)?.text || used).split(" (")[0];
    status.textContent = used !== pick.value
      ? `เสียง${name}ใช้ไม่ได้ตอนนี้ (บริการไม่ตอบ) เลยใช้เสียง${usedName}แทนไปก่อน ${NAME}จะลองเสียง${name}ใหม่ทุกครั้งที่พูด`
      : `ตอนนี้ใช้เสียง${name}`;
    if (audio) audio.pause();
    audio = new Audio(URL.createObjectURL(await r.blob()));
    audio.play();
  } catch { status.textContent = "ทำเสียงไม่ได้ ลองใหม่อีกครั้ง"; }
}
document.getElementById("voicePick").addEventListener("change", async e => {
  await post("/voice_name", { voice: e.target.value });
  testVoice();
});
document.getElementById("voiceTest").addEventListener("click", testVoice);
async function saveEleven(del) {
  const box = document.getElementById("elevenKey");
  const body = { voice_id: document.getElementById("elevenVoice").value, model: document.getElementById("elevenModel").value };
  if (del) body.key = "";
  else if (box.value.trim()) body.key = box.value.trim();  // ช่องว่าง = ใช้รหัสเดิม
  box.value = "";
  const r = await post("/voice/eleven", body);
  document.getElementById("elevenState").textContent = "· " + r.status;
  loadVoices();
}
document.getElementById("elevenSave").addEventListener("click", () => saveEleven(false));
document.getElementById("elevenDel").addEventListener("click", () => { if (confirm("ลบรหัส ElevenLabs ออกจากเครื่องนี้ไหม?")) saveEleven(true); });
document.getElementById("transBrain").addEventListener("change", e => post("/translate_brain", { id: e.target.value }));
document.getElementById("sizeList").addEventListener("click", async e => {
  const btn = e.target.closest("button[data-size]");
  if (!btn) return;
  await post("/body_size", { size: Number(btn.dataset.size) });
  loadBrains();
  setTimeout(syncPet, 2500);
});
document.getElementById("saveKey").addEventListener("click", async () => {
  const box = document.getElementById("keyInput");
  if (!box.value.trim()) { document.getElementById("keyStatus").textContent = "วางกุญแจก่อนแล้วค่อยกดบันทึก"; return; }
  await post("/brains/key", { key: box.value });
  box.value = "";  // ไม่โชว์กุญแจค้างไว้บนจอ
  loadBrains();
});
document.getElementById("delKey").addEventListener("click", async () => {
  if (!confirm("ลบกุญแจ API ออกจากเครื่องนี้ไหม?")) return;
  await post("/brains/key", { key: "" });
  loadBrains();
});
document.getElementById("pullBtn").addEventListener("click", async () => {
  const box = document.getElementById("pullInput");
  if (!box.value.trim()) return;
  await post("/brains/pull", { name: box.value.trim() });
  box.value = "";
  const timer = setInterval(async () => {
    const d = await loadBrains();
    if (!Object.values(d.pulling || {}).some(s => s.startsWith("กำลัง"))) clearInterval(timer);
  }, 2000);
});

loadBrains();  // โชว์ชื่อสมองที่ใช้อยู่บนหัวแอป

// ----- 🧠 สมองในตัว: เปิดครั้งแรกโหลดสมองเอง แล้วโชว์ความคืบหน้า -----
const engineBar = document.getElementById("engineBar");
let engineTimer = null;
const gb = n => (n / 1e9).toFixed(2) + " GB";
async function checkEngine(start) {
  let s;
  try { s = await fetch("/engine").then(r => r.json()); } catch { return; }
  if (s.ready || !s.needed) {
    if (!engineBar.hidden) { engineBar.hidden = true; loadBrains(); }
    clearInterval(engineTimer); engineTimer = null;
    return;
  }
  if (!s.engine) {  // ตัวรันสมองหายไป (ไม่ได้มากับชุดแจก) โหลดไฟล์สมองไปก็ใช้ไม่ได้
    engineBar.hidden = false;
    document.getElementById("engineText").textContent = "ไม่เจอโฟลเดอร์ engine ข้าง Demak.exe ลองติดตั้ง DeskMate ใหม่";
    return;
  }
  if (start && !s.downloading && !s.error) { s = await post("/engine/download"); }
  engineBar.hidden = false;
  // ยังไม่ได้เริ่มโหลด: ถามก่อน (ไม่โหลดเอง)
  const ask = !s.downloading && !s.error && !s.total;
  document.getElementById("engineAsk").hidden = !ask;
  document.getElementById("engineProg").hidden = ask;
  if (ask) {
    if (s.size) document.getElementById("engineAskSize").textContent = "ประมาณ " + s.size;
    const low = s.ram_gb && s.ram_gb < 8;
    const ram = document.getElementById("engineRam");
    ram.textContent = s.ram_gb ? (low
      ? `เครื่องนี้มีแรม ${s.ram_gb} GB น้อยเกินไปสำหรับสมองในตัว (ควรมี 8 GB ขึ้นไป) แนะนำใช้ Claude / ChatGPT แทน`
      : `เครื่องนี้มีแรม ${s.ram_gb} GB พอใช้สมองในตัวได้`) : "";
    ram.style.color = low ? "var(--danger, #ff8a80)" : "";
    clearInterval(engineTimer); engineTimer = null;
    return;
  }
  const pct = s.total ? Math.floor(s.done * 100 / s.total) : 0;
  document.getElementById("engineFill").style.width = pct + "%";
  // ขนาดตามสมองที่กำลังโหลด (4B ~3.4 GB, 9B ~6.6 GB) ไม่เขียนตายตัว
  document.getElementById("engineSize").textContent = s.size ? `${s.label.replace(/ \(.*\)$/, "")} ประมาณ ${s.size} · ` : "";
  document.getElementById("engineText").textContent = s.error
    ? s.error
    : (s.total ? `${pct}% (${gb(s.done)} จาก ${gb(s.total)})` : "กำลังเริ่ม…");
  document.getElementById("engineRetry").hidden = !s.error;
  if (!engineTimer) engineTimer = setInterval(() => checkEngine(false), 1000);
}
document.getElementById("engineRetry").addEventListener("click", async () => {
  await post("/engine/download");
  checkEngine(false);
});
document.getElementById("engineGet").addEventListener("click", () => checkEngine(true));
document.getElementById("engineCloud").addEventListener("click", openModel);
checkEngine(false);  // เปิดแอป: ยังไม่มีสมอง = ถาม ไม่โหลดเอง

