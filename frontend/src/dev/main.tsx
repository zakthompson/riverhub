import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { DevPage } from './DevPage'
import './dev.css'

// Everything polls, so report a failure at once and let the next poll recover
const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <DevPage />
    </QueryClientProvider>
  </StrictMode>
)
