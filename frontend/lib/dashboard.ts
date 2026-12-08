// Cálculos puros do Dashboard: janelas de período, totais e comparações.

import { formatCurrency, formatPercent } from "@/lib/format";
import type {
  AlertItem,
  CategorySpending,
  EvolutionChart,
  MonthKey,
  MonthlyTotals,
  PeriodKey,
} from "@/mocks/dashboard/types";

const MONTH_NAMES = [
  "janeiro",
  "fevereiro",
  "março",
  "abril",
  "maio",
  "junho",
  "julho",
  "agosto",
  "setembro",
  "outubro",
  "novembro",
  "dezembro",
];

function splitMonth(month: MonthKey): [number, number] {
  const [year, m] = month.split("-").map(Number);
  return [year, m];
}

function toMonthKey(year: number, month: number): MonthKey {
  return `${year}-${String(month).padStart(2, "0")}` as MonthKey;
}

// Soma (ou subtrai) meses de uma chave "aaaa-mm".
export function addMonths(month: MonthKey, delta: number): MonthKey {
  const [year, m] = splitMonth(month);
  const index = year * 12 + (m - 1) + delta;
  return toMonthKey(Math.floor(index / 12), (index % 12) + 1);
}

// Lista de meses de `from` até `to`, inclusive.
export function monthRange(from: MonthKey, to: MonthKey): MonthKey[] {
  const months: MonthKey[] = [];
  let cursor = from;
  while (cursor <= to) {
    months.push(cursor);
    cursor = addMonths(cursor, 1);
  }
  return months;
}

// "novembro"
export function monthName(month: MonthKey): string {
  return MONTH_NAMES[splitMonth(month)[1] - 1];
}

// "nov/2026"
export function monthLabel(month: MonthKey): string {
  const [year, m] = splitMonth(month);
  return `${MONTH_NAMES[m - 1].slice(0, 3)}/${year}`;
}

// "Nov"
export function monthAbbr(month: MonthKey): string {
  const name = monthName(month).slice(0, 3);
  return name.charAt(0).toUpperCase() + name.slice(1);
}

function lastDayOfMonth(month: MonthKey): number {
  const [year, m] = splitMonth(month);
  return new Date(Date.UTC(year, m, 0)).getUTCDate();
}

// "01/11/2026 – 30/11/2026"
export function rangeLabel(window: MonthKey[]): string {
  const first = window[0];
  const last = window[window.length - 1];
  const [fy, fm] = splitMonth(first);
  const [ly, lm] = splitMonth(last);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `01/${pad(fm)}/${fy} – ${lastDayOfMonth(last)}/${pad(lm)}/${ly}`;
}

// Janela de meses de cada opção do filtro de período.
export function periodWindow(
  period: PeriodKey,
  currentMonth: MonthKey,
  custom?: { from: MonthKey; to: MonthKey },
): MonthKey[] {
  switch (period) {
    case "mes":
      return [currentMonth];
    case "3m":
      return monthRange(addMonths(currentMonth, -2), currentMonth);
    case "6m":
      return monthRange(addMonths(currentMonth, -5), currentMonth);
    case "personalizado": {
      if (!custom) return [currentMonth];
      const [from, to] =
        custom.from <= custom.to
          ? [custom.from, custom.to]
          : [custom.to, custom.from];
      return monthRange(from, to);
    }
  }
}

// Variação percentual; null quando não há base de comparação.
export function percentChange(current: number, previous: number): number | null {
  if (previous === 0) return null;
  return ((current - previous) / Math.abs(previous)) * 100;
}

export interface Totals {
  income: number;
  expenses: number;
  balance: number;
}

export interface PeriodSummary {
  window: MonthKey[];
  current: Totals;
  // null quando a série não cobre o período anterior inteiro.
  previous: Totals | null;
  previousLabel: string;
}

function roundCents(value: number): number {
  return Math.round(value * 100) / 100;
}

function sumWindow(
  series: MonthlyTotals[],
  window: MonthKey[],
): Totals | null {
  const byMonth = new Map(series.map((item) => [item.month, item]));
  let income = 0;
  let expenses = 0;
  for (const month of window) {
    const item = byMonth.get(month);
    if (!item) return null;
    income += item.income;
    expenses += item.expenses;
  }
  return {
    income: roundCents(income),
    expenses: roundCents(expenses),
    balance: roundCents(income - expenses),
  };
}

// Totais do período e do período imediatamente anterior, de mesmo tamanho.
export function summarizePeriod(
  series: MonthlyTotals[],
  window: MonthKey[],
): PeriodSummary {
  const current = sumWindow(series, window) ?? {
    income: 0,
    expenses: 0,
    balance: 0,
  };
  const previousWindow = window.map((month) => addMonths(month, -window.length));
  const previous = sumWindow(series, previousWindow);
  const previousLabel =
    previousWindow.length === 1
      ? monthName(previousWindow[0])
      : `${monthLabel(previousWindow[0])}–${monthLabel(
          previousWindow[previousWindow.length - 1],
        )}`;

  return { window, current, previous, previousLabel };
}

export interface RankedCategory extends CategorySpending {
  percent: number;
  highlight: boolean;
}

// Ordena do maior para o menor, calcula o % e destaca a maior (US04.02).
export function rankCategories(items: CategorySpending[]): RankedCategory[] {
  const total = items.reduce((sum, item) => sum + item.value, 0);
  return [...items]
    .sort((a, b) => b.value - a.value)
    .map((item, index) => ({
      ...item,
      percent: total > 0 ? (item.value / total) * 100 : 0,
      highlight: index === 0,
    }));
}

// Categorias do período. O mês atual usa o fechamento do mês; janelas maiores
// somam o detalhamento mensal disponível no gráfico de evolução.
export function categoriesForWindow(
  window: MonthKey[],
  currentMonth: MonthKey,
  currentCategories: CategorySpending[],
  evolution: EvolutionChart | null,
): { items: CategorySpending[]; partial: boolean } {
  if (window.length === 1 && window[0] === currentMonth) {
    return { items: currentCategories, partial: false };
  }
  if (!evolution) return { items: [], partial: true };

  const indexes = window
    .map((month) => evolution.months.indexOf(month))
    .filter((index) => index >= 0);
  const items = evolution.categories.map((name) => ({
    name,
    value: roundCents(
      indexes.reduce(
        (sum, index) => sum + evolution.expensesByCategory[name][index],
        0,
      ),
    ),
  }));

  return {
    items: items.filter((item) => item.value > 0),
    partial: indexes.length < window.length,
  };
}

// Alertas cuja data está dentro da janela de meses.
export function alertsInWindow(items: AlertItem[], window: MonthKey[]) {
  return items.filter((item) =>
    window.includes(item.date.slice(0, 7) as MonthKey),
  );
}

// Escala "redonda" do eixo Y: 4 intervalos (ex.: 0 a R$ 8 mil, de 2 em 2 mil).
export function niceScale(max: number, intervals = 4) {
  const raw = Math.max(max, 1) / intervals;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step =
    [1, 2, 2.5, 5, 10].map((factor) => factor * magnitude).find((value) => value >= raw) ??
    10 * magnitude;
  const top = step * intervals;
  const ticks = Array.from({ length: intervals + 1 }, (_, index) => top - step * index);
  return { top, ticks };
}

// Texto de apoio do gráfico quando uma categoria é selecionada.
export function categoryInsight(name: string, values: number[], month: MonthKey) {
  const last = values[values.length - 1];
  const average = values.reduce((sum, value) => sum + value, 0) / values.length;
  const change = percentChange(last, average);
  const comparison =
    change === null || Math.abs(change) < 0.05
      ? "em linha com a média"
      : `${formatPercent(Math.abs(change))} ${change > 0 ? "acima" : "abaixo"} da média`;

  return `${name} em ${monthName(month)}: ${formatCurrency(last)}, ${comparison} dos últimos ${values.length} meses (${formatCurrency(roundCents(average))}).`;
}
