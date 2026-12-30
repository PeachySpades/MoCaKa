// The bite, shared by every mode: two arcs of teeth close at PULL seconds, then the blow tears
// open along its path (drawn by feel.js). q = { x, y, s } is the centre on screen (s = pixels
// per tile), c the spot the teeth meet, ang the way the bite goes, t seconds since it started.
(() => {
  const PULL = 0.24, TIME = 1.1;
  const F = () => window.EchoFeel;
  function draw(ctx, q, c, ang, t, color, rgb, pull = PULL) { F()?.mark(ctx, 'bite', c, { ang, t, rgb, pull }); }
  // a bite on empty air: the same teeth, a soft swish, and a word over the bat that got away
  function miss(ctx, q, m, ang, t, color, rgb, pull = PULL, size = 0.72) {
    F()?.mark(ctx, 'miss', q, { ang, t, rgb, pull, s: size / 0.72 });
    if (m && t > pull) F()?.word(ctx, 'Miss', m.x, m.y - (t - pull) * m.s * 0.3, Math.max(15, m.s * 0.42), '244, 238, 226', (t - pull) / 0.75, true);
  }
  // a little toothy mouth for BITE buttons: a Pac-Man with fangs, facing right
  function icon(ctx, x, y, r, ready) {
    ctx.save();
    ctx.globalAlpha = ready ? 1 : 0.45;
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, r, 0.6, Math.PI * 2 - 0.6); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#ff4660';
    for (const side of [-1, 1]) {
      for (let k = 0; k < 2; k++) {
        const a = side * 0.6, f = 0.45 + k * 0.3, tx = x + Math.cos(a) * r * f, ty = y + Math.sin(a) * r * f;
        ctx.beginPath(); ctx.moveTo(tx - r * 0.1, ty); ctx.lineTo(tx + r * 0.1, ty); ctx.lineTo(tx, ty - side * r * 0.22); ctx.closePath(); ctx.fill();
      }
    }
    ctx.fillStyle = '#1a1030';
    ctx.beginPath(); ctx.arc(x - r * 0.05, y - r * 0.5, r * 0.13, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }
  window.EchoChomp = { draw, miss, icon, PULL, TIME };
})();
