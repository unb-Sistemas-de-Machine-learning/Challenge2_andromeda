// Endereço base da API
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Tipos de autenticação

export interface RegisterRequest {
  email: string;
  password: string;
  consent_training: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UserResponse {
  user_id: string;
  email: string;
  consent_training: boolean;
  created_at: string;
}

export interface HealthResponse {
  status: string;
}

// Tratamento padronizado das respostas HTTP

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail;

    const message = Array.isArray(detail)
      ? detail.map((error) => error.msg).join(", ")
      : detail ?? `Erro na API: ${response.status}`;

    throw new Error(message);
  }

  return data as T;
}

// Verificar saúde do backend

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    cache: "no-store",
  });

  return handleResponse<HealthResponse>(response);
}

// Cadastrar usuário

export async function registerUser(
  payload: RegisterRequest
): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  return handleResponse<UserResponse>(response);
}

// Realizar login

export async function loginUser(
  payload: LoginRequest
): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  return handleResponse<UserResponse>(response);
}

// Consultar usuário autenticado

export async function getCurrentUser(): Promise<UserResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });

  return handleResponse<UserResponse>(response);
}

// Encerrar sessão

export async function logoutUser(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    credentials: "include",
  });

  return handleResponse<void>(response);
}