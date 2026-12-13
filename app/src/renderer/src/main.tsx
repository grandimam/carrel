/**
 * The renderer waits for the main process to start the Python server, then
 * renders the app against it. Starting can take a few seconds on first run
 * (uv installs the server's dependencies), so there's a quiet splash.
 */
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { Logo } from './components/logo'
import { configure } from './lib/api'
import './styles/globals.css'

const root = createRoot(document.getElementById('root')!)

function Splash({ error }: { error?: string }) {
  return (
    <div className="drag flex h-full flex-col items-center justify-center gap-4 bg-ground px-10 text-center text-ink">
      {error ? (
        <>
          <Logo className="size-[46px]" />
          <h1 className="m-0 font-serif text-[26px] font-medium tracking-[-0.02em]">Carrel couldn’t start</h1>
          <pre className="m-0 max-h-[50vh] max-w-[720px] overflow-auto rounded-lg border border-line bg-surface p-4 text-left font-mono text-[12px] leading-relaxed whitespace-pre-wrap text-ink-2">
            {error}
          </pre>
          <p className="m-0 text-[13px] text-ink-3">Fix the problem above, then reopen Carrel.</p>
        </>
      ) : (
        <>
          <div className="flex items-center gap-3">
            <Logo className="size-[46px]" />
            <span className="font-serif text-[44px] leading-none font-medium tracking-[-0.025em]">Carrel</span>
          </div>
          <p className="m-0 text-[13px] text-ink-3" role="status">
            Starting…
          </p>
        </>
      )}
    </div>
  )
}

async function boot(): Promise<void> {
  root.render(<Splash />)
  try {
    const config = await window.carrel.getConfig()
    configure(config)
    document.documentElement.dataset.platform = config.platform
    root.render(
      <StrictMode>
        <App />
      </StrictMode>,
    )
  } catch (err) {
    const message = (err as Error).message.replace(/^Error invoking remote method '[^']+': (Error: )?/, '')
    root.render(<Splash error={message} />)
  }
}

void boot()
