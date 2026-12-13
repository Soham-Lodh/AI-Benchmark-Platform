import { base, createSurface, guides, side, summit } from "./surface-model.js";

function renderer(canvas) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const { x, y, advance } = createSurface();
  const floor = new Path2D(base),
    axes = new Path2D(guides);
  function mesh(column, major, color, opacity) {
    ctx.beginPath();
    const stride = column ? side : 1;
    for (let j = 0; j < side; j += column ? 2 : 1) {
      if (!column && (j % 5 === 0) !== major) continue;
      const k = column ? j : j * side;
      ctx.moveTo(x[k], y[k]);
      for (let i = 1; i < side; i++) {
        const n = k + i * stride;
        ctx.lineTo(x[n], y[n]);
      }
    }
    ctx.globalAlpha = opacity;
    ctx.strokeStyle = color;
    ctx.stroke();
  }
  return (time, width) => {
    if (width !== canvas.width) {
      canvas.width = width;
      canvas.height = Math.round((width * 390) / 552);
    }
    ctx.setTransform(canvas.width / 552, 0, 0, canvas.height / 390, 0, 0);
    ctx.clearRect(0, 0, 552, 390);
    advance(time);
    ctx.globalAlpha = 0.4;
    ctx.fillStyle = "#49111c";
    ctx.fill(floor);
    mesh(false, false, "#a9927d", 0.64);
    mesh(true, false, "#a9927d", 0.42);
    mesh(false, true, "#f2f4f3", 0.95);
    ctx.globalAlpha = 1;
    ctx.setLineDash([3, 5]);
    ctx.stroke(axes);
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(x[summit], y[summit], 11, 0, 2 * Math.PI);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(x[summit], y[summit], 5, 0, 2 * Math.PI);
    ctx.fillStyle = "#f2f4f3";
    ctx.fill();
  };
}

function mount(container) {
  const canvas = container.querySelector("canvas");
  const toggle = container.querySelector("button");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let inView = false,
    pageActive = true,
    paused = false,
    draw,
    frame = null;
  let elapsed = 0,
    last = null,
    width = 0;
  const interval = 1000 / 24;
  let next = 0;

  function animate(now) {
    if (now >= next) {
      if (last !== null) elapsed += Math.min(now - last, 100) / 1000;
      last = now;
      next = now + interval - ((now - next) % interval);
      draw(elapsed, width);
      if (!container.hasAttribute("data-painted"))
        container.setAttribute("data-painted", "");
    }
    frame = requestAnimationFrame(animate);
  }

  function sync() {
    const visible =
      pageActive && !document.hidden && inView && width > 0 && !reduced.matches;
    toggle.hidden = reduced.matches;
    if (!visible || paused) {
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null;
      last = null;
      return;
    }
    if (frame !== null) return;
    draw ??= renderer(canvas);
    if (!draw) {
      toggle.hidden = true;
      return;
    }
    next = 0;
    frame = requestAnimationFrame(animate);
  }

  new ResizeObserver(([entry]) => {
    // Bound pixel work even on high-density displays.
    width = Math.min(
      1104,
      Math.round(entry.contentRect.width * Math.min(devicePixelRatio, 2)),
    );
    sync();
  }).observe(container);
  new IntersectionObserver(
    (entries) => {
      const entry = entries.at(-1);
      inView = entry.isIntersecting && entry.intersectionRatio > 0;
      sync();
    },
    { threshold: [0, 0.001] },
  ).observe(container);
  document.addEventListener("visibilitychange", sync);
  window.addEventListener("pagehide", () => {
    pageActive = false;
    sync();
  });
  window.addEventListener("pageshow", () => {
    pageActive = true;
    sync();
  });
  reduced.addEventListener("change", sync);
  toggle.addEventListener("click", () => {
    paused = !paused;
    toggle.setAttribute(
      "aria-label",
      paused ? "Resume mountain animation" : "Pause mountain animation",
    );
    toggle.toggleAttribute("data-paused", paused);
    sync();
  });
}

const mountain = document.querySelector(".mountain");
if (
  mountain &&
  "IntersectionObserver" in window &&
  "ResizeObserver" in window &&
  "Path2D" in window
)
  mount(mountain);
