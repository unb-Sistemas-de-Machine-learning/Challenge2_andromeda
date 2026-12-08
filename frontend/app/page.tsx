import { cookies } from "next/headers";
import { redirect } from "next/navigation";

// Entrada do FinApp. Com cookie de sessão segue para o Dashboard, onde o
// SessionProvider confirma o usuário em /auth/me (sessão inválida volta para o
// login com aviso); sem cookie, vai para o login moderno.
//
// A antiga área logada desta página foi dividida em rotas autenticadas:
// ProfileQuestionnaire → /perfil/questionario e StatementImporter → /importar.
const SESSION_COOKIE = "finapp_access_token";

export default async function Home() {
  const cookieStore = await cookies();
  redirect(cookieStore.has(SESSION_COOKIE) ? "/dashboard" : "/login");
}
