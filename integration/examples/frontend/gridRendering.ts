/**
 * Reference Canvas renderer helpers for 64x64 row-major FIRELINE grids.
 */

import {
  BurnStateCode,
  GRID_HEIGHT,
  GRID_WIDTH,
  type GridFloat2D,
  type GridInt2D,
} from "../../schemas/typescript";

/** Render discrete BurnStateCode 64x64 grid to an RGBA ImageData object. */
export function renderBurnStateToImageData(stateGrid: GridInt2D): ImageData {
  const img = new ImageData(GRID_WIDTH, GRID_HEIGHT);
  const d = img.data;
  for (let r = 0; r < GRID_HEIGHT; r++) {
    for (let c = 0; c < GRID_WIDTH; c++) {
      const idx = (r * GRID_WIDTH + c) * 4;
      const code = stateGrid[r][c];
      if (code === BurnStateCode.BURNING) {
        d[idx] = 239; d[idx + 1] = 68; d[idx + 2] = 68; d[idx + 3] = 220;
      } else if (code === BurnStateCode.BURNED) {
        d[idx] = 55; d[idx + 1] = 65; d[idx + 2] = 81; d[idx + 3] = 190;
      } else if (code === BurnStateCode.NON_BURNABLE) {
        d[idx] = 148; d[idx + 1] = 163; d[idx + 2] = 184; d[idx + 3] = 140;
      } else {
        // UNBURNED or INVALID -> transparent
        d[idx + 3] = 0;
      }
    }
  }
  return img;
}

/** Render a [0, 1] probability (or normalized [0, 100] susceptibility) heatmap. */
export function renderProbabilityHeatmap(
  grid: GridFloat2D,
  maxVal = 1.0
): ImageData {
  const img = new ImageData(GRID_WIDTH, GRID_HEIGHT);
  const d = img.data;
  for (let r = 0; r < GRID_HEIGHT; r++) {
    for (let c = 0; c < GRID_WIDTH; c++) {
      const idx = (r * GRID_WIDTH + c) * 4;
      const raw = grid[r][c];
      if (raw === null || !Number.isFinite(raw) || raw <= 0) {
        d[idx + 3] = 0; // Never paint missing/null cells as zero!
        continue;
      }
      const t = Math.max(0, Math.min(1, raw / maxVal));
      // Warm yellow -> orange -> crimson ramp
      d[idx] = 255;
      d[idx + 1] = Math.round(230 * (1 - t));
      d[idx + 2] = Math.round(40 * (1 - t));
      d[idx + 3] = Math.round(60 + 180 * t);
    }
  }
  return img;
}
