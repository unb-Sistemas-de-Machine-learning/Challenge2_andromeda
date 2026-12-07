// Tipos de domínio da tela Objetivos (T15, RF22). Meta, prazo e limite vêm do
// Perfil (informados); aportes e gastos, dos extratos (detectados); datas de
// conclusão são projeções estimadas (C34).

import type { MonthKey } from "@/mocks/dashboard/types";
import type { GoalType } from "@/mocks/profile/types";

// Cenário da projeção: um ritmo mensal de aportes.
export interface ProjectionScenario {
  label: string;
  monthly: number;
  // Mostra o ritmo ao lado do rótulo: "No ritmo atual (R$ 250,00/mês)".
  showMonthly: boolean;
  // Cenários alternativos aparecem em destaque (cor da marca).
  alternative: boolean;
}

// Objetivo de acumular um valor até um prazo (ex.: reserva de emergência).
export interface AccumulationGoal {
  kind: "acumular";
  id: string;
  type: GoalType;
  name: string;
  principal: boolean;
  target: number;
  saved: number;
  deadline: MonthKey | null;
  // Aportes detectados nos extratos, do mais recente ao mais antigo.
  contributions: { month: MonthKey; value: number }[];
  scenarios: ProjectionScenario[];
}

// Objetivo de manter um gasto abaixo de um limite mensal (ex.: delivery).
export interface LimitGoal {
  kind: "limite";
  id: string;
  type: GoalType;
  name: string;
  principal: boolean;
  limit: number;
  // Gasto detectado no mês de referência.
  spent: number;
  // Média mensal anterior, quando há histórico (ex.: "jun–out").
  average: { period: string; value: number } | null;
  // Oportunidade de economia relacionada (T14).
  opportunity: { text: string; href: string } | null;
}

export type FinancialGoal = AccumulationGoal | LimitGoal;

export interface GoalsDataset {
  referenceMonth: MonthKey;
  history: {
    monthsAvailable: number;
    // Mínimo provisório para projetar a data de conclusão (C7, C34).
    monthsRequired: number;
  };
  goals: FinancialGoal[];
}

// Estados de interface testáveis por ?estado= (dependem do back-end no futuro).
export type GoalsState = "acompanhamento" | "sem-objetivos" | "insuficiente" | "carregando" | "erro";
