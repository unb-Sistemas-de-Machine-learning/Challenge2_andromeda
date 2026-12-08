// Dashboard real (T7) a partir dos mesmos lançamentos da tela de Transações.
// Tudo é calculado dos extratos importados; o que depende de API inexistente
// (alertas, recorrências, objetivos, recomendações) fica de fora.

import {
  categoryInsight,
  monthLabel,
  monthName,
  monthRange,
} from "@/lib/dashboard";
import { routes } from "@/lib/routes";
import { fetchImportedTransactions, type ImportedTransactions } from "@/lib/transactionsApi";
import type {
  CategorySpending,
  EvolutionChart,
  EvolutionNotice,
  MonthKey,
  MonthlyTotals,
  PeriodKey,
  RealDashboard,
  TransactionItem,
} from "@/mocks/dashboard/types";
import type { Transaction } from "@/mocks/transactions/types";

export const PENDING_CATEGORY = "Aguardando classificação";

// Quantidade de lançamentos exibidos em "Últimas transações".
const RECENT_LIMIT = 8;
// Meses exibidos no gráfico de evolução (o mesmo do protótipo).
const EVOLUTION_MONTHS = 6;

export type RealDashboardResult =
  | { kind: "sem-importacoes" }
  // Há importações, mas nenhuma terminou o processamento.
  | { kind: "processando" }
  | { kind: "dados"; data: RealDashboard };

const monthOf = (item: Transaction) => item.date.slice(0, 7) as MonthKey;
const roundCents = (value: number) => Math.round(value * 100) / 100;
const classified = (item: Transaction) => item.classification === "da-api";

// Receitas e despesas de cada mês, do primeiro mês importado ao mais recente.
// Meses sem lançamentos entram zerados para a série ficar contínua.
function monthlyTotals(transactions: Transaction[], months: MonthKey[]): MonthlyTotals[] {
  const series = monthRange(months[0], months[months.length - 1]).map((month) => ({
    month,
    income: 0,
    expenses: 0,
  }));
  const byMonth = new Map(series.map((item) => [item.month, item]));
  for (const item of transactions) {
    const totals = byMonth.get(monthOf(item));
    if (!totals) continue;
    if (item.amount > 0) totals.income += item.amount;
    else totals.expenses += -item.amount;
  }
  return series.map((item) => ({
    ...item,
    income: roundCents(item.income),
    expenses: roundCents(item.expenses),
  }));
}

// Despesas classificadas por categoria nos meses informados.
function expensesByCategory(transactions: Transaction[], months: MonthKey[]) {
  const result: Record<string, number[]> = {};
  for (const item of transactions) {
    const index = months.indexOf(monthOf(item));
    if (index < 0 || item.amount >= 0 || !classified(item)) continue;
    result[item.category] ??= months.map(() => 0);
    result[item.category][index] = roundCents(result[item.category][index] - item.amount);
  }
  return result;
}

function evolution(
  transactions: Transaction[],
  series: MonthlyTotals[],
): EvolutionChart | EvolutionNotice {
  if (series.length < 2) {
    const only = series[0].month;
    return {
      kind: "notice",
      subtitle: "Receitas e despesas por mês",
      notice: {
        icon: "line-chart",
        title: "A evolução aparece a partir de 2 meses de dados",
        description: `Seus extratos cobrem apenas ${monthName(only)}/${only.slice(0, 4)}. Importe extratos de meses anteriores para comparar receitas e despesas ao longo do tempo.`,
        progress: { current: 1, total: 2, unit: "meses" },
        action: { label: "Importar meses anteriores", href: routes.importar },
      },
    };
  }

  const window = series.slice(-EVOLUTION_MONTHS);
  const months = window.map((item) => item.month);
  const byCategory = expensesByCategory(transactions, months);
  const categories = Object.keys(byCategory).sort(
    (a, b) => byCategory[b].reduce((x, y) => x + y, 0) - byCategory[a].reduce((x, y) => x + y, 0),
  );

  return {
    kind: "chart",
    subtitle: `Receitas e despesas · últimos ${months.length} meses`,
    months,
    categories,
    expensesByCategory: byCategory,
    insight: categoryInsight(
      "Despesas",
      window.map((item) => item.expenses),
      months[months.length - 1],
    ),
  };
}

// Janelas fixas só quando o histórico cobre todos os meses delas: um período
// sem dados apareceria zerado.
function availablePeriods(monthsCount: number): PeriodKey[] {
  return [
    "mes",
    ...(monthsCount >= 3 ? (["3m"] as const) : []),
    ...(monthsCount >= 6 ? (["6m"] as const) : []),
    "personalizado",
  ];
}

function recentTransactions(transactions: Transaction[], month: MonthKey): TransactionItem[] {
  return transactions
    .filter((item) => monthOf(item) === month)
    .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id))
    .slice(0, RECENT_LIMIT)
    .map((item) => ({
      id: item.id,
      date: item.date,
      description: item.description,
      source: item.source ?? "",
      category: classified(item) ? item.category : PENDING_CATEGORY,
      amount: item.amount,
    }));
}

export function buildRealDashboard({
  imports,
  transactions,
  months,
}: ImportedTransactions): RealDashboardResult {
  if (imports.length === 0) return { kind: "sem-importacoes" };
  if (transactions.length === 0) return { kind: "processando" };

  const series = monthlyTotals(transactions, months);
  const currentMonth = series[series.length - 1].month;
  const inMonth = transactions.filter((item) => monthOf(item) === currentMonth);
  const categories: CategorySpending[] = Object.entries(
    expensesByCategory(inMonth, [currentMonth]),
  ).map(([name, values]) => ({ name, value: values[0] }));

  return {
    kind: "dados",
    data: {
      state: "real",
      greeting: `Este é o resumo das suas finanças em ${monthName(currentMonth)} de ${currentMonth.slice(0, 4)}, calculado a partir dos extratos importados.`,
      monthlyTotals: series,
      currentMonth,
      availablePeriods: availablePeriods(series.length),
      periodNote:
        series.length === 1
          ? "primeiro mês importado, sem período anterior"
          : `extratos importados desde ${monthLabel(series[0].month)}`,
      evolution: evolution(transactions, series),
      categories,
      hasCategories: transactions.some(classified),
      uncategorizedExpenses: roundCents(
        inMonth
          .filter((item) => item.amount < 0 && !classified(item))
          .reduce((sum, item) => sum - item.amount, 0),
      ),
      transactions: {
        totalInMonth: inMonth.length,
        monthLabel: monthName(currentMonth),
        items: recentTransactions(transactions, currentMonth),
        pendingClassification: inMonth.filter((item) => !classified(item)).length,
      },
      disclaimer:
        "Valores calculados a partir dos extratos importados. Categorias, alertas, recorrências, objetivos e recomendações aparecem aqui quando os serviços correspondentes estiverem disponíveis. As análises não constituem consultoria financeira.",
    },
  };
}

export async function fetchRealDashboard(): Promise<RealDashboardResult> {
  return buildRealDashboard(await fetchImportedTransactions());
}

