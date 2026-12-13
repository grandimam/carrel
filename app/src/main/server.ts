/**
 * Starts the Python server and waits until it answers.
 *
 * The shell is deliberately thin: it picks a free local port and a random
 * token, spawns `carrel serve` with them, and hands both to the renderer.
 * Everything else (storage, Claude, generation jobs) lives in Python.
 *
 * - Development: runs `uv run --project ../server carrel serve` (set CARREL_UV
 *   if `uv` isn't on PATH).
 * - Packaged: runs a frozen `carrel-server` binary from the app's resources.
 * - CARREL_API_URL: use a server you started yourself (e.g. with --reload);
 *   pass its token in CARREL_TOKEN if it has one.
 */
import { type ChildProcess, spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { createServer } from 'node:net'
import { join, resolve } from 'node:path'
import { app } from 'electron'

export interface ServerInfo {
  apiBase: string
  token: string
}

const STARTUP_TIMEOUT_MS = 90_000 // first run may need `uv` to install dependencies
const LOG_LINES = 40

let child: ChildProcess | null = null
const recentLog: string[] = []

function remember(chunk: Buffer, stream: NodeJS.WriteStream): void {
  for (const line of chunk.toString().split('\n')) {
    if (!line.trim()) continue
    stream.write(`[server] ${line}\n`)
    recentLog.push(line)
    if (recentLog.length > LOG_LINES) recentLog.shift()
  }
}

function freePort(): Promise<number> {
  return new Promise((ok, fail) => {
    const server = createServer()
    server.unref()
    server.on('error', fail)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      server.close(() => (typeof address === 'object' && address ? ok(address.port) : fail(new Error('no port'))))
    })
  })
}

function command(port: number, dataDir: string): { file: string; args: string[]; cwd: string } {
  const serve = ['--data-dir', dataDir, 'serve', '--host', '127.0.0.1', '--port', String(port)]
  if (app.isPackaged) {
    const binary = process.platform === 'win32' ? 'carrel-server.exe' : 'carrel-server'
    return { file: join(process.resourcesPath, 'server', binary), args: serve, cwd: process.resourcesPath }
  }
  const project = resolve(app.getAppPath(), '..', 'server')
  return {
    file: process.env.CARREL_UV ?? 'uv',
    args: ['run', '--project', project, 'carrel', ...serve],
    cwd: project,
  }
}

async function waitUntilHealthy(info: ServerInfo, exited: Promise<string>): Promise<void> {
  const deadline = Date.now() + STARTUP_TIMEOUT_MS
  let failure: string | null = null
  void exited.then((reason) => (failure = reason))
  while (Date.now() < deadline) {
    if (failure) throw new Error(failure)
    try {
      const response = await fetch(`${info.apiBase}/api/health`, {
        headers: { Authorization: `Bearer ${info.token}` },
      })
      if (response.ok) return
    } catch {
      // not listening yet
    }
    await new Promise((r) => setTimeout(r, 250))
  }
  throw new Error(`The server didn't start within ${STARTUP_TIMEOUT_MS / 1000}s.`)
}

export async function startServer(): Promise<ServerInfo> {
  const external = process.env.CARREL_API_URL
  if (external) {
    const info = { apiBase: external.replace(/\/$/, ''), token: process.env.CARREL_TOKEN ?? '' }
    await waitUntilHealthy(info, new Promise(() => {}))
    return info
  }

  const port = await freePort()
  const info: ServerInfo = { apiBase: `http://127.0.0.1:${port}`, token: randomBytes(24).toString('hex') }
  const { file, args, cwd } = command(port, app.getPath('userData'))

  child = spawn(file, args, {
    cwd,
    env: { ...process.env, CARREL_TOKEN: info.token, PYTHONUNBUFFERED: '1' },
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  child.stdout?.on('data', (chunk: Buffer) => remember(chunk, process.stdout))
  child.stderr?.on('data', (chunk: Buffer) => remember(chunk, process.stderr))

  const exited = new Promise<string>((done) => {
    child?.on('error', (error: NodeJS.ErrnoException) => {
      done(
        error.code === 'ENOENT'
          ? `Couldn't run "${file}". Install uv (https://docs.astral.sh/uv/) or set CARREL_UV to its path.`
          : `Couldn't start the server: ${error.message}`,
      )
    })
    child?.on('exit', (code, signal) => {
      child = null
      const tail = recentLog.slice(-12).join('\n')
      done(`The server stopped (${signal ?? `exit code ${code}`}).${tail ? `\n\n${tail}` : ''}`)
    })
  })

  await waitUntilHealthy(info, exited)
  return info
}

export function stopServer(): void {
  child?.kill('SIGTERM')
  child = null
}
