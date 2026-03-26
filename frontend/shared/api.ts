// FILE: frontend/shared/api.ts
import axios, {
  AxiosError,
  AxiosInstance,
  AxiosRequestConfig,
  InternalAxiosRequestConfig,
} from 'axios';

type ApiErrorPayload = {
  detail?: string;
  message?: string;
  code?: string;
  [key: string]: unknown;
};

export class ApiClientError extends Error {
  status?: number;
  code?: string;
  payload?: ApiErrorPayload | unknown;
  originalError?: unknown;

  constructor(
    message: string,
    options?: {
      status?: number;
      code?: string;
      payload?: ApiErrorPayload | unknown;
      originalError?: unknown;
    },
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.status = options?.status;
    this.code = options?.code;
    this.payload = options?.payload;
    this.originalError = options?.originalError;
  }
}

function normalizeBaseUrl(raw?: string): string {
  const value = (raw ?? '/api').trim();
  if (!value) return '/api';
  return value.replace(/\/+$/, '');
}

function extractErrorMessage(
  error: AxiosError<ApiErrorPayload>,
  fallback = 'API request failed',
): string {
  const payload = error.response?.data;

  if (typeof payload === 'string' && payload.trim()) {
    return payload;
  }

  if (payload && typeof payload === 'object') {
    if (typeof payload.detail === 'string' && payload.detail.trim()) {
      return payload.detail;
    }
    if (typeof payload.message === 'string' && payload.message.trim()) {
      return payload.message;
    }
  }

  if (typeof error.message === 'string' && error.message.trim()) {
    return error.message;
  }

  return fallback;
}

const API_BASE = normalizeBaseUrl(process.env.NEXT_PUBLIC_API_BASE);

export const api: AxiosInstance = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  timeout: 15_000,
  headers: {
    Accept: 'application/json',
  },
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  config.withCredentials = true;

  config.headers.set?.('Accept', 'application/json');

  if (
    config.data != null &&
    !(config.data instanceof FormData) &&
    !config.headers.has?.('Content-Type')
  ) {
    config.headers.set?.('Content-Type', 'application/json');
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    if (error.code === 'ERR_CANCELED') {
      return Promise.reject(error);
    }

    const payload = error.response?.data;

    return Promise.reject(
      new ApiClientError(extractErrorMessage(error), {
        status: error.response?.status,
        code:
          payload && typeof payload === 'object' && 'code' in payload
            ? String(payload.code)
            : error.code,
        payload,
        originalError: error,
      }),
    );
  },
);

type Cfg<D = unknown> = AxiosRequestConfig<D>;

export async function get<T, D = unknown>(
  url: string,
  config?: Cfg<D>,
): Promise<T> {
  const res = await api.get<T>(url, config);
  return res.data as T;
}

export async function post<T, D = unknown>(
  url: string,
  body?: D,
  config?: Cfg<D>,
): Promise<T> {
  const res = await api.post<T>(url, body, config);
  return res.data as T;
}

export async function put<T, D = unknown>(
  url: string,
  body?: D,
  config?: Cfg<D>,
): Promise<T> {
  const res = await api.put<T>(url, body, config);
  return res.data as T;
}

export async function patch<T, D = unknown>(
  url: string,
  body?: D,
  config?: Cfg<D>,
): Promise<T> {
  const res = await api.patch<T>(url, body, config);
  return res.data as T;
}

export async function del<T, D = unknown>(
  url: string,
  config?: Cfg<D>,
): Promise<T> {
  const res = await api.delete<T>(url, config);
  return res.data as T;
}

export { del as deleteRequest };

export interface ApiDataClient {
  get<T, D = unknown>(url: string, config?: Cfg<D>): Promise<T>;
  post<T, D = unknown>(url: string, body?: D, config?: Cfg<D>): Promise<T>;
  put<T, D = unknown>(url: string, body?: D, config?: Cfg<D>): Promise<T>;
  patch<T, D = unknown>(url: string, body?: D, config?: Cfg<D>): Promise<T>;
  delete<T, D = unknown>(url: string, config?: Cfg<D>): Promise<T>;
  del<T, D = unknown>(url: string, config?: Cfg<D>): Promise<T>;
}

const apiCompat: ApiDataClient = {
  get,
  post,
  put,
  patch,
  delete: del,
  del,
};

export default apiCompat;