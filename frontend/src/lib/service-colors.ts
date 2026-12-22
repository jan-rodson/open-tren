/** Un color fijo por tipo de servicio. Los gráficos del servidor MCP llevan los mismos. */
const SERVICE_COLORS: Record<string, string> = {
  AVE: "hsl(4 80% 52%)",
  AVLO: "hsl(350 75% 42%)",
  ALVIA: "hsl(207 70% 55%)",
  INTERCITY: "hsl(38 65% 60%)",
  "AVE INT": "hsl(270 50% 55%)",
  "AVE EUROMED": "hsl(330 50% 50%)",
  AVANT: "hsl(152 55% 50%)",
  "AVANT EXP": "hsl(120 40% 45%)",
  MD: "hsl(21 54% 50%)",
  REGIONAL: "hsl(90 45% 50%)",
  "REG.EXP.": "hsl(160 40% 45%)",
  PROXIMDAD: "hsl(60 45% 50%)",
  CHARTER: "hsl(300 35% 50%)",
  TRENCELTA: "hsl(240 40% 55%)",
};

/** Color de un tipo. El GTFS trae el mismo con mayúsculas distintas. */
export function getServiceColor(tipo: string): string {
  return SERVICE_COLORS[tipo.toUpperCase()] ?? "hsl(0 0% 45%)";
}
