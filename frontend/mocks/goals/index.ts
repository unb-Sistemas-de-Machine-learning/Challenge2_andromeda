// Ponto único de acesso aos objetivos mockados. Quando a API existir, basta
// trocar a implementação de getGoalsMock.

import { marinaGoals, marinaGoalsEmpty, marinaGoalsInsufficient } from "./marina";
import type { GoalsDataset, GoalsState } from "./types";

const STATES: GoalsState[] = ["acompanhamento", "sem-objetivos", "insuficiente", "carregando", "erro"];

// Converte o parâmetro ?estado= em um estado válido (padrão: acompanhamento).
export function parseGoalsState(value: unknown): GoalsState {
  return STATES.includes(value as GoalsState) ? (value as GoalsState) : "acompanhamento";
}

export function getGoalsMock(state: GoalsState): GoalsDataset {
  switch (state) {
    case "sem-objetivos":
      return marinaGoalsEmpty;
    case "insuficiente":
      return marinaGoalsInsufficient;
    default:
      return marinaGoals;
  }
}
