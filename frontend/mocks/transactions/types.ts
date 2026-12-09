// Tipos de domínio da tela de Transações (T11). Os mocks seguem estes contratos
// para que a troca por dados reais da API altere só a origem dos dados.

import type { MonthKey } from "@/mocks/dashboard/types";

// Como a categoria atual foi definida: sugestão automática da IA, sugestão com
// confiança baixa (destacada para revisão, US03.03) ou correção do usuário.
// Dados reais da API: "sem-categoria" (Gold ainda sem predição) ou "da-api"
// (categoria vinda da API, sem origem informada pelo endpoint).
export type Classification =
  | "automatica"
  | "baixa-confianca"
  | "corrigida"
  | "sem-categoria"
  | "da-api";

export interface Transaction {
  id: string;
  date: string; // ISO "2026-11-29"
  description: string;
  // Meio de pagamento informado no extrato (Cartão de débito, PIX etc.); nos
  // dados reais, a conta informada na importação.
  source?: string;
  category: string;
  // Categoria sugerida pela IA, mesmo depois de uma correção (só nos mocks).
  aiCategory?: string;
  classification: Classification;
  amount: number; // negativo = despesa
  personCounterpartyId?: string;
  personName?: string;
  // Selo "Possível duplicada", ligado à central de alertas.
  possibleDuplicate?: boolean;
}

export interface TransactionsDataset {
  // Mês de referência do filtro "Mês atual".
  currentMonth: MonthKey;
  // Ex.: "6 extratos importados (jun–nov/2026)".
  importSummary: string;
  transactions: Transaction[];
}

// Estados do modo demonstrativo, escolhidos por ?estado=. Sem ?estado=, a tela
// usa os dados reais da API.
export type TransactionsState = "lista" | "correcao" | "carregando" | "erro" | "vazio";

export type TypeFilter = "todos" | "receitas" | "despesas";
export type TransactionsPeriod = "mes" | "3m" | "6m";

export interface TransactionFilters {
  period: TransactionsPeriod;
  category: string | null;
  type: TypeFilter;
  // Faixa de valor, sempre em módulo (R$). null = sem limite.
  min: number | null;
  max: number | null;
}
