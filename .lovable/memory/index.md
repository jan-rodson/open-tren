# Memory: index.md
Updated: now

OpenTren - Spanish railway punctuality dashboard (Renfe)

## Design System
- Dark mode only, no gradients, no animations
- Style: minimal editorial (The Pudding inspiration)
- Display font: Space Grotesk (logo, stats)
- Body font: Inter
- Logo: "opentren" lowercase, "open" in foreground, "tren" in muted
- Nav: uppercase, 11px, wide tracking
- Primary: Renfe red #E3000F (357 100% 45%)
- Background: #0F1117 (228 15% 7%), Card: #1A1D27 (230 18% 13%)
- Muted text: #6B7280 (220 9% 46%)
- Delay colors: green #22C55E (≤2min), yellow #EAB308 (2-10min), red #E3000F (>10min)

## Backend
- Lovable Cloud (Supabase) with tables: rutas, circulaciones
- Public read-only RLS policies
- Edge function: ai-chat (proxies Lovable AI gateway)
- Computed fields (delay_minutos, tiempo_trayecto, delay_pct) are frontend-only
