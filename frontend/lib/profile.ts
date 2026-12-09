// Regras do Perfil Financeiro: textos derivados, totais, rascunho de edição e
// validação. Funções puras, sem chamadas à API.

import { addMonths, monthLabel } from "@/lib/dashboard";
import {
  formatCurrency,
  formatCurrencyInput,
  formatPercent,
  parseCurrencyInput,
} from "@/lib/format";
import type { MonthKey } from "@/mocks/dashboard/types";
import type {
  Debt,
  DebtType,
  ExpenseType,
  FinancialProfile,
  FixedExpense,
  Goal,
  GoalType,
  Income,
  Preferences,
  Purpose,
  RiskProfile,
} from "@/mocks/profile/types";

// Rótulos

export const EXPENSE_TYPES: Record<ExpenseType, string> = {
  aluguel: "Aluguel",
  assinatura: "Assinatura",
  conta: "Conta de consumo",
  outro: "Outro",
};

export const DEBT_TYPES: Record<DebtType, string> = {
  parcelamento: "Parcelamento",
  emprestimo: "Empréstimo",
  financiamento: "Financiamento",
  outro: "Outro",
};

export const GOAL_TYPES: Record<GoalType, { short: string; long: string }> = {
  economizar: { short: "Economizar dinheiro", long: "Economizar dinheiro" },
  controlar: { short: "Controlar gastos", long: "Controlar gastos e despesas" },
  investir: { short: "Planejar investimentos", long: "Planejar investimentos" },
  quitar: { short: "Quitar dívidas", long: "Quitar dívidas" },
};

export const PURPOSES: Record<Purpose, string> = {
  economizar: "Economizar dinheiro",
  controlar: "Controlar gastos",
  investir: "Planejar investimentos",
};

export const RISK_PROFILES: Record<RiskProfile, string> = {
  conservador: "Conservador",
  moderado: "Moderado",
  arrojado: "Arrojado",
};

const pad = (day: number) => String(day).padStart(2, "0");

export const DAY_OPTIONS = Array.from({ length: 31 }, (_, index) => index + 1);

// Prazos possíveis para objetivos: de dez/2026 a dez/2031.
export const DEADLINE_OPTIONS: MonthKey[] = Array.from({ length: 61 }, (_, index) =>
  addMonths("2026-12", index),
);

// Textos derivados dos itens

export function incomeMeta(income: Pick<Income, "kind" | "day">) {
  const kind = income.kind === "fixa" ? "Fixa" : "Variável";
  if (income.day === null) return `${kind} · sem data fixa`;
  return `${kind} · mensal, todo dia ${pad(income.day)}`;
}

export function expenseMeta(expense: FixedExpense) {
  const type = EXPENSE_TYPES[expense.type];
  if (expense.status === "sugerida") return `${type} sugerida · aguardando sua confirmação`;
  const when = expense.dueDay === null ? "sem data fixa" : `todo dia ${pad(expense.dueDay)}`;
  const confirmed = expense.source === "detected" ? " · confirmada por você" : "";
  return `${type} · ${when}${confirmed}`;
}

export function debtMeta(debt: Debt) {
  if (debt.meta) return debt.meta;
  const remaining =
    debt.remainingInstallments === null
      ? "parcelas restantes não informadas"
      : `${debt.remainingInstallments} ${debt.remainingInstallments === 1 ? "parcela restante" : "parcelas restantes"}`;
  return `${DEBT_TYPES[debt.type]} · ${remaining}`;
}

// Evidência do item na visualização: dívidas detectadas mostram o restante.
export function debtDetail(debt: Debt) {
  if (debt.source !== "detected" || debt.remainingInstallments === null) return debt.detail;
  const remaining = debt.installment * debt.remainingInstallments;
  return `Restante estimado: ${formatCurrency(remaining)} (${debt.remainingInstallments} parcelas). ${debt.detail ?? ""}`.trim();
}

export function goalStatus(goal: Goal) {
  const progress = goal.progress;
  const isLimit = goal.type === "controlar";
  const percent = progress && goal.target > 0 ? (progress.current / goal.target) * 100 : 0;
  const over = isLimit && percent > 100;

  let value: string;
  if (!progress) {
    value = `Meta: ${formatCurrency(goal.target)}${goal.deadline ? ` · até ${monthLabel(goal.deadline)}` : ""}`;
  } else if (isLimit) {
    value = `${formatCurrency(progress.current)} de ${formatCurrency(goal.target)}${
      progress.periodLabel ? ` em ${progress.periodLabel}` : ""
    }`;
  } else {
    value = `${formatCurrency(progress.current)} de ${formatCurrency(goal.target)}${
      goal.deadline ? ` · até ${monthLabel(goal.deadline)}` : ""
    }`;
  }

  const note = !progress
    ? "Progresso aparece depois da próxima importação de extratos."
    : isLimit
      ? `${goal.deadline ? `Limite até ${monthLabel(goal.deadline)}.` : "Limite contínuo, sem prazo."} Gasto calculado a partir dos extratos.`
      : "Meta informada por você. Progresso calculado pelos aportes detectados nos extratos.";

  return { value, note, percent, over, hasProgress: Boolean(progress) };
}

// Resumo do perfil (cartões do topo)

export function profileSummary(profile: FinancialProfile) {
  const income = sum(profile.incomes.map((item) => item.amount));
  const confirmed = profile.expenses.filter((item) => item.status === "confirmada");
  const fixed = sum(confirmed.map((item) => item.amount));
  const installments = sum(profile.debts.map((item) => item.installment));
  const commitments = round(fixed + installments);
  const share = income > 0 ? (commitments / income) * 100 : 0;

  const breakdown = profile.incomes
    .map((item, index) => {
      const name = item.description.split(" · ")[0];
      const label = index === 0 ? name : name.charAt(0).toLowerCase() + name.slice(1);
      return `${label} ${item.kind === "variavel" ? "≈ " : ""}${formatCurrency(item.amount)}`;
    })
    .join(" + ");

  const debtCount = profile.debts.length;
  const commitmentsNote = `${formatPercent(share)} da renda · ${confirmed.length} recorrentes + ${debtCount} ${
    debtCount === 1 ? "parcela" : "parcelas"
  }`;

  return {
    income,
    fixed,
    installments,
    commitments,
    share,
    afterCommitments: round(income - commitments),
    breakdown,
    commitmentsNote,
  };
}

function sum(values: number[]) {
  return round(values.reduce((total, value) => total + value, 0));
}

function round(value: number) {
  return Math.round(value * 100) / 100;
}

// Rascunho de edição: valores monetários ficam como texto até a validação.

export interface IncomeDraft {
  id: string;
  description: string;
  kind: Income["kind"];
  amount: string;
  day: string;
  detail?: string;
  amountHint?: string;
  isNew?: boolean;
}

export interface ExpenseDraft {
  id: string;
  name: string;
  type: ExpenseType;
  amount: string;
  dueDay: string;
  detail?: string;
  isNew?: boolean;
}

export interface DebtDraft {
  id: string;
  description: string;
  type: DebtType;
  installment: string;
  remaining: string;
  isNew?: boolean;
}

export interface GoalDraft {
  id: string;
  type: GoalType | "";
  name: string;
  target: string;
  deadline: string;
  principal: boolean;
  progress?: Goal["progress"];
  isNew?: boolean;
}

export interface ProfileDraft {
  personal: { name: string };
  incomes: IncomeDraft[];
  expenses: ExpenseDraft[];
  // Itens detectados: não são editados, só confirmados, descartados ou removidos.
  detectedExpenses: FixedExpense[];
  debts: DebtDraft[];
  detectedDebts: Debt[];
  goals: GoalDraft[];
  preferences: Preferences;
}

export function moneyToInput(value: number) {
  return `R$ ${formatCurrencyInput(value)}`;
}

export function toDraft(profile: FinancialProfile): ProfileDraft {
  return {
    personal: { name: profile.personal.name },
    incomes: profile.incomes.map((item) => ({
      id: item.id,
      description: item.description,
      kind: item.kind,
      amount: moneyToInput(item.amount),
      day: item.day === null ? "" : String(item.day),
      detail: item.detail,
      amountHint: item.amountHint,
    })),
    expenses: profile.expenses
      .filter((item) => item.source === "manual")
      .map((item) => ({
        id: item.id,
        name: item.name,
        type: item.type,
        amount: moneyToInput(item.amount),
        dueDay: item.dueDay === null ? "" : String(item.dueDay),
        detail: item.detail,
      })),
    detectedExpenses: profile.expenses.filter((item) => item.source === "detected"),
    debts: profile.debts
      .filter((item) => item.source === "manual")
      .map((item) => ({
        id: item.id,
        description: item.description,
        type: item.type,
        installment: moneyToInput(item.installment),
        remaining: item.remainingInstallments === null ? "" : String(item.remainingInstallments),
      })),
    detectedDebts: profile.debts.filter((item) => item.source === "detected"),
    goals: profile.goals.map((item) => ({
      id: item.id,
      type: item.type,
      name: item.name,
      target: moneyToInput(item.target),
      deadline: item.deadline ?? "",
      principal: item.principal,
      progress: item.progress,
    })),
    preferences: { ...profile.preferences },
  };
}

// Aplica um rascunho já validado ao perfil.
export function applyDraft(profile: FinancialProfile, draft: ProfileDraft): FinancialProfile {
  const money = (value: string) => round(parseCurrencyInput(value));
  const optionalNumber = (value: string) => (value === "" ? null : Number(value));

  return {
    ...profile,
    personal: { ...profile.personal, name: draft.personal.name.trim() },
    incomes: draft.incomes.map((item) => ({
      id: item.id,
      description: item.description.trim() || "Renda",
      kind: item.kind,
      amount: money(item.amount),
      day: optionalNumber(item.day),
      source: "manual",
      detail: item.detail,
      amountHint: item.amountHint,
    })),
    expenses: [
      ...draft.expenses.map(
        (item): FixedExpense => ({
          id: item.id,
          name: item.name.trim() || EXPENSE_TYPES[item.type],
          type: item.type,
          amount: money(item.amount),
          dueDay: optionalNumber(item.dueDay),
          source: "manual",
          status: "confirmada",
          detail: item.detail,
        }),
      ),
      ...draft.detectedExpenses,
    ],
    debts: [
      ...draft.detectedDebts,
      ...draft.debts.map(
        (item): Debt => ({
          id: item.id,
          description: item.description.trim() || DEBT_TYPES[item.type],
          type: item.type,
          installment: money(item.installment),
          remainingInstallments: optionalNumber(item.remaining),
          source: "manual",
        }),
      ),
    ],
    goals: draft.goals.map((item) => ({
      id: item.id,
      type: item.type as GoalType,
      name: item.name.trim() || GOAL_TYPES[item.type as GoalType].short,
      target: money(item.target),
      deadline: (item.deadline || null) as MonthKey | null,
      principal: item.principal,
      source: "manual",
      progress: item.progress,
    })),
    preferences: draft.preferences,
  };
}

// Validação (US01.04: valores monetários apenas positivos)

export type DraftErrors = Record<string, string>;

export function moneyError(value: string): string | undefined {
  if (!value.trim() || value.trim() === "R$") return "Informe um valor.";
  const parsed = parseCurrencyInput(value);
  if (Number.isNaN(parsed)) return "Use o formato R$ 1.234,56.";
  if (parsed <= 0) return "Informe um valor positivo.";
  return undefined;
}

export function validateDraft(draft: ProfileDraft): DraftErrors {
  const errors: DraftErrors = {};
  const add = (key: string, message: string | undefined) => {
    if (message) errors[key] = message;
  };

  if (!draft.personal.name.trim()) errors["personal.name"] = "Informe seu nome.";

  if (draft.incomes.length === 0) errors["incomes"] = "Informe ao menos uma renda.";
  for (const item of draft.incomes) add(`incomes.${item.id}.amount`, moneyError(item.amount));

  for (const item of draft.expenses) add(`expenses.${item.id}.amount`, moneyError(item.amount));

  for (const item of draft.debts) {
    add(`debts.${item.id}.installment`, moneyError(item.installment));
    if (item.remaining !== "" && !/^[1-9]\d{0,2}$/.test(item.remaining.trim())) {
      errors[`debts.${item.id}.remaining`] = "Use um número inteiro de 1 a 999.";
    }
  }

  for (const item of draft.goals) {
    if (!item.type) errors[`goals.${item.id}.type`] = "Escolha o tipo do objetivo.";
    add(`goals.${item.id}.target`, moneyError(item.target));
  }

  return errors;
}

// Seções alteradas em relação ao perfil salvo, para o aviso de "não salvo".

const SECTIONS: { key: keyof ProfileDraft | "expensesAll" | "debtsAll"; label: string }[] = [
  { key: "personal", label: "Dados pessoais" },
  { key: "incomes", label: "Rendas" },
  { key: "expensesAll", label: "Despesas fixas" },
  { key: "debtsAll", label: "Dívidas" },
  { key: "goals", label: "Objetivos" },
  { key: "preferences", label: "Preferências" },
];

function sectionValue(draft: ProfileDraft, key: (typeof SECTIONS)[number]["key"]) {
  if (key === "expensesAll") return [draft.expenses, draft.detectedExpenses];
  if (key === "debtsAll") return [draft.debts, draft.detectedDebts];
  return draft[key];
}

export function changedSections(saved: ProfileDraft, draft: ProfileDraft): string[] {
  return SECTIONS.filter(
    ({ key }) =>
      JSON.stringify(sectionValue(saved, key)) !== JSON.stringify(sectionValue(draft, key)),
  ).map(({ label }) => label);
}

// "Rendas", "Rendas e Dívidas", "Rendas, Objetivos e Dívidas"
export function joinLabels(labels: string[]) {
  if (labels.length <= 1) return labels.join("");
  return `${labels.slice(0, -1).join(", ")} e ${labels[labels.length - 1]}`;
}

// Modo demonstrativo do Perfil (persona fictícia): /perfil?estado=demonstrativo.
// Sem ?estado=, as telas usam os dados reais da API.
export const PROFILE_DEMO_STATE = "demonstrativo";

export function demoProfileHref(path: string) {
  return `${path}?estado=${PROFILE_DEMO_STATE}`;
}
