// Cálculos puros da tela de Transações (T11): filtros, ordenação, paginação,
// totais e textos derivados. Não dependem de React nem da origem dos dados.

import { monthLabel, monthName, periodWindow, rangeLabel } from "@/lib/dashboard";
import { formatCurrency, formatPercent, parseCurrencyInput } from "@/lib/format";
import type { MonthKey } from "@/mocks/dashboard/types";
import type {
  Transaction,
  TransactionFilters,
  TransactionsPeriod,
  TypeFilter,
} from "@/mocks/transactions/types";

// Lista provisória de categorias (C6). Receitas ainda não têm taxonomia (C25).
export const EXPENSE_CATEGORIES = [
  "Alimentação",
  "Moradia",
  "Transporte",
  "Saúde",
  "Educação",
  "Lazer",
  "Assinaturas",
  "Compras",
  "Dívidas",
  "Outros",
];
export const INCOME_CATEGORY = "Receita";
// Rótulo dos lançamentos reais sem categoria na Gold (classificação pendente).
export const UNCATEGORIZED = "Sem categoria";

// Tamanho de página do protótipo (C24: não definido nos requisitos).
export const PAGE_SIZE = 12;

export const DEFAULT_FILTERS: TransactionFilters = {
  period: "mes",
  category: null,
  type: "todos",
  min: null,
  max: null,
};

const PERIODS: TransactionsPeriod[] = ["mes", "3m", "6m"];
const TYPES: TypeFilter[] = ["todos", "receitas", "despesas"];

export function isExpense(item: Transaction): boolean {
  return item.amount < 0;
}

// Meses cobertos por cada opção do filtro de período.
export function periodMonths(period: TransactionsPeriod, currentMonth: MonthKey): MonthKey[] {
  return periodWindow(period, currentMonth);
}

// "nov/2026" ou "set–nov/2026"
export function periodShortLabel(months: MonthKey[]): string {
  const last = months[months.length - 1];
  if (months.length === 1) return monthLabel(last);
  return `${monthName(months[0]).slice(0, 3)}–${monthLabel(last)}`;
}

// "novembro/2026" ou "set–nov/2026", para frases.
export function periodLongLabel(months: MonthKey[]): string {
  const last = months[months.length - 1];
  if (months.length === 1) return `${monthName(last)}/${last.slice(0, 4)}`;
  return periodShortLabel(months);
}

export function periodRangeLabel(months: MonthKey[]): string {
  return rangeLabel(months);
}

export function periodOptions(currentMonth: MonthKey) {
  const prefixes: Record<TransactionsPeriod, string> = {
    mes: "Mês atual",
    "3m": "Últimos 3 meses",
    "6m": "Últimos 6 meses",
  };
  return PERIODS.map((period) => ({
    value: period,
    label: `${prefixes[period]} · ${periodShortLabel(periodMonths(period, currentMonth))}`,
  }));
}

export function categoryOptions(categories?: string[]) {
  const names = categories
    ? [...new Set(categories.filter(Boolean))].sort((a, b) => a.localeCompare(b, "pt-BR"))
    : [...EXPENSE_CATEGORIES, INCOME_CATEGORY];
  return [
    { value: "", label: "Todas as categorias" },
    ...names.map((name) => ({ value: name, label: name })),
  ];
}

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

// Valor positivo digitado ou recebido pela URL; null quando vazio ou inválido.
export function parseAmountFilter(value: string | undefined): number | null {
  if (!value) return null;
  const parsed = parseCurrencyInput(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
}

// Filtros iniciais a partir da URL (?categoria=&tipo=&periodo=&min=&max=).
// Usado pelo Dashboard para abrir a lista já filtrada (US04.02).
export function parseFilters(
  query: Record<string, string | string[] | undefined>,
  allowAnyCategory = false,
): TransactionFilters {
  const period = first(query.periodo) as TransactionsPeriod;
  const type = first(query.tipo) as TypeFilter;
  const category = first(query.categoria)?.trim() ?? "";
  const knownCategory = category &&
    (allowAnyCategory || [...EXPENSE_CATEGORIES, INCOME_CATEGORY].includes(category))
      ? category
      : null;
  return {
    period: PERIODS.includes(period) ? period : DEFAULT_FILTERS.period,
    category: knownCategory,
    // Categoria de despesa vinda do Dashboard implica "Despesas".
    type: TYPES.includes(type)
      ? type
      : !allowAnyCategory && knownCategory && knownCategory !== INCOME_CATEGORY
        ? "despesas"
        : DEFAULT_FILTERS.type,
    min: parseAmountFilter(first(query.min)),
    max: parseAmountFilter(first(query.max)),
  };
}

export function hasActiveFilters(filters: TransactionFilters): boolean {
  return (
    filters.period !== DEFAULT_FILTERS.period ||
    filters.category !== null ||
    filters.type !== DEFAULT_FILTERS.type ||
    filters.min !== null ||
    filters.max !== null
  );
}

export type FilterKey = keyof TransactionFilters;

const TYPE_LABELS: Record<TypeFilter, string> = {
  todos: "Todos",
  receitas: "Receitas",
  despesas: "Despesas",
};

// Filter Tags: uma por filtro ativo. O período aparece sempre que há outro
// filtro, para deixar claro o recorte; só é removível quando foi alterado.
export function activeFilterTags(filters: TransactionFilters, currentMonth: MonthKey) {
  if (!hasActiveFilters(filters)) return [];
  const tags: { key: FilterKey; label: string; removable: boolean }[] = [
    {
      key: "period",
      label: `Período: ${periodShortLabel(periodMonths(filters.period, currentMonth))}`,
      removable: filters.period !== DEFAULT_FILTERS.period,
    },
  ];
  if (filters.category) {
    tags.push({ key: "category", label: `Categoria: ${filters.category}`, removable: true });
  }
  if (filters.type !== "todos") {
    tags.push({ key: "type", label: `Tipo: ${TYPE_LABELS[filters.type]}`, removable: true });
  }
  if (filters.min !== null) {
    tags.push({ key: "min", label: `Valor mínimo: ${formatCurrency(filters.min)}`, removable: true });
  }
  if (filters.max !== null) {
    tags.push({ key: "max", label: `Valor máximo: ${formatCurrency(filters.max)}`, removable: true });
  }
  return tags;
}

export function inPeriod(item: Transaction, months: MonthKey[]): boolean {
  return months.includes(item.date.slice(0, 7) as MonthKey);
}

// Aplica todos os filtros combinados (US05.02). A faixa de valor usa o módulo.
export function applyFilters(
  items: Transaction[],
  filters: TransactionFilters,
  currentMonth: MonthKey,
): Transaction[] {
  const months = periodMonths(filters.period, currentMonth);
  return items.filter((item) => {
    if (!inPeriod(item, months)) return false;
    if (filters.category && item.category !== filters.category) return false;
    if (filters.type === "receitas" && isExpense(item)) return false;
    if (filters.type === "despesas" && !isExpense(item)) return false;
    const value = Math.abs(item.amount);
    if (filters.min !== null && value < filters.min) return false;
    if (filters.max !== null && value > filters.max) return false;
    return true;
  });
}

export type SortKey = "date" | "description" | "category" | "type" | "amount";
export type SortDirection = "asc" | "desc";
export interface SortState {
  key: SortKey;
  direction: SortDirection;
}

export const DEFAULT_SORT: SortState = { key: "date", direction: "desc" };

export const SORT_LABELS: Record<SortKey, string> = {
  date: "data",
  description: "descrição",
  category: "categoria",
  type: "tipo",
  amount: "valor",
};

const collator = new Intl.Collator("pt-BR", { sensitivity: "base" });

function compare(a: Transaction, b: Transaction, key: SortKey): number {
  switch (key) {
    case "date":
      return a.date.localeCompare(b.date);
    case "description":
      return collator.compare(a.description, b.description);
    case "category":
      return collator.compare(a.category, b.category);
    case "type":
      // Despesas antes de receitas em ordem crescente (rótulo alfabético).
      return Number(!isExpense(a)) - Number(!isExpense(b));
    case "amount":
      return a.amount - b.amount;
  }
}

// Ordenação estável: empates mantêm a ordem original (mais recentes primeiro).
export function sortTransactions(items: Transaction[], sort: SortState): Transaction[] {
  const factor = sort.direction === "asc" ? 1 : -1;
  return items
    .map((item, index) => ({ item, index }))
    .sort((a, b) => factor * compare(a.item, b.item, sort.key) || a.index - b.index)
    .map(({ item }) => item);
}

// Próximo estado ao clicar num cabeçalho: inverte a direção da coluna ativa;
// uma coluna nova começa em ordem crescente (data e valor, decrescente).
export function nextSort(current: SortState, key: SortKey): SortState {
  if (current.key === key) {
    return { key, direction: current.direction === "asc" ? "desc" : "asc" };
  }
  return { key, direction: key === "date" || key === "amount" ? "desc" : "asc" };
}

export function sortDescription(sort: SortState): string {
  if (sort.key === "date") {
    return sort.direction === "desc"
      ? "ordenado por data, mais recentes primeiro"
      : "ordenado por data, mais antigas primeiro";
  }
  if (sort.key === "amount") {
    return sort.direction === "desc"
      ? "ordenado por valor, do maior para o menor"
      : "ordenado por valor, do menor para o maior";
  }
  return `ordenado por ${SORT_LABELS[sort.key]}, ${sort.direction === "asc" ? "A–Z" : "Z–A"}`;
}

export function pageCount(total: number, size = PAGE_SIZE): number {
  return Math.max(1, Math.ceil(total / size));
}

export function paginate<T>(items: T[], page: number, size = PAGE_SIZE): T[] {
  return items.slice((page - 1) * size, page * size);
}

export function rangeText(page: number, total: number, size = PAGE_SIZE): string {
  if (total === 0) return "Nenhuma transação";
  const start = (page - 1) * size + 1;
  const end = Math.min(page * size, total);
  return `Mostrando ${start}–${end} de ${total} ${total === 1 ? "transação" : "transações"}`;
}

function sumAmounts(items: Transaction[]) {
  return Math.round(items.reduce((acc, item) => acc + item.amount, 0) * 100) / 100;
}

// Valor sem sinal quando é zero ("R$ 0,00"), com +/− caso contrário.
export function signedOrZero(value: number): string {
  if (Math.abs(value) < 0.005) return formatCurrency(0);
  return `${value < 0 ? "−" : "+"} ${formatCurrency(Math.abs(value))}`;
}

export interface TotalsStat {
  label: string;
  value: string;
  tone?: "positive" | "brand";
}

// Totais do cartão "Totals": refletem só as transações exibidas (US05.01).
// Filtrando por tipo, o cartão mostra a participação no total do período.
export function totalsStats(
  visible: Transaction[],
  allInPeriod: Transaction[],
  filters: TransactionFilters,
): TotalsStat[] {
  const count: TotalsStat = { label: "Transações exibidas", value: String(visible.length) };
  const periodWord = filters.period === "mes" ? "do mês" : "do período";

  if (filters.type === "todos") {
    const income = sumAmounts(visible.filter((item) => !isExpense(item)));
    const expenses = sumAmounts(visible.filter(isExpense));
    return [
      count,
      { label: "Receitas", value: signedOrZero(income), tone: income > 0 ? "positive" : undefined },
      { label: "Despesas", value: signedOrZero(expenses) },
      { label: "Saldo das transações exibidas", value: signedOrZero(income + expenses), tone: "brand" },
    ];
  }

  const expenses = filters.type === "despesas";
  const total = sumAmounts(visible);
  const base = sumAmounts(allInPeriod.filter((item) => isExpense(item) === expenses));
  const share = base === 0 ? 0 : (total / base) * 100;
  const onlyCategory = filters.category !== null && filters.min === null && filters.max === null;
  const noun = expenses ? "Despesas" : "Receitas";

  return [
    count,
    {
      label: onlyCategory ? `${noun} em ${filters.category}` : `${noun} filtradas`,
      value: signedOrZero(total),
      tone: !expenses && total > 0 ? "positive" : undefined,
    },
    {
      label: `Participação nas ${noun.toLowerCase()} ${periodWord}`,
      value: share === 0 ? "0%" : formatPercent(share),
    },
  ];
}

function valueRangeText(filters: TransactionFilters): string {
  const { min, max } = filters;
  if (min !== null && max !== null) {
    return ` entre ${formatCurrency(min)} e ${formatCurrency(max)}`;
  }
  if (min !== null) return ` a partir de ${formatCurrency(min)}`;
  if (max !== null) return ` até ${formatCurrency(max)}`;
  return "";
}

const NOUNS: Record<TypeFilter, [singular: string, plural: string]> = {
  todos: ["transação", "transações"],
  receitas: ["receita", "receitas"],
  despesas: ["despesa", "despesas"],
};

function subjectText(filters: TransactionFilters, count = 2): string {
  const noun = NOUNS[filters.type][count === 1 ? 0 : 1];
  return filters.category ? `${noun} de ${filters.category}` : noun;
}

// Subtítulo da lista filtrada: "9 despesas de Alimentação em novembro/2026".
export function filteredSubtitle(
  count: number,
  filters: TransactionFilters,
  months: MonthKey[],
): string {
  return `${count} ${subjectText(filters, count)}${valueRangeText(filters)} em ${periodLongLabel(months)}`;
}

// Mensagem do estado "Sem resultados".
export function noResultsText(filters: TransactionFilters, months: MonthKey[]): string {
  return `Não há ${subjectText(filters)}${valueRangeText(filters)} em ${periodLongLabel(
    months,
  )}. Remova algum filtro ou limpe todos para ver a lista completa.`;
}

// Chave usada para "as próximas classificações": a descrição sem o número
// da parcela ("PAG*LOJAXYZ 3/5" vira "PAG*LOJAXYZ").
export function merchantKey(description: string): string {
  return description.replace(/\s+\d+\/\d+$/, "");
}

export function lowConfidenceText(items: Transaction[]): string | null {
  if (items.length === 0) return null;
  if (items.length === 1) {
    const [item] = items;
    return `1 classificação automática com confiança baixa: “${item.description}” foi classificada como ${item.category}. Clique na categoria para corrigir.`;
  }
  return `${items.length} classificações automáticas com confiança baixa. Clique na categoria para corrigir.`;
}
