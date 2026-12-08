const spacing = 23;
const radius = 168;
const refreshInterval = 48;
const glyphs = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789{}[]<>/+-=~@#$%&*;?!:カナモユ";
const colors = ["#68e5ec", "#9aa8ff", "#ad80ff", "#fb73be", "#ff9ab1", "#fbd496"];

class CodeGridBackground extends HTMLElement {
  constructor() {
    super();
    const shadow = this.attachShadow({ mode: "open" });
    shadow.innerHTML = `
      <style>
        :host { display: block; position: relative; isolation: isolate; background: var(--code-grid-surface, #070910); }
        canvas { position: absolute; inset: 0; z-index: -1; width: 100%; height: 100%; pointer-events: none; }
      </style>
      <canvas aria-hidden="true"></canvas><slot></slot>
    `;
    this.canvas = shadow.querySelector("canvas");
    this.context = this.canvas.getContext("2d");
    this.dots = document.createElement("canvas");
    this.motion = matchMedia("(prefers-reduced-motion: reduce)");
    this.observer = new ResizeObserver(() => this.resize());
  }

  connectedCallback() {
    if (!this.context) return;
    this.pointerTarget = this.hasAttribute("track-parent") ? this.parentElement : this;
    this.pointerTarget.addEventListener("pointermove", this.onPointerMove);
    this.pointerTarget.addEventListener("pointerleave", this.onPointerLeave);
    this.pointerTarget.addEventListener("pointercancel", this.onPointerLeave);
    this.motion.addEventListener("change", this.onMotionChange);
    this.observer.observe(this);
    this.resize();
  }

  disconnectedCallback() {
    if (!this.pointerTarget) return;
    this.pointerTarget.removeEventListener("pointermove", this.onPointerMove);
    this.pointerTarget.removeEventListener("pointerleave", this.onPointerLeave);
    this.pointerTarget.removeEventListener("pointercancel", this.onPointerLeave);
    this.motion.removeEventListener("change", this.onMotionChange);
    this.observer.disconnect();
    this.stop();
  }

  resize() {
    const { width, height } = this.getBoundingClientRect();
    const scale = Math.min(devicePixelRatio || 1, 2);
    this.width = width;
    this.height = height;
    this.scale = scale;
    this.canvas.width = this.dots.width = Math.ceil(width * scale);
    this.canvas.height = this.dots.height = Math.ceil(height * scale);
    const dots = this.dots.getContext("2d");
    dots.scale(scale, scale);
    dots.fillStyle = "#7883ad65";
    dots.beginPath();
    for (let y = spacing / 2; y < height; y += spacing) {
      for (let x = spacing / 2; x < width; x += spacing) {
        dots.moveTo(x + 1, y);
        dots.arc(x, y, 1, 0, 2 * Math.PI);
      }
    }
    dots.fill();
    this.paint(this.pointer ? 1 : 0);
  }

  onPointerMove = (event) => {
    if (event.pointerType === "touch" || this.motion.matches) return;
    const bounds = this.getBoundingClientRect();
    this.pointer = { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
    this.leaving = undefined;
    if (!this.frame) {
      this.lastPaint = -Infinity;
      this.frame = requestAnimationFrame(this.tick);
    }
  };

  onPointerLeave = () => {
    if (this.pointer && this.leaving === undefined) this.leaving = performance.now();
  };

  onMotionChange = () => {
    this.stop();
    this.paint(0);
  };

  stop() {
    cancelAnimationFrame(this.frame);
    this.frame = undefined;
    this.pointer = undefined;
    this.leaving = undefined;
  }

  tick = (now) => {
    const opacity = this.leaving === undefined ? 1 : Math.max(0, 1 - (now - this.leaving) / 200);
    if (!opacity) {
      this.stop();
      this.paint(0);
      return;
    }
    if (now - this.lastPaint >= refreshInterval) {
      this.paint(opacity);
      this.lastPaint = now;
    }
    this.frame = requestAnimationFrame(this.tick);
  };

  paint(opacity) {
    if (!this.canvas.width || !this.canvas.height) return;
    const ctx = this.context;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.drawImage(this.dots, 0, 0);
    if (!opacity || !this.pointer) return;

    ctx.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    const { x, y } = this.pointer;
    const firstCell = (coordinate) => Math.max(0, Math.ceil((coordinate - radius) / spacing - 0.5));
    const glow = ctx.createRadialGradient(x, y, 0, x, y, radius);
    const styles = getComputedStyle(this);
    glow.addColorStop(0, styles.getPropertyValue("--code-grid-glow").trim() || "#48368b45");
    glow.addColorStop(1, styles.getPropertyValue("--code-grid-glow-edge").trim() || "#48368b00");
    ctx.globalAlpha = opacity;
    ctx.fillStyle = glow;
    ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (let row = firstCell(y); (row + 0.5) * spacing < Math.min(y + radius, this.height); row++) {
      for (let column = firstCell(x); (column + 0.5) * spacing < Math.min(x + radius, this.width); column++) {
        const dotX = (column + 0.5) * spacing;
        const dotY = (row + 0.5) * spacing;
        const strength = 1 - Math.hypot(dotX - x, dotY - y) / radius;
        if (strength <= 0) continue;
        if (opacity * strength > 0.15) ctx.clearRect(dotX - 1.5, dotY - 1.5, 3, 3);
        ctx.globalAlpha = opacity * strength ** 0.75;
        ctx.font = `600 ${8 + 14 * strength}px ui-monospace, monospace`;
        ctx.fillStyle = colors[(row + column * 3) % colors.length];
        ctx.fillText(glyphs[Math.floor(Math.random() * glyphs.length)], dotX, dotY);
      }
    }
    ctx.globalAlpha = 1;
  }
}

customElements.define("code-grid-background", CodeGridBackground);
