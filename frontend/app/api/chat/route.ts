import { NextResponse } from "next/server"
import { clientIpFrom, fetchBackendChatRaw } from "@/lib/api/backend-proxy"
import { ApiError } from "@/lib/api/http"

/**
 * AI chat goes through the shared Flask backend (backend/assistant.py), the same
 * assistant the phone app uses: one prompt, one set of station tools, one Gemini key.
 */

export interface ChatHistoryItem {
  role: "user" | "assistant"
  content: string
}

// The backend needs a location and battery level. Before GPS is found, use the same
// fallback as the phone app (central Taipei) and the map's default battery (80%).
const FALLBACK_LOCATION = { lat: 25.033, lng: 121.5654 }
const FALLBACK_BATTERY_PERCENT = 80

function numberOr(value: unknown, fallback: number): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback
}

export async function POST(request: Request) {
  let body: Record<string, unknown>
  try {
    body = await request.json()
  } catch {
    return NextResponse.json({ error: "請求格式錯誤" }, { status: 400 })
  }

  const userMessage = typeof body.userMessage === "string" ? body.userMessage.trim() : ""
  if (!userMessage) {
    return NextResponse.json({ error: "請提供 userMessage" }, { status: 400 })
  }

  const history = (Array.isArray(body.history) ? (body.history as ChatHistoryItem[]) : [])
    .filter((m) => typeof m?.content === "string" && m.content.trim())
    .map((m) => ({ role: m.role === "assistant" ? ("assistant" as const) : ("user" as const), text: m.content }))

  try {
    const data = (await fetchBackendChatRaw(
      {
        message: userMessage,
        history,
        lat: numberOr(body.lat, FALLBACK_LOCATION.lat),
        lng: numberOr(body.lng, FALLBACK_LOCATION.lng),
        batteryPercent: numberOr(body.batteryPercent, FALLBACK_BATTERY_PERCENT),
      },
      clientIpFrom(request)
    )) as { reply?: unknown } | null

    const reply = typeof data?.reply === "string" ? data.reply : ""
    if (!reply) {
      return NextResponse.json({ error: "AI 沒有回覆，請再試一次" }, { status: 502 })
    }
    return NextResponse.json({ reply })
  } catch (error) {
    console.error("[api/chat]", error)
    const status = error instanceof ApiError && error.status >= 400 ? error.status : 502
    const message =
      status === 503
        ? "AI 助理暫時無法使用，請稍後再試"
        : status === 429
          ? "訊息太頻繁，請稍等一分鐘再試"
          : "AI 回覆失敗，請稍後再試"
    return NextResponse.json({ error: message }, { status })
  }
}
