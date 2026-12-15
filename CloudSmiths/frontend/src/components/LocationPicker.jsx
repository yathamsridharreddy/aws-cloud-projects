import { useEffect, useState } from 'react';
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Loader2, LocateFixed, MapPin, Search } from 'lucide-react';
import { DEFAULT_CENTER } from '../lib/constants.js';

const pinIcon = L.divIcon({
  className: 'map-pin',
  html: '<span></span>',
  iconSize: [28, 28],
  iconAnchor: [14, 26],
});

function hasCoords(lat, lng) {
  return lat !== '' && lat !== null && lat !== undefined && lng !== '' && lng !== null && lng !== undefined;
}

// The public OpenStreetMap tile servers block many embedded/preview origins
// ("Access blocked", HTTP 403), so the default basemap is CARTO's Voyager style
// (also OSM data). Override with VITE_MAP_TILE_URL / VITE_MAP_TILE_ATTRIBUTION.
const TILE_URL = import.meta.env.VITE_MAP_TILE_URL
  || 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png';
const TILE_ATTRIBUTION = import.meta.env.VITE_MAP_TILE_ATTRIBUTION
  || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>';

const round6 = (n) => Math.round(n * 1e6) / 1e6;

function ClickToPick({ onPick }) {
  useMapEvents({
    click(event) {
      onPick(event.latlng.lat, event.latlng.lng);
    },
  });
  return null;
}

/** Glides the map to a new target whenever `token` changes. */
function FlyTo({ target, token }) {
  const map = useMap();
  useEffect(() => {
    if (target) {
      map.flyTo([target.lat, target.lng], Math.max(map.getZoom(), 14), { duration: 0.8 });
    }
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/**
 * Map-based location input. Pick by clicking, dragging the pin, searching
 * for a place (OpenStreetMap Nominatim) or using the device's GPS.
 */
export default function LocationPicker({ value, onChange, error }) {
  const { latitude, longitude } = value;
  const picked = hasCoords(latitude, longitude);
  const [query, setQuery] = useState('');
  const [busy, setBusy] = useState('');
  const [address, setAddress] = useState('');
  const [notice, setNotice] = useState('');
  const [focus, setFocus] = useState({ target: null, token: 0 });

  async function reverseGeocode(lat, lng) {
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=16&lat=${lat}&lon=${lng}`,
        { headers: { 'Accept-Language': 'en' } },
      );
      const data = await res.json();
      setAddress(data.display_name || '');
    } catch {
      setAddress('');
    }
  }

  function pick(lat, lng, { recenter = false } = {}) {
    const next = { lat: round6(lat), lng: round6(lng) };
    onChange(next.lat, next.lng);
    setNotice('');
    reverseGeocode(next.lat, next.lng);
    if (recenter) setFocus((f) => ({ target: next, token: f.token + 1 }));
  }

  async function search() {
    const q = query.trim();
    if (!q) return;
    setBusy('search');
    setNotice('');
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q)}`,
        { headers: { 'Accept-Language': 'en' } },
      );
      const [first] = await res.json();
      if (first) {
        setAddress(first.display_name || '');
        pick(parseFloat(first.lat), parseFloat(first.lon), { recenter: true });
      } else {
        setNotice('No place found. Try a different search or click the map.');
      }
    } catch {
      setNotice('Search is unavailable right now. You can still click the map.');
    } finally {
      setBusy('');
    }
  }

  function locateMe() {
    if (!navigator.geolocation) {
      setNotice('Your browser does not support location access.');
      return;
    }
    setBusy('locate');
    setNotice('');
    navigator.geolocation.getCurrentPosition(
      (position) => {
        pick(position.coords.latitude, position.coords.longitude, { recenter: true });
        setBusy('');
      },
      () => {
        setNotice('Location permission was denied or unavailable. Pick your spot on the map.');
        setBusy('');
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  }

  const center = picked ? [Number(latitude), Number(longitude)] : DEFAULT_CENTER;

  return (
    <div className={`location-picker ${error ? 'has-error' : ''}`}>
      <div className="location-toolbar">
        {/* A div, not a form: this control lives inside the signup form and nested forms are invalid. */}
        <div className="location-search" role="search">
          <Search size={16} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); search(); } }}
            placeholder="Search a place, hospital or area…"
            aria-label="Search for a place"
          />
          <button type="button" className="btn btn-outline btn-sm" onClick={() => search()} disabled={busy === 'search'}>
            {busy === 'search' ? <Loader2 size={14} className="spin" /> : 'Search'}
          </button>
        </div>
        <button type="button" className="btn btn-soft btn-sm" onClick={locateMe} disabled={busy === 'locate'}>
          {busy === 'locate' ? <Loader2 size={14} className="spin" /> : <LocateFixed size={16} />}
          Use my location
        </button>
      </div>

      <div className="map-frame">
        <MapContainer
          center={center}
          zoom={picked ? 14 : 5}
          scrollWheelZoom={false}
          className="map"
        >
          <TileLayer attribution={TILE_ATTRIBUTION} url={TILE_URL} maxZoom={19} />
          <ClickToPick onPick={(lat, lng) => pick(lat, lng)} />
          <FlyTo target={focus.target} token={focus.token} />
          {picked && (
            <Marker
              position={[Number(latitude), Number(longitude)]}
              icon={pinIcon}
              draggable
              eventHandlers={{
                dragend(event) {
                  const p = event.target.getLatLng();
                  pick(p.lat, p.lng);
                },
              }}
            />
          )}
        </MapContainer>
        {!picked && (
          <div className="map-hint"><MapPin size={16} aria-hidden="true" /> Click the map to drop a pin</div>
        )}
      </div>

      <div className="location-footer">
        {picked ? (
          <>
            <p className="location-address">
              <MapPin size={16} aria-hidden="true" />
              <span>{address || 'Pin set — address name unavailable right now'}</span>
            </p>
            <p className="location-coords">{Number(latitude).toFixed(5)}, {Number(longitude).toFixed(5)}</p>
          </>
        ) : (
          <p className="location-address muted">No location selected yet.</p>
        )}
        {notice && <p className="field-hint">{notice}</p>}
        {error && <p className="field-error" role="alert">{error}</p>}
      </div>
    </div>
  );
}
