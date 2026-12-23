import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

/** Color de `index.css`, que cambia con el tema. */
const color = (nombre: string) => `hsl(var(--${nombre}))`;

export default {
  darkMode: "class",
  content: ["*.html", "src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter Variable", "system-ui", "sans-serif"],
        titulo: ["Space Grotesk Variable", "sans-serif"],
      },
      colors: {
        background: color("background"),
        foreground: color("foreground"),
        popover: { DEFAULT: color("popover"), foreground: color("popover-foreground") },
        primary: { DEFAULT: color("primary"), foreground: color("primary-foreground") },
        muted: { DEFAULT: color("muted"), foreground: color("muted-foreground") },
        accent: { DEFAULT: color("accent"), foreground: color("accent-foreground") },
        destructive: color("destructive"),
        border: color("border"),
        ring: color("ring"),
      },
    },
  },
  plugins: [animate],
} satisfies Config;
