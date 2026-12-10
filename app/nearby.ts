export type NearbyKind = "restaurant" | "cafe" | "mall";

export type NearbyPlace = {
  id: string;
  name: string;
  kind: NearbyKind;
  lat: number;
  lng: number;
  meters: number;
};

const cache = new Map<string, NearbyPlace[]>();

function kmBetween(aLat: number, aLng: number, bLat: number, bLng: number) {
  const R = 6371;
  const dLat = ((bLat - aLat) * Math.PI) / 180;
  const dLng = ((bLng - aLng) * Math.PI) / 180;
  const s =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((aLat * Math.PI) / 180) * Math.cos((bLat * Math.PI) / 180) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(s), Math.sqrt(1 - s));
}

function kindOf(tags: Record<string, string>): NearbyKind | null {
  if (tags.amenity === "cafe") return "cafe";
  if (tags.amenity === "restaurant" || tags.amenity === "fast_food") return "restaurant";
  if (tags.shop === "mall" || tags.shop === "department_store" || tags.shop === "supermarket" || tags.shop === "convenience") {
    return "mall";
  }
  return null;
}

function parsePlaces(body: { elements?: Array<Record<string, unknown>> }, lat: number, lng: number) {
  const seen = new Set<string>();
  const places: NearbyPlace[] = [];
  for (const el of body.elements || []) {
    const tags = (el.tags || {}) as Record<string, string>;
    const kind = kindOf(tags);
    const name = tags["name:zh"] || tags.name;
    if (!kind || !name) continue;
    const point = (el.center || el) as { lat?: number; lon?: number };
    if (point.lat == null || point.lon == null) continue;
    const key = `${kind}:${name}`;
    if (seen.has(key)) continue;
    seen.add(key);
    places.push({
      id: `${kind}:${name}:${point.lat.toFixed(5)}`,
      name,
      kind,
      lat: point.lat,
      lng: point.lon,
      meters: Math.round(kmBetween(lat, lng, point.lat, point.lon) * 1000),
    });
  }
  const picked: NearbyPlace[] = [];
  for (const kind of ["restaurant", "cafe", "mall"] as NearbyKind[]) {
    picked.push(
      ...places.filter((p) => p.kind === kind).sort((a, b) => a.meters - b.meters).slice(0, 8)
    );
  }
  return picked;
}

export async function nearbyPlaces(lat: number, lng: number): Promise<NearbyPlace[]> {
  const key = `r500:${lat.toFixed(4)},${lng.toFixed(4)}`;
  const saved = cache.get(key);
  if (saved) return saved;
  const around = `around:500,${lat},${lng}`;
  const query = `[out:json][timeout:12];(node["amenity"="restaurant"](${around});node["amenity"="cafe"](${around});node["amenity"="fast_food"](${around});node["shop"~"mall|department_store|supermarket|convenience"](${around});way["shop"~"mall|department_store|supermarket"](${around}););out center 80;`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 12000);
  try {
    const res = await fetch("https://overpass-api.de/api/interpreter", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: `data=${encodeURIComponent(query)}`,
      signal: ctrl.signal,
    });
    if (!res.ok) return [];
    const places = parsePlaces(await res.json(), lat, lng);
    cache.set(key, places);
    return places;
  } catch {
    return [];
  } finally {
    clearTimeout(timer);
  }
}

export function nearbyAnswer(lang: "zh" | "en", station: string, places: NearbyPlace[]) {
  if (!places.length) {
    return lang === "zh"
      ? `${station}附近 500 公尺內沒查到餐廳、咖啡廳或購物點。`
      : `No restaurant, cafe, or shop showed up within 500 m of ${station}.`;
  }
  const label = (kind: NearbyKind) =>
    lang === "zh"
      ? kind === "restaurant"
        ? "餐廳"
        : kind === "cafe"
          ? "咖啡廳"
          : "購物"
      : kind === "restaurant"
        ? "Restaurant"
        : kind === "cafe"
          ? "Cafe"
          : "Shopping";
  const lines = places.map(
    (p) => `${label(p.kind)} ${p.name}, ${p.meters} ${lang === "zh" ? "公尺" : "m"}`
  );
  return lang === "zh"
    ? `${station}充電時，附近可以逛：${lines.join("；")}。`
    : `While charging at ${station}: ${lines.join("; ")}.`;
}
