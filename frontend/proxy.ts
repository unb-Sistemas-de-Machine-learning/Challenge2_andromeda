import { NextResponse, type NextRequest } from "next/server";

// Proteção otimista das telas financeiras: sem o cookie de sessão, nem chega a
// renderizar e vai para o login. A validação real (JWT expirado, usuário
// removido) fica no SessionProvider, que consulta /auth/me.
//
// O cookie httpOnly é gravado pela API (backend/app/api/routes/auth.py). Cookies
// não separam portas, então ele chega aqui enquanto front e API estiverem no
// mesmo host (localhost:3000 e localhost:8000, como no docker-compose).
const SESSION_COOKIE = "finapp_access_token";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (/^\/(?:receitas|pessoas|recorrentes|economia|objetivos)(?:\/|$)/.test(pathname)) {
    return new NextResponse(null, { status: 404 });
  }
  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();

  const url = new URL("/login", request.url);
  url.searchParams.set("proximo", `${pathname}${search}`);
  return NextResponse.redirect(url);
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/perfil/:path*",
    "/transacoes/:path*",
    "/receitas/:path*",
    "/pessoas/:path*",
    "/recorrentes/:path*",
    "/alertas/:path*",
    "/economia/:path*",
    "/objetivos/:path*",
    "/importar/:path*",
  ],
};
