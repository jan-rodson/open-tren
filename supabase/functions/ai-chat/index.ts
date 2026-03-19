import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.49.1";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

const AI_URL = "https://ai.gateway.lovable.dev/v1/chat/completions";

const QUERY_TOOL = {
  type: "function" as const,
  function: {
    name: "query_trains",
    description:
      "Query the railway punctuality database. Returns train circulation data with delays, routes, and service types. Use this whenever the user asks about specific trains, routes, dates, delays, or any data not already in the conversation context.",
    parameters: {
      type: "object",
      properties: {
        origen: {
          type: "string",
          description: "Filter by origin station name (partial match, case insensitive). Example: 'Madrid', 'Barcelona'",
        },
        destino: {
          type: "string",
          description: "Filter by destination station name (partial match, case insensitive). Example: 'Sevilla', 'Valencia'",
        },
        tipo_servicio: {
          type: "string",
          description: "Filter by service type. Known values: AVE, ALVIA, EUROMED, REG.EXP., Proximidad, Avant, MD, LD",
        },
        fecha_desde: {
          type: "string",
          description: "Start date filter (YYYY-MM-DD format)",
        },
        fecha_hasta: {
          type: "string",
          description: "End date filter (YYYY-MM-DD format)",
        },
        codigo_tren: {
          type: "string",
          description: "Filter by train code (exact or partial match)",
        },
        min_delay_minutes: {
          type: "number",
          description: "Only return trains with delay >= this many minutes",
        },
        order_by: {
          type: "string",
          enum: ["delay_desc", "delay_asc", "fecha_desc", "fecha_asc"],
          description: "Sort order. Default: delay_desc",
        },
        limit: {
          type: "number",
          description: "Max rows to return (default 20, max 100)",
        },
      },
      required: [],
      additionalProperties: false,
    },
  },
};

async function executeQuery(params: Record<string, unknown>): Promise<string> {
  const supabaseUrl = Deno.env.get("SUPABASE_URL")!;
  const supabaseKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
  const sb = createClient(supabaseUrl, supabaseKey);

  let query = sb
    .from("circulaciones")
    .select("trip_id, codigo_tren, fecha, hora_salida, hora_llegada, delay_segundos, rutas(origen_nombre, destino_nombre, tipo_servicio)");

  // Apply filters
  if (params.fecha_desde) query = query.gte("fecha", params.fecha_desde);
  if (params.fecha_hasta) query = query.lte("fecha", params.fecha_hasta);
  if (params.codigo_tren) query = query.ilike("codigo_tren", `%${params.codigo_tren}%`);

  // Min delay filter (in seconds)
  if (params.min_delay_minutes) {
    query = query.gte("delay_segundos", Number(params.min_delay_minutes) * 60);
  }

  // Order
  const orderBy = (params.order_by as string) || "delay_desc";
  if (orderBy === "delay_desc") query = query.order("delay_segundos", { ascending: false, nullsFirst: false });
  else if (orderBy === "delay_asc") query = query.order("delay_segundos", { ascending: true });
  else if (orderBy === "fecha_desc") query = query.order("fecha", { ascending: false });
  else if (orderBy === "fecha_asc") query = query.order("fecha", { ascending: true });

  // Limit
  const limit = Math.min(Number(params.limit) || 20, 100);
  query = query.limit(limit);

  const { data, error } = await query;
  if (error) return `Error querying database: ${error.message}`;
  if (!data || data.length === 0) return "No se encontraron resultados con esos filtros.";

  // Post-filter by origen/destino/tipo_servicio (these are on the joined rutas table)
  let filtered = data as any[];
  if (params.origen) {
    const o = (params.origen as string).toLowerCase();
    filtered = filtered.filter((r: any) => r.rutas?.origen_nombre?.toLowerCase().includes(o));
  }
  if (params.destino) {
    const d = (params.destino as string).toLowerCase();
    filtered = filtered.filter((r: any) => r.rutas?.destino_nombre?.toLowerCase().includes(d));
  }
  if (params.tipo_servicio) {
    const t = (params.tipo_servicio as string).toLowerCase();
    filtered = filtered.filter((r: any) => r.rutas?.tipo_servicio?.toLowerCase().includes(t));
  }

  if (filtered.length === 0) return "No se encontraron resultados con esos filtros.";

  // Format results
  const rows = filtered.map((r: any) => ({
    tren: r.codigo_tren,
    origen: r.rutas?.origen_nombre,
    destino: r.rutas?.destino_nombre,
    servicio: r.rutas?.tipo_servicio,
    fecha: r.fecha,
    salida: r.hora_salida,
    llegada: r.hora_llegada,
    retraso_min: r.delay_segundos != null ? Math.round(r.delay_segundos / 60 * 10) / 10 : null,
  }));

  return JSON.stringify({ total_resultados: filtered.length, datos: rows }, null, 2);
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });

  try {
    const { messages, stream = true } = await req.json();
    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY is not configured");

    // First call — with tools
    const firstResponse = await fetch(AI_URL, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${LOVABLE_API_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: "google/gemini-2.5-flash",
        messages,
        tools: [QUERY_TOOL],
        stream: false, // non-streaming for tool call detection
      }),
    });

    if (!firstResponse.ok) {
      const status = firstResponse.status;
      if (status === 429) {
        return new Response(JSON.stringify({ error: "Limite de peticiones excedido. Intentalo de nuevo en unos segundos." }), {
          status: 429, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      if (status === 402) {
        return new Response(JSON.stringify({ error: "Creditos agotados." }), {
          status: 402, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      const t = await firstResponse.text();
      console.error("AI gateway error:", status, t);
      return new Response(JSON.stringify({ error: "Error del servicio de IA" }), {
        status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const firstJson = await firstResponse.json();
    const choice = firstJson.choices?.[0];

    // Check if the model wants to call a tool
    if (choice?.finish_reason === "tool_calls" || choice?.message?.tool_calls?.length > 0) {
      const toolCalls = choice.message.tool_calls;
      const toolResults: any[] = [];

      for (const tc of toolCalls) {
        if (tc.function.name === "query_trains") {
          let args = {};
          try { args = JSON.parse(tc.function.arguments); } catch {}
          const result = await executeQuery(args);
          toolResults.push({
            role: "tool",
            tool_call_id: tc.id,
            content: result,
          });
        }
      }

      // Second call — with tool results, now stream the final response
      const secondMessages = [
        ...messages,
        choice.message, // assistant message with tool_calls
        ...toolResults,
      ];

      const secondResponse = await fetch(AI_URL, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${LOVABLE_API_KEY}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: "google/gemini-2.5-flash",
          messages: secondMessages,
          stream,
        }),
      });

      if (!secondResponse.ok) {
        const t = await secondResponse.text();
        console.error("AI second call error:", secondResponse.status, t);
        return new Response(JSON.stringify({ error: "Error procesando consulta" }), {
          status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }

      if (stream) {
        return new Response(secondResponse.body, {
          headers: { ...corsHeaders, "Content-Type": "text/event-stream" },
        });
      }

      const secondJson = await secondResponse.json();
      return new Response(JSON.stringify(secondJson), {
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // No tool call — stream the response directly
    if (stream) {
      // Re-do the call with streaming since first was non-streaming
      const streamResponse = await fetch(AI_URL, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${LOVABLE_API_KEY}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: "google/gemini-2.5-flash",
          messages,
          stream: true,
        }),
      });

      return new Response(streamResponse.body, {
        headers: { ...corsHeaders, "Content-Type": "text/event-stream" },
      });
    }

    return new Response(JSON.stringify(firstJson), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (e) {
    console.error("ai-chat error:", e);
    return new Response(JSON.stringify({ error: e instanceof Error ? e.message : "Unknown error" }), {
      status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
