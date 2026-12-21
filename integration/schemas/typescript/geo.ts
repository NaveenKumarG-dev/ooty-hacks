/**
 * Reference TypeScript geospatial & grid conversion utilities for FIRELINE.
 *
 * Conventions:
 * - Row-major 64x64 grid: row 0 = northmost/top, col 0 = westmost/left.
 * - Flat buffer index: index = row * GRID_WIDTH + col.
 * - Affine transform [a, b, c, d, e, f] follows Rasterio north-up convention
 *   (a = 100, b = 0, d = 0, e = -100 for 100 m EPSG:5070 tiles).
 * - GeoJSON coordinates are ALWAYS WGS84 [longitude, latitude] (EPSG:4326).
 * - Wind direction is meteorological FROM clockwise from True North (deg).
 */

import {
  GRID_CELL_COUNT,
  GRID_HEIGHT,
  GRID_WIDTH,
  type GridBool2D,
  type GridFloat2D,
  type GridInt2D,
  type SpatialMetadataModel,
} from "./models";

/** Pack a row-major 2D nullable numeric grid into a Float32Array (null -> NaN). */
export function gridToFloat32Buffer(
  grid: GridFloat2D | GridInt2D,
  height = GRID_HEIGHT,
  width = GRID_WIDTH
): Float32Array {
  if (grid.length !== height) {
    throw new Error(`Expected ${height} rows, got ${grid.length}`);
  }
  const out = new Float32Array(height * width);
  for (let r = 0; r < height; r++) {
    const row = grid[r];
    if (row.length !== width) {
      throw new Error(`Expected ${width} cols at row ${r}, got ${row.length}`);
    }
    const base = r * width;
    for (let c = 0; c < width; c++) {
      const v = row[c];
      out[base + c] = v === null || !Number.isFinite(v) ? Number.NaN : v;
    }
  }
  return out;
}

/** Unpack a row-major flat buffer back into a nullable 2D grid (NaN -> null). */
export function float32BufferToGrid(
  buf: Float32Array | number[],
  height = GRID_HEIGHT,
  width = GRID_WIDTH
): GridFloat2D {
  if (buf.length !== height * width) {
    throw new Error(`Expected buffer length ${height * width}, got ${buf.length}`);
  }
  const grid: GridFloat2D = [];
  for (let r = 0; r < height; r++) {
    const row: (number | null)[] = new Array(width);
    const base = r * width;
    for (let c = 0; c < width; c++) {
      const v = buf[base + c];
      row[c] = Number.isFinite(v) ? v : null;
    }
    grid.push(row);
  }
  return grid;
}

/** Pack a boolean 2D mask into a row-major Uint8Array (0/1). */
export function boolGridToUint8Buffer(mask: GridBool2D): Uint8Array {
  const out = new Uint8Array(GRID_CELL_COUNT);
  for (let r = 0; r < GRID_HEIGHT; r++) {
    const base = r * GRID_WIDTH;
    for (let c = 0; c < GRID_WIDTH; c++) {
      out[base + c] = mask[r][c] ? 1 : 0;
    }
  }
  return out;
}

/** Return projected CRS (x, y) coordinates of cell center (row, col). */
export function cellCenterCrs(
  row: number,
  col: number,
  transform: [number, number, number, number, number, number]
): [number, number] {
  const [a, b, c, d, e, f] = transform;
  const x = c + (col + 0.5) * a + (row + 0.5) * b;
  const y = f + (col + 0.5) * d + (row + 0.5) * e;
  return [x, y];
}

/** Inverse affine transform: projected CRS (x, y) -> fractional (row, col). */
export function crsToCellIndex(
  x: number,
  y: number,
  transform: [number, number, number, number, number, number]
): [number, number] {
  const [a, b, c, d, e, f] = transform;
  const det = a * e - b * d;
  if (Math.abs(det) < 1e-12) {
    throw new Error("Singular affine transform");
  }
  const dx = x - c;
  const dy = y - f;
  const col = (e * dx - b * dy) / det - 0.5;
  const row = (-d * dx + a * dy) / det - 0.5;
  return [row, col];
}

/**
 * Linear approximation converting a grid cell (row, col) to WGS84 [lon, lat]
 * using the scenario's precomputed `bounds_wgs84`.
 *
 * NOTE: Suitable for UI previews/markers over a small 6.4 km x 6.4 km tile.
 * For exact geodetic overlays, use backend-provided GeoJSON or proj4js with EPSG:5070.
 */
export function cellToApproxWgs84(
  row: number,
  col: number,
  spatial: SpatialMetadataModel
): [number, number] {
  if (!spatial.bounds_wgs84) {
    throw new Error("spatial.bounds_wgs84 is null; use proj4js or backend GeoJSON.");
  }
  const [minLon, minLat, maxLon, maxLat] = spatial.bounds_wgs84;
  const u = (col + 0.5) / spatial.width;
  const v = (row + 0.5) / spatial.height; // row 0 is north (maxLat)
  const lon = minLon + u * (maxLon - minLon);
  const lat = maxLat - v * (maxLat - minLat);
  return [lon, lat];
}

/**
 * Convert meteorological FROM wind direction (deg CW from True North)
 * to eastward/northward vector components (u_east, v_north) in m/s.
 */
export function windMetFromToUv(
  speedMs: number,
  dirFromDeg: number
): { uEast: number; vNorth: number } {
  const phi = (dirFromDeg * Math.PI) / 180;
  return {
    uEast: -speedMs * Math.sin(phi),
    vNorth: -speedMs * Math.cos(phi),
  };
}

/** Compute the direction (deg CW from North) the wind/fire is blowing TOWARD. */
export function windFromToTowardDeg(dirFromDeg: number): number {
  return (dirFromDeg + 180) % 360;
}

/** Count true cells and compute burned area (km^2) for a 64x64 boolean mask. */
export function maskAreaKm2(mask: GridBool2D, resolutionM = 100.0): {
  cells: number;
  areaKm2: number;
} {
  let cells = 0;
  for (let r = 0; r < mask.length; r++) {
    for (let c = 0; c < mask[r].length; c++) {
      if (mask[r][c]) cells++;
    }
  }
  const cellKm2 = (resolutionM * resolutionM) / 1_000_000;
  return { cells, areaKm2: Number((cells * cellKm2).toFixed(4)) };
}
