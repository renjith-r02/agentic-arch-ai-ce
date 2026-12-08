/** Simulated network latency for the remaining mock services (standards). */
export const delay = (ms = 250) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Deep-ish clone so callers can't mutate fixtures through returned references. */
export const clone = <T,>(value: T): T => structuredClone(value);

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status = 500,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const BASE = import.meta.env.VITE_API_BASE ?? '/api';

let actingUser: string | undefined;
/** Who the API should treat the caller as (X-AAE-User). There is no login yet, so the session sets this. */
export const setActingUser = (id: string | undefined) => {
  actingUser = id;
};

async function send(path: string, init: { method?: string; body?: BodyInit; query?: Record<string, string | undefined>; headers?: Record<string, string> }): Promise<Response> {
  const qs = init.query
    ? '?' + new URLSearchParams(Object.entries(init.query).filter((e): e is [string, string] => e[1] !== undefined)).toString()
    : '';
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}${qs}`, { method: init.method ?? 'GET', headers: { ...(actingUser ? { 'X-AAE-User': actingUser } : {}), ...init.headers }, body: init.body });
  } catch {
    throw new ApiError('Cannot reach the AAE API. Is aae-api running on port 8100?', 0);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = (await res.json()) as { detail?: unknown };
      if (typeof j.detail === 'string') detail = j.detail;
      else if (j.detail) detail = JSON.stringify(j.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail || `Request failed (${res.status})`, res.status);
  }
  return res;
}

/** JSON request against aae-api. Throws ApiError carrying the server's `detail` message. */
export async function api<T>(path: string, init: { method?: string; body?: unknown; query?: Record<string, string | undefined>; headers?: Record<string, string> } = {}): Promise<T> {
  const res = await send(path, { ...init, body: init.body !== undefined ? JSON.stringify(init.body) : undefined, headers: { ...(init.body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...init.headers } });
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** multipart/form-data upload (the browser sets the boundary, so no Content-Type here). */
export async function upload<T>(path: string, form: FormData): Promise<T> {
  return (await (await send(path, { method: 'POST', body: form })).json()) as T;
}

/** Binary content (an image) fetched with the acting user's header, so it also works when access enforcement is on (an <img src> cannot send headers). */
export async function fetchBlob(path: string, query?: Record<string, string | undefined>): Promise<Blob> {
  return (await send(path, { query })).blob();
}
