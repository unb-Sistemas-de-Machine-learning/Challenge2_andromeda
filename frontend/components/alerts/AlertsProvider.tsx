"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { useSession } from "@/components/auth/SessionProvider";
import { isUnauthorizedError } from "@/lib/auth";
import {
  detectAlerts,
  listAlerts,
  updateAlertStatus,
  type AlertDetectionResult,
} from "@/lib/alertsApi";
import { pendingCount, type Resolutions } from "@/lib/alerts";
import { datasetForState } from "@/mocks/alerts";
import type {
  AlertResolution,
  FinancialAlert,
} from "@/mocks/alerts/types";

type RealAlertsStatus = "loading" | "ready" | "error";

interface AlertsContextValue {
  // Estado usado exclusivamente pelos protótipos demonstrativos.
  resolutions: Record<string, Resolutions>;
  resolve: (
    datasetKey: string,
    alertId: string,
    resolution: AlertResolution,
  ) => void;

  // Estado persistido no backend.
  realAlerts: FinancialAlert[];
  realAlertsStatus: RealAlertsStatus;
  realAlertsError: string | null;

  refreshRealAlerts: () => Promise<void>;
  detectRealAlerts: () => Promise<AlertDetectionResult>;
  updateRealAlertStatus: (
    alertId: string,
    status: "expected" | "resolved",
  ) => Promise<void>;
}

const AlertsContext = createContext<AlertsContextValue | null>(null);

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "Não foi possível consultar os alertas.";
}

export function AlertsProvider({ children }: { children: ReactNode }) {
  const { expire } = useSession();

  const [resolutions, setResolutions] = useState<
    Record<string, Resolutions>
  >({});

  const [realAlerts, setRealAlerts] = useState<FinancialAlert[]>([]);
  const [realAlertsStatus, setRealAlertsStatus] =
    useState<RealAlertsStatus>("loading");
  const [realAlertsError, setRealAlertsError] = useState<string | null>(null);

  const resolve = useCallback(
    (
      datasetKey: string,
      alertId: string,
      resolution: AlertResolution,
    ) => {
      setResolutions((current) => ({
        ...current,
        [datasetKey]: {
          ...current[datasetKey],
          [alertId]: resolution,
        },
      }));
    },
    [],
  );

  const refreshRealAlerts = useCallback(async () => {
    setRealAlertsStatus("loading");
    setRealAlertsError(null);

    try {
      const alerts = await listAlerts();
      setRealAlerts(alerts);
      setRealAlertsStatus("ready");
    } catch (error) {
      setRealAlertsError(errorMessage(error));
      setRealAlertsStatus("error");

      if (isUnauthorizedError(error)) {
        void expire();
      }

      throw error;
    }
  }, [expire]);

  const detectRealAlerts = useCallback(async () => {
    const result = await detectAlerts();
    await refreshRealAlerts();
    return result;
  }, [refreshRealAlerts]);

  const updateRealAlertStatus = useCallback(
    async (
      alertId: string,
      status: "expected" | "resolved",
    ) => {
      await updateAlertStatus(alertId, status);
      await refreshRealAlerts();
    },
    [refreshRealAlerts],
  );

  useEffect(() => {
    void refreshRealAlerts().catch(() => undefined);
  }, [refreshRealAlerts]);

  const value = useMemo(
    () => ({
      resolutions,
      resolve,
      realAlerts,
      realAlertsStatus,
      realAlertsError,
      refreshRealAlerts,
      detectRealAlerts,
      updateRealAlertStatus,
    }),
    [
      resolutions,
      resolve,
      realAlerts,
      realAlertsStatus,
      realAlertsError,
      refreshRealAlerts,
      detectRealAlerts,
      updateRealAlertStatus,
    ],
  );

  return (
    <AlertsContext.Provider value={value}>
      {children}
    </AlertsContext.Provider>
  );
}

export function useAlertsStore(): AlertsContextValue {
  const context = useContext(AlertsContext);

  if (!context) {
    throw new Error("useAlertsStore precisa de <AlertsProvider>.");
  }

  return context;
}

// Na tela real, usa os alertas consultados no PostgreSQL.
// Nos estados ?estado=, mantém o contador demonstrativo.
export function usePendingAlertsCount(state: string | null): number {
  const { resolutions, realAlerts } = useAlertsStore();

  if (state === null || state === "real") {
    return pendingCount(realAlerts);
  }

  const { key, dataset } = datasetForState(state);

  const alerts = dataset.alerts.map((alert) =>
    resolutions[key]?.[alert.id]
      ? { ...alert, resolution: resolutions[key][alert.id] }
      : alert,
  );

  return pendingCount(alerts);
}
