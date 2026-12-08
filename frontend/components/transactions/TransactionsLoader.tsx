"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import { isUnauthorizedError } from "@/lib/auth";
import { EMPTY_TRANSACTIONS, fetchTransactionsDataset } from "@/lib/transactionsApi";
import type { TransactionFilters, TransactionsDataset } from "@/mocks/transactions/types";

import TransactionsView from "./TransactionsView";

type Phase = "carregando" | "erro" | "pronto";

// Busca as transações reais no navegador (o cookie de sessão é httpOnly e
// pertence à API) e reaproveita a TransactionsView do protótipo.
export default function TransactionsLoader({
  initialFilters,
}: {
  initialFilters: TransactionFilters;
}) {
  const { expire } = useSession();
  const [phase, setPhase] = useState<Phase>("carregando");
  const [data, setData] = useState<TransactionsDataset>(EMPTY_TRANSACTIONS);

  const load = useCallback(async () => {
    setPhase("carregando");
    try {
      setData(await fetchTransactionsDataset());
      setPhase("pronto");
    } catch (error) {
      // Sessão expirada volta para o login; os demais erros mostram "Tentar novamente".
      if (isUnauthorizedError(error)) {
        void expire();
        return;
      }
      setPhase("erro");
    }
  }, [expire]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <TransactionsView
      // Remonta ao trocar de fase para a view assumir o novo estado inicial.
      key={phase}
      mode="real"
      data={data}
      initialState={phase === "pronto" ? "lista" : phase}
      initialFilters={initialFilters}
      fromDashboard={false}
      onRetry={load}
    />
  );
}
