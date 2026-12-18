import { useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import { formatINR, scoreTone } from '../lib/format'

function formatListingPrice(result, stayType) {
  if (result.price_inr == null) return 'Price unavailable'
  if (stayType === 'buy') {
    const crores = result.price_inr / 10000000
    return crores >= 1 ? `₹${crores.toFixed(crores % 1 ? 2 : 0)} crore` : `₹${(result.price_inr / 100000).toFixed(2)} lakh`
  }
  return `${formatINR(result.price_inr)}/mo`
}

function FitBounds({ points, center }) {
  const map = useMap()
  useEffect(() => {
    if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 14 })
    else if (points.length === 1) map.setView(points[0], 13)
    else map.setView(center, 11)
  }, [map, points, center])
  return null
}

// CircleMarkers avoid Leaflet's default marker-image issue under Vite and show the score colour.
export default function MapView({ results, center, selectedId, onSelect, stayType }) {
  const points = useMemo(() => results.map((r) => [r.listing.lat, r.listing.lng]), [results])

  return (
    <MapContainer center={center} zoom={11} className="h-full min-h-80 w-full rounded-xl" scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds points={points} center={center} />
      {results.map((r) => {
        const l = r.listing
        const selected = l.listing_id === selectedId
        return (
          <CircleMarker
            key={l.listing_id}
            center={[l.lat, l.lng]}
            radius={selected ? 13 : 9}
            pathOptions={{ color: selected ? '#0c4a6e' : '#fff', weight: 2, fillColor: scoreTone(r.winter_score.total).hex, fillOpacity: 0.9 }}
            eventHandlers={{ click: () => onSelect(l.listing_id) }}
          >
            <Popup>
              <div className="font-semibold">{l.title}</div>
              <div>{formatListingPrice(r, stayType)} · Winter score {r.winter_score.total}</div>
            </Popup>
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}
