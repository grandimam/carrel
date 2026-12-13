/**
 * The frame every screen sits in: a header that doubles as the title bar,
 * the view rail, an optional book sidebar, the page, and a status bar.
 */
import { useQuery } from '@tanstack/react-query'
import { LibraryBig, List, MessageSquare, Search } from 'lucide-react'
import { Fragment, type ReactNode, useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { Kbd } from '@/components/common'
import { Logo } from '@/components/logo'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { api } from '@/lib/api'
import { isMac, modKey } from '@/lib/format'
import { cn } from '@/lib/utils'
import { useSearch } from './search-dialog'

export interface Crumb {
  label: string
  to?: string
}

export type RailView = 'library' | 'contents' | 'threads'

interface ShellProps {
  crumbs: Crumb[]
  /** Small text at the right of the header, e.g. "07 of 20". */
  meta?: ReactNode
  rail?: RailView
  /** The book the Contents view should open; defaults to the last one read. */
  bookId?: number
  sidebar?: ReactNode
  /** Status bar: a bold label, then items; `statusRight` sits at the far end. */
  status: { label: string; items?: ReactNode[]; right?: ReactNode }
  /** White page background (reading views) instead of the ground colour. */
  surface?: boolean
  /** Scroll the page back to the top when this changes. */
  scrollKey?: string | number
  children: ReactNode
}

const iconProps = { className: 'size-[18px]', strokeWidth: 1.75, 'aria-hidden': true } as const

function RailItem({
  label,
  active,
  to,
  onClick,
  disabled,
  children,
}: {
  label: string
  active?: boolean
  to?: string
  onClick?: () => void
  disabled?: boolean
  children: ReactNode
}) {
  const className = cn(
    'flex size-9 items-center justify-center rounded-md text-ink-2 hover:bg-hover hover:text-ink',
    active && 'bg-brand-soft text-brand hover:bg-brand-soft hover:text-brand',
    disabled && 'pointer-events-none opacity-40',
  )
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        {to && !disabled ? (
          <Link to={to} className={className} aria-label={label} aria-current={active ? 'page' : undefined}>
            {children}
          </Link>
        ) : (
          <button type="button" className={className} aria-label={label} onClick={onClick} disabled={disabled}>
            {children}
          </button>
        )}
      </TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  )
}

export function AppShell({ crumbs, meta, rail, bookId, sidebar, status, surface, scrollKey, children }: ShellProps) {
  const { openSearch } = useSearch()
  const library = useQuery({ queryKey: ['library'], queryFn: api.library, enabled: bookId === undefined })
  const contentsBook = bookId ?? library.data?.continue_reading?.book.id ?? library.data?.books[0]?.id
  const scroller = useRef<HTMLElement>(null)

  useEffect(() => {
    scroller.current?.scrollTo({ top: 0 })
  }, [scrollKey])

  return (
    <div className="flex h-full flex-col bg-ground text-ink">
      <header
        className={cn(
          'drag flex min-h-12 shrink-0 items-center gap-3 border-b border-line py-1.5 pr-3.5',
          isMac ? 'pl-[84px]' : 'pl-3.5',
        )}
      >
        <div className="flex min-w-0 flex-1 basis-0 items-center gap-3">
          <Link to="/" aria-label="Library" className="shrink-0 rounded-[5px]">
            <Logo className="size-[22px]" />
          </Link>
          <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-[13px]">
            {crumbs.map((crumb, i) => (
              <Fragment key={`${crumb.label}-${i}`}>
                {i > 0 && (
                  <span aria-hidden className="text-line-strong">
                    /
                  </span>
                )}
                {crumb.to ? (
                  <Link to={crumb.to} className="truncate text-ink-2 hover:text-ink">
                    {crumb.label}
                  </Link>
                ) : (
                  <span className="truncate font-semibold" aria-current="page">
                    {crumb.label}
                  </span>
                )}
              </Fragment>
            ))}
          </nav>
        </div>
        <button
          type="button"
          onClick={openSearch}
          className="flex h-8 w-full max-w-[440px] items-center gap-2 rounded-md border border-line-strong bg-surface pr-2 pl-2.5 text-[13px] text-ink-3 shadow-e1 hover:border-[#b4b3ac]"
        >
          <Search className="size-[15px]" strokeWidth={1.75} aria-hidden />
          <span className="flex-1 text-left">Search books, topics and threads</span>
          <Kbd>{modKey}K</Kbd>
        </button>
        <div className="flex flex-1 basis-0 justify-end text-[12.5px] whitespace-nowrap text-ink-3">{meta}</div>
      </header>

      <div className="flex min-h-0 flex-1">
        <nav aria-label="Views" className="flex w-[52px] shrink-0 flex-col items-center gap-1 border-r border-line px-2 py-2.5">
          <RailItem label="Library" to="/" active={rail === 'library'}>
            <LibraryBig {...iconProps} />
          </RailItem>
          <RailItem
            label="Contents"
            to={contentsBook ? `/books/${contentsBook}` : undefined}
            disabled={!contentsBook}
            active={rail === 'contents'}
          >
            <List {...iconProps} />
          </RailItem>
          <RailItem label={`Search (${modKey}K)`} onClick={openSearch}>
            <Search {...iconProps} />
          </RailItem>
          <RailItem label="All threads" to="/threads" active={rail === 'threads'}>
            <MessageSquare {...iconProps} />
          </RailItem>
        </nav>

        {sidebar && (
          <aside
            aria-label="Book"
            className="hidden w-[300px] shrink-0 flex-col gap-px overflow-y-auto border-r border-line px-2 pt-2.5 pb-4 lg:flex"
          >
            {sidebar}
          </aside>
        )}

        <main ref={scroller} className={cn('relative min-w-0 flex-1 overflow-y-auto', surface && 'bg-surface')}>
          {children}
        </main>
      </div>

      <footer className="flex shrink-0 flex-wrap gap-x-[18px] gap-y-1 border-t border-line px-3.5 py-1.5 text-[12px] text-ink-3">
        <span className="font-semibold text-ink-2">{status.label}</span>
        {status.items?.map((item, i) => <span key={i}>{item}</span>)}
        {status.right && <span className="ml-auto">{status.right}</span>}
      </footer>
    </div>
  )
}
