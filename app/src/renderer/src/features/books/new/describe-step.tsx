/** Step 1: the reader says what they want to learn. */
import { BookText, FileText, Link2, NotebookPen, Plus, X } from 'lucide-react'
import { type FormEvent, type ReactNode, useRef, useState } from 'react'
import { Eyebrow, Kbd, Meta, Notice, Segmented, SectionLabel, Spinner } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { BookInputs, Depth, SourceIn, SourceKind } from '@/lib/types'

export const DEPTHS: { value: Depth; label: string; topics: number }[] = [
  { value: 'overview', label: 'Overview', topics: 10 },
  { value: 'standard', label: 'Standard', topics: 20 },
  { value: 'deep', label: 'Deep', topics: 32 },
]

export const EMPTY_INPUTS: BookInputs = { area: '', goal: '', known: '', depth: 'standard', search_web: true, sources: [] }

const KINDS: Record<SourceKind, { label: string; icon: typeof BookText }> = {
  book: { label: 'Book', icon: BookText },
  'write-up': { label: 'Write-up', icon: FileText },
  link: { label: 'Link', icon: Link2 },
  notes: { label: 'File', icon: NotebookPen },
}

const MAX_FILE_CHARS = 200_000

function Field({ label, optional, children }: { label: string; optional?: boolean; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-2">
      <span className="text-[12.5px] font-semibold text-ink-2">
        {label}
        {optional && <span className="font-normal text-ink-3"> · optional</span>}
      </span>
      {children}
    </label>
  )
}

function Sources({ inputs, onChange }: { inputs: BookInputs; onChange: (inputs: BookInputs) => void }) {
  const [adding, setAdding] = useState(false)
  const [entry, setEntry] = useState('')
  const [fileError, setFileError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const sources = inputs.sources
  const setSources = (next: SourceIn[]) => onChange({ ...inputs, sources: next })

  const addEntry = () => {
    const value = entry.trim()
    if (!value) return
    const isLink = /^https?:\/\/\S+$/i.test(value)
    const title = isLink ? value.replace(/^https?:\/\/(www\.)?/i, '').replace(/\/$/, '') : value
    setSources([...sources, isLink ? { kind: 'link', title, url: value } : { kind: 'book', title }])
    setEntry('')
  }

  const addFiles = async (files: FileList | null) => {
    setFileError(null)
    const added: SourceIn[] = []
    for (const file of Array.from(files ?? [])) {
      if (!/\.(txt|md|markdown)$/i.test(file.name) && !file.type.startsWith('text/')) {
        setFileError(`${file.name} isn't a text or Markdown file.`)
        continue
      }
      added.push({ kind: 'notes', title: file.name, text: (await file.text()).slice(0, MAX_FILE_CHARS) })
    }
    if (added.length) setSources([...sources, ...added])
    if (fileInput.current) fileInput.current.value = ''
  }

  return (
    <div className="flex flex-col gap-2">
      <span className="text-[12.5px] font-semibold text-ink-2">Sources</span>
      <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-e1">
        <label className="flex min-h-[38px] cursor-pointer items-center gap-2.5 border-b border-line px-3">
          <input
            type="checkbox"
            checked={inputs.search_web}
            onChange={(e) => onChange({ ...inputs, search_web: e.target.checked })}
            className="size-4 shrink-0 accent-brand"
          />
          <span className="min-w-0 flex-1">Search the web for books and write-ups</span>
        </label>
        {sources.map((source, i) => {
          const Icon = KINDS[source.kind].icon
          return (
            <div key={`${source.title}-${i}`} className="group flex min-h-[38px] items-center gap-2.5 border-b border-line px-3">
              <Icon className="size-[15px] shrink-0 text-ink-3" strokeWidth={1.75} aria-hidden />
              <span className="min-w-0 flex-1 truncate">{source.title}</span>
              <Meta>{KINDS[source.kind].label}</Meta>
              <button
                type="button"
                aria-label={`Remove ${source.title}`}
                onClick={() => setSources(sources.filter((_, j) => j !== i))}
                className="-mr-1 flex size-6 items-center justify-center rounded-sm text-ink-3 opacity-0 group-hover:opacity-100 hover:bg-hover hover:text-ink focus-visible:opacity-100"
              >
                <X className="size-3.5" />
              </button>
            </div>
          )
        })}
        {adding ? (
          <div className="flex min-h-[38px] items-center gap-1 pr-1.5 pl-3">
            <Plus className="size-[15px] shrink-0 text-brand" strokeWidth={1.75} aria-hidden />
            <input
              autoFocus
              value={entry}
              onChange={(e) => setEntry(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  addEntry()
                } else if (e.key === 'Escape') {
                  setAdding(false)
                }
              }}
              placeholder="Paste a link, or name a book"
              aria-label="Add a source"
              className="h-9 min-w-0 flex-1 bg-transparent px-1.5 text-[13.5px] outline-none placeholder:text-ink-3 focus-visible:shadow-none"
            />
            {entry.trim() ? (
              <Button type="button" variant="ghost" size="sm" className="text-brand" onClick={addEntry}>
                Add
              </Button>
            ) : (
              <Button type="button" variant="ghost" size="sm" onClick={() => fileInput.current?.click()}>
                Choose a file…
              </Button>
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setAdding(true)}
            className="flex h-[38px] w-full items-center gap-2.5 px-3 text-left font-medium text-brand hover:bg-hover"
          >
            <Plus className="size-[15px]" strokeWidth={1.75} aria-hidden />
            <span className="flex-1">Add your own links or files</span>
          </button>
        )}
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          accept=".txt,.md,.markdown,text/plain,text/markdown"
          onChange={(e) => void addFiles(e.target.files)}
        />
      </div>
      {fileError && <Meta className="text-[#7a271a]">{fileError}</Meta>}
    </div>
  )
}

function NextStep({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <div className="flex gap-3.5">
      <span className="flex size-5 shrink-0 items-center justify-center rounded-full border border-line-strong bg-surface font-mono text-[10.5px] text-ink-2">
        {n}
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="text-[14.5px] font-semibold">{title}</div>
        <div className="leading-normal text-ink-2">{children}</div>
      </div>
    </div>
  )
}

export function DescribeStep({
  initial,
  notice,
  busy,
  error,
  onSubmit,
}: {
  initial: BookInputs
  notice?: ReactNode
  busy: boolean
  error: string | null
  onSubmit: (inputs: BookInputs) => void
}) {
  const [inputs, setInputs] = useState<BookInputs>(initial)
  const depth = DEPTHS.find((d) => d.value === inputs.depth)!
  const ready = inputs.area.trim().length >= 2 && !busy

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (ready) onSubmit(inputs)
  }

  return (
    <div className="flex flex-wrap items-start gap-x-16 gap-y-11">
      <form onSubmit={submit} className="flex min-w-0 flex-[1_1_400px] flex-col gap-[22px]">
        <div className="flex flex-col gap-3">
          <Eyebrow>New book</Eyebrow>
          <h1 className="m-0 font-serif text-[44px] leading-[1.08] font-medium tracking-[-0.02em]">
            What do you want to learn?
          </h1>
          <p className="m-0 max-w-[460px] text-[14.5px] leading-[1.55] text-ink-2">
            Name an area. You get a fixed list of topics, a page for each one, and threads to discuss them.
          </p>
        </div>
        {notice}
        <Field label="Area">
          <Input
            autoFocus
            required
            minLength={2}
            value={inputs.area}
            placeholder="Platforms for autonomous AI agents"
            onChange={(e) => setInputs({ ...inputs, area: e.target.value })}
          />
        </Field>
        <Field label="What you want to be able to do">
          <Input
            value={inputs.goal}
            placeholder="Build one myself"
            onChange={(e) => setInputs({ ...inputs, goal: e.target.value })}
          />
        </Field>
        <Field label="What you already know" optional>
          <Input
            value={inputs.known}
            placeholder="Python and web backends. New to agents."
            onChange={(e) => setInputs({ ...inputs, known: e.target.value })}
          />
        </Field>
        <div className="flex flex-col gap-2">
          <span className="text-[12.5px] font-semibold text-ink-2">Depth</span>
          <Segmented
            label="Depth"
            value={inputs.depth}
            onChange={(value) => setInputs({ ...inputs, depth: value })}
            options={DEPTHS.map(({ value, label }) => ({ value, label }))}
          />
          <Meta>About {depth.topics} topics</Meta>
        </div>
        <Sources inputs={inputs} onChange={setInputs} />
        {error && <Notice>{error}</Notice>}
        <div className="flex flex-wrap items-center gap-3.5 pt-1">
          <Button type="submit" disabled={!ready}>
            {busy && <Spinner className="text-white" />}
            Propose contents <Kbd onDark>↵</Kbd>
          </Button>
          <Meta>Nothing is added until you approve.</Meta>
        </div>
      </form>

      <section
        aria-label="What happens next"
        className="flex min-w-0 flex-[1_1_380px] flex-col gap-5 rounded-lg border border-line bg-surface p-6 shadow-e1"
      >
        <SectionLabel>What happens next</SectionLabel>
        <NextStep n={1} title="Find sources">
          {inputs.search_web
            ? 'Searches for reference books and engineering write-ups on the area.'
            : 'Uses the sources you list, and what’s known about the area.'}
        </NextStep>
        <NextStep n={2} title="Merge their contents">
          Reads each table of contents and merges them into parts and topics, ordered for your goal.
        </NextStep>
        <NextStep n={3} title="You review">
          Ask for changes or edit topics by hand. The book is added only when you approve.
        </NextStep>
        <div className="border-t border-line pt-[18px] leading-normal text-ink-3">
          Pages are written later, one at a time, the first time you open each topic.
        </div>
      </section>
    </div>
  )
}
