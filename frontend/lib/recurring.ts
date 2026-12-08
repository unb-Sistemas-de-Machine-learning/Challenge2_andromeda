// Cálculos puros da tela Recorrentes e assinaturas (T12): totais, ordenação e
// textos derivados. Não dependem de React nem da origem dos dados.

import { formatCurrency, formatDateShort, formatPercent } from "@/lib/format";
import type { RecurringItem, RecurringSuggestion } from "@/mocks/recurring/types";

// Ordenadas pelo valor médio, do maior para o menor.
export function sortByAverage(items: RecurringItem[]): RecurringItem[] {
  return [...items].sort((a, b) => b.average - a.average);
}

// Total mensal: soma só das recorrências confirmadas (US05.03).
export function monthlyTotal(items: RecurringItem[]): number {
  return Math.round(items.reduce((acc, item) => acc + item.average, 0) * 100) / 100;
}

export function shareOfExpenses(total: number, monthExpenses: number): string {
  return monthExpenses > 0 ? formatPercent((total / monthExpenses) * 100) : "0%";
}

// "Mensal · dia 05"
export function frequencyLabel(day: number): string {
  return `Mensal · dia ${String(day).padStart(2, "0")}`;
}

// "3 cobranças de R$ 7,90 em intervalos mensais (08/09, 08/10 e 08/11), com descrição semelhante."
export function suggestionEvidence(suggestion: RecurringSuggestion): string {
  const dates = suggestion.charges.map(formatDateShort);
  const list =
    dates.length > 1 ? `${dates.slice(0, -1).join(", ")} e ${dates[dates.length - 1]}` : dates[0];
  return `${suggestion.charges.length} cobranças de ${formatCurrency(
    suggestion.amount,
  )} em intervalos mensais (${list}), com descrição semelhante.`;
}

// Converte uma sugestão confirmada em recorrência da tabela.
export function suggestionToItem(suggestion: RecurringSuggestion): RecurringItem {
  return {
    id: suggestion.id,
    name: suggestion.name,
    meta: suggestion.meta,
    average: suggestion.amount,
    dayOfMonth: suggestion.dayOfMonth,
    lastCharge: suggestion.charges[suggestion.charges.length - 1],
    origin: "detected",
    originNote: `${suggestion.charges.length} cobranças mensais · confirmada por você agora`,
  };
}
