/**
 * Hook to get current chart theme colors from CSS variables.
 * Use these instead of hardcoded HSL strings in Recharts components.
 */
export function useChartColors() {
  // These read from CSS variables set in index.css (light/dark)
  return {
    grid: "hsl(var(--chart-grid))",
    axis: "hsl(var(--chart-axis))",
    tooltipBg: "hsl(var(--popover))",
    tooltipBorder: "hsl(var(--border))",
    tooltipText: "hsl(var(--popover-foreground))",
    tooltipMuted: "hsl(var(--muted-foreground))",
  };
}
