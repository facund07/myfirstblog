// Кімната котика: шпалери, підлога та меблі по слотах.
// drawRoom(equipped, { hour, dim }) -> рядок <svg>. Котик малюється окремо поверх.
// itemThumb(id) -> маленьке превʼю предмета для магазину.

const L = (w = 2.5) => `stroke="#3b322b" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
const W = 360, H = 420, FLOOR_Y = 282;

const DEFS = `
<defs>
  <pattern id="p-wp_cream" width="28" height="28" patternUnits="userSpaceOnUse">
    <rect width="28" height="28" fill="#f6e8d5"/><circle cx="14" cy="14" r="2" fill="#ead6ba"/>
  </pattern>
  <pattern id="p-wp_mint" width="24" height="24" patternUnits="userSpaceOnUse">
    <rect width="24" height="24" fill="#d6eee2"/><path d="M12 0 V24" stroke="#c4e4d4" stroke-width="5"/>
  </pattern>
  <pattern id="p-wp_pink" width="30" height="30" patternUnits="userSpaceOnUse">
    <rect width="30" height="30" fill="#fbdde4"/><circle cx="7" cy="7" r="4" fill="#fff" opacity=".8"/>
    <circle cx="22" cy="22" r="4" fill="#fff" opacity=".8"/>
  </pattern>
  <pattern id="p-wp_stripes" width="40" height="40" patternUnits="userSpaceOnUse">
    <rect width="40" height="40" fill="#f4e3c4"/><rect width="16" height="40" fill="#ecd3a6"/>
  </pattern>
  <pattern id="p-wp_night" width="60" height="60" patternUnits="userSpaceOnUse">
    <rect width="60" height="60" fill="#2f3760"/>
    <path d="M12 10 l1.5 3 3 1.5 -3 1.5 -1.5 3 -1.5 -3 -3 -1.5 3 -1.5 Z" fill="#ffe8a3"/>
    <circle cx="44" cy="38" r="1.8" fill="#fff"/><circle cx="30" cy="52" r="1.2" fill="#fff"/>
    <circle cx="50" cy="12" r="1" fill="#fff"/>
  </pattern>
  <pattern id="p-fl_wood" width="90" height="34" patternUnits="userSpaceOnUse">
    <rect width="90" height="34" fill="#c99561"/>
    <path d="M0 17 H90 M30 0 V17 M75 17 V34" stroke="#b07e4c" stroke-width="2"/>
  </pattern>
  <pattern id="p-fl_tiles" width="40" height="40" patternUnits="userSpaceOnUse">
    <rect width="40" height="40" fill="#efe9e0"/><rect width="20" height="20" fill="#ddd4c6"/>
    <rect x="20" y="20" width="20" height="20" fill="#ddd4c6"/>
  </pattern>
  <pattern id="p-fl_carpet" width="12" height="12" patternUnits="userSpaceOnUse">
    <rect width="12" height="12" fill="#93b5c8"/><circle cx="3" cy="3" r="1" fill="#86a9bd"/>
    <circle cx="9" cy="9" r="1" fill="#86a9bd"/>
  </pattern>
</defs>`;

function sky(hour) {
  if (hour >= 7 && hour < 17) {
    return `<rect x="38" y="52" width="104" height="104" fill="#9fd6f5"/>
      <circle cx="118" cy="76" r="13" fill="#ffd95a"/>
      <g fill="#fff"><ellipse cx="66" cy="110" rx="18" ry="8"/><ellipse cx="78" cy="104" rx="12" ry="8"/></g>`;
  }
  if (hour >= 17 && hour < 20 || hour >= 5 && hour < 7) {
    return `<rect x="38" y="52" width="104" height="104" fill="#ffb98a"/>
      <rect x="38" y="104" width="104" height="52" fill="#ff9a8b"/>
      <circle cx="90" cy="128" r="16" fill="#ffe08a"/>`;
  }
  return `<rect x="38" y="52" width="104" height="104" fill="#26305a"/>
    <circle cx="116" cy="78" r="11" fill="#fff6d6"/><circle cx="121" cy="74" r="10" fill="#26305a"/>
    <g fill="#fff"><circle cx="58" cy="70" r="1.6"/><circle cx="80" cy="96" r="1.2"/><circle cx="64" cy="128" r="1.4"/><circle cx="104" cy="122" r="1"/></g>`;
}

// Кожен предмет: draw(ctx) і bbox для превʼю [x, y, w, h]
const ITEMS = {
  window: {
    dx: 96,
    bbox: [26, 40, 128, 136],
    draw: ({ hour }) => `
      <rect x="32" y="46" width="116" height="116" rx="6" fill="#fff" ${L()}/>
      ${sky(hour)}
      <path d="M90 52 V156 M38 104 H142" stroke="#fff" stroke-width="6"/>
      <rect x="38" y="52" width="104" height="104" fill="none" ${L()}/>
      <rect x="26" y="160" width="128" height="10" rx="4" fill="#fff" ${L()}/>`,
  },
  scratcher: {
    // сіра кігтеточка з білими поличками — як на фото
    bbox: [4, 120, 104, 170],
    draw: () => `
      <rect x="42" y="150" width="26" height="136" fill="#8a8d92" ${L()}/>
      <path d="M44 166 H66 M44 182 H66 M44 198 H66 M44 214 H66 M44 230 H66 M44 246 H66 M44 262 H66" stroke="#74777c" stroke-width="2"/>
      <rect x="10" y="134" width="92" height="16" rx="6" fill="#fbf8f3" ${L()}/>
      <rect x="20" y="210" width="60" height="12" rx="5" fill="#fbf8f3" ${L()}/>
      <rect x="16" y="278" width="80" height="12" rx="5" fill="#fbf8f3" ${L()}/>
      <path d="M92 150 v18" stroke="#c2a27a" stroke-width="2"/><circle cx="92" cy="172" r="5" fill="#ff8fab" ${L(2)}/>`,
  },
  bed_round: {
    bbox: [10, 310, 130, 70],
    draw: () => `
      <ellipse cx="75" cy="352" rx="60" ry="22" fill="#e86f6f" ${L()}/>
      <ellipse cx="75" cy="346" rx="46" ry="14" fill="#ffd6d1" ${L()}/>`,
  },
  plant: {
    bbox: [284, 196, 76, 104],
    draw: () => `
      <path d="M318 248 C 296 230 290 212 300 200 C 312 214 318 228 318 248 Z" fill="#4fae6a" ${L()}/>
      <path d="M322 248 C 340 222 352 214 356 208 C 356 228 344 244 322 248 Z" fill="#5cc27a" ${L()}/>
      <path d="M320 250 C 312 226 318 206 330 196 C 336 214 330 234 320 250 Z" fill="#3f9a5a" ${L()}/>
      <path d="M300 248 H342 L336 292 H306 Z" fill="#d98a5c" ${L()}/>`,
  },
  cactus: {
    bbox: [292, 210, 60, 88],
    draw: () => `
      <path d="M314 256 V226 C 314 214 330 214 330 226 V256" fill="#5cb87a" ${L()}/>
      <path d="M314 244 H306 C 300 244 300 232 306 232" fill="none" ${L(6)}/>
      <path d="M314 244 H306 C 300 244 300 232 306 232" fill="none" stroke="#5cb87a" stroke-width="3"/>
      <circle cx="322" cy="214" r="5" fill="#ff8fab" ${L(2)}/>
      <path d="M302 256 H342 L336 292 H308 Z" fill="#e7b05a" ${L()}/>`,
  },
  pic_hearts: {
    dx: 36, dy: -20,
    bbox: [220, 56, 100, 82],
    draw: () => `
      <rect x="228" y="62" width="84" height="66" rx="4" fill="#fff6ea" ${L()}/>
      <rect x="236" y="70" width="68" height="50" fill="#ffd8de"/>
      <path d="M262 108 C 244 98 248 84 256 84 C 260 84 262 88 262 90 C 262 88 264 84 268 84 C 276 84 280 98 262 108 Z" fill="#ff5c8a"/>
      <path d="M282 102 C 270 95 273 86 278 86 C 280 86 282 88 282 90 C 282 88 284 86 286 86 C 291 86 294 95 282 102 Z" fill="#ff8fab"/>`,
  },
  pic_fish: {
    dx: 36, dy: -20,
    bbox: [220, 56, 100, 82],
    draw: () => `
      <rect x="228" y="62" width="84" height="66" rx="4" fill="#fff6ea" ${L()}/>
      <rect x="236" y="70" width="68" height="50" fill="#bfe3f5"/>
      <ellipse cx="266" cy="96" rx="18" ry="10" fill="#ff9f43" ${L(2)}/>
      <path d="M284 96 L 296 86 L 296 106 Z" fill="#ff9f43" ${L(2)}/>
      <circle cx="258" cy="93" r="2" fill="#3b322b"/>`,
  },
  rug_round: {
    bbox: [80, 336, 200, 70],
    draw: () => `
      <ellipse cx="180" cy="372" rx="96" ry="26" fill="#f2c14e" ${L()}/>
      <ellipse cx="180" cy="372" rx="70" ry="17" fill="none" stroke="#e8a93a" stroke-width="5"/>`,
  },
  rug_heart: {
    bbox: [100, 330, 160, 80],
    draw: () => `
      <path d="M180 400 C 110 380 112 344 140 342 C 158 341 172 350 180 358 C 188 350 202 341 220 342 C 248 344 250 380 180 400 Z"
        fill="#ff8fab" ${L()}/>`,
  },
  lamp: {
    dx: -56,
    bbox: [282, 110, 76, 186],
    draw: ({ dim }) => `
      ${dim ? `<ellipse cx="322" cy="150" rx="56" ry="56" fill="#ffe9a8" opacity=".35"/>` : ""}
      <path d="M298 156 L 346 156 L 336 118 L 308 118 Z" fill="#ffe08a" ${L()}/>
      <path d="M322 156 V 286" ${L(4)}/>
      <ellipse cx="322" cy="288" rx="18" ry="5" fill="#3b322b"/>`,
  },
  garland: {
    bbox: [0, 0, 360, 60],
    draw: () => {
      const bulbs = [];
      const colors = ["#ff6b6b", "#ffd93d", "#6bcB77", "#4d96ff", "#ff8fab"];
      for (let i = 0; i < 11; i++) {
        const x = 16 + i * 33, y = 18 + Math.sin(i * 0.9) * 6 + (i % 2) * 8;
        bulbs.push(`<circle cx="${x}" cy="${y + 10}" r="6" fill="${colors[i % 5]}" class="bulb" style="animation-delay:${i * 0.2}s"/>`);
      }
      return `<path d="M0 14 Q 45 40 90 22 T 180 26 T 270 22 T 360 18" fill="none" stroke="#3b322b" stroke-width="2"/>${bulbs.join("")}`;
    },
  },
  yarn: {
    bbox: [254, 360, 66, 50],
    draw: () => `
      <circle cx="282" cy="386" r="16" fill="#ff7aa2" ${L()}/>
      <path d="M270 378 Q 282 386 294 378 M268 390 Q 282 398 296 390 M278 371 Q 286 386 278 401" fill="none" stroke="#e05583" stroke-width="2"/>
      <path d="M298 392 Q 312 400 306 408" fill="none" stroke="#ff7aa2" stroke-width="3"/>`,
  },
  mouse: {
    bbox: [254, 366, 72, 40],
    draw: () => `
      <path d="M262 398 C 262 380 288 374 300 390 L 304 398 Z" fill="#b8b0a8" ${L()}/>
      <circle cx="270" cy="382" r="6" fill="#d9d1c9" ${L(2)}/>
      <circle cx="263" cy="392" r="1.6" fill="#3b322b"/>
      <path d="M304 398 Q 318 400 316 388" fill="none" stroke="#3b322b" stroke-width="2"/>`,
  },
};

export function drawRoom(equipped = {}, { hour = new Date().getHours(), dim = false } = {}) {
  const wp = equipped.wallpaper || "wp_cream";
  const fl = equipped.floor || "fl_wood";
  const ctx = { hour, dim };
  const order = ["window", "picture", "garland", "scratcher", "plant", "lamp", "rug", "bed", "toy"];
  const parts = order.map(slot => {
    const id = slot === "garland" ? (equipped.lamp === "garland" ? "garland" : null)
      : slot === "lamp" ? (equipped.lamp === "lamp" ? "lamp" : null)
      : equipped[slot];
    const it = id && ITEMS[id];
    return it ? `<g class="room-item" transform="translate(${it.dx || 0} ${it.dy || 0})">${it.draw(ctx)}</g>` : "";
  });
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMax slice" xmlns="http://www.w3.org/2000/svg" class="room-svg">
    ${DEFS}
    <rect width="${W}" height="${FLOOR_Y}" fill="url(#p-${wp})"/>
    <rect y="${FLOOR_Y}" width="${W}" height="${H - FLOOR_Y}" fill="url(#p-${fl})"/>
    <rect y="${FLOOR_Y - 8}" width="${W}" height="10" fill="#fbf8f3" stroke="#3b322b" stroke-width="2"/>
    ${parts.join("")}
    ${dim ? `<rect width="${W}" height="${H}" fill="#0b1030" opacity=".38"/>` : ""}
  </svg>`;
}

export function itemThumb(id) {
  if (id.startsWith("wp_") || id.startsWith("fl_")) {
    return `<svg viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg">${DEFS}
      <rect width="60" height="60" rx="10" fill="url(#p-${id})"/></svg>`;
  }
  const it = ITEMS[id];
  if (!it) return "";
  const [x, y, w, h] = it.bbox;
  const s = Math.max(w, h) + 12;
  const cx = x + w / 2, cy = y + h / 2;
  return `<svg viewBox="${cx - s / 2} ${cy - s / 2} ${s} ${s}" xmlns="http://www.w3.org/2000/svg">
    ${it.draw({ hour: 12, dim: false })}</svg>`;
}
