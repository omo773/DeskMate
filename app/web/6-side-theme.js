// ===== แผงขวา "โค้ดและรูปล่าสุด" + ตัวเลือกสีของแอป (19 ธ.ค. แบบ 5 สมุดสีชมพู) =====
(() => {
  // ตัวเลือกสีใน ⚙️ ตั้งค่า (ทำด้วยสคริปต์ จะได้ไม่ชนกับงานไอคอนของ Codex ในส่วน HTML)
  const themes = [["pink", "สมุดสีชมพู", "#f2acb9"], ["pencil", "ดินสอถ่าน", "#f1c17e"], ["mint", "สตูดิโอมินต์", "#91dfc6"],
                  ["ink", "หมึกม่วง", "#cdb2fa"], ["graph", "เส้นกราฟ", "#99cbff"]];
  const now = document.documentElement.dataset.theme;
  const setBody = document.querySelector("#setDrawer .body");
  if (setBody) {
    const box = document.createElement("div");
    box.innerHTML = `<h3>สีของแอป</h3><div id="themePick">` + themes.map(([id, name, c]) =>
      `<button type="button" data-theme-id="${id}" class="${id === now ? "on" : ""}"><i style="background:${c}"></i>${name}</button>`).join("") + `</div>`;
    setBody.prepend(box);
    box.addEventListener("click", async e => {
      const b = e.target.closest("[data-theme-id]");
      if (!b || b.classList.contains("on")) return;
      document.documentElement.dataset.theme = b.dataset.themeId;  // เปลี่ยนให้เห็นทันที แล้วแอปโหลดใหม่ทั้งสองหน้าต่าง
      box.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
      await post("/ui_theme", { theme: b.dataset.themeId });
    });
  }
  if (MINI) return;  // กล่องเล็กข้างร่าง: ไม่มีแผงขวา (ใหญ่เกินจอ) ใช้แค่คุยกับแปลเกม
  const side = document.createElement("aside");
  side.id = "side";
  side.setAttribute("aria-label", "โค้ดและรูปล่าสุด");
  side.innerHTML = `<h2><svg class="icon" aria-hidden="true"><use href="#code"/></svg>โค้ดและรูปล่าสุด</h2><div id="sideBody"></div>`;
  document.getElementById("form").after(side);
  const close = document.createElement("button");
  const open = document.createElement("button");
  close.id = "sideClose";
  open.id = "sideOpen";
  close.type = open.type = "button";
  close.textContent = "×";
  open.innerHTML = icon("code") + " เปิดแผง";
  close.title = "ปิดแผงโค้ดและรูป";
  open.title = "เปิดแผงโค้ดและรูป";
  for (const b of [close, open]) {
    b.setAttribute("aria-label", b.title);
    b.setAttribute("aria-controls", "side");
  }
  side.querySelector("h2").append(close);
  document.querySelector("header .hbtns").prepend(open);
  let saving = Promise.resolve();
  function setClosed(closed) {
    document.body.classList.toggle("side-closed", closed);
    (closed ? open : close).focus();
    saving = saving.then(() => post("/side", {closed})).catch(() => {
      (closed ? open : close).title = "บันทึกไม่สำเร็จ ลองอีกครั้ง";
    });
  }
  close.onclick = () => setClosed(true);
  open.onclick = () => setClosed(false);
  const sideBody = side.querySelector("#sideBody");
  const empty = `<p class="muted">เวลา{{NAME}}ตอบเป็นโค้ด หรือมีรูปในแชท จะขึ้นตรงนี้ให้ดูข้าง ๆ แชท</p>`;
  const msgsEl = document.getElementById("msgs");
  // แถบบนสุด (19 ธ.ค. โอมขอ): เลือกได้ว่าจะดูโค้ดชิ้นไหนในแชท เรียงใหม่สุดก่อน + รูปล่าสุด
  const bar = document.createElement("div");
  bar.id = "sideBar";
  bar.setAttribute("role", "tablist");
  sideBody.before(bar);
  let items = [], pick = null, newest = null, last = null;
  const esc = t => t.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  function collect() {
    const codes = [...msgsEl.querySelectorAll(".msg.bot .codebox")].reverse().slice(0, 12);
    const picMsg = [...msgsEl.querySelectorAll(".msg")].reverse().find(m => m.querySelector(".pics img"));
    const out = codes.map((c, i) => {
      const code = c.querySelector("code")?.textContent || "";
      const lang = [...c.querySelector(".lang")?.childNodes || []].filter(n => n.nodeType === 3).map(n => n.textContent).join("").trim() || "โค้ด";
      // ชื่อโค้ด = คำถามของเราที่อยู่ก่อนคำตอบนั้น (19 ธ.ค. โอมขอ จะได้รู้ว่าโค้ดนี้คืออะไร) ไม่มีก็ใช้บรรทัดแรกของโค้ด
      const msg = c.closest(".msg");
      let q = msg.previousElementSibling;
      while (q && !q.classList.contains("me")) q = q.previousElementSibling;
      const ask = (q?.querySelector(".bubble")?.textContent || "").replace(/\s+/g, " ").trim();
      const line = (code.split("\n").find(l => l.trim()) || "").trim();
      const many = msg.querySelectorAll(".codebox");
      const part = many.length > 1 ? ` (${[...many].indexOf(c) + 1}/${many.length})` : "";
      const name = (ask || line).length > 24 ? (ask || line).slice(0, 23) + "…" : (ask || line);
      return { key: "c" + code, label: (name || lang) + part, hint: lang, node: c, newest: i === 0 };
    });
    if (picMsg) {
      const pics = [...picMsg.querySelectorAll(".pics img")];
      out.unshift({ key: "p" + pics.map(p => p.src).join("|"), label: "รูปล่าสุด", hint: pics.length + " รูป", pics });
    }
    return out;
  }
  function paint() {
    const cur = items.find(it => it.key === pick) || items.find(it => it.node) || items[0];
    bar.hidden = items.length < 2;
    bar.innerHTML = items.map((it, i) => `<button type="button" role="tab" data-i="${i}" aria-selected="${it === cur}" class="${it === cur ? "on" : ""}">`
      + `<b>${esc(it.label)}</b><small>${it.newest ? '<i>ใหม่สุด</i> · ' : ""}${esc(it.hint)}</small></button>`).join("");
    sideBody.innerHTML = "";
    if (!cur) { sideBody.innerHTML = empty; return; }
    if (cur.pics) cur.pics.forEach(p => { const im = document.createElement("img"); im.src = p.src; im.alt = "รูปล่าสุดในแชท"; sideBody.append(im); });
    else sideBody.append(cur.node.cloneNode(true));
  }
  function updateSide() {
    const next = collect();
    const key = next.map(it => it.key).join("\u0000");
    if (key === last) return;
    last = key;
    const top = next.find(it => it.node)?.key || null;
    if (top !== newest) { newest = top; pick = top; }  // มีโค้ดใหม่เข้ามา: เด้งไปดูอันใหม่สุด
    items = next;
    paint();
  }
  bar.addEventListener("click", e => {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    pick = items[+b.dataset.i].key;
    paint();
  });
  let timer = 0;
  new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(updateSide, 250); })
    .observe(msgsEl, { childList: true, subtree: true, characterData: true });
  sideBody.addEventListener("click", e => {
    if (e.target.matches("img")) { lightbox.querySelector("img").src = e.target.src; lightbox.classList.add("on"); }
  });
  updateSide();
})();
