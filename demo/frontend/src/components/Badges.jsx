import { typeColor, typeName, LAYERS } from '../lib/theme'

export function TypeChip({ type, size = 'sm' }) {
  const c = typeColor(type)
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium ${size === 'sm' ? 'px-2.5 py-0.5 text-xs' : 'px-3 py-1 text-sm'}`}
      style={{ background: c + '22', color: c }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: c }} />
      {typeName(type)}
    </span>
  )
}

export function LayerBadge({ layer }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-0.5 text-xs text-mute" title={LAYERS[layer].hint}>
      <span className="flex gap-0.5">
        {[1, 2, 3].map((i) => (
          <span key={i} className={`h-2.5 w-1 rounded-sm ${i <= layer ? 'bg-ivory' : 'bg-line'}`} />
        ))}
      </span>
      L{layer} · {LAYERS[layer].tr}
    </span>
  )
}
