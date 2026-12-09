"use client";

import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import StatePanel from "@/components/ui/StatePanel";
import { Skeleton } from "@/components/ui/primitives";
import { isUnauthorizedError } from "@/lib/auth";
import { fetchRealDashboard, type RealDashboardResult } from "@/lib/dashboardApi";
import { routes } from "@/lib/routes";

import DashboardView from "./DashboardView";
import EmptyDashboard from "./EmptyDashboard";
import styles from "./dashboard.module.css";

type Phase = { status: "carregando" } | { status: "erro" } | { status: "pronto"; result: RealDashboardResult };

const DEFAULT_GREETING = "Resumo das suas finanças a partir dos extratos importados.";

function LoadingDashboard() {
  return (
    <div role="status">
      <span className="sr-only">Carregando seu painel…</span>
      <div className={styles.kpis} aria-hidden="true">
        {[0, 1, 2].map((index) => (
          <Card key={index}>
            <Skeleton width="45%" height={14} />
            <Skeleton width="70%" height={32} />
            <Skeleton width="55%" height={12} />
          </Card>
        ))}
      </div>
      <div className={styles.rowWide} aria-hidden="true">
        {[0, 1].map((index) => (
          <Card key={index}>
            <Skeleton width="35%" height={16} />
            <Skeleton width="100%" height={220} radius={8} />
          </Card>
        ))}
      </div>
    </div>
  );
}

// Dashboard com os dados reais do usuário (sem ?estado=). Busca no navegador,
// pois o cookie de sessão é httpOnly e pertence à API.
export default function DashboardLoader() {
  const { expire } = useSession();
  const [phase, setPhase] = useState<Phase>({ status: "carregando" });

  const load = useCallback(async () => {
    setPhase({ status: "carregando" });
    try {
      setPhase({ status: "pronto", result: await fetchRealDashboard() });
    } catch (error) {
      // Sessão expirada volta para o login; os demais erros mostram "Tentar novamente".
      if (isUnauthorizedError(error)) {
        void expire();
        return;
      }
      setPhase({ status: "erro" });
    }
  }, [expire]);

  useEffect(() => {
    void load();
  }, [load]);

  const result = phase.status === "pronto" ? phase.result : null;
  const subtitle =
    phase.status === "carregando"
      ? "Carregando seus dados…"
      : result?.kind === "dados"
        ? result.data.greeting
        : DEFAULT_GREETING;

  return (
    <>
      <PageHeader
        title="Visão geral"
        subtitle={subtitle}
        demo={false}
        actions={
          <ButtonLink href={routes.importar} variant="primary" icon="upload">
            Importar dados
          </ButtonLink>
        }
      />

      {phase.status === "carregando" && <LoadingDashboard />}

      {phase.status === "erro" && (
        <Card>
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            role="alert"
            title="Não foi possível carregar o painel"
            actions={<Button onClick={() => void load()}>Tentar novamente</Button>}
          >
            Ocorreu um problema ao buscar seus extratos. Verifique sua conexão e tente novamente em
            alguns instantes.
          </StatePanel>
        </Card>
      )}

      {result?.kind === "sem-importacoes" && (
        <EmptyDashboard
          data={{
            state: "vazio",
            greeting: DEFAULT_GREETING,
            profileHighlights: [],
            disclaimer:
              "As análises são calculadas a partir dos extratos que você importar e não constituem consultoria financeira.",
          }}
        />
      )}

      {result?.kind === "processando" && (
        <Card>
          <StatePanel
            icon="clock"
            role="status"
            title="Seu extrato está em processamento"
            actions={
              <>
                <Button variant="primary" onClick={() => void load()}>
                  Atualizar
                </Button>
                <ButtonLink href={routes.importar} variant="secondary">
                  Ver importações
                </ButtonLink>
              </>
            }
          >
            Assim que o processamento terminar, receitas, despesas, saldo e as últimas transações
            aparecem aqui.
          </StatePanel>
        </Card>
      )}

      {result?.kind === "dados" && <DashboardView data={result.data} />}
    </>
  );
}
