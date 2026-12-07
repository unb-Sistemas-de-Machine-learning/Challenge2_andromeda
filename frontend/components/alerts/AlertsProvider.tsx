"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { pendingCount, withResolutions, type Resolutions } from "@/lib/alerts";
import { datasetForState } from "@/mocks/alerts";
import type { AlertResolution } from "@/mocks/alerts/types";

// Ações tomadas nos alertas durante a sessão ("esperado", "resolvido"), por
// conjunto de dados. Fica no layout para que a sidebar e o Dashboard reflitam o
// contador de pendentes (US06.05). Nada é enviado à API nesta etapa.
interface AlertsContextValue {
  resolutions: Record<string, Resolutions>;
  resolve: (datasetKey: string, alertId: string, resolution: AlertResolution) => void;
}

const AlertsContext = createContext<AlertsContextValue | null>(null);

export function AlertsProvider({ children }: { children: ReactNode }) {
  const [resolutions, setResolutions] = useState<Record<string, Resolutions>>({});

  const resolve = useCallback(
    (datasetKey: string, alertId: string, resolution: AlertResolution) => {
      setResolutions((current) => ({
        ...current,
        [datasetKey]: { ...current[datasetKey], [alertId]: resolution },
      }));
    },
    [],
  );

  const value = useMemo(() => ({ resolutions, resolve }), [resolutions, resolve]);
  return <AlertsContext.Provider value={value}>{children}</AlertsContext.Provider>;
}

export function useAlertsStore(): AlertsContextValue {
  const context = useContext(AlertsContext);
  if (!context) throw new Error("useAlertsStore precisa de <AlertsProvider>.");
  return context;
}

// Alertas pendentes do conjunto usado pelo estado ?estado= da tela atual.
export function usePendingAlertsCount(state: string | null): number {
  const { resolutions } = useAlertsStore();
  const { key, dataset } = datasetForState(state);
  return pendingCount(withResolutions(dataset.alerts, resolutions[key] ?? {}));
}
