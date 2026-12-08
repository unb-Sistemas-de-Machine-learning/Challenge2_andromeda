import type { Metadata } from "next";

import QuestionnaireView from "@/components/profile/QuestionnaireView";

export const metadata: Metadata = {
  title: "Questionário de perfil · FinApp",
};

export default function QuestionarioPage() {
  return <QuestionnaireView />;
}
