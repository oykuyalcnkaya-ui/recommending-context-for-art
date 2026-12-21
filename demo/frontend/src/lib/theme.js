// One colour per context type, grouped by the depth layer each type usually sits in.
export const TYPES = {
  Artist:            { tr: 'Artist',           color: '#e8b04b' },
  Genre:             { tr: 'Genre',            color: '#8cc084' },
  MainSubject:       { tr: 'Subject',          color: '#e9866a' },
  ArtMovement:       { tr: 'Movement',         color: '#6fa3e0' },
  HistoricalContext: { tr: 'Historical context', color: '#b996e6' },
  MaterialTechnique: { tr: 'Material / technique', color: '#4fbdb0' },
  CulturalInfluence: { tr: 'Influence',        color: '#e57aa8' },
}

export const LAYERS = {
  1: { tr: 'Basics',   hint: 'Who made it, what it shows' },
  2: { tr: 'Context',  hint: 'Movement and period' },
  3: { tr: 'Deep',     hint: 'Technique, materials, influences' },
}

export const typeColor = (t) => TYPES[t]?.color ?? '#9aa5ae'
export const typeName = (t) => TYPES[t]?.tr ?? t
