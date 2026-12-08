"use client";

import ProfileQuestionnaire from "@/components/ProfileQuestionnaire";
import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";

// Questionário de perfil do PR #6 com a API real (/profiles/*), sem mudança de
// lógica. Fica separado do Perfil financeiro do Figma, que segue com dados
// demonstrativos até a decisão sobre o formato do perfil (C35).
export default function QuestionnaireView() {
  const { user } = useSession();

  return (
    <ProfileQuestionnaire
      userId={user.user_id}
      header={
        <PageHeader
          title="Questionário de perfil"
          subtitle="Responda às perguntas para identificar seu perfil financeiro. Você pode refazer quando quiser."
          demo={false}
        />
      }
    />
  );
}