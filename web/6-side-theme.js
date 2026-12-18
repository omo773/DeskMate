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
  const sideBody = side.querySelector("#sideBody");
  const empty = `<p class="muted">เวลา{{NAME}}ตอบเป็นโค้ด หรือมีรูปในแชท จะขึ้นตรงนี้ให้ดูข้าง ๆ แชท</p>`;
  const msgsEl = document.getElementById("msgs");
  let last = null;
  function updateSide() {
    const all = [...msgsEl.querySelectorAll(".msg")].reverse();
    const bot = all.find(m => m.classList.contains("bot") && m.querySelector(".codebox"));
    const picMsg = all.find(m => m.querySelector(".pics img"));
    const codes = bot ? [...bot.querySelectorAll(".codebox")] : [];
    const pics = picMsg ? [...picMsg.querySelectorAll(".pics img")] : [];
    const key = codes.map(c => c.textContent).join("|") + "#" + pics.map(p => p.src).join("|");
    if (key === last) return;
    last = key;
    sideBody.innerHTML = "";
    if (!codes.length && !pics.length) { sideBody.innerHTML = empty; return; }
    pics.forEach(p => { const i = document.createElement("img"); i.src = p.src; i.alt = "รูปล่าสุดในแชท"; sideBody.append(i); });
    codes.forEach(c => sideBody.append(c.cloneNode(true)));
  }
  let timer = 0;
  new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(updateSide, 250); })
    .observe(msgsEl, { childList: true, subtree: true, characterData: true });
  sideBody.addEventListener("click", e => {
    if (e.target.matches("img")) { lightbox.querySelector("img").src = e.target.src; lightbox.classList.add("on"); }
  });
  updateSide();
})();
