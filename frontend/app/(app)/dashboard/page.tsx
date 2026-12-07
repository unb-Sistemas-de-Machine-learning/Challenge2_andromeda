import type { Metadata } from "next";

import PageHeader from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import { DisclaimerFooter } from "@/components/ui/primitives";
import { routes } from "@/lib/routes";

export const metadata: Metadata = {
  title: "Dashboard · FinApp",
};

// Página provisória da Etapa 1: valida o layout e os componentes base.
// O Dashboard completo (três estados) é implementado na Etapa 2.
export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Visão geral"
        subtitle="Olá, Marina. Este é o resumo das suas finanças em novembro de 2026."
        actions={
          <ButtonLink href={routes.importar} variant="primary" icon="upload">
            Importar dados
          </ButtonLink>
        }
      />
      <Card>
        <DataNotice
          icon="dashboard"
          title="Dashboard em implementação"
          description="Layout, menu lateral e componentes base prontos. Os cartões do dashboard entram na próxima etapa."
        />
      </Card>
      <DisclaimerFooter>
        Dados demonstrativos para o protótipo acadêmico SML Challenge 2.
      </DisclaimerFooter>
    </>
  );
}
