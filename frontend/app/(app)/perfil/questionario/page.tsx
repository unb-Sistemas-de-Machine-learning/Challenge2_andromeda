import { redirect } from "next/navigation";

export default function QuestionarioPage() {
  // Old bookmarks now open the modal; there is no separate questionnaire screen.
  redirect("/perfil?questionario=aberto");
}
