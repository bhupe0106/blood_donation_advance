"use client";

import { useEffect, useRef } from "react";

import "leaflet/dist/leaflet.css";

export interface MapPoint {
  id: string;
  name: string;
  city?: string;
  latitude: number | string;
  longitude: number | string;
}

export function FacilityMap({
  points,
  height = 360,
  emptyLabel = "No facilities with coordinates to map.",
}: {
  points: MapPoint[];
  height?: number;
  emptyLabel?: string;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);

  const valid = points.filter((point) => {
    const lat = Number(point.latitude);
    const lng = Number(point.longitude);
    return Math.abs(lat) <= 90 && Math.abs(lng) <= 180 && (lat !== 0 || lng !== 0);
  });

  useEffect(() => {
    let cancelled = false;

    async function render() {
      const L = (await import("leaflet")).default;
      if (cancelled || !containerRef.current) return;

      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }

      const center: [number, number] = valid.length
        ? [Number(valid[0].latitude), Number(valid[0].longitude)]
        : [13.0827, 80.2707];

      const map = L.map(containerRef.current, { scrollWheelZoom: false, zoomControl: true }).setView(center, valid.length > 1 ? 9 : 12);
      mapRef.current = map;

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 18,
      }).addTo(map);

      const icon = L.divIcon({
        className: "",
        html: `<div style="display:flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:50%;background:#DC2626;color:#fff;border:2px solid #fff;box-shadow:0 4px 12px rgba(15,23,42,.35);font-size:11px;font-weight:700">+</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      });

      const bounds: Array<[number, number]> = [];
      valid.forEach((point) => {
        const latlng: [number, number] = [Number(point.latitude), Number(point.longitude)];
        bounds.push(latlng);
        L.marker(latlng, { icon })
          .addTo(map)
          .bindPopup(`<strong>${escapeHtml(point.name)}</strong><br/>${escapeHtml(point.city ?? "")}`);
      });

      if (bounds.length > 1) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 11 });
    }

    void render();

    return () => {
      cancelled = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(valid.map((point) => [point.id, point.latitude, point.longitude]))]);

  if (!valid.length) {
    return (
      <div
        className="flex items-center justify-center rounded-2xl border border-dashed bg-muted/20 text-sm text-muted-foreground"
        style={{ height }}
      >
        {emptyLabel}
      </div>
    );
  }

  return <div ref={containerRef} className="z-0 w-full overflow-hidden rounded-2xl border" style={{ height }} aria-label="Facility map" />;
}

function escapeHtml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
