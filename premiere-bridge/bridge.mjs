import fs from "node:fs";
import crypto from "node:crypto";
import { WebSocket, WebSocketServer } from "ws";

// Each install makes its own key in connection.json. It never ships and must not be shared.
const configFile = new URL("./plugin/connection.json", import.meta.url);
if (!fs.existsSync(configFile)) {
  console.error("The bridge has no connection key yet. Run install-premiere-bridge.sh first.");
  process.exit(3);
}
const config = JSON.parse(fs.readFileSync(configFile, "utf8"));
const endpoint = new URL(config.endpoint);
const methods = new Set(["status", "sequences", "items", "timeline", "selection", "markers", "effects", "catalog",
  "playhead", "frame", "edit", "split", "relocate", "placeMogrt", "import", "duplicateSequence", "createSequence", "openSequence", "save",
  "createProject", "openProject", "closeProject", "exportSequence"]);

// Premiere reports a frame export as done before the file is fully written.
function waitForPng(file) {
  const pause = new Int32Array(new SharedArrayBuffer(4));
  for (let i = 0; i < 100; i += 1) {
    if (fs.existsSync(file) && fs.readFileSync(file).subarray(-8, -4).toString("latin1") === "IEND") return;
    Atomics.wait(pause, 0, 0, 100);
  }
  console.error(`Frame file is not complete yet: ${file}`);
  process.exitCode = 1;
}

if (process.argv[2] === "serve") {
  let premiere;
  const pending = new Map();
  const server = new WebSocketServer({
    host: "127.0.0.1",
    port: Number(endpoint.port),
    maxPayload: 32 * 1024 * 1024
  });
  server.on("connection", (socket) => {
    let role;
    const deadline = setTimeout(() => socket.close(1008, "Authentication timeout"), 5000);
    socket.on("message", (payload) => {
      let message;
      try { message = JSON.parse(payload); }
      catch { return socket.close(1008, "Invalid message"); }
      if (!message || typeof message !== "object") return socket.close(1008, "Invalid message");

      if (!role) {
        const key = Buffer.from(typeof message.secret === "string" ? message.secret : "");
        const secret = Buffer.from(config.secret);
        if (message.type !== "hello" || !["premiere", "client"].includes(message.role) ||
            key.length !== secret.length || !crypto.timingSafeEqual(key, secret)) {
          return socket.close(1008, "Authentication failed");
        }
        role = message.role;
        clearTimeout(deadline);
        if (role === "premiere") {
          if (premiere) premiere.close(1000, "Reconnected");
          premiere = socket;
        }
        socket.send(JSON.stringify({type:"ready"}));
        return;
      }

      if (role === "client" && message.type === "request" && methods.has(message.method)) {
        if (!premiere || premiere.readyState !== WebSocket.OPEN) {
          socket.send(JSON.stringify({type:"result", error:"Open the Premiere Bridge panel in Premiere."}));
          return;
        }
        const id = crypto.randomUUID();
        pending.set(id, socket);
        premiere.send(JSON.stringify({type:"request", id, method:message.method, params:message.params}));
      } else if (socket === premiere && message.type === "result" && pending.has(message.id)) {
        const client = pending.get(message.id);
        pending.delete(message.id);
        if (client.readyState === WebSocket.OPEN) client.send(JSON.stringify(message));
      }
    });
    socket.on("close", () => {
      clearTimeout(deadline);
      if (premiere === socket) {
        premiere = undefined;
        for (const client of pending.values()) {
          if (client.readyState === WebSocket.OPEN) {
            client.send(JSON.stringify({type:"result", error:"Premiere disconnected."}));
          }
        }
        pending.clear();
      } else {
        for (const [id, client] of pending) if (client === socket) pending.delete(id);
      }
    });
    socket.on("error", () => socket.terminate());
  });
} else {
  const method = process.argv[2] ?? "status";
  if (!methods.has(method)) {
    console.error(`Usage: node bridge.mjs <command> ['{"json":"params"}' | @params.json]\nCommands: ${[...methods].join(", ")}`);
    process.exit(2);
  }
  const raw = process.argv[3];
  const params = raw ? JSON.parse(raw.startsWith("@") ? fs.readFileSync(raw.slice(1), "utf8") : raw) : {};
  const socket = new WebSocket(config.endpoint, {maxPayload: 32 * 1024 * 1024});
  const deadline = setTimeout(() => {
    console.error("Premiere bridge request timed out. An edit may still have been applied: read the timeline before retrying.");
    process.exitCode = 1;
    socket.terminate();
  }, 120000);
  socket.on("open", () => socket.send(JSON.stringify({type:"hello", role:"client", secret:config.secret})));
  socket.on("message", (payload) => {
    const message = JSON.parse(payload);
    if (message.type === "ready") {
      socket.send(JSON.stringify({type:"request", method, params}));
    } else if (message.type === "result") {
      if (message.error) {
        console.error(message.error);
        process.exitCode = 1;
      } else {
        if (method === "frame" && message.result.ok) waitForPng(message.result.file);
        console.log(JSON.stringify(message.result, null, 2));
      }
      socket.close();
    }
  });
  socket.on("close", () => clearTimeout(deadline));
  socket.on("error", (error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
