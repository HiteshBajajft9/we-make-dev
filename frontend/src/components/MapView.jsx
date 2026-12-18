import { useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import { formatPrice, getPoiEntries, scoreTone } from '../lib/format'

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
  const validResults = useMemo(() => results.filter((r) => {
    const lat = r.listing?.lat
    const lng = r.listing?.lng
    const latValue = typeof lat === 'string' ? lat.trim() : lat
    const lngValue = typeof lng === 'string' ? lng.trim() : lng
    return latValue != null && latValue !== '' &&
      lngValue != null && lngValue !== '' &&
      Number.isFinite(Number(latValue)) &&
      Number.isFinite(Number(lngValue))
  }), [results])
  const points = useMemo(() => validResults.map((r) => [Number(r.listing.lat), Number(r.listing.lng)]), [validResults])

  return (
    <MapContainer center={center} zoom={11} className="h-full min-h-80 w-full rounded-xl" scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds points={points} center={center} />
      {validResults.map((r) => {
        const l = r.listing
        const selected = l.listing_id === selectedId
        const poiEntries = getPoiEntries(l)
        const winterScore = r.winter_score?.total ?? 50
        return (
          <CircleMarker
            key={l.listing_id}
            center={[Number(l.lat), Number(l.lng)]}
            radius={selected ? 13 : 9}
            pathOptions={{ color: selected ? '#0c4a6e' : '#fff', weight: 2, fillColor: scoreTone(winterScore).hex, fillOpacity: 0.9 }}
            eventHandlers={{ click: () => onSelect(l.listing_id) }}
          >
            <Popup>
              <div className="font-semibold">{l.title}</div>
              <div>{formatPrice(r.price_inr, stayType)} · Winter score {r.winter_score?.total ?? 'N/A'}</div>
              {poiEntries.length > 0 && (
                <div className="mt-1 flex flex-wrap gap-1">
                  {poiEntries.map((poi) => (
                    <span key={poi.type} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">
                      {poi.label}: {poi.name}{poi.distance == null ? '' : ` · ${poi.distance} km`}
                    </span>
                  ))}
                </div>
              )}
            </Popup>
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}
