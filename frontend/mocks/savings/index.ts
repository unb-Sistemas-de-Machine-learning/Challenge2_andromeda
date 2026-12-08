// Ponto único de acesso aos dados mockados de Economia. Quando a API existir,
// basta trocar a implementação de getSavingsMock.

import {
  marinaSavings,
  marinaSavingsInsufficient,
  marinaSavingsNegative,
  marinaSavingsNoOpportunities,
} from "./marina";
import type { SavingsDataset, SavingsState } from "./types";

const STATES: SavingsState[] = [
  "visao-geral",
  "feedback",
  "sem-oportunidades",
  "saldo-negativo",
  "insuficiente",
  "carregando",
  "erro",
];

// Converte o parâmetro ?estado= em um estado válido (padrão: visão geral).
export function parseSavingsState(value: unknown): SavingsState {
  return STATES.includes(value as SavingsState) ? (value as SavingsState) : "visao-geral";
}

export function getSavingsMock(state: SavingsState): SavingsDataset {
  switch (state) {
    case "sem-oportunidades":
      return marinaSavingsNoOpportunities;
    case "saldo-negativo":
      return marinaSavingsNegative;
    case "insuficiente":
      return marinaSavingsInsufficient;
    default:
      return marinaSavings;
  }
}
