// Resumo das importações do usuário para a sidebar (GET /imports).

import { listImports, type ImportResponse } from "@/lib/api";

// A API devolve created_at (ImportOut), mas o tipo de lib/api.ts ainda não o declara.
type ImportWithDate = ImportResponse & { created_at?: string };

// Importações que não chegaram a gerar lançamentos não contam como "última".
const FAILED_STATUSES = new Set(["failed", "rejected"]);

// Data local (aaaa-mm-dd) da importação mais recente, ou null se não houver.
export function latestImportDate(imports: ImportWithDate[]): string | null {
  const times = imports
    .filter((item) => !FAILED_STATUSES.has(item.status) && item.created_at)
    .map((item) => new Date(item.created_at as string).getTime())
    .filter((time) => !Number.isNaN(time));
  if (times.length === 0) return null;

  const date = new Date(Math.max(...times));
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export async function fetchLatestImportDate(): Promise<string | null> {
  return latestImportDate(await listImports());
}

export interface ImportsSummary {
  count: number;
  lastDate: string | null; // aaaa-mm-dd
}

// Quantidade de importações e data da mais recente (Perfil e telas em desenvolvimento).
export async function fetchImportsSummary(): Promise<ImportsSummary> {
  const imports = await listImports();
  return { count: imports.length, lastDate: latestImportDate(imports) };
}
