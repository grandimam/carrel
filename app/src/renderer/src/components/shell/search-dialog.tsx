/** ⌘K: search books, topic pages and threads. */
import { useQuery } from '@tanstack/react-query'
import { BookOpen, FileText, MessageSquare } from 'lucide-react'
import { createContext, type ReactNode, useContext, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '@/components/ui/command'
import { api } from '@/lib/api'
import type { SearchHit } from '@/lib/types'

const SearchContext = createContext<{ openSearch: () => void }>({ openSearch: () => {} })

export const useSearch = () => useContext(SearchContext)

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return debounced
}

function hitPath(hit: SearchHit): string {
  if (hit.kind === 'book') return `/books/${hit.book_id}`
  if (hit.kind === 'topic') return `/books/${hit.book_id}/topics/${hit.topic_id}`
  return `/books/${hit.book_id}/topics/${hit.topic_id}/threads/${hit.id}`
}

const ICONS = { book: BookOpen, topic: FileText, thread: MessageSquare }

export function SearchProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const debounced = useDebounced(query.trim(), 150)
  const navigate = useNavigate()

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === 'k' && (event.metaKey || event.ctrlKey)) {
        event.preventDefault()
        setOpen((value) => !value)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const results = useQuery({
    queryKey: ['search', debounced],
    queryFn: () => api.search(debounced),
    enabled: open && debounced.length > 0,
    placeholderData: (previous) => previous,
  })

  const go = (hit: SearchHit) => {
    setOpen(false)
    setQuery('')
    navigate(hitPath(hit))
  }

  const groups: [string, SearchHit[]][] = results.data
    ? [
        ['Books', results.data.books],
        ['Topics', results.data.topics],
        ['Threads', results.data.threads],
      ]
    : []

  return (
    <SearchContext.Provider value={{ openSearch: () => setOpen(true) }}>
      {children}
      <CommandDialog
        open={open}
        onOpenChange={setOpen}
        title="Search"
        description="Search books, topics and threads"
        className="top-[18%] translate-y-0 sm:max-w-[600px]"
        showCloseButton={false}
        shouldFilter={false}
      >
        <CommandInput
          value={query}
          onValueChange={setQuery}
          placeholder="Search books, topics and threads"
          className="text-[14px]"
        />
        {/* Results come from the server, so cmdk's own filtering is off. */}
        <CommandList className="max-h-[420px]">
          {debounced && !results.isFetching && <CommandEmpty>No matches for “{debounced}”.</CommandEmpty>}
          {groups.map(
            ([heading, hits]) =>
              hits.length > 0 && (
                <CommandGroup key={heading} heading={heading}>
                  {hits.map((hit) => {
                    const Icon = ICONS[hit.kind]
                    return (
                      <CommandItem
                        key={`${hit.kind}-${hit.id}`}
                        value={`${hit.kind}-${hit.id}`}
                        onSelect={() => go(hit)}
                        className="items-start gap-3 py-2"
                      >
                        <Icon className="mt-0.5 size-4 text-ink-3" strokeWidth={1.75} />
                        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <div className="flex items-baseline gap-2">
                            <span className="truncate font-medium text-ink">{hit.title}</span>
                            <span className="shrink-0 text-[12px] text-ink-3">{hit.context}</span>
                          </div>
                          {hit.snippet && <span className="line-clamp-2 text-[12.5px] text-ink-2">{hit.snippet}</span>}
                        </div>
                      </CommandItem>
                    )
                  })}
                </CommandGroup>
              ),
          )}
        </CommandList>
      </CommandDialog>
    </SearchContext.Provider>
  )
}
