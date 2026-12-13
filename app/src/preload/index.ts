import { contextBridge, ipcRenderer } from 'electron'
import type { CarrelConfig } from '../shared/config'

// The renderer's only bridge to the shell: where the server is and its token.
contextBridge.exposeInMainWorld('carrel', {
  getConfig: (): Promise<CarrelConfig> => ipcRenderer.invoke('carrel:config'),
})
