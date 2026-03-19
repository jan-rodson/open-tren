import jsPDF from "jspdf";
import html2canvas from "html2canvas";
import { CirculacionComputed, Filters } from "@/types/train";

const AI_CHAT_URL = `${import.meta.env.VITE_SUPABASE_URL}/functions/v1/ai-chat`;

/* ── Colors (web palette — no red accent) ── */
const DARK = [26, 26, 26] as const;         // #1A1A1A foreground
const MID = [55, 55, 60] as const;           // #37373C section titles/lines
const GRAY = [107, 114, 128] as const;       // #6B7280 muted
const LIGHT_GRAY = [245, 245, 245] as const; // #F5F5F5 alt rows
const WHITE = [255, 255, 255] as const;
const CARD_SURFACE = [26, 29, 39] as const;  // #1A1D27 web card bg

/* ── Helpers ── */
function formatDate(d?: Date) {
  return d ? d.toLocaleDateString("es-ES") : "-";
}

function setColor(pdf: jsPDF, rgb: readonly [number, number, number]) {
  pdf.setTextColor(rgb[0], rgb[1], rgb[2]);
}

function drawLine(pdf: jsPDF, x: number, y: number, length: number, rgb: readonly [number, number, number] = MID) {
  pdf.setDrawColor(rgb[0], rgb[1], rgb[2]);
  pdf.setLineWidth(0.4);
  pdf.line(x, y, x + length, y);
}

/** Sanitize text for jsPDF's built-in helvetica (Latin-1 only) */
function sanitize(text: string): string {
  return text
    .replace(/[\u201C\u201D\u201E\u201F]/g, '"')  // smart double quotes
    .replace(/[\u2018\u2019\u201A\u201B]/g, "'")   // smart single quotes
    .replace(/[\u2013\u2014]/g, "-")                // en/em dashes
    .replace(/\u2026/g, "...")                       // ellipsis
    .replace(/[\u2022\u2023\u25E6]/g, "-")          // bullets
    .replace(/[^\x00-\xFF]/g, "");                   // strip anything outside Latin-1
}

function wrapText(pdf: jsPDF, text: string, maxWidth: number): string[] {
  const clean = sanitize(text);
  const words = clean.split(" ");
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

function addPageNumbers(pdf: jsPDF, startPage = 2) {
  const totalPages = pdf.getNumberOfPages();
  const h = pdf.internal.pageSize.getHeight();
  const w = pdf.internal.pageSize.getWidth();
  for (let i = startPage; i <= totalPages; i++) {
    pdf.setPage(i);
    pdf.setFontSize(8);
    setColor(pdf, GRAY);
    pdf.setFont("helvetica", "normal");
    pdf.text(`${i} / ${totalPages}`, w - 15, h - 10, { align: "right" });
  }
}

/* ── AI Narrative ── */
async function fetchAiNarrative(filters: Filters, data: CirculacionComputed[]): Promise<string | null> {
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio = total > 0 ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1) : "0";

  const byService: Record<string, { count: number; totalDelay: number }> = {};
  data.forEach((d) => {
    const tipo = d.rutas?.tipo_servicio ?? "Desconocido";
    if (!byService[tipo]) byService[tipo] = { count: 0, totalDelay: 0 };
    byService[tipo].count++;
    byService[tipo].totalDelay += d.delay_minutos;
  });

  const serviceLines = Object.entries(byService)
    .map(([tipo, s]) => `${tipo}: ${s.count} trenes, retraso medio ${(s.totalDelay / s.count).toFixed(1)} min`)
    .join("; ");

  const top5 = [...data].sort((a, b) => b.delay_minutos - a.delay_minutos).slice(0, 5);
  const top5Lines = top5.map(
    (d) => `${d.codigo_tren} (${d.rutas?.origen_nombre}→${d.rutas?.destino_nombre}): ${d.delay_minutos} min`
  ).join("; ");

  const prompt = `Genera un análisis ejecutivo de 3-4 párrafos cortos para un informe PDF de puntualidad ferroviaria. Datos:
- Periodo: ${formatDate(filters.fechaDesde)} a ${formatDate(filters.fechaHasta)}
- Filtros: origen=${filters.origen ?? "todos"}, destino=${filters.destino ?? "todos"}, tipo=${filters.tipoServicio ?? "todos"}
- ${total} circulaciones analizadas
- ${conRetraso} con retraso >2min (${pctRetraso}%)
- Retraso medio: ${retrasoMedio} min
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

/* ── Chart capture ── */
interface ChartCapture { src: string; ratio: number; }

async function captureCharts(): Promise<ChartCapture[]> {
  const grid = document.querySelector("[data-charts-grid]") as HTMLElement | null;
  if (!grid) return [];

  const chartContainers = grid.children;
  const images: ChartCapture[] = [];

  for (let i = 0; i < chartContainers.length; i++) {
    const el = chartContainers[i] as HTMLElement;
    try {
      const canvas = await html2canvas(el, {
        backgroundColor: "#FFFFFF",
        scale: 2,
        useCORS: true,
        logging: false,
      });
      images.push({ src: canvas.toDataURL("image/png"), ratio: canvas.height / canvas.width });
    } catch (e) {
      console.warn(`Could not capture chart ${i}:`, e);
    }
  }
  return images;
}

/* ── KPI data ── */
function computeKpis(data: CirculacionComputed[]) {
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio = total > 0 ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1) : "0";
  const retrasoPctMedio = total > 0 ? (data.reduce((s, d) => s + d.delay_pct_trayecto, 0) / total).toFixed(1) : "0";
  return { total, conRetraso, pctRetraso, retrasoMedio, retrasoPctMedio };
}

/* ── Page builders ── */

function buildCoverPage(pdf: jsPDF, filters: Filters) {
  const w = pdf.internal.pageSize.getWidth();
  const h = pdf.internal.pageSize.getHeight();
  const cx = w / 2;

  // Thin accent line at top
  drawLine(pdf, 25, 25, w - 50);

  // Logo — lowercase "opentren" matching web style
  pdf.setFontSize(38);
  pdf.setFont("helvetica", "bold");
  setColor(pdf, DARK);
  const logoText = "opentren";
  const openW = pdf.getTextWidth("open");
  const fullW = pdf.getTextWidth(logoText);
  const logoX = cx - fullW / 2;
  pdf.text("open", logoX, h * 0.34);
  setColor(pdf, GRAY);
  pdf.text("tren", logoX + openW, h * 0.34);

  // Subtitle — uppercase, tracked, like web nav labels
  pdf.setFontSize(8);
  pdf.setFont("helvetica", "normal");
  setColor(pdf, GRAY);
  pdf.setCharSpace(1.5);
  pdf.text("PUNTUALIDAD FERROVIARIA", cx, h * 0.34 + 10, { align: "center" });
  pdf.setCharSpace(0);

  // Accent line below subtitle
  drawLine(pdf, cx - 30, h * 0.34 + 15, 60);

  // Generation date
  pdf.setFontSize(9);
  setColor(pdf, GRAY);
  pdf.setFont("helvetica", "normal");
  pdf.text(`Generado el ${new Date().toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" })}`, cx, h * 0.48, { align: "center" });

  // Filters summary
  const filterParts: string[] = [];
  if (filters.origen) filterParts.push(`Origen: ${filters.origen}`);
  if (filters.destino) filterParts.push(`Destino: ${filters.destino}`);
  if (filters.tipoServicio) filterParts.push(`Servicio: ${filters.tipoServicio}`);
  if (filters.fechaDesde) filterParts.push(`Desde: ${formatDate(filters.fechaDesde)}`);
  if (filters.fechaHasta) filterParts.push(`Hasta: ${formatDate(filters.fechaHasta)}`);

  if (filterParts.length > 0) {
    pdf.setFontSize(8);
    setColor(pdf, GRAY);
    pdf.setCharSpace(0.8);
    pdf.text("FILTROS APLICADOS", cx, h * 0.53, { align: "center" });
    pdf.setCharSpace(0);
    pdf.setFontSize(9);
    pdf.text(filterParts.join("  ·  "), cx, h * 0.53 + 7, { align: "center" });
  } else {
    pdf.setFontSize(8);
    setColor(pdf, GRAY);
    pdf.text("Sin filtros aplicados - Todos los datos", cx, h * 0.53, { align: "center" });
  }

  // Bottom accent line
  drawLine(pdf, 25, h - 30, w - 50);

  // Bottom text — matching web subtitle style
  pdf.setFontSize(7);
  setColor(pdf, GRAY);
  pdf.setCharSpace(0.8);
  pdf.text("DATOS RENFE  ·  OPENTREN.ES", cx, h - 24, { align: "center" });
  pdf.setCharSpace(0);
}

function buildExecutiveSummaryPage(pdf: jsPDF, data: CirculacionComputed[], narrative: string | null) {
  const w = pdf.internal.pageSize.getWidth();
  const margin = 25;
  const textMaxW = w - margin * 2;
  let y = 30;

  // Section title — uppercase tracked like web
  pdf.setFontSize(8);
  pdf.setFont("helvetica", "normal");
  setColor(pdf, MID);
  pdf.setCharSpace(1.5);
  pdf.text("RESUMEN EJECUTIVO", margin, y);
  pdf.setCharSpace(0);
  y += 4;
  drawLine(pdf, margin, y, 40);
  y += 16;

  // KPI Cards — 2x2 grid with dark card style
  const CARD_SURFACE = [26, 29, 39] as const; // #1A1D27 matching web card
  const kpis = computeKpis(data);
  const gap = 8;
  const cardW = (textMaxW - gap) / 2;
  const cardH = 34;
  const cards = [
    { label: "CIRCULACIONES ANALIZADAS", value: kpis.total.toLocaleString("es-ES") },
    { label: "CON RETRASO (>2 MIN)", value: `${kpis.conRetraso.toLocaleString("es-ES")} (${kpis.pctRetraso}%)` },
    { label: "RETRASO MEDIO", value: `${kpis.retrasoMedio} min` },
    { label: "% MEDIO DEL TRAYECTO", value: `${kpis.retrasoPctMedio}%` },
  ];

  for (let i = 0; i < cards.length; i++) {
    const col = i % 2;
    const row = Math.floor(i / 2);
    const cx = margin + col * (cardW + gap);
    const cy = y + row * (cardH + gap);

    // Light card background with border
    pdf.setFillColor(LIGHT_GRAY[0], LIGHT_GRAY[1], LIGHT_GRAY[2]);
    pdf.setDrawColor(220, 220, 220);
    pdf.setLineWidth(0.3);
    pdf.roundedRect(cx, cy, cardW, cardH, 2, 2, "FD");

    // Accent left bar
    pdf.setFillColor(MID[0], MID[1], MID[2]);
    pdf.rect(cx, cy, 1.5, cardH, "F");

    // Value — large bold dark
    pdf.setFontSize(22);
    pdf.setFont("helvetica", "bold");
    setColor(pdf, DARK);
    pdf.text(cards[i].value, cx + 10, cy + 16);

    // Label — small uppercase tracked
    pdf.setFontSize(6);
    pdf.setFont("helvetica", "normal");
    setColor(pdf, GRAY);
    pdf.setCharSpace(0.6);
    pdf.text(cards[i].label, cx + 10, cy + 26);
    pdf.setCharSpace(0);
  }

  y += (cardH + gap) * 2 + 16;

  // AI Narrative
  if (narrative) {
    pdf.setFontSize(8);
    pdf.setFont("helvetica", "normal");
    setColor(pdf, MID);
    pdf.setCharSpace(1.5);
    pdf.text("ANALISIS", margin, y);
    pdf.setCharSpace(0);
    y += 4;
    drawLine(pdf, margin, y, 30);
    y += 12;

    pdf.setFontSize(9.5);
    pdf.setFont("helvetica", "normal");
    setColor(pdf, DARK);
    const paragraphs = narrative.split("\n").filter((p) => p.trim());
    for (const para of paragraphs) {
      const lines = wrapText(pdf, para.trim(), textMaxW);
      for (const line of lines) {
        if (y > 275) { pdf.addPage(); y = 30; }
        pdf.text(line, margin, y);
        y += 5.2;
      }
      y += 3;
    }
  }
}

const CHART_TITLES = [
  { title: "Retraso por Ruta", desc: "Comparativa del retraso medio en minutos para cada ruta y tipo de servicio." },
  { title: "Retraso por Tipo de Servicio", desc: "Distribución del retraso medio agrupado por tipo de servicio ferroviario." },
  { title: "Distribución de Retrasos", desc: "Histograma mostrando la frecuencia de trenes según franjas de retraso." },
  { title: "Evolución Temporal", desc: "Tendencia del retraso medio a lo largo del periodo analizado." },
];

function buildChartPages(pdf: jsPDF, chartImages: ChartCapture[]) {
  const w = pdf.internal.pageSize.getWidth();
  const pageH = pdf.internal.pageSize.getHeight();
  const margin = 25;
  const contentW = w - margin * 2;
  const headerSpace = 28;
  const chartTitleSpace = 16;

  let y = 0;
  let pageStarted = false;

  for (let i = 0; i < chartImages.length; i++) {
    const imgH = contentW * chartImages[i].ratio;
    const blockH = chartTitleSpace + imgH + 10;

    const needsHeader = !pageStarted;
    const spaceNeeded = blockH + (needsHeader ? headerSpace : 0);

    if (!pageStarted || y + spaceNeeded > pageH - 25) {
      pdf.addPage();
      y = 30;
      pageStarted = true;

      // Section title — uppercase tracked
      pdf.setFontSize(8);
      pdf.setFont("helvetica", "normal");
      setColor(pdf, MID);
      pdf.setCharSpace(1.5);
      pdf.text("ANALISIS GRAFICO", margin, y);
      pdf.setCharSpace(0);
      y += 4;
      drawLine(pdf, margin, y, 40);
      y += 16;
    }

    const meta = CHART_TITLES[i] ?? { title: `Grafico ${i + 1}`, desc: "" };

    // Chart title
    pdf.setFontSize(11);
    pdf.setFont("helvetica", "bold");
    setColor(pdf, DARK);
    pdf.text(sanitize(meta.title), margin, y);
    y += 5;

    // Description
    pdf.setFontSize(8);
    pdf.setFont("helvetica", "normal");
    setColor(pdf, GRAY);
    pdf.text(sanitize(meta.desc), margin, y);
    y += 7;

    // Chart image — proportional height
    pdf.addImage(chartImages[i].src, "PNG", margin, y, contentW, imgH);
    y += imgH + 10;
  }
}

function buildTablePage(pdf: jsPDF, data: CirculacionComputed[]) {
  pdf.addPage();
  const w = pdf.internal.pageSize.getWidth();
  const margin = 25;
  let y = 30;

  // Section title — uppercase tracked
  pdf.setFontSize(8);
  pdf.setFont("helvetica", "normal");
  setColor(pdf, MID);
  pdf.setCharSpace(1.5);
  pdf.text("TOP 10 TRENES CON MAYOR RETRASO", margin, y);
  pdf.setCharSpace(0);
  y += 4;
  drawLine(pdf, margin, y, 40);
  y += 16;

  const top10 = [...data].sort((a, b) => b.delay_minutos - a.delay_minutos).slice(0, 10);
  const tableW = w - margin * 2;

  const cols = [
    { label: "Codigo",   x: margin,       w: 22 },
    { label: "Origen",   x: margin + 22,  w: 38 },
    { label: "Destino",  x: margin + 60,  w: 38 },
    { label: "Servicio", x: margin + 98,  w: 22 },
    { label: "Fecha",    x: margin + 120, w: 24 },
    { label: "Salida",   x: margin + 144, w: 16 },
  ];
  const delayCol = { label: "Retraso", x: margin + tableW - 20, w: 20 };
  const rowH = 9;

  // Header row — dark background matching web card style
  const HEADER_BG = [26, 29, 39] as const;
  pdf.setFillColor(HEADER_BG[0], HEADER_BG[1], HEADER_BG[2]);
  pdf.roundedRect(margin, y - 2, tableW, rowH + 2, 1.5, 1.5, "F");
  pdf.setFontSize(6.5);
  pdf.setFont("helvetica", "bold");
  pdf.setTextColor(255, 255, 255);
  pdf.setCharSpace(0.5);
  cols.forEach((col) => pdf.text(col.label.toUpperCase(), col.x + 3, y + 5));
  pdf.text(delayCol.label.toUpperCase(), delayCol.x + 3, y + 5);
  pdf.setCharSpace(0);
  y += rowH + 2;

  // Data rows
  pdf.setFont("helvetica", "normal");
  pdf.setFontSize(8);

  top10.forEach((d, idx) => {
    if (idx % 2 === 0) {
      pdf.setFillColor(LIGHT_GRAY[0], LIGHT_GRAY[1], LIGHT_GRAY[2]);
      pdf.rect(margin, y - 2, tableW, rowH, "F");
    }

    setColor(pdf, DARK);
    const values = [
      sanitize(d.codigo_tren ?? "-"),
      sanitize(d.rutas?.origen_nombre ?? "-"),
      sanitize(d.rutas?.destino_nombre ?? "-"),
      sanitize(d.rutas?.tipo_servicio ?? "-"),
      sanitize(d.fecha ?? "-"),
      sanitize(d.hora_salida?.slice(0, 5) ?? "-"),
    ];

    values.forEach((v, i) => {
      // Clip text to column width
      let text = v;
      while (pdf.getTextWidth(text) > cols[i].w - 4 && text.length > 1) {
        text = text.slice(0, -1);
      }
      pdf.text(text, cols[i].x + 3, y + 5);
    });

    // Delay column — right-aligned
    const delayText = `${d.delay_minutos} min`;
    pdf.text(delayText, delayCol.x + 3, y + 5);

    y += rowH;
  });

  // Bottom accent line
  drawLine(pdf, margin, y + 2, tableW);
}

function buildLastPage(pdf: jsPDF) {
  pdf.addPage();
  const w = pdf.internal.pageSize.getWidth();
  const h = pdf.internal.pageSize.getHeight();
  const cx = w / 2;

  drawLine(pdf, 40, h / 2 - 16, w - 80);

  // Logo — lowercase matching web
  pdf.setFontSize(14);
  pdf.setFont("helvetica", "bold");
  setColor(pdf, DARK);
  const openW = pdf.getTextWidth("open");
  const fullW = pdf.getTextWidth("opentren");
  const logoX = cx - fullW / 2;
  pdf.text("open", logoX, h / 2);
  setColor(pdf, GRAY);
  pdf.text("tren", logoX + openW, h / 2);

  // Subtitle
  pdf.setFontSize(7);
  pdf.setFont("helvetica", "normal");
  setColor(pdf, GRAY);
  pdf.setCharSpace(0.8);
  pdf.text("DATOS RENFE  ·  OPENTREN.ES", cx, h / 2 + 8, { align: "center" });
  pdf.setCharSpace(0);

  drawLine(pdf, 40, h / 2 + 14, w - 80);
}

/* ── Main export ── */
export async function generatePdfReport(
  filters: Filters,
  data: CirculacionComputed[],
  onStatus?: (status: string) => void
) {
  onStatus?.("Generando análisis con IA…");
  const narrative = await fetchAiNarrative(filters, data);

  onStatus?.("Capturando gráficos…");
  const chartImages = await captureCharts();

  onStatus?.("Construyendo PDF…");
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });

  // Page 1: Cover
  buildCoverPage(pdf, filters);

  // Page 2: Executive summary + KPIs + AI narrative
  pdf.addPage();
  buildExecutiveSummaryPage(pdf, data, narrative);

  // Pages 3-4: Charts (2 per page)
  if (chartImages.length > 0) {
    buildChartPages(pdf, chartImages);
  }

  // Table page
  buildTablePage(pdf, data);

  // Last page
  buildLastPage(pdf);

  // Page numbers (skip cover)
  addPageNumbers(pdf, 2);

  pdf.save("informe-opentren.pdf");
}
