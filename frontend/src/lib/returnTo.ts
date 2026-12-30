/** Where to go after login. Anything that isn't a page inside this app becomes the home page. */
export function safeReturnTo(value: string | null): string {
  if (!value?.startsWith('/')) return '/'
  let url: URL
  try {
    // The browser's own parser catches tricks such as "//site" and "/\site".
    url = new URL(value, window.location.origin)
  } catch {
    return '/'
  }
  if (url.origin !== window.location.origin || url.pathname === '/login') return '/'
  // A path such as "/.//site" parses to "//site", which would leave the app if used again.
  if (url.pathname.startsWith('//')) return '/'
  return url.pathname + url.search + url.hash
}

export function loginPath(from: string, sessionEnded: boolean): string {
  const params = new URLSearchParams()
  const target = safeReturnTo(from)
  if (target !== '/') params.set('returnTo', target)
  if (sessionEnded) params.set('ended', '1')
  const query = params.toString()
  return query ? `/login?${query}` : '/login'
}
