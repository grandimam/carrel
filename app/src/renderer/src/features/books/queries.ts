import { type QueryClient, useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'

export const keys = {
  library: ['library'] as const,
  book: (id: number) => ['book', id] as const,
  topic: (id: number) => ['topic', id] as const,
  thread: (id: number) => ['thread', id] as const,
  threads: ['threads'] as const,
}

/** A book or draft. A draft being built is polled, since it changes as it builds. */
export function useBook(id: number | undefined) {
  return useQuery({
    queryKey: keys.book(id ?? 0),
    queryFn: () => api.book(id!),
    enabled: id !== undefined && !Number.isNaN(id),
    refetchInterval: (query) => (query.state.data?.build_state === 'building' ? 700 : false),
  })
}

/** The shelf. Refreshed every few seconds while a draft on it is building. */
export function useLibrary() {
  return useQuery({
    queryKey: keys.library,
    queryFn: api.library,
    refetchInterval: (query) => (query.state.data?.drafts.some((d) => d.build_state === 'building') ? 3000 : false),
  })
}

/** Refresh everything that shows reading progress or thread counts for a book. */
export function refreshBook(client: QueryClient, bookId: number) {
  void client.invalidateQueries({ queryKey: keys.book(bookId) })
  void client.invalidateQueries({ queryKey: keys.library })
  void client.invalidateQueries({ queryKey: keys.threads })
}
