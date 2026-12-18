// ตัวเชื่อมในเครื่อง ใช้ SDK ทางการ ข้อมูลบัญชีไม่ส่งไปหน้าเว็บ
import { createChatGPT } from "../.siwc-inspect/packages/local/dist/index.js";
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
function protect(operation, data) {
  return new Promise((resolve, reject) => {
    const proc = spawn("powershell.exe", ["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", join(root, "windows_secret.ps1"), operation], {windowsHide: true});
    let result = "";
    proc.stdout.setEncoding("utf8");
    proc.stdout.on("data", chunk => result += chunk);
    proc.on("error", () => reject(new Error("Windows encryption unavailable")));
    proc.on("close", code => code === 0 ? resolve(result) : reject(new Error("Windows encryption failed")));
    proc.stdin.end(data);
  });
}
const encryption = {
  id: "windows-dpapi-v1",
  isAvailable: async () => {
    try {
      const sample = await protect("encrypt", "test");
      return Buffer.from(await protect("decrypt", sample), "base64").toString("utf8") === "test";
    } catch { return false; }
  },
  encrypt: async text => Buffer.from(await protect("encrypt", text), "base64"),
  decrypt: async bytes => Buffer.from(await protect("decrypt", Buffer.from(bytes).toString("base64")), "base64").toString("utf8")
};

let raw = "";
for await (const chunk of process.stdin) raw += chunk;
try {
  const request = JSON.parse(raw);
  const client = createChatGPT({
    appName: "Demak", appId: "demak-chatgpt", redirectPort: 0,
    sendHostId: true, credentialEncryption: encryption,
    storageDir: join(process.env.LOCALAPPDATA, "Demak", "chatgpt")
  });
  let result;
  if (request.action === "status") {
    const session = await client.getSession();
    result = {status: session.status, sharing: session.sharing, name: session.identity?.email || session.identity?.name || ""};
  } else if (request.action === "login") {
    const session = await client.signIn({reconsent: true});
    result = {status: session.status, sharing: session.sharing};
  } else if (request.action === "logout") {
    await client.disconnect();
    result = {status: "disconnected", sharing: false};
  } else if (request.action === "models") {
    result = await client.listModels();
  } else if (request.action === "chat") {
    result = await client.streamResponse({model: request.model, instructions: request.instructions, input: request.input});
  } else {
    throw new Error("Unknown action");
  }
  process.stdout.write(JSON.stringify({ok: true, result}));
} catch (error) {
  process.stdout.write(JSON.stringify({ok: false, code: error.code || "unavailable"}));
  process.exitCode = 1;
}
