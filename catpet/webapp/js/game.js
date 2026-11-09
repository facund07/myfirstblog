// Міні-гра «Лови рибку»: котик унизу, зверху падають рибки.
// Звичайна рибка +1, золота +3, огірок −3 (коти їх бояться!).

import { drawCat } from "./cat.js";

export function startFishGame(canvas, { seconds = 30, outfit = {}, onTick, onEnd }) {
  const ctx = canvas.getContext("2d");
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let W = 0, H = 0;
  function resize() {
    const r = canvas.getBoundingClientRect();
    W = r.width; H = r.height;
    canvas.width = W * dpr; canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();

  const catImg = new Image();
  catImg.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(drawCat({ mood: "happy", outfit }));
  const scaredImg = new Image();
  scaredImg.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(drawCat({ mood: "sad", outfit }));

  const catW = 92, catH = catW * 260 / 240;
  let catX = W / 2, targetX = W / 2;
  let score = 0, items = [], popups = [];
  let start = performance.now(), last = start, spawnAcc = 0, scaredUntil = 0;
  let running = true, raf = 0;

  function onMove(e) {
    const r = canvas.getBoundingClientRect();
    const x = (e.touches ? e.touches[0].clientX : e.clientX) - r.left;
    targetX = Math.max(catW / 2, Math.min(W - catW / 2, x));
    if (e.cancelable) e.preventDefault();
  }
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerdown", onMove);
  canvas.addEventListener("touchmove", onMove, { passive: false });
  window.addEventListener("resize", resize);

  function spawn(elapsed) {
    const r = Math.random();
    const kind = r < 0.1 ? "gold" : r < 0.27 + Math.min(0.1, elapsed / 300) ? "cucumber" : "fish";
    const speed = 150 + elapsed * 6 + Math.random() * 60;
    items.push({ kind, x: 24 + Math.random() * (W - 48), y: -30, vy: speed, rot: Math.random() * 6, vr: (Math.random() - 0.5) * 3 });
  }

  function drawFish(x, y, rot, gold) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(Math.sin(rot) * 0.4);
    ctx.lineWidth = 2.5; ctx.strokeStyle = "#3b322b";
    ctx.fillStyle = gold ? "#ffcf3d" : "#5aa9e6";
    ctx.beginPath(); ctx.moveTo(14, 0); ctx.lineTo(26, -10); ctx.lineTo(26, 10); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(0, 0, 17, 11, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#3b322b"; ctx.beginPath(); ctx.arc(-8, -2, 2.3, 0, Math.PI * 2); ctx.fill();
    if (gold) { ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(4, -4, 2.5, 0, Math.PI * 2); ctx.fill(); }
    ctx.restore();
  }

  function drawCucumber(x, y, rot) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot);
    ctx.lineWidth = 2.5; ctx.strokeStyle = "#2f4a24"; ctx.fillStyle = "#6fbf4a";
    ctx.beginPath(); ctx.roundRect(-22, -9, 44, 18, 9); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#4e9a33";
    for (const [dx, dy] of [[-12, -2], [-3, 3], [6, -3], [14, 2]]) { ctx.beginPath(); ctx.arc(dx, dy, 1.8, 0, Math.PI * 2); ctx.fill(); }
    ctx.restore();
  }

  function frame(t) {
    if (!running) return;
    const dt = Math.min(0.05, (t - last) / 1000); last = t;
    const elapsed = (t - start) / 1000;
    const left = Math.max(0, seconds - elapsed);

    spawnAcc += dt;
    const interval = Math.max(0.32, 0.75 - elapsed * 0.012);
    while (spawnAcc > interval) { spawnAcc -= interval; spawn(elapsed); }

    catX += (targetX - catX) * Math.min(1, dt * 14);
    const catTop = H - catH - 6;

    for (const it of items) {
      it.y += it.vy * dt; it.rot += it.vr * dt;
      const hit = it.y > catTop + 20 && it.y < catTop + catH * 0.6 && Math.abs(it.x - catX) < catW * 0.48;
      if (hit && !it.done) {
        it.done = true;
        const pts = it.kind === "gold" ? 3 : it.kind === "fish" ? 1 : -3;
        score = Math.max(0, score + pts);
        popups.push({ x: it.x, y: catTop, text: pts > 0 ? `+${pts}` : `${pts}`, good: pts > 0, life: 0.8 });
        if (pts < 0) scaredUntil = t + 600;
        window.Telegram?.WebApp?.HapticFeedback?.impactOccurred(pts > 0 ? "light" : "heavy");
      }
    }
    items = items.filter(it => !it.done && it.y < H + 40);

    // --- малюємо ---
    ctx.clearRect(0, 0, W, H);
    for (const it of items) {
      if (it.kind === "cucumber") drawCucumber(it.x, it.y, it.rot);
      else drawFish(it.x, it.y, it.rot, it.kind === "gold");
    }
    const img = t < scaredUntil ? scaredImg : catImg;
    const shake = t < scaredUntil ? Math.sin(t / 25) * 4 : 0;
    if (img.complete) ctx.drawImage(img, catX - catW / 2 + shake, catTop, catW, catH);

    for (const p of popups) {
      p.life -= dt; p.y -= 50 * dt;
      ctx.globalAlpha = Math.max(0, p.life / 0.8);
      ctx.font = "800 22px Nunito, system-ui, sans-serif";
      ctx.fillStyle = p.good ? "#2f9e5c" : "#e0475f";
      ctx.textAlign = "center";
      ctx.fillText(p.text, p.x, p.y);
      ctx.globalAlpha = 1;
    }
    popups = popups.filter(p => p.life > 0);

    onTick?.({ score, left });
    if (left <= 0) { stop(); onEnd?.(score); return; }
    raf = requestAnimationFrame(frame);
  }

  function stop() {
    running = false;
    cancelAnimationFrame(raf);
    canvas.removeEventListener("pointermove", onMove);
    canvas.removeEventListener("pointerdown", onMove);
    canvas.removeEventListener("touchmove", onMove);
    window.removeEventListener("resize", resize);
  }

  raf = requestAnimationFrame(t => { start = last = t; frame(t); });
  return { stop };
}
