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

/** The session travels in an HttpOnly cookie, so no code here ever touches a token. */
export async function api<T>(path: string, options: { method?: string; json?: unknown; form?: FormData } = {}): Promise<T> {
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
