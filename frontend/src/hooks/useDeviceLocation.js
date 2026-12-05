import { useState, useEffect, useRef, useCallback } from 'react';

const GEOLOCATION_OPTIONS = {
  enableHighAccuracy: true,
  timeout: 15000,
  maximumAge: 10000
};

const FALLBACK_GEOLOCATION_OPTIONS = {
  enableHighAccuracy: false,
  timeout: 12000,
  maximumAge: 30000
};

export function useDeviceLocation(autoStartTracking = false) {
  const [locationState, setLocationState] = useState({
    latitude: null,
    longitude: null,
    accuracy: null,
    heading: null,
    speed: null,
    timestamp: null
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [errorCode, setErrorCode] = useState(null);
  const [permissionState, setPermissionState] = useState('prompt');
  const [isTracking, setIsTracking] = useState(false);

  const watchIdRef = useRef(null);
  const hasExistingPosition = useRef(false);

  const formatGeolocationError = useCallback((geoError) => {
    if (!geoError) return 'An unknown location error occurred.';
    const code = geoError.code;

    switch (code) {
      case 1:
        return 'Location permission was denied. Please enable location access in your browser/device settings.';
      case 2:
        return 'Unable to determine your current location. Please check GPS/location services.';
      case 3:
        return 'Location request timed out. Please try again.';
      default:
        return geoError.message || 'Unable to retrieve your current location.';
    }
  }, []);

  const handlePositionSuccess = useCallback((position) => {
    if (!position || !position.coords) return;

    const { latitude, longitude, accuracy, heading, speed } = position.coords;
    const timestamp = position.timestamp || Date.now();

    console.log(
      `[LOCATION]\n` +
      `Latitude: ${latitude}\n` +
      `Longitude: ${longitude}\n` +
      `Accuracy: ${Math.round(accuracy)}m\n` +
      `Timestamp: ${new Date(timestamp).toISOString()}`
    );

    hasExistingPosition.current = true;
    setLocationState({
      latitude,
      longitude,
      accuracy,
      heading,
      speed,
      timestamp
    });

    setError(null);
    setErrorCode(null);
    setPermissionState('granted');
  }, []);

  const handlePositionError = useCallback((geoError) => {
    if (geoError?.code === 3 && hasExistingPosition.current) {
      console.warn('[LOCATION] Continuous GPS tick timed out; retaining current location fix.');
      return;
    }

    const errorMsg = formatGeolocationError(geoError);
    console.warn(`[LOCATION ERROR] Code ${geoError?.code}: ${errorMsg}`);
    setError(errorMsg);
    setErrorCode(geoError?.code || null);
    if (geoError?.code === 1) {
      setPermissionState('denied');
    }
  }, [formatGeolocationError]);

  const stopTracking = useCallback(() => {
    if (watchIdRef.current !== null && typeof navigator !== 'undefined' && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
      setIsTracking(false);
      console.log('[LOCATION] Stopped continuous GPS tracking.');
    }
  }, []);

  const startTracking = useCallback(() => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      const unsupportedMsg = 'Your browser does not support location services.';
      setError(unsupportedMsg);
      setErrorCode(-1);
      setPermissionState('unsupported');
      return;
    }

    if (watchIdRef.current !== null) {
      navigator.geolocation.clearWatch(watchIdRef.current);
    }

    try {
      const id = navigator.geolocation.watchPosition(
        handlePositionSuccess,
        handlePositionError,
        GEOLOCATION_OPTIONS
      );
      watchIdRef.current = id;
      setIsTracking(true);
      console.log(`[LOCATION] Started continuous GPS tracking with watch ID: ${id}`);
    } catch (err) {
      console.error('[LOCATION] Failed to start watchPosition:', err);
      setError('Failed to initiate live location tracking.');
    }
  }, [handlePositionSuccess, handlePositionError]);

  const getCurrentLocation = useCallback(() => {
    return new Promise((resolve, reject) => {
      if (typeof navigator === 'undefined' || !navigator.geolocation) {
        const unsupportedMsg = 'Your browser does not support location services.';
        setError(unsupportedMsg);
        setErrorCode(-1);
        setPermissionState('unsupported');
        reject(new Error(unsupportedMsg));
        return;
      }

      setLoading(true);
      setError(null);

      navigator.geolocation.getCurrentPosition(
        (position) => {
          setLoading(false);
          handlePositionSuccess(position);
          startTracking();
          resolve(position.coords);
        },
        (geoError) => {
          if (geoError.code === 2 || geoError.code === 3) {
            console.log('[LOCATION] High-accuracy GPS timed out or unavailable, attempting standard network positioning...');
            navigator.geolocation.getCurrentPosition(
              (fbPosition) => {
                setLoading(false);
                handlePositionSuccess(fbPosition);
                startTracking();
                resolve(fbPosition.coords);
              },
              (finalError) => {
                setLoading(false);
                handlePositionError(finalError);
                reject(finalError);
              },
              FALLBACK_GEOLOCATION_OPTIONS
            );
          } else {
            setLoading(false);
            handlePositionError(geoError);
            reject(geoError);
          }
        },
        GEOLOCATION_OPTIONS
      );
    });
  }, [handlePositionSuccess, handlePositionError, startTracking]);

  useEffect(() => {
    if (typeof navigator !== 'undefined' && navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: 'geolocation' })
        .then((permissionStatus) => {
          setPermissionState(permissionStatus.state);
          permissionStatus.onchange = () => {
            setPermissionState(permissionStatus.state);
          };
        })
        .catch(() => {
        });
    }
  }, []);

  useEffect(() => {
    if (autoStartTracking) {
      startTracking();
    }
  }, [autoStartTracking, startTracking]);

  useEffect(() => {
    return () => {
      if (watchIdRef.current !== null && typeof navigator !== 'undefined' && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchIdRef.current);
        watchIdRef.current = null;
      }
    };
  }, []);

  return {
    latitude: locationState.latitude,
    longitude: locationState.longitude,
    accuracy: locationState.accuracy,
    heading: locationState.heading,
    speed: locationState.speed,
    timestamp: locationState.timestamp,
    loading,
    error,
    errorCode,
    permissionState,
    isTracking,
    getCurrentLocation,
    startTracking,
    stopTracking
  };
}
