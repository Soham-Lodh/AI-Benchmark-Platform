import React, { useRef, useEffect } from "react";
// A perspective point lattice. Compute only on resize unless a run is active.
export function Wave({ active = false }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas.getContext("2d");
    let frame,
      t = 0;
    const draw = () => {
      const w = canvas.clientWidth,
        h = canvas.clientHeight,
        ratio = Math.min(2, devicePixelRatio);
      if (
        canvas.width !== Math.floor(w * ratio) ||
        canvas.height !== Math.floor(h * ratio)
      ) {
        canvas.width = w * ratio;
        canvas.height = h * ratio;
      }
      ctx.resetTransform();
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.scale((ratio * w) / 820, (ratio * h) / 210);
      const gauss = (x, c, s) => Math.exp(-Math.pow((x - c) / s, 2));
      for (let j = 0; j < 51; j++) {
        let z = j / 50;

        for (let i = 0; i < 173; i++) {
          let x = i * 5.1 - 16 + z * 43;
          let a = gauss(x, 513 - 146 * z + 12 * Math.sin(t), 107 - 24 * z);
          let b = gauss(x, 718 + 26 * z, 97);
          let c = gauss(x, 256 + 60 * z, 92);
          let y =
            113 +
            59 * z -
            (94 - 46 * z) * a -
            (36 + 40 * z) * b -
            (23 + 4 * z) * c +
            Math.sin(0.013 * x - 4.4 * z + t) * 14 +
            23 * z * Math.sin(0.021 * x + z * 6 + t * 0.9);
          let alpha =
            Math.min(
              1,
              Math.max(0, (x - 10) / 230),
              Math.max(0, (855 - x) / 140),
            ) * Math.pow(Math.sin(Math.PI * (0.15 + 0.75 * z)), 0.65);
          const ridge = gauss(z, 0.25 + 0.19 * Math.sin(x * 0.012 + t), 0.22);
          let size = 0.58 + 0.44 * z + 0.56 * ridge;
          let tone =
            z < 0.6 + 0.11 * Math.sin(x * 0.012)
              ? ridge > 0.82
                ? "#f2f4f3"
                : "#a9927d"
              : "#49111c";

          ctx.fillStyle = tone;
          ctx.globalAlpha =
            alpha * (tone === "#49111c" ? 0.94 : 0.39 + 0.49 * ridge);
          ctx.beginPath();
          ctx.arc(x, y, size, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.globalAlpha = 1;
    };
    const obs = new ResizeObserver(draw);
    obs.observe(canvas);
    if (active && !matchMedia("(prefers-reduced-motion: reduce)").matches)
      frame = setInterval(() => {
        if (document.hidden || canvas.getBoundingClientRect().bottom < 0)
          return;
        t += 0.04;
        draw();
      }, 72);
    return () => {
      obs.disconnect();
      clearInterval(frame);
    };
  }, [active]);
  return <canvas className="wave" ref={ref} aria-hidden="true" />;
}
