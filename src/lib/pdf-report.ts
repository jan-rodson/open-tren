import jsPDF from "jspdf";
import html2canvas from "html2canvas";
import { supabase } from "@/integrations/supabase/client";
import { CirculacionComputed, Filters } from "@/types/train";

const AI_CHAT_URL = `${import.meta.env.VITE_SUPABASE_URL}/functions/v1/ai-chat`;

function formatDate(d?: Date) {
  return d ? d.toLocaleDateString("es-ES") : "—";
}

function buildDataSummary(filters: Filters, data: CirculacionComputed[]) {
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio =
    total > 0
      ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1)
      : "0";
  const retrasoPctMedio =
    total > 0
      ? (data.reduce((s, d) => s + d.delay_pct_trayecto, 0) / total).toFixed(1)
      : "0";

  const top10 = [...data].sort((a, b) => b.delay_minutos - a.delay_minutos).slice(0, 10);

  const byService: Record<string, { count: number; totalDelay: number }> = {};
  data.forEach((d) => {
    const tipo = d.rutas?.tipo_servicio ?? "Desconocido";
    if (!byService[tipo]) byService[tipo] = { count: 0, totalDelay: 0 };
    byService[tipo].count++;
    byService[tipo].totalDelay += d.delay_minutos;
  });

  return { total, conRetraso, pctRetraso, retrasoMedio, retrasoPctMedio, top10, byService, filters };
}

async function fetchAiNarrative(filters: Filters, data: CirculacionComputed[]): Promise<string | null> {
  const summary = buildDataSummary(filters, data);
  const serviceLines = Object.entries(summary.byService)
    .map(([tipo, s]) => `${tipo}: ${s.count} trenes, retraso medio ${(s.totalDelay / s.count).toFixed(1)} min`)
    .join("; ");
  const top5Lines = summary.top10.slice(0, 5).map(
    (d) => `${d.codigo_tren} (${d.rutas?.origen_nombre}→${d.rutas?.destino_nombre}): ${d.delay_minutos} min`
  ).join("; ");

  const prompt = `Genera un análisis ejecutivo de 3-4 párrafos cortos para un informe PDF de puntualidad ferroviaria. Datos:
- Periodo: ${formatDate(filters.fechaDesde)} a ${formatDate(filters.fechaHasta)}
- Filtros: origen=${filters.origen ?? "todos"}, destino=${filters.destino ?? "todos"}, tipo=${filters.tipoServicio ?? "todos"}
- ${summary.total} circulaciones analizadas
- ${summary.conRetraso} con retraso >2min (${summary.pctRetraso}%)
- Retraso medio: ${summary.retrasoMedio} min (${summary.retrasoPctMedio}% del trayecto)
- Por servicio: ${serviceLines}
- Top 5 retrasos: ${top5Lines}

Escribe en español, tono profesional pero accesible. Incluye observaciones, patrones y una conclusión breve. NO uses encabezados markdown, solo párrafos de texto plano. Máximo 600 caracteres.`;

  try {
    const resp = await fetch(AI_CHAT_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY}`,
      },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "Eres un analista de datos de transporte ferroviario. Genera textos profesionales para informes PDF." },
          { role: "user", content: prompt },
        ],
        stream: false,
      }),
    });

    if (!resp.ok) return null;
    const json = await resp.json();
    return json.choices?.[0]?.message?.content ?? null;
  } catch {
    return null;
  }
}

// Wrap text into lines that fit within maxWidth
function wrapText(pdf: jsPDF, text: string, maxWidth: number): string[] {
  const words = text.split(" ");
  const lines: string[] = [];
  let current = "";

  for (const word of words) {
    const test = current ? `${current} ${word}` : word;
    if (pdf.getTextWidth(test) > maxWidth) {
      if (current) lines.push(current);
      current = word;
    } else {
      current = test;
    }
  }
  if (current) lines.push(current);
  return lines;
}

export async function generatePdfReport(
  filters: Filters,
  data: CirculacionComputed[],
  onStatus?: (status: string) => void
) {
  onStatus?.("Generando análisis con IA…");
  const narrative = await fetchAiNarrative(filters, data);

  onStatus?.("Construyendo PDF…");
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const w = pdf.internal.pageSize.getWidth();
  const textMaxW = w - 30;
  let y = 20;

  // Title
  pdf.setFontSize(18);
  pdf.setFont("helvetica", "bold");
  pdf.text("Informe de Puntualidad — OpenTren", w / 2, y, { align: "center" });
  y += 12;

  // Date + filters
  pdf.setFontSize(9);
  pdf.setFont("helvetica", "normal");
  pdf.text(`Generado: ${new Date().toLocaleString("es-ES")}`, 15, y);
  y += 6;
  pdf.text(
    `Filtros: Origen=${filters.origen ?? "todos"} | Destino=${filters.destino ?? "todos"} | Tipo=${filters.tipoServicio ?? "todos"} | Desde=${formatDate(filters.fechaDesde)} | Hasta=${formatDate(filters.fechaHasta)}`,
    15,
    y
  );
  y += 10;

  // AI Narrative
  if (narrative) {
    pdf.setFontSize(11);
    pdf.setFont("helvetica", "bold");
    pdf.text("Análisis ejecutivo", 15, y);
    y += 7;

    pdf.setFontSize(9);
    pdf.setFont("helvetica", "normal");
    const paragraphs = narrative.split("\n").filter((p) => p.trim());
    for (const para of paragraphs) {
      const lines = wrapText(pdf, para.trim(), textMaxW);
      for (const line of lines) {
        if (y > 275) { pdf.addPage(); y = 20; }
        pdf.text(line, 15, y);
        y += 4.5;
      }
      y += 3;
    }
    y += 5;
  }

  // KPIs
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio =
    total > 0
      ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1)
      : "0";
  const retrasoPctMedio =
    total > 0
      ? (data.reduce((s, d) => s + d.delay_pct_trayecto, 0) / total).toFixed(1)
      : "0";

  pdf.setFontSize(11);
  pdf.setFont("helvetica", "bold");
  pdf.text("Resumen de KPIs", 15, y);
  y += 7;
  pdf.setFontSize(9);
  pdf.setFont("helvetica", "normal");
  const kpis = [
    `Total trenes: ${total.toLocaleString("es-ES")}`,
    `Con retraso (>2 min): ${conRetraso.toLocaleString("es-ES")} (${pctRetraso}%)`,
    `Retraso medio: ${retrasoMedio} min`,
    `% medio del trayecto: ${retrasoPctMedio}%`,
  ];
  kpis.forEach((k) => {
    pdf.text(`• ${k}`, 20, y);
    y += 5;
  });
  y += 5;

  // Charts
  onStatus?.("Capturando gráficos…");
  const chartGrid = document.querySelector("[data-charts-grid]") as HTMLElement | null;
  if (chartGrid) {
    try {
      const canvas = await html2canvas(chartGrid, {
        backgroundColor: "#0a0a0a",
        scale: 2,
        useCORS: true,
        logging: false,
      });
      const imgData = canvas.toDataURL("image/png");
      const imgW = w - 30;
      const imgH = (canvas.height / canvas.width) * imgW;

      if (y + imgH > 270) { pdf.addPage(); y = 20; }

      pdf.setFontSize(11);
      pdf.setFont("helvetica", "bold");
      pdf.text("Gráficos", 15, y);
      y += 5;
      pdf.addImage(imgData, "PNG", 15, y, imgW, imgH);
      y += imgH + 10;
    } catch (e) {
      console.warn("Could not capture charts:", e);
    }
  }

  // Top 10
  if (y > 230) { pdf.addPage(); y = 20; }
  pdf.setFontSize(11);
  pdf.setFont("helvetica", "bold");
  pdf.text("Top 10 trenes con más retraso", 15, y);
  y += 7;

  pdf.setFontSize(8);
  pdf.setFont("helvetica", "normal");

  const cols = [15, 35, 75, 115, 140, 160, 180];
  const headers = ["Código", "Origen", "Destino", "Fecha", "Salida", "Retraso", "% tray."];
  pdf.setFont("helvetica", "bold");
  headers.forEach((h, i) => pdf.text(h, cols[i], y));
  y += 1;
  pdf.setDrawColor(100);
  pdf.line(15, y, w - 15, y);
  y += 4;

  pdf.setFont("helvetica", "normal");
  const top10 = [...data].sort((a, b) => b.delay_minutos - a.delay_minutos).slice(0, 10);
  top10.forEach((d) => {
    if (y > 280) { pdf.addPage(); y = 20; }
    const row = [
      d.codigo_tren ?? "—",
      (d.rutas?.origen_nombre ?? "—").slice(0, 22),
      (d.rutas?.destino_nombre ?? "—").slice(0, 22),
      d.fecha ?? "—",
      d.hora_salida?.slice(0, 5) ?? "—",
      `${d.delay_minutos} min`,
      `${d.delay_pct_trayecto}%`,
    ];
    row.forEach((v, i) => pdf.text(v, cols[i], y));
    y += 5;
  });

  // Footer on all pages
  const totalPages = pdf.getNumberOfPages();
  for (let i = 1; i <= totalPages; i++) {
    pdf.setPage(i);
    pdf.setFontSize(7);
    pdf.setTextColor(120);
    pdf.text("Datos extraídos de OpenTren", w / 2, pdf.internal.pageSize.getHeight() - 10, { align: "center" });
  }

  pdf.save("informe-opentren.pdf");
}
