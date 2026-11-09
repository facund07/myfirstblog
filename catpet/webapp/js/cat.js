// SVG-котик, намальований за фото: сіро-бурий таббі з білою грудкою,
// білими лапками й рожевими подушечками. Простий мультяшний стиль.
//
// drawCat({ mood, outfit }) повертає рядок <svg>.
//   mood:   "happy" | "ok" | "sad" | "hungry" | "sleep" | "eat"
//   outfit: { hat, glasses, neck } — ідентифікатори з ITEMS (див. items.js)

const C = {
  line: "#3b322b",
  fur: "#8c8174",
  furLight: "#a89d8f",
  stripe: "#4f453c",
  white: "#fbf8f3",
  whiteShade: "#e9e3da",
  earPink: "#eba9a7",
  nose: "#c27d76",
  bean: "#f3a2aa",
  iris: "#b8b562",
  irisDark: "#6e7a3a",
  pupil: "#1d1916",
  blush: "#f08f98",
};

const S = (w = 3) => `stroke="${C.line}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;

function tail(mood) {
  // хвіст трубою, коли щасливий; опущений, коли сумний
  const up = mood === "happy" || mood === "eat";
  const d = up
    ? "M158 228 C 196 226 214 196 206 160 C 202 140 200 128 210 116"
    : "M158 232 C 196 236 222 224 226 204 C 229 190 222 182 214 184";
  return `
    <path d="${d}" fill="none" stroke="${C.line}" stroke-width="22" stroke-linecap="round"/>
    <path d="${d}" fill="none" stroke="${C.fur}" stroke-width="16" stroke-linecap="round"/>
    <path d="${d}" fill="none" stroke="${C.stripe}" stroke-width="16" stroke-linecap="butt"
          stroke-dasharray="7 13" stroke-dashoffset="-10" opacity=".85"/>`;
}

function body() {
  return `
    <path d="M74 244 C 62 200 78 150 120 148 C 162 150 178 200 166 244 Q 120 254 74 244 Z"
          fill="${C.fur}" ${S()}/>
    <!-- смужки з боків -->
    <path d="M78 196 q12 -6 20 2 M76 214 q12 -5 20 3 M82 178 q9 -5 16 1" fill="none"
          stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>
    <path d="M162 196 q-12 -6 -20 2 M164 214 q-12 -5 -20 3 M158 178 q-9 -5 -16 1" fill="none"
          stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>
    <!-- біла грудка -->
    <path d="M90 158 Q 120 176 150 158 C 150 196 140 224 120 240 C 100 224 90 196 90 158 Z"
          fill="${C.white}"/>
    <!-- передні лапки -->
    <path d="M96 200 L 96 236" stroke="${C.whiteShade}" stroke-width="3" stroke-linecap="round"/>
    <path d="M144 200 L 144 236" stroke="${C.whiteShade}" stroke-width="3" stroke-linecap="round"/>
    <ellipse cx="102" cy="243" rx="17" ry="10" fill="${C.white}" ${S()}/>
    <ellipse cx="138" cy="243" rx="17" ry="10" fill="${C.white}" ${S()}/>
    <path d="M97 241 v5 M103 241 v6 M109 241 v5 M133 241 v5 M139 241 v6 M145 241 v5"
          stroke="${C.whiteShade}" stroke-width="2" stroke-linecap="round"/>
    <!-- рожеві подушечки -->
    <g fill="${C.bean}">
      <ellipse cx="102" cy="247.5" rx="5" ry="2.4"/>
      <ellipse cx="138" cy="247.5" rx="5" ry="2.4"/>
    </g>`;
}

function ears() {
  return `
    <path d="M70 84 L 64 30 L 108 56 Z" fill="${C.fur}" ${S()}/>
    <path d="M76 76 L 72 42 L 100 59 Z" fill="${C.earPink}"/>
    <path d="M170 84 L 176 30 L 132 56 Z" fill="${C.fur}" ${S()}/>
    <path d="M164 76 L 168 42 L 140 59 Z" fill="${C.earPink}"/>`;
}

function head() {
  return `
    <path d="M58 106 C 56 70 84 48 120 48 C 156 48 184 70 182 106 C 182 136 156 154 120 154 C 84 154 58 136 58 106 Z"
          fill="${C.fur}" ${S()}/>
    <!-- "М" на лобі та смужки -->
    <path d="M102 62 L 109 77 L 120 66 L 131 77 L 138 62" fill="none" stroke="${C.stripe}"
          stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M120 52 V 62 M111 53 l2 7 M129 53 l-2 7" stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>
    <!-- щічки -->
    <path d="M60 100 q11 -1 18 4 M61 112 q10 -1 16 2" fill="none" stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>
    <path d="M180 100 q-11 -1 -18 4 M179 112 q-10 -1 -16 2" fill="none" stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>
    <!-- біла мордочка -->
    <path d="M96 120 C 96 106 110 104 120 111 C 130 104 144 106 144 120 C 144 138 134 150 120 150 C 106 150 96 138 96 120 Z"
          fill="${C.white}"/>`;
}

function eye(cx, cy, mood, side) {
  if (mood === "sleep") {
    return `<path d="M${cx - 11} ${cy + 1} q11 9 22 0" fill="none" stroke="${C.line}" stroke-width="3.5" stroke-linecap="round"/>`;
  }
  if (mood === "happy") {
    return `<path d="M${cx - 11} ${cy + 4} q11 -14 22 0" fill="none" stroke="${C.line}" stroke-width="4" stroke-linecap="round"/>`;
  }
  const big = mood === "hungry" || mood === "sad";
  const ry = big ? 15 : 14;
  let out = `
    <ellipse cx="${cx}" cy="${cy}" rx="13" ry="${ry}" fill="${C.iris}" stroke="${C.line}" stroke-width="3"/>
    <ellipse cx="${cx}" cy="${cy}" rx="10" ry="${ry - 3}" fill="none" stroke="${C.irisDark}" stroke-width="2" opacity=".5"/>
    <ellipse cx="${cx}" cy="${cy + 1}" rx="${big ? 9 : 7}" ry="${big ? 11 : 10}" fill="${C.pupil}"/>
    <circle cx="${cx + 4}" cy="${cy - 5}" r="${big ? 4.2 : 3.6}" fill="#fff"/>
    <circle cx="${cx - 4}" cy="${cy + 5}" r="1.7" fill="#fff"/>`;
  if (mood === "sad") {
    const dir = side === "L" ? 1 : -1;
    out += `<path d="M${cx - 12 * dir} ${cy - 22} L ${cx + 10 * dir} ${cy - 17}" stroke="${C.stripe}" stroke-width="4" stroke-linecap="round"/>`;
  }
  return out;
}

function face(mood) {
  let mouth;
  if (mood === "eat") {
    mouth = `<path d="M110 128 Q 120 142 130 128 Z" fill="#9c4f55" ${S(2.5)}/>`;
  } else if (mood === "sad" || mood === "hungry") {
    mouth = `<path d="M112 133 Q 120 127 128 133" fill="none" stroke="${C.line}" stroke-width="2.5" stroke-linecap="round"/>`;
  } else {
    mouth = `<path d="M120 124 q0 6 -7 7 M120 124 q0 6 7 7" fill="none" stroke="${C.line}" stroke-width="2.5" stroke-linecap="round"/>`;
  }
  const blush = mood === "happy" || mood === "eat"
    ? `<ellipse cx="84" cy="122" rx="9" ry="5" fill="${C.blush}" opacity=".45"/>
       <ellipse cx="156" cy="122" rx="9" ry="5" fill="${C.blush}" opacity=".45"/>`
    : "";
  const tear = mood === "sad"
    ? `<path d="M90 114 q-4 7 0 9 q4 -2 0 -9 Z" fill="#8fc8f0" stroke="#5a9cc8" stroke-width="1"/>`
    : "";
  return `
    ${eye(98, 100, mood, "L")}
    ${eye(142, 100, mood, "R")}
    ${blush}${tear}
    <path d="M113 115 L 127 115 L 120 123 Z" fill="${C.nose}" stroke="${C.line}" stroke-width="2" stroke-linejoin="round"/>
    ${mouth}
    <g stroke="#7b7168" stroke-width="1.6" stroke-linecap="round" opacity=".75">
      <path d="M97 124 L 62 118 M97 129 L 64 134"/>
      <path d="M143 124 L 178 118 M143 129 L 176 134"/>
    </g>`;
}

function zzz() {
  return `<g fill="${C.line}" font-family="system-ui, sans-serif" font-weight="800" opacity=".7">
    <text x="176" y="58" font-size="18">z</text>
    <text x="190" y="40" font-size="24">z</text>
    <text x="208" y="20" font-size="30">Z</text></g>`;
}

// ---- одяг: малюється поверх, координати прив'язані до голови/шиї ----
export const OUTFIT_SVG = {
  hat: {
    bow: `<g transform="translate(150 50) rotate(18)">
      <path d="M0 0 L -20 -12 L -20 12 Z M0 0 L 20 -12 L 20 12 Z" fill="#ff7aa2" ${S(2.5)}/>
      <circle r="6" fill="#ff4f86" ${S(2.5)}/></g>`,
    crown: `<path d="M94 50 L 92 24 L 106 36 L 120 18 L 134 36 L 148 24 L 146 50 Z" fill="#ffd34d" ${S(2.5)}/>
      <circle cx="120" cy="40" r="4" fill="#e8475f"/><circle cx="104" cy="44" r="3" fill="#4fb3ff"/><circle cx="136" cy="44" r="3" fill="#4fb3ff"/>`,
    beanie: `<path d="M80 62 C 82 26 158 26 160 62 Z" fill="#5aa0e6" ${S(2.5)}/>
      <rect x="76" y="56" width="88" height="14" rx="7" fill="#e9f2fb" ${S(2.5)}/>
      <circle cx="120" cy="24" r="9" fill="#e9f2fb" ${S(2.5)}/>`,
    party: `<path d="M104 52 L 122 4 L 140 52 Z" fill="#a98bff" ${S(2.5)}/>
      <path d="M110 36 L 134 40 M114 24 L 130 27" stroke="#ffe066" stroke-width="4"/>
      <circle cx="122" cy="4" r="6" fill="#ff7aa2" ${S(2)}/>`,
    flower: `<g transform="translate(78 58)">
      ${[0, 72, 144, 216, 288].map(a => `<ellipse rx="7" ry="11" transform="rotate(${a}) translate(0 -9)" fill="#ffb3c7" ${S(2)}/>`).join("")}
      <circle r="6" fill="#ffd34d" ${S(2)}/></g>`,
    cowboy: `<ellipse cx="120" cy="56" rx="64" ry="12" fill="#a8743f" ${S(2.5)}/>
      <path d="M90 56 C 90 18 150 18 150 56 Z" fill="#c08a52" ${S(2.5)}/>
      <path d="M91 46 H 149" stroke="#6b4423" stroke-width="5"/>`,
  },
  glasses: {
    round: `<g fill="rgba(255,255,255,.18)" ${S(3)}>
      <circle cx="98" cy="100" r="17"/><circle cx="142" cy="100" r="17"/>
      <path d="M115 98 Q 120 94 125 98 M81 98 L 66 94 M159 98 L 174 94" fill="none"/></g>`,
    sun: `<g ${S(3)}>
      <path d="M78 90 H 118 Q 118 116 98 116 Q 78 116 78 90 Z" fill="#1f2a38"/>
      <path d="M122 90 H 162 Q 162 116 142 116 Q 122 116 122 90 Z" fill="#1f2a38"/>
      <path d="M118 94 H 122 M78 92 L 64 88 M162 92 L 176 88" fill="none"/>
      <path d="M84 96 L 92 96" stroke="#fff" stroke-width="3" opacity=".6"/></g>`,
    heart: `<g ${S(2.5)} fill="#ff5c8a">
      <path d="M98 114 C 74 100 80 84 92 86 C 96 86 98 90 98 92 C 98 90 100 86 104 86 C 116 84 122 100 98 114 Z"/>
      <path d="M142 114 C 118 100 124 84 136 86 C 140 86 142 90 142 92 C 142 90 144 86 148 86 C 160 84 166 100 142 114 Z"/>
      <path d="M117 96 H 123 M80 94 L 66 90 M160 94 L 174 90" fill="none"/></g>`,
  },
  neck: {
    bell: `<path d="M86 150 Q 120 166 154 150" fill="none" stroke="#e8475f" stroke-width="8" stroke-linecap="round"/>
      <circle cx="120" cy="164" r="8" fill="#ffd34d" ${S(2.5)}/><path d="M116 167 H 124" stroke="${C.line}" stroke-width="2"/>`,
    bowtie: `<g transform="translate(120 160)">
      <path d="M0 0 L -18 -10 L -18 10 Z M0 0 L 18 -10 L 18 10 Z" fill="#2e5cb8" ${S(2.5)}/>
      <rect x="-5" y="-5" width="10" height="10" rx="3" fill="#24479a" ${S(2.5)}/></g>`,
    scarf: `<path d="M82 146 Q 120 172 158 146 L 160 160 Q 120 184 80 160 Z" fill="#e8475f" ${S(2.5)}/>
      <path d="M140 162 L 150 200 L 136 200 L 130 166 Z" fill="#e8475f" ${S(2.5)}/>
      <path d="M90 156 L 96 164 M104 162 L 108 170 M138 160 L 142 168" stroke="#fff" stroke-width="3" opacity=".7"/>`,
    heart_neck: `<path d="M88 150 Q 120 164 152 150" fill="none" stroke="#ff7aa2" stroke-width="6" stroke-linecap="round"/>
      <path d="M120 176 C 106 168 108 158 114 158 C 117 158 120 161 120 163 C 120 161 123 158 126 158 C 132 158 134 168 120 176 Z" fill="#ff4f86" ${S(2)}/>`,
  },
};

export function drawCat({ mood = "ok", outfit = {} } = {}) {
  const hat = OUTFIT_SVG.hat[outfit.hat] || "";
  const glasses = OUTFIT_SVG.glasses[outfit.glasses] || "";
  const neck = OUTFIT_SVG.neck[outfit.neck] || "";
  return `<svg viewBox="0 0 240 260" xmlns="http://www.w3.org/2000/svg" class="cat-svg" data-mood="${mood}">
    <ellipse cx="120" cy="252" rx="78" ry="8" fill="#000" opacity=".12"/>
    ${tail(mood)}
    <g class="cat-body">${body()}${neck}</g>
    <g class="cat-head">${ears()}${head()}${face(mood)}${glasses}${hat}</g>
    ${mood === "sleep" ? zzz() : ""}
  </svg>`;
}
