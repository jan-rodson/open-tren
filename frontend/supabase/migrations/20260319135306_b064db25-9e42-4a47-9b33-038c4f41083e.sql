-- Create rutas table
CREATE TABLE public.rutas (
  route_id TEXT PRIMARY KEY,
  tipo_servicio TEXT,
  origen_nombre TEXT,
  destino_nombre TEXT
);

-- Create circulaciones table
CREATE TABLE public.circulaciones (
  trip_id TEXT PRIMARY KEY,
  codigo_tren TEXT,
  fecha DATE,
  route_id TEXT REFERENCES public.rutas(route_id),
  hora_salida TIME,
  hora_llegada TIME,
  delay_segundos INTEGER,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- Enable RLS
ALTER TABLE public.rutas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.circulaciones ENABLE ROW LEVEL SECURITY;

-- Public read access (dashboard is public)
CREATE POLICY "Public read access for rutas" ON public.rutas FOR SELECT USING (true);
CREATE POLICY "Public read access for circulaciones" ON public.circulaciones FOR SELECT USING (true);

-- Indexes
CREATE INDEX idx_circulaciones_route_id ON public.circulaciones(route_id);
CREATE INDEX idx_circulaciones_fecha ON public.circulaciones(fecha);
CREATE INDEX idx_rutas_origen ON public.rutas(origen_nombre);
CREATE INDEX idx_rutas_destino ON public.rutas(destino_nombre);