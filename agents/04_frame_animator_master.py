import json
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

from agents.config import (
    WORK_DIR,
    SCENES_DIR,
    VIDEO_CONFIG,
    ANIMATION_STYLES,
    LIGHTING_CODES,
    should_checkpoint_exit,
    load_project_state,
    save_project_state,
)

# ==============================================================================
# V4 ACTION-CUT 30-FPS 2D HORROR CINEMA ENGINE
# - True Sub-Second Story-Driven Cuts (0.1s Flash / 0.8s Chase / Steady Drama)
# - Dedicated Running + Panting Face + Look-Back + Ghost Pursuit Animations
# - Crisp Clear Lighting Everywhere (Zero Muddy Dark, Empty Hands Unless Torch)
# ==============================================================================
ANIMATION_ENGINE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #121922; }
  canvas { display: block; width: 1280px; height: 720px; }
</style>
</head>
<body>
<canvas id="stage" width="1280" height="720"></canvas>
<script>
const canvas = document.getElementById("stage");
const ctx = canvas.getContext("2d", { alpha: false });
const W = 1280, H = 720;

function mulberry32(seed) {
  let a = seed >>> 0;
  return function() {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

let SCENE_SEED = null;

function initParticles(sceneId) {
  const rng = mulberry32(sceneId * 9187 + 733);
  const rain = [];
  for (let i = 0; i < 150; i++) {
    rain.push({ x: rng() * W, y: rng() * H, len: 20 + rng() * 24, spd: 22 + rng() * 14 });
  }
  const dust = [];
  for (let i = 0; i < 36; i++) {
    dust.push({ x: rng() * W, y: rng() * H, r: 1.4 + rng() * 2.0, ph: rng() * 6.28, spd: 0.3 + rng() * 0.65 });
  }
  const stars = [];
  for (let i = 0; i < 70; i++) {
    stars.push({ x: rng() * W, y: rng() * 240, r: 0.9 + rng() * 1.4, ph: rng() * 6.28 });
  }
  SCENE_SEED = { sceneId, rain, dust, stars };
}

function hexToRgba(hex, alpha) {
  if (!hex || hex[0] !== "#") return `rgba(140,180,210,${alpha})`;
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map(c => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`;
}

function shadeHex(hex, factor) {
  if (!hex || hex[0] !== "#") return "#445566";
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map(c => c + c).join("") : h, 16);
  const r = Math.min(255, Math.max(0, Math.round(((n >> 16) & 255) * factor)));
  const g = Math.min(255, Math.max(0, Math.round(((n >> 8) & 255) * factor)));
  const b = Math.min(255, Math.max(0, Math.round((n & 255) * factor)));
  return `rgb(${r},${g},${b})`;
}

// ============================================================================
// 1. STORY-MATCHED 2D BACKGROUNDS (INCLUDING HIGH-SPEED CHASE SCROLLING!)
// ============================================================================
function drawSkyAndMoonOrSun(isDay, t, isStorm) {
  const grad = ctx.createLinearGradient(0, 0, 0, 480);
  if (isDay) {
    grad.addColorStop(0, "#76a8cc");
    grad.addColorStop(0.55, "#b9d4e3");
    grad.addColorStop(1, "#e8d6b8");
  } else if (isStorm) {
    grad.addColorStop(0, "#152030");
    grad.addColorStop(0.6, "#253b4f");
    grad.addColorStop(1, "#354f63");
  } else {
    grad.addColorStop(0, "#16263d");
    grad.addColorStop(0.58, "#274363");
    grad.addColorStop(1, "#395a78");
  }
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  if (isDay) {
    const sx = 980, sy = 115;
    const halo = ctx.createRadialGradient(sx, sy, 20, sx, sy, 190);
    halo.addColorStop(0, "rgba(255,248,215,0.95)");
    halo.addColorStop(0.35, "rgba(255,230,165,0.35)");
    halo.addColorStop(1, "rgba(255,230,165,0)");
    ctx.fillStyle = halo;
    ctx.beginPath(); ctx.arc(sx, sy, 190, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#fff7d6";
    ctx.beginPath(); ctx.arc(sx, sy, 38, 0, Math.PI * 2); ctx.fill();
  } else {
    for (const s of SCENE_SEED.stars) {
      const a = (isStorm ? 0.16 : 0.42) + 0.35 * Math.sin(t * 1.8 + s.ph);
      ctx.fillStyle = `rgba(235,246,255,${a})`;
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
    }
    if (!isStorm) {
      const mx = 1005, my = 118;
      const halo = ctx.createRadialGradient(mx, my, 24, mx, my, 220);
      halo.addColorStop(0, "rgba(244,251,255,0.95)");
      halo.addColorStop(0.26, "rgba(154,200,240,0.38)");
      halo.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = halo;
      ctx.beginPath(); ctx.arc(mx, my, 220, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#f2f8ff";
      ctx.beginPath(); ctx.arc(mx, my, 38, 0, Math.PI * 2); ctx.fill();
    }
  }
}

function drawTree(tx, ty, sc, isDay, t) {
  const sw = Math.sin(t * 1.2 + tx) * 4;
  ctx.save(); ctx.translate(tx, ty); ctx.scale(sc, sc);
  ctx.fillStyle = isDay ? "#5c4534" : "#252f38";
  ctx.strokeStyle = "#11161d"; ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.moveTo(-28, 0); ctx.quadraticCurveTo(-14, -140, -10, -260);
  ctx.lineTo(16, -260); ctx.quadraticCurveTo(20, -140, 34, 0);
  ctx.closePath(); ctx.fill(); ctx.stroke();

  ctx.fillStyle = isDay ? "#3c6e47" : "#1d313d";
  [[-68, -255, 76], [0, -295, 96], [70, -250, 78]].forEach(([px, py, pr]) => {
    ctx.beginPath(); ctx.arc(px + sw * 0.4, py, pr, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = isDay ? "#26472d" : "#101c24"; ctx.lineWidth = 2.5; ctx.stroke();
  });
  ctx.restore();
}

function drawFastChaseBackground(t, flicker, isGhostView) {
  // High-speed parallax scrolling corridor/moonlit lane so running speed feels REAL!
  const speed = isGhostView ? 580 : 660;
  const scroll = (t * speed) % 320;

  // Crisp eerie moonlit night-hall / lane backdrop (NEVER pitch black!)
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, isGhostView ? "#241926" : "#1c2b3d");
  bg.addColorStop(0.65, isGhostView ? "#3b2633" : "#2f4459");
  bg.addColorStop(1, "#252e38");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Rushing vertical pillars / trees & passing overhead lamps
  for (let x = -320; x <= W + 320; x += 320) {
    const px = x - scroll;
    // Aged wall panel / pillar zooming past
    ctx.fillStyle = isGhostView ? "#33212c" : "#263747";
    ctx.fillRect(px, 0, 62, 540);
    ctx.strokeStyle = "#121821"; ctx.lineWidth = 3;
    ctx.strokeRect(px, 0, 62, 540);

    // Passing arched window or doorway
    ctx.fillStyle = "#172330";
    ctx.fillRect(px + 110, 155, 130, 260);
    ctx.strokeStyle = "#121821"; ctx.lineWidth = 4;
    ctx.strokeRect(px + 110, 155, 130, 260);

    // Warm passing corridor lamp glow (keeps runner's face bright & crisp!)
    const lg = ctx.createRadialGradient(px + 31, 120, 8, px + 31, 240, 220);
    lg.addColorStop(0, `rgba(255,214,135,${0.34 * flicker})`);
    lg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = lg;
    ctx.beginPath(); ctx.arc(px + 31, 180, 220, 0, Math.PI * 2); ctx.fill();
  }

  // Fast-scrolling floor
  ctx.fillStyle = "#2b2a29";
  ctx.fillRect(0, 535, W, H - 535);
  ctx.strokeStyle = "#17171a"; ctx.lineWidth = 3;
  const floorScroll = (t * (speed * 1.25)) % 140;
  for (let x = -140; x <= W + 140; x += 140) {
    ctx.beginPath();
    ctx.moveTo(x - floorScroll, 535);
    ctx.lineTo(x - floorScroll - 75, H);
    ctx.stroke();
  }

  // Crisp subtle anime action speed-lines near top/bottom edges
  ctx.strokeStyle = isGhostView ? "rgba(255,140,150,0.22)" : "rgba(200,228,250,0.24)";
  ctx.lineWidth = 2.2;
  for (let i = 0; i < 14; i++) {
    const sy = (i < 7) ? (38 + i * 24) : (H - 180 + (i - 7) * 22);
    const sx = W - ((t * 1450 + i * 213) % (W + 320));
    const len = 120 + (i % 4) * 55;
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(sx + len, sy); ctx.stroke();
  }
}

function drawVillageOrMarket(isDay, isMarket, t, flicker) {
  drawSkyAndMoonOrSun(isDay, t, false);
  ctx.fillStyle = isDay ? "#628268" : "#203342";
  ctx.beginPath(); ctx.moveTo(0, 480);
  for (let x = 0; x <= W; x += 80) ctx.lineTo(x, 405 + Math.sin(x * 0.012) * 26);
  ctx.lineTo(W, H); ctx.lineTo(0, H); ctx.closePath(); ctx.fill();

  const houses = [
    { x: 70, w: 230, h: 205, c: isDay ? "#d9c2a3" : "#444c59" },
    { x: 330, w: 210, h: 175, c: isDay ? "#c9b39c" : "#3a4552" },
    { x: 770, w: 235, h: 195, c: isDay ? "#d4bca0" : "#404a57" },
    { x: 1030, w: 210, h: 215, c: isDay ? "#c7a98d" : "#37424f" },
  ];
  houses.forEach((b, i) => {
    const by = 495 - b.h;
    ctx.fillStyle = b.c; ctx.strokeStyle = "#1a1f26"; ctx.lineWidth = 3;
    ctx.fillRect(b.x, by, b.w, b.h); ctx.strokeRect(b.x, by, b.w, b.h);
    ctx.fillStyle = shadeHex(b.c, 0.80);
    ctx.fillRect(b.x - 8, by - 16, b.w + 16, 16); ctx.strokeRect(b.x - 8, by - 16, b.w + 16, 16);
    if (isMarket) {
      ctx.fillStyle = i % 2 === 0 ? "#b84a39" : "#2e6b7a";
      ctx.fillRect(b.x + 12, by + 76, b.w - 24, 24); ctx.strokeRect(b.x + 12, by + 76, b.w - 24, 24);
    }
    ctx.fillStyle = isDay ? "#594130" : (i === 1 ? `rgba(255,212,120,${0.65 + 0.25 * flicker})` : "#1b2430");
    ctx.fillRect(b.x + 30, by + 40, 46, 52); ctx.strokeRect(b.x + 30, by + 40, 46, 52);
    ctx.fillStyle = isDay ? "#4f3726" : "#221a16";
    ctx.fillRect(b.x + b.w - 75, by + b.h - 95, 50, 95); ctx.strokeRect(b.x + b.w - 75, by + b.h - 95, 50, 95);
  });

  ctx.fillStyle = isDay ? "#9e8e78" : "#303942";
  ctx.fillRect(0, 495, W, H - 495);
  ctx.fillStyle = isDay ? "#bda98d" : "#404a54";
  ctx.beginPath(); ctx.moveTo(490, 495); ctx.lineTo(760, 495); ctx.lineTo(1060, H); ctx.lineTo(220, H); ctx.closePath(); ctx.fill();

  if (!isDay) {
    ctx.strokeStyle = "#181e26"; ctx.lineWidth = 7;
    ctx.beginPath(); ctx.moveTo(730, 505); ctx.lineTo(730, 215); ctx.lineTo(680, 215); ctx.stroke();
    const lg = ctx.createRadialGradient(680, 224, 6, 680, 320, 230);
    lg.addColorStop(0, `rgba(255,218,130,${0.65 * flicker})`);
    lg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = lg; ctx.beginPath(); ctx.arc(680, 290, 230, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#fff5cc"; ctx.beginPath(); ctx.arc(680, 222, 8, 0, Math.PI * 2); ctx.fill();
  }
  drawTree(55, 525, 0.85, isDay, t);
  drawTree(1220, 535, 0.88, isDay, t);
}

function drawBhootBanglaExterior(t, flicker, isStorm) {
  drawSkyAndMoonOrSun(false, t, isStorm);
  ctx.fillStyle = "#1e2e3d";
  ctx.beginPath(); ctx.moveTo(0, 515);
  for (let x = 0; x <= W; x += 90) ctx.lineTo(x, 420 + Math.sin(x * 0.009) * 32);
  ctx.lineTo(W, H); ctx.lineTo(0, H); ctx.closePath(); ctx.fill();

  const hx = 350, hy = 135;
  ctx.fillStyle = "#3c4857"; ctx.strokeStyle = "#111720"; ctx.lineWidth = 3.2;
  ctx.fillRect(hx, hy + 80, 580, 305); ctx.strokeRect(hx, hy + 80, 580, 305);
  ctx.fillStyle = "#485669";
  ctx.fillRect(hx + 34, hy + 20, 140, 62); ctx.strokeRect(hx + 34, hy + 20, 140, 62);
  ctx.fillRect(hx + 406, hy + 20, 140, 62); ctx.strokeRect(hx + 406, hy + 20, 140, 62);
  ctx.beginPath(); ctx.arc(hx + 290, hy + 80, 66, Math.PI, 0); ctx.fill(); ctx.stroke();

  [78, 185, 355, 462].forEach((ox, idx) => {
    ctx.fillStyle = idx === 2 ? `rgba(255,205,105,${0.62 + 0.30 * flicker})` : "#182230";
    ctx.beginPath();
    ctx.moveTo(hx + ox, hy + 202); ctx.lineTo(hx + ox, hy + 138);
    ctx.quadraticCurveTo(hx + ox + 22, hy + 114, hx + ox + 44, hy + 138);
    ctx.lineTo(hx + ox + 44, hy + 202); ctx.closePath(); ctx.fill(); ctx.stroke();
  });

  ctx.fillStyle = "#161d26";
  ctx.beginPath();
  ctx.moveTo(hx + 235, hy + 385); ctx.lineTo(hx + 235, hy + 250);
  ctx.quadraticCurveTo(hx + 290, hy + 200, hx + 345, hy + 250);
  ctx.lineTo(hx + 345, hy + 385); ctx.closePath(); ctx.fill(); ctx.stroke();

  ctx.strokeStyle = "#141a22"; ctx.lineWidth = 4;
  for (let x = 20; x < W; x += 38) {
    if (x > 520 && x < 760) continue;
    ctx.beginPath(); ctx.moveTo(x, 470); ctx.lineTo(x, 535); ctx.stroke();
  }
  ctx.beginPath(); ctx.moveTo(0, 485); ctx.lineTo(520, 485); ctx.moveTo(760, 485); ctx.lineTo(W, 485); ctx.stroke();

  ctx.fillStyle = "#2f3a45"; ctx.fillRect(0, 515, W, H - 515);
  ctx.fillStyle = "#414c57";
  ctx.beginPath(); ctx.moveTo(540, 515); ctx.lineTo(740, 515); ctx.lineTo(890, H); ctx.lineTo(390, H); ctx.closePath(); ctx.fill();

  drawTree(95, 545, 0.98, false, t);
  drawTree(1185, 550, 0.94, false, t);
}

function drawCourtyard(isDay, isStorm, t, flicker) {
  drawSkyAndMoonOrSun(isDay, t, isStorm);
  const wall = isDay ? "#cfc0a9" : "#4b525c";
  ctx.fillStyle = wall; ctx.strokeStyle = "#191e24"; ctx.lineWidth = 3;
  ctx.fillRect(0, 210, W, 310); ctx.strokeRect(0, 210, W, 310);
  ctx.fillStyle = shadeHex(wall, 0.72);
  ctx.fillRect(0, 185, W, 32); ctx.strokeRect(0, 185, W, 32);
  [160, 460, 820, 1120].forEach(px => {
    ctx.fillStyle = shadeHex(wall, 0.88);
    ctx.fillRect(px, 217, 34, 303); ctx.strokeRect(px, 217, 34, 303);
  });
  ctx.fillStyle = isDay ? "#63412b" : "#3a291f";
  ctx.fillRect(555, 270, 170, 250); ctx.strokeRect(555, 270, 170, 250);
  ctx.fillStyle = isDay ? "#b5694e" : "#5e3e36";
  ctx.fillRect(910, 455, 86, 65); ctx.strokeRect(910, 455, 86, 65);
  ctx.fillStyle = isDay ? "#3c7a47" : "#224530";
  ctx.beginPath(); ctx.arc(953, 442, 28, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  ctx.fillStyle = isDay ? "#b8ad9e" : "#38414a";
  ctx.fillRect(0, 520, W, H - 520);
  ctx.strokeStyle = isDay ? "#8c8172" : "#252c33"; ctx.lineWidth = 2;
  for (let x = 120; x < W; x += 180) {
    ctx.beginPath(); ctx.moveTo(x, 520); ctx.lineTo(x + (x - 640) * 0.45, H); ctx.stroke();
  }
  if (!isDay) {
    const g = ctx.createRadialGradient(640, 240, 10, 640, 380, 380);
    g.addColorStop(0, `rgba(255,220,140,${0.38 * flicker})`);
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
}

function drawRoomInterior(kind, light, t, flicker, ghostActive) {
  const isFlickerRoom = (kind === "light_flicker_room");
  // Erratic bulb flicker while keeping crisp moonlight visibility floor (NEVER pitch black!)
  const bulbPower = isFlickerRoom
    ? ((Math.sin(t * 27.0) * Math.sin(t * 11.3) > 0.15) ? 1.0 : 0.35)
    : flicker;

  const wallCol =
    kind === "hospital_or_office_corridor" ? "#566b6e" :
    kind === "hostel_corridor_night" ? "#535863" :
    kind === "storeroom_dark" ? "#473f38" :
    kind === "dark_stairs_search" ? "#414957" : (light.wall || "#5c5045");

  const floorCol =
    kind === "hospital_or_office_corridor" ? "#3f4f52" : (light.floor || "#423429");

  ctx.fillStyle = shadeHex(wallCol, 0.65); ctx.fillRect(0, 0, W, 118);
  ctx.fillStyle = wallCol; ctx.fillRect(0, 115, W, 415);

  ctx.fillStyle = shadeHex(wallCol, 0.92);
  for (let x = 0; x < W; x += 52) ctx.fillRect(x, 115, 16, 415);

  ctx.fillStyle = "#2b221c"; ctx.fillRect(0, 516, W, 20);
  ctx.fillStyle = floorCol; ctx.fillRect(0, 535, W, H - 535);
  ctx.strokeStyle = "#1b1612"; ctx.lineWidth = 2;
  for (let i = -5; i <= 11; i++) {
    ctx.beginPath(); ctx.moveTo(640 + i * 95, 535); ctx.lineTo(640 + i * 175, H); ctx.stroke();
  }

  if (kind === "dark_stairs_search") {
    for (let s = 0; s < 9; s++) {
      const sx = 640 + s * 62, sy = 535 - s * 36;
      ctx.fillStyle = s % 2 === 0 ? "#4e392b" : "#423024";
      ctx.strokeStyle = "#16110d"; ctx.lineWidth = 2.5;
      ctx.fillRect(sx, sy, 680 - s * 62, 36); ctx.strokeRect(sx, sy, 680 - s * 62, 36);
    }
    ctx.strokeStyle = "#2b1d14"; ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(640, 445); ctx.lineTo(1220, 130); ctx.stroke();
  } else if (kind === "hospital_or_office_corridor" || kind === "hostel_corridor_night") {
    [130, 420, 720, 1000].forEach((dx, idx) => {
      ctx.fillStyle = kind === "hospital_or_office_corridor" ? "#3b5257" : "#5c402c";
      ctx.strokeStyle = "#171c22"; ctx.lineWidth = 3;
      ctx.fillRect(dx, 205, 155, 325); ctx.strokeRect(dx, 205, 155, 325);
      ctx.fillStyle = idx === 2 && ghostActive ? "#8cbcd6" : "#263442";
      ctx.fillRect(dx + 32, 235, 90, 95); ctx.strokeRect(dx + 32, 235, 90, 95);
    });
    ctx.fillStyle = `rgba(225,248,255,${0.75 + 0.25 * bulbPower})`;
    ctx.fillRect(460, 74, 360, 14);
  } else {
    const dx = 820, dy = 190, dw = 170, dh = 340;
    ctx.fillStyle = "#121821"; ctx.fillRect(dx, dy, dw, dh);
    ctx.strokeStyle = "#241a13"; ctx.lineWidth = 8; ctx.strokeRect(dx - 3, dy - 3, dw + 6, dh + 4);
    const ajar = ghostActive ? 34 : 0;
    ctx.fillStyle = "#5c3f2c"; ctx.fillRect(dx + ajar, dy, dw - ajar, dh);
    ctx.strokeStyle = "#1a120c"; ctx.lineWidth = 3; ctx.strokeRect(dx + ajar, dy, dw - ajar, dh);

    ctx.fillStyle = "#273f5e"; ctx.fillRect(150, 185, 165, 215);
    ctx.fillStyle = "#e8f3ff"; ctx.beginPath(); ctx.arc(265, 240, 20, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#241b15"; ctx.lineWidth = 7; ctx.strokeRect(150, 185, 165, 215);
    ctx.beginPath(); ctx.moveTo(232, 185); ctx.lineTo(232, 400); ctx.moveTo(150, 292); ctx.lineTo(315, 292); ctx.stroke();

    if (kind === "bedroom_interior_night") {
      ctx.fillStyle = "#4d3423"; ctx.strokeStyle = "#19110b"; ctx.lineWidth = 3;
      ctx.fillRect(390, 415, 300, 120); ctx.strokeRect(390, 415, 300, 120);
      ctx.fillStyle = "#6c7f91"; ctx.fillRect(405, 430, 270, 62); ctx.strokeRect(405, 430, 270, 62);
      ctx.fillStyle = "#e0e4e8"; ctx.fillRect(415, 400, 75, 32); ctx.strokeRect(415, 400, 75, 32);
    } else if (kind === "storeroom_dark") {
      ctx.fillStyle = "#4a3b2c"; ctx.strokeStyle = "#18120c"; ctx.lineWidth = 3;
      ctx.fillRect(430, 410, 145, 122); ctx.strokeRect(430, 410, 145, 122);
      ctx.fillStyle = "#3e4e59"; ctx.fillRect(595, 445, 150, 88); ctx.strokeRect(595, 445, 150, 88);
    } else {
      ctx.fillStyle = "#3c2b1e"; ctx.fillRect(485, 210, 118, 146);
      ctx.fillStyle = "#6b635a"; ctx.fillRect(497, 222, 94, 122);
      ctx.strokeStyle = "#1a120b"; ctx.lineWidth = 3; ctx.strokeRect(485, 210, 118, 146);
    }
  }

  const bx = 595 + Math.sin(t * 1.5) * 4;
  ctx.strokeStyle = "#14161c"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(595, 0); ctx.lineTo(bx, 115); ctx.stroke();
  ctx.fillStyle = bulbPower > 0.5 ? "#fff4c2" : "#807a60";
  ctx.beginPath(); ctx.arc(bx, 123, 8, 0, Math.PI * 2); ctx.fill();
  const cone = ctx.createRadialGradient(bx, 130, 14, bx, 350, 460);
  cone.addColorStop(0, `rgba(255,218,140,${0.36 * bulbPower})`);
  cone.addColorStop(0.55, `rgba(255,218,140,${0.12 * bulbPower})`);
  cone.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = cone; ctx.fillRect(0, 0, W, H);
}

function drawHighwayOrCar(kind, t, flicker) {
  drawSkyAndMoonOrSun(false, t, false);
  ctx.fillStyle = "#1c2b36"; ctx.fillRect(0, 390, W, 120);
  ctx.fillStyle = "#293038"; ctx.fillRect(0, 480, W, H - 480);
  ctx.fillStyle = "#38414a";
  ctx.beginPath(); ctx.moveTo(560, 480); ctx.lineTo(720, 480); ctx.lineTo(1140, H); ctx.lineTo(140, H); ctx.closePath(); ctx.fill();
  ctx.fillStyle = "#d9c98c";
  const dashShift = (t * 140) % 90;
  for (let i = 0; i < 6; i++) {
    const p = ((i * 90 + dashShift) % 540) / 540;
    const y = 490 + p * p * 230;
    ctx.fillRect(634 - p * 4, y, 8 + p * 8, 8 + p * 34);
  }
  if (kind === "dhaba_or_busstop_night") {
    ctx.fillStyle = "#3d3630"; ctx.strokeStyle = "#15191f"; ctx.lineWidth = 3;
    ctx.fillRect(790, 290, 390, 210); ctx.strokeRect(790, 290, 390, 210);
    ctx.fillStyle = "#292d36"; ctx.fillRect(770, 268, 430, 26); ctx.strokeRect(770, 268, 430, 26);
    const dg = ctx.createRadialGradient(980, 330, 8, 980, 390, 230);
    dg.addColorStop(0, `rgba(255,214,120,${0.62 * flicker})`);
    dg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = dg; ctx.beginPath(); ctx.arc(980, 380, 230, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#fff4c2"; ctx.beginPath(); ctx.arc(980, 315, 8, 0, Math.PI * 2); ctx.fill();
  } else if (kind === "car_interior_night") {
    const hl = ctx.createRadialGradient(640, 510, 30, 640, 490, 340);
    hl.addColorStop(0, "rgba(255,245,195,0.28)");
    hl.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = hl; ctx.fillRect(0, 320, W, 260);
    ctx.fillStyle = "#1b2029"; ctx.strokeStyle = "#0b0e13"; ctx.lineWidth = 4;
    ctx.fillRect(0, 560, W, 160);
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(130, 0); ctx.lineTo(65, 560); ctx.lineTo(0, 560); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(W, 0); ctx.lineTo(W - 130, 0); ctx.lineTo(W - 65, 560); ctx.lineTo(W, 560); ctx.closePath(); ctx.fill();
    ctx.fillRect(0, 0, W, 42);
    ctx.fillStyle = "#2b3340"; ctx.fillRect(565, 62, 150, 44); ctx.strokeRect(565, 62, 150, 44);
    ctx.strokeStyle = "#12161d"; ctx.lineWidth = 14;
    ctx.beginPath(); ctx.arc(360, 640, 95, Math.PI, 0); ctx.stroke();
  }
}

function drawRailwayOrTrain(kind, t, flicker) {
  if (kind === "train_compartment_night") {
    ctx.fillStyle = "#485663"; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = "#182638"; ctx.fillRect(420, 145, 440, 265);
    ctx.strokeStyle = "#1a2029"; ctx.lineWidth = 8; ctx.strokeRect(420, 145, 440, 265);
    ctx.save(); ctx.beginPath(); ctx.rect(424, 149, 432, 257); ctx.clip();
    const shift = (t * 280) % 240;
    ctx.fillStyle = "#101a26";
    for (let x = 400 - shift; x < 920; x += 240) {
      ctx.fillRect(x, 150, 14, 260);
      ctx.beginPath(); ctx.arc(x + 110, 355, 65, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
    ctx.strokeStyle = "#2e3945"; ctx.lineWidth = 4;
    for (let y = 195; y <= 355; y += 40) {
      ctx.beginPath(); ctx.moveTo(420, y); ctx.lineTo(860, y); ctx.stroke();
    }
    ctx.fillStyle = "#2b4d6e"; ctx.strokeStyle = "#141d26"; ctx.lineWidth = 3;
    ctx.fillRect(0, 465, 360, 58); ctx.strokeRect(0, 465, 360, 58);
    ctx.fillRect(920, 465, 360, 58); ctx.strokeRect(920, 465, 360, 58);
    ctx.fillRect(0, 230, 320, 38); ctx.strokeRect(0, 230, 320, 38);
    ctx.fillRect(960, 230, 320, 38); ctx.strokeRect(960, 230, 320, 38);
    const cg = ctx.createRadialGradient(640, 60, 12, 640, 290, 460);
    cg.addColorStop(0, `rgba(255,224,155,${0.32 * flicker})`);
    cg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = cg; ctx.fillRect(0, 0, W, H);
  } else {
    drawSkyAndMoonOrSun(false, t, false);
    ctx.fillStyle = "#28323c"; ctx.fillRect(0, 495, W, H - 495);
    ctx.strokeStyle = "#6c7c8c"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(0, 575); ctx.lineTo(W, 575); ctx.moveTo(0, 625); ctx.lineTo(W, 625); ctx.stroke();
    if (kind === "railway_station_night") {
      ctx.fillStyle = "#3c4854"; ctx.strokeStyle = "#141a22"; ctx.lineWidth = 3;
      ctx.fillRect(80, 225, 920, 28); ctx.strokeRect(80, 225, 920, 28);
      [170, 460, 750, 950].forEach(px => ctx.fillRect(px, 253, 18, 245));
      ctx.fillStyle = "#d9b44a"; ctx.fillRect(495, 290, 220, 52); ctx.strokeRect(495, 290, 220, 52);
      const lg = ctx.createRadialGradient(605, 265, 8, 605, 350, 240);
      lg.addColorStop(0, `rgba(255,225,140,${0.62 * flicker})`);
      lg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = lg; ctx.beginPath(); ctx.arc(605, 340, 240, 0, Math.PI * 2); ctx.fill();
    }
  }
}

function drawForestOrTemple(kind, t) {
  const isTempleDay = (kind === "old_temple_or_ghat");
  drawSkyAndMoonOrSun(isTempleDay, t, false);
  if (isTempleDay) {
    ctx.fillStyle = "#5c8aa6"; ctx.fillRect(0, 430, W, 110);
    ctx.fillStyle = "#c9b598"; ctx.strokeStyle = "#2b231b"; ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(820, 430); ctx.lineTo(860, 220); ctx.lineTo(940, 155); ctx.lineTo(1020, 220); ctx.lineTo(1060, 430);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    for (let s = 0; s < 5; s++) {
      ctx.fillStyle = s % 2 === 0 ? "#bfa98e" : "#ad977c";
      ctx.fillRect(0, 515 + s * 42, W, 42); ctx.strokeRect(0, 515 + s * 42, W, 42);
    }
    drawTree(120, 520, 0.9, true, t);
  } else {
    ctx.fillStyle = "#1b2b36"; ctx.fillRect(0, 395, W, 130);
    ctx.fillStyle = "#2b383e"; ctx.fillRect(0, 510, W, H - 510);
    ctx.fillStyle = "#3f4c52";
    ctx.beginPath(); ctx.moveTo(560, 510); ctx.lineTo(720, 510); ctx.lineTo(940, H); ctx.lineTo(340, H); ctx.closePath(); ctx.fill();
    drawTree(120, 540, 1.05, false, t);
    drawTree(340, 520, 0.80, false, t);
    drawTree(950, 525, 0.82, false, t);
    drawTree(1165, 545, 1.05, false, t);
  }
}

function drawClueTableCloseup(t, flicker) {
  ctx.fillStyle = "#2e241d"; ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = "#1c1510"; ctx.lineWidth = 3;
  for (let y = 90; y < H; y += 110) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }
  const sp = ctx.createRadialGradient(640, 360, 25, 640, 360, 420);
  sp.addColorStop(0, `rgba(255,222,145,${0.48 * flicker})`);
  sp.addColorStop(0.6, `rgba(255,200,110,${0.14 * flicker})`);
  sp.addColorStop(1, "rgba(0,0,0,0.45)");
  ctx.fillStyle = sp; ctx.fillRect(0, 0, W, H);

  ctx.save(); ctx.translate(640, 370); ctx.rotate(-0.04);
  ctx.fillStyle = "#e6d7b5"; ctx.strokeStyle = "#2b2116"; ctx.lineWidth = 4;
  ctx.fillRect(-230, -165, 460, 330); ctx.strokeRect(-230, -165, 460, 330);
  ctx.strokeStyle = "#4d3e30"; ctx.lineWidth = 3;
  for (let ly = -110; ly <= 115; ly += 32) {
    ctx.beginPath(); ctx.moveTo(-185, ly); ctx.lineTo(175 - ((ly + 110) % 64), ly); ctx.stroke();
  }
  ctx.strokeStyle = "#b82a2a"; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.ellipse(45, -18, 72, 26, -0.06, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();

  const wx = 980, wy = 435;
  ctx.fillStyle = "#c99b44"; ctx.strokeStyle = "#1c150c"; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(wx, wy, 74, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.fillStyle = "#f2ebd9"; ctx.beginPath(); ctx.arc(wx, wy, 60, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.strokeStyle = "#1c150c"; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(wx, wy); ctx.lineTo(wx - 22, wy - 30); ctx.moveTo(wx, wy); ctx.lineTo(wx + 32, wy - 12); ctx.stroke();
}

function drawBeatBackground(beat, light, t, flicker, ghostActive) {
  switch (beat) {
    case "hero_running_panting":
    case "hero_running_lookback":
      drawFastChaseBackground(t, flicker, false); break;
    case "ghost_chasing_pursuit":
      drawFastChaseBackground(t, flicker, true); break;
    case "ghost_flash_01s":
      ctx.fillStyle = "#1c0e14"; ctx.fillRect(0, 0, W, H); break;
    case "village_day_street":
    case "daylight_twist_ending":
      drawVillageOrMarket(true, false, t, flicker); break;
    case "market_or_street_day":
      drawVillageOrMarket(true, true, t, flicker); break;
    case "village_road_night":
      drawVillageOrMarket(false, false, t, flicker); break;
    case "bangla_exterior_night":
      drawBhootBanglaExterior(t, flicker, false); break;
    case "rainy_storm_night":
      drawBhootBanglaExterior(t, flicker, true); break;
    case "courtyard_day":
      drawCourtyard(true, false, t, flicker); break;
    case "courtyard_night":
    case "terrace_night":
      drawCourtyard(false, false, t, flicker); break;
    case "highway_night_road":
    case "dhaba_or_busstop_night":
    case "car_interior_night":
      drawHighwayOrCar(beat, t, flicker); break;
    case "railway_station_night":
    case "train_compartment_night":
    case "foggy_tracks_night":
      drawRailwayOrTrain(beat, t, flicker); break;
    case "forest_path_night":
    case "old_temple_or_ghat":
      drawForestOrTemple(beat, t); break;
    case "clue_object_closeup":
      drawClueTableCloseup(t, flicker); break;
    default:
      drawRoomInterior(beat, light, t, flicker, ghostActive); break;
  }
}

// ============================================================================
// 2. ORIGINAL 2D CHARACTER RIG (WITH RUNNING, HEAVY PANTING & LOOK-BACK!)
// ============================================================================
function drawOriginalCharacter(dna, x, y, scale, t, opts) {
  const {
    isWalking = false,
    isRunning = false,
    isPanting = false,
    lookBack = false,
    isSpeaking = false,
    mouthAmt = 0,
    fearLevel = 5,
    holdTorch = false,
    flicker = 1,
    facingRight = true,
    isElder = false,
  } = opts;

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(facingRight ? scale : -scale, scale);

  const runSpd = isRunning ? 11.5 : (isWalking ? 4.5 : 0);
  const stride = runSpd > 0 ? Math.sin(t * runSpd) : 0;
  const bob = isRunning
    ? Math.abs(Math.cos(t * runSpd)) * -14
    : (isWalking ? Math.abs(Math.cos(t * runSpd)) * -5 : Math.sin(t * 2.0) * 1.8);
  const heaveFreq = isPanting ? 7.2 : (fearLevel >= 7 ? 4.2 : 2.1);
  const breath = Math.sin(t * heaveFreq) * (isPanting ? 4.2 : 2.0);
  const tremble = fearLevel >= 8 ? Math.sin(t * 28) * 1.1 : 0;

  if (isRunning) {
    // Forward athletic sprint lean!
    ctx.rotate(0.11 + Math.sin(t * runSpd) * 0.025);
  }

  const skin = dna.skin_hex || "#d9a37c";
  const skinShadow = shadeHex(skin, 0.80);
  const shirt = dna.shirt_hex || "#36556e";
  const shirtShadow = shadeHex(shirt, 0.74);
  const accent = dna.scarf_or_jacket_hex || "#7d453a";
  const pants = dna.pants_hex || "#262d38";
  const hair = isElder ? "#b8bec4" : (dna.hair_hex || "#171921");
  const ink = "#0e1218";

  ctx.fillStyle = "rgba(8,10,16,0.36)";
  ctx.beginPath(); ctx.ellipse(0, 8, 42, 10, 0, 0, Math.PI * 2); ctx.fill();

  const strideAmp = isRunning ? 42 : 20;
  const drawLeg = (lx, footX, liftY) => {
    ctx.strokeStyle = ink; ctx.lineWidth = 26; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(lx, -88 + bob); ctx.lineTo(footX, -4 - liftY); ctx.stroke();
    ctx.strokeStyle = pants; ctx.lineWidth = 20;
    ctx.beginPath(); ctx.moveTo(lx, -88 + bob); ctx.lineTo(footX, -4 - liftY); ctx.stroke();
    ctx.fillStyle = "#1c2028";
    ctx.beginPath(); ctx.ellipse(footX + 6, 1 - liftY, 15, 7, 0, 0, Math.PI * 2); ctx.fill();
  };
  drawLeg(-9, -12 - stride * strideAmp, isRunning ? Math.max(0, -stride * 22) : 0);
  drawLeg(11, 13 + stride * strideAmp, isRunning ? Math.max(0, stride * 22) : 0);

  // Torso (heaves noticeably when panting!)
  ctx.fillStyle = shirt; ctx.strokeStyle = ink; ctx.lineWidth = 3.0;
  ctx.beginPath(); ctx.roundRect(-30 + tremble, -194 + bob - breath * 0.7, 60, 114 + breath * 0.4, 15); ctx.fill();
  ctx.fillStyle = shirtShadow;
  ctx.beginPath(); ctx.roundRect(-30 + tremble, -194 + bob - breath * 0.7, 22, 114 + breath * 0.4, [15, 0, 0, 15]); ctx.fill();
  ctx.strokeStyle = ink; ctx.lineWidth = 3.0;
  ctx.beginPath(); ctx.roundRect(-30 + tremble, -194 + bob - breath * 0.7, 60, 114 + breath * 0.4, 15); ctx.stroke();

  ctx.fillStyle = accent;
  ctx.beginPath(); ctx.roundRect(-29 + tremble, -195 + bob - breath * 0.6, 58, 22, 9); ctx.fill(); ctx.stroke();

  // Back arm pumps hard while running
  const backArmX = isRunning ? (-20 - stride * 34) : (-32 - stride * 12);
  const backArmY = isRunning ? (-124 + bob - stride * 14) : (-108 + bob);
  ctx.strokeStyle = ink; ctx.lineWidth = 19; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(-24, -170 + bob); ctx.lineTo(backArmX, backArmY); ctx.stroke();
  ctx.strokeStyle = shirtShadow; ctx.lineWidth = 13;
  ctx.beginPath(); ctx.moveTo(-24, -170 + bob); ctx.lineTo(backArmX, backArmY); ctx.stroke();

  // ==================== EXPRESSIVE HEAD (PANTING + LOOK-BACK!) ====================
  ctx.save();
  ctx.translate(tremble, -226 + bob - breath * 0.5);
  ctx.rotate(lookBack ? -0.16 : (isRunning ? -0.06 : Math.sin(t * 1.2) * 0.025));
  if (lookBack) {
    // Flip head glance backward over shoulder while body sprints forward!
    ctx.scale(-1, 1);
  }

  ctx.fillStyle = skinShadow; ctx.strokeStyle = ink; ctx.lineWidth = 2.4;
  ctx.fillRect(-10, 14, 20, 22); ctx.strokeRect(-10, 14, 20, 22);

  if (dna.gender === "female") {
    ctx.fillStyle = hair;
    ctx.beginPath();
    ctx.moveTo(-30, -14); ctx.quadraticCurveTo(-44 - (isRunning ? 14 : 0), 18, -32 - (isRunning ? 16 : 0), 50);
    ctx.lineTo(14, 48); ctx.quadraticCurveTo(24, 20, 24, -14);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  }

  ctx.fillStyle = skin;
  ctx.beginPath();
  ctx.moveTo(-26, -14); ctx.quadraticCurveTo(-28, 16, -4, 30);
  ctx.quadraticCurveTo(18, 28, 28, 8); ctx.quadraticCurveTo(30, -16, 22, -28);
  ctx.quadraticCurveTo(0, -38, -26, -14); ctx.closePath(); ctx.fill();

  ctx.fillStyle = skinShadow;
  ctx.beginPath();
  ctx.moveTo(-26, -12); ctx.quadraticCurveTo(-27, 16, -4, 29);
  ctx.quadraticCurveTo(-12, 10, -12, -14); ctx.closePath(); ctx.fill();

  ctx.strokeStyle = ink; ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(-26, -14); ctx.quadraticCurveTo(-28, 16, -4, 30);
  ctx.quadraticCurveTo(18, 28, 28, 8); ctx.quadraticCurveTo(30, -16, 22, -28);
  ctx.quadraticCurveTo(0, -38, -26, -14); ctx.closePath(); ctx.stroke();

  ctx.fillStyle = skin;
  ctx.beginPath(); ctx.ellipse(-25, 2, 6, 9, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  ctx.fillStyle = hair;
  ctx.beginPath();
  ctx.moveTo(-29, -8); ctx.quadraticCurveTo(-34, -36, 0, -40);
  ctx.quadraticCurveTo(34, -36, 29, -12);
  ctx.lineTo(18, -22); ctx.lineTo(12, -11); ctx.lineTo(2, -23);
  ctx.lineTo(-8, -10); ctx.lineTo(-17, -21); ctx.closePath();
  ctx.fill(); ctx.stroke();

  const blink = !isPanting && (Math.sin(t * 0.92) > 0.965);
  const scaredWide = fearLevel >= 7 || isPanting || lookBack;
  const eyeH = blink ? 1.2 : (scaredWide ? 7.6 : 5.4);
  const pupilR = (fearLevel >= 8 || isPanting) ? 1.6 : (fearLevel >= 7 ? 2.2 : 3.0);

  const drawEye = (ex, ew) => {
    ctx.fillStyle = "#f8fafc";
    ctx.beginPath(); ctx.ellipse(ex, -4, ew, eyeH, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = ink; ctx.lineWidth = 2.0; ctx.stroke();
    if (!blink) {
      ctx.fillStyle = "#2b2019";
      ctx.beginPath(); ctx.arc(ex + 1.1, -4, pupilR + 0.8, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#090a0f";
      ctx.beginPath(); ctx.arc(ex + 1.1, -4, pupilR, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.arc(ex + 2.2, -5.8, 1.3, 0, Math.PI * 2); ctx.fill();
    }
  };
  drawEye(3, 6.2);
  drawEye(18, 5.4);

  if (isElder) {
    ctx.strokeStyle = "#242830"; ctx.lineWidth = 1.9;
    ctx.beginPath(); ctx.arc(3, -4, 7.6, 0, Math.PI * 2); ctx.arc(18, -4, 6.8, 0, Math.PI * 2); ctx.stroke();
  }

  ctx.strokeStyle = hair; ctx.lineWidth = 2.7; ctx.lineCap = "round";
  ctx.beginPath();
  if (scaredWide) {
    ctx.moveTo(-4, -13); ctx.quadraticCurveTo(3, -20, 9, -15);
    ctx.moveTo(13, -15); ctx.quadraticCurveTo(19, -20, 24, -13);
  } else {
    ctx.moveTo(-4, -14); ctx.lineTo(9, -15);
    ctx.moveTo(13, -15); ctx.lineTo(24, -14);
  }
  ctx.stroke();

  // Sweat drops when terrified or running!
  if (fearLevel >= 7 || isPanting) {
    const swY = -12 + ((t * 18) % 26);
    ctx.fillStyle = "rgba(185,236,255,0.9)";
    ctx.beginPath();
    ctx.moveTo(-14, swY - 5); ctx.quadraticCurveTo(-18, swY + 2, -14, swY + 4);
    ctx.quadraticCurveTo(-10, swY + 2, -14, swY - 5); ctx.fill();
  }

  // Panting open mouth + visible breath puff while running!
  const pantOpen = isPanting ? (4.2 + Math.abs(Math.sin(t * 7.2)) * 5.6) : 0;
  const mOpen = isSpeaking ? Math.max(pantOpen, 2.4 + mouthAmt * 10.0) : (isPanting ? pantOpen : (fearLevel >= 8 ? 4.8 : 1.4));
  const mW = isSpeaking ? (6.0 + mouthAmt * 2.4) : (isPanting ? 6.4 : 5.4);
  ctx.fillStyle = (isSpeaking || isPanting || fearLevel >= 8) ? "#4a191c" : "#784438";
  ctx.strokeStyle = ink; ctx.lineWidth = 1.7;
  ctx.beginPath(); ctx.ellipse(10, 15, mW, mOpen, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  if (isPanting) {
    // Visible rhythmic cold-night panting breath cloud!
    const puffPhase = (t * 2.3) % 1.0;
    if (puffPhase < 0.65) {
      const pa = (1.0 - puffPhase / 0.65) * 0.48;
      ctx.fillStyle = `rgba(225,240,255,${pa})`;
      ctx.beginPath();
      ctx.arc(22 + puffPhase * 28, 14 - puffPhase * 8, 5 + puffPhase * 12, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();

  // Front arm: pumps dynamically while running, holds torch ONLY if holdTorch == true!
  if (holdTorch) {
    const sweep = Math.sin(t * 2.0) * 14;
    const hx = 48 + sweep * 0.35, hy = -134 + bob + sweep * 0.4;
    ctx.strokeStyle = ink; ctx.lineWidth = 19; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(36, -144 + bob, hx, hy); ctx.stroke();
    ctx.strokeStyle = shirt; ctx.lineWidth = 13;
    ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(36, -144 + bob, hx, hy); ctx.stroke();
    ctx.fillStyle = skin; ctx.strokeStyle = ink; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(hx, hy, 6.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    ctx.fillStyle = "#36404d"; ctx.fillRect(hx - 2, hy - 5, 24, 10); ctx.strokeRect(hx - 2, hy - 5, 24, 10);
    const cone = ctx.createRadialGradient(hx + 24, hy, 6, hx + 260, hy + sweep * 2, 330);
    cone.addColorStop(0, `rgba(255,228,150,${0.36 * flicker})`);
    cone.addColorStop(0.55, `rgba(255,228,150,${0.12 * flicker})`);
    cone.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = cone;
    ctx.beginPath();
    ctx.moveTo(hx + 22, hy - 5); ctx.lineTo(hx + 460, hy - 120 + sweep * 2);
    ctx.lineTo(hx + 460, hy + 130 + sweep * 2); ctx.lineTo(hx + 22, hy + 5);
    ctx.closePath(); ctx.fill();
  } else {
    const hx = isRunning ? (32 + stride * 34) : (28 + stride * 12 + (isSpeaking ? 12 : 0));
    const hy = isRunning ? (-126 + bob + stride * 14) : (-106 + bob + (isSpeaking ? Math.sin(t * 6.0) * 8 : 0));
    ctx.strokeStyle = ink; ctx.lineWidth = 19; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(36, -138 + bob, hx, hy); ctx.stroke();
    ctx.strokeStyle = shirt; ctx.lineWidth = 13;
    ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(36, -138 + bob, hx, hy); ctx.stroke();
    ctx.fillStyle = skin; ctx.strokeStyle = ink; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(hx, hy, 6.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  }
  ctx.restore();
}

// ============================================================================
// 3. LOCKED GHOST ENTITY (WITH AGGRESSIVE CHASING LUNGE + 0.1s FLASH MODE!)
// ============================================================================
function drawLockedGhost(ghostDna, x, y, scale, t, isSpeaking, mouthAmt, alpha, facingLeft, isChasing) {
  ctx.save();
  ctx.translate(x, y + Math.sin(t * (isChasing ? 7.5 : 2.2)) * (isChasing ? 12 : 6));
  ctx.scale(facingLeft ? scale : -scale, scale);
  if (isChasing) {
    // Aggressive predatory forward chase tilt!
    ctx.rotate(-0.18);
  }
  ctx.globalAlpha = Math.max(0.28, Math.min(0.98, alpha));

  const gColor = ghostDna.garment_hex || "#dce6f0";
  const auraCol = isChasing ? "#ff6b78" : (ghostDna.aura_hex || "#8fd4f0");
  const eyeCol = ghostDna.eye_glow_hex || "#f0fcff";
  const sway = Math.sin(t * (isChasing ? 9.0 : 2.7)) * (isChasing ? 14 : 6);

  // Eerie ghostly motion afterimage trail while chasing!
  if (isChasing) {
    ctx.save();
    ctx.globalAlpha = 0.25;
    ctx.translate(32, 0);
    ctx.fillStyle = gColor;
    ctx.beginPath(); ctx.ellipse(0, -100, 42, 95, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }

  const aura = ctx.createRadialGradient(0, -115, 14, 0, -115, isChasing ? 145 : 115);
  aura.addColorStop(0, hexToRgba(auraCol, isChasing ? 0.42 : 0.32));
  aura.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = aura; ctx.beginPath(); ctx.arc(0, -115, isChasing ? 145 : 115, 0, Math.PI * 2); ctx.fill();

  ctx.fillStyle = gColor; ctx.strokeStyle = "#121a24"; ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(-26, -158); ctx.quadraticCurveTo(-46 + sway, -65, -54 - sway, 22);
  ctx.quadraticCurveTo(-18, 8, 0, 26); ctx.quadraticCurveTo(22, 10, 50 + sway, 22);
  ctx.quadraticCurveTo(42 - sway, -65, 26, -158); ctx.closePath(); ctx.fill(); ctx.stroke();

  // Outstretched clawing arms when actively chasing!
  if (isChasing) {
    ctx.strokeStyle = gColor; ctx.lineWidth = 11; ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(-22, -142); ctx.quadraticCurveTo(-68, -148 + Math.sin(t * 9) * 8, -102, -126);
    ctx.moveTo(14, -142); ctx.quadraticCurveTo(-40, -124 - Math.sin(t * 9) * 8, -82, -104);
    ctx.stroke();
  }

  // Wild streaming dark hair
  ctx.fillStyle = "#10141c";
  ctx.beginPath();
  ctx.moveTo(-32, -200);
  ctx.quadraticCurveTo(-44 + sway, -128, (isChasing ? 52 : -36) + sway, -64);
  ctx.lineTo((isChasing ? 88 : 36) + sway, -64);
  ctx.quadraticCurveTo(54 + sway, -128, 32, -200);
  ctx.arc(0, -200, 32, 0, Math.PI, true); ctx.fill();

  ctx.fillStyle = gColor; ctx.strokeStyle = "#141a24"; ctx.lineWidth = 2.3;
  ctx.beginPath(); ctx.ellipse(0, -194, 22, 28, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  ctx.fillStyle = "#12161f";
  ctx.beginPath();
  ctx.ellipse(-8, -198, 6.2, 4.6, 0, 0, Math.PI * 2);
  ctx.ellipse(8, -198, 6.2, 4.6, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = isChasing ? "#ffefef" : eyeCol;
  ctx.beginPath();
  ctx.arc(-8, -198, 2.8, 0, Math.PI * 2);
  ctx.arc(8, -198, 2.8, 0, Math.PI * 2); ctx.fill();

  if (isChasing || (isSpeaking && mouthAmt > 0.06)) {
    ctx.fillStyle = "#0b0d12";
    const hM = isChasing ? 13 : (3 + mouthAmt * 11);
    ctx.beginPath(); ctx.ellipse(0, -174, 8, hM, 0, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

function drawSfxPopup(word, beatAgeSec) {
  if (!word || beatAgeSec < 0 || beatAgeSec > 1.25) return;
  const p = beatAgeSec / 1.25;
  const alpha = p < 0.15 ? (p / 0.15) : Math.max(0, 1.0 - (p - 0.15) / 0.85);
  ctx.save();
  ctx.globalAlpha = alpha;
  const rx = 980, ry = 180;
  for (let i = 0; i < 3; i++) {
    const rad = 22 + ((p * 110 + i * 28) % 105);
    ctx.strokeStyle = "rgba(235, 64, 64, 0.72)";
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(rx, ry, rad, 0, Math.PI * 2); ctx.stroke();
  }
  ctx.font = "900 34px 'DejaVu Sans', sans-serif";
  ctx.textAlign = "center";
  ctx.lineWidth = 6; ctx.strokeStyle = "#0b0d12";
  ctx.strokeText(word, rx, ry + 12);
  ctx.fillStyle = "#ffde59";
  ctx.fillText(word, rx, ry + 12);
  ctx.restore();
}

// ============================================================================
// 4. MAIN 30-FPS SUB-SECOND SHOT DISPATCHER (0.1s TO ANY DURATION!)
// ============================================================================
window.renderFrame = function(frameIdx, totalFrames, cfg) {
  if (!SCENE_SEED || SCENE_SEED.sceneId !== cfg.scene_id) {
    initParticles(cfg.scene_id);
  }

  const fps = cfg.fps || 30;
  const t = frameIdx / fps;

  // 1. Lookup active dialogue line (for voice speaker, emotion & SFX pop)
  let activeLine = cfg.dialogues.length > 0 ? cfg.dialogues[0] : null;
  for (let i = 0; i < cfg.dialogues.length; i++) {
    const ev = cfg.dialogues[i];
    if (t >= ev.start_sec) activeLine = ev;
    if (t >= ev.start_sec && t <= ev.end_sec) break;
  }

  // 2. Lookup EXACT sub-second shot from shot_timeline (0.1s / 0.5s / 1s / 3s!)
  let activeShot = null;
  const timeline = cfg.shot_timeline || [];
  for (let i = 0; i < timeline.length; i++) {
    const sh = timeline[i];
    if (t >= sh.start_sec) activeShot = sh;
    if (t >= sh.start_sec && t < sh.end_sec) break;
  }

  const beat = activeShot ? activeShot.beat : (activeLine ? activeLine.visual_beat : "old_hall_interior");
  const holdTorch = activeShot ? !!activeShot.hold_torch : (activeLine ? !!activeLine.hold_torch : false);

  const speaker = activeLine ? (activeLine.voice_profile || "NARRATOR_MAIN") : "NARRATOR_MAIN";
  const isActivelyTalking = !!(activeLine && t >= activeLine.start_sec && t <= activeLine.end_sec);
  const emotion = activeLine ? (activeLine.emotion || "chilling_suspense") : "chilling_suspense";
  const sfxWord = activeLine ? (activeLine.sfx_pop_word || "") : "";
  const beatAge = activeLine ? (t - activeLine.start_sec) : 99;

  const mouthAmt = (cfg.lip_sync_envelope && frameIdx < cfg.lip_sync_envelope.length)
    ? cfg.lip_sync_envelope[frameIdx] : 0.0;

  const isHeroTalking = isActivelyTalking && speaker.startsWith("HERO_");
  const isElderTalking = isActivelyTalking && speaker.startsWith("ELDER_");
  const isSideTalking = isActivelyTalking && speaker.startsWith("SIDE_");
  const isGhostTalking = isActivelyTalking && speaker.startsWith("GHOST_");

  let fearLevel = cfg.emotion_intensity || 5;
  if (["trembling_fear", "panting_panic", "shocked_shout", "sudden_jolt"].includes(emotion)) {
    fearLevel = Math.max(fearLevel, 9);
  } else if (["nervous", "hushed_dread", "chilling_suspense", "whisper"].includes(emotion)) {
    fearLevel = Math.max(fearLevel, 6);
  }

  const flicker = 0.82 + 0.18 * Math.sin(t * 9.5);
  const ghostExists = (cfg.ghost_action && cfg.ghost_action !== "hidden") ||
    ["ghost_behind_hero", "ghost_reveal_closeup", "ghost_chasing_pursuit", "ghost_flash_01s"].includes(beat) ||
    isGhostTalking;

  // Draw exact story-matched background
  drawBeatBackground(beat, cfg.lighting, t, flicker, ghostExists);

  const elderDna = {
    gender: speaker === "ELDER_FEMALE" ? "female" : "male",
    skin_hex: "#cc9670", hair_hex: "#bfc4c9", shirt_hex: "#78695a",
    scarf_or_jacket_hex: "#4a3f37", pants_hex: "#30333b",
  };
  const sideDna = {
    gender: speaker === "SIDE_FEMALE" ? "female" : "male",
    skin_hex: "#d19b75", hair_hex: "#1c1f29", shirt_hex: "#4a5c4f",
    scarf_or_jacket_hex: "#333f36", pants_hex: "#282c36",
  };

  // ==================== COMPOSE EXACT SHOT ====================
  if (beat === "ghost_flash_01s") {
    // 0.1s - 0.2s subliminal horror jump-flash!
    const shakeX = Math.sin(t * 90) * 14;
    const shakeY = Math.cos(t * 85) * 10;
    drawLockedGhost(cfg.ghost_dna, 640 + shakeX, 950 + shakeY, 2.55, t, true, 0.9, 0.98, true, true);
    ctx.fillStyle = "rgba(255, 45, 55, 0.18)";
    ctx.fillRect(0, 0, W, H);
  } else if (beat === "hero_running_panting") {
    // HERO SPRINTING & PANTING (Clear visible face, heaving breath, fast scrolling chase!)
    drawOriginalCharacter(cfg.hero_dna, 660, 815, 1.56, t, {
      isRunning: true, isPanting: true, lookBack: false,
      isSpeaking: isHeroTalking, mouthAmt, fearLevel: 9, holdTorch, flicker, facingRight: true,
    });
  } else if (beat === "hero_running_lookback") {
    // HERO SPRINTING WHILE LOOKING BACK IN TERROR OVER SHOULDER!
    drawOriginalCharacter(cfg.hero_dna, 700, 815, 1.56, t, {
      isRunning: true, isPanting: true, lookBack: true,
      isSpeaking: isHeroTalking, mouthAmt, fearLevel: 9, holdTorch, flicker, facingRight: true,
    });
  } else if (beat === "ghost_chasing_pursuit") {
    // GHOST ACTIVELY CHASING RIGHT BEHIND (Aggressive lunge + outstretched arms!)
    drawLockedGhost(cfg.ghost_dna, 620, 745, 1.62, t, isGhostTalking, mouthAmt, 0.96, false, true);
  } else if (beat === "clue_object_closeup") {
    // Pure object close-up
  } else if (beat === "hero_shock_closeup") {
    drawOriginalCharacter(cfg.hero_dna, 580, 915, 1.82, t, {
      isPanting: (emotion === "panting_panic"), isSpeaking: isHeroTalking, mouthAmt,
      fearLevel: Math.max(8, fearLevel), holdTorch, flicker, facingRight: true,
    });
  } else if (beat === "elder_warning_closeup") {
    drawOriginalCharacter(elderDna, 640, 915, 1.82, t, {
      isSpeaking: isElderTalking, mouthAmt, fearLevel: Math.max(6, fearLevel),
      holdTorch: false, flicker, facingRight: false, isElder: true,
    });
  } else if (beat === "character_talk_closeup") {
    drawOriginalCharacter(sideDna, 640, 915, 1.82, t, {
      isSpeaking: isSideTalking, mouthAmt, fearLevel, holdTorch: false, flicker, facingRight: false,
    });
  } else if (beat === "ghost_reveal_closeup") {
    drawLockedGhost(cfg.ghost_dna, 640, 815, 1.85, t, isGhostTalking, mouthAmt, 0.95, true, false);
  } else if (beat === "ghost_behind_hero") {
    drawLockedGhost(cfg.ghost_dna, 310, 545, 0.88, t, false, 0, 0.82, false, false);
    drawOriginalCharacter(cfg.hero_dna, 780, 685, 1.24, t, {
      isSpeaking: isHeroTalking, mouthAmt, fearLevel: Math.max(6, fearLevel), holdTorch, flicker, facingRight: true,
    });
  } else if (beat === "door_or_window_scare") {
    if (ghostExists) {
      drawLockedGhost(cfg.ghost_dna, 855, 535, 0.78, t, isGhostTalking, mouthAmt, 0.78, true, false);
    }
    drawOriginalCharacter(cfg.hero_dna, 340, 685, 1.22, t, {
      isSpeaking: isHeroTalking, mouthAmt, fearLevel: Math.max(7, fearLevel), holdTorch, flicker, facingRight: true,
    });
  } else if (beat === "car_interior_night") {
    drawOriginalCharacter(cfg.hero_dna, 390, 775, 1.35, t, {
      isSpeaking: isHeroTalking, mouthAmt, fearLevel, holdTorch: false, flicker, facingRight: true,
    });
  } else {
    const walkBeats = new Set([
      "village_road_night", "village_day_street", "highway_night_road",
      "forest_path_night", "hostel_corridor_night", "hospital_or_office_corridor",
      "dark_stairs_search", "foggy_tracks_night",
    ]);
    drawOriginalCharacter(cfg.hero_dna, 420, 685, 1.22, t, {
      isWalking: walkBeats.has(beat), isPanting: (emotion === "panting_panic"),
      isSpeaking: isHeroTalking, mouthAmt, fearLevel, holdTorch, flicker, facingRight: true,
    });
    if (cfg.has_supporting_char && !beat.includes("dark_stairs") && !beat.includes("storeroom")) {
      drawOriginalCharacter(cfg.supporting_is_elder ? elderDna : sideDna, 845, 680, 1.18, t + 1.0, {
        isSpeaking: isSideTalking || isElderTalking, mouthAmt, fearLevel,
        holdTorch: false, flicker, facingRight: false, isElder: !!cfg.supporting_is_elder,
      });
    }
  }

  // Weather particles
  if (beat === "rainy_storm_night" || cfg.weather_fx === "heavy_rain") {
    ctx.strokeStyle = "rgba(210, 232, 250, 0.38)";
    ctx.lineWidth = 1.7;
    ctx.beginPath();
    for (const r of SCENE_SEED.rain) {
      const rx = (r.x - t * r.spd * 7 + W * 20) % W;
      const ry = (r.y + t * r.spd * 28) % H;
      ctx.moveTo(rx, ry); ctx.lineTo(rx - 6, ry + r.len);
    }
    ctx.stroke();
  } else if (!beat.includes("day") && beat !== "old_temple_or_ghat" && beat !== "ghost_flash_01s") {
    for (const d of SCENE_SEED.dust) {
      const dx = (d.x + Math.sin(t * d.spd + d.ph) * 20 + W) % W;
      const dy = (d.y - t * d.spd * 10 + H * 10) % H;
      const a = 0.22 + 0.22 * Math.sin(t * 2.0 + d.ph);
      ctx.fillStyle = `rgba(255,224,155,${a})`;
      ctx.beginPath(); ctx.arc(dx, dy, d.r, 0, Math.PI * 2); ctx.fill();
    }
  }

  const vig = ctx.createRadialGradient(W * 0.5, H * 0.48, 390, W * 0.5, H * 0.5, 840);
  vig.addColorStop(0, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(6, 10, 18, 0.28)");
  ctx.fillStyle = vig; ctx.fillRect(0, 0, W, H);

  drawSfxPopup(sfxWord, beatAge);

  ctx.fillStyle = "#080b10";
  ctx.fillRect(0, 0, W, 16);
  ctx.fillRect(0, H - 16, W, 16);
};
</script>
</body>
</html>
"""


def _render_single_scene(page, scene_cfg: dict, out_mp4: Path) -> None:
    fps = int(scene_cfg["fps"])
    total_frames = int(scene_cfg["total_frames"])
    vf_chain = "eq=gamma=1.08:brightness=0.01:contrast=1.06,unsharp=5:5:0.65:3:3:0.25,format=yuv420p"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
        "-vf", vf_chain,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-r", str(fps),
        "-movflags", "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    page.evaluate("cfg => { window.__SCENE_CFG = cfg; }", scene_cfg)

    t0 = time.time()
    try:
        for f_idx in range(total_frames):
            page.evaluate(f"window.renderFrame({f_idx}, {total_frames}, window.__SCENE_CFG)")
            jpg_bytes = page.screenshot(type="jpeg", quality=96)
            proc.stdin.write(jpg_bytes)
            if f_idx > 0 and f_idx % 300 == 0:
                pct = int((f_idx / total_frames) * 100)
                print(f"    -> Scene {scene_cfg['scene_id']:02d} (V4 Action-Cut 30-FPS): {pct}% ({f_idx}/{total_frames})")
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg video pipe failed for scene {scene_cfg['scene_id']} (code {ret})")

    elapsed = round(time.time() - t0, 1)
    print(f"[04_Animator] Scene {scene_cfg['scene_id']:02d} DONE -> {total_frames} frames @ {fps} FPS in {elapsed}s")


def render_all_animated_scenes() -> bool:
    script = json.loads((WORK_DIR / "01b_final_script.json").read_text(encoding="utf-8"))
    direction = json.loads((WORK_DIR / "02_direction_plan.json").read_text(encoding="utf-8"))
    timeline = json.loads((WORK_DIR / "03_audio_timeline.json").read_text(encoding="utf-8"))

    state = load_project_state()
    if state.get("animator_version") != "v4_dynamic_cuts":
        state["completed_scenes"] = []
        state["animator_version"] = "v4_dynamic_cuts"
        save_project_state(state)

    completed = set(state.get("completed_scenes", []))

    mc = direction["master_config"]
    anim_style = mc.get("ANIMATION_STYLE", "ANIM-01")
    style_palette = ANIMATION_STYLES.get(anim_style, ANIMATION_STYLES["ANIM-01"])["palette_bias"]
    hero_dna = direction["visual_dna_lock"]["hero"]
    ghost_dna = direction["visual_dna_lock"]["ghost"]

    script_map = {int(s["scene_id"]): s for s in script["scenes"]}
    dir_map = {int(d["scene_id"]): d for d in direction["scene_directions"]}

    html_path = WORK_DIR / "_quantum_canvas_engine.html"
    html_path.write_text(ANIMATION_ENGINE_HTML, encoding="utf-8")

    print(f"[04_Animator] Booting V4 Sub-Second Action-Cut {VIDEO_CONFIG['fps']}-FPS Cinema Engine...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu-sandbox"],
        )
        context = browser.new_context(
            viewport={"width": VIDEO_CONFIG["width"], "height": VIDEO_CONFIG["height"]},
            device_scale_factor=1,
        )
        page = context.new_page()
        page.goto(html_path.as_uri(), wait_until="load")

        for t_sc in timeline["scenes"]:
            sid = int(t_sc["scene_id"])
            out_mp4 = SCENES_DIR / f"scene_{sid:02d}.mp4"

            if sid in completed and out_mp4.exists() and out_mp4.stat().st_size > 15000:
                print(f"[04_Animator] Scene {sid:02d} already rendered (V4 checkpoint) -> skipping.")
                continue

            if should_checkpoint_exit(buffer_seconds=480):
                print(f"[04_Animator] Cloud time safety reached before Scene {sid:02d}. Saving checkpoint...")
                state["completed_scenes"] = sorted(completed)
                save_project_state(state)
                browser.close()
                return False

            sc_meta = script_map.get(sid, {})
            d_meta = dir_map.get(sid, {})
            light_code = d_meta.get("lighting_code", "LIGHT-03")
            light_obj = LIGHTING_CODES.get(light_code, LIGHTING_CODES["LIGHT-03"])

            speakers = {ev["voice_profile"] for ev in t_sc["dialogues"]}
            has_support = any(s.startswith(("SIDE_", "ELDER_")) for s in speakers)
            is_elder = any(s.startswith("ELDER_") for s in speakers)

            scene_cfg = {
                "scene_id": sid,
                "fps": VIDEO_CONFIG["fps"],
                "total_frames": t_sc["total_frames"],
                "style_palette": style_palette,
                "lighting": light_obj,
                "ghost_action": d_meta.get("ghost_action", "hidden"),
                "weather_fx": d_meta.get("weather_fx", "light_dust"),
                "emotion_intensity": int(sc_meta.get("emotion_intensity", 5)),
                "hero_dna": hero_dna,
                "ghost_dna": ghost_dna,
                "has_supporting_char": has_support,
                "supporting_is_elder": is_elder,
                "dialogues": t_sc["dialogues"],
                "shot_timeline": t_sc.get("shot_timeline", []),
                "lip_sync_envelope": t_sc["lip_sync_envelope"],
            }

            _render_single_scene(page, scene_cfg, out_mp4)
            completed.add(sid)
            state["completed_scenes"] = sorted(completed)
            save_project_state(state)

        browser.close()

    print(f"[04_Animator] ALL {len(timeline['scenes'])} V4 ACTION-CUT 30-FPS SCENES COMPLETE!")
    return True


if __name__ == "__main__":
    render_all_animated_scenes()
