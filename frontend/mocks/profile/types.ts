// Tipos do Perfil Financeiro. Cada item guarda a origem do dado: informado pelo
// usuário ou detectado nos extratos (só entra no perfil depois de confirmado).

import type { MonthKey } from "@/mocks/dashboard/types";

export type DataSource = "manual" | "detected";

export interface Income {
  id: string;
  description: string;
  kind: "fixa" | "variavel";
  amount: number;
  // Dia do recebimento; null = sem data fixa.
  day: number | null;
  source: DataSource;
  // Evidência vinda dos extratos.
  detail?: string;
  // Dica exibida sob o valor na edição (ex.: média detectada).
  amountHint?: string;
}

export type ExpenseType = "aluguel" | "assinatura" | "conta" | "outro";

export interface FixedExpense {
  id: string;
  name: string;
  type: ExpenseType;
  amount: number;
  dueDay: number | null;
  source: DataSource;
  // Itens detectados aguardam confirmação até o usuário decidir.
  status: "confirmada" | "sugerida";
  detail?: string;
}

export type DebtType = "parcelamento" | "emprestimo" | "financiamento" | "outro";

export interface Debt {
  id: string;
  description: string;
  type: DebtType;
  installment: number;
  remainingInstallments: number | null;
  source: DataSource;
  // Descrição pronta para itens detectados (ex.: parcela 3 de 5).
  meta?: string;
  detail?: string;
}

export type GoalType = "economizar" | "controlar" | "investir" | "quitar";

export interface Goal {
  id: string;
  type: GoalType;
  name: string;
  target: number;
  // Prazo; null = contínuo, sem prazo.
  deadline: MonthKey | null;
  principal: boolean;
  source: DataSource;
  // Progresso calculado a partir dos extratos (ausente em objetivos novos).
  progress?: { current: number; periodLabel?: string };
}

export type Purpose = "economizar" | "controlar" | "investir";
export type RiskProfile = "conservador" | "moderado" | "arrojado";

export interface Preferences {
  purposes: Purpose[];
  risk: RiskProfile | null;
  allocationSuggestions: boolean;
  learnFromCorrections: boolean;
}

export interface DataSourceFile {
  id: string;
  name: string;
  description: string;
  icon: "file-text" | "landmark";
  available: boolean;
}

export interface FinancialProfile {
  personal: {
    name: string;
    email: string;
    createdAt: string; // ISO
    usage: string;
  };
  incomes: Income[];
  expenses: FixedExpense[];
  debts: Debt[];
  goals: Goal[];
  preferences: Preferences;
  dataSources: { summary: string; items: DataSourceFile[] };
}
