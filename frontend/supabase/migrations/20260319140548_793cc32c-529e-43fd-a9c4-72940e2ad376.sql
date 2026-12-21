-- Add temporary INSERT policies for data import
CREATE POLICY "Allow insert for rutas" ON public.rutas FOR INSERT WITH CHECK (true);
CREATE POLICY "Allow insert for circulaciones" ON public.circulaciones FOR INSERT WITH CHECK (true);