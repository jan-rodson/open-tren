# Memory: index.md
Updated: now

OpenTren - Spanish railway punctuality dashboard (Renfe)

## Design System
- Dark mode only, editorial/magazine aesthetic inspired by Voyager template
- Primary: Renfe red #E3000F (357 100% 45%)
- Background: #0F1117 (228 15% 7%), Card: hsl(230 18% 11%)
- Muted text: hsl(220 9% 52%)
- Display font: Playfair Display (serif) for h1-h3
- Body font: Inter (sans-serif)
- Labels: uppercase, tracking-[0.15em], text-xs
- Delay colors: green #22C55E (≤2min), yellow #EAB308 (2-10min), red #E3000F (>10min)
- Spacing: generous px-8/md:px-12, py-6/py-8
- No gradients, no animations

## Backend
- Lovable Cloud (Supabase) with tables: rutas, circulaciones
- Public read-only RLS policies
- Computed fields (delay_minutos, tiempo_trayecto, delay_pct) are frontend-only
