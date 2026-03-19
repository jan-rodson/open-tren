# Memory: index.md
Updated: now

OpenTren - Spanish railway punctuality dashboard (Renfe)

## Design System
- Dark mode only, clean clinical aesthetic inspired by biotxai/dribbble
- Font: Inter (sans-serif), all weights 300-800
- Primary: Renfe red (357 100% 45%)
- Background: hsl(220 20% 6%), Card: hsl(220 18% 10%)
- Border: hsl(220 15% 16%), Muted text: hsl(220 10% 55%)
- Labels: text-[10px] font-semibold uppercase tracking-[0.2em]
- KPI values: text-3xl font-extrabold tracking-tight
- Delay colors: green hsl(160 60% 45%), yellow hsl(38 80% 55%), red hsl(357 100% 45%)
- Chart grid: hsl(220 15% 16%), axis text: hsl(220 10% 45%) fontSize 10
- No serif fonts, no gradients, no animations
- Spacing: px-6/md:px-10 horizontal, compact vertical

## Backend
- Lovable Cloud (Supabase) with tables: rutas, circulaciones
- Public read-only RLS policies
- Computed fields (delay_minutos, tiempo_trayecto, delay_pct) are frontend-only

## Date picker
- Single range calendar (mode="range") with 2 months, replaces two separate date inputs
