import { NativeModules } from "react-native";
import type { ChatHit, ChatPlace } from "./chatbot";
import type { Lang } from "./i18n";
import type { NearbyPlace } from "./nearby";

type AskInput = {
  lang: Lang;
  question: string;
  battery: number;
  rangeKm: number;
  dest: ChatPlace | null;
  stations: ChatHit[];
  places: NearbyPlace[];
};

function proxyBase() {
  const scriptURL = NativeModules?.SourceCode?.scriptURL as string | undefined;
  const host = scriptURL?.match(/https?:\/\/([^:/]+)/)?.[1];
  if (!host) return null;
  return `http://${host}:8787`;
}

export async function askGemini(input: AskInput): Promise<{ text: string; hits: ChatHit[] } | null> {
  const base = proxyBase();
  if (!base) return null;
  const stations = input.stations
    .map((s) => `${s.id} | ${s.name || ""} | ${s.city || ""} | ${s.km.toFixed(1)} km`)
    .join("\n");
  const places = input.places
    .map((p) => `${p.kind} | ${p.name} | ${p.meters} m`)
    .join("\n");
  const dest = input.dest
    ? `${input.dest.name || input.dest.id} (${input.dest.id})`
    : "none";
  const prompt = [
    input.lang === "zh" ? "用繁體中文回答。" : "Answer in English.",
    "You are the assistant inside a Taiwan EV charging map. Use only the stations and places below.",
    "Do not invent prices, live charger availability, payment, or a way to start charging.",
    "Reply with JSON only: {\"text\":\"short answer\",\"ids\":[\"station id\"]}. ids can be empty and must come from the list.",
    `Battery ${input.battery}%, estimated range ${Math.round(input.rangeKm)} km.`,
    `Selected station: ${dest}.`,
    `Stations:\n${stations || "none"}`,
    `Nearby places:\n${places || "none"}`,
    `Question: ${input.question}`,
  ].join("\n");
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 15000);
  try {
    const res = await fetch(`${base}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig: { temperature: 0.4, responseMimeType: "application/json" },
      }),
      signal: ctrl.signal,
    });
    if (!res.ok) return null;
    const body = (await res.json()) as { text?: string };
    if (!body.text) return null;
    return parseAnswer(body.text, input.stations);
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function parseAnswer(raw: string, stations: ChatHit[]) {
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start < 0 || end < start) return { text: raw.trim(), hits: [] as ChatHit[] };
  try {
    const data = JSON.parse(raw.slice(start, end + 1)) as { text?: string; ids?: string[] };
    const text = String(data.text || "").trim();
    if (!text) return null;
    const hits = (data.ids || [])
      .map((id) => stations.find((station) => station.id === id))
      .filter((station): station is ChatHit => Boolean(station))
      .slice(0, 3);
    return { text, hits };
  } catch {
    return { text: raw.trim(), hits: [] as ChatHit[] };
  }
}
