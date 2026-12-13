import { useQuery } from '@tanstack/react-query'
import { keys } from '@/features/books/queries'
import { api } from '@/lib/api'

export function useTopic(id: number) {
  return useQuery({
    queryKey: keys.topic(id),
    queryFn: () => api.topic(id),
    enabled: !Number.isNaN(id),
  })
}
