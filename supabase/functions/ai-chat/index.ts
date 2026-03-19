import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.49.1";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers":
    "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

const AI_URL = "https://ai.gateway.lovable.dev/v1/chat/completions";
const MODEL = "google/gemini-2.5-flash";

const QUERY_TOOL = {
  type: "function" as const,
  function: {
    name: "query_trains",
    description:
      "Query the railway punctuality database to find train circulations. Supports filtering by origin station, destination station, service type, date range, train code, and minimum delay. ALWAYS call this tool when the user asks about specific routes, stations, trains, or delays — never say you cannot find data without calling this tool first.",
    parameters: {
      type: "object",
      properties: {
        origen: {
          type: "string",
          description: "Filter by origin station name (partial match). Example: 'Madrid', 'Barcelona'",
        },
        destino: {
          type: "string",
          description: "Filter by destination station name (partial match). Example: 'Sevilla', 'Huelva'",
        },
        tipo_servicio: {
          type: "string",
          description: "Filter by service type: AVE, ALVIA, EUROMED, REG.EXP., Proximidad, Avant, MD, LD, AVLO",
        },
        fecha_desde: {
          type: "string",
          description: "Start date (YYYY-MM-DD)",
        },
        fecha_hasta: {
          type: "string",
          description: "End date (YYYY-MM-DD)",
        },
        codigo_tren: {
          type: "string",
          description: "Train code (partial match)",
        },
        min_delay_minutes: {
          type: "number",
          description: "Minimum delay in minutes",
        },
        order_by: {
          type: "string",
          enum: ["delay_desc", "delay_asc", "fecha_desc", "fecha_asc"],
          description: "Sort order (default: delay_desc)",
        },
        limit: {
          type: "number",
          description: "Max rows (default 20, max 50)",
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

  // Build SQL-based query for proper filtering across joined tables
  const conditions: string[] = [];
  const values: unknown[] = [];
  let paramIdx = 1;

  if (params.origen) {
    conditions.push(`r.origen_nombre ILIKE $${paramIdx}`);
    values.push(`%${params.origen}%`);
    paramIdx++;
  }
  if (params.destino) {
    conditions.push(`r.destino_nombre ILIKE $${paramIdx}`);
    values.push(`%${params.destino}%`);
    paramIdx++;
  }
  if (params.tipo_servicio) {
    conditions.push(`r.tipo_servicio ILIKE $${paramIdx}`);
    values.push(`%${params.tipo_servicio}%`);
    paramIdx++;
  }
  if (params.fecha_desde) {
    conditions.push(`c.fecha >= $${paramIdx}`);
    values.push(params.fecha_desde);
    paramIdx++;
  }
  if (params.fecha_hasta) {
    conditions.push(`c.fecha <= $${paramIdx}`);
    values.push(params.fecha_hasta);
    paramIdx++;
  }
  if (params.codigo_tren) {
    conditions.push(`c.codigo_tren ILIKE $${paramIdx}`);
    values.push(`%${params.codigo_tren}%`);
    paramIdx++;
  }
  if (params.min_delay_minutes) {
    conditions.push(`c.delay_segundos >= $${paramIdx}`);
    values.push(Number(params.min_delay_minutes) * 60);
    paramIdx++;
  }

  const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(" AND ")}` : "";

  const orderMap: Record<string, string> = {
    delay_desc: "c.delay_segundos DESC NULLS LAST",
    delay_asc: "c.delay_segundos ASC NULLS LAST",
    fecha_desc: "c.fecha DESC",
    fecha_asc: "c.fecha ASC",
  };
  const orderBy = orderMap[(params.order_by as string) || "delay_desc"] || orderMap.delay_desc;
  const limit = Math.min(Number(params.limit) || 20, 50);

  // Use two queries: one for aggregate stats, one for top rows
  // Stats query
  const statsSQL = `
    SELECT 
      COUNT(*) as total,
      COUNT(*) FILTER (WHERE c.delay_segundos > 120) as con_retraso,
      ROUND(AVG(c.delay_segundos)::numeric / 60, 1) as retraso_medio_min,
      ROUND(MAX(c.delay_segundos)::numeric / 60, 1) as retraso_max_min,
      MIN(c.fecha) as fecha_min,
      MAX(c.fecha) as fecha_max
    FROM circulaciones c
    JOIN rutas r ON c.route_id = r.route_id
    ${whereClause}
  `;

  // Detail query
  const detailSQL = `
    SELECT 
      c.codigo_tren,
      r.origen_nombre,
      r.destino_nombre,
      r.tipo_servicio,
      c.fecha,
      c.hora_salida,
      c.hora_llegada,
      ROUND(c.delay_segundos::numeric / 60, 1) as retraso_min
    FROM circulaciones c
    JOIN rutas r ON c.route_id = r.route_id
    ${whereClause}
    ORDER BY ${orderBy}
    LIMIT ${limit}
  `;

  try {
    // Execute via Supabase's rpc or direct query — use the REST API with raw SQL isn't possible,
    // so we use the Supabase client with proper joins instead
    
    // Use !inner join to filter on rutas fields
    let query = sb
      .from("circulaciones")
      .select("codigo_tren, fecha, hora_salida, hora_llegada, delay_segundos, rutas!inner(origen_nombre, destino_nombre, tipo_servicio)");

    // Apply filters
    if (params.origen) query = query.ilike("rutas.origen_nombre", `%${params.origen}%`);
    if (params.destino) query = query.ilike("rutas.destino_nombre", `%${params.destino}%`);
    if (params.tipo_servicio) query = query.ilike("rutas.tipo_servicio", `%${params.tipo_servicio}%`);
    if (params.fecha_desde) query = query.gte("fecha", params.fecha_desde as string);
    if (params.fecha_hasta) query = query.lte("fecha", params.fecha_hasta as string);
    if (params.codigo_tren) query = query.ilike("codigo_tren", `%${params.codigo_tren}%`);
    if (params.min_delay_minutes) query = query.gte("delay_segundos", Number(params.min_delay_minutes) * 60);

    // Order
    const order = (params.order_by as string) || "delay_desc";
    if (order === "delay_desc") query = query.order("delay_segundos", { ascending: false, nullsFirst: false });
    else if (order === "delay_asc") query = query.order("delay_segundos", { ascending: true });
    else if (order === "fecha_desc") query = query.order("fecha", { ascending: false });
    else if (order === "fecha_asc") query = query.order("fecha", { ascending: true });

    query = query.limit(limit);

    const { data, error } = await query;
    if (error) {
      console.error("Query error:", error);
      return `Error en la consulta: ${error.message}`;
    }

    if (!data || data.length === 0) {
      return "No se encontraron circulaciones con esos filtros. Puede que la ruta no exista en la base de datos o que los nombres de estacion no coincidan exactamente.";
    }

    // Compute stats from returned data
    const total = data.length;
    const conRetraso = data.filter((d: any) => (d.delay_segundos ?? 0) > 120).length;
    const avgDelay = total > 0
      ? (data.reduce((s: number, d: any) => s + (d.delay_segundos ?? 0), 0) / total / 60).toFixed(1)
      : "0";

    const rows = data.map((r: any) => ({
      tren: r.codigo_tren,
      origen: r.rutas?.origen_nombre,
      destino: r.rutas?.destino_nombre,
      servicio: r.rutas?.tipo_servicio,
      fecha: r.fecha,
      salida: r.hora_salida,
      llegada: r.hora_llegada,
      retraso_min: r.delay_segundos != null ? Math.round(r.delay_segundos / 60 * 10) / 10 : null,
    }));

    // Also get total count without limit
    let countQuery = sb
      .from("circulaciones")
      .select("trip_id", { count: "exact", head: true });
    
    // Re-apply filters for count using inner join
    // We need a separate query with !inner for count
    let countQ = sb
      .from("circulaciones")
      .select("trip_id, rutas!inner(route_id)", { count: "exact", head: true });
    if (params.origen) countQ = countQ.ilike("rutas.origen_nombre", `%${params.origen}%`);
    if (params.destino) countQ = countQ.ilike("rutas.destino_nombre", `%${params.destino}%`);
    if (params.tipo_servicio) countQ = countQ.ilike("rutas.tipo_servicio", `%${params.tipo_servicio}%`);
    if (params.fecha_desde) countQ = countQ.gte("fecha", params.fecha_desde as string);
    if (params.fecha_hasta) countQ = countQ.lte("fecha", params.fecha_hasta as string);
    if (params.codigo_tren) countQ = countQ.ilike("codigo_tren", `%${params.codigo_tren}%`);
    if (params.min_delay_minutes) countQ = countQ.gte("delay_segundos", Number(params.min_delay_minutes) * 60);

    const { count: totalCount } = await countQ;

    const summary = {
      total_en_base_datos: totalCount ?? total,
      mostrando: total,
      con_retraso_mayor_2min: conRetraso,
      retraso_medio_min: avgDelay,
    };

    return JSON.stringify({ resumen: summary, datos: rows }, null, 2);
  } catch (e) {
    console.error("Query execution error:", e);
    return `Error ejecutando consulta: ${e instanceof Error ? e.message : "desconocido"}`;
  }
}

async function callAI(apiKey: string, messages: any[], options: { stream?: boolean; tools?: any[]; toolChoice?: string } = {}) {
  const body: any = {
    model: MODEL,
    messages,
    stream: options.stream ?? false,
  };
  if (options.tools) {
    body.tools = options.tools;
    body.tool_choice = options.toolChoice ?? "auto";
  }

  return fetch(AI_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
}

function errorResponse(status: number, message: string) {
  return new Response(JSON.stringify({ error: message }), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });

  try {
    const { messages, stream = true } = await req.json();
    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY is not configured");

    // First call — non-streaming with tools for tool call detection
    const firstResponse = await callAI(LOVABLE_API_KEY, messages, {
      stream: false,
      tools: [QUERY_TOOL],
      toolChoice: "auto",
    });

    if (!firstResponse.ok) {
      const status = firstResponse.status;
      if (status === 429) return errorResponse(429, "Limite de peticiones excedido. Intentalo de nuevo en unos segundos.");
      if (status === 402) return errorResponse(402, "Creditos agotados.");
      const t = await firstResponse.text();
      console.error("AI gateway error:", status, t);
      return errorResponse(500, "Error del servicio de IA");
    }

    const firstJson = await firstResponse.json();
    const choice = firstJson.choices?.[0];

    // Check if the model wants to call tools
    const toolCalls = choice?.message?.tool_calls;
    if (toolCalls && toolCalls.length > 0) {
      console.log("Tool calls detected:", toolCalls.map((tc: any) => `${tc.function.name}(${tc.function.arguments})`));

      const toolResults: any[] = [];
      for (const tc of toolCalls) {
        if (tc.function.name === "query_trains") {
          let args = {};
          try { args = JSON.parse(tc.function.arguments); } catch {}
          console.log("Executing query with args:", JSON.stringify(args));
          const result = await executeQuery(args);
          console.log("Query result length:", result.length);
          toolResults.push({
            role: "tool",
            tool_call_id: tc.id,
            content: result,
          });
        }
      }

      // Second call with tool results
      const secondMessages = [
        ...messages,
        choice.message,
        ...toolResults,
      ];

      const secondResponse = await callAI(LOVABLE_API_KEY, secondMessages, { stream });

      if (!secondResponse.ok) {
        const t = await secondResponse.text();
        console.error("AI second call error:", secondResponse.status, t);
        return errorResponse(500, "Error procesando consulta");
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

    // No tool call — re-do with streaming
    console.log("No tool call detected, streaming direct response");
    if (stream) {
      const streamResponse = await callAI(LOVABLE_API_KEY, messages, { stream: true });
      return new Response(streamResponse.body, {
        headers: { ...corsHeaders, "Content-Type": "text/event-stream" },
      });
    }

    return new Response(JSON.stringify(firstJson), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (e) {
    console.error("ai-chat error:", e);
    return errorResponse(500, e instanceof Error ? e.message : "Unknown error");
  }
});
