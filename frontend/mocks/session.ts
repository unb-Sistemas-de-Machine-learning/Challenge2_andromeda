// Dados mockados da sidebar e da persona do protótipo (Marina Costa).
// O usuário exibido na sidebar vem da sessão real (/auth/me, SessionProvider);
// currentUser ainda serve às telas financeiras, que seguem com dados demonstrativos.

// O contador de alertas vem da Central de alertas (mocks/alerts).
export interface SidebarData {
  lastImport: string | null; // ISO
}

export const currentUser = {
  name: "Marina Costa",
  firstName: "Marina",
  email: "marina.costa@exemplo.com",
  initials: "MC",
  subtitle: "Conta demonstrativa",
};

// Os números variam com o estado do dashboard escolhido em ?estado=.
const sidebarByState: Record<string, SidebarData> = {
  preenchido: { lastImport: "2026-11-29" },
  insuficiente: { lastImport: "2026-11-29" },
  vazio: { lastImport: null },
};

export function getSidebarMock(state: string | null): SidebarData {
  return sidebarByState[state ?? ""] ?? sidebarByState.preenchido;
}
