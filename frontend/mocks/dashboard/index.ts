// Ponto único de acesso aos dados mockados do Dashboard.
// Quando a API existir, basta trocar a implementação de getDashboardMock.

import { emptyDashboard } from "./empty";
import { filledDashboard } from "./filled";
import { insufficientDashboard } from "./insufficient";
import type { DashboardData, DashboardState } from "./types";

const DASHBOARD_STATES: DashboardState[] = ["preenchido", "insuficiente", "vazio"];

// Converte o parâmetro ?estado= em um estado válido (padrão: preenchido).
export function parseDashboardState(value: unknown): DashboardState {
  return DASHBOARD_STATES.includes(value as DashboardState)
    ? (value as DashboardState)
    : "preenchido";
}

export function getDashboardMock(state: DashboardState): DashboardData {
  switch (state) {
    case "vazio":
      return emptyDashboard;
    case "insuficiente":
      return insufficientDashboard;
    case "preenchido":
      return filledDashboard;
  }
}

