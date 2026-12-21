// Consistent color mapping for service types across all charts

const SERVICE_COLORS: Record<string, string> = {
  AVE: "hsl(4 80% 52%)",        // red
  AVLO: "hsl(350 75% 42%)",     // dark red
  ALVIA: "hsl(207 70% 55%)",    // blue
  Intercity: "hsl(38 65% 60%)", // amber
  "AVE INT": "hsl(270 50% 55%)",// purple
  AVANT: "hsl(152 55% 50%)",    // green
  MD: "hsl(21 54% 50%)",        // copper
  REGIONAL: "hsl(180 40% 50%)", // teal
  "REG.EXP.": "hsl(160 40% 45%)", // dark teal
  PROXIMDAD: "hsl(60 45% 50%)", // olive
  CHARTER: "hsl(300 35% 50%)",  // magenta
  TRENCELTA: "hsl(240 40% 55%)",// indigo
};

const FALLBACK_COLORS = [
  "hsl(330 50% 50%)",
  "hsl(90 45% 50%)",
  "hsl(120 40% 45%)",
  "hsl(50 55% 50%)",
];

let fallbackIndex = 0;

export function getServiceColor(tipo: string): string {
  if (SERVICE_COLORS[tipo]) return SERVICE_COLORS[tipo];
  // Assign a stable fallback
  const color = FALLBACK_COLORS[fallbackIndex % FALLBACK_COLORS.length];
  SERVICE_COLORS[tipo] = color;
  fallbackIndex++;
  return color;
}

export function getServiceColors(tipos: string[]): string[] {
  return tipos.map(getServiceColor);
}
