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
# V2 QUANTUM CRISP 30-FPS 2D HORROR CINEMA ENGINE
# - Granny-Style Fresh Visible Interiors & Crisp Moonlit Exteriors (Zero Muddy Dark)
# - Signature Channel-Identity 2D Anime/Webtoon Characters (Fear Pupils, Sweat, Lip-Sync)
# - Intelligent Multi-Angle Camera Cuts (Hero CU, Room Search, Behind-Back Lurk, Ghost CU)
# ==============================================================================
ANIMATION_ENGINE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #141c26; }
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
  const rng = mulberry32(sceneId * 9187 + 421);
  const rain = [];
  for (let i = 0; i < 140; i++) {
    rain.push({ x: rng() * W, y: rng() * H, len: 22 + rng() * 26, spd: 20 + rng() * 14 });
  }
  const dust = [];
  for (let i = 0; i < 42; i++) {
    dust.push({ x: rng() * W, y: rng() * H, r: 1.4 + rng() * 2.2, ph: rng() * 6.28, spd: 0.35 + rng() * 0.7 });
  }
  const stars = [];
  for (let i = 0; i < 65; i++) {
    stars.push({ x: rng() * W, y: rng() * 250, r: 0.9 + rng() * 1.5, ph: rng() * 6.28 });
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
// 1. INTELLIGENT MULTI-ANGLE FILM CAMERA DIRECTOR (CUTS LIKE A REAL MOVIE!)
// ============================================================================
function pickCurrentShot(t, prog, cfg, activeSpeaker) {
  const plan = cfg.shot_plan || "suspense_hero_search_cuts";
  const aware = !!cfg.hero_aware_of_ghost;
  const ghostExists = cfg.ghost_action && cfg.ghost_action !== "hidden";

  // Priority 1: Speaker-driven dynamic film cross-cutting!
  if (activeSpeaker.startsWith("GHOST_") && ghostExists) {
    return (Math.floor(t / 3.8) % 2 === 0) ? "GHOST_CLOSEUP" : "FACEOFF_WIDE";
  }
  if (activeSpeaker.startsWith("HERO_")) {
    const cycle = Math.floor(t / 4.2) % 3;
    if (aware && ghostExists) {
      return cycle === 0 ? "HERO_CLOSEUP" : (cycle === 1 ? "OVER_SHOULDER_GHOST" : "FACEOFF_WIDE");
    }
    if (!aware && ghostExists) {
      return cycle === 0 ? "HERO_CLOSEUP" : (cycle === 1 ? "BEHIND_BACK_LURK" : "HERO_SEARCH_MEDIUM");
    }
    return cycle === 0 ? "HERO_CLOSEUP" : "HERO_SEARCH_MEDIUM";
  }
  if (activeSpeaker.startsWith("SIDE_") || activeSpeaker === "ELDER_MALE") {
    return (Math.floor(t / 4.5) % 2 === 0) ? "TWO_SHOT_DIALOGUE" : "HERO_CLOSEUP";
  }

  // Priority 2: Narrator / Atmospheric shot progression (changes every ~4.6 seconds)
  const beat = Math.floor(t / 4.6);

  if (plan === "intro_cinematic_establish") {
    const seq = ["ESTABLISH_WIDE", "HERO_SEARCH_MEDIUM", "HERO_CLOSEUP", "ESTABLISH_WIDE"];
    return seq[beat % seq.length];
  }
  if (plan === "behind_hero_lurk_cuts" && ghostExists && !aware) {
    // Viewer clearly sees ghost creeping BEHIND hero's back while hero searches ahead!
    const seq = ["HERO_SEARCH_MEDIUM", "BEHIND_BACK_LURK", "HERO_CLOSEUP", "BEHIND_BACK_LURK", "GHOST_PEEK_DETAIL"];
    return seq[beat % seq.length];
  }
  if ((plan === "ghost_reveal_cross_cuts" || plan === "climax_intense_faceoff") && ghostExists && aware) {
    const seq = ["FACEOFF_WIDE", "HERO_CLOSEUP", "GHOST_CLOSEUP", "OVER_SHOULDER_GHOST"];
    return seq[beat % seq.length];
  }
  if (plan === "dialogue_two_person_cuts" || cfg.has_supporting_char) {
    const seq = ["TWO_SHOT_DIALOGUE", "HERO_CLOSEUP", "ESTABLISH_WIDE"];
    return seq[beat % seq.length];
  }

  // Default suspense search cuts (clean, logical, never static)
  const seq = ["ESTABLISH_WIDE", "HERO_SEARCH_MEDIUM", "HERO_CLOSEUP", "ROOM_POV_SWEEP"];
  return seq[beat % seq.length];
}

// ============================================================================
// 2. GRANNY-STYLE CRISP CLEAR ENVIRONMENTS (WOOD, WALLS, DOORS, HAVELI, MOON)
// ============================================================================
function drawGrannyInterior(env, light, t, panX, flicker, doorAjar) {
  const wallBase = light.wall || "#554b41";
  const wallDark = shadeHex(wallBase, 0.72);
  const wallLight = shadeHex(wallBase, 1.15);
  const floorBase = light.floor || "#423429";

  // Crisp ceiling
  ctx.fillStyle = shadeHex(wallBase, 0.58);
  ctx.fillRect(-100, 0, W + 200, 125);

  // Back wall (clearly visible aged plaster & vintage vertical wallpaper stripes)
  ctx.fillStyle = wallBase;
  ctx.fillRect(-100, 115, W + 200, 420);

  // Clean subtle wallpaper stripes for crisp architectural texture
  ctx.fillStyle = shadeHex(wallBase, 0.90);
  for (let x = -80; x < W + 160; x += 46) {
    ctx.fillRect(x + panX * 0.4, 115, 16, 420);
  }

  // Aged Granny-house wall cracks & peeling plaster patches (sharp lines, zero blur!)
  ctx.strokeStyle = "#261f1b";
  ctx.lineWidth = 2.2;
  const crackXs = [190, 520, 990];
  for (const cx of crackXs) {
    ctx.beginPath();
    ctx.moveTo(cx + panX * 0.4, 155);
    ctx.lineTo(cx + 14 + panX * 0.4, 210);
    ctx.lineTo(cx - 8 + panX * 0.4, 265);
    ctx.lineTo(cx + 10 + panX * 0.4, 305);
    ctx.stroke();
  }

  // Crisp Wooden Baseboard Molding Trim
  ctx.fillStyle = "#2e221a";
  ctx.fillRect(-100, 515, W + 200, 22);
  ctx.strokeStyle = "#16100c";
  ctx.lineWidth = 2;
  ctx.strokeRect(-100, 515, W + 200, 22);

  // Crisp Granny Wooden Floorboards with Perspective Planks
  const fGrad = ctx.createLinearGradient(0, 535, 0, H);
  fGrad.addColorStop(0, floorBase);
  fGrad.addColorStop(1, shadeHex(floorBase, 1.25));
  ctx.fillStyle = fGrad;
  ctx.fillRect(-100, 535, W + 200, H - 520);

  ctx.strokeStyle = "#1c1510";
  ctx.lineWidth = 2;
  for (let i = -5; i <= 11; i++) {
    ctx.beginPath();
    ctx.moveTo(640 + i * 95 + panX * 0.4, 535);
    ctx.lineTo(640 + i * 175 + panX * 0.7, H);
    ctx.stroke();
  }
  for (const fy of [570, 615, 668]) {
    ctx.beginPath(); ctx.moveTo(-100, fy); ctx.lineTo(W + 100, fy); ctx.stroke();
  }

  // Centerpiece Wooden Door (Granny house classic — slightly ajar with dark gap!)
  const dx = 760 + panX * 0.45, dy = 185, dw = 175, dh = 350;
  // Dark doorway opening behind door
  ctx.fillStyle = "#11161f";
  ctx.fillRect(dx, dy, dw, dh);
  ctx.strokeStyle = "#261c15";
  ctx.lineWidth = 10;
  ctx.strokeRect(dx - 4, dy - 4, dw + 8, dh + 6);

  // Wooden door leaf (ajar or closed)
  const ajarShift = doorAjar ? 38 : 0;
  ctx.fillStyle = "#5c3e2b";
  ctx.fillRect(dx + ajarShift, dy, dw - ajarShift, dh);
  ctx.strokeStyle = "#1a110b";
  ctx.lineWidth = 3;
  ctx.strokeRect(dx + ajarShift, dy, dw - ajarShift, dh);
  // Door inset panels
  if (dw - ajarShift > 60) {
    ctx.strokeStyle = "#3a2518";
    ctx.lineWidth = 3;
    ctx.strokeRect(dx + ajarShift + 18, dy + 22, dw - ajarShift - 36, 130);
    ctx.strokeRect(dx + ajarShift + 18, dy + 178, dw - ajarShift - 36, 145);
    // Brass doorknob
    ctx.fillStyle = "#d9ad5b";
    ctx.beginPath(); ctx.arc(dx + ajarShift + 22, dy + 195, 7, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#1a110b"; ctx.lineWidth = 1.5; ctx.stroke();
  }

  // Tall Moonlit Window on Left Wall (casts crisp cool blue light into room)
  const wx = 170 + panX * 0.45, wy = 185, ww = 165, wh = 225;
  ctx.fillStyle = "#263c59";
  ctx.fillRect(wx, wy, ww, wh);
  // Crisp moon visible outside window
  ctx.fillStyle = "#e8f3ff";
  ctx.beginPath(); ctx.arc(wx + 115, wy + 62, 22, 0, Math.PI * 2); ctx.fill();
  // Window wooden mullions
  ctx.strokeStyle = "#261d17";
  ctx.lineWidth = 8;
  ctx.strokeRect(wx, wy, ww, wh);
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(wx + ww / 2, wy); ctx.lineTo(wx + ww / 2, wy + wh);
  ctx.moveTo(wx, wy + wh / 2); ctx.lineTo(wx + ww, wy + wh / 2);
  ctx.stroke();

  // Vintage Framed Wall Portrait & Antique Pendulum Clock
  const px = 475 + panX * 0.45;
  ctx.fillStyle = "#3d2c1e";
  ctx.fillRect(px, 210, 115, 145);
  ctx.fillStyle = "#696158";
  ctx.fillRect(px + 12, 222, 91, 121);
  // Eerie silhouette inside antique frame
  ctx.fillStyle = "#2a2724";
  ctx.beginPath(); ctx.arc(px + 57, 266, 20, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(px + 57, 326, 32, 34, 0, Math.PI, 0); ctx.fill();
  ctx.strokeStyle = "#1c140d"; ctx.lineWidth = 3;
  ctx.strokeRect(px, 210, 115, 145);

  if (env === "old_room_lantern") {
    // Antique Wooden Table & Ticking Wall Clock
    const cx = 1045 + panX * 0.45;
    ctx.fillStyle = "#4d3322";
    ctx.fillRect(cx - 28, 210, 56, 130);
    ctx.strokeStyle = "#1b110a"; ctx.lineWidth = 3; ctx.strokeRect(cx - 28, 210, 56, 130);
    ctx.fillStyle = "#e6dcc8";
    ctx.beginPath(); ctx.arc(cx, 245, 22, 0, Math.PI * 2); ctx.fill();
    ctx.stroke();
    // Swinging brass pendulum
    const pend = Math.sin(t * 3.14) * 10;
    ctx.strokeStyle = "#d9ad5b"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(cx, 275); ctx.lineTo(cx + pend, 322); ctx.stroke();
    ctx.fillStyle = "#d9ad5b";
    ctx.beginPath(); ctx.arc(cx + pend, 322, 7, 0, Math.PI * 2); ctx.fill();
  }

  // Hanging Warm Ceiling Bulb (signature crisp Granny-house lighting!)
  const bx = 580 + panX * 0.35 + Math.sin(t * 1.6) * 5;
  ctx.strokeStyle = "#141418"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(580 + panX * 0.35, 0); ctx.lineTo(bx, 118); ctx.stroke();
  ctx.fillStyle = "#323842";
  ctx.beginPath(); ctx.moveTo(bx - 22, 118); ctx.lineTo(bx + 22, 118); ctx.lineTo(bx + 12, 102); ctx.lineTo(bx - 12, 102); ctx.closePath(); ctx.fill();

  const bGlow = 0.78 + 0.22 * flicker;
  ctx.fillStyle = "#fff5cc";
  ctx.beginPath(); ctx.arc(bx, 126, 9, 0, Math.PI * 2); ctx.fill();

  const cone = ctx.createRadialGradient(bx, 130, 12, bx, 340, 440);
  cone.addColorStop(0, hexToRgba(light.practical || "#ffd787", 0.34 * bGlow));
  cone.addColorStop(0.55, hexToRgba(light.practical || "#ffd787", 0.11 * bGlow));
  cone.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = cone;
  ctx.fillRect(0, 0, W, H);
}

function drawCrispOutdoor(env, stylePal, light, t, panX, flicker, lightningFlash) {
  // Crisp visible moonlit night sky
  const grad = ctx.createLinearGradient(0, 0, 0, 520);
  grad.addColorStop(0, stylePal.sky_top);
  grad.addColorStop(0.6, stylePal.sky_bot);
  grad.addColorStop(1, light.ambient);
  ctx.fillStyle = grad;
  ctx.fillRect(-100, 0, W + 200, H);

  // Stars
  for (const s of SCENE_SEED.stars) {
    const a = 0.4 + 0.4 * Math.sin(t * 1.9 + s.ph);
    ctx.fillStyle = `rgba(235,245,255,${a})`;
    ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
  }

  // Crisp glowing full moon
  const mx = 980 + panX * 0.1, my = 128;
  const halo = ctx.createRadialGradient(mx, my, 28, mx, my, 250);
  halo.addColorStop(0, "rgba(242,250,255,0.95)");
  halo.addColorStop(0.22, hexToRgba(light.rim, 0.42));
  halo.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = halo;
  ctx.beginPath(); ctx.arc(mx, my, 250, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#f4f9ff";
  ctx.beginPath(); ctx.arc(mx, my, 40, 0, Math.PI * 2); ctx.fill();

  // Distant clean hills
  ctx.fillStyle = shadeHex(light.ambient, 0.72);
  ctx.beginPath();
  ctx.moveTo(-100, 520);
  for (let x = -100; x <= W + 150; x += 90) {
    ctx.lineTo(x + panX * 0.2, 430 + Math.sin(x * 0.008) * 34);
  }
  ctx.lineTo(W + 150, H); ctx.lineTo(-100, H); ctx.closePath(); ctx.fill();

  // Crisp Indian Haveli / Station / Courtyard landmark
  if (env === "haunted_haveli_exterior" || env === "misty_village_road" || env === "abandoned_courtyard_well") {
    const hx = 560 + panX * 0.42, hy = 155;
    ctx.fillStyle = "#3a4654";
    ctx.fillRect(hx, hy + 70, 520, 305);
    ctx.fillStyle = "#465566";
    ctx.fillRect(hx + 35, hy + 18, 135, 58);
    ctx.fillRect(hx + 350, hy + 18, 135, 58);
    ctx.beginPath(); ctx.arc(hx + 260, hy + 70, 62, Math.PI, 0); ctx.fill();

    // Crisp architectural ink lines & moonlight rim
    ctx.strokeStyle = "#161d26";
    ctx.lineWidth = 3;
    ctx.strokeRect(hx, hy + 70, 520, 305);
    ctx.strokeStyle = hexToRgba(light.rim, 0.75);
    ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(hx, hy + 70); ctx.lineTo(hx + 520, hy + 70); ctx.stroke();

    // Arched glowing windows
    [70, 165, 315, 410].forEach((ox, i) => {
      ctx.fillStyle = i === 1 ? hexToRgba(light.practical, 0.55 + flicker * 0.35) : "#192330";
      ctx.beginPath();
      ctx.moveTo(hx + ox, hy + 195);
      ctx.lineTo(hx + ox, hy + 132);
      ctx.quadraticCurveTo(hx + ox + 22, hy + 108, hx + ox + 44, hy + 132);
      ctx.lineTo(hx + ox + 44, hy + 195);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#161d26"; ctx.lineWidth = 2.5; ctx.stroke();
    });

    // Main arched haveli gate
    ctx.fillStyle = "#121924";
    ctx.beginPath();
    ctx.moveTo(hx + 205, hy + 375);
    ctx.lineTo(hx + 205, hy + 245);
    ctx.quadraticCurveTo(hx + 260, hy + 195, hx + 315, hy + 245);
    ctx.lineTo(hx + 315, hy + 375);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = hexToRgba(light.rim, 0.65); ctx.lineWidth = 3; ctx.stroke();
  } else if (env === "lonely_railway_station") {
    const sx = 150 + panX * 0.4;
    ctx.fillStyle = "#3c4957";
    ctx.fillRect(sx, 250, 820, 26);
    for (let p = 0; p < 4; p++) ctx.fillRect(sx + 70 + p * 210, 276, 18, 250);
    // Warm crisp platform lamp
    const lx = sx + 380, ly = 290;
    const lg = ctx.createRadialGradient(lx, ly, 6, lx, ly, 210);
    lg.addColorStop(0, hexToRgba(light.practical, 0.72 * (0.8 + flicker * 0.2)));
    lg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = lg;
    ctx.beginPath(); ctx.arc(lx, ly, 210, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#fff4c2";
    ctx.beginPath(); ctx.arc(lx, ly, 10, 0, Math.PI * 2); ctx.fill();
  }

  // Crisp Swaying Banyan Trees framing edges
  const drawTree = (tx, ty, sc) => {
    const sw = Math.sin(t * 1.2 + tx) * 6;
    ctx.save(); ctx.translate(tx + panX * 0.65, ty); ctx.scale(sc, sc);
    ctx.fillStyle = "#243038";
    ctx.beginPath(); ctx.moveTo(-36, 0); ctx.quadraticCurveTo(-18, -160, -14, -300); ctx.lineTo(20, -300); ctx.quadraticCurveTo(26, -160, 44, 0); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "#10161c"; ctx.lineWidth = 3; ctx.stroke();
    ctx.fillStyle = "#1e303b";
    [[-75,-290,88],[0,-335,112],[78,-285,92]].forEach(([px, py, pr]) => {
      ctx.beginPath(); ctx.arc(px + sw * 0.4, py, pr, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = hexToRgba(light.rim, 0.38); ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(px + sw * 0.4, py, pr, -Math.PI * 0.8, -Math.PI * 0.2); ctx.stroke();
    });
    ctx.restore();
  };
  drawTree(95, 555, 1.0);
  drawTree(1185, 565, 0.96);

  // Crisp Earthy Ground & Moonlit Road (clearly visible, never black)
  const gGrad = ctx.createLinearGradient(0, 515, 0, H);
  gGrad.addColorStop(0, "#2f3c47");
  gGrad.addColorStop(0.5, "#3b434a");
  gGrad.addColorStop(1, "#2c3138");
  ctx.fillStyle = gGrad;
  ctx.fillRect(-100, 515, W + 200, H - 500);

  ctx.fillStyle = "rgba(155, 168, 170, 0.28)";
  ctx.beginPath();
  ctx.moveTo(160, H);
  ctx.quadraticCurveTo(460, 585, 760 + panX * 0.4, 520);
  ctx.lineTo(895 + panX * 0.4, 520);
  ctx.quadraticCurveTo(680, 595, 585, H);
  ctx.closePath(); ctx.fill();

  if (lightningFlash > 0.02) {
    ctx.fillStyle = `rgba(225, 242, 255, ${lightningFlash * 0.48})`;
    ctx.fillRect(0, 0, W, H);
  }
}

function drawEnvironment(env, stylePal, light, t, panX, flicker, lightningFlash, doorAjar) {
  if (env === "granny_wooden_hallway" || env === "dark_corridor_interior" || env === "old_room_lantern") {
    drawGrannyInterior(env, light, t, panX, flicker, doorAjar);
  } else {
    drawCrispOutdoor(env, stylePal, light, t, panX, flicker, lightningFlash);
  }
}

// ============================================================================
// 3. SIGNATURE CHANNEL-IDENTITY 2D ANIME/WEBTOON CHARACTER (CRISP & EXPRESSIVE)
// ============================================================================
function drawSignatureCharacter(dna, x, y, scale, t, action, isSpeaking, mouthAmt, fearLevel, flicker, facingRight) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(facingRight ? scale : -scale, scale);

  const isWalking = (action === "walking_cautiously" || action === "running_away");
  const wSpd = action === "running_away" ? 10.0 : 4.6;
  const stride = isWalking ? Math.sin(t * wSpd) : 0;
  const bob = isWalking ? Math.abs(Math.cos(t * wSpd)) * -7 : Math.sin(t * 2.2) * 2.4;
  const breath = Math.sin(t * (fearLevel >= 6 ? 4.4 : 2.3)) * 2.5;
  const tremble = (fearLevel >= 7 || action === "freezing_in_fear") ? Math.sin(t * 30) * 1.5 : 0;

  const skin = dna.skin_hex || "#d9a37c";
  const skinShadow = shadeHex(skin, 0.80);
  const shirt = dna.shirt_hex || "#3d5e73";
  const shirtShadow = shadeHex(shirt, 0.74);
  const jacket = dna.scarf_or_jacket_hex || "#7a463b";
  const pants = dna.pants_hex || "#28303d";
  const hair = dna.hair_hex || "#181a24";
  const ink = "#0e121a";

  // Crisp ground shadow
  ctx.fillStyle = "rgba(8,10,16,0.42)";
  ctx.beginPath(); ctx.ellipse(0, 8, 44, 11, 0, 0, Math.PI * 2); ctx.fill();

  // Articulated Legs with Crisp Ink Outline
  const drawLeg = (lx, footX) => {
    ctx.strokeStyle = ink; ctx.lineWidth = 27; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(lx, -88 + bob); ctx.lineTo(footX, -4); ctx.stroke();
    ctx.strokeStyle = pants; ctx.lineWidth = 21;
    ctx.beginPath(); ctx.moveTo(lx, -88 + bob); ctx.lineTo(footX, -4); ctx.stroke();
    // Shoe
    ctx.fillStyle = "#1b1e26";
    ctx.beginPath(); ctx.ellipse(footX + 7, 1, 16, 7, 0, 0, Math.PI * 2); ctx.fill();
  };
  drawLeg(-9, -14 - stride * 24);
  drawLeg(11, 14 + stride * 24);

  // Cel-Shaded Torso (Signature Jacket + Shirt Collar)
  ctx.fillStyle = shirt;
  ctx.strokeStyle = ink; ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.roundRect(-30 + tremble, -192 + bob - breath * 0.4, 60, 112, 16);
  ctx.fill();
  // Cel shadow side of torso
  ctx.fillStyle = shirtShadow;
  ctx.beginPath();
  ctx.roundRect(-30 + tremble, -192 + bob - breath * 0.4, 24, 112, [16, 0, 0, 16]);
  ctx.fill();
  ctx.strokeStyle = ink; ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.roundRect(-30 + tremble, -192 + bob - breath * 0.4, 60, 112, 16);
  ctx.stroke();

  // Signature Channel Scarf / Open Jacket Trim (gives memorable visual brand identity!)
  ctx.fillStyle = jacket;
  ctx.beginPath();
  ctx.roundRect(-28 + tremble, -194 + bob, 56, 24, 10);
  ctx.fill(); ctx.stroke();
  // Hanging scarf tail fluttering gently
  const scarfFlow = Math.sin(t * 2.8) * 6;
  ctx.beginPath();
  ctx.moveTo(-18 + tremble, -172 + bob);
  ctx.quadraticCurveTo(-30 + scarfFlow, -140 + bob, -22 + scarfFlow * 1.2, -116 + bob);
  ctx.lineTo(-8 + scarfFlow * 1.2, -116 + bob);
  ctx.quadraticCurveTo(-14 + scarfFlow, -140 + bob, -4 + tremble, -172 + bob);
  ctx.closePath(); ctx.fill(); ctx.stroke();

  // Back Arm
  ctx.strokeStyle = ink; ctx.lineWidth = 20; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(-24, -170 + bob); ctx.lineTo(-36 - stride * 16, -112 + bob); ctx.stroke();
  ctx.strokeStyle = shirtShadow; ctx.lineWidth = 14;
  ctx.beginPath(); ctx.moveTo(-24, -170 + bob); ctx.lineTo(-36 - stride * 16, -112 + bob); ctx.stroke();

  // ==================== EXPRESSIVE SIGNATURE ANIME/WEBTOON HEAD ====================
  const headRot = action === "looking_back_shocked" ? -0.15 : Math.sin(t * 1.4) * 0.035;
  ctx.save();
  ctx.translate(tremble, -224 + bob);
  ctx.rotate(headRot);

  // Neck + neck shadow
  ctx.fillStyle = skinShadow;
  ctx.strokeStyle = ink; ctx.lineWidth = 2.6;
  ctx.fillRect(-10, 14, 20, 22);
  ctx.strokeRect(-10, 14, 20, 22);

  // Back hair silhouette (longer if female)
  ctx.fillStyle = hair;
  if (dna.gender === "female") {
    ctx.beginPath();
    ctx.moveTo(-30, -14); ctx.quadraticCurveTo(-40, 20, -28, 52);
    ctx.lineTo(14, 48); ctx.quadraticCurveTo(26, 20, 26, -14);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  }

  // Structured Jawline & Crisp Cel-Shaded Face
  ctx.fillStyle = skin;
  ctx.beginPath();
  ctx.moveTo(-26, -14);
  ctx.quadraticCurveTo(-28, 16, -4, 30);
  ctx.quadraticCurveTo(18, 28, 28, 8);
  ctx.quadraticCurveTo(30, -16, 22, -28);
  ctx.quadraticCurveTo(0, -38, -26, -14);
  ctx.closePath();
  ctx.fill();
  // Cheek cel-shading (gives crisp 2D illustrated depth)
  ctx.fillStyle = skinShadow;
  ctx.beginPath();
  ctx.moveTo(-26, -12);
  ctx.quadraticCurveTo(-27, 16, -4, 29);
  ctx.quadraticCurveTo(-12, 10, -12, -14);
  ctx.closePath(); ctx.fill();

  // Warm crisp face light from lantern/lamp
  const fGlow = ctx.createRadialGradient(22, 4, 2, 10, 0, 36);
  fGlow.addColorStop(0, hexToRgba(dna.prop_glow_hex || "#ffd06b", 0.30 * (0.85 + flicker * 0.15)));
  fGlow.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = fGlow;
  ctx.fill();

  // Crisp face outline
  ctx.strokeStyle = ink; ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.moveTo(-26, -14);
  ctx.quadraticCurveTo(-28, 16, -4, 30);
  ctx.quadraticCurveTo(18, 28, 28, 8);
  ctx.quadraticCurveTo(30, -16, 22, -28);
  ctx.quadraticCurveTo(0, -38, -26, -14);
  ctx.closePath(); ctx.stroke();

  // Ear
  ctx.fillStyle = skin;
  ctx.beginPath(); ctx.ellipse(-25, 2, 6, 9, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  // Stylized Layered Hair + Crisp Gloss Rim Highlight
  ctx.fillStyle = hair;
  ctx.beginPath();
  ctx.moveTo(-29, -8);
  ctx.quadraticCurveTo(-34, -36, 0, -40);
  ctx.quadraticCurveTo(34, -36, 29, -12);
  // Stylized bangs sweeping across forehead
  ctx.lineTo(18, -22); ctx.lineTo(12, -11); ctx.lineTo(2, -23);
  ctx.lineTo(-8, -10); ctx.lineTo(-17, -21);
  ctx.closePath();
  ctx.fill(); ctx.stroke();
  // Hair rim highlight
  ctx.strokeStyle = "rgba(160, 200, 240, 0.45)";
  ctx.lineWidth = 2.2;
  ctx.beginPath(); ctx.arc(0, -24, 23, -Math.PI * 0.82, -Math.PI * 0.18); ctx.stroke();

  // EXPRESSIVE ANIME EYES (Pupils shrink in terror! Eyelids blink naturally!)
  const blink = (Math.sin(t * 0.95) > 0.965);
  const scaredWide = fearLevel >= 6;
  const eyeH = blink ? 1.2 : (scaredWide ? 7.4 : 5.4);
  const pupilR = fearLevel >= 8 ? 1.7 : (fearLevel >= 6 ? 2.2 : 3.0); // Shrunk pupils = real horror emotion!

  const drawEye = (ex, ew) => {
    ctx.fillStyle = "#f7f9fc";
    ctx.beginPath(); ctx.ellipse(ex, -4, ew, eyeH, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = ink; ctx.lineWidth = 2.0; ctx.stroke();
    if (!blink) {
      // Iris + shrunk horror pupil + crisp specular eye-catchlight
      ctx.fillStyle = "#2b2019";
      ctx.beginPath(); ctx.arc(ex + 1.2, -4, pupilR + 0.9, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#090a0f";
      ctx.beginPath(); ctx.arc(ex + 1.2, -4, pupilR, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.arc(ex + 2.4, -6, 1.3, 0, Math.PI * 2); ctx.fill();
    }
  };
  drawEye(3, 6.2);
  drawEye(18, 5.4);

  // Expressive Raised/Furrowed Fear Eyebrows
  ctx.strokeStyle = hair; ctx.lineWidth = 2.8; ctx.lineCap = "round";
  if (scaredWide) {
    ctx.beginPath();
    ctx.moveTo(-4, -13); ctx.quadraticCurveTo(3, -19, 9, -15);
    ctx.moveTo(13, -15); ctx.quadraticCurveTo(19, -19, 24, -13);
    ctx.stroke();
  } else {
    ctx.beginPath();
    ctx.moveTo(-4, -14); ctx.lineTo(9, -15);
    ctx.moveTo(13, -15); ctx.lineTo(24, -14);
    ctx.stroke();
  }

  // Nose shadow
  ctx.strokeStyle = skinShadow; ctx.lineWidth = 2.0;
  ctx.beginPath(); ctx.moveTo(12, -1); ctx.lineTo(15, 6); ctx.lineTo(11, 7); ctx.stroke();

  // Animated Fear Sweat Drop on Temple when scared!
  if (fearLevel >= 6) {
    const swY = -12 + ((t * 14) % 24);
    ctx.fillStyle = "rgba(180, 232, 255, 0.85)";
    ctx.strokeStyle = "#3a6985"; ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(-14, swY - 6);
    ctx.quadraticCurveTo(-18, swY + 2, -14, swY + 4);
    ctx.quadraticCurveTo(-10, swY + 2, -14, swY - 6);
    ctx.fill(); ctx.stroke();
  }

  // REAL AUDIO-DRIVEN LIP-SYNC MOUTH (Gasps open in terror too!)
  const mOpen = isSpeaking ? (2.5 + mouthAmt * 10.5) : (fearLevel >= 8 ? 5.2 : 1.4);
  const mW = isSpeaking ? (6.2 + mouthAmt * 2.5) : (fearLevel >= 8 ? 5.8 : 5.5);
  ctx.fillStyle = (isSpeaking || fearLevel >= 8) ? "#4a191c" : "#784438";
  ctx.strokeStyle = ink; ctx.lineWidth = 1.8;
  ctx.beginPath(); ctx.ellipse(10, 15, mW, mOpen, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  if (mOpen > 4.5) {
    // Upper teeth glint for expressive horror realism
    ctx.fillStyle = "#f2eee6";
    ctx.fillRect(10 - mW * 0.55, 15 - mOpen * 0.72, mW * 1.1, 2.5);
  }

  ctx.restore();

  // Front Arm + Crisp Lantern / Flashlight Prop
  const sweep = (action === "standing_sweeping_light" || action === "investigating_clue")
    ? Math.sin(t * 2.1) * 18 : Math.sin(t * 2.5) * 5;
  const handX = 48 + sweep * 0.4;
  const handY = -132 + bob + sweep * 0.45;

  ctx.strokeStyle = ink; ctx.lineWidth = 20; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(38, -142 + bob, handX, handY); ctx.stroke();
  ctx.strokeStyle = shirt; ctx.lineWidth = 14;
  ctx.beginPath(); ctx.moveTo(22, -168 + bob); ctx.quadraticCurveTo(38, -142 + bob, handX, handY); ctx.stroke();

  // Hand
  ctx.fillStyle = skin; ctx.strokeStyle = ink; ctx.lineWidth = 2.2;
  ctx.beginPath(); ctx.arc(handX, handY, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  const glowCol = dna.prop_glow_hex || "#ffd06b";
  const flk = 0.86 + 0.14 * Math.sin(t * 16.5) * flicker;

  if (dna.prop_type === "flashlight") {
    ctx.fillStyle = "#3a4554"; ctx.strokeStyle = ink; ctx.lineWidth = 2.2;
    ctx.fillRect(handX - 3, handY - 6, 26, 12); ctx.strokeRect(handX - 3, handY - 6, 26, 12);
    const cone = ctx.createRadialGradient(handX + 24, handY, 6, handX + 270, handY + sweep * 2, 340);
    cone.addColorStop(0, hexToRgba(glowCol, 0.36 * flk));
    cone.addColorStop(0.55, hexToRgba(glowCol, 0.12 * flk));
    cone.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = cone;
    ctx.beginPath();
    ctx.moveTo(handX + 22, handY - 5);
    ctx.lineTo(handX + 470, handY - 125 + sweep * 2.2);
    ctx.lineTo(handX + 470, handY + 135 + sweep * 2.2);
    ctx.lineTo(handX + 22, handY + 5);
    ctx.closePath(); ctx.fill();
  } else {
    const lx = handX + 2, ly = handY + 34;
    const rad = ctx.createRadialGradient(lx, ly, 6, lx, ly, 210);
    rad.addColorStop(0, hexToRgba(glowCol, 0.62 * flk));
    rad.addColorStop(0.35, hexToRgba(glowCol, 0.20 * flk));
    rad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = rad;
    ctx.beginPath(); ctx.arc(lx, ly, 210, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#5e4926"; ctx.strokeStyle = ink; ctx.lineWidth = 2.5;
    ctx.fillRect(lx - 11, ly - 17, 22, 32); ctx.strokeRect(lx - 11, ly - 17, 22, 32);
    ctx.fillStyle = "#fff5c2";
    ctx.beginPath(); ctx.ellipse(lx, ly, 6, 10 * flk, 0, 0, Math.PI * 2); ctx.fill();
  }

  ctx.restore();
}

// ============================================================================
// 4. LOCKED CONSISTENT 2D HORROR GHOST (CRISP, EERIE, NEVER CHANGES FORM)
// ============================================================================
function drawLockedGhost(ghostDna, x, y, scale, t, isGhostSpeaking, mouthAmt, alpha, facingLeft) {
  ctx.save();
  ctx.translate(x, y + Math.sin(t * 2.4) * 8);
  ctx.scale(facingLeft ? scale : -scale, scale);
  ctx.globalAlpha = Math.max(0.25, Math.min(0.98, alpha));

  const gColor = ghostDna.garment_hex || "#dce6f0";
  const gShadow = shadeHex(gColor, 0.68);
  const auraCol = ghostDna.aura_hex || "#8fd4f0";
  const eyeCol = ghostDna.eye_glow_hex || "#f0fcff";
  const sway = Math.sin(t * 2.9) * 7;

  // Cold eerie rim aura
  const auraR = 115 + (isGhostSpeaking ? mouthAmt * 28 : 0);
  const aura = ctx.createRadialGradient(0, -115, 14, 0, -115, auraR);
  aura.addColorStop(0, hexToRgba(auraCol, 0.34));
  aura.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = aura;
  ctx.beginPath(); ctx.arc(0, -115, auraR, 0, Math.PI * 2); ctx.fill();

  // Flowing ghostly saree / shroud with crisp cel-shaded folds
  ctx.fillStyle = gColor;
  ctx.strokeStyle = "#121a24"; ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(-26, -158);
  ctx.quadraticCurveTo(-48 + sway, -65, -56 - sway, 22);
  ctx.quadraticCurveTo(-18, 8, 0, 26);
  ctx.quadraticCurveTo(22, 10, 52 + sway, 22);
  ctx.quadraticCurveTo(44 - sway, -65, 26, -158);
  ctx.closePath(); ctx.fill(); ctx.stroke();

  // Draped fold shadow
  ctx.fillStyle = gShadow;
  ctx.beginPath();
  ctx.moveTo(-22, -154); ctx.quadraticCurveTo(-30 + sway, -60, -34, 14);
  ctx.lineTo(-10, 18); ctx.quadraticCurveTo(-8, -60, -6, -154);
  ctx.closePath(); ctx.fill();

  // Long pale eerie arms reaching slightly forward
  ctx.strokeStyle = gColor; ctx.lineWidth = 10; ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(-24, -142); ctx.quadraticCurveTo(-60, -118 + Math.sin(t * 2.6) * 7, -74, -92);
  ctx.moveTo(22, -142); ctx.quadraticCurveTo(54, -118 - Math.sin(t * 2.6) * 7, 62, -90);
  ctx.stroke();

  // Cascading dark hair (locked Ghost DNA)
  ctx.fillStyle = "#10141c";
  ctx.beginPath();
  ctx.moveTo(-32, -200);
  ctx.quadraticCurveTo(-46 + sway, -128, -38 + sway, -64);
  ctx.lineTo(38 + sway, -64);
  ctx.quadraticCurveTo(46 + sway, -128, 32, -200);
  ctx.arc(0, -200, 32, 0, Math.PI, true);
  ctx.fill();

  // Pale haunting sculpted face
  ctx.fillStyle = gColor;
  ctx.strokeStyle = "#141a24"; ctx.lineWidth = 2.4;
  ctx.beginPath(); ctx.ellipse(0, -194, 22, 28, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  // Dark hollow eye sockets + crisp piercing glowing eyes
  ctx.fillStyle = "#12161f";
  ctx.beginPath();
  ctx.ellipse(-8, -198, 6.2, 4.4, 0, 0, Math.PI * 2);
  ctx.ellipse(8, -198, 6.2, 4.4, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = eyeCol;
  ctx.beginPath();
  ctx.arc(-8, -198, 2.7, 0, Math.PI * 2);
  ctx.arc(8, -198, 2.7, 0, Math.PI * 2);
  ctx.fill();

  // Ghost mouth opens hauntingly while speaking
  if (isGhostSpeaking && mouthAmt > 0.06) {
    ctx.fillStyle = "#0b0d12";
    ctx.beginPath();
    ctx.ellipse(0, -176, 6 + mouthAmt * 5, 3 + mouthAmt * 12, 0, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.strokeStyle = "#222936"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(-7, -176); ctx.quadraticCurveTo(0, -173, 7, -176); ctx.stroke();
  }

  ctx.restore();
}

function drawCrispWeather(weather, light, t, scarePulse) {
  if (weather === "heavy_rain" || weather === "drizzle_lightning") {
    ctx.strokeStyle = "rgba(210, 232, 250, 0.36)";
    ctx.lineWidth = weather === "heavy_rain" ? 1.8 : 1.2;
    ctx.beginPath();
    for (const r of SCENE_SEED.rain) {
      const rx = (r.x - t * r.spd * 7 + W * 20) % W;
      const ry = (r.y + t * r.spd * 28) % H;
      ctx.moveTo(rx, ry); ctx.lineTo(rx - 6, ry + r.len);
    }
    ctx.stroke();
  }

  // Subtle floating dust motes catching light (keeps scene crisp, zero muddy fog blur!)
  for (const d of SCENE_SEED.dust) {
    const dx = (d.x + Math.sin(t * d.spd + d.ph) * 24 + W) % W;
    const dy = (d.y - t * d.spd * 11 + H * 10) % H;
    const a = 0.25 + 0.28 * Math.sin(t * 2.2 + d.ph);
    ctx.fillStyle = hexToRgba(light.practical || "#ffd787", a);
    ctx.beginPath(); ctx.arc(dx, dy, d.r, 0, Math.PI * 2); ctx.fill();
  }

  // Light tasteful cinema vignette (never blackens the screen!)
  const vig = ctx.createRadialGradient(W * 0.5, H * 0.48, 360, W * 0.5, H * 0.5, 820);
  vig.addColorStop(0, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(6, 10, 18, 0.34)");
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  if (scarePulse > 0.08) {
    ctx.fillStyle = `rgba(190, 35, 48, ${scarePulse * 0.22})`;
    ctx.fillRect(0, 0, W, H);
  }
}

// ============================================================================
// 5. MAIN 30-FPS RENDER DISPATCHER (COMPOSES DEDICATED CRISP CAMERA SHOTS!)
// ============================================================================
window.renderFrame = function(frameIdx, totalFrames, cfg) {
  if (!SCENE_SEED || SCENE_SEED.sceneId !== cfg.scene_id) {
    initParticles(cfg.scene_id);
  }

  const fps = cfg.fps || 30;
  const t = frameIdx / fps;
  const prog = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 0;

  let activeSpeaker = "";
  let activeEmotion = "chilling_suspense";
  for (const ev of cfg.dialogues) {
    if (t >= ev.start_sec && t <= ev.end_sec) {
      activeSpeaker = ev.voice_profile;
      activeEmotion = ev.emotion || "chilling_suspense";
      break;
    }
  }
  const mouthAmt = (cfg.lip_sync_envelope && frameIdx < cfg.lip_sync_envelope.length)
    ? cfg.lip_sync_envelope[frameIdx] : 0.0;

  const isHeroSpeaking = activeSpeaker.startsWith("HERO_");
  const isSideSpeaking = activeSpeaker.startsWith("SIDE_") || activeSpeaker === "ELDER_MALE";
  const isGhostSpeaking = activeSpeaker.startsWith("GHOST_");

  // Dynamic fear level spikes when emotion is scared/panicked or ghost confronts hero
  let fearLevel = cfg.emotion_intensity || 5;
  if (["trembling_fear", "breathless_panic", "shocked_shout", "scared"].includes(activeEmotion)) {
    fearLevel = Math.max(fearLevel, 8);
  } else if (["nervous", "chilling_suspense", "whisper"].includes(activeEmotion)) {
    fearLevel = Math.max(fearLevel, 6);
  }

  let scarePulse = 0.0;
  if (cfg.scare_peak_at_percent > 0.05) {
    const dist = Math.abs(prog - cfg.scare_peak_at_percent);
    if (dist < 0.055) scarePulse = Math.max(0, 1.0 - dist / 0.055);
  }

  let lightningFlash = 0.0;
  if (cfg.weather_fx === "drizzle_lightning" || cfg.weather_fx === "heavy_rain") {
    const cyc = (t * 0.35 + cfg.scene_id) % 5.8;
    if (cyc > 5.52 && cyc < 5.72) lightningFlash = Math.sin(((cyc - 5.52) / 0.20) * Math.PI);
  }

  const flicker = 0.72 + 0.28 * Math.sin(t * 10.5) * (cfg.lantern_flicker || 0.28);
  const shot = pickCurrentShot(t, prog, cfg, activeSpeaker);
  const ghostExists = cfg.ghost_action && cfg.ghost_action !== "hidden";

  // Subtle handheld breathing sway (never excessive blur-inducing zoom!)
  const swayX = Math.sin(t * 1.9) * 5 + (scarePulse * Math.sin(t * 45) * 16);
  const swayY = Math.cos(t * 2.3) * 3 + (scarePulse * Math.cos(t * 50) * 12);
  const panX = (prog - 0.5) * -55;

  ctx.save();
  ctx.translate(swayX, swayY);

  // Draw crisp background environment FIRST
  drawEnvironment(
    cfg.environment,
    cfg.style_palette,
    cfg.lighting,
    t,
    panX,
    flicker,
    lightningFlash,
    ghostExists // Door opens slightly ajar when ghost is active in house!
  );

  // Compose EXACT logical cinema framing per shot type (rendered natively at large scale -> ZERO BLUR!)
  if (shot === "HERO_CLOSEUP") {
    // Crisp dedicated Close-Up of Hero's terrified expressive face & lantern glow
    drawSignatureCharacter(
      cfg.hero_dna,
      540 + Math.sin(t * 1.2) * 8,
      910,
      1.88,
      t,
      cfg.hero_action,
      isHeroSpeaking,
      mouthAmt,
      fearLevel,
      flicker,
      true
    );
  } else if (shot === "GHOST_CLOSEUP" && ghostExists) {
    // Chilling dedicated Close-Up of the locked consistent Ghost
    drawLockedGhost(
      cfg.ghost_dna,
      640 + Math.sin(t * 1.8) * 10,
      810,
      1.92,
      t,
      isGhostSpeaking,
      mouthAmt,
      0.94,
      true
    );
  } else if (shot === "BEHIND_BACK_LURK" && ghostExists) {
    // PURE HORROR LOGIC: Hero is on the RIGHT facing RIGHT searching ahead —
    // Ghost is silently lurking BEHIND Hero's back on the LEFT (viewer sees ghost, hero does NOT!)
    drawLockedGhost(
      cfg.ghost_dna,
      305 + prog * 45,
      535,
      0.86,
      t,
      isGhostSpeaking,
      mouthAmt,
      0.78,
      false
    );
    drawSignatureCharacter(
      cfg.hero_dna,
      790,
      670,
      1.16,
      t,
      "standing_sweeping_light",
      isHeroSpeaking,
      mouthAmt,
      Math.max(6, fearLevel),
      flicker,
      true // Facing RIGHT, completely unaware of the ghost behind his back!
    );
  } else if (shot === "GHOST_PEEK_DETAIL" && ghostExists) {
    // Eerie silhouette peeking from the ajar doorway / haveli arch (no hero in frame)
    drawLockedGhost(
      cfg.ghost_dna,
      805 + panX * 0.45,
      535,
      0.78,
      t,
      isGhostSpeaking,
      mouthAmt,
      0.76,
      true
    );
  } else if (shot === "OVER_SHOULDER_GHOST" && ghostExists) {
    // Dramatic Over-The-Shoulder confrontation shot: Hero foreground left looking straight at Ghost right
    drawLockedGhost(
      cfg.ghost_dna,
      870 - scarePulse * 60,
      560,
      1.18 + scarePulse * 0.16,
      t,
      isGhostSpeaking,
      mouthAmt,
      0.92,
      true
    );
    drawSignatureCharacter(
      cfg.hero_dna,
      250,
      820,
      1.52,
      t,
      "freezing_in_fear",
      isHeroSpeaking,
      mouthAmt,
      Math.max(8, fearLevel),
      flicker,
      true
    );
  } else if (shot === "FACEOFF_WIDE" && ghostExists) {
    // Full confrontation wide shot (ONLY triggered when hero_aware_of_ghost == true!)
    drawLockedGhost(
      cfg.ghost_dna,
      910 - prog * 95,
      560,
      1.06,
      t,
      isGhostSpeaking,
      mouthAmt,
      0.90,
      true
    );
    drawSignatureCharacter(
      cfg.hero_dna,
      330,
      660,
      1.08,
      t,
      cfg.hero_action === "running_away" ? "running_away" : "freezing_in_fear",
      isHeroSpeaking,
      mouthAmt,
      Math.max(8, fearLevel),
      flicker,
      cfg.hero_action !== "running_away"
    );
  } else if (shot === "TWO_SHOT_DIALOGUE") {
    // Crisp two-person conversation shot (Hero + Supporting Character)
    const sideDna = {
      gender: cfg.supporting_is_female ? "female" : "male",
      skin_hex: "#cc9670",
      hair_hex: "#282832",
      shirt_hex: "#59485e",
      scarf_or_jacket_hex: "#3b3040",
      pants_hex: "#272b36",
      prop_type: "lantern",
      prop_glow_hex: "#ffd980",
    };
    drawSignatureCharacter(
      cfg.hero_dna, 385, 675, 1.15, t, "talking_nervously",
      isHeroSpeaking, mouthAmt, fearLevel, flicker, true
    );
    drawSignatureCharacter(
      sideDna, 845, 665, 1.10, t + 1.1, "talking_nervously",
      isSideSpeaking, mouthAmt, Math.max(6, fearLevel), flicker, false
    );
  } else if (shot === "ROOM_POV_SWEEP") {
    // Crisp eerie room inspection shot — empty room with sweeping flashlight/lantern beam
    const bx = 640 + Math.sin(t * 1.4) * 320;
    const by = 370 + Math.cos(t * 0.9) * 80;
    const beam = ctx.createRadialGradient(bx, by, 18, bx, by, 240);
    beam.addColorStop(0, hexToRgba(cfg.hero_dna.prop_glow_hex || "#ffd06b", 0.32 * flicker));
    beam.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = beam;
    ctx.beginPath(); ctx.arc(bx, by, 240, 0, Math.PI * 2); ctx.fill();
  } else {
    // HERO_SEARCH_MEDIUM or ESTABLISH_WIDE: Hero walking/searching cleanly (NO illogical ghost in front!)
    const hx = (shot === "ESTABLISH_WIDE")
      ? 310 + prog * 140
      : 430 + Math.sin(t * 0.8) * 35;
    const hScale = (shot === "ESTABLISH_WIDE") ? 0.96 : 1.18;
    drawSignatureCharacter(
      cfg.hero_dna,
      hx,
      shot === "ESTABLISH_WIDE" ? 645 : 678,
      hScale,
      t,
      cfg.hero_action,
      isHeroSpeaking,
      mouthAmt,
      fearLevel,
      flicker,
      true
    );
  }

  // Crisp dust / rain & tasteful vignette
  drawCrispWeather(cfg.weather_fx, cfg.lighting, t, scarePulse);
  ctx.restore();

  // Thin crisp cinema letterbox bars
  ctx.fillStyle = "#080b10";
  ctx.fillRect(0, 0, W, 18);
  ctx.fillRect(0, H - 18, W, 18);
};
</script>
</body>
</html>
"""


def _render_single_scene(page, scene_cfg: dict, out_mp4: Path) -> None:
    """
    Renders true 30 FPS frames with high-clarity JPEG capture, FFmpeg unsharp filter,
    and CRF 18 encoding so output is razor-sharp with ZERO blur!
    """
    fps = int(scene_cfg["fps"])
    total_frames = int(scene_cfg["total_frames"])
    boost = float(scene_cfg.get("min_brightness_boost", 1.12))
    gamma_val = round(max(1.04, min(1.22, boost)), 2)

    # Crisp Granny-style visibility + unsharp mask eliminates any softness/blur
    vf_chain = f"eq=gamma={gamma_val}:brightness=0.02:contrast=1.07,unsharp=5:5:0.65:3:3:0.25,format=yuv420p"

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
                print(f"    -> Scene {scene_cfg['scene_id']:02d} (30 FPS crisp): {pct}% ({f_idx}/{total_frames} frames)")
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

    print(f"[04_Animator] Booting V2 Crisp {VIDEO_CONFIG['fps']}-FPS Cinema Engine (Style: {anim_style})...")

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
                print(f"[04_Animator] Scene {sid:02d} already rendered (checkpoint) -> skipping.")
                continue

            if should_checkpoint_exit(buffer_seconds=480):
                print(f"[04_Animator] Cloud time safety reached before Scene {sid:02d}. Saving checkpoint for next run!")
                state["completed_scenes"] = sorted(completed)
                save_project_state(state)
                browser.close()
                return False

            sc_meta = script_map.get(sid, {})
            d_meta = dir_map.get(sid, {})
            light_code = d_meta.get("lighting_code", "LIGHT-03")
            light_obj = LIGHTING_CODES.get(light_code, LIGHTING_CODES["LIGHT-03"])

            speakers = {ev["voice_profile"] for ev in t_sc["dialogues"]}
            has_support = any(s.startswith("SIDE_") or s == "ELDER_MALE" for s in speakers)
            support_female = "SIDE_FEMALE" in speakers

            scene_cfg = {
                "scene_id": sid,
                "fps": VIDEO_CONFIG["fps"],
                "total_frames": t_sc["total_frames"],
                "animation_style": anim_style,
                "style_palette": style_palette,
                "lighting": light_obj,
                "environment": d_meta.get("environment", "granny_wooden_hallway"),
                "camera_code": d_meta.get("camera_code", "CAM-01"),
                "shot_plan": d_meta.get("shot_plan", "suspense_hero_search_cuts"),
                "hero_aware_of_ghost": bool(d_meta.get("hero_aware_of_ghost", sc_meta.get("hero_aware_of_ghost", False))),
                "hero_action": d_meta.get("hero_action", "walking_cautiously"),
                "ghost_action": d_meta.get("ghost_action", "hidden"),
                "weather_fx": d_meta.get("weather_fx", "light_dust"),
                "lantern_flicker": d_meta.get("lantern_flicker", 0.28),
                "min_brightness_boost": d_meta.get("min_brightness_boost", 1.12),
                "scare_peak_at_percent": d_meta.get("scare_peak_at_percent", 0.0),
                "emotion_intensity": int(sc_meta.get("emotion_intensity", 5)),
                "hero_dna": hero_dna,
                "ghost_dna": ghost_dna,
                "has_supporting_char": has_support,
                "supporting_is_female": support_female,
                "dialogues": t_sc["dialogues"],
                "lip_sync_envelope": t_sc["lip_sync_envelope"],
            }

            _render_single_scene(page, scene_cfg, out_mp4)
            completed.add(sid)
            state["completed_scenes"] = sorted(completed)
            save_project_state(state)

        browser.close()

    print(f"[04_Animator] ALL {len(timeline['scenes'])} CRISP 30-FPS ANIMATED SCENES COMPLETE!")
    return True


if __name__ == "__main__":
    render_all_animated_scenes()
