// Tipos de domínio da tela Recorrentes e assinaturas (T12, US05.03). Os mocks
// seguem estes contratos para que a troca pela API altere só a origem dos dados.

import type { MonthKey } from "@/mocks/dashboard/types";
import type { DataSource } from "@/mocks/profile/types";

export interface RecurringItem {
  id: string;
  name: string;
  // Ex.: "Moradia · aluguel" ou "Assinaturas".
  meta: string;
  // Valor médio por cobrança.
  average: number;
  dayOfMonth: number;
  lastCharge: string; // ISO
  // "manual": cadastrada no Perfil e relacionada às cobranças dos extratos.
  // "detected": identificada nos extratos e confirmada pelo usuário.
  origin: DataSource;
  originNote: string;
}

// Recorrência sugerida pela IA, aguardando confirmação.
export interface RecurringSuggestion {
  id: string;
  name: string;
  meta: string;
  amount: number;
  dayOfMonth: number;
  // Datas das cobranças semelhantes (evidência), da mais antiga à mais recente.
  charges: string[];
}

export interface RecurringHistory {
  monthsAvailable: number;
  // Mínimo para sugerir recorrências (US05.03: 3 cobranças, C7).
  monthsRequired: number;
  months: MonthKey[];
}

export interface RecurringDataset {
  referenceMonth: MonthKey;
  // Despesas do mês de referência, para a participação das recorrências.
  monthExpenses: number;
  history: RecurringHistory;
  confirmed: RecurringItem[];
  suggestions: RecurringSuggestion[];
}

// Estados de interface testáveis por ?estado= (dependem do back-end no futuro).
export type RecurringState =
  | "lista"
  | "sucesso"
  | "insuficiente"
  | "vazio"
  | "carregando"
  | "erro";
