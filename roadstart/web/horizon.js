// Static artwork, drawn once in CSS-independent coordinates. The ridgelines
// share the same sample positions so they read as one continuous terrain.
export function drawHorizon(canvas) {
  const c = canvas.getContext("2d");
  if (!c) return;
  const w = 960,
    h = 330;
  canvas.width = w * 2;
  canvas.height = h * 2;
  c.scale(2, 2);
  let seed = 37;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  function halo(x, y, size, color) {
    const fill = c.createRadialGradient(x, y, 0, x, y, size);
    fill.addColorStop(0, color);
    fill.addColorStop(1, "transparent");
    c.fillStyle = fill;
    c.fillRect(x - size, y - size, 2 * size, 2 * size);
  }
  function light(x, y, r, alpha) {
    c.fillStyle = `rgba(239,244,255,${alpha})`;
    c.beginPath();
    c.arc(x, y, r, 0, 2 * Math.PI);
    c.fill();
  }
  function flare(x, y, height, width) {
    c.save();
    c.translate(x, y);
    halo(0, 0, width * 1.6, "#e0e8ff50");
    c.fillStyle = "#fff";
    c.beginPath();
    c.moveTo(0, -height);
    for (let i = 0; i < 4; i++) {
      const a = i % 2 ? width : height,
        b = i % 2 ? height : width;
      c.bezierCurveTo(0.042 * b, -0.065 * a, 0.055 * b, -0.035 * a, b, 0);
      c.rotate(Math.PI / 2);
    }
    c.fill();
    c.restore();
  }
  const x0 = 650,
    y0 = 93;
  halo(650, 172, 340, "#8f9aaf30");
  for (let i = 0; i < 870; i++) {
    const x = random() * w,
      y = random() * h;
    const weight = random() ** 5;
    light(x, y, 0.3 + weight * 0.73, 0.13 + 0.7 * weight);
  }
  c.save();
  c.translate(x0, y0);
  c.strokeStyle = "#c8d0e337";
  c.lineWidth = 0.65;
  for (const radius of [72, 121, 197, 291]) {
    c.setLineDash(radius === 121 ? [1.5, 4] : []);
    c.beginPath();
    c.arc(0, 0, radius, 0, 2 * Math.PI);
    c.stroke();
  }
  c.setLineDash([]);
  c.strokeStyle = "#ced5e639";
  c.beginPath();
  c.moveTo(-345, 84);
  c.lineTo(350, -85);
  c.stroke();
  c.rotate(-0.238);
  for (const x of [-291, -197, -72, 72, 197, 291]) {
    light(x, 0, 1.55, 0.98);
  }
  c.restore();
  c.save();
  c.translate(x0, y0);
  c.strokeStyle = "#c9ced733";
  c.lineWidth = 0.75;
  for (let i = 0; i < 120; i++) {
    c.rotate(Math.PI / 60);
    c.beginPath();
    c.moveTo(0, 122);
    c.lineTo(0, i % 5 === 0 ? 129 : 125);
    c.stroke();
  }
  c.restore();
  for (const [x, y, r] of [
    [345, 100, 4],
    [531, 48, 5],
    [776, 110, 4],
    [838, 38, 5],
    [484, 142, 3],
    [618, 31, 2],
  ])
    flare(x, y, r, r * 0.75);
  halo(x0, y0, 88, "#d5e3ff70");
  halo(x0, y0, 30, "#eff3ffbc");
  halo(x0, y0, 9, "#fff");
  flare(x0, y0, 61, 45);
  c.save();
  c.translate(x0, y0);
  c.rotate(Math.PI / 4);
  flare(0, 0, 16, 16);
  c.restore();
  // Perspective layers of contours. Knock out hidden lines behind each ridge.
  const bell = (x, centre, r) => Math.exp(-(((x - centre) / r) ** 2));
  for (let layer = 0; layer < 3; layer++) {
    const rows = [55, 46, 44][layer];
    for (let j = 0; j < rows; j++) {
      const t = j / rows;
      const edge = new Path2D();
      const pts = [];
      for (let x = 0; x <= w; x += 2) {
        const f = x + t * 90;
        const ridge = [
          213 -
            48 * bell(f, 497, 84) -
            66 * bell(f, 789, 125) -
            20 * bell(f, 930, 74),
          247 - 75 * bell(f, 530, 115) - 40 * bell(f, 823, 92),
          281 -
            82 * bell(x - t * 70, 848, 152) -
            58 * bell(x - t * 60, 400, 72),
        ][layer];
        const wave =
          7 * Math.sin(f * 0.028 + layer + 3 * t) +
          2.3 * Math.cos(x * 0.06 + 6 * t) +
          4 * Math.sin(x * 0.019 + 8 * t);
        const y = ridge + wave + (layer === 0 ? 1.1 : 1.7) * j + 32 * t * t;
        if (x === 0) edge.moveTo(x, y);
        else edge.lineTo(x, y);
        if (x % 6 === 0) pts.push([x, y]);
      }
      if (j === 0) {
        const mask = new Path2D(edge);
        mask.lineTo(w, h);
        mask.lineTo(0, h);
        mask.closePath();
        c.fillStyle = "#0a0b0d";
        c.fill(mask);
      }
      const intensity = Math.pow(1 - t, 1.6);
      c.strokeStyle = `rgba(207,216,231,${intensity * [0.32, 0.54, 0.78][layer]})`;
      c.lineWidth = j === 0 ? 0.95 : 0.5;
      c.stroke(edge);
      for (const [x, y] of pts) {
        if (random() > 0.33)
          light(
            x,
            y,
            0.44 + random() * 0.34,
            intensity * (0.33 + random() * 0.66),
          );
      }
    }
  }
}
