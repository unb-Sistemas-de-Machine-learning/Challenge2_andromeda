// Ponto único de acesso aos alertas mockados. Quando a API existir, basta
// trocar a implementação de getAlertsMock.

import { marinaAlerts, marinaAlertsInsufficient, marinaAlertsNone } from "./marina";
import type { AlertsDataset, AlertsState } from "./types";

const STATES: AlertsState[] = [
  "pendentes",
  "esperado",
  "resolvidos",
  "insuficiente",
  "nenhum",
  "carregando",
  "erro",
];

// Converte o parâmetro ?estado= em um estado válido (padrão: pendentes).
export function parseAlertsState(value: unknown): AlertsState {
  return STATES.includes(value as AlertsState) ? (value as AlertsState) : "pendentes";
}

// Conjunto de dados de cada estado. A chave separa as ações da sessão por
// conjunto, para que o contador da sidebar siga o conjunto exibido.
export function datasetForState(state: string | null): { key: string; dataset: AlertsDataset } {
  switch (state) {
    case "insuficiente":
      return { key: "insuficiente", dataset: marinaAlertsInsufficient };
    case "nenhum":
      return { key: "nenhum", dataset: marinaAlertsNone };
    // Sem extratos (?estado=vazio em outras telas): nenhum alerta.
    case "vazio":
      return { key: "vazio", dataset: { ...marinaAlertsNone, alerts: [] } };
    default:
      return { key: "padrao", dataset: marinaAlerts };
  }
}

export function getAlertsMock(state: AlertsState): { key: string; dataset: AlertsDataset } {
  return datasetForState(state);
}
