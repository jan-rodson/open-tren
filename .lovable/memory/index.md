# Memory: index.md
Updated: now

OpenTren - Spanish railway punctuality dashboard (Renfe)

## Design System
- Dark mode only, clean clinical aesthetic inspired by biotxai
- Font: Inter (sans-serif), weights 300-800
- Palette from biotxai: #070707 bg, #0D3C48 dark teal cards, #AADCEA light teal secondary, #E7D7B4 beige accent, #A95933 copper, #9E9F9F/#5D5D5D grays
- Primary: Renfe red (357 100% 45%)
- Background: hsl(0 0% 3%), Card: hsl(193 50% 10%)
- Border: hsl(193 30% 16%), Muted text: hsl(0 0% 62%)
- Secondary: hsl(197 58% 79%) light teal, Accent: hsl(42 51% 80%) beige
- Labels: text-[10px] font-semibold uppercase tracking-[0.2em]
- KPI values: text-3xl font-extrabold tracking-tight
- Delay colors: green hsl(160 60% 45%), beige hsl(42 51% 80%), red hsl(357 100% 45%)
- Chart grid: hsl(193 30% 16%), axis: hsl(0 0% 50%)
- No serif fonts, no gradients, no animations
- Filters apply automatically (no "Apply" button)

## Backend
- Lovable Cloud (Supabase) with tables: rutas, circulaciones
- Public read-only RLS policies
- Computed fields (delay_minutos, tiempo_trayecto, delay_pct) are frontend-only
