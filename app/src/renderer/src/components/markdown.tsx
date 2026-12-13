/**
 * Markdown for pages (serif, reading size) and tutor replies (sans, chat size).
 * On pages, passages that threads were started from are highlighted and link
 * to their thread.
 *
 * Math is written in double dollars, `$$x$$` inline or `$$` on lines of their
 * own for a display. Single dollars stay text, so prices aren't taken for math;
 * books imported from Markdown have their `$x$` stored as `$$x$$`.
 */
import { Check, Copy } from 'lucide-react'
import { type ComponentProps, memo, type ReactNode, useState } from 'react'
import 'katex/dist/katex.min.css'
import ReactMarkdown, { type Components, type Options } from 'react-markdown'
import rehypeKatex from 'rehype-katex'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

// ---- highlighting thread quotes ---------------------------------------------

interface HastNode {
  type: string
  value?: string
  tagName?: string
  properties?: Record<string, unknown>
  children?: HastNode[]
}

export interface Anchor {
  quote: string
  threadId: number
}

const squash = (text: string) => text.replace(/\s+/g, ' ').trim()
const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/**
 * A rehype plugin that wraps each thread's quote in <mark class="quote">. It
 * matches within a single text node (any run of whitespace matches any other),
 * which covers passages selected inside one paragraph without formatting in
 * between.
 */
function rehypeQuotes(anchors: Anchor[]) {
  const wanted = anchors
    .map((a) => ({ threadId: a.threadId, words: squash(a.quote) }))
    .filter((a) => a.words.length >= 3)
    .map((a) => ({ threadId: a.threadId, pattern: new RegExp(a.words.split(' ').map(escapeRegExp).join('\\s+'), 'i') }))

  return () => (tree: HastNode) => {
    if (!wanted.length) return
    const done = new Set<number>()
    const mark = (threadId: number, value: string): HastNode => ({
      type: 'element',
      tagName: 'mark',
      properties: { className: ['quote'], dataThread: String(threadId) },
      children: [{ type: 'text', value }],
    })
    const walk = (node: HastNode) => {
      if (!node.children || node.tagName === 'code' || node.tagName === 'pre') return
      const next: HastNode[] = []
      for (const child of node.children) {
        if (child.type !== 'text' || !child.value) {
          walk(child)
          next.push(child)
          continue
        }
        let parts: HastNode[] = [child]
        for (const { threadId, pattern } of wanted) {
          if (done.has(threadId)) continue
          parts = parts.flatMap((part) => {
            if (part.type !== 'text' || !part.value || done.has(threadId)) return [part]
            const match = pattern.exec(part.value)
            if (!match) return [part]
            done.add(threadId)
            const end = match.index + match[0].length
            return [
              { type: 'text', value: part.value.slice(0, match.index) },
              mark(threadId, match[0]),
              { type: 'text', value: part.value.slice(end) },
            ]
          })
        }
        next.push(...parts)
      }
      node.children = next
    }
    walk(tree)
  }
}

// ---- code blocks ------------------------------------------------------------

function CodeBlock({ language, children }: { language: string; children: string }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(children)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <div className="not-prose my-1 overflow-hidden rounded-lg border border-line bg-ground">
      <div className="flex items-center justify-between border-b border-line py-1 pr-1.5 pl-3.5">
        <span className="text-[12.5px] text-ink-3">{language || 'text'}</span>
        <Button variant="ghost" size="sm" onClick={copy} className="font-semibold">
          {copied ? <Check /> : <Copy />}
          {copied ? 'Copied' : 'Copy'}
        </Button>
      </div>
      <pre className="m-0 overflow-x-auto px-4 py-3.5 font-mono text-[12.5px] leading-[1.7] text-ink">
        <code>{children}</code>
      </pre>
    </div>
  )
}

function textOf(node: ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(textOf).join('')
  if (node && typeof node === 'object' && 'props' in node) {
    return textOf((node as { props: { children?: ReactNode } }).props.children)
  }
  return ''
}

// ---- element styles ---------------------------------------------------------

type Variant = 'page' | 'chat'

const TEXT: Record<Variant, string> = {
  page: 'font-serif text-[18px] leading-[1.7] text-read text-pretty',
  chat: 'font-sans text-[14.5px] leading-[1.7] text-read text-pretty',
}

function components(variant: Variant): Components {
  const text = TEXT[variant]
  return {
    p: ({ node: _, ...props }) => <p className={cn('m-0', text)} {...props} />,
    h1: ({ node: _, ...props }) => (
      <h2 className="m-0 mt-4 font-serif text-[26px] leading-[1.08] font-medium tracking-[-0.02em]" {...props} />
    ),
    h2: ({ node: _, ...props }) => (
      <h2
        className={cn(
          'm-0 font-serif font-medium tracking-[-0.02em]',
          variant === 'page' ? 'mt-4 text-[26px] leading-[1.08]' : 'mt-2 text-[17px] leading-snug',
        )}
        {...props}
      />
    ),
    h3: ({ node: _, ...props }) => (
      <h3
        className={cn('m-0 font-serif font-medium', variant === 'page' ? 'mt-2 text-[21px]' : 'text-[15.5px]')}
        {...props}
      />
    ),
    ul: ({ node: _, ...props }) => <ul className={cn('m-0 flex list-disc flex-col gap-1.5 pl-6', text)} {...props} />,
    ol: ({ node: _, ...props }) => <ol className={cn('m-0 flex list-decimal flex-col gap-1.5 pl-6', text)} {...props} />,
    li: ({ node: _, ...props }) => <li className="pl-1 marker:text-ink-3 [&>p]:inline" {...props} />,
    a: ({ node: _, ...props }) => (
      <a className="text-brand underline decoration-brand/40 underline-offset-2 hover:decoration-brand" target="_blank" rel="noreferrer" {...props} />
    ),
    blockquote: ({ node: _, ...props }) => <blockquote className={cn('m-0 pl-5 text-ink-2 italic', text)} {...props} />,
    hr: () => <hr className="my-2 border-line" />,
    strong: ({ node: _, ...props }) => <strong className="font-semibold text-ink" {...props} />,
    table: ({ node: _, ...props }) => (
      <figure className="not-prose m-0 overflow-hidden rounded-lg border border-line bg-surface shadow-e1">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[480px] border-separate border-spacing-0 font-sans text-[13px]" {...props} />
        </div>
      </figure>
    ),
    thead: ({ node: _, ...props }) => <thead className="bg-ground" {...props} />,
    th: ({ node: _, ...props }) => (
      <th className="border-b border-line px-4 py-2.5 text-left text-[12px] font-semibold text-ink-3" {...props} />
    ),
    td: ({ node: _, ...props }) => (
      <td className="border-b border-line px-4 py-2.5 text-left align-top text-ink-2 [tr:last-child>&]:border-b-0" {...props} />
    ),
    pre: ({ children }) => <>{children}</>,
    code: ({ node: _, className, children, ...props }) => {
      const language = /language-(\w+)/.exec(className ?? '')?.[1]
      const value = textOf(children)
      if (language || value.includes('\n')) return <CodeBlock language={language ?? ''}>{value.replace(/\n$/, '')}</CodeBlock>
      return (
        <code className="rounded-[4px] bg-sunken px-[5px] py-px font-mono text-[0.84em] text-ink" {...props}>
          {children}
        </code>
      )
    },
  }
}

const PAGE = components('page')
const CHAT = components('chat')

const REMARK = [remarkGfm, [remarkMath, { singleDollarTextMath: false }]] satisfies Options['remarkPlugins']
// Quotes are marked before math is rendered, while math is still in <code>, which they skip.
const rehype = (anchors: Anchor[]): Options['rehypePlugins'] => [
  ...(anchors.length ? [rehypeQuotes(anchors)] : []),
  [rehypeKatex, { throwOnError: false, strict: 'ignore' }],
]

export const Markdown = memo(function Markdown({
  children,
  variant = 'page',
  anchors = [],
  streaming = false,
  className,
  ...props
}: {
  children: string
  variant?: Variant
  anchors?: Anchor[]
  streaming?: boolean
} & ComponentProps<'div'>) {
  return (
    <div
      className={cn('flex flex-col', variant === 'page' ? 'gap-[22px]' : 'gap-3', streaming && 'streaming', className)}
      {...props}
    >
      <ReactMarkdown
        remarkPlugins={REMARK}
        rehypePlugins={rehype(anchors)}
        components={variant === 'page' ? PAGE : CHAT}
      >
        {children}
      </ReactMarkdown>
    </div>
  )
})
