// Transações mockadas do modo demonstrativo (?estado=). Os dados reais vêm de
// lib/transactionsApi.ts.

import { marinaTransactions } from "./marina";
import type { TransactionsDataset, TransactionsState } from "./types";

const STATES: TransactionsState[] = ["lista", "correcao", "carregando", "erro", "vazio"];

// Converte o parâmetro ?estado= em um estado válido (padrão: lista).
export function parseTransactionsState(value: unknown): TransactionsState {
  return STATES.includes(value as TransactionsState)
    ? (value as TransactionsState)
    : "lista";
}

export function getTransactionsMock(state: TransactionsState): TransactionsDataset {
  if (state === "vazio") {
    return { ...marinaTransactions, importSummary: "Nenhum extrato importado", transactions: [] };
  }
  return marinaTransactions;
}
