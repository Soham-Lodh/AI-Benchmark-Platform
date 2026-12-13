// Shared by the prerendered SVG and the optional landing-page canvas.
export const side = 41;
export const summit = 17 * side + 23;
export const base = "M20 249 276 131 532 249 276 367Z";
export const guides = "M314.4 27V246M186.4 187l128 59 128-59";

export function createSurface() {
  const count = side * side;
  const vector = () => new Float32Array(count);
  const x = vector(),
    y = vector(),
    rest = vector();
  const a = vector(),
    b = vector(),
    c = vector(),
    d = vector();

  // Project the grid once. A pair of travelling waves moves only the interior.
  // Precompute their spatial terms so each frame uses four trig calls in total.
  for (let i = 0; i < count; i++) {
    const u = (i % side) / 20 - 1;
    const v = Math.floor(i / side) / 20 - 1;
    const peak = Math.exp(-((u - 0.15) ** 2 + (v + 0.16) ** 2) * 3.3);
    const ridge = Math.exp(-((u + 0.69) ** 2 + (v - 0.35) ** 2) * 6);
    x[i] = 276 + 128 * (u - v);
    rest[i] = y[i] =
      246 +
      59 * (u + v) -
      170 * peak -
      76 * ridge +
      9 * Math.sin(5 * u - 2 * v);
    const envelope = (1 - u * u) * (1 - v * v);
    const phase = 4.1 * u - 3.3 * v;
    const cross = 2.6 * u + 5.2 * v;
    a[i] = 12 * envelope * Math.sin(phase);
    b[i] = 12 * envelope * Math.cos(phase);
    c[i] = 6 * envelope * Math.sin(cross);
    d[i] = 6 * envelope * Math.cos(cross);
  }
  /** @param {number} seconds */
  function advance(seconds) {
    const s = Math.sin(seconds * 0.76),
      t = Math.cos(seconds * 0.76) - 1;
    const p = Math.sin(seconds * 1.13),
      q = Math.cos(seconds * 1.13) - 1;
    for (let i = 0; i < count; i++)
      y[i] = rest[i] + a[i] * t + b[i] * s + c[i] * q - d[i] * p;
  }
  return { x, y, advance };
}
