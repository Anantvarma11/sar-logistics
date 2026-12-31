export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message)
  }
}

interface ErrorBody {
  error?: { code: string; message: string; details?: Record<string, unknown> }
}

interface Options {
  method?: string
  json?: unknown
  form?: FormData
}

/** Changes that are still on their way to the server. */
const onTheirWay = new Map<string, Promise<unknown>>()

/**
 * A second click can come before the page has switched the button off. If the same change is still on its
 * way, both clicks share its answer, so nothing is saved twice.
 */
export function api<T>(path: string, options: Options = {}): Promise<T> {
  if (!options.method || options.form) return send<T>(path, options)
  const change = `${options.method} ${path} ${JSON.stringify(options.json)}`
  const same = onTheirWay.get(change)
  if (same) return same as Promise<T>
  const sent = send<T>(path, options).finally(() => onTheirWay.delete(change))
  onTheirWay.set(change, sent)
  return sent
}

/** The session travels in an HttpOnly cookie, so no code here ever touches a token. */
async function send<T>(path: string, options: Options): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      headers: options.json === undefined ? {} : { 'Content-Type': 'application/json' },
      // The browser sets the right content type for a form with a file.
      body: options.form ?? (options.json === undefined ? undefined : JSON.stringify(options.json)),
    })
  } catch {
    throw new ApiError(0, 'offline', "Can't reach the server. Check your connection and try again.")
  }
  if (response.status === 204) return undefined as T
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const error = (body as ErrorBody | null)?.error
    throw new ApiError(
      response.status,
      error?.code ?? 'request_failed',
      error?.message ?? 'Something went wrong. Please try again.',
      error?.details,
    )
  }
  return body as T
}
