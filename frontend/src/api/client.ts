export async function request<T>(
  path: string,
  method = 'GET',
  body?: unknown,
  signal?: AbortSignal,
  idempotencyKey?: string,
): Promise<T> {
  const response = await fetch('/api/v1' + path, {
    method,
    signal,
    headers: {
      ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
      'X-Timezone': Intl.DateTimeFormat().resolvedOptions().timeZone,
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: JSON.stringify(body),
  })
  const value =
    response.status === 204 || response.status === 202 ? undefined : await response.json()
  signal?.throwIfAborted()
  if (!response.ok) throw new Error(value.message)
  return value
}
