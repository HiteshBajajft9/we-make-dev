import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import { formatPrice, getPoiEntries, scoreTone } from '../lib/format'

const SATELLITE_ATTRIBUTION = 'Imagery tiles &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community; roads, place names, and boundaries &copy; Esri, HERE, Garmin, OpenStreetMap contributors, and the GIS user community'

const MAP_LAYERS = {
  default: {
    label: 'Default',
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  },
  satellite: {
    label: 'Satellite (Hybrid)',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: SATELLITE_ATTRIBUTION,
    transportationUrl: 'https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}',
    boundariesUrl: 'https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
  },
  terrain: {
    label: 'Terrain',
    url: 'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
    attribution: 'Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, SRTM | Map style &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)',
  },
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
  const [layerKey, setLayerKey] = useState('default')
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
  const layer = MAP_LAYERS[layerKey]

  return (
    <MapContainer center={center} zoom={11} className="h-full min-h-80 w-full rounded-xl" scrollWheelZoom>
      <TileLayer attribution={layer.attribution} url={layer.url} />
      {layerKey === 'satellite' && (
        <>
          <TileLayer
            attribution={layer.attribution}
            opacity={0.95}
            url={layer.transportationUrl}
          />
          <TileLayer
            attribution={layer.attribution}
            opacity={0.95}
            url={layer.boundariesUrl}
          />
        </>
      )}
      <div
        className="map-layer-control absolute top-3 right-3 z-[1000] max-w-[calc(100%-5rem)] rounded-xl border border-white/80 bg-white/95 p-1 shadow-[0_8px_24px_rgba(15,35,55,0.2)] backdrop-blur"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-1 px-2 pt-1 text-[10px] font-bold tracking-[0.12em] text-slate-500 uppercase">Map layers</div>
        <div className="flex gap-1" role="group" aria-label="Map layers">
          {Object.entries(MAP_LAYERS).map(([key, option]) => (
            <button
              key={key}
              type="button"
              aria-pressed={layerKey === key}
              onClick={() => setLayerKey(key)}
              className={`rounded-lg px-2 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cyan-700 sm:px-2.5 ${
                layerKey === key
                  ? 'bg-sky-900 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-sky-50 hover:text-sky-900'
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>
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
              <div className="font-semibold text-slate-900">{l.title}</div>
              <div className="mt-0.5 text-xs font-medium text-slate-600">{formatPrice(r.price_inr, stayType)} · Winter score {r.winter_score?.total ?? 'N/A'}</div>
              {poiEntries.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {poiEntries.map((poi) => (
                    <span key={poi.type} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600">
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
