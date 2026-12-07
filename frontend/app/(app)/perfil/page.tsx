import type { Metadata } from "next";

import PageHeader from "@/components/layout/PageHeader";
import Card from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";

export const metadata: Metadata = {
  title: "Perfil financeiro · FinApp",
};

// Página provisória da Etapa 1. Visualização e edição entram nas Etapas 3 e 4.
export default function PerfilPage() {
  return (
    <>
      <PageHeader
        title="Perfil financeiro"
        subtitle="Informações usadas para personalizar suas análises e recomendações."
      />
      <Card>
        <DataNotice
          icon="user"
          title="Perfil financeiro em implementação"
          description="A visualização e a edição do perfil entram nas próximas etapas."
        />
      </Card>
    </>
  );
}
