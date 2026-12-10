import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const envPath = join(dirname(fileURLToPath(import.meta.url)), "..", "AI", ".env");
const raw = readFileSync(envPath, "utf8");
const match = raw.match(/GEMINI_API_KEY=['"]?([^'"\r\n]+)/);
const key = match?.[1]?.trim();
if (!key) {
  console.error("AI/.env has no GEMINI_API_KEY");
  process.exit(1);
}

const models = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite"];

async function generate(body) {
  let last = "no model responded";
  for (const model of models) {
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-goog-api-key": key },
        body: JSON.stringify(body),
      }
    );
    const json = await res.json();
    const text = json.candidates?.[0]?.content?.parts?.map((part) => part.text || "").join("") || "";
    if (res.ok && text) return text;
    last = json.error?.message || `${model} ${res.status}`;
  }
  throw new Error(last);
}

const server = createServer(async (req, res) => {
  if (req.method !== "POST" || req.url !== "/ask") {
    res.writeHead(404);
    res.end();
    return;
  }
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  try {
    const text = await generate(JSON.parse(Buffer.concat(chunks).toString("utf8")));
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ text }));
  } catch (error) {
    res.writeHead(502, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: error instanceof Error ? error.message : "failed" }));
  }
});

server.listen(8787, "0.0.0.0", () => {
  console.log("Gemini assistant proxy listening on 8787");
});
