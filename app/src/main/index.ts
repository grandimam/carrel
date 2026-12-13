import { join } from 'node:path'
import { app, BrowserWindow, ipcMain, shell } from 'electron'
import icon from '../../resources/icon.png?asset'
import type { CarrelConfig } from '../shared/config'
import { type ServerInfo, startServer, stopServer } from './server'

let server: Promise<ServerInfo>

function createWindow(): void {
  const isMac = process.platform === 'darwin'
  const window = new BrowserWindow({
    width: 1360,
    height: 900,
    minWidth: 880,
    minHeight: 600,
    show: false,
    title: 'Carrel',
    icon, // the window and taskbar icon on Windows and Linux
    backgroundColor: '#f4f4f1',
    // On macOS the app's header doubles as the title bar.
    titleBarStyle: isMac ? 'hiddenInset' : 'default',
    trafficLightPosition: isMac ? { x: 16, y: 17 } : undefined,
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  window.once('ready-to-show', () => window.show())

  // Links in pages and threads open in the default browser, never in the app.
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//.test(url)) void shell.openExternal(url)
    return { action: 'deny' }
  })
  window.webContents.on('will-navigate', (event, url) => {
    if (url !== window.webContents.getURL()) {
      event.preventDefault()
      if (/^https?:\/\//.test(url)) void shell.openExternal(url)
    }
  })

  if (!app.isPackaged && process.env.ELECTRON_RENDERER_URL) {
    void window.loadURL(process.env.ELECTRON_RENDERER_URL)
  } else {
    void window.loadFile(join(__dirname, '../renderer/index.html'))
  }
}

app.whenReady().then(() => {
  // A packaged app takes its dock icon from the bundle; in development macOS would show Electron's.
  if (!app.isPackaged) app.dock?.setIcon(icon)

  server = startServer()
  server.catch((error: Error) => console.error('[carrel] server failed to start:', error.message))

  ipcMain.handle('carrel:config', async (): Promise<CarrelConfig> => {
    const info = await server
    return { ...info, platform: process.platform }
  })

  createWindow()
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})

app.on('will-quit', stopServer)
