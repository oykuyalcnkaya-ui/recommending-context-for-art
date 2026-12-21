// One colour per context type, grouped by the depth layer each type usually sits in.
export const TYPES = {
  Artist:            { tr: 'Sanatçı',          color: '#e8b04b' },
  Genre:             { tr: 'Tür',              color: '#8cc084' },
  MainSubject:       { tr: 'Konu',             color: '#e9866a' },
  ArtMovement:       { tr: 'Akım',             color: '#6fa3e0' },
  HistoricalContext: { tr: 'Tarihsel bağlam',  color: '#b996e6' },
  MaterialTechnique: { tr: 'Malzeme / teknik', color: '#4fbdb0' },
  CulturalInfluence: { tr: 'Etki',             color: '#e57aa8' },
}

export const LAYERS = {
  1: { tr: 'Temel',    hint: 'Kim yaptı, neyi gösteriyor' },
  2: { tr: 'Bağlam',   hint: 'Akım ve dönem' },
  3: { tr: 'Derin',    hint: 'Teknik, malzeme, etkiler' },
}

export const typeColor = (t) => TYPES[t]?.color ?? '#9aa5ae'
export const typeName = (t) => TYPES[t]?.tr ?? t
