import { spawn } from "node:child_process"
import { existsSync } from "node:fs"
import path from "node:path"
import type { FastifyPluginAsync } from "fastify"
import { z } from "zod"
import { prisma } from "../lib/prisma.js"

const HistoryMessageSchema = z.object({
  role: z.enum(["user", "assistant"]),
  content: z.string(),
})

const LearningContextSchema = z
  .object({
    level: z.enum(["CP", "CE1", "CE2", "CM1", "CM2"]).optional(),
    effective_adaptation_tags: z.array(z.string()).optional(),
  })
  .passthrough()

const PedagogyQuerySchema = z.object({
  session_id: z.string().min(1).optional(),
  message: z.string().min(1).max(1000),
  intent: z
    .enum(["programme", "exercice", "aide", "remediation", "bilan", "chitchat", "autre"])
    .default("autre"),
  level: z.enum(["CP", "CE1", "CE2", "CM1", "CM2"]).optional(),
  subject: z.enum(["Mathématiques", "Français", "Sciences", "Histoire-Géo", "Autre"]).optional(),
  history: z.array(HistoryMessageSchema).max(40).optional(),
  learning_context: LearningContextSchema.optional(),
  device: z.enum(["web", "robot"]).default("web"),
})

const BehaviorEventSchema = z.object({
  event_id: z.string().min(1),
  ts: z.string().datetime({ offset: true }).or(z.string().min(1)),
  schema_version: z.enum(["1.0", "1.1", "1.2"]).default("1.2"),
  device: z.enum(["web", "robot"]).default("web"),
  session_id: z.string().min(1),
  child_id_hash: z.string().regex(/^[a-f0-9]{64}$/),
  sync_policy: z.enum(["stream", "local_buffer", "local_only"]).optional(),
  type: z.enum([
    "session_start",
    "session_end",
    "activity_start",
    "activity_success",
    "activity_fail",
    "hint_used",
    "abandon",
    "pause",
    "resume",
    "vision_signal",
    "chat_interaction",
    "chat_feedback",
    "rag_refusal",
    "llm_telemetry",
  ]),
  payload: z.record(z.unknown()),
})

function resolveProjectRoot(): string {
  const cwd = process.cwd()
  if (existsSync(path.join(cwd, "ai/src/orchestrator/ask_llm.py"))) {
    return cwd
  }
  const parent = path.resolve(cwd, "..")
  if (existsSync(path.join(parent, "ai/src/orchestrator/ask_llm.py"))) {
    return parent
  }
  return cwd
}

function runAskLlm(payload: Record<string, unknown>, timeoutMs = 60_000): Promise<unknown> {
  const projectRoot = resolveProjectRoot()
  const scriptPath = process.env.POPY_AI_SCRIPT ?? path.join(projectRoot, "ai/src/orchestrator/ask_llm.py")
  const pythonBin = process.env.POPY_PYTHON_BIN ?? "python3"

  return new Promise((resolve, reject) => {
    const child = spawn(pythonBin, [scriptPath, "--stdin", "--json"], {
      cwd: projectRoot,
      env: process.env,
    })

    let stdout = ""
    let stderr = ""

    const timer = setTimeout(() => {
      child.kill("SIGKILL")
      reject(new Error(`Timeout (${timeoutMs} ms) lors de l'exécution de l'orchestrateur IA.`))
    }, timeoutMs)

    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString("utf-8")
    })

    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString("utf-8")
    })

    child.on("error", (err) => {
      clearTimeout(timer)
      reject(err)
    })

    child.on("close", (code) => {
      clearTimeout(timer)
      if (code !== 0) {
        reject(new Error(stderr.trim() || `Orchestrateur IA terminé avec le code ${code}`))
        return
      }
      try {
        resolve(JSON.parse(stdout.trim()))
      } catch (parseErr) {
        reject(new Error(`Sortie JSON invalide de l'orchestrateur IA: ${String(parseErr)}`))
      }
    })

    child.stdin.write(JSON.stringify(payload))
    child.stdin.end()
  })
}

export const pedagogyRoutes: FastifyPluginAsync = async (app) => {
  app.get("/health", async () => {
    const projectRoot = resolveProjectRoot()
    const scriptPath = process.env.POPY_AI_SCRIPT ?? path.join(projectRoot, "ai/src/orchestrator/ask_llm.py")
    return {
      status: existsSync(scriptPath) ? "ok" : "missing_orchestrator",
      script_path: scriptPath,
      llm_provider: process.env.POPY_LLM_PROVIDER ?? "ollama",
      llm_model: process.env.POPY_LLM_MODEL ?? "qwen2.5:14b",
    }
  })

  app.post("/ask", async (request, reply) => {
    const parsed = PedagogyQuerySchema.safeParse(request.body)
    if (!parsed.success) {
      return reply.code(400).send({
        error: "invalid_pedagogy_query",
        details: parsed.error.flatten(),
      })
    }

    const query = parsed.data
    const effectiveLevel = query.level ?? query.learning_context?.level ?? "CM1"

    try {
      const answer = await runAskLlm({
        ...query,
        level: effectiveLevel,
      })
      return reply.code(200).send(answer)
    } catch (error) {
      request.log.error({ err: error }, "Erreur lors de l'appel à l'orchestrateur IA")
      return reply.code(503).send({
        error: "pedagogy_engine_unavailable",
        message: "Popy a un petit souci technique pour réfléchir. Réessaie dans quelques secondes !",
      })
    }
  })

  app.post("/events", async (request, reply) => {
    const parsed = BehaviorEventSchema.safeParse(request.body)
    if (!parsed.success) {
      return reply.code(400).send({
        error: "invalid_behavior_event",
        details: parsed.error.flatten(),
      })
    }

    const ev = parsed.data
    try {
      const saved = await prisma.behaviorEvent.upsert({
        where: { eventId: ev.event_id },
        update: {},
        create: {
          eventId: ev.event_id,
          ts: new Date(ev.ts),
          schemaVersion: ev.schema_version,
          device: ev.device,
          sessionId: ev.session_id,
          childIdHash: ev.child_id_hash,
          syncPolicy: ev.sync_policy ?? "stream",
          type: ev.type,
          payload: ev.payload as object,
        },
      })
      return reply.code(201).send({
        status: "recorded",
        event_id: saved.eventId,
        type: saved.type,
      })
    } catch (error) {
      request.log.warn({ err: error }, "Impossible d'enregistrer BehaviorEvent en base (PostgreSQL indisponible)")
      return reply.code(503).send({
        error: "telemetry_storage_unavailable",
        event_id: ev.event_id,
      })
    }
  })

  app.get("/events", async (request, reply) => {
    const query = request.query as { session_id?: string }
    try {
      const events = await prisma.behaviorEvent.findMany({
        where: query.session_id ? { sessionId: query.session_id } : undefined,
        orderBy: { ts: "desc" },
        take: 50,
      })
      return reply.code(200).send({ count: events.length, events })
    } catch (error) {
      request.log.warn({ err: error }, "Impossible de lire BehaviorEvents")
      return reply.code(503).send({ error: "telemetry_storage_unavailable" })
    }
  })
}
