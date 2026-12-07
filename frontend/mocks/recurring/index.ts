// Ponto único de acesso às recorrências mockadas. Quando a API existir, basta
// trocar a implementação de getRecurringMock.

import { marinaRecurring, marinaRecurringInsufficient } from "./marina";
import type { RecurringDataset, RecurringState } from "./types";

const STATES: RecurringState[] = [
  "lista",
  "sucesso",
  "insuficiente",
  "vazio",
  "carregando",
  "erro",
];

// Converte o parâmetro ?estado= em um estado válido (padrão: lista).
export function parseRecurringState(value: unknown): RecurringState {
  return STATES.includes(value as RecurringState) ? (value as RecurringState) : "lista";
}

export function getRecurringMock(state: RecurringState): RecurringDataset {
  switch (state) {
    case "insuficiente":
      return marinaRecurringInsufficient;
    case "vazio":
      return {
        ...marinaRecurring,
        history: { ...marinaRecurring.history, monthsAvailable: 0, months: [] },
        confirmed: [],
        suggestions: [],
      };
    default:
      return marinaRecurring;
  }
}
