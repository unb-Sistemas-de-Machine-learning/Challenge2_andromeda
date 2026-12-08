// Recorrências demonstrativas da Marina (Figma 107:312), derivadas do Perfil
// Financeiro e das transações importadas para manter os valores consistentes:
// total confirmado de R$ 1.601,80 (37,1% das despesas de novembro/2026).

import { monthLabel } from "@/lib/dashboard";
import { formatDateShort } from "@/lib/format";
import { monthlyTotals } from "@/mocks/dashboard/filled";
import type { MonthKey } from "@/mocks/dashboard/types";
import { marinaProfile } from "@/mocks/profile/marina";
import type { FixedExpense } from "@/mocks/profile/types";
import { marinaTransactions } from "@/mocks/transactions/marina";
import type { Transaction } from "@/mocks/transactions/types";

import type { RecurringDataset, RecurringItem, RecurringSuggestion } from "./types";

const REFERENCE_MONTH: MonthKey = "2026-11";
const MONTHS_REQUIRED = 3;

function chargesOf(name: string, months?: MonthKey[]): Transaction[] {
  return marinaTransactions.transactions
    .filter((item) => item.description === name && item.amount < 0)
    .filter((item) => !months || months.includes(item.date.slice(0, 7) as MonthKey))
    .sort((a, b) => a.date.localeCompare(b.date));
}

function metaOf(expense: FixedExpense, charges: Transaction[]): string {
  const category = charges[0]?.category ?? "Outros";
  return expense.type === "aluguel" ? `${category} · aluguel` : category;
}

// Média por cobrança, sem contar possíveis duplicidades.
function averageOf(charges: Transaction[]): number {
  const valid = charges.filter((item) => !item.possibleDuplicate);
  const total = valid.reduce((acc, item) => acc + Math.abs(item.amount), 0);
  return Math.round((total / Math.max(valid.length, 1)) * 100) / 100;
}

function manualNote(charges: Transaction[]): string {
  const duplicate = charges.find((item) => item.possibleDuplicate);
  if (duplicate) {
    const sameDay = charges.filter((item) => item.date === duplicate.date).length;
    return `Informado no perfil · ${sameDay} cobranças em ${formatDateShort(duplicate.date)}, veja o alerta`;
  }
  return `Informado no perfil · encontrado nos extratos desde ${monthLabel(
    charges[0].date.slice(0, 7) as MonthKey,
  )}`;
}

function toItem(
  expense: FixedExpense,
  charges: Transaction[],
  originNote: (charges: Transaction[]) => string,
): RecurringItem {
  const last = charges[charges.length - 1];
  return {
    id: expense.id,
    name: expense.name,
    meta: metaOf(expense, charges),
    average: charges.length > 0 ? averageOf(charges) : expense.amount,
    dayOfMonth: last ? Number(last.date.slice(8, 10)) : (expense.dueDay ?? 1),
    lastCharge: last?.date ?? "",
    origin: expense.source,
    originNote: originNote(charges),
  };
}

function toSuggestion(expense: FixedExpense, charges: Transaction[]): RecurringSuggestion {
  const last = charges[charges.length - 1];
  return {
    id: expense.id,
    name: expense.name,
    meta: metaOf(expense, charges),
    amount: expense.amount,
    dayOfMonth: Number(last.date.slice(8, 10)),
    charges: charges.map((item) => item.date),
  };
}

const confirmedExpenses = marinaProfile.expenses.filter((item) => item.status === "confirmada");
const suggestedExpenses = marinaProfile.expenses.filter((item) => item.status === "sugerida");
const monthExpenses =
  monthlyTotals.find((item) => item.month === REFERENCE_MONTH)?.expenses ?? 0;

// Estado "Lista": 6 meses de extratos (jun–nov/2026).
export const marinaRecurring: RecurringDataset = {
  referenceMonth: REFERENCE_MONTH,
  monthExpenses,
  history: {
    monthsAvailable: 6,
    monthsRequired: MONTHS_REQUIRED,
    months: ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"],
  },
  confirmed: confirmedExpenses.map((expense) =>
    toItem(expense, chargesOf(expense.name), (charges) =>
      expense.source === "manual"
        ? manualNote(charges)
        : `${charges.length} cobranças mensais · confirmada por você`,
    ),
  ),
  suggestions: suggestedExpenses.map((expense) =>
    toSuggestion(expense, chargesOf(expense.name)),
  ),
};

// Estado "Histórico insuficiente" (Figma 108:905): só nov/2026 importado. Sem
// sugestões; as despesas fixas informadas no perfil aparecem como estimativa (C29).
const ONLY_NOVEMBER: MonthKey[] = [REFERENCE_MONTH];

export const marinaRecurringInsufficient: RecurringDataset = {
  referenceMonth: REFERENCE_MONTH,
  monthExpenses,
  history: { monthsAvailable: 1, monthsRequired: MONTHS_REQUIRED, months: ONLY_NOVEMBER },
  confirmed: confirmedExpenses
    .filter((expense) => expense.source === "manual")
    .map((expense) =>
      toItem(
        expense,
        chargesOf(expense.name, ONLY_NOVEMBER),
        () => "Informado no perfil · aguardando histórico para confirmar",
      ),
    ),
  suggestions: [],
};
