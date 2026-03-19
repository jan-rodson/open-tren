import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

function parseCSV(text: string): Record<string, string>[] {
  const lines = text.trim().split("\n");
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const values = line.split(",");
    const obj: Record<string, string> = {};
    headers.forEach((h, i) => {
      obj[h.trim()] = values[i]?.trim() ?? "";
    });
    return obj;
  });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  const supabase = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
  );

  const { table, csv } = await req.json();
  const rows = parseCSV(csv);

  if (table === "rutas") {
    const mapped = rows.map((r) => ({
      route_id: r.route_id,
      tipo_servicio: r.tipo_servicio || null,
      origen_nombre: r.origen_nombre || null,
      destino_nombre: r.destino_nombre || null,
    }));

    for (let i = 0; i < mapped.length; i += 200) {
      const batch = mapped.slice(i, i + 200);
      const { error } = await supabase.from("rutas").upsert(batch, { onConflict: "route_id" });
      if (error) {
        return new Response(JSON.stringify({ error: error.message, batch: i }), {
          status: 500,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
    }

    return new Response(JSON.stringify({ ok: true, count: mapped.length }), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  if (table === "circulaciones") {
    const mapped = rows.map((r) => ({
      trip_id: r.trip_id,
      codigo_tren: r.codigo_tren || null,
      fecha: r.fecha || null,
      route_id: r.route_id || null,
      hora_salida: r.hora_salida || null,
      hora_llegada: r.hora_llegada || null,
      delay_segundos: r.delay_segundos ? parseInt(r.delay_segundos) : null,
      updated_at: r.updated_at || null,
    }));

    for (let i = 0; i < mapped.length; i += 200) {
      const batch = mapped.slice(i, i + 200);
      const { error } = await supabase.from("circulaciones").upsert(batch, { onConflict: "trip_id" });
      if (error) {
        return new Response(JSON.stringify({ error: error.message, batch: i }), {
          status: 500,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
    }

    return new Response(JSON.stringify({ ok: true, count: mapped.length }), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  return new Response(JSON.stringify({ error: "Unknown table" }), {
    status: 400,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
});
