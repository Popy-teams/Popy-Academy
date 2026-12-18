import { apiFetch } from "../lib/api-client"

export type BehaviorEventType =
  | "session_start"
  | "session_end"
  | "activity_start"
  | "activity_success"
  | "activity_fail"
  | "hint_used"
  | "abandon"
  | "pause"
  | "resume"
  | "vision_signal"
  | "chat_interaction"
  | "chat_feedback"
  | "rag_refusal"
  | "llm_telemetry"

export type BehaviorEventPayload = {
  event_id: string
  ts: string
  schema_version: "1.2"
  device: "web" | "robot"
  session_id: string
  child_id_hash: string
  sync_policy: "stream" | "local_buffer"
  type: BehaviorEventType
  payload: Record<string, unknown>
}

const TELEMETRY_QUEUE_KEY = "popy-telemetry-queue-v1"
const FALLBACK_CHILD_HASH =
  "0000000000000000000000000000000000000000000000000000000000000000"

function makeUuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID()
  }
  return `evt-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

async function computeChildHash(childKey: string): Promise<string> {
  try {
    if (typeof crypto !== "undefined" && crypto.subtle) {
      const encoded = new TextEncoder().encode(`popy-child:${childKey}`)
      const digest = await crypto.subtle.digest("SHA-256", encoded)
      return Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("")
    }
  } catch {
    // Fallback déterministe si WebCrypto indisponible
  }
  return FALLBACK_CHILD_HASH
}

function loadQueue(): BehaviorEventPayload[] {
  try {
    const raw = localStorage.getItem(TELEMETRY_QUEUE_KEY)
    return raw ? (JSON.parse(raw) as BehaviorEventPayload[]) : []
  } catch {
    return []
  }
}

function saveQueue(items: BehaviorEventPayload[]): void {
  try {
    localStorage.setItem(TELEMETRY_QUEUE_KEY, JSON.stringify(items.slice(-100)))
  } catch {
    // Ignore storage quota errors
  }
}

export async function flushTelemetryQueue(): Promise<void> {
  const queue = loadQueue()
  if (queue.length === 0) return

  const remaining: BehaviorEventPayload[] = []
  for (let i = 0; i < queue.length; i += 1) {
    const ev = queue[i]
    try {
      await apiFetch("/pedagogy/events", {
        method: "POST",
        body: JSON.stringify(ev),
      })
    } catch {
      remaining.push(...queue.slice(i))
      break
    }
  }
  saveQueue(remaining)
}

export async function trackBehaviorEvent(input: {
  sessionId: string
  childKey?: string
  type: BehaviorEventType
  payload?: Record<string, unknown>
}): Promise<void> {
  const childHash = await computeChildHash(input.childKey ?? "leo-demo")
  const event: BehaviorEventPayload = {
    event_id: makeUuid(),
    ts: new Date().toISOString(),
    schema_version: "1.2",
    device: "web",
    session_id: input.sessionId,
    child_id_hash: childHash,
    sync_policy: "stream",
    type: input.type,
    payload: input.payload ?? {},
  }

  try {
    await apiFetch("/pedagogy/events", {
      method: "POST",
      body: JSON.stringify(event),
    })
    void flushTelemetryQueue()
  } catch {
    const queue = loadQueue()
    queue.push({ ...event, sync_policy: "local_buffer" })
    saveQueue(queue)
  }
}
