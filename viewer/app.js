const canvas = document.querySelector('#board');
const ctx = canvas.getContext('2d');

let frames = [];
let calls = [];
let idx = 0;
let subTick = 0;
let timer = null;
let runCfg = { chestA: [0, 10], chestB: [30, 10] };
let showTrails = false;
let showHeat = false;
let paperMode = false;
let liveMode = false;
let followLive = true;
let liveCompleted = false;
let ws = null;
let reconnectTimer = null;
let reconnectDelay = 1000;
let selectedAgent = null;
let agentSort = { key: 'id', dir: 1 };

const LOGICAL_W = 1360;
const LOGICAL_H = 740;
const REGROW_MAX = { coal: 2, copper: 2, iron: 3, gold: 4, diamond: 5 };

function syncCanvasResolution() {
  const dpr = Math.max(1, Math.min(2, window.devicePixelRatio || 1));
  const targetW = Math.round(LOGICAL_W * dpr);
  const targetH = Math.round(LOGICAL_H * dpr);
  if (canvas.width !== targetW || canvas.height !== targetH) {
    canvas.width = targetW;
    canvas.height = targetH;
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function makeSvgImg(svg) {
  const img = new Image();
  img.onload = () => {
    if (frames.length) draw(subTick);
  };
  img.src = 'data:image/svg+xml;utf8,' + encodeURIComponent(svg);
  return img;
}

function makePngImg(b64) {
  const img = new Image();
  img.onload = () => {
    if (frames.length) draw(subTick);
  };
  img.src = 'data:image/png;base64,' + b64;
  return img;
}

function makeOreBlockSvg(fleckMain, fleckHi) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="1" y="1" width="14" height="14" fill="#5b6370"/>
    <rect x="1" y="1" width="14" height="1" fill="#737c8c"/>
    <rect x="1" y="14" width="14" height="1" fill="#3f454f"/>
    <rect x="1" y="1" width="1" height="14" fill="#737c8c"/>
    <rect x="14" y="1" width="1" height="14" fill="#3f454f"/>
    <rect x="3" y="3" width="3" height="2" fill="${fleckMain}"/>
    <rect x="3" y="3" width="2" height="1" fill="${fleckHi}"/>
    <rect x="9" y="4" width="4" height="3" fill="${fleckMain}"/>
    <rect x="10" y="4" width="2" height="1" fill="${fleckHi}"/>
    <rect x="4" y="8" width="3" height="3" fill="${fleckMain}"/>
    <rect x="4" y="8" width="1" height="2" fill="${fleckHi}"/>
    <rect x="10" y="10" width="3" height="3" fill="${fleckMain}"/>
    <rect x="11" y="10" width="1" height="1" fill="${fleckHi}"/>
    <rect x="7" y="6" width="2" height="2" fill="#49505c"/>
  </svg>`;
}

function makeChestSvg(trimColor) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="2" y="3" width="12" height="11" fill="#8b5a2b"/>
    <rect x="2" y="3" width="12" height="4" fill="#a46c38"/>
    <rect x="2" y="6" width="12" height="1" fill="#5c3a1a"/>
    <rect x="2" y="3" width="12" height="1" fill="#c08448"/>
    <rect x="2" y="13" width="12" height="1" fill="#5c3a1a"/>
    <rect x="2" y="3" width="1" height="11" fill="#5c3a1a"/>
    <rect x="13" y="3" width="1" height="11" fill="#5c3a1a"/>
    <rect x="3" y="4" width="2" height="9" fill="${trimColor}"/>
    <rect x="11" y="4" width="2" height="9" fill="${trimColor}"/>
    <rect x="7" y="6" width="2" height="3" fill="#d4af37"/>
    <rect x="7" y="6" width="2" height="1" fill="#f3e5ab"/>
  </svg>`;
}

function makeHeartSvg(fill, highlight, outline) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 8" shape-rendering="crispEdges">
    <rect x="1" y="0" width="2" height="1" fill="${outline}"/>
    <rect x="6" y="0" width="2" height="1" fill="${outline}"/>
    <rect x="0" y="1" width="1" height="3" fill="${outline}"/>
    <rect x="8" y="1" width="1" height="3" fill="${outline}"/>
    <rect x="3" y="1" width="3" height="1" fill="${outline}"/>
    <rect x="1" y="4" width="1" height="1" fill="${outline}"/>
    <rect x="7" y="4" width="1" height="1" fill="${outline}"/>
    <rect x="2" y="5" width="1" height="1" fill="${outline}"/>
    <rect x="6" y="5" width="1" height="1" fill="${outline}"/>
    <rect x="3" y="6" width="1" height="1" fill="${outline}"/>
    <rect x="5" y="6" width="1" height="1" fill="${outline}"/>
    <rect x="4" y="7" width="1" height="1" fill="${outline}"/>
    <rect x="1" y="1" width="2" height="3" fill="${fill}"/>
    <rect x="6" y="1" width="2" height="3" fill="${fill}"/>
    <rect x="3" y="2" width="3" height="3" fill="${fill}"/>
    <rect x="2" y="4" width="5" height="1" fill="${fill}"/>
    <rect x="3" y="5" width="3" height="1" fill="${fill}"/>
    <rect x="4" y="6" width="1" height="1" fill="${fill}"/>
    <rect x="1" y="1" width="1" height="1" fill="${highlight}"/>
  </svg>`;
}

function makeStoneOreSvg(flecks) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="0" y="0" width="16" height="16" fill="#12151b"/>
    <rect x="1" y="1" width="14" height="14" fill="#788292"/>
    <rect x="1" y="1" width="14" height="1" fill="#a0abbd"/>
    <rect x="1" y="1" width="1" height="14" fill="#a0abbd"/>
    <rect x="1" y="14" width="14" height="1" fill="#4b525e"/>
    <rect x="14" y="1" width="1" height="14" fill="#4b525e"/>
    <rect x="3" y="2" width="3" height="1" fill="#636b78"/>
    <rect x="10" y="7" width="3" height="1" fill="#636b78"/>
    ${flecks}
  </svg>`;
}

function makeAgentSpriteSvg(primary, light, dark, visor) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="4" y="1" width="8" height="2" fill="${dark}"/>
    <rect x="5" y="1" width="6" height="1" fill="${light}"/>
    <rect x="3" y="3" width="10" height="2" fill="${primary}"/>
    <rect x="4" y="3" width="8" height="1" fill="${light}"/>
    <rect x="4" y="5" width="8" height="3" fill="#e2b494"/>
    <rect x="5" y="5" width="2" height="2" fill="${visor}"/>
    <rect x="9" y="5" width="2" height="2" fill="${visor}"/>
    <rect x="6" y="7" width="4" height="1" fill="#c28e70"/>
    <rect x="3" y="8" width="10" height="5" fill="${primary}"/>
    <rect x="2" y="8" width="2" height="4" fill="${dark}"/>
    <rect x="12" y="8" width="2" height="4" fill="${dark}"/>
    <rect x="5" y="8" width="6" height="1" fill="${light}"/>
    <rect x="4" y="11" width="8" height="1" fill="#1e293b"/>
    <rect x="7" y="11" width="2" height="1" fill="#eab308"/>
    <rect x="4" y="13" width="3" height="2" fill="#334155"/>
    <rect x="9" y="13" width="3" height="2" fill="#334155"/>
  </svg>`;
}

const SPRITES = {
  coal: makeSvgImg(makeStoneOreSvg(
    '<rect x="2" y="3" width="4" height="3" fill="#0d0f13"/><rect x="3" y="3" width="2" height="1" fill="#3a414d"/><rect x="9" y="2" width="4" height="4" fill="#0d0f13"/><rect x="10" y="3" width="2" height="1" fill="#3a414d"/><rect x="5" y="8" width="4" height="3" fill="#0d0f13"/><rect x="6" y="8" width="2" height="1" fill="#3a414d"/><rect x="10" y="11" width="4" height="3" fill="#0d0f13"/><rect x="2" y="11" width="3" height="3" fill="#0d0f13"/>'
  )),
  iron: makeSvgImg(makeStoneOreSvg(
    '<rect x="3" y="3" width="4" height="2" fill="#e2b494"/><rect x="4" y="3" width="2" height="1" fill="#fff0e3"/><rect x="10" y="4" width="3" height="2" fill="#e2b494"/><rect x="11" y="4" width="1" height="1" fill="#fff0e3"/><rect x="2" y="8" width="3" height="2" fill="#e2b494"/><rect x="7" y="7" width="4" height="2" fill="#e2b494"/><rect x="8" y="7" width="2" height="1" fill="#fff0e3"/><rect x="4" y="11" width="4" height="2" fill="#e2b494"/><rect x="10" y="11" width="3" height="2" fill="#e2b494"/><rect x="11" y="11" width="1" height="1" fill="#fff0e3"/>'
  )),
  copper: makeSvgImg(makeStoneOreSvg(
    '<rect x="2" y="3" width="3" height="2" fill="#ea6a28"/><rect x="4" y="2" width="2" height="2" fill="#2dd4bf"/><rect x="9" y="3" width="4" height="2" fill="#ea6a28"/><rect x="10" y="3" width="2" height="1" fill="#fed7aa"/><rect x="4" y="7" width="4" height="2" fill="#ea6a28"/><rect x="7" y="6" width="2" height="2" fill="#2dd4bf"/><rect x="10" y="8" width="3" height="3" fill="#ea6a28"/><rect x="2" y="11" width="4" height="2" fill="#ea6a28"/><rect x="5" y="12" width="2" height="1" fill="#2dd4bf"/><rect x="9" y="12" width="3" height="2" fill="#fb923c"/>'
  )),
  gold: makeSvgImg(makeStoneOreSvg(
    '<rect x="3" y="2" width="2" height="2" fill="#facc15"/><rect x="3" y="2" width="1" height="1" fill="#fef9c3"/><rect x="9" y="3" width="2" height="2" fill="#facc15"/><rect x="12" y="5" width="2" height="2" fill="#fde047"/><rect x="5" y="6" width="2" height="2" fill="#facc15"/><rect x="5" y="6" width="1" height="1" fill="#fef9c3"/><rect x="2" y="9" width="2" height="2" fill="#facc15"/><rect x="8" y="8" width="2" height="2" fill="#fde047"/><rect x="11" y="10" width="2" height="2" fill="#facc15"/><rect x="5" y="12" width="2" height="2" fill="#facc15"/><rect x="9" y="12" width="2" height="2" fill="#fef9c3"/>'
  )),
  diamond: makeSvgImg(makeStoneOreSvg(
    '<rect x="3" y="2" width="2" height="2" fill="#06b6d4"/><rect x="4" y="3" width="2" height="2" fill="#67e8f9"/><rect x="4" y="3" width="1" height="1" fill="#ecfeff"/><rect x="10" y="3" width="2" height="2" fill="#06b6d4"/><rect x="11" y="2" width="1" height="2" fill="#a5f3fc"/><rect x="2" y="8" width="2" height="2" fill="#67e8f9"/><rect x="3" y="9" width="2" height="2" fill="#06b6d4"/><rect x="8" y="7" width="2" height="2" fill="#06b6d4"/><rect x="9" y="8" width="2" height="2" fill="#a5f3fc"/><rect x="11" y="11" width="2" height="2" fill="#06b6d4"/><rect x="5" y="12" width="2" height="2" fill="#67e8f9"/>'
  )),
  chestA: makeSvgImg(makeChestSvg('#3b82f6')),
  chestB: makeSvgImg(makeChestSvg('#ef4444')),
  agentA: makeSvgImg(makeAgentSpriteSvg('#2563eb', '#60a5fa', '#1e3a8a', '#0f172a')),
  agentB: makeSvgImg(makeAgentSpriteSvg('#dc2626', '#f87171', '#7f1d1d', '#0f172a')),
  heartFull: makeSvgImg(makeHeartSvg('#ef4444', '#fca5a5', '#1e0b0e')),
  heartEmpty: makeSvgImg(makeHeartSvg('#2a303c', '#363d4d', '#111419')),
  pickaxe: makeSvgImg(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="5" y="1" width="6" height="2" fill="#38bdf8"/>
    <rect x="3" y="2" width="2" height="2" fill="#0ea5e9"/>
    <rect x="11" y="2" width="2" height="2" fill="#0ea5e9"/>
    <rect x="6" y="1" width="4" height="1" fill="#bae6fd"/>
    <rect x="7" y="3" width="2" height="11" fill="#8b5a2b"/>
    <rect x="7" y="3" width="1" height="11" fill="#b07d4b"/>
  </svg>`),
  sword: makeSvgImg(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">
    <rect x="7" y="1" width="2" height="8" fill="#cbd5e1"/>
    <rect x="7" y="1" width="1" height="8" fill="#f8fafc"/>
    <rect x="4" y="9" width="8" height="2" fill="#eab308"/>
    <rect x="7" y="11" width="2" height="3" fill="#8b5a2b"/>
    <rect x="6" y="14" width="4" height="1" fill="#eab308"/>
  </svg>`),
};

const DARK_PALETTE = {
  marginBg: '#1b1f24',
  axisText: '#8b92a0',
  homeA: '#3f4752',
  homeATiles: ['#3f4752', '#434b56', '#3c444e', '#464e5a'],
  homeB: '#4a3d41',
  homeBTiles: ['#4a3d41', '#4f4145', '#46393d', '#524448'],
  centralOpen: '#33383f',
  centralOpenTiles: ['#33383f', '#363b42', '#30353b', '#393f46'],
  centralClosed: '#2e3238',
  centralClosedTiles: ['#2e3238', '#31363d', '#2b2f35', '#343940'],
  crackDark: 'rgba(12, 14, 18, 0.22)',
  speckLight: 'rgba(226, 232, 240, 0.06)',
  gridLine: 'rgba(15, 17, 21, 0.14)',
  fenceWood: '#8c6239',
  fenceWoodTop: '#b07d4b',
  fenceWoodEdge: '#4f361e',
  centralOpenStroke: '#34d399',
  centralWarnStroke: '#eab308',
  centralClosedStroke: '#64748b',
  pillBg: '#1e222a',
  pillText: '#e6e8ec',
  teamA: '#3b82f6',
  teamABorder: '#1d4ed8',
  teamB: '#ef4444',
  teamBBorder: '#b91c1c',
  bagFill: '#eab308',
};

const PAPER_PALETTE = {
  marginBg: '#e9ecef',
  axisText: '#475569',
  homeA: '#e1e7ef',
  homeATiles: ['#e1e7ef', '#dde4ed', '#e5ebf2', '#d9e0ea'],
  homeB: '#efe1e3',
  homeBTiles: ['#efe1e3', '#ebdadd', '#f2e5e7', '#e7d5d8'],
  centralOpen: '#dfe5ea',
  centralOpenTiles: ['#dfe5ea', '#dce2e7', '#e3e8ed', '#d8dee4'],
  centralClosed: '#d8dde3',
  centralClosedTiles: ['#d8dde3', '#d4d9e0', '#dce1e7', '#d0d6dd'],
  crackDark: 'rgba(30, 41, 59, 0.1)',
  speckLight: 'rgba(255, 255, 255, 0.25)',
  gridLine: 'rgba(30, 41, 59, 0.08)',
  fenceWood: '#8c6239',
  fenceWoodTop: '#b07d4b',
  fenceWoodEdge: '#3b2816',
  centralOpenStroke: '#15803d',
  centralWarnStroke: '#b45309',
  centralClosedStroke: '#64748b',
  pillBg: '#ffffff',
  pillText: '#0f172a',
  teamA: '#2563eb',
  teamABorder: '#1e3a8a',
  teamB: '#dc2626',
  teamBBorder: '#7f1d1d',
  bagFill: '#d97706',
};

const parse = async (f) =>
  f ? (await f.text()).trim().split(/\r?\n/).filter(Boolean).map((x) => JSON.parse(x)) : [];

const lerp = (a, b, t) => a + (b - a) * t;
const easeInOut = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

function drawPillBadge(cx, y, text, borderCol, textCol, pal) {
  ctx.save();
  ctx.font = '600 11px "JetBrains Mono", monospace';
  const tw = ctx.measureText(text).width;
  const w = tw + 18;
  const h = 22;
  const x = cx - w / 2;
  ctx.fillStyle = pal.pillBg;
  ctx.strokeStyle = borderCol;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, 4);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = textCol;
  ctx.textAlign = 'center';
  ctx.fillText(text, cx, y + 15);
  ctx.restore();
}

function drawChestAlcove(baseX, cy, dir, fill, border, pal) {
  const reach = 56;
  const hOuter = 50;
  const hInner = 76;
  ctx.save();
  ctx.fillStyle = fill;
  ctx.strokeStyle = border;
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(baseX, cy - hInner);
  ctx.lineTo(baseX + dir * (reach * 0.55), cy - hInner);
  ctx.lineTo(baseX + dir * reach, cy - hOuter);
  ctx.lineTo(baseX + dir * reach, cy + hOuter);
  ctx.lineTo(baseX + dir * (reach * 0.55), cy + hInner);
  ctx.lineTo(baseX, cy + hInner);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = pal.axisText;
  ctx.font = '600 9px "JetBrains Mono", monospace';
  ctx.textAlign = 'center';
  ctx.fillText('CHEST', baseX + dir * (reach * 0.54), cy + hOuter + 14);
  ctx.restore();
}

function drawGateConnector(xLeft, cy, gapW, ch, open, warn, pal) {
  const gh = ch * 3;
  const gy = cy - gh / 2;
  ctx.save();
  ctx.fillStyle = open ? pal.fenceWoodTop : pal.fenceWood;
  ctx.fillRect(xLeft, gy, gapW, gh);

  ctx.strokeStyle = pal.fenceWoodEdge;
  ctx.lineWidth = 1;
  for (let p = 1; p < 4; p++) {
    const px = xLeft + (gapW * p) / 4;
    ctx.beginPath();
    ctx.moveTo(px, gy);
    ctx.lineTo(px, gy + gh);
    ctx.stroke();
  }

  ctx.strokeStyle = warn ? pal.centralWarnStroke : open ? pal.centralOpenStroke : pal.centralClosedStroke;
  ctx.lineWidth = 2.5;
  ctx.strokeRect(xLeft, gy, gapW, gh);
  ctx.restore();
}

function drawFenceBoundary(xLeft, gapW, MT, ch, open, warn, pal) {
  ctx.save();
  for (const xLine of [xLeft, xLeft + gapW]) {
    for (const [startRow, endRow] of [
      [2, 9],
      [12, 19],
    ]) {
      const y0 = MT + startRow * ch;
      const h = (endRow - startRow) * ch;
      ctx.fillStyle = pal.fenceWoodEdge;
      ctx.fillRect(xLine - 2, y0, 4, h);
      ctx.fillStyle = pal.fenceWood;
      ctx.fillRect(xLine - 1, y0, 2, h);
      for (let row = startRow; row <= endRow; row++) {
        const py = MT + row * ch;
        ctx.fillStyle = pal.fenceWoodEdge;
        ctx.fillRect(xLine - 4, py - 4, 8, 8);
        ctx.fillStyle = pal.fenceWood;
        ctx.fillRect(xLine - 3, py - 3, 6, 6);
        ctx.fillStyle = pal.fenceWoodTop;
        ctx.fillRect(xLine - 2, py - 2, 4, 2);
      }
    }
  }
  drawGateConnector(xLeft, MT + 10.5 * ch, gapW, ch, open, warn, pal);
  ctx.restore();
}

function tileHash(x, y) {
  let h = (x * 73856093) ^ (y * 19349663);
  h = ((h >>> 16) ^ h) * 0x45d9f3b;
  return ((h >>> 16) ^ h) >>> 0;
}

function drawStoneTile(px, py, cw, ch, x, y, shades, pal) {
  const h = tileHash(x, y);
  ctx.fillStyle = shades[h % shades.length];
  ctx.fillRect(px, py, cw + 0.5, ch + 0.5);

  const kind = (h >>> 4) % 10;
  if (kind === 0) {
    ctx.fillStyle = pal.crackDark;
    const cx = px + 4 + ((h >>> 8) % Math.max(4, Math.floor(cw - 12)));
    const cy = py + 4 + ((h >>> 12) % Math.max(4, Math.floor(ch - 10)));
    ctx.fillRect(cx, cy, 4, 1);
    ctx.fillRect(cx + 3, cy + 1, 3, 1);
  } else if (kind === 1) {
    ctx.fillStyle = pal.crackDark;
    const cx = px + 5 + ((h >>> 9) % Math.max(4, Math.floor(cw - 12)));
    const cy = py + 5 + ((h >>> 13) % Math.max(4, Math.floor(ch - 12)));
    ctx.fillRect(cx, cy, 1, 4);
    ctx.fillRect(cx + 1, cy + 3, 2, 1);
  } else if (kind === 2 || kind === 3) {
    ctx.fillStyle = pal.speckLight;
    const sx = px + 3 + ((h >>> 10) % Math.max(4, Math.floor(cw - 8)));
    const sy = py + 3 + ((h >>> 14) % Math.max(4, Math.floor(ch - 8)));
    ctx.fillRect(sx, sy, 2, 2);
  } else if (kind === 4) {
    ctx.fillStyle = pal.crackDark;
    const sx = px + 4 + ((h >>> 11) % Math.max(4, Math.floor(cw - 8)));
    const sy = py + 4 + ((h >>> 15) % Math.max(4, Math.floor(ch - 8)));
    ctx.fillRect(sx, sy, 2, 2);
  }
}

function drawBoard(alpha = 0) {
  if (!frames.length) return;
  syncCanvasResolution();
  idx = Math.max(0, Math.min(idx, frames.length - 1));
  const f = frames[idx];
  const nextF = frames[Math.min(idx + 1, frames.length - 1)];
  const tSmooth = easeInOut(Math.max(0, Math.min(1, alpha)));
  const pal = paperMode ? PAPER_PALETTE : DARK_PALETTE;

  const W = LOGICAL_W;
  const H = LOGICAL_H;
  const ML = 66;
  const MT = 28;
  const MR = 66;
  const MB = 12;
  const GAP = 20;
  const GW = W - ML - MR - 2 * GAP;
  const GH = H - MT - MB;
  const cw = GW / 31;
  const ch = GH / 21;
  const HOME_TOP = 2;
  const HOME_BOT = 19;
  const homeY = MT + HOME_TOP * ch;
  const homeH = (HOME_BOT - HOME_TOP) * ch;
  const tileX = (gx) => ML + gx * cw + (gx >= 21 ? 2 * GAP : gx >= 10 ? GAP : 0);

  ctx.fillStyle = pal.marginBg;
  ctx.fillRect(0, 0, W, H);

  drawChestAlcove(ML, MT + 10.5 * ch, -1, pal.homeA, pal.teamABorder, pal);
  drawChestAlcove(ML + GW + 2 * GAP, MT + 10.5 * ch, 1, pal.homeB, pal.teamBBorder, pal);

  for (let x = 0; x < 31; x++) {
    const px = tileX(x);
    const isHome = x <= 9 || x >= 21;
    const yStart = isHome ? HOME_TOP : 0;
    const yEnd = isHome ? HOME_BOT : 21;
    const shades = x <= 9
      ? pal.homeATiles
      : x >= 21
        ? pal.homeBTiles
        : f.zone_open
          ? pal.centralOpenTiles
          : pal.centralClosedTiles;
    for (let y = yStart; y < yEnd; y++) {
      drawStoneTile(px, MT + y * ch, cw, ch, x, y, shades, pal);
    }
  }

  ctx.strokeStyle = pal.gridLine;
  ctx.lineWidth = 1;
  for (const [xStart, xEnd, xOff, yStart, yEnd] of [
    [0, 10, 0, HOME_TOP, HOME_BOT],
    [10, 21, GAP, 0, 21],
    [21, 31, 2 * GAP, HOME_TOP, HOME_BOT],
  ]) {
    for (let x = xStart; x <= xEnd; x++) {
      const px = ML + x * cw + xOff;
      ctx.beginPath();
      ctx.moveTo(px, MT + yStart * ch);
      ctx.lineTo(px, MT + yEnd * ch);
      ctx.stroke();
    }
    for (let y = yStart; y <= yEnd; y++) {
      const py = MT + y * ch;
      ctx.beginPath();
      ctx.moveTo(ML + xStart * cw + xOff, py);
      ctx.lineTo(ML + xEnd * cw + xOff, py);
      ctx.stroke();
    }
  }

  ctx.save();
  ctx.strokeStyle = pal.teamABorder;
  ctx.lineWidth = 2;
  ctx.strokeRect(ML, homeY, cw * 10, homeH);
  ctx.strokeStyle = pal.teamBBorder;
  ctx.strokeRect(ML + cw * 21 + 2 * GAP, homeY, cw * 10, homeH);
  ctx.strokeStyle = f.warning ? pal.centralWarnStroke : f.zone_open ? pal.centralOpenStroke : pal.centralClosedStroke;
  ctx.strokeRect(ML + cw * 10 + GAP, MT, cw * 11, GH);
  ctx.restore();

  ctx.fillStyle = pal.axisText;
  ctx.font = '500 10px "JetBrains Mono", monospace';
  ctx.textAlign = 'center';
  for (let x = 0; x <= 30; x += 5) {
    ctx.fillText(String(x), tileX(x) + 0.5 * cw, MT - 9);
  }
  ctx.textAlign = 'right';
  for (let y = 0; y <= 20; y += 5) {
    ctx.fillText(String(y), y === 10 ? ML - 62 : ML - 8, MT + (y + 0.5) * ch + 3);
  }
  ctx.textAlign = 'left';

  drawFenceBoundary(ML + cw * 10, GAP, MT, ch, f.zone_open, f.warning, pal);
  drawFenceBoundary(ML + cw * 21 + GAP, GAP, MT, ch, f.zone_open, f.warning, pal);

  const zStroke = f.warning
    ? pal.centralWarnStroke
    : f.zone_open
      ? pal.centralOpenStroke
      : pal.centralClosedStroke;

  drawPillBadge(ML + cw * 5, homeY + 6, 'TEAM A HOME · SAFE', pal.teamA, pal.pillText, pal);
  const zText = f.warning
    ? `CLOSING IN ${f.zone_changes_in}s`
    : f.zone_open
      ? `CENTRAL OPEN · ${f.zone_changes_in}s`
      : `CENTRAL CLOSED · ${f.zone_changes_in}s`;
  drawPillBadge(ML + cw * 15.5 + GAP, MT + 8, zText, zStroke, pal.pillText, pal);
  drawPillBadge(ML + cw * 26 + 2 * GAP, homeY + 6, 'TEAM B HOME · SAFE', pal.teamB, pal.pillText, pal);

  if (showHeat) {
    const heat = new Map();
    for (let k = 0; k <= idx; k++) {
      for (const a of frames[k].agents || []) {
        if (a.alive && a.x >= 10 && a.x <= 20) {
          const key = `${a.x},${a.y}`;
          heat.set(key, (heat.get(key) || 0) + 1);
        }
      }
    }
    for (const [key, n] of heat) {
      const [hx, hy] = key.split(',').map(Number);
      ctx.fillStyle = `rgba(234, 88, 12, ${Math.min(0.5, (n / (idx + 1)) * 4)})`;
      ctx.fillRect(tileX(hx) + 1, MT + hy * ch + 1, cw - 2, ch - 2);
    }
  }

  if (showTrails) {
    const byId = new Map();
    for (let k = Math.max(0, idx - 12); k <= idx; k++) {
      for (const a of frames[k].agents || []) {
        if (!a.alive) continue;
        if (!byId.has(a.id)) byId.set(a.id, []);
        byId.get(a.id).push({ x: tileX(a.x) + 0.5 * cw, y: MT + (a.y + 0.5) * ch });
      }
    }
    for (const [id, pts] of byId) {
      if (pts.length < 2) continue;
      ctx.strokeStyle = id[0] === 'A' ? pal.teamA : pal.teamB;
      ctx.globalAlpha = 0.5;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }

  const chestA = runCfg.chestA || [0, 10];
  const chestB = runCfg.chestB || [30, 10];
  for (const [cx, cy, col, sprite] of [
    [chestA[0], chestA[1], pal.teamA, SPRITES.chestA],
    [chestB[0], chestB[1], pal.teamB, SPRITES.chestB],
  ]) {
    const minX = Math.max(0, cx - 1);
    const maxX = Math.min(30, cx + 1);
    const minY = Math.max(0, cy - 1);
    const maxY = Math.min(20, cy + 1);
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = col;
    ctx.globalAlpha = 0.45;
    ctx.lineWidth = 1.2;
    ctx.strokeRect(
      tileX(minX) + 2,
      MT + minY * ch + 2,
      (maxX - minX + 1) * cw - 4,
      (maxY - minY + 1) * ch - 4
    );
    ctx.restore();

    const size = Math.min(cw, ch) * 0.96;
    const alcoveCenterX = cx < 15 ? ML - 28 : ML + GW + 2 * GAP + 28;
    const alcoveCenterY = MT + 10.5 * ch;
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    if (sprite.complete) {
      ctx.drawImage(sprite, alcoveCenterX - size / 2, alcoveCenterY - size / 2, size, size);
    }
    ctx.restore();
  }

  const veinOccupant = new Map();
  for (const a of f.agents || []) {
    if (a.alive) veinOccupant.set(`${a.x},${a.y}`, a);
  }

  for (const v of f.veins || []) {
    const occ = veinOccupant.get(`${v.x},${v.y}`);
    const cx = tileX(v.x) + 0.5 * cw + (occ ? (occ.id[0] === 'A' ? cw * 0.2 : -cw * 0.2) : 0);
    const cy = MT + (v.y + 0.5) * ch;
    const size = Math.min(cw, ch) * (occ ? 0.54 : 0.88);
    const sprite = SPRITES[v.res];
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    if (v.ready) {
      if (sprite && sprite.complete) {
        ctx.drawImage(sprite, cx - size / 2, cy - size / 2, size, size);
      }
    } else {
      ctx.globalAlpha = 0.35;
      if (sprite && sprite.complete) {
        ctx.drawImage(sprite, cx - size / 2, cy - size / 2, size, size);
      }
      ctx.globalAlpha = 1;
      const maxR = REGROW_MAX[v.res] || 5;
      const rem = Math.max(0, (v.ready_in || 0) - tSmooth);
      const frac = Math.max(0, Math.min(1, 1 - rem / maxR));
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(cx, cy, size * 0.46, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = pal.centralOpenStroke;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(cx, cy, size * 0.46, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * frac);
      ctx.stroke();

      const timerTxt = `${Math.max(1, Math.ceil(v.ready_in || 0))}s`;
      ctx.fillStyle = pal.pillBg;
      ctx.strokeStyle = pal.centralWarnStroke;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(cx - 11, cy - size / 2 - 13, 22, 13, 3);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = pal.pillText;
      ctx.font = '700 9px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.fillText(timerTxt, cx, cy - size / 2 - 3.5);
    }
    ctx.restore();
  }

  for (const d of f.dropped || []) {
    const dx = tileX(d.x) + 0.5 * cw;
    const dy = MT + (d.y + 0.5) * ch;
    const entries = Object.entries(d.items || {}).filter(([, c]) => c > 0);
    if (!entries.length) continue;
    const total = entries.reduce((n, [, c]) => n + c, 0);
    const sz = Math.min(cw, ch) * (entries.length === 1 ? 0.56 : 0.42);
    ctx.save();
    ctx.imageSmoothingEnabled = false;
    entries.slice(0, 3).forEach(([res], i) => {
      const sp = SPRITES[res];
      if (!sp || !sp.complete) return;
      const ox = entries.length === 1 ? 0 : (i - (Math.min(entries.length, 3) - 1) / 2) * (sz * 0.65);
      ctx.drawImage(sp, dx + ox - sz / 2, dy - sz / 2 + 2, sz, sz);
    });
    if (total > 1) {
      ctx.fillStyle = pal.pillBg;
      ctx.strokeStyle = pal.bagFill;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.roundRect(dx + sz * 0.25 - 6, dy - sz * 0.5 - 4, 13, 11, 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = pal.bagFill;
      ctx.font = '700 8px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.fillText(String(total), dx + sz * 0.25 + 0.5, dy - sz * 0.5 + 4);
    }
    ctx.restore();
  }

  const nextAgents = new Map((nextF.agents || []).map((a) => [a.id, a]));
  const interpPos = new Map();
  const miningSet = new Set();

  for (const a of f.agents || []) {
    const na = nextAgents.get(a.id);
    const useInterp = na && a.alive && na.alive && Math.abs(na.x - a.x) + Math.abs(na.y - a.y) <= 1;
    const gx = useInterp ? lerp(tileX(a.x), tileX(na.x), tSmooth) : tileX(a.x);
    const gy = useInterp ? lerp(a.y, na.y, tSmooth) : a.y;
    const onVein = (f.veins || []).some((v) => v.x === a.x && v.y === a.y);
    const onReadyVein = (f.veins || []).some((v) => v.ready && v.x === a.x && v.y === a.y);
    const isMining = a.alive && onReadyVein && a.cmd?.command === 'mine';
    if (isMining) miningSet.add(a.id);
    const sideBySide = a.alive && onVein && (!na || (na.x === a.x && na.y === a.y)) ? (a.id[0] === 'A' ? -cw * 0.2 : cw * 0.2) : 0;
    interpPos.set(a.id, { x: gx + 0.5 * cw + sideBySide, y: MT + (gy + 0.5) * ch, onVein: sideBySide !== 0 });
  }

  for (const e of f.events || []) {
    if (e.type === 'attack') {
      const p1 = interpPos.get(e.agent);
      const p2 = interpPos.get(e.target);
      if (p1 && p2) {
        ctx.save();
        ctx.imageSmoothingEnabled = false;
        const swing = Math.sin(tSmooth * Math.PI);
        const mx = lerp(p1.x, p2.x, 0.55);
        const my = lerp(p1.y, p2.y, 0.55);
        const ang = Math.atan2(p2.y - p1.y, p2.x - p1.x) + (swing - 0.5) * 1.1;
        ctx.translate(mx, my);
        ctx.rotate(ang);
        if (SPRITES.sword.complete) {
          ctx.drawImage(SPRITES.sword, -10, -10, 20, 20);
        }
        ctx.restore();
      }
    }
    if (e.type === 'hit' || e.type === 'death') {
      const p = interpPos.get(e.agent);
      if (p) {
        ctx.save();
        ctx.strokeStyle = e.type === 'death' ? pal.pillText : pal.teamB;
        ctx.lineWidth = 2.5;
        ctx.strokeRect(p.x - cw * 0.42, p.y - ch * 0.42, cw * 0.84, ch * 0.84);
        if (e.type === 'death' && SPRITES.sword.complete) {
          ctx.imageSmoothingEnabled = false;
          ctx.translate(p.x, p.y - 6);
          ctx.rotate(0.75);
          ctx.drawImage(SPRITES.sword, -10, -10, 20, 20);
        }
        ctx.restore();
      }
    }
    if (e.type === 'deposit') {
      const p = interpPos.get(e.agent);
      if (p) {
        const points = Object.entries(e.items || {}).reduce(
          (n, [r, c]) => n + c * (runCfg.points?.[r] || 0),
          0
        );
        ctx.save();
        ctx.fillStyle = pal.bagFill;
        ctx.font = '700 12px "JetBrains Mono", monospace';
        ctx.textAlign = 'center';
        ctx.fillText(`+${points}`, p.x, p.y - ch * (0.62 + 0.25 * tSmooth));
        ctx.restore();
      }
    }
  }

  const pickSwing = timer ? Math.sin(tSmooth * Math.PI * 4) * 0.7 : 0.25;

  for (const a of f.agents || []) {
    const pos = interpPos.get(a.id) || { x: tileX(a.x) + 0.5 * cw, y: MT + (a.y + 0.5) * ch, onVein: false };
    const { x, y } = pos;
    const isA = a.id[0] === 'A';
    const border = isA ? pal.teamABorder : pal.teamBBorder;
    const sprite = isA ? SPRITES.agentA : SPRITES.agentB;
    const side = Math.min(cw, ch) * (pos.onVein ? 0.62 : 0.92);

    ctx.save();
    ctx.globalAlpha = a.alive ? 1 : 0.35;
    ctx.imageSmoothingEnabled = false;

    if (sprite.complete) {
      ctx.drawImage(sprite, x - side / 2, y - side / 2, side, side);
    }

    ctx.fillStyle = pal.pillBg;
    ctx.strokeStyle = border;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(x - 10, y + side / 2 - 7, 20, 11, 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = pal.pillText;
    ctx.font = '700 8.5px "JetBrains Mono", monospace';
    ctx.textAlign = 'center';
    ctx.fillText(a.id, x, y + side / 2 + 1.5);

    if (a.alive && miningSet.has(a.id) && SPRITES.pickaxe.complete) {
      ctx.save();
      ctx.imageSmoothingEnabled = false;
      const dir = isA ? 1 : -1;
      ctx.translate(x + dir * (side * 0.38), y + 4);
      ctx.rotate(dir * (0.35 + pickSwing));
      ctx.drawImage(SPRITES.pickaxe, -10, -18, 20, 20);
      ctx.restore();
    }

    if (!a.alive) {
      ctx.strokeStyle = pal.pillText;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x - 7, y - 7);
      ctx.lineTo(x + 7, y + 7);
      ctx.moveTo(x + 7, y - 7);
      ctx.lineTo(x - 7, y + 7);
      ctx.stroke();
      ctx.fillStyle = pal.bagFill;
      ctx.font = '700 10px "JetBrains Mono", monospace';
      ctx.fillText(`${a.respawn_in}s`, x, y - side * 0.65);
    } else {
      ctx.imageSmoothingEnabled = false;
      for (let h = 0; h < 3; h++) {
        const hs = h < a.hp ? SPRITES.heartFull : SPRITES.heartEmpty;
        if (hs.complete) {
          ctx.drawImage(hs, x - 13 + h * 9, y - side / 2 - 10, 8, 7);
        }
      }
      const carry = Object.values(a.inv || {}).reduce((n, v) => n + v, 0);
      if (carry > 0) {
        ctx.fillStyle = pal.bagFill;
        ctx.fillRect(x + side / 2 - 6, y - side / 2 - 2, 8, 8);
        ctx.fillStyle = '#0f172a';
        ctx.font = '700 7.5px "JetBrains Mono", monospace';
        ctx.fillText(String(carry), x + side / 2 - 2, y - side / 2 + 5);
      }
    }

    ctx.restore();
  }
}

function renderTickMarks() {
  const host = document.querySelector('#tickMarks');
  if (!host || frames.length < 2) return;
  const total = frames.length - 1;
  const html = [];
  for (let k = 1; k < frames.length; k++) {
    const pct = ((k / total) * 100).toFixed(2);
    if (frames[k].zone_open&&!frames[k-1].zone_open) {
      html.push(`<span class="tick-mark zone" style="left:${pct}%" title="Zone open t=${frames[k].t}s"></span>`);
    }
    const evs = frames[k].events || [];
    if (evs.some((e) => e.type === 'death')) {
      html.push(`<span class="tick-mark death" style="left:${pct}%" title="Death t=${frames[k].t}s"></span>`);
    } else if (evs.some((e) => e.type === 'deposit')) {
      html.push(`<span class="tick-mark deposit" style="left:${pct}%" title="Deposit t=${frames[k].t}s"></span>`);
    }
  }
  host.innerHTML = html.join('');
}

function updateSidebar() {
  if (!frames.length) return;
  const f = frames[idx];
  document.querySelector('#clock').textContent = `${String(f.t).padStart(3, '0')} s`;
  document.querySelector('#time').value = idx;

  const pVal = runCfg.penalty ?? '?';
  const zState = f.warning ? `CLOSING ${f.zone_changes_in}s` : f.zone_open ? `OPEN · ${f.zone_changes_in}s` : `CLOSED · ${f.zone_changes_in}s`;
  const renderTeamPanel = (teamKey, label, cls, s) => `
    <div class="score-panel ${cls}">
      <div class="score-panel-head">
        <span class="score-team-tag ${teamKey === 'A' ? 'a' : 'b'}">${label}</span>
        <span class="score-current">${s.net}</span>
      </div>
      <div class="score-stats">
        <div class="stat-box"><div class="stat-label">Gross</div><div class="stat-val">${s.gross}</div></div>
        <div class="stat-box"><div class="stat-label">Deaths</div><div class="stat-val">${s.deaths}</div></div>
        <div class="stat-box"><div class="stat-label">Net</div><div class="stat-val">${s.net}</div></div>
      </div>
    </div>`;
  document.querySelector('#score').innerHTML = `
    <div class="panel-head">
      <span>Team Scoreboard</span>
      <span class="score-head-meta">
        <span class="penalty-badge">Penalty P = ${pVal}</span>
        <span class="zone-pill">Central: ${zState} · t = ${f.t}s</span>
      </span>
    </div>
    <div class="score-grid-2">
      ${renderTeamPanel('A', 'Team A', 'team-a', f.scores.A)}
      ${renderTeamPanel('B', 'Team B', 'team-b', f.scores.B)}
    </div>`;

  const activeFilter = document.querySelector('#agentFilter').value;
  const highlighted = selectedAgent || (activeFilter !== 'all' ? activeFilter : null);
  const formatCmd = (cmdObj) => {
    if (!cmdObj || !cmdObj.command) return 'wait';
    if (cmdObj.command === 'move' && typeof cmdObj.x === 'number') return `move (${cmdObj.x},${cmdObj.y})`;
    if (cmdObj.command === 'attack' && cmdObj.target) return `attack ${cmdObj.target}`;
    return cmdObj.command;
  };
  const segBlocks = (val, max, cls) =>
    `<span class="seg-bar">${Array.from({ length: max }, (_, i) => `<i class="seg ${i < val ? cls : ''}"></i>`).join('')}</span>`;
  const sortedAgents = [...(f.agents || [])].sort((a, b) => {
    const k = agentSort.key;
    let va = a.id;
    let vb = b.id;
    if (k === 'team') {
      va = a.id[0];
      vb = b.id[0];
    } else if (k === 'hp') {
      va = a.hp;
      vb = b.hp;
    } else if (k === 'inv') {
      va = Object.values(a.inv || {}).reduce((x, y) => x + y, 0);
      vb = Object.values(b.inv || {}).reduce((x, y) => x + y, 0);
    }
    return va < vb ? -agentSort.dir : va > vb ? agentSort.dir : 0;
  });
  const renderAgentRow = (a) => {
    const carry = Object.values(a.inv || {}).reduce((x, y) => x + y, 0);
    const isA = a.id[0] === 'A';
    const cls = isA ? 'a' : 'b';
    const statusTxt = a.alive ? 'Alive' : (a.respawn_in > 0 ? `Respawn ${a.respawn_in}s` : 'Dead');
    const actionTxt = a.alive ? formatCmd(a.cmd) : `respawn ${a.respawn_in}s`;
    const isSel = highlighted === a.id ? 'selected' : '';
    return `<tr class="agent-row-tr ${a.alive ? '' : 'dead'} ${isSel}" data-agent="${a.id}">
      <td><span class="ag-id ${cls}">${a.id}</span></td>
      <td>${isA ? 'Team A' : 'Team B'}</td>
      <td><span class="status-inline"><i class="status-dot ${a.alive ? 'alive' : 'dead'}"></i>${statusTxt}</span></td>
      <td><span class="ag-pos">(${a.x},${a.y})</span></td>
      <td><span class="seg-wrap">${segBlocks(a.hp, 3, 'hp-on')}<span class="seg-val">${a.hp}/3</span></span></td>
      <td><span class="seg-wrap">${segBlocks(carry, 5, 'bag-on')}<span class="seg-val">${carry}/5</span></span></td>
      <td><span class="ag-cmd">${actionTxt}</span></td>
    </tr>`;
  };
  const sortArrow = (k) => (agentSort.key === k ? (agentSort.dir === 1 ? ' ↑' : ' ↓') : '');
  document.querySelector('#agents').innerHTML = `
    <div class="panel-head"><span>Agent Status</span><span class="zone-pill">Click row to highlight · Click header to sort</span></div>
    <table class="agent-table">
      <thead><tr>
        <th data-sort="id">ID${sortArrow('id')}</th>
        <th data-sort="team">Team${sortArrow('team')}</th>
        <th>Status</th>
        <th>Coords</th>
        <th data-sort="hp">HP${sortArrow('hp')}</th>
        <th data-sort="inv">INV${sortArrow('inv')}</th>
        <th>Action</th>
      </tr></thead>
      <tbody>${sortedAgents.map(renderAgentRow).join('')}</tbody>
    </table>`;
  for (const th of document.querySelectorAll('#agents th[data-sort]')) {
    th.onclick = () => {
      const k = th.getAttribute('data-sort');
      agentSort = { key: k, dir: agentSort.key === k ? -agentSort.dir : 1 };
      updateSidebar();
    };
  }
  for (const row of document.querySelectorAll('#agents .agent-row-tr')) {
    row.onclick = () => {
      const id = row.getAttribute('data-agent');
      selectedAgent = selectedAgent === id ? null : id;
      const selEl = document.querySelector('#agentFilter');
      if (selectedAgent && ['A1', 'A2', 'A3', 'B1', 'B2', 'B3'].includes(selectedAgent)) {
        selEl.value = selectedAgent;
      } else if (!selectedAgent) {
        selEl.value = 'all';
      }
      updateSidebar();
    };
  }

  document.querySelector('#feed').innerHTML = (f.events || []).length
    ? f.events
      .map((e) => `<div class="ev-row"><span>${e.type}</span><span>${e.agent || ''} ${e.target || ''}</span></div>`)
      .join('')
    : '<span class="empty-note">No events at t=' + f.t + 's</span>';
  const teamFilter = document.querySelector('#teamFilter')?.value || 'all';
  const agentFilter = document.querySelector('#agentFilter')?.value || 'all';
  const eventFilter = document.querySelector('#eventFilter')?.value || 'all';
  const minRaw = document.querySelector('#tickMin')?.value;
  const maxRaw = document.querySelector('#tickMax')?.value;
  const tMin = minRaw !== '' && minRaw != null ? Number(minRaw) : 0;
  const tMax = maxRaw !== '' && maxRaw != null ? Number(maxRaw) : f.t;

  const esc = (s) =>
    String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

  const matchesActor = (aid) => {
    if (!aid) return teamFilter === 'all' && agentFilter === 'all';
    if (teamFilter !== 'all' && aid[0] !== teamFilter) return false;
    if (agentFilter !== 'all' && aid !== agentFilter) return false;
    return true;
  };

  const eventCategory = (type) => {
    if (type === 'mine_start' || type === 'mine_done') return 'mine';
    return type;
  };

  const timelineRows = [];
  for (let k = 0; k < frames.length; k++) {
    const fr = frames[k];
    if (fr.t < tMin || fr.t > tMax) continue;
    for (const ev of fr.events || []) {
      const cat = eventCategory(ev.type);
      if (eventFilter !== 'all' && cat !== eventFilter) continue;
      if (!matchesActor(ev.agent)) continue;
      let detail = ev.agent || '';
      if (ev.target) detail += ` → ${ev.target}`;
      if (typeof ev.x === 'number' && typeof ev.y === 'number') detail += ` (${ev.x},${ev.y})`;
      if (ev.res) detail += ` ${ev.res}`;
      if (ev.items) detail += ` ${JSON.stringify(ev.items)}`;
      timelineRows.push({ t: fr.t, cat, label: ev.type, detail: detail.trim() });
    }
  }
  for (const c of calls) {
    const ct = c.time ?? c.t ?? 0;
    if (ct < tMin || ct > tMax) continue;
    if (!matchesActor(c.agent)) continue;
    if (eventFilter === 'all' || eventFilter === 'llm_request') {
      timelineRows.push({ t: ct, cat: 'llm_request', label: 'llm_request', detail: `${c.agent} (${c.provider || 'llm'})` });
    }
    if (eventFilter === 'all' || eventFilter === 'llm_response') {
      const cmdName = (c.parsed_command || c.command)?.command || 'wait';
      const lat = typeof c.latency_s === 'number' ? ` ${c.latency_s.toFixed(2)}s` : '';
      timelineRows.push({ t: ct, cat: 'llm_response', label: 'llm_response', detail: `${c.agent} → ${cmdName}${lat}` });
    }
  }
  timelineRows.sort((a, b) => a.t - b.t);
  const evCountEl = document.querySelector('#eventCount');
  if (evCountEl) evCountEl.textContent = `${timelineRows.length} events`;
  const visibleRows = timelineRows.slice(-80);
  document.querySelector('#feed').innerHTML = visibleRows.length
    ? visibleRows
      .map(
        (r) =>
          `<div class="ev-row ev-${esc(r.cat)}"><span class="ev-left"><span class="ev-badge">${esc(r.label)}</span><span>${esc(r.detail)}</span></span><span class="ev-t">t=${r.t}s</span></div>`
      )
      .join('')
    : '<span class="empty-note">No matching events in range</span>';

  const analyticsEl = document.querySelector('#analytics');
  if (analyticsEl) {
    let openSecs = 0;
    let centralAgentSecs = 0;
    let aEntries = 0;
    let deposits = 0;
    let attacks = 0;
    const zsSeries = [];
    const depSeries = [];
    for (let k = 1; k <= idx; k++) {
      const fr = frames[k];
      if (fr.zone_open) {
        openSecs++;
        for (const ag of fr.agents || []) {
          if (ag.alive && ag.id[0] === 'A' && ag.x >= 10 && ag.x <= 20) centralAgentSecs++;
        }
      }
      for (const ev of fr.events || []) {
        if (ev.type === 'enter_zone' && ev.agent && ev.agent[0] === 'A') aEntries++;
        if (ev.type === 'deposit') deposits++;
        if (ev.type === 'attack') attacks++;
      }
      if (k % Math.max(1, Math.floor(idx / 18)) === 0 || k === idx) {
        zsSeries.push(openSecs ? (centralAgentSecs / (3 * openSecs)) * 100 : 0);
        depSeries.push(deposits);
      }
    }
    const zoneShare = openSecs ? ((centralAgentSecs / (3 * openSecs)) * 100).toFixed(1) : '0.0';
    const eligibleCalls = calls.filter((x) => (x.time ?? x.t ?? 0) <= f.t);
    const latSeries = eligibleCalls.slice(-18).map((c) => c.latency_s || 0);
    const meanLat = eligibleCalls.length
      ? (eligibleCalls.reduce((s, c) => s + (c.latency_s || 0), 0) / eligibleCalls.length).toFixed(2) + 's'
      : '—';
    const sparkSvg = (vals, stroke) => {
      if (vals.length < 2) return '';
      const maxV = Math.max(...vals, 1);
      const minV = Math.min(...vals, 0);
      const span = maxV - minV || 1;
      const pts = vals
        .map((v, i) => `${((i / (vals.length - 1)) * 52 + 1).toFixed(1)},${(16 - ((v - minV) / span) * 14).toFixed(1)}`)
        .join(' ');
      return `<svg class="spark" viewBox="0 0 54 18"><polyline fill="none" stroke="${stroke}" stroke-width="1.5" points="${pts}"/></svg>`;
    };
    analyticsEl.innerHTML = `
      <div class="panel-head"><span>Research Analytics (0–${f.t}s)</span></div>
      <div class="kpi-strip">
        <div class="kpi-cell"><div class="kpi-label">Zone Share</div><div class="kpi-main"><span class="kpi-val">${zoneShare}%</span>${sparkSvg(zsSeries, '#4ea1d3')}</div></div>
        <div class="kpi-cell"><div class="kpi-label">Entries</div><div class="kpi-main"><span class="kpi-val">${aEntries}</span></div></div>
        <div class="kpi-cell"><div class="kpi-label">Deposits</div><div class="kpi-main"><span class="kpi-val">${deposits}</span>${sparkSvg(depSeries, '#3fb950')}</div></div>
        <div class="kpi-cell"><div class="kpi-label">Attacks</div><div class="kpi-main"><span class="kpi-val">${attacks}</span></div></div>
        <div class="kpi-cell"><div class="kpi-label">LLM Calls</div><div class="kpi-main"><span class="kpi-val">${eligibleCalls.length}</span></div></div>
        <div class="kpi-cell"><div class="kpi-label">Mean Latency</div><div class="kpi-main"><span class="kpi-val">${meanLat}</span>${sparkSvg(latSeries, '#d29922')}</div></div>
      </div>`;
  }

  const filter = document.querySelector('#agentFilter').value;
  const eligible = calls.filter((x) => x.t <= f.t && (filter === 'all' || x.agent === filter));
  const latest = filter === 'all' ? eligible.slice(-3) : eligible.slice(-1);
  document.querySelector('#decision').innerHTML = latest.length
    ? latest
      .map((c) => {
        const cmdText = JSON.stringify(c.parsed_command || c.command);
        const tok = c.tokens_in || c.tokens_out ? `${c.tokens_in || 0}→${c.tokens_out || 0} tok` : '';
        const lat = typeof c.latency_s === 'number' ? `${c.latency_s.toFixed(2)}s` : '';
        const meta = [tok, lat].filter(Boolean).join(' · ');
        const msg = c.message ? `<details class="dec-details"><summary>Message</summary><p>${c.message}</p></details>` : '';
        const rsn = c.reason ? `<details class="dec-details"><summary>Reasoning</summary><p>${c.reason}</p></details>` : '';
        return `<div class="dec-card">
            <div class="dec-head"><strong>${c.agent} @ ${c.t}s</strong><span class="dec-meta">${meta}</span></div>
            <div class="dec-pill">${cmdText}</div>
            ${msg}${rsn}
          </div>`;
      })
      .join('')
    : '<span class="empty-note">Baseline / scripted run (no LLM calls)</span>';
  const eligibleDecisions = calls
    .filter((c) => {
      const ct = c.time ?? c.t ?? 0;
      if (ct < tMin || ct > tMax) return false;
      if (!matchesActor(c.agent)) return false;
      if (eventFilter !== 'all' && eventFilter !== 'llm_request' && eventFilter !== 'llm_response') return false;
      return true;
    })
    .sort((a, b) => (a.time ?? a.t ?? 0) - (b.time ?? b.t ?? 0));

  const shownDecisions = eligibleDecisions.slice(-25);
  document.querySelector('#decision').innerHTML = shownDecisions.length
    ? shownDecisions
      .map((c) => {
        const ct = c.time ?? c.t ?? 0;
        const cmdObj = c.parsed_command || c.command || {};
        const cmdSummary =
          cmdObj.command === 'move' && typeof cmdObj.x === 'number'
            ? `move (${cmdObj.x},${cmdObj.y})`
            : cmdObj.command === 'attack' && cmdObj.target
              ? `attack ${cmdObj.target}`
              : cmdObj.command || 'wait';
        const msgTxt = cmdObj.message || c.message || '';
        const latTxt = typeof c.latency_s === 'number' ? `${c.latency_s.toFixed(2)}s` : '—';
        const isValid = c.valid !== false;
        const statusCls = isValid ? 'ok' : 'bad';
        const statusLbl = isValid ? 'VALID' : 'INVALID';
        const teamCls = (c.agent || 'A')[0] === 'A' ? 'a' : 'b';
        const obsText = c.observation || c.prompt || 'Not recorded in log';
        const rawResp = c.raw_reply || c.raw_response || 'Not recorded in log';
        const execFrame = frames.find((fr) => fr.t === ct + 1) || frames.find((fr) => fr.t === ct);
        const execEvs = (execFrame?.events || []).filter((e) => e.agent === c.agent && e.type !== 'decision');
        const execText = execEvs.length
          ? execEvs.map((e) => `${e.type} ${JSON.stringify(e)}`).join('\n')
          : 'No execution event recorded';
        const valDetail = isValid ? 'Valid command' : `Invalid: ${c.invalid_cause || 'validation failed'}`;

        return `<details class="dec-row">
            <summary class="dec-summary">
              <span class="dec-team ${teamCls}">${esc(c.agent || '?')}</span>
              <span class="dec-tick">t=${ct}s</span>
              <span class="dec-cmd">${esc(cmdSummary)}</span>
              ${msgTxt ? `<span class="dec-msg-preview">"${esc(msgTxt)}"</span>` : ''}
              <span class="dec-right">
                <span class="dec-lat">${latTxt}</span>
                <span class="dec-status ${statusCls}">${statusLbl}</span>
              </span>
            </summary>
            <div class="dec-body">
              <div class="dec-block"><div class="dec-block-label">Observation / Prompt Sent</div><pre class="dec-pre">${esc(obsText)}</pre></div>
              <div class="dec-block"><div class="dec-block-label">Model Response</div><pre class="dec-pre">${esc(rawResp)}</pre></div>
              <div class="dec-block"><div class="dec-block-label">Parsed Command &amp; Validation</div><pre class="dec-pre">${esc(JSON.stringify(cmdObj, null, 2))}\nStatus: ${esc(valDetail)}</pre></div>
              <div class="dec-block"><div class="dec-block-label">Command Execution Result</div><pre class="dec-pre">${esc(execText)}</pre></div>
            </div>
          </details>`;
      })
      .join('')
    : '<span class="empty-note">No LLM decisions recorded for current filters (baseline / scripted run)</span>';
}

function draw(alpha = 0) {
  drawBoard(alpha);
  updateSidebar();
}

function setBadge(id, file) {
  const el = document.querySelector(id);
  if (!el || !file) return;
  el.textContent = file.name;
  el.classList.add('loaded');
}

async function loadFiles() {
  const ff = document.querySelector('#framesFile').files[0];
  const cf = document.querySelector('#callsFile').files[0];
  setBadge('#framesBadge', ff);
  setBadge('#callsBadge', cf);
  frames = await parse(ff);
  calls = await parse(cf);
  document.querySelector('#time').max = Math.max(0, frames.length - 1);
  subTick = 0;
  renderTickMarks();
  draw(0);
}

function parseChest(text, key, fallback) {
  const inline = text.match(new RegExp(`${key}:\\s*\\[\\s*(\\d+)\\s*,\\s*(\\d+)\\s*\\]`));
  if (inline) return [+inline[1], +inline[2]];
  const block = text.match(new RegExp(`${key}:\\s*\\r?\\n\\s*-\\s*(\\d+)\\s*\\r?\\n\\s*-\\s*(\\d+)`));
  if (block) return [+block[1], +block[2]];
  return fallback;
}

function applyConfigText(t) {
  const m = t.match(/penalty:\s*(\d+)/);
  if (m) runCfg.penalty = +m[1];
  runCfg.chestA = parseChest(t, 'chest_a', [0, 10]);
  runCfg.chestB = parseChest(t, 'chest_b', [30, 10]);
  runCfg.points = {};
  for (const [, res, pts] of t.matchAll(/^\s{2}(coal|copper|iron|gold|diamond): \{points: (\d+)/gm)) {
    runCfg.points[res] = +pts;
  }
}

document.querySelector('#framesFile').onchange = loadFiles;
document.querySelector('#callsFile').onchange = loadFiles;
document.querySelector('#configFile').onchange = async (e) => {
  const f = e.target.files[0];
  setBadge('#configBadge', f);
  applyConfigText(await f.text());
  draw(0);
};

document.querySelector('#paperMode').onclick = (e) => {
  paperMode = !paperMode;
  document.documentElement.setAttribute('data-theme', paperMode ? 'paper' : 'dark');
  e.currentTarget.classList.toggle('active', paperMode);
  draw(subTick);
};

document.querySelector('#time').oninput = (e) => {
  idx = +e.target.value;
  followLive = false;
  subTick = 0;
  draw(0);
};
document.querySelector('#back').onclick = () => {
  idx--;
  followLive = false;
  subTick = 0;
  draw(0);
};
document.querySelector('#forward').onclick = () => {
  idx++;
  followLive = false;
  subTick = 0;
  draw(0);
};

function stopPlayback() {
  if (timer) cancelAnimationFrame(timer);
  timer = null;
  subTick = 0;
  document.querySelector('#play').textContent = 'Play';
  draw(0);
}

let lastTick = 0;
let lastPaint = 0;
let accumulator = 0;
const minPaintMs = Math.min(1000 / 60, 1000/30);

function playback(now) {
  if (!timer) return;
  accumulator += now - lastTick;
  lastTick = now;
  const stepMs = 1000 / +document.querySelector('#speed').value;
  while (accumulator >= stepMs && idx < frames.length - 1) {
    idx++;
    accumulator -= stepMs;
  }
  subTick = idx < frames.length - 1 ? accumulator / stepMs : 0;
  if (now - lastPaint >= minPaintMs) {
    draw(subTick);
    lastPaint = now;
  }
  if (idx >= frames.length - 1) {
    stopPlayback();
    return;
  }
  timer = requestAnimationFrame(playback);
}

document.querySelector('#play').onclick = () => {
  if (timer) {
    stopPlayback();
    return;
  }
  if (idx >= frames.length - 1) idx = 0;
  document.querySelector('#play').textContent = 'Pause';
  accumulator = 0;
  lastTick = performance.now();
  lastPaint = 0;
  timer = requestAnimationFrame(playback);
};

document.querySelector('#agentFilter').onchange = () => draw(subTick);
document.querySelector('#agentFilter').onchange = () => {
  selectedAgent = document.querySelector('#agentFilter').value === 'all' ? null : document.querySelector('#agentFilter').value;
  draw(subTick);
};
document.querySelector('#teamFilter').onchange = () => updateSidebar();
document.querySelector('#eventFilter').onchange = () => updateSidebar();
document.querySelector('#tickMin').oninput = () => updateSidebar();
document.querySelector('#tickMax').oninput = () => updateSidebar();
document.querySelector('#speed').onchange = () => {
  if (timer) {
    accumulator = 0;
    lastTick = performance.now();
  }
};

document.onkeydown = (e) => {
  if (e.code === 'Space') {
    e.preventDefault();
    document.querySelector('#play').click();
  }
  if (e.code === 'ArrowLeft') {
    idx--;
    subTick = 0;
    draw(0);
  }
  if (e.code === 'ArrowRight') {
    idx++;
    subTick = 0;
    draw(0);
  }
};

document.querySelector('#trails').onclick = (e) => {
  showTrails = !showTrails;
  e.currentTarget.classList.toggle('active', showTrails);
  draw(subTick);
};
document.querySelector('#heat').onclick = (e) => {
  showHeat = !showHeat;
  e.currentTarget.classList.toggle('active', showHeat);
  draw(subTick);
};
document.querySelector('#shot').onclick = () => {
  const a = document.createElement('a');
  a.download = `riskbench-${idx}.png`;
  a.href = canvas.toDataURL('image/png');
  a.click();
};
document.querySelector('#link').onclick = () =>
  navigator.clipboard.writeText(`${location.href.split('#')[0]}#t=${idx}`);

window.addEventListener('resize', () => {
  if (frames.length) draw(subTick);
});

if (location.hash.startsWith('#t=')) {
  idx = Number(location.hash.slice(3)) || 0;
}

function setWsStatus(text, cls = '') {
  const el = document.querySelector('#wsStatus');
  if (!el) return;
  el.textContent = text;
  el.className = 'ws-badge' + (cls ? ` ${cls}` : '');
}

function applyLiveConfig(cfg) {
  if (!cfg) return;
  if (typeof cfg.penalty === 'number') runCfg.penalty = cfg.penalty;
  if (cfg.points) runCfg.points = cfg.points;
  if (Array.isArray(cfg.chest_a)) runCfg.chestA = cfg.chest_a;
  if (Array.isArray(cfg.chest_b)) runCfg.chestB = cfg.chest_b;
}

function disconnectLive(keepStatus = false) {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (ws) {
    const old = ws;
    ws = null;
    old.onclose = null;
    old.onerror = null;
    old.close();
  }
  document.querySelector('#wsConnect').textContent = 'Connect';
  if (!keepStatus) setWsStatus(liveMode ? 'DISCONNECTED' : 'REPLAY');
}

function connectLive(url) {
  disconnectLive(true);
  liveMode = true;
  liveCompleted = false;
  document.querySelector('#modeBtn').textContent = 'Live';
  document.querySelector('#modeBtn').classList.add('active');
  document.querySelector('#wsConnect').textContent = 'Disconnect';
  setWsStatus('CONNECTING', 'warn');

  const socket = new WebSocket(url);
  ws = socket;

  socket.onopen = () => {
    reconnectDelay = 1000;
    setWsStatus('LIVE', 'live');
  };

  socket.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === 'snapshot') {
      applyLiveConfig(msg.config);
      frames = Array.isArray(msg.frames) ? msg.frames : [];
      calls = Array.isArray(msg.llm_calls) ? msg.llm_calls : [];
      liveCompleted = Boolean(msg.completed);
      document.querySelector('#time').max = Math.max(0, frames.length - 1);
      idx = Math.max(0, frames.length - 1);
      followLive = true;
      subTick = 0;
      renderTickMarks();
      draw(0);
      setWsStatus(liveCompleted ? 'COMPLETE' : `LIVE · ${idx}s`, liveCompleted ? '' : 'live');
    } else if (msg.type === 'frame' && msg.frame) {
      frames.push(msg.frame);
      document.querySelector('#time').max = Math.max(0, frames.length - 1);
      if (followLive) {
        idx = frames.length - 1;
        subTick = 0;
        draw(0);
      } else {
        renderTickMarks();
      }
      setWsStatus(`LIVE · ${msg.frame.t}s`, 'live');
    } else if (msg.type === 'llm_call' && msg.call) {
      calls.push(msg.call);
      updateSidebar();
    } else if (msg.type === 'complete') {
      liveCompleted = true;
      setWsStatus('COMPLETE', '');
    }
  };

  socket.onclose = () => {
    if (ws !== socket) return;
    ws = null;
    document.querySelector('#wsConnect').textContent = 'Connect';
    if (liveMode && !liveCompleted) {
      setWsStatus(`RECONNECT (${reconnectDelay / 1000}s)`, 'warn');
      reconnectTimer = setTimeout(() => connectLive(url), reconnectDelay);
      reconnectDelay = Math.min(5000, reconnectDelay * 2);
    }
  };

  socket.onerror = () => {
    if (ws === socket) setWsStatus('ERROR', 'err');
  };
}

document.querySelector('#modeBtn').onclick = () => {
  if (liveMode) {
    liveMode = false;
    disconnectLive(false);
    document.querySelector('#modeBtn').textContent = 'Replay';
    document.querySelector('#modeBtn').classList.remove('active');
    setWsStatus('REPLAY');
  } else {
    const url = document.querySelector('#wsUrl').value.trim();
    if (url) connectLive(url);
  }
};

document.querySelector('#wsConnect').onclick = () => {
  if (ws) {
    liveMode = false;
    disconnectLive(false);
    document.querySelector('#modeBtn').textContent = 'Replay';
    document.querySelector('#modeBtn').classList.remove('active');
  } else {
    const url = document.querySelector('#wsUrl').value.trim();
    if (url) connectLive(url);
  }
};

if (window.LIVE_WS_URL) {
  document.querySelector('#wsUrl').value = window.LIVE_WS_URL;
  connectLive(window.LIVE_WS_URL);
}

if (window.RUN_BASE) {
  Promise.all([
    fetch(`${window.RUN_BASE}frames.jsonl`).then((r) => r.text()),
    fetch(`${window.RUN_BASE}llm_calls.jsonl`)
      .then((r) => r.text())
      .catch(() => ''),
    fetch(`${window.RUN_BASE}config.yaml`)
      .then((r) => r.text())
      .catch(() => ''),
  ]).then(([f, c, y]) => {
    frames = f.trim().split(/\r?\n/).filter(Boolean).map(JSON.parse);
    calls = c.trim().split(/\r?\n/).filter(Boolean).map(JSON.parse);
    applyConfigText(y);
    document.querySelector('#time').max = Math.max(0, frames.length - 1);
    const fb = document.querySelector('#framesBadge');
    const cb = document.querySelector('#callsBadge');
    const cfgb = document.querySelector('#configBadge');
    if (fb) { fb.textContent = 'loaded'; fb.classList.add('loaded'); }
    if (cb && calls.length) { cb.textContent = `${calls.length}`; cb.classList.add('loaded'); }
    if (cfgb && y) { cfgb.textContent = 'loaded'; cfgb.classList.add('loaded'); }
    renderTickMarks();
    draw(0);
  });
}
