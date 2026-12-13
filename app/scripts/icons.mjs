// Renders resources/icon.svg to resources/icon.png (1024px) with Electron's
// own Chromium, so the PNG matches the SVG exactly. Run: npm run icons
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { app, BrowserWindow } from 'electron'

const SIZE = 1024
const resources = join(dirname(fileURLToPath(import.meta.url)), '../resources')

app.commandLine.appendSwitch('force-device-scale-factor', '1')
app.dock?.hide()

app.whenReady().then(async () => {
  const svg = readFileSync(join(resources, 'icon.svg'), 'utf8')
  const page = `<!doctype html><html><body style="margin:0;background:transparent;overflow:hidden">${svg}</body></html>`
  const window = new BrowserWindow({
    show: false,
    width: SIZE,
    height: SIZE,
    useContentSize: true,
    frame: false,
    transparent: true,
    webPreferences: { offscreen: true },
  })
  window.webContents.setFrameRate(1)
  await window.loadURL(`data:text/html;base64,${Buffer.from(page).toString('base64')}`)
  // Give the first frame time to paint before capturing it.
  await new Promise((resolve) => setTimeout(resolve, 500))
  const image = await window.webContents.capturePage({ x: 0, y: 0, width: SIZE, height: SIZE })
  const { width, height } = image.getSize()
  if (width !== SIZE || height !== SIZE) throw new Error(`Rendered ${width}×${height}, expected ${SIZE}×${SIZE}`)
  writeFileSync(join(resources, 'icon.png'), image.toPNG())
  console.log(`wrote resources/icon.png (${width}×${height})`)
  app.quit()
}).catch((error) => {
  console.error(error)
  app.exit(1)
})
