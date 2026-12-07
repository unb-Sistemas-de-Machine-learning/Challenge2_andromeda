// Cálculos puros da tela Economia (T14): impacto das oportunidades, simulação
// de redução (US07.02) e efeito no objetivo principal. Todos os resultados são
// estimativas; não dependem de React nem da origem dos dados.

import { addMonths, monthLabel } from "@/lib/dashboard";
import { formatCurrency, formatPercent } from "@/lib/format";
import type { MonthKey } from "@/mocks/dashboard/types";
import type { SavingsGoal, SavingsOpportunity } from "@/mocks/savings/types";

// Cenários da simulação (US07.02: reduzir 10%, 20% ou 30%).
export const SCENARIOS = [0.1, 0.2, 0.3] as const;
export type Scenario = (typeof SCENARIOS)[number];

function round(value: number): number {
  return Math.round(value * 100) / 100;
}

export function percentLabel(rate: number): string {
  return `${Math.round(rate * 100)}%`;
}

export function impactOf(opportunity: SavingsOpportunity, rate: number): number {
  return round(opportunity.monthlyAmount * rate);
}

// Ordenadas pelo maior impacto estimado (US07.01).
export function rankOpportunities(items: SavingsOpportunity[], rate: number) {
  return [...items].sort((a, b) => impactOf(b, rate) - impactOf(a, rate));
}

export function totalImpact(items: SavingsOpportunity[], rate: number): number {
  return round(items.reduce((acc, item) => acc + impactOf(item, rate), 0));
}

export interface SimulationResult {
  base: number;
  monthly: number;
  annual: number;
  names: string[];
}

export function simulate(
  items: SavingsOpportunity[],
  selected: string[],
  rate: number,
): SimulationResult {
  const chosen = items.filter((item) => selected.includes(item.id));
  const base = round(chosen.reduce((acc, item) => acc + item.monthlyAmount, 0));
  const monthly = round(base * rate);
  return { base, monthly, annual: round(monthly * 12), names: chosen.map((item) => item.name) };
}

function joinNames(names: string[]): string {
  return names.join(" + ");
}

// "20% de R$ 1.078,30 (Delivery + Transporte). Outros cenários: 10% ≈ … · 30% ≈ …"
export function scenarioNote(result: SimulationResult, rate: number): string {
  if (result.names.length === 0) return "Selecione ao menos uma despesa para simular a economia.";
  const others = SCENARIOS.filter((scenario) => scenario !== rate)
    .map((scenario) => `${percentLabel(scenario)} ≈ ${formatCurrency(round(result.base * scenario))}/mês`)
    .join(" · ");
  return `${percentLabel(rate)} de ${formatCurrency(result.base)} (${joinNames(
    result.names,
  )}). Outros cenários: ${others}.`;
}

// Meses para completar o objetivo num ritmo mensal (projeção simples).
function monthsToComplete(remaining: number, monthly: number): number | null {
  if (monthly <= 0) return null;
  return Math.ceil(remaining / monthly);
}

// Efeito da economia simulada no objetivo principal (US07.02). Com saldo médio
// ≤ 0, explica que não há aportes e mostra a redução do déficit.
export function goalEffect(
  goal: SavingsGoal,
  simulatedMonthly: number,
  averageBalance: number,
  referenceMonth: MonthKey,
): string {
  if (averageBalance <= 0) {
    const deficit = round(Math.abs(averageBalance) - simulatedMonthly);
    const after =
      deficit > 0
        ? `reduziria o déficit para ${formatCurrency(deficit)}/mês`
        : `cobriria o déficit, com sobra de ${formatCurrency(Math.abs(deficit))}/mês`;
    return `No ritmo atual, o saldo mensal negativo não permite aportes no objetivo. A economia simulada (${formatCurrency(
      simulatedMonthly,
    )}/mês) ${after}.`;
  }
  const remaining = round(goal.target - goal.saved);
  const base = monthsToComplete(remaining, goal.monthlyContribution);
  const withSavings = monthsToComplete(remaining, goal.monthlyContribution + simulatedMonthly);
  const intro = `Faltam ${formatCurrency(remaining)}.`;
  if (base === null || withSavings === null) return intro;
  const baseDate = monthLabel(addMonths(referenceMonth, base));
  const current = `${intro} No ritmo atual (${formatCurrency(goal.monthlyContribution)}/mês), a meta é atingida em ${baseDate}.`;
  if (simulatedMonthly <= 0) return current;
  const earlier = base - withSavings;
  const when = monthLabel(addMonths(referenceMonth, withSavings));
  return `${current} Somando a economia simulada (${formatCurrency(
    round(goal.monthlyContribution + simulatedMonthly),
  )}/mês), seria em ${when}${
    earlier > 0 ? `, ${earlier} ${earlier === 1 ? "mês" : "meses"} antes` : ""
  }.`;
}

export function shareOfIncome(value: number, income: number): string {
  return `${formatPercent((value / income) * 100)} da renda`;
}

export function goalProgress(goal: SavingsGoal): number {
  return goal.target > 0 ? Math.round((goal.saved / goal.target) * 100) : 0;
}

// Saldo com sinal: "R$ 2.172,53" ou "− R$ 370,00".
export function balanceLabel(value: number): string {
  return value < 0 ? `− ${formatCurrency(Math.abs(value))}` : formatCurrency(value);
}
