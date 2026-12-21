import { useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Header } from "@/components/dashboard/Header";
import { Footer } from "@/components/dashboard/Footer";

function parseCSV(text: string): Record<string, string>[] {
  const lines = text.trim().split("\n");
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const values = line.split(",");
    const obj: Record<string, string> = {};
    headers.forEach((h, i) => {
      obj[h.trim()] = values[i]?.trim() ?? "";
    });
    return obj;
  });
}

async function importTable(
  table: string,
  csv: string,
  setLog: React.Dispatch<React.SetStateAction<string[]>>
) {
  const rows = parseCSV(csv);
  setLog((l) => [...l, `Parsed ${rows.length} rows for ${table}`]);

  const chunkSize = 500;
  const lines = csv.trim().split("\n");
  const header = lines[0];

  for (let i = 1; i < lines.length; i += chunkSize) {
    const chunk = [header, ...lines.slice(i, i + chunkSize)].join("\n");
    const { data, error } = await supabase.functions.invoke("import-csv", {
      body: { table, csv: chunk },
    });

    if (error) {
      setLog((l) => [...l, `❌ Error batch ${Math.floor(i / chunkSize)}: ${error.message}`]);
      return false;
    }
    setLog((l) => [
      ...l,
      `✅ Batch ${Math.floor(i / chunkSize) + 1}: ${data?.count ?? "?"} rows`,
    ]);
  }
  setLog((l) => [...l, `✅ ${table} import complete!`]);
  return true;
}

const ImportPage = () => {
  const [log, setLog] = useState<string[]>([]);
  const [importing, setImporting] = useState(false);

  const handleFile = async (table: string, file: File) => {
    setImporting(true);
    setLog((l) => [...l, `Reading ${file.name}...`]);
    const text = await file.text();
    await importTable(table, text, setLog);
    setImporting(false);
  };

  return (
    <div className="min-h-screen bg-background flex flex-col">
      <Header />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <div className="flex-1 px-6 md:px-10 py-8">
        <h1 className="text-xl font-bold text-foreground mb-6">Importar CSV</h1>

        <div className="grid gap-4 md:grid-cols-2 max-w-2xl">
          <Card className="p-4">
            <h2 className="font-semibold text-foreground mb-2">1. Rutas</h2>
            <p className="text-sm text-muted-foreground mb-3">Importar primero</p>
            <input
              type="file"
              accept=".csv"
              disabled={importing}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFile("rutas", f);
              }}
              className="text-sm text-foreground"
            />
          </Card>

          <Card className="p-4">
            <h2 className="font-semibold text-foreground mb-2">2. Circulaciones</h2>
            <p className="text-sm text-muted-foreground mb-3">Importar después de rutas</p>
            <input
              type="file"
              accept=".csv"
              disabled={importing}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFile("circulaciones", f);
              }}
              className="text-sm text-foreground"
            />
          </Card>
        </div>

        <Card className="mt-6 p-4 max-w-2xl">
          <h3 className="font-semibold text-foreground mb-2">Log</h3>
          <div className="font-mono text-xs text-muted-foreground space-y-1 max-h-96 overflow-auto">
            {log.length === 0 && <p>Esperando archivos...</p>}
            {log.map((l, i) => (
              <p key={i}>{l}</p>
            ))}
            {importing && <p className="animate-pulse">Importando...</p>}
          </div>
        </Card>
      </div>
      <Footer />
    </div>
  );
};

export default ImportPage;
