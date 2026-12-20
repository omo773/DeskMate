// ----- 🧩 เลือกสมอง -----
const ICON = { local: icon("laptop"), cloud: icon("cloud"), claude: icon("spark"), gemini: icon("spark") };
const post = (url, data) => fetch(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}),
}).then(r => r.json());

const brainList = document.getElementById("brainList");
const providers = brainList.querySelectorAll("[data-group]");
let lastBrain;

// สร้างช่องเพียงครั้งเดียว เพื่อให้พิมพ์ต่อได้ระหว่างตรวจบัญชีหรือโหลด Ollama
function setupKeyBox(box, name, url) {
  const provider = box.dataset.key;
  box.innerHTML = `
    <p class="muted"><a href="${url}" target="_blank" rel="noopener noreferrer">สร้างกุญแจ ${name} API</a> แล้วคัดลอกมาวางที่นี่ เก็บไว้ในเครื่องนี้เท่านั้น อย่าส่งให้ใคร</p>
    <div class="addnote">
      <input type="password" aria-label="กุญแจ ${name} API" placeholder="วางกุญแจ API" autocomplete="off" spellcheck="false">
      <button type="button">บันทึก</button>
    </div>
    <div class="brain-actions"><small role="status" class="muted"></small>
      <button type="button" class="ghost" hidden>ลบกุญแจ</button>
    </div>`;
  const input = box.querySelector("input");
  const [save, remove] = box.querySelectorAll("button");
  const status = box.querySelector("[role=status]");
  async function update(del) {
    if (del && !confirm(`ลบกุญแจ ${name} API ออกจากเครื่องนี้ไหม?`)) return;
    const key = del ? "" : input.value.trim();
    if (!del && !key) {
      status.textContent = "วางกุญแจก่อนกดบันทึก";
      input.focus();
      return;
    }
    input.value = "";
    save.disabled = remove.disabled = true;
    try {
      const result = await post("/brains/key", { provider, key });
      if (result.keys?.[provider] !== !del) throw new Error();
      showKeyState(box, !del);
      loadFeatures();
      await loadBrains();
    } catch {
      status.textContent = "ตรวจสถานะกุญแจไม่ได้ ลองอีกครั้ง";
    } finally {
      save.disabled = remove.disabled = false;
    }
  }
  save.onclick = () => update(false);
  remove.onclick = () => update(true);
}
function showKeyState(box, saved) {
  box.querySelector("[role=status]").textContent = saved ? "บันทึกกุญแจแล้ว" : "ยังไม่ได้ใส่กุญแจ";
  box.querySelector(".ghost").hidden = !saved;
}
setupKeyBox(brainList.querySelector('[data-key="openai"]'), "OpenAI", "https://platform.openai.com/api-keys");
setupKeyBox(brainList.querySelector('[data-key="claude"]'), "Claude", "https://console.anthropic.com");
setupKeyBox(brainList.querySelector('[data-key="gemini"]'), "Gemini", "https://aistudio.google.com/apikey");

function renderProviders(d) {
  // หาไม่เจอในรายการ (เช่น ล็อกอินหลุด) → เดากลุ่มจากชนิด ให้ป้าย "กำลังใช้" ยังอยู่ (ตรงกับ brains.GROUPS · Codex ตรวจ 1.3.10)
  const kind = d.current.split(":")[0];
  const current = d.brains.find(b => b.id === d.current)?.group
    || ({builtin: "local", ollama: "local", claudecode: "claude", codex: "chatgpt", geminicli: "gemini", antigravity: "gemini"})[kind] || kind;
  for (const section of providers) {
    const group = section.dataset.group;
    const brains = d.brains.filter(b => b.group === group);
    const active = group === current;
    section.classList.toggle("current", active);
    if (lastBrain !== d.current) section.open = active;
    section.querySelector("summary small").textContent = active ? "กำลังใช้"
      : brains.length ? brains.length + " รุ่น" : "ยังไม่ได้ตั้งค่า";
    section.querySelector(".brain-options").innerHTML = brains.map(b => `
      <button type="button" class="brain ${b.id === d.current ? "on" : ""}" data-id="${escHtml(b.id)}" aria-pressed="${b.id === d.current}">
        <span class="tag">${ICON[b.kind] || icon("brain")}</span>
        <span><b>${escHtml(b.label)}</b><small>${escHtml(b.note)}</small></span>
      </button>`).join("");
    const box = section.querySelector("[data-key]");
    if (box) showKeyState(box, d.keys[box.dataset.key]);
  }
  lastBrain = d.current;
}

async function loadBrains() {
  const d = await fetch("/brains").then(r => r.json());
  // โชว์รายการก่อนเลย ไม่ต้องรอเช็กบัญชี ChatGPT (ช้า ~5 วิ) แล้วค่อยวาดใหม่ตอนเช็กเสร็จ
  renderGemLogin();
  document.getElementById("brainName").textContent = d.current_label;
  document.getElementById("currentBrain").textContent = "ตอนนี้: " + d.current_label;
  renderProviders(d);
  let account;
  try {
    account = await fetch("/chatgpt/status").then(r => r.json());
    const ready = account.status === "connected" && account.sharing;
    document.getElementById("chatgptLogin").hidden = ready || account.status === "connecting" || account.status === "unavailable";
    document.getElementById("chatgptLogout").hidden = account.status !== "connected";
    document.getElementById("chatgptStatus").textContent = ready ? "เชื่อมบัญชีแล้ว" + (account.name ? " · " + account.name : "") + " · ใช้แพ็กเกจของบัญชี ChatGPT"
      : account.status === "connecting" ? "กำลังรอลงชื่อเข้าใช้ในเบราว์เซอร์…"
      : account.status === "unavailable" ? "ยังเชื่อมบัญชี ChatGPT เพื่อใช้ Codex ไม่ได้"
      : account.error ? "เชื่อมไม่สำเร็จ ลองลงชื่อเข้าใช้อีกครั้ง"
      : account.status === "connected" ? "ลงชื่อเข้าใช้แล้ว แต่ยังไม่ได้อนุญาตใช้แพ็กเกจ"
      : "ลงชื่อเข้าใช้และอนุญาตใช้แพ็กเกจก่อนเลือกสมอง";
    if (ready) {
      const response = await fetch("/chatgpt/models");
      if (response.ok) {
        const models = await response.json();
        d.brains.push(...models.map(m => ({id: "chatgpt:" + m.slug, label: m.displayName + " (บัญชีที่เชื่อม)", kind: "cloud", group: "chatgpt", note: "ใช้แพ็กเกจของบัญชี ChatGPT · ข้อความ"})));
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
  for (const box of brainList.querySelectorAll("[data-plan]")) {
    const k = box.dataset.plan;
    const i = d.links?.[k];
    box.hidden = !i;
    if (!i) continue;
    const st = !i.installed ? `ยังไม่มี ${PLAN[k].app} ในเครื่องนี้`
      : i.on ? (i.logged_in ? "ใช้อยู่" : `ล็อกอินหลุด เปิด ${PLAN[k].app} แล้วล็อกอินใหม่`)
      : (i.logged_in ? "ล็อกอินแล้ว กดใช้ได้เลย" : `ยังไม่ได้ล็อกอิน ${PLAN[k].app}`);
    const expanded = box.querySelector("details")?.open;
    const message = box.querySelector("[role=status]")?.textContent || "";
    box.innerHTML = `
      <b>ใช้แพ็กเกจผ่าน ${PLAN[k].app}</b>
      <p class="muted">${st}</p>
      ${i.on && i.logged_in ? "" : `<p class="muted">${PLAN[k].need}</p>${howTo(k, i)}`}
      <div class="brain-actions">
        ${i.installed ? `<button type="button" class="${i.on ? "ghost" : "solid"}" data-link="${k}" data-on="${i.on ? "" : "1"}">${i.on ? "เลิกใช้" : "ใช้"}</button>` : ""}
        <button type="button" class="ghost" data-recheck>ตรวจอีกครั้ง</button>
      </div>
      <small class="muted" role="status"></small>`;
    if (expanded && box.querySelector("details")) box.querySelector("details").open = true;
    box.querySelector("[role=status]").textContent = message;
  }
  renderGemLogin();
  document.getElementById("brainName").textContent = d.current_label;
  document.getElementById("brainName2").textContent = "ตอนนี้: " + d.current_label;
  document.getElementById("currentBrain").textContent = "ตอนนี้: " + d.current_label;
  renderProviders(d);
  document.getElementById("transBrain").innerHTML = d.brains.filter(b => !b.id.startsWith("chatgpt:") && !b.id.startsWith("openai:")).map(b =>
    `<option value="${escHtml(b.id)}" ${b.id === d.translate_brain ? "selected" : ""}>${esc(b.label)}</option>`).join("");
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
// 🚀 1.3.9 Antigravity ด้วยบัญชี Google (ฟรี มีโควตารายสัปดาห์) — ดู antigravity.py
//   (1.3.5 เคยใช้ Gemini CLI แต่ Google ปิดสำหรับบัญชีส่วนตัวแล้ว: ถ้ายังมีล็อกอินเก่าค้าง มีปุ่มลบให้)
let gemPoll = 0;
async function renderGemLogin() {
  const box = document.getElementById("gemLogin");
  if (!box) return;
  let st = {};
  try { st = await fetch("/antigravity/status").then(r => r.json()); } catch { return; }
  const busy = st.state === "installing" || st.state === "login";
  box.innerHTML = `
    <b>ใช้ Antigravity ฟรีด้วยบัญชี Google</b>
    <p class="muted">${st.on && st.logged_in ? "เชื่อมแล้ว ใช้อยู่ ✓"
      : st.logged_in ? "ล็อกอินแล้ว กดใช้ได้เลย"
      : "ไม่ต้องใช้กุญแจ ล็อกอิน Gmail ส่วนตัวก็ใช้ได้ (ฟรี มีโควตารายสัปดาห์) · ครั้งแรกแอปจะโหลดตัวเชื่อมของ Google ให้ (~330 MB รอสักครู่)"}</p>
    <div class="brain-actions">
      ${st.logged_in
        ? `<button type="button" class="${st.on ? "ghost" : "solid"}" data-gem="${st.on ? "off" : "on"}">${st.on ? "เลิกใช้" : "ใช้"}</button>
           <button type="button" class="ghost" data-gem="logout">ออกจากบัญชี</button>`
        : `<button type="button" class="solid" data-gem="login" ${busy ? "disabled" : ""}>${busy ? "กำลังเชื่อม…" : "เชื่อมบัญชี Google"}</button>`}
      ${st.old_gemini ? `<button type="button" class="ghost" data-gem="oldout">ลบล็อกอิน Gemini เก่า</button>` : ""}
    </div>
    <small class="muted" role="status"></small>`;
  box.querySelector("[role=status]").textContent = st.msg || "";
  clearTimeout(gemPoll);
  if (busy && document.body.classList.contains("model-open")) gemPoll = setTimeout(loadBrains, 2000);
}
document.getElementById("gemLogin")?.addEventListener("click", async e => {
  const b = e.target.closest("button[data-gem]");
  if (!b) return;
  e.stopPropagation();
  const act = b.dataset.gem;
  if (act === "login") { b.disabled = true; b.textContent = "กำลังเชื่อม…"; await post("/antigravity/login", {}); }
  else if (act === "logout") {
    if (!confirm("ออกจากบัญชี Google ของ Antigravity ไหม?")) return;
    const r = await post("/antigravity/logout", {});
    if (r.msg) alert(r.msg);
  }
  else if (act === "oldout") {
    const r = await post("/geminicli/logout", {});
    if (r.msg) alert(r.msg);
  }
  else {
    const r = await post("/brains/link", { kind: "antigravity", on: act === "on" });
    if (r.msg) alert(r.msg);
  }
  loadBrains();
  loadFeatures();
});

function openModel() {
  closeSet();
  document.body.classList.add("model-open");
  document.querySelector("#modelDrawer .body").scrollTop = 0;
  for (const section of providers) section.open = section.classList.contains("current");
  loadBrains();
  loadVoices();
}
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
brainList.addEventListener("click", async e => {
  const plan = e.target.closest("[data-plan]");
  if (!plan) return;
  if (e.target.closest("[data-recheck]")) {
    await loadBrains();
    plan.querySelector("[role=status]").textContent = "ตรวจแล้ว ✓";
    return;
  }
  const cp = e.target.closest("button[data-copy]");
  if (cp) {
    try { await navigator.clipboard.writeText(cp.dataset.copy); cp.textContent = "คัดลอกแล้ว ✓"; }
    catch { cp.textContent = "คัดลอกไม่ได้ ลากคลุมแล้ว Ctrl+C"; }
    return;
  }
  const btn = e.target.closest("button[data-link]");
  if (!btn) return;
  const r = await post("/brains/link", { kind: btn.dataset.link, on: !!btn.dataset.on });
  plan.querySelector("[role=status]").textContent = r.msg || "";
  loadBrains();
  loadFeatures();
});
brainList.addEventListener("click", async e => {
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
      ? `เครื่องนี้มีแรม ${s.ram_gb} GB น้อยเกินไปสำหรับสมองในตัว (ควรมี 8 GB ขึ้นไป) แนะนำใช้ Claude Code / Codex / Antigravity แทน`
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

