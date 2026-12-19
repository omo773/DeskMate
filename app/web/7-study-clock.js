// นาฬิกาเรียนร่วมกันระหว่างหน้าใหญ่กับกล่องข้างร่าง
;(() => {
  const key = "deskmate.study.v1";
  const minute = 60000;
  const pad = n => String(n).padStart(2, "0");
  const day = t => new Date(t).toDateString();
  const button = document.createElement("button");
  button.id = "studyClock";
  button.type = "button";
  button.innerHTML = icon("clock") + "<span><time></time><strong></strong></span>";
  if (MINI) document.querySelector("header .identity").append(button);
  else document.querySelector("header .hbtns").prepend(button);

  const box = document.createElement("section");
  box.id = "studyBox";
  box.popover = "auto";
  box.setAttribute("aria-label", "นาฬิกาเรียน");
  box.innerHTML = `
    <div class="studyHead"><b></b><span></span></div>
    <div class="studyTime" role="timer"></div>
    <div class="studyActions"><button>เริ่ม</button><button>รีเซ็ต</button></div>
    <div class="studyFields">
      <label>เรียน (นาที)<input type="number" min="5" max="120" inputmode="numeric"></label>
      <label>พัก (นาที)<input type="number" min="1" max="60" inputmode="numeric"></label>
    </div>`;
  const notice = document.createElement("button");
  notice.type = "button";
  notice.id = "studyNotice";
  notice.setAttribute("aria-live", "polite");
  notice.onclick = () => {
    localStorage.setItem(key + ".ack", String(lastAlert));
    notice.textContent = "";
  };
  document.body.append(box, notice);
  button.popoverTargetElement = box;
  const [toggle, reset] = box.querySelectorAll("button");
  const fields = box.querySelectorAll("input");
  const wall = button.querySelector("time");
  const counter = button.querySelector("strong");
  const phase = box.querySelector("b");
  const rounds = box.querySelector("span");
  const timer = box.querySelector(".studyTime");

  function position() {
    const rect = button.getBoundingClientRect();
    box.style.left = Math.max(8, Math.min(rect.left, innerWidth - box.offsetWidth - 8)) + "px";
    box.style.top = Math.max(8, Math.min(rect.bottom + 6, innerHeight - box.offsetHeight - 8)) + "px";
  }
  box.ontoggle = position;
  window.addEventListener("resize", position);
  // Escape ปิดเฉพาะนาฬิกาก่อน ไม่พับกล่องแชทไปด้วย
  window.addEventListener("keydown", e => {
    if (e.key === "Escape" && box.matches(":popover-open")) {
      e.stopPropagation();
      box.hidePopover();
      button.focus();
    }
  }, true);

  // ปลดล็อกเสียงเมื่อผู้ใช้แตะหน้าเว็บ หน้าที่ยังเล่นเสียงไม่ได้จะไม่แย่งสิทธิ์เตือน
  let audio;
  function enableSound() {
    if (!window.AudioContext) return;
    audio ??= new AudioContext();
    if (audio.state === "suspended") audio.resume().catch(() => {});
  }
  document.addEventListener("pointerdown", enableSound, { once: true });
  button.addEventListener("click", enableSound);
  toggle.addEventListener("click", enableSound);

  function beep() {
    const tone = audio.createOscillator();
    const volume = audio.createGain();
    const t = audio.currentTime;
    tone.frequency.value = 740;
    volume.gain.setValueAtTime(0, t);
    volume.gain.linearRampToValueAtTime(.14, t + .02);
    volume.gain.exponentialRampToValueAtTime(.001, t + .45);
    tone.connect(volume).connect(audio.destination);
    tone.start(t);
    tone.stop(t + .46);
  }

  function read() {
    return JSON.parse(localStorage.getItem(key)) || {
      study: 25, rest: 5, mode: "study", end: 0, paused: 0, date: day(Date.now()), count: 0
    };
  }
  let state = read();
  let lastAlert = 0;
  async function alertOnce(s) {
    if (!s.finished || localStorage.getItem(key + ".ack") === String(s.finished)) {
      notice.textContent = "";
      return;
    }
    if (s.finished === lastAlert) return;
    lastAlert = s.finished;
    const pet = await fetch("/pet").then(r => r.json()).catch(() => null);
    if (pet?.running && pet.body === "godot" || read().finished !== s.finished) return;
    const name = document.querySelector("header h1").textContent;
    notice.textContent = name + (s.mode === "rest"
      ? `: ครบ ${s.study} นาทีแล้ว พักสายตา ${s.rest} นาทีนะ`
      : `: พักครบ ${s.rest} นาทีแล้ว มาเรียนต่อกันนะ`);
    notice.textContent += " · แตะเพื่อรับทราบ";
    if (audio?.state === "running") {
      navigator.locks.request(key + ".sound", () => {
        if (localStorage.getItem(key + ".heard") === String(s.finished)) return;
        localStorage.setItem(key + ".heard", s.finished);
        beep();
      });
    }
  }

  // อ่านซ้ำในล็อกเสมอ เพื่อให้ทั้งสองหน้าต่างนับรอบเดียวกันแค่ครั้งเดียว
  function update(change) {
    return navigator.locks.request(key, () => {
      const s = read();
      const now = Date.now();
      const today = day(now);
      if (s.date !== today) {
        s.date = today;
        s.count = 0;
      }
      // ข้ามวันเก่า ๆ ทีละคู่ แล้วไล่เฉพาะรอบที่เหลือจากเวลาจบเดิม
      if (s.end && s.end <= now) {
        const midnight = new Date(now).setHours(0, 0, 0, 0);
        const cycle = (s.study + s.rest) * minute;
        s.end += Math.max(0, Math.floor((midnight - s.end) / cycle)) * cycle;
        while (s.end <= now) {
          s.finished = s.end;
          if (s.mode === "study" && day(s.end) === today) s.count++;
          s.mode = s.mode === "study" ? "rest" : "study";
          s.end += s[s.mode] * minute;
        }
      }
      if (change) change(s, now);
      localStorage.setItem(key, JSON.stringify(s));
      tellBody(s);
      sync();
    });
  }

  // ส่งสถานะให้ร่างแต้มบนจอ โชว์ป้าย "เรียน 18:41" เหนือหัว (19 ธ.ค. โอมขอ) · ส่งเฉพาะตอนสถานะเปลี่ยน
  let told = "";
  function tellBody(s) {
    const mode = !s.end && !s.paused ? "idle" : s.mode === "study" ? "study" : "break";
    const msg = { mode, end: s.end / 1000, left: (s.paused || 0) / 1000, paused: !!s.paused,
      minutes: s.study, rest: s.rest, finished: (s.finished || 0) / 1000 };
    const k = JSON.stringify(msg);
    if (k === told) return;
    told = k;
    post("/study", msg).catch(() => { if (told === k) told = ""; });
  }

  function sync() {
    state = read();
    fields[0].value = state.study;
    fields[1].value = state.rest;
    fields.forEach(field => field.disabled = !!(state.end || state.paused));
    phase.textContent = state.mode === "study" ? "เรียน" : "พัก";
    toggle.textContent = state.end ? "หยุดชั่วคราว" : state.paused ? phase.textContent + "ต่อ" : "เริ่ม";
    rounds.textContent = `วันนี้เรียนจบ ${state.count} รอบ`;
    alertOnce(state);
    tick();
  }

  function tick() {
    const now = new Date();
    if ((state.end && state.end <= now) || state.date !== day(now)) {
      update();
      return;
    }
    const time = pad(now.getHours()) + ":" + pad(now.getMinutes());
    const ms = state.end ? state.end - now : state.paused || state[state.mode] * minute;
    const seconds = Math.ceil(ms / 1000);
    const left = pad(Math.floor(seconds / 60)) + ":" + pad(seconds % 60);
    if (wall.textContent !== time) wall.textContent = time;
    timer.textContent = left;
    counter.textContent = state.end || state.paused ? left : "";
    button.title = "นาฬิกาเรียน · " + time + (counter.textContent ? " · " + phase.textContent + " " + left : "");
    button.setAttribute("aria-label", button.title);
  }

  fields.forEach((field, i) => {
    field.onchange = () => {
      const value = field.valueAsNumber;
      update(s => {
        if (s.end || s.paused || !Number.isFinite(value)) return;
        s[i ? "rest" : "study"] = Math.min(+field.max, Math.max(+field.min, Math.round(value)));
      });
    };
  });
  toggle.onclick = () => update((s, now) => {
    if (s.end) {
      s.paused = s.end - now;
      s.end = 0;
    } else {
      s.end = now + (s.paused || s[s.mode] * minute);
      s.paused = 0;
    }
  });
  reset.onclick = () => update(s => {
    s.mode = "study";
    s.end = s.paused = s.finished = 0;
  });
  window.addEventListener("storage", e => {
    if (e.key === key || e.key === key + ".ack" || e.key === null) sync();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) sync();
  });
  sync();
  tellBody(state);  // เปิดแอปใหม่: บอกร่างว่าจับเวลาค้างอยู่ไหม
  setInterval(tick, 1000);
})();
