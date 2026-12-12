import { createContext, useContext } from 'react'

export const VybrixContext = createContext(null)

export function useVybrix() {
  const context = useContext(VybrixContext)
  if (!context) {
    throw new Error('useVybrix must be used inside a VybrixProvider.')
  }
  return context
}
