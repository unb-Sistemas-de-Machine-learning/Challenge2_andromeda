// Tipos de domínio da Central de alertas (T13, EP06). Nível, motivo, evidência
// e método são resultados calculados pelo back-end; a tela só os exibe.

import type { AlertLevel } from "@/mocks/dashboard/types";

export type { AlertLevel };

// Os 4 tipos de alerta do EP06 (US06.01 a US06.04).
export type AlertType = "gasto-acima" | "compra-incomum" | "duplicidade" | "mudanca-habito";

// Pendente, ou tratado pelo usuário como "esperado" ou "resolvido" (US06.05, C5).
export type AlertStatus = "pendente" | "esperado" | "resolvido";

export interface AlertResolution {
  status: Exclude<AlertStatus, "pendente">;
  // "Não é duplicada" (US06.03) resolve a possível cobrança duplicada.
  reason?: "nao-duplicada";
  date: string; // ISO
}

// Valor em destaque no cartão.
export type AlertHeadline =
  | { kind: "currency"; amount: number }
  | { kind: "repeated"; count: number; amount: number }
  | { kind: "percent"; value: number };

export interface DuplicateCharge {
  description: string;
  date: string; // ISO
  time: string; // "07:02"
  source: string;
  // Identificador da transação, quando o extrato informa.
  identifier: string | null;
  amount: number;
}

// Evidência exibida no cartão, conforme o tipo de alerta.
export type AlertEvidence =
  | {
      kind: "comparacao";
      current: { label: string; value: number };
      baseline: { label: string; value: number };
    }
  | { kind: "caracteristicas"; title: string; items: string[] }
  | { kind: "duplicidade"; charges: [DuplicateCharge, DuplicateCharge]; gap: string }
  | {
      kind: "serie";
      points: { label: string; value: number; highlight: boolean }[];
      summary: string;
    };

export interface FinancialAlert {
  id: string;
  type: AlertType;
  level: AlertLevel;
  date: string; // ISO, data da detecção
  category: string;
  // Estabelecimento ou período afetado ("Restaurante Villa", "out–nov/2026").
  subject: string;
  headline: AlertHeadline;
  // Motivo em linguagem simples.
  description: string;
  evidence: AlertEvidence;
  method: string;
  resolution?: AlertResolution;
}

export interface AlertsHistory {
  monthsAvailable: number;
  // Mínimo provisório para os alertas que dependem de histórico (C7).
  monthsRequired: number;
}

export interface AlertsDataset {
  referenceMonth: `${number}-${number}`;
  history: AlertsHistory;
  alerts: FinancialAlert[];
}

// Estados de interface testáveis por ?estado= (dependem do back-end no futuro).
export type AlertsState =
  | "pendentes"
  | "esperado"
  | "resolvidos"
  | "insuficiente"
  | "nenhum"
  | "carregando"
  | "erro";
