// Tipos de domínio da tela Economia (T14, EP07). Oportunidades, alocação e
// recomendações são estimativas calculadas pelo back-end; a tela só as exibe
// e faz a simulação local (US07.02).

import type { MonthKey, RecommendationItem } from "@/mocks/dashboard/types";

export type { RecommendationItem };

// Oportunidade de economia (US07.01): categoria com aumento ou despesa recorrente.
export interface SavingsOpportunity {
  id: string;
  name: string;
  kind: "categoria-aumento" | "despesa-recorrente";
  reason: string;
  // Valor mensal envolvido (dado real demonstrativo, vindo dos extratos).
  monthlyAmount: number;
}

// Destino da sugestão de alocação (US07.04). A divisão é provisória (C30).
export interface AllocationItem {
  id: string;
  label: string;
  note: string;
  value: number;
  color: string;
}

export interface SavingsGoal {
  name: string;
  // Nome curto para o cartão de totais ("Reserva").
  shortName: string;
  target: number;
  saved: number;
  // Aporte médio mensal detectado (ritmo atual).
  monthlyContribution: number;
}

export interface SavingsDataset {
  referenceMonth: MonthKey;
  history: {
    monthsAvailable: number;
    // Mínimo provisório para oportunidades, simulação e recomendações (C32).
    monthsRequired: number;
  };
  // Renda informada no perfil e saldo médio dos últimos 3 meses.
  income: number;
  averageBalance: number;
  // Redução usada no impacto de cada oportunidade (cenário de 20%).
  referenceReduction: number;
  opportunities: SavingsOpportunity[];
  // Despesas marcadas na simulação ao abrir a tela.
  defaultSimulation: string[];
  // null quando o saldo médio é ≤ 0 (US07.04: explicar por que não há sugestão).
  allocation: AllocationItem[] | null;
  goal: SavingsGoal;
  recommendations: RecommendationItem[];
  // Cenário hipotético (C33): só para demonstrar a regra de saldo negativo.
  hypotheticalNote?: string;
}

// Estados de interface testáveis por ?estado= (dependem do back-end no futuro).
export type SavingsState =
  | "visao-geral"
  | "feedback"
  | "sem-oportunidades"
  | "saldo-negativo"
  | "insuficiente"
  | "carregando"
  | "erro";

export type Feedback = "util" | "nao-util" | "ja-faco";
