import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { createQueryClient } from '@/api/queryClient'
import { loginPath } from '@/lib/returnTo'
import { routes } from '@/routes'
import './index.css'

const router = createBrowserRouter(routes)

const queryClient = createQueryClient((hadSession) => {
  const { pathname, search, hash } = router.state.location
  // Several requests can fail together. Only the first one needs to redirect.
  if (pathname === '/login') return
  void router.navigate(loginPath(pathname + search + hash, hadSession), { replace: true })
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
