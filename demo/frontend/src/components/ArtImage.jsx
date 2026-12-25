import { useState } from 'react'

// Bundled copy (public/img/<qid>.jpg) for the survey artworks, otherwise the Wikimedia Commons URL.
// Artworks without an image get a title tile.
export default function ArtImage({ art, className = '', alt, compact = false, ...rest }) {
  const [src, setSrc] = useState(art.local ? `./img/${art.qid}.jpg` : art.image)
  const [failed, setFailed] = useState(!art.local && !art.image)
  if (failed)
    return (
      <div className={`grid place-items-center bg-wall-3 text-mute text-sm ${className}`} {...rest}>
        {!compact && (
          <div className="px-6 text-center">
            <p className="font-display text-2xl text-ivory/70">{art.title}</p>
            {!art.local && !art.image && (
              <p className="mx-auto mt-2 max-w-xs text-xs leading-snug text-mute">
                No free image: this work is still under copyright, so it can't be shown here.{art.wiki ? ' Use "Read on Wikipedia" to see it.' : ''}
              </p>
            )}
          </div>
        )}
      </div>
    )
  return (
    <img
      src={src}
      alt={alt ?? `${art.title}, ${art.artist}`}
      className={className}
      onError={() => {
        const chain = [art.local && `./img/${art.qid}.jpg`, art.image, art.image_fallback].filter(Boolean)
        const i = chain.indexOf(src)
        if (i >= 0 && i < chain.length - 1) setSrc(chain[i + 1]); else setFailed(true)
      }}
      loading="lazy"
      draggable={false}
      {...rest}
    />
  )
}
