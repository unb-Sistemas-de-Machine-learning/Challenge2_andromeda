// Transações reais (T11) a partir dos endpoints de importação. Ainda não existe
// um endpoint consolidado (C36): a lista junta os lançamentos de cada
// importação processada, sem repetir o mesmo transaction_id.

import { getImportTransactions, listImports, type ImportResponse } from "@/lib/api";
import { periodShortLabel, UNCATEGORIZED } from "@/lib/transactions";
import type { MonthKey } from "@/mocks/dashboard/types";
import type { Transaction, TransactionsDataset } from "@/mocks/transactions/types";

// Mesmos status em que o StatementImporter oferece "Ver lançamentos".
const READY_STATUSES = new Set(["silver_ready", "classified", "done"]);

export function currentMonthKey(date = new Date()): MonthKey {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}` as MonthKey;
}

export const EMPTY_TRANSACTIONS: TransactionsDataset = {
  currentMonth: currentMonthKey(),
  importSummary: "Nenhum extrato importado",
  transactions: [],
};

function summary(imports: ImportResponse[], ready: number, months: MonthKey[]): string {
  if (imports.length === 0) return "Nenhum extrato importado";
  if (ready === 0) return "Nenhum extrato processado ainda";
  const count = ready === 1 ? "1 extrato importado" : `${ready} extratos importados`;
  return `${count} (${periodShortLabel(months)})`;
}

export interface ImportedTransactions {
  imports: ImportResponse[];
  // Importações já processadas (com lançamentos disponíveis).
  readyCount: number;
  transactions: Transaction[];
  // Meses com lançamentos, em ordem crescente.
  months: MonthKey[];
}

// Lançamentos reais do usuário, sem repetir o mesmo transaction_id. Também é a
// base do Dashboard (lib/dashboardApi.ts).
export async function fetchImportedTransactions(): Promise<ImportedTransactions> {
  const imports = await listImports();
  const ready = imports.filter((item) => READY_STATUSES.has(item.status));
  const batches = await Promise.all(
    ready.map(async (item) => ({ item, rows: await getImportTransactions(item.import_id) })),
  );

  // Um lançamento pode aparecer em mais de uma importação da mesma conta.
  const byId = new Map<string, Transaction>();
  for (const { item, rows } of batches) {
    for (const row of rows) {
      if (byId.has(row.transaction_id)) continue;
      byId.set(row.transaction_id, {
        id: row.transaction_id,
        date: row.data,
        description: row.nome,
        source: `Conta ${item.account_key}`,
        // Sem predição na Gold a categoria vem nula: nada é inventado.
        category: row.categoria ?? UNCATEGORIZED,
        classification: row.classified ? "da-api" : "sem-categoria",
        amount: Number(row.valor),
        personCounterpartyId: row.person_counterparty_id ?? undefined,
        personName: row.person_name ?? undefined,
      });
    }
  }

  const transactions = [...byId.values()];
  const months = [...new Set(transactions.map((item) => item.date.slice(0, 7) as MonthKey))].sort();
  return { imports, readyCount: ready.length, transactions, months };
}

export async function fetchTransactionsDataset(): Promise<TransactionsDataset> {
  const { imports, readyCount, transactions, months } = await fetchImportedTransactions();
  const span = months.length > 1 ? [months[0], months[months.length - 1]] : months;

  return {
    // "Mês atual" do filtro: o mês mais recente com lançamentos importados.
    currentMonth: months[months.length - 1] ?? currentMonthKey(),
    importSummary: summary(imports, readyCount, span),
    transactions,
  };
}
