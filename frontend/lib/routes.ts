// Rotas das telas do menu. `null` = tela ainda não implementada nesta branch;
// os links aparecem desabilitados em vez de levar a uma página 404.

export const routes = {
  dashboard: "/dashboard",
  perfil: "/perfil",
  perfilEditar: "/perfil/editar",
  // A importação de extratos existe hoje na área logada da página inicial
  // (StatementImporter). A tela dedicada (T6) fica a cargo de outra frente.
  importar: "/",
  transacoes: "/transacoes",
  recorrentes: "/recorrentes",
  alertas: "/alertas",
  economia: "/economia",
  objetivos: "/objetivos",
} as const satisfies Record<string, string | null>;
