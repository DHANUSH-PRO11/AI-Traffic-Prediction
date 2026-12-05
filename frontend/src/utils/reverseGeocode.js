const geocodeCache = new Map();

export async function reverseGeocode(lat, lon) {
  if (lat == null || lon == null || isNaN(lat) || isNaN(lon)) {
    return { fullAddress: '', city: '', state: '', displayName: '' };
  }

  const cacheKey = `${lat.toFixed(3)},${lon.toFixed(3)}`;
  if (geocodeCache.has(cacheKey)) {
    return geocodeCache.get(cacheKey);
  }

  const endpoint = import.meta.env.VITE_REVERSE_GEOCODE_URL || 'https://nominatim.openstreetmap.org/reverse';
  const url = `${endpoint}?format=jsonv2&lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&zoom=14&addressdetails=1`;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 4000);

    const res = await fetch(url, {
      signal: controller.signal,
      headers: {
        'Accept': 'application/json',
        'X-Requested-With': 'XMLHttpRequest'
      }
    });
    clearTimeout(timeoutId);

    if (!res.ok) {
      throw new Error(`Reverse geocode HTTP ${res.status}`);
    }

    const data = await res.json();
    const addr = data.address || {};

    const popularName = addr.suburb || addr.neighbourhood || addr.village || addr.hamlet || addr.residential || addr.quarter || addr.road || '';

    const subDistrict = addr.town || addr.county || addr.municipality || '';

    const districtRaw = addr.state_district || addr.district || '';
    const cleanDistrict = districtRaw.replace(/\b(District|City|South|North|East|West|Central|Corporation)\b/gi, '').trim();

    let city = addr.city || '';
    if (!city && cleanDistrict) {
      city = cleanDistrict;
    }
    if (!city && subDistrict) {
      const cleanSub = subDistrict.replace(/\b(District|City|South|North|East|West|Central|Corporation)\b/gi, '').trim();
      city = cleanSub || subDistrict;
    }
    if (!city) {
      city = popularName || 'Local Area';
    }

    const state = addr.state || '';

    const labelParts = [];
    if (popularName) labelParts.push(popularName);
    if (subDistrict && subDistrict.toLowerCase() !== popularName.toLowerCase() && subDistrict.toLowerCase() !== city.toLowerCase()) {
      labelParts.push(subDistrict);
    }
    if (city && city.toLowerCase() !== popularName.toLowerCase()) {
      labelParts.push(city);
    }

    if (city && !labelParts.some(p => p.toLowerCase().includes(city.toLowerCase()))) {
      labelParts.push(city);
    }

    const displayName = labelParts.length > 0
      ? labelParts.join(', ')
      : (data.display_name?.split(',').slice(0, 3).map(s => s.trim()).join(', ') || `${lat.toFixed(4)}, ${lon.toFixed(4)}`);

    const result = {
      fullAddress: data.display_name || displayName,
      city: city,
      popularName: popularName,
      subDistrict: subDistrict,
      district: cleanDistrict || districtRaw,
      state: state,
      displayName: displayName
    };

    geocodeCache.set(cacheKey, result);
    return result;
  } catch (err) {
    const fallback = {
      fullAddress: `Coordinates: ${lat.toFixed(4)}, ${lon.toFixed(4)}`,
      city: '',
      state: '',
      displayName: `${lat.toFixed(4)}, ${lon.toFixed(4)}`
    };
    return fallback;
  }
}
