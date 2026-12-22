import { createClient } from '@supabase/supabase-js';
import type { Database } from './types';

declare global {
  interface Window {
    /** Variables de entorno inyectadas en tiempo de ejecución por el contenedor (ver public/env.js). */
    __ENV__?: Record<string, string | undefined>;
  }
}

// En desarrollo (`npm run dev`) se usan las variables VITE_* de Vite.
// En el contenedor la API está en la misma dirección que la web y /env.js da la clave.
const runtime = typeof window !== 'undefined' ? window.__ENV__ : undefined;
const SUPABASE_URL =
  runtime?.VITE_SUPABASE_URL ?? import.meta.env.VITE_SUPABASE_URL ?? window.location.origin;
const SUPABASE_PUBLISHABLE_KEY =
  runtime?.VITE_SUPABASE_PUBLISHABLE_KEY ?? import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

if (!SUPABASE_URL || !SUPABASE_PUBLISHABLE_KEY) {
  throw new Error(
    'Falta la configuración de Supabase: define VITE_SUPABASE_URL y VITE_SUPABASE_PUBLISHABLE_KEY.'
  );
}

// Import the supabase client like this:
// import { supabase } from "@/integrations/supabase/client";

export const supabase = createClient<Database>(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, {
  auth: {
    storage: localStorage,
    persistSession: true,
    autoRefreshToken: true,
  }
});
