export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

/** Calls the same-origin proxy (/api/*). The key header is only sent when the user supplied one. */
export async function api<T>(path: string, key: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(path, {
    ...init,
    cache: "no-store",
    headers: { "content-type": "application/json", ...(key ? { "x-api-key": key } : {}), ...(init.headers as Record<string, string> | undefined) },
  });
  if (!r.ok) throw new ApiError(r.status, `${r.status} ${(await r.text()).slice(0, 200)}`);
  return (await r.json()) as T;
}
