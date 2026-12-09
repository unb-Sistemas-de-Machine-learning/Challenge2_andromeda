// Regras de apresentação das telas de Login e Cadastro e da sessão.
// Não faz chamadas à API: as requisições continuam em lib/api.ts.

import type { FormAlertTone } from "@/components/ui/forms";

export interface AuthAlert {
  tone: FormAlertTone;
  title: string;
  description?: string;
}

export interface LoginValues {
  email: string;
  password: string;
}

export interface RegisterValues {
  name: string;
  email: string;
  password: string;
  confirmPassword: string;
  consentTraining: boolean;
}

export type LoginErrors = Partial<Record<keyof LoginValues, string>>;
export type RegisterErrors = Partial<
  Record<Exclude<keyof RegisterValues, "consentTraining">, string>
>;

// Mesmos limites do backend (RegisterRequest: 8 a 128 caracteres).
export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 128;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateEmail(email: string) {
  if (!email.trim()) return "Informe seu e-mail.";
  if (!EMAIL_PATTERN.test(email.trim())) return "Informe um e-mail válido.";
  return undefined;
}

export function validateLogin(values: LoginValues): LoginErrors {
  const errors: LoginErrors = {};
  const email = validateEmail(values.email);
  if (email) errors.email = email;
  if (!values.password) errors.password = "Informe sua senha.";
  return errors;
}

// requireName: o backend ainda não recebe o nome; o campo é opcional na integração.
export function validateRegister(
  values: RegisterValues,
  { requireName = true }: { requireName?: boolean } = {},
): RegisterErrors {
  const errors: RegisterErrors = {};

  if (requireName && !values.name.trim()) errors.name = "Informe seu nome.";

  const email = validateEmail(values.email);
  if (email) errors.email = email;

  if (values.password.length < PASSWORD_MIN_LENGTH) {
    errors.password = `A senha precisa ter pelo menos ${PASSWORD_MIN_LENGTH} caracteres.`;
  } else if (values.password.length > PASSWORD_MAX_LENGTH) {
    errors.password = `A senha pode ter no máximo ${PASSWORD_MAX_LENGTH} caracteres.`;
  }

  if (!values.confirmPassword) {
    errors.confirmPassword = "Confirme sua senha.";
  } else if (values.confirmPassword !== values.password) {
    errors.confirmPassword = "As senhas não coincidem.";
  }

  return errors;
}

export function hasErrors(errors: object) {
  return Object.values(errors).some(Boolean);
}

// Converte as mensagens da API (em inglês, ver backend/app/api/routes/auth.py)
// nos textos do protótipo. Credenciais inválidas usam mensagem genérica (US01.02).
const apiMessages: Record<string, AuthAlert> = {
  "Invalid email or password.": {
    tone: "error",
    title: "E-mail ou senha incorretos.",
    description: "Confira os dados e tente novamente.",
  },
  "Account temporarily locked. Try again later.": {
    tone: "warning",
    title: "Acesso bloqueado temporariamente.",
    description:
      "Houve 5 tentativas incorretas. Aguarde 15 minutos para tentar de novo.",
  },
  "Email already registered.": {
    tone: "error",
    title: "Este e-mail já está cadastrado.",
    description: "Entre na sua conta ou use outro e-mail.",
  },
};

export function authAlertFromError(error: unknown): AuthAlert {
  // fetch lança TypeError quando o servidor não responde.
  if (error instanceof TypeError) {
    return {
      tone: "error",
      title: "Não foi possível conectar ao servidor.",
      description: "Verifique sua conexão e tente novamente.",
    };
  }

  const message = error instanceof Error ? error.message : "";
  return (
    apiMessages[message] ?? {
      tone: "error",
      title: "Não foi possível concluir a operação.",
      description: message || "Tente novamente em instantes.",
    }
  );
}

export const registerSuccessAlert: AuthAlert = {
  tone: "success",
  title: "Conta criada.",
  description: "Entre com seu e-mail e senha para continuar.",
};

// Sessão

export const authRoutes = {
  login: "/login",
  cadastro: "/cadastro",
} as const;

// Resposta 401 de get_current_user (backend/app/api/dependencies.py): cookie
// ausente, JWT expirado ou inválido. lib/api.ts só repassa a mensagem.
const EXPIRED_SESSION_MESSAGE = "Invalid or expired authentication token.";

export function isUnauthorizedError(error: unknown) {
  return error instanceof Error && error.message === EXPIRED_SESSION_MESSAGE;
}

// Motivo exibido no login ao chegar por redirecionamento (?sessao=).
export type SessionNotice = "expirada" | "encerrada";

export const sessionNoticeAlerts: Record<SessionNotice, AuthAlert> = {
  expirada: {
    tone: "warning",
    title: "Sua sessão expirou.",
    description: "Entre novamente para continuar de onde parou.",
  },
  encerrada: {
    tone: "success",
    title: "Você saiu da sua conta.",
  },
};

export function parseSessionNotice(value: string | undefined): SessionNotice | null {
  return value === "expirada" || value === "encerrada" ? value : null;
}

// Destino após o login (?proximo=). Só caminhos internos, para não virar
// redirecionamento aberto para outro site.
export function safeNextPath(value: string | undefined, fallback = "/dashboard") {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) {
    return fallback;
  }
  const path = value.split("?")[0];
  if (path === authRoutes.login || path === authRoutes.cadastro) return fallback;
  return value;
}

// Link de login que volta para a página atual depois da autenticação.
export function loginUrl(next: string, notice?: SessionNotice) {
  const params = new URLSearchParams({ proximo: next });
  if (notice) params.set("sessao", notice);
  return `${authRoutes.login}?${params}`;
}

// A API não retorna nome (C22): o avatar usa a inicial do e-mail.
export function emailInitial(email: string) {
  return (email.trim().charAt(0) || "?").toUpperCase();
}
