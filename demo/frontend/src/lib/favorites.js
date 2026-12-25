// Favourite artworks, kept in this browser (localStorage). Browsing only: they do not change the card ranking.
import { useCallback, useState } from 'react'

const KEY = 'artcontext-favorites'
const load = () => { try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') } catch { return [] } }

export function useFavorites() {
  const [favs, setFavs] = useState(load)
  const toggle = useCallback((qid) => setFavs((old) => {
    const next = old.includes(qid) ? old.filter((q) => q !== qid) : [...old, qid]
    localStorage.setItem(KEY, JSON.stringify(next))
    return next
  }), [])
  return [favs, toggle]
}
