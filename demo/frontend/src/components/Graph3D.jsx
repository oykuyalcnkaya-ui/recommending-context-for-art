import { useEffect, useRef } from 'react'
import ForceGraph3D from 'react-force-graph-3d'
import * as THREE from 'three'
import SpriteText from 'three-spritetext'
import { typeColor } from '../lib/theme'

const DIM = '#3a4650'

// Round artwork thumbnail as a texture (bundled image if present, else Commons URL).
const texCache = new Map()
function artTexture(n) {
  if (!texCache.has(n.id)) texCache.set(n.id, makeTexture(n))
  return texCache.get(n.id)
}

function makeTexture(a, onReady) {
  const c = document.createElement('canvas'); c.width = c.height = 256
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  const paint = (img) => {
    const g = c.getContext('2d')
    g.clearRect(0, 0, 256, 256)
    g.save(); g.beginPath(); g.arc(128, 128, 120, 0, 2 * Math.PI); g.clip()
    if (img) {
      const s = Math.max(256 / img.naturalWidth, 256 / img.naturalHeight)
      g.drawImage(img, 128 - (img.naturalWidth * s) / 2, 128 - (img.naturalHeight * s) / 2, img.naturalWidth * s, img.naturalHeight * s)
    } else { g.fillStyle = '#212a32'; g.fill() }
    g.restore()
    g.beginPath(); g.arc(128, 128, 120, 0, 2 * Math.PI); g.lineWidth = 8; g.strokeStyle = '#f3efe7'; g.stroke()
    tex.needsUpdate = true; onReady?.()
  }
  paint(null)
  const img = new Image()
  img.onload = () => paint(img)
  if (!a.local && !a.image) return tex
  img.crossOrigin = a.local ? null : 'anonymous'
  img.onerror = () => { if (a.local && a.image) { img.onerror = null; img.src = a.image } }
  img.src = a.local ? `./img/${a.id}.jpg` : a.image
  return tex
}

// 3D version of the shared graph: orbit with the mouse, scroll to zoom, click an artwork to fly to it.
export default function Graph3D({ graph, cur, size, seen, isCard, visited, onPick, onSelect, types = new Set() }) {
  const filtering = types.size > 0
  const onType = (n) => !filtering || types.has(n.type)
  const fg = useRef(null)

  useEffect(() => {
    const g = fg.current
    if (!g) return
    g.d3Force('link').distance((l) => (l.target.owners?.length > 1 ? 160 : 40 + l.layer * 25)).strength((l) => (l.target.owners?.length > 1 ? 0.05 : 0.7))
    g.d3Force('charge').strength((n) => (n.kind === 'art' ? -700 : -30))
    const c = g.controls(); if (c) { c.autoRotate = false }
    g.scene().fog = new THREE.FogExp2(0x101418, 0.0011)
  }, [])

  // Fly to the current artwork whenever it changes (first time: once the layout has settled).
  const settled = useRef(false)
  const flyTo = () => {
    const n = graph.nodes.find((x) => x.id === cur)
    if (!n || !fg.current || n.x === undefined) return
    const d = Math.hypot(n.x, n.y, n.z) || 1
    const r = 1 + 320 / d
    fg.current.cameraPosition({ x: n.x * r, y: n.y * r, z: n.z * r }, n, 1600)
  }
  useEffect(() => { const t = setTimeout(() => { if (settled.current) flyTo() }, 600); return () => clearTimeout(t) }, [cur, graph]) // eslint-disable-line

  const nodeObject = (n) => {
    if (n.kind === 'art') {
      const isCur = n.id === cur
      const mat = new THREE.SpriteMaterial({ map: artTexture(n), transparent: true, opacity: isCur || visited.has(n.id) ? 1 : 0.55, depthWrite: false })
      const sp = new THREE.Sprite(mat)
      const s = isCur ? 60 : 30
      sp.scale.set(s, s, 1)
      const grp = new THREE.Group(); grp.add(sp)
      const label = new SpriteText(n.label.length > 34 ? n.label.slice(0, 33) + '…' : n.label, isCur ? 7 : 5, isCur ? '#f3efe7' : '#9aa5ae')
      label.fontFace = 'Fraunces Variable, Georgia, serif'; label.fontWeight = isCur ? '600' : '500'
      label.position.y = -s / 2 - 10
      grp.add(label)
      return grp
    }
    if (!isCard(n)) return undefined // default sphere
    const grp = new THREE.Group()
    const r = 3 + n.prior * 5
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 20, 20), new THREE.MeshLambertMaterial({ color: typeColor(n.type), emissive: typeColor(n.type), emissiveIntensity: 0.35 }))
    grp.add(m)
    if (seen.has(n.id)) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(r + 2, 0.5, 8, 32), new THREE.MeshBasicMaterial({ color: '#f3efe7' }))
      grp.add(ring)
    }
    const t = new SpriteText(n.label, 4, '#f3efe7'); t.fontFace = 'Inter Variable, sans-serif'; t.position.y = -r - 5
    grp.add(t)
    return grp
  }

  return (
    <ForceGraph3D
      ref={fg}
      width={size.w}
      height={size.h}
      graphData={graph}
      backgroundColor="#101418"
      showNavInfo={false}
      controlType="orbit"
      nodeThreeObject={nodeObject}
      nodeColor={(n) => (n.kind === 'ctx' ? (filtering && !onType(n) ? '#20272e' : (n.owners ?? []).includes(cur) || filtering ? typeColor(n.type) : DIM) : '#fff')}
      nodeOpacity={0.9}
      nodeVal={(n) => (n.kind === 'ctx' ? 0.6 + n.prior * 3 + ((n.owners?.length ?? 0) > 1 ? 1.5 : 0) : 1)}
      nodeResolution={12}
      nodeLabel={(n) => (n.kind === 'ctx' ? `<div style="font:13px Inter Variable,sans-serif;background:#171d23;color:#f3efe7;padding:4px 8px;border-radius:8px">${n.label.replace(/[&<>"']/g, '')}</div>` : '')}
      linkColor={(l) => (filtering ? (onType(l.target) ? typeColor(l.target.type ?? '') : '#1c232a') : l.owner === cur ? typeColor(l.target.type ?? '') : '#2b353e')}
      linkOpacity={filtering ? 0.7 : 0.35}
      linkWidth={(l) => (filtering ? (onType(l.target) ? (l.owner === cur ? 2.4 : 1) : 0) : l.owner === cur ? (isCard(l.target) ? 1.2 : 0.4) : 0)}
      linkDirectionalParticles={(l) => (l.owner === cur && isCard(l.target) ? 2 : 0)}
      linkDirectionalParticleWidth={1.6}
      linkDirectionalParticleColor={(l) => typeColor(l.target.type)}
      onNodeClick={(n) => (n.kind === 'art' ? onPick(n.id) : onSelect(n))}
      onBackgroundClick={() => onSelect(null)}
      cooldownTicks={200}
      onEngineStop={() => { if (!settled.current) { settled.current = true; flyTo() } }}
    />
  )
}
