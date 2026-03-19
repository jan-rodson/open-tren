import jsPDF from "jspdf";
import html2canvas from "html2canvas";
import { CirculacionComputed, Filters } from "@/types/train";

function formatDate(d?: Date) {
  return d ? d.toLocaleDateString("es-ES") : "—";
}

export async function generatePdfReport(
  filters: Filters,
  data: CirculacionComputed[]
) {
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const w = pdf.internal.pageSize.getWidth();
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

  // Charts — capture from DOM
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

      if (y + imgH > 270) {
        pdf.addPage();
        y = 20;
      }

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

  // Top 10 most delayed
  if (y > 230) {
    pdf.addPage();
    y = 20;
  }
  pdf.setFontSize(11);
  pdf.setFont("helvetica", "bold");
  pdf.text("Top 10 trenes con más retraso", 15, y);
  y += 7;

  pdf.setFontSize(8);
  pdf.setFont("helvetica", "normal");

  // Table header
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
    if (y > 280) {
      pdf.addPage();
      y = 20;
    }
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

  // Footer
  y = pdf.internal.pageSize.getHeight() - 10;
  pdf.setFontSize(7);
  pdf.setTextColor(120);
  pdf.text("Datos extraídos de OpenTren", w / 2, y, { align: "center" });

  pdf.save("informe-opentren.pdf");
}
