// Cálculos puros da tela Objetivos (T15): progresso, situação e projeção da
// data de conclusão. A projeção é uma estimativa demonstrativa (valor que falta
// ÷ ritmo mensal); o escopo do acompanhamento detalhado ainda está em aberto (C34).

import { addMonths, monthName } from "@/lib/dashboard";
import type { MonthKey } from "@/mocks/dashboard/types";
import type { AccumulationGoal, FinancialGoal, LimitGoal } from "@/mocks/goals/types";

export const GOAL_TYPE_LABELS = {
  economizar: "Economizar dinheiro",
  controlar: "Controlar gastos",
  investir: "Planejar investimentos",
  quitar: "Quitar dívidas",
} as const;

function monthIndex(month: MonthKey): number {
  const [year, m] = month.split("-").map(Number);
  return year * 12 + m - 1;
}

// Meses de `from` até `to` (ex.: nov/2026 → dez/2027 = 13).
export function monthsBetween(from: MonthKey, to: MonthKey): number {
  return monthIndex(to) - monthIndex(from);
}

export function remaining(goal: AccumulationGoal): number {
  return Math.max(0, Math.round((goal.target - goal.saved) * 100) / 100);
}

export function progressPercent(goal: AccumulationGoal): number {
  return goal.target > 0 ? Math.round((goal.saved / goal.target) * 100) : 0;
}

// Mês estimado de conclusão num ritmo mensal; null sem ritmo.
export function projectCompletion(
  goal: AccumulationGoal,
  monthly: number,
  referenceMonth: MonthKey,
): MonthKey | null {
  if (monthly <= 0) return null;
  return addMonths(referenceMonth, Math.ceil(remaining(goal) / monthly));
}

export type GoalStatus = {
  label: string;
  tone: "success" | "danger" | "warning" | "neutral";
  // Conta em "Precisam de atenção".
  attention: boolean;
  // Conta em "No prazo" (objetivos com projeção dentro do prazo).
  onTrack: boolean;
};

export function accumulationStatus(
  goal: AccumulationGoal,
  canProject: boolean,
  referenceMonth: MonthKey,
): GoalStatus {
  const current = goal.scenarios[0];
  const projected = canProject && current ? projectCompletion(goal, current.monthly, referenceMonth) : null;
  if (!projected) return { label: "Sem projeção", tone: "neutral", attention: false, onTrack: false };
  if (!goal.deadline || projected <= goal.deadline) {
    return { label: "No prazo", tone: "success", attention: false, onTrack: true };
  }
  return { label: "Após o prazo", tone: "warning", attention: true, onTrack: false };
}

export function limitStatus(goal: LimitGoal): GoalStatus {
  return goal.spent > goal.limit
    ? { label: "Acima do limite", tone: "danger", attention: true, onTrack: false }
    : { label: "Dentro do limite", tone: "success", attention: false, onTrack: false };
}

export function statusOf(goal: FinancialGoal, canProject: boolean, referenceMonth: MonthKey) {
  return goal.kind === "acumular"
    ? accumulationStatus(goal, canProject, referenceMonth)
    : limitStatus(goal);
}

export interface GoalsSummary {
  active: number;
  // null quando nenhum objetivo com prazo tem projeção ("—").
  onTrack: number | null;
  attention: number;
  reservedForPrincipal: number;
}

export function summarize(
  goals: FinancialGoal[],
  canProject: boolean,
  referenceMonth: MonthKey,
): GoalsSummary {
  const statuses = goals.map((goal) => statusOf(goal, canProject, referenceMonth));
  const principal = goals.find(
    (goal): goal is AccumulationGoal => goal.kind === "acumular" && goal.principal,
  );
  const projectable = goals.some((goal) => goal.kind === "acumular") && canProject;
  return {
    active: goals.length,
    onTrack: projectable ? statuses.filter((status) => status.onTrack).length : null,
    attention: statuses.filter((status) => status.attention).length,
    reservedForPrincipal: principal?.saved ?? 0,
  };
}

// "dentro do prazo" / "após o prazo" ao lado da projeção no ritmo atual.
export function deadlineNote(projected: MonthKey, deadline: MonthKey | null): string {
  if (!deadline) return "";
  return projected <= deadline ? " · dentro do prazo" : " · após o prazo";
}

export function limitPercent(goal: LimitGoal): number {
  return goal.limit > 0 ? Math.round((goal.spent / goal.limit) * 100) : 0;
}

// "novembro/2026"
export function monthLong(month: MonthKey): string {
  return `${monthName(month)}/${month.slice(0, 4)}`;
}

// "Novembro/2026"
export function monthTitle(month: MonthKey): string {
  const text = monthLong(month);
  return text.charAt(0).toUpperCase() + text.slice(1);
}
