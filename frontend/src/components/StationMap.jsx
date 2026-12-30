import React, { useEffect, useRef } from 'react';
import L from 'leaflet';

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export default function StationMap({ points, mode = 'stations', ariaLabel = 'Map' }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || !points || points.length === 0) return undefined;
    if (mapRef.current) {
      mapRef.current.remove();
    }
    const zoom = mode === 'complaints' ? 11 : 5;
    const map = L.map(containerRef.current).setView([points[0].latitude, points[0].longitude], zoom);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    points.forEach((p) => {
      if (mode === 'complaints') {
        L.circleMarker([p.latitude, p.longitude], { radius: 8, color: '#16845b' })
          .addTo(map)
          .bindPopup(`#${escapeHtml(p.complaint_id)} · ${escapeHtml(p.status)}<br>${escapeHtml(p.location)}`);
      } else {
        L.circleMarker([p.latitude, p.longitude], { radius: 8, color: '#16845b' })
          .addTo(map)
          .bindPopup(
            `${escapeHtml(p.location)}<br>PM2.5 ${Number(p.pm25).toFixed(1)} μg/m³<br>${escapeHtml(p.source)}<br>${escapeHtml(p.recorded_at)}`
          );
      }
    });

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [points, mode]);

  if (!points || points.length === 0) return null;
  return <div ref={containerRef} className="map-frame" aria-label={ariaLabel} />;
}
