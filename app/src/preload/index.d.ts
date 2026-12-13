import type { CarrelConfig } from '../shared/config'

declare global {
  interface Window {
    carrel: {
      getConfig: () => Promise<CarrelConfig>
    }
  }
}
