# Memory: index.md
Updated: now

OpenTren - Spanish railway punctuality dashboard (Renfe)

## Design System
- Dark mode only, biotxai-inspired clean clinical aesthetic
- Font: Inter (sans-serif), weights 300-900
- Fully neutral palette — NO tinted cards
- Background: hsl(0 0% 4%), Card: hsl(0 0% 8%), Border: hsl(0 0% 14%)
- Foreground: hsl(0 0% 96%), Muted: hsl(0 0% 45%)
- Primary: white-on-dark (hsl(0 0% 96%)) — NOT red
- Data colors: red hsl(4 80% 52%), blue hsl(207 70% 55%), green hsl(152 55% 50%), amber hsl(38 65% 60%), copper hsl(21 54% 50%)
- Delay: green (≤2min), amber (2-10min), red (>10min) — shown as dots in table
- Charts: no card wrappers, just label + chart. Grid separated by 1px border lines
- Labels: text-xs font-medium text-muted-foreground (NOT uppercase)
- KPIs: inline flex, no cards, text-2xl font-bold
- Filters: inline compact h-8 selects, no labels above, bg-transparent
- No gradients, no animations, no card borders on charts
- Filters apply automatically (no "Apply" button)

## Backend
- Lovable Cloud (Supabase) with tables: rutas, circulaciones
- Public read-only RLS policies
- Computed fields (delay_minutos, tiempo_trayecto, delay_pct) are frontend-only
