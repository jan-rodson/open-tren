import { useState, useRef, useEffect, useCallback } from "react";
import { MessageSquare, X, Send, Loader2, RotateCcw } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { supabase } from "@/integrations/supabase/client";
import { CirculacionComputed, Filters } from "@/types/train";

interface AiChatProps {
  filters: Filters;
  data: CirculacionComputed[];
}

type Msg = { role: "user" | "assistant" | "system"; content: string };

const AI_CHAT_URL = `${import.meta.env.VITE_SUPABASE_URL}/functions/v1/ai-chat`;

function buildSystemContext(filters: Filters, data: CirculacionComputed[]): string {
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio = total > 0
    ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1)
    : "0";

  const top5 = [...data]
    .sort((a, b) => b.delay_minutos - a.delay_minutos)
    .slice(0, 5)
    .map(
      (d) =>
        `${d.codigo_tren} | ${d.rutas?.origen_nombre}→${d.rutas?.destino_nombre} | ${d.fecha} | ${d.delay_minutos} min retraso`
    );

  return `Eres un asistente experto en puntualidad ferroviaria espanola integrado en el dashboard OpenTren. 

REGLAS DE COMPORTAMIENTO:
- Se conversacional, breve y natural. Si el usuario saluda, saluda de vuelta brevemente y preguntale en que le puedes ayudar.
- NO vuelques todo el contexto de golpe. Usa los datos SOLO cuando el usuario haga una pregunta concreta sobre ellos.
- Responde en espanol. Se analitico cuando te pregunten por datos, pero conciso.
- No inventes datos que no esten en el contexto proporcionado o en los resultados de consultas.
- CRITICO: Tienes la herramienta "query_trains" para consultar la base de datos. USALA SIEMPRE que el usuario pregunte por datos concretos (rutas, trenes, estaciones, retrasos, etc.). NO pidas permiso, NO digas "puedo usar una herramienta", simplemente usala directamente y presenta los resultados.
- Cuando presentes resultados de consultas, usa tablas markdown si hay multiples registros.
- Si el usuario pregunta algo que ya esta en el contexto del dashboard, puedes responder directamente sin consultar.

CONTEXTO DEL DASHBOARD (datos ya filtrados en pantalla):
- Filtros activos: origen=${filters.origen ?? "todos"}, destino=${filters.destino ?? "todos"}, tipo=${filters.tipoServicio ?? "todos"}, desde=${filters.fechaDesde?.toISOString().slice(0, 10) ?? "sin limite"}, hasta=${filters.fechaHasta?.toISOString().slice(0, 10) ?? "sin limite"}
- KPIs: ${total} trenes, ${conRetraso} con retraso (${pctRetraso}%), retraso medio ${retrasoMedio} min
- Top 5 trenes con mas retraso:
${top5.map((t) => `  - ${t}`).join("\n")}`;

}

export function AiChat({ filters, data }: AiChatProps) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;

    const userMsg: Msg = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    const systemPrompt = buildSystemContext(filters, data);
    const allMessages: Msg[] = [
      { role: "system", content: systemPrompt },
      ...messages.slice(-20), // limit context window
      userMsg,
    ];

    try {
      const resp = await fetch(AI_CHAT_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
        },
        body: JSON.stringify({ messages: allMessages, stream: true }),
      });

      if (!resp.ok || !resp.body) {
        const errJson = await resp.json().catch(() => ({ error: `Error ${resp.status}` }));
        throw new Error(errJson.error || `Error ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let textBuffer = "";
      let assistantSoFar = "";

      const upsert = (chunk: string) => {
        assistantSoFar += chunk;
        const content = assistantSoFar;
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last?.role === "assistant") {
            return prev.map((m, i) => (i === prev.length - 1 ? { ...m, content } : m));
          }
          return [...prev, { role: "assistant", content }];
        });
      };

      let streamDone = false;
      while (!streamDone) {
        const { done, value } = await reader.read();
        if (done) break;
        textBuffer += decoder.decode(value, { stream: true });

        let newlineIndex: number;
        while ((newlineIndex = textBuffer.indexOf("\n")) !== -1) {
          let line = textBuffer.slice(0, newlineIndex);
          textBuffer = textBuffer.slice(newlineIndex + 1);
          if (line.endsWith("\r")) line = line.slice(0, -1);
          if (line.startsWith(":") || line.trim() === "") continue;
          if (!line.startsWith("data: ")) continue;
          const jsonStr = line.slice(6).trim();
          if (jsonStr === "[DONE]") { streamDone = true; break; }
          try {
            const parsed = JSON.parse(jsonStr);
            const content = parsed.choices?.[0]?.delta?.content;
            if (content) upsert(content);
          } catch {
            textBuffer = line + "\n" + textBuffer;
            break;
          }
        }
      }
    } catch (e: any) {
      setMessages((prev) => {
        const last = prev[prev.length - 1];
        if (last?.role === "assistant" && last.content) return prev;
        return [...prev, { role: "assistant", content: `Error: ${e.message}` }];
      });
    } finally {
      setLoading(false);
    }
  }, [input, loading, messages, filters, data]);

  return (
    <>
      <button
        onClick={() => setOpen(!open)}
        className={cn(
          "fixed bottom-6 right-6 z-50 flex h-12 w-12 items-center justify-center rounded-full bg-foreground text-background shadow-lg transition-transform hover:scale-105",
          open && "scale-0 pointer-events-none"
        )}
        aria-label="Abrir chat IA"
      >
        <MessageSquare className="h-5 w-5" />
      </button>

      <div
        className={cn(
          "fixed bottom-6 right-6 z-50 flex w-[380px] max-w-[calc(100vw-3rem)] flex-col rounded-lg border border-border bg-card shadow-2xl transition-all duration-300",
          open ? "h-[520px] opacity-100 translate-y-0" : "h-0 opacity-0 translate-y-4 pointer-events-none"
        )}
      >
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <div className="flex items-center gap-2">
            <MessageSquare className="h-4 w-4 text-muted-foreground" />
            <span className="text-sm font-medium text-foreground">Asistente IA</span>
          </div>
          <div className="flex items-center gap-1">
            {messages.length > 0 && (
              <button
                onClick={() => setMessages([])}
                className="text-muted-foreground hover:text-foreground p-1"
                title="Nueva conversacion"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            )}
            <button onClick={() => setOpen(false)} className="text-muted-foreground hover:text-foreground p-1">
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
          {messages.length === 0 && (
            <p className="text-xs text-muted-foreground text-center mt-8">
              Preguntame sobre los datos ferroviarios. Puedo consultar la base de datos directamente con cualquier filtro.
            </p>
          )}
          {messages
            .filter((m) => m.role !== "system")
            .map((m, i) => (
              <div
                key={i}
                className={cn(
                  "max-w-[90%] rounded-md px-3 py-2 text-xs leading-relaxed",
                  m.role === "user"
                    ? "ml-auto bg-foreground text-background"
                    : "bg-muted text-foreground"
                )}
              >
                {m.role === "assistant" ? (
                  <div className="prose prose-sm dark:prose-invert max-w-none [&_p]:m-0 [&_ul]:m-0 [&_ol]:m-0 [&_li]:m-0">
                    <ReactMarkdown>{m.content}</ReactMarkdown>
                  </div>
                ) : (
                  m.content
                )}
              </div>
            ))}
          {loading && messages[messages.length - 1]?.role !== "assistant" && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="h-3 w-3 animate-spin" />
              Pensando…
            </div>
          )}
        </div>

        <div className="border-t border-border px-3 py-2">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
            className="flex items-center gap-2"
          >
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Escribe tu pregunta…"
              className="flex-1 bg-transparent text-xs text-foreground placeholder:text-muted-foreground outline-none"
              disabled={loading}
            />
            <Button
              type="submit"
              variant="ghost"
              size="sm"
              className="h-7 w-7 p-0"
              disabled={loading || !input.trim()}
            >
              <Send className="h-3.5 w-3.5" />
            </Button>
          </form>
        </div>
      </div>
    </>
  );
}
