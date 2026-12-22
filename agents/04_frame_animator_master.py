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
# QUANTUM 2.5D PROCEDURAL HORROR ANIMATION ENGINE (HTML5 CANVAS 24 FPS)
# ==============================================================================
ANIMATION_ENGINE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; overflow: hidden; background: #0b111a; }
  canvas { display: block; width: 1280px; height: 720px; }
</style>
</head>
<body>
<canvas id="stage" width="1280" height="720"></canvas>
<script>
const canvas = document.getElementById("stage");
const ctx = canvas.getContext("2d", { alpha: false });
const W = 1280, H = 720;

// Deterministic PRNG so particles & rain are smooth and repeatable per scene
function mulberry32(seed) {
  let a = seed >>> 0;
  return function() {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

let SCENE_SEED_DATA = null;

function initSceneParticles(sceneId) {
  const rng = mulberry32(sceneId * 9187 + 1337);
  const rain = [];
  for (let i = 0; i < 160; i++) {
    rain.push({ x: rng() * W, y: rng() * H, len: 18 + rng() * 26, spd: 18 + rng() * 14 });
  }
  const dust = [];
  for (let i = 0; i < 65; i++) {
    dust.push({ x: rng() * W, y: rng() * H, r: 1.2 + rng() * 2.8, ph: rng() * 6.28, spd: 0.4 + rng() * 0.9 });
  }
  const fog = [];
  for (let i = 0; i < 18; i++) {
    fog.push({ x: rng() * (W + 400) - 200, y: 420 + rng() * 280, rx: 180 + rng() * 220, ry: 55 + rng() * 65, spd: 0.5 + rng() * 1.1, a: 0.08 + rng() * 0.11 });
  }
  const stars = [];
  for (let i = 0; i < 70; i++) {
    stars.push({ x: rng() * W, y: rng() * 260, r: 0.7 + rng() * 1.6, ph: rng() * 6.28 });
  }
  SCENE_SEED_DATA = { sceneId, rain, dust, fog, stars };
}

function hexToRgba(hex, alpha) {
  if (!hex || hex[0] !== "#") return `rgba(120,160,190,${alpha})`;
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map(c => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`;
}

function getCameraTransform(camCode, t, prog, scarePulse) {
  let zoom = 1.0, tx = 0, ty = 0, rot = 0;
  switch (camCode) {
    case "CAM-01": // Slow creeping dolly-in
      zoom = 1.0 + prog * 0.14;
      ty = -prog * 14;
      break;
    case "CAM-02": // Handheld nervous breathing follow-cam
      zoom = 1.04 + Math.sin(t * 1.4) * 0.015;
      tx = Math.sin(t * 2.1) * 9 + Math.cos(t * 0.9) * 6;
      ty = Math.sin(t * 2.8) * 5;
      rot = Math.sin(t * 1.1) * 0.008;
      break;
    case "CAM-03": // Wide establishing parallax pan
      zoom = 1.03;
      tx = (prog - 0.5) * -75;
      break;
    case "CAM-04": // Over-the-shoulder POV lantern sway
      zoom = 1.08 + Math.sin(t * 1.8) * 0.02;
      tx = Math.sin(t * 1.6) * 16;
      ty = Math.cos(t * 3.2) * 6;
      break;
    case "CAM-05": // Low-angle towering threat
      zoom = 1.02 + prog * 0.09;
      ty = 26 - prog * 40;
      break;
    case "CAM-06": // Psychological tight close-up on hero
      zoom = 1.24 + Math.sin(t * 1.2) * 0.025;
      tx = 110;
      ty = 32;
      break;
    case "CAM-07": // Dutch-tilt eerie angle
      zoom = 1.08 + prog * 0.06;
      rot = 0.045 * Math.sin(prog * 2.4 + 0.5);
      tx = Math.sin(t * 1.5) * 8;
      break;
    case "CAM-08": // Rapid tension shake
      zoom = 1.06 + prog * 0.10;
      tx = Math.sin(t * 15) * (4 + scarePulse * 24);
      ty = Math.cos(t * 18) * (3 + scarePulse * 18);
      break;
    default:
      zoom = 1.02 + prog * 0.06;
  }
  if (scarePulse > 0.05) {
    tx += Math.sin(t * 48) * scarePulse * 20;
    ty += Math.cos(t * 53) * scarePulse * 14;
    zoom += scarePulse * 0.07;
  }
  return { zoom, tx, ty, rot };
}

function drawSkyAndMoon(stylePal, light, t, lightningFlash, env) {
  const isInterior = (env === "dark_corridor_interior" || env === "old_room_lantern");
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  if (isInterior) {
    grad.addColorStop(0, stylePal.sky_top);
    grad.addColorStop(0.55, light.ambient);
    grad.addColorStop(1, "#18151b");
  } else {
    grad.addColorStop(0, stylePal.sky_top);
    grad.addColorStop(0.58, stylePal.sky_bot);
    grad.addColorStop(1, light.ambient);
  }
  ctx.fillStyle = grad;
  ctx.fillRect(-120, -120, W + 240, H + 240);

  if (!isInterior) {
    // Twinkling subtle night stars
    for (const s of SCENE_SEED_DATA.stars) {
      const a = 0.25 + 0.35 * Math.sin(t * 1.8 + s.ph);
      ctx.fillStyle = `rgba(220,235,255,${a})`;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Bright Volumetric Moon (guarantees clean visibility & classic Indian horror silhouette)
    const mx = 960 + Math.sin(t * 0.05) * 14, my = 148;
    const halo = ctx.createRadialGradient(mx, my, 24, mx, my, 290);
    halo.addColorStop(0, "rgba(235, 246, 255, 0.92)");
    halo.addColorStop(0.18, hexToRgba(light.rim, 0.45));
    halo.addColorStop(0.55, hexToRgba(light.rim, 0.14));
    halo.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = halo;
    ctx.beginPath(); ctx.arc(mx, my, 290, 0, Math.PI * 2); ctx.fill();

    ctx.fillStyle = "#eef6ff";
    ctx.beginPath(); ctx.arc(mx, my, 42, 0, Math.PI * 2); ctx.fill();

    // Slow drifting night clouds across moon
    for (let i = 0; i < 6; i++) {
      const cx = ((i * 290 + t * (10 + i * 2.5)) % (W + 460)) - 230;
      const cy = 95 + (i % 3) * 48;
      ctx.fillStyle = hexToRgba(stylePal.sky_top, 0.42);
      ctx.beginPath();
      ctx.ellipse(cx, cy, 170 + i * 16, 36 + (i % 2) * 14, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  if (lightningFlash > 0.02) {
    ctx.fillStyle = `rgba(215, 238, 255, ${lightningFlash * 0.55})`;
    ctx.fillRect(-100, -100, W + 200, H + 200);
  }
}

function drawIndianHaveli(ox, oy, scale, light, flicker, outlineMode) {
  ctx.save();
  ctx.translate(ox, oy);
  ctx.scale(scale, scale);

  // Main aged stone mansion body
  ctx.fillStyle = "#222c38";
  ctx.fillRect(0, 80, 560, 340);
  // Upper jharokha wings
  ctx.fillStyle = "#283442";
  ctx.fillRect(40, 20, 150, 70);
  ctx.fillRect(370, 20, 150, 70);
  // Central dome
  ctx.beginPath();
  ctx.arc(280, 80, 72, Math.PI, 0);
  ctx.fill();
  ctx.fillRect(276, -18, 8, 28);

  // Subtle moonlight rim highlight along roofline so architecture pops clearly
  ctx.strokeStyle = hexToRgba(light.rim, 0.55);
  ctx.lineWidth = outlineMode ? 3.5 : 2.2;
  ctx.strokeRect(0, 80, 560, 340);

  // Ornate Mughal/Rajasthani arched windows (one dimly flickering)
  const winXs = [75, 175, 345, 445];
  winXs.forEach((wx, idx) => {
    ctx.fillStyle = idx === 1 ? hexToRgba(light.practical, 0.25 + flicker * 0.28) : "#0f1722";
    ctx.beginPath();
    ctx.moveTo(wx, 210);
    ctx.lineTo(wx, 145);
    ctx.quadraticCurveTo(wx + 24, 118, wx + 48, 145);
    ctx.lineTo(wx + 48, 210);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = hexToRgba(light.rim, 0.35);
    ctx.lineWidth = 2;
    ctx.stroke();
  });

  // Grand central arched doorway
  ctx.fillStyle = "#0a1018";
  ctx.beginPath();
  ctx.moveTo(222, 420);
  ctx.lineTo(222, 275);
  ctx.quadraticCurveTo(280, 222, 338, 275);
  ctx.lineTo(338, 420);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = hexToRgba(light.rim, 0.45);
  ctx.lineWidth = 3;
  ctx.stroke();

  // Creeping vines on wall
  ctx.strokeStyle = "#182624";
  ctx.lineWidth = 4;
  for (let v = 0; v < 4; v++) {
    ctx.beginPath();
    ctx.moveTo(110 + v * 125, 80);
    ctx.bezierCurveTo(95 + v * 125, 160, 140 + v * 125, 220, 105 + v * 125, 310);
    ctx.stroke();
  }
  ctx.restore();
}

function drawBanyanTree(x, y, scale, t, light) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  const sway = Math.sin(t * 1.1 + x * 0.01) * 7;

  // Trunk & twisting roots
  ctx.fillStyle = "#162028";
  ctx.beginPath();
  ctx.moveTo(-45, 0);
  ctx.quadraticCurveTo(-22, -160, -18, -320);
  ctx.lineTo(24, -320);
  ctx.quadraticCurveTo(32, -160, 56, 0);
  ctx.closePath();
  ctx.fill();

  // Hanging banyan aerial roots swaying gently in night wind
  ctx.strokeStyle = "#1d2c36";
  ctx.lineWidth = 3;
  for (let i = -3; i <= 3; i++) {
    ctx.beginPath();
    ctx.moveTo(i * 38, -280);
    ctx.quadraticCurveTo(i * 38 + sway, -150, i * 38 + sway * 1.6, -40 - Math.abs(i) * 18);
    ctx.stroke();
  }

  // Leaf canopy silhouettes with cool moonlight edge
  const puffs = [[-90,-310,105],[0,-350,130],[95,-305,110],[-45,-265,90],[55,-260,85]];
  for (const [px, py, pr] of puffs) {
    ctx.fillStyle = "#14222c";
    ctx.beginPath(); ctx.arc(px + sway * 0.5, py, pr, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = hexToRgba(light.rim, 0.22);
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(px + sway * 0.5, py, pr, -Math.PI * 0.85, -Math.PI * 0.15); ctx.stroke();
  }
  ctx.restore();
}

function drawEnvironment(env, light, stylePal, t, prog, flicker, outlineMode) {
  const px = (prog - 0.5) * -45; // Parallax shift

  if (env === "dark_corridor_interior" || env === "old_room_lantern") {
    // Perspective indoor corridor / ancestral room walls (visible lit wood & plaster)
    ctx.fillStyle = "#24222b";
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(340 + px * 0.3, 150); ctx.lineTo(340 + px * 0.3, 550); ctx.lineTo(0, H); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#211f28";
    ctx.beginPath(); ctx.moveTo(W, 0); ctx.lineTo(940 + px * 0.3, 150); ctx.lineTo(940 + px * 0.3, 550); ctx.lineTo(W, H); ctx.closePath(); ctx.fill();
    // Back wall
    ctx.fillStyle = "#1b1c26";
    ctx.fillRect(340 + px * 0.3, 150, 600, 400);
    // Wooden/stone floor with reflection
    const fl = ctx.createLinearGradient(0, 550, 0, H);
    fl.addColorStop(0, "#241f24");
    fl.addColorStop(1, "#362b26");
    ctx.fillStyle = fl;
    ctx.beginPath(); ctx.moveTo(0, H); ctx.lineTo(340 + px * 0.3, 550); ctx.lineTo(940 + px * 0.3, 550); ctx.lineTo(W, H); ctx.closePath(); ctx.fill();

    // Tall moonlit arched window on back wall casting visible shaft of moonlight
    const wx = 585 + px * 0.3;
    ctx.fillStyle = hexToRgba(light.rim, 0.32);
    ctx.fillRect(wx, 210, 110, 175);
    ctx.strokeStyle = "#14161e";
    ctx.lineWidth = 6;
    ctx.strokeRect(wx, 210, 110, 175);
    ctx.beginPath(); ctx.moveTo(wx + 55, 210); ctx.lineTo(wx + 55, 385); ctx.moveTo(wx, 295); ctx.lineTo(wx + 110, 295); ctx.stroke();

    // Volumetric moonlight shaft onto floor
    const beam = ctx.createLinearGradient(wx, 220, wx - 160, 660);
    beam.addColorStop(0, hexToRgba(light.rim, 0.20));
    beam.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.moveTo(wx, 385); ctx.lineTo(wx + 110, 385);
    ctx.lineTo(wx - 40, 690); ctx.lineTo(wx - 220, 690);
    ctx.closePath(); ctx.fill();

    // Side creaking door
    ctx.fillStyle = "#2d211d";
    ctx.beginPath();
    ctx.moveTo(96, 170); ctx.lineTo(240 + px * 0.2, 220);
    ctx.lineTo(240 + px * 0.2, 595); ctx.lineTo(96, 660);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = hexToRgba(light.practical, 0.3);
    ctx.lineWidth = 2.5;
    ctx.stroke();
    return;
  }

  // Outdoor distant hills/treeline silhouette
  ctx.fillStyle = "#172533";
  ctx.beginPath();
  ctx.moveTo(-100, 520);
  for (let x = -100; x <= W + 150; x += 80) {
    const h = 440 + Math.sin(x * 0.008 + 1.2) * 38 + Math.cos(x * 0.02) * 18;
    ctx.lineTo(x + px * 0.25, h);
  }
  ctx.lineTo(W + 150, H); ctx.lineTo(-100, H); ctx.closePath(); ctx.fill();

  // Environment-specific centerpiece landmark
  if (env === "haunted_haveli_exterior" || env === "misty_village_road") {
    drawIndianHaveli(560 + px * 0.45, 130, 0.92, light, flicker, outlineMode);
    drawBanyanTree(115 + px * 0.7, 570, 1.08, t, light);
    drawBanyanTree(1190 + px * 0.65, 585, 0.95, t + 1.2, light);
  } else if (env === "foggy_forest_banyan") {
    drawBanyanTree(220 + px * 0.4, 540, 1.15, t, light);
    drawBanyanTree(680 + px * 0.55, 520, 1.0, t + 2.0, light);
    drawBanyanTree(1090 + px * 0.7, 560, 1.2, t + 0.7, light);
  } else if (env === "lonely_railway_station") {
    // Platform shed & flickering yellow station lamp
    ctx.fillStyle = "#222b36";
    ctx.fillRect(140 + px * 0.45, 255, 760, 26);
    for (let p = 0; p < 4; p++) {
      ctx.fillRect(210 + p * 200 + px * 0.45, 280, 16, 250);
    }
    // Glowing vintage station bulb
    const lx = 510 + px * 0.45, ly = 295;
    const glow = ctx.createRadialGradient(lx, ly, 4, lx, ly, 170);
    glow.addColorStop(0, hexToRgba(light.practical, 0.75 * (0.75 + flicker * 0.25)));
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glow;
    ctx.beginPath(); ctx.arc(lx, ly, 170, 0, Math.PI * 2); ctx.fill();
    // Railway tracks receding
    ctx.strokeStyle = "#5a6b7a";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(0, 625); ctx.lineTo(W, 565);
    ctx.moveTo(0, 665); ctx.lineTo(W, 595);
    ctx.stroke();
  } else if (env === "abandoned_courtyard_well") {
    drawIndianHaveli(650 + px * 0.35, 160, 0.75, light, flicker, outlineMode);
    // Ancient stone well in mid-ground
    const wx = 740 + px * 0.55, wy = 510;
    ctx.fillStyle = "#2c3540";
    ctx.fillRect(wx - 70, wy - 55, 140, 70);
    ctx.strokeStyle = hexToRgba(light.rim, 0.4);
    ctx.lineWidth = 2.5;
    ctx.strokeRect(wx - 70, wy - 55, 140, 70);
    ctx.fillStyle = "#182028";
    ctx.fillRect(wx - 66, wy - 165, 12, 115);
    ctx.fillRect(wx + 54, wy - 165, 12, 115);
    ctx.fillRect(wx - 78, wy - 175, 156, 16);
    drawBanyanTree(130 + px * 0.7, 580, 1.0, t, light);
  } else {
    // Stormy highway night
    drawBanyanTree(120 + px * 0.6, 540, 0.95, t, light);
    drawBanyanTree(1140 + px * 0.6, 545, 0.92, t + 1.5, light);
    // Perspective misty highway
    ctx.fillStyle = "#222933";
    ctx.beginPath();
    ctx.moveTo(540 + px * 0.3, 495); ctx.lineTo(740 + px * 0.3, 495);
    ctx.lineTo(1120, H); ctx.lineTo(160, H);
    ctx.closePath(); ctx.fill();
    // Dashed center line
    ctx.strokeStyle = "rgba(210, 215, 190, 0.45)";
    ctx.lineWidth = 5;
    ctx.setLineDash([28, 26]);
    ctx.beginPath(); ctx.moveTo(640 + px * 0.3, 505); ctx.lineTo(640, H); ctx.stroke();
    ctx.setLineDash([]);
  }

  // Visible earthy village ground path (not black)
  const gGrad = ctx.createLinearGradient(0, 500, 0, H);
  gGrad.addColorStop(0, "#1c2833");
  gGrad.addColorStop(0.45, "#262e36");
  gGrad.addColorStop(1, "#1e2228");
  ctx.fillStyle = gGrad;
  ctx.fillRect(-120, 515, W + 240, H - 480);

  // Winding dirt path catching moonlight
  ctx.fillStyle = "rgba(95, 110, 118, 0.24)";
  ctx.beginPath();
  ctx.moveTo(180, H);
  ctx.quadraticCurveTo(460, 580, 740 + px * 0.4, 520);
  ctx.lineTo(870 + px * 0.4, 520);
  ctx.quadraticCurveTo(670, 595, 580, H);
  ctx.closePath();
  ctx.fill();
}

function drawConsistentGhost(ghostDna, action, t, prog, isGhostSpeaking, mouthAmt, scarePulse) {
  if (action === "hidden") return;

  // Compute position & scale smoothly according to directed ghost action
  let gx = 910, gy = 485, gScale = 0.82, alpha = 0.72;
  const hover = Math.sin(t * 2.3) * 10;

  if (action === "distant_lurking_mist") {
    gx = 960 - prog * 35; gy = 475 + hover * 0.5; gScale = 0.62; alpha = 0.50;
  } else if (action === "peeking_from_window_or_pillar") {
    gx = 835; gy = 395 + hover * 0.4; gScale = 0.70; alpha = 0.66;
  } else if (action === "slow_gliding_closer") {
    gx = 1000 - prog * 230; gy = 490 + hover; gScale = 0.70 + prog * 0.34; alpha = 0.65 + prog * 0.25;
  } else if (action === "sudden_flicker_manifest") {
    const fl = (Math.sin(t * 26) > -0.35) ? 0.92 : 0.25;
    gx = 760 - scarePulse * 90; gy = 495 + hover * 0.8; gScale = 1.05 + scarePulse * 0.22; alpha = fl;
  } else if (action === "speaking_ominously") {
    gx = 820; gy = 495 + hover; gScale = 0.98; alpha = 0.88;
  }

  ctx.save();
  ctx.translate(gx, gy);
  ctx.scale(gScale, gScale);
  ctx.globalAlpha = Math.max(0.15, Math.min(0.96, alpha));

  // Eerie supernatural aura around locked Ghost DNA
  const auraRadius = 115 + (isGhostSpeaking ? mouthAmt * 30 : 0);
  const aura = ctx.createRadialGradient(0, -110, 14, 0, -110, auraRadius);
  aura.addColorStop(0, hexToRgba(ghostDna.aura_hex || "#7fb8d4", 0.36));
  aura.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = aura;
  ctx.beginPath(); ctx.arc(0, -110, auraRadius, 0, Math.PI * 2); ctx.fill();

  const sway = Math.sin(t * 3.1) * 8;
  const gColor = ghostDna.garment_hex || "#cad4de";

  // Floating ghostly body / saree / cloak (100% locked silhouette type)
  ctx.fillStyle = hexToRgba(gColor, 0.82);
  ctx.beginPath();
  ctx.moveTo(-26, -152);
  ctx.quadraticCurveTo(-48 + sway, -60, -56 - sway * 1.4, 24);
  ctx.quadraticCurveTo(-20, 6, 0, 26);
  ctx.quadraticCurveTo(22, 8, 52 + sway, 22);
  ctx.quadraticCurveTo(44 - sway, -60, 26, -152);
  ctx.closePath();
  ctx.fill();

  // Outstretched eerie shadow arms
  ctx.strokeStyle = hexToRgba(gColor, 0.72);
  ctx.lineWidth = 11;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(-24, -135);
  ctx.quadraticCurveTo(-62, -110 + Math.sin(t * 2.5) * 8, -76, -82);
  ctx.moveTo(24, -135);
  ctx.quadraticCurveTo(56, -108 - Math.sin(t * 2.5) * 8, 66, -78);
  ctx.stroke();

  // Head + locked flowing dark hair or wispy hood
  ctx.fillStyle = "#10141c";
  if (ghostDna.hair_style === "long_flowing" || ghostDna.silhouette_type === "tall_saree_woman") {
    ctx.beginPath();
    ctx.moveTo(-30, -195);
    ctx.quadraticCurveTo(-44 + sway, -125, -36 + sway * 1.3, -68);
    ctx.lineTo(36 + sway * 1.3, -68);
    ctx.quadraticCurveTo(44 + sway, -125, 30, -195);
    ctx.arc(0, -195, 30, 0, Math.PI, true);
    ctx.fill();
  }
  ctx.fillStyle = hexToRgba(gColor, 0.88);
  ctx.beginPath(); ctx.ellipse(0, -188, 22, 27, 0, 0, Math.PI * 2); ctx.fill();

  // Signature Glowing Eyes (NEVER changes across episode)
  const eyeColor = ghostDna.eye_glow_hex || "#e8fbff";
  ctx.shadowColor = eyeColor;
  ctx.shadowBlur = 14;
  ctx.fillStyle = eyeColor;
  ctx.beginPath();
  ctx.ellipse(-8, -192, 4.2, 2.8, 0, 0, Math.PI * 2);
  ctx.ellipse(8, -192, 4.2, 2.8, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.shadowBlur = 0;

  // Ghost mouth opens hauntingly when speaking
  if (isGhostSpeaking && mouthAmt > 0.08) {
    ctx.fillStyle = "#090b10";
    ctx.beginPath();
    ctx.ellipse(0, -172, 6 + mouthAmt * 5, 3 + mouthAmt * 11, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.restore();
}

function drawArticulatedHuman(dna, x, y, scale, t, action, isSpeaking, mouthAmt, emotionIntensity, flicker, outlineMode, facingRight) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(facingRight ? scale : -scale, scale);

  const isWalking = (action === "walking_cautiously" || action === "running_away");
  const walkSpeed = action === "running_away" ? 9.5 : 4.2;
  const stride = isWalking ? Math.sin(t * walkSpeed) : 0;
  const bob = isWalking ? Math.abs(Math.cos(t * walkSpeed)) * -7 : Math.sin(t * 2.1) * 2.5;
  const breath = Math.sin(t * 2.4) * 2.2;
  const fearJitter = (emotionIntensity >= 7 || action === "freezing_in_fear") ? Math.sin(t * 24) * 1.4 : 0;

  // Ground contact shadow
  ctx.fillStyle = "rgba(0,0,0,0.45)";
  ctx.beginPath(); ctx.ellipse(0, 8, 42, 11, 0, 0, Math.PI * 2); ctx.fill();

  // Legs (articulated walk cycle)
  ctx.lineCap = "round";
  ctx.strokeStyle = dna.pants_hex || "#2b2f38";
  ctx.lineWidth = 22;
  // Back leg
  ctx.beginPath(); ctx.moveTo(-8, -86 + bob); ctx.lineTo(-14 - stride * 24, -4); ctx.stroke();
  // Front leg
  ctx.beginPath(); ctx.moveTo(10, -86 + bob); ctx.lineTo(14 + stride * 24, -2); ctx.stroke();

  // Torso (Kurta / Jacket / Shirt — locked Hero DNA colors)
  ctx.fillStyle = dna.shirt_hex || "#4a5d4e";
  ctx.beginPath();
  ctx.roundRect(-28 + fearJitter, -186 + bob - breath * 0.5, 56, 108, 16);
  ctx.fill();
  if (outlineMode) {
    ctx.strokeStyle = "#0b0e14"; ctx.lineWidth = 3; ctx.stroke();
  }

  // Scarf / Muffler / Jacket Collar
  ctx.fillStyle = dna.scarf_or_jacket_hex || "#735843";
  ctx.beginPath();
  ctx.roundRect(-26 + fearJitter, -188 + bob, 52, 22, 10);
  ctx.fill();

  // Back arm
  ctx.strokeStyle = dna.shirt_hex || "#4a5d4e";
  ctx.lineWidth = 16;
  ctx.beginPath();
  ctx.moveTo(-22, -166 + bob);
  ctx.lineTo(-34 - stride * 18, -112 + bob);
  ctx.stroke();

  // Head + Neck (subtly turns when looking back in fear)
  const headTilt = action === "looking_back_shocked" ? -0.14 : Math.sin(t * 1.3) * 0.04;
  ctx.save();
  ctx.translate(fearJitter, -216 + bob);
  ctx.rotate(headTilt);

  // Neck
  ctx.fillStyle = dna.skin_hex || "#c89068";
  ctx.fillRect(-9, 14, 18, 18);

  // Face
  ctx.fillStyle = dna.skin_hex || "#c89068";
  ctx.beginPath(); ctx.ellipse(0, -4, 24, 29, 0, 0, Math.PI * 2); ctx.fill();
  if (outlineMode) { ctx.strokeStyle = "#0b0e14"; ctx.lineWidth = 2.5; ctx.stroke(); }

  // Warm lantern rim reflection on face so expression is always crisp & clear!
  const faceLight = ctx.createRadialGradient(18, 2, 4, 8, -2, 34);
  faceLight.addColorStop(0, hexToRgba(dna.prop_glow_hex || "#ffb84d", 0.34 * (0.8 + flicker * 0.2)));
  faceLight.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = faceLight;
  ctx.beginPath(); ctx.ellipse(0, -4, 24, 29, 0, 0, Math.PI * 2); ctx.fill();

  // Hair (male or female locked)
  ctx.fillStyle = dna.hair_hex || "#16161d";
  ctx.beginPath();
  ctx.arc(0, -13, 25, Math.PI * 0.92, Math.PI * 2.08);
  ctx.quadraticCurveTo(18, -24, -18, -22);
  ctx.fill();
  if (dna.gender === "female") {
    ctx.beginPath();
    ctx.moveTo(-24, -10); ctx.quadraticCurveTo(-30, 14, -22, 36);
    ctx.lineTo(-10, 26); ctx.closePath(); ctx.fill();
  }

  // Expressive Blinking Eyes (widen with fear)
  const isBlinking = (Math.sin(t * 0.9) > 0.96);
  const eyeH = isBlinking ? 1.0 : (emotionIntensity >= 7 ? 5.6 : 4.2);
  ctx.fillStyle = "#f4f6fa";
  ctx.beginPath();
  ctx.ellipse(5, -7, 4.6, eyeH, 0, 0, Math.PI * 2);
  ctx.ellipse(16, -7, 4.2, eyeH, 0, 0, Math.PI * 2);
  ctx.fill();
  if (!isBlinking) {
    ctx.fillStyle = "#111319";
    ctx.beginPath();
    ctx.arc(6.2, -7, 2.2, 0, Math.PI * 2);
    ctx.arc(17.0, -7, 2.0, 0, Math.PI * 2);
    ctx.fill();
  }
  // Worried eyebrows
  ctx.strokeStyle = "#16161d"; ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(1, -15); ctx.lineTo(10, -17);
  ctx.moveTo(12, -17); ctx.lineTo(20, -14);
  ctx.stroke();

  // REAL AUDIO-DRIVEN LIP-SYNC MOUTH
  const openH = isSpeaking ? (2.5 + mouthAmt * 9.5) : (emotionIntensity >= 8 ? 4.5 : 1.5);
  ctx.fillStyle = isSpeaking ? "#3b1718" : "#61362a";
  ctx.beginPath();
  ctx.ellipse(10, 10, 5.5 + mouthAmt * 2.0, openH, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // Front Arm holding glowing Lantern or Flashlight (moves & sweeps live!)
  const sweep = (action === "standing_sweeping_light" || action === "investigating_clue")
    ? Math.sin(t * 2.0) * 16 : Math.sin(t * 2.4) * 5;
  const handX = 48 + sweep * 0.4;
  const handY = -126 + bob + sweep * 0.5;

  ctx.strokeStyle = dna.shirt_hex || "#4a5d4e";
  ctx.lineWidth = 16;
  ctx.beginPath();
  ctx.moveTo(20, -165 + bob);
  ctx.quadraticCurveTo(36, -138 + bob, handX, handY);
  ctx.stroke();

  // Draw glowing Prop (Brass Lantern OR Heavy Flashlight beam)
  const glowCol = dna.prop_glow_hex || "#ffb84d";
  const flk = 0.82 + 0.18 * Math.sin(t * 17.3) * flicker;

  if (dna.prop_type === "flashlight") {
    ctx.fillStyle = "#39424e";
    ctx.fillRect(handX - 4, handY - 6, 26, 11);
    // Volumetric sweeping flashlight cone
    const cone = ctx.createRadialGradient(handX + 22, handY, 6, handX + 260, handY + sweep * 2, 340);
    cone.addColorStop(0, hexToRgba(glowCol, 0.42 * flk));
    cone.addColorStop(0.55, hexToRgba(glowCol, 0.14 * flk));
    cone.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = cone;
    ctx.beginPath();
    ctx.moveTo(handX + 20, handY - 5);
    ctx.lineTo(handX + 460, handY - 125 + sweep * 2.4);
    ctx.lineTo(handX + 460, handY + 135 + sweep * 2.4);
    ctx.lineTo(handX + 20, handY + 5);
    ctx.closePath();
    ctx.fill();
  } else {
    // Classic warm Indian brass lantern swinging smoothly from hand
    const lx = handX + 2, ly = handY + 34;
    const rad = ctx.createRadialGradient(lx, ly, 8, lx, ly, 230);
    rad.addColorStop(0, hexToRgba(glowCol, 0.72 * flk));
    rad.addColorStop(0.32, hexToRgba(glowCol, 0.24 * flk));
    rad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = rad;
    ctx.beginPath(); ctx.arc(lx, ly, 230, 0, Math.PI * 2); ctx.fill();

    // Lantern metal frame & flame
    ctx.strokeStyle = "#8a6d3b"; ctx.lineWidth = 3;
    ctx.strokeRect(lx - 11, ly - 16, 22, 30);
    ctx.fillStyle = "#fff1b8";
    ctx.beginPath(); ctx.ellipse(lx, ly, 5.5, 9 * flk, 0, 0, Math.PI * 2); ctx.fill();
  }

  ctx.restore();
}

function drawWeatherAndAtmosphere(weather, stylePal, light, t, scarePulse) {
  // Continuous rolling layered ground fog
  for (const f of SCENE_SEED_DATA.fog) {
    const fx = ((f.x + t * f.spd * 22) % (W + 500)) - 250;
    const fg = ctx.createRadialGradient(fx, f.y, 10, fx, f.y, f.rx);
    fg.addColorStop(0, hexToRgba(stylePal.fog, f.a * 1.15));
    fg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = fg;
    ctx.beginPath(); ctx.ellipse(fx, f.y, f.rx, f.ry, 0, 0, Math.PI * 2); ctx.fill();
  }

  // Diagonal falling rain streaks
  if (weather === "heavy_rain" || weather === "drizzle_lightning") {
    ctx.strokeStyle = "rgba(195, 220, 240, 0.34)";
    ctx.lineWidth = weather === "heavy_rain" ? 1.8 : 1.2;
    ctx.beginPath();
    for (const r of SCENE_SEED_DATA.rain) {
      const rx = (r.x - t * r.spd * 7 + W * 20) % W;
      const ry = (r.y + t * r.spd * 28) % H;
      ctx.moveTo(rx, ry);
      ctx.lineTo(rx - 6, ry + r.len);
    }
    ctx.stroke();
  }

  // Drifting floating dust / glowing embers / mist motes
  for (const d of SCENE_SEED_DATA.dust) {
    const dx = (d.x + Math.sin(t * d.spd + d.ph) * 26 + W) % W;
    const dy = (d.y - t * d.spd * 12 + H * 10) % H;
    const a = 0.22 + 0.28 * Math.sin(t * 2.2 + d.ph);
    ctx.fillStyle = hexToRgba(light.practical, a);
    ctx.beginPath(); ctx.arc(dx, dy, d.r, 0, Math.PI * 2); ctx.fill();
  }

  // Subtle cinematic horror vignette (light enough to keep full screen visibility!)
  const vig = ctx.createRadialGradient(W * 0.5, H * 0.48, 280, W * 0.5, H * 0.5, 760);
  vig.addColorStop(0, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(4, 7, 14, 0.46)");
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  // Subtle peak scare pulse flash
  if (scarePulse > 0.1) {
    ctx.fillStyle = `rgba(180, 35, 45, ${scarePulse * 0.22})`;
    ctx.fillRect(0, 0, W, H);
  }
}

// Called from Python for every single frame (24 FPS)
window.renderFrame = function(frameIdx, totalFrames, cfg) {
  if (!SCENE_SEED_DATA || SCENE_SEED_DATA.sceneId !== cfg.scene_id) {
    initSceneParticles(cfg.scene_id);
  }

  const fps = cfg.fps || 24;
  const t = frameIdx / fps;
  const prog = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 0;

  // Determine who is speaking at exact time t
  let activeSpeaker = "";
  for (const ev of cfg.dialogues) {
    if (t >= ev.start_sec && t <= ev.end_sec) {
      activeSpeaker = ev.voice_profile;
      break;
    }
  }
  const mouthAmt = (cfg.lip_sync_envelope && frameIdx < cfg.lip_sync_envelope.length)
    ? cfg.lip_sync_envelope[frameIdx] : 0.0;

  const isHeroSpeaking = activeSpeaker.startsWith("HERO_");
  const isSideSpeaking = activeSpeaker.startsWith("SIDE_") || activeSpeaker === "ELDER_MALE";
  const isGhostSpeaking = activeSpeaker.startsWith("GHOST_");

  // Peak scare window calculation
  let scarePulse = 0.0;
  if (cfg.scare_peak_at_percent > 0.05) {
    const dist = Math.abs(prog - cfg.scare_peak_at_percent);
    if (dist < 0.06) {
      scarePulse = Math.max(0, 1.0 - dist / 0.06);
    }
  }

  // Lightning flash during storm scenes
  let lightningFlash = 0.0;
  if (cfg.weather_fx === "drizzle_lightning" || cfg.weather_fx === "heavy_rain") {
    const cyc = (t * 0.35 + cfg.scene_id) % 5.5;
    if (cyc > 5.22 && cyc < 5.42) {
      lightningFlash = Math.sin(((cyc - 5.22) / 0.20) * Math.PI);
    }
  }

  const flicker = 0.65 + 0.35 * Math.sin(t * 11.7) * (cfg.lantern_flicker || 0.35);
  const outlineMode = (cfg.animation_style === "ANIM-02" || cfg.animation_style === "ANIM-03");
  const cam = getCameraTransform(cfg.camera_code, t, prog, scarePulse);

  ctx.save();
  ctx.translate(W / 2 + cam.tx, H / 2 + cam.ty);
  ctx.rotate(cam.rot);
  ctx.scale(cam.zoom, cam.zoom);
  ctx.translate(-W / 2, -H / 2);

  // 1. Sky, Moon & Clouds
  drawSkyAndMoon(cfg.style_palette, cfg.lighting, t, lightningFlash, cfg.environment);

  // 2. Multi-Layer Parallax Environment
  drawEnvironment(cfg.environment, cfg.lighting, cfg.style_palette, t, prog, flicker, outlineMode);

  // 3. Locked Consistent Ghost Entity
  drawConsistentGhost(
    cfg.ghost_dna,
    cfg.ghost_action,
    t,
    prog,
    isGhostSpeaking,
    mouthAmt,
    scarePulse
  );

  // 4. Optional Supporting Character if speaking in this scene
  if (cfg.has_supporting_char) {
    const sideDna = {
      gender: cfg.supporting_is_female ? "female" : "male",
      skin_hex: "#be8660",
      hair_hex: "#25252d",
      shirt_hex: "#524659",
      scarf_or_jacket_hex: "#3a323e",
      pants_hex: "#262830",
      prop_type: "lantern",
      prop_glow_hex: "#ffcf75",
    };
    drawArticulatedHuman(
      sideDna, 625, 625, 0.92, t + 1.3, "talking_nervously",
      isSideSpeaking, mouthAmt, Math.max(4, cfg.emotion_intensity - 1), flicker, outlineMode, false
    );
  }

  // 5. Locked Consistent Main Hero Character (Walks, breathes, blinks, lip-syncs!)
  const heroX = (cfg.hero_action === "walking_cautiously")
    ? 295 + prog * 135
    : (cfg.hero_action === "running_away" ? 440 - prog * 170 : 370);
  drawArticulatedHuman(
    cfg.hero_dna,
    heroX,
    648,
    1.04,
    t,
    cfg.hero_action,
    isHeroSpeaking,
    mouthAmt,
    cfg.emotion_intensity,
    flicker,
    outlineMode,
    cfg.hero_action !== "running_away"
  );

  // 6. Live Drifting Fog, Rain, Dust & Vignette
  drawWeatherAndAtmosphere(cfg.weather_fx, cfg.style_palette, cfg.lighting, t, scarePulse);

  ctx.restore();

  // Subtle top/bottom letterbox framing for true cinema horror feel
  ctx.fillStyle = "#06080d";
  ctx.fillRect(0, 0, W, 22);
  ctx.fillRect(0, H - 22, W, 22);
};
</script>
</body>
</html>
"""


def _render_single_scene(page, scene_cfg: dict, out_mp4: Path) -> None:
    """
    Renders every frame of a scene at true 24 FPS and streams JPEG frames directly
    into FFmpeg stdin with visibility-floor gamma recovery (never pitch-black).
    """
    fps = int(scene_cfg["fps"])
    total_frames = int(scene_cfg["total_frames"])
    boost = float(scene_cfg.get("min_brightness_boost", 1.18))
    gamma_val = round(max(1.08, min(1.28, boost)), 2)

    # Guarantee minimum screen visibility + crisp HD encoding
    vf_chain = f"eq=gamma={gamma_val}:brightness=0.03:contrast=1.06,format=yuv420p"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
        "-vf", vf_chain,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "21",
        "-r", str(fps),
        "-movflags", "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    # Push scene config once into browser window so per-frame JS call is super fast
    page.evaluate("cfg => { window.__SCENE_CFG = cfg; }", scene_cfg)

    t0 = time.time()
    try:
        for f_idx in range(total_frames):
            page.evaluate(f"window.renderFrame({f_idx}, {total_frames}, window.__SCENE_CFG)")
            jpg_bytes = page.screenshot(type="jpeg", quality=90)
            proc.stdin.write(jpg_bytes)
            if f_idx > 0 and f_idx % 240 == 0:
                pct = int((f_idx / total_frames) * 100)
                print(f"    -> Scene {scene_cfg['scene_id']:02d} rendering: {pct}% ({f_idx}/{total_frames} frames)")
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg video pipe failed for scene {scene_cfg['scene_id']} (code {ret})")

    elapsed = round(time.time() - t0, 1)
    print(f"[04_Animator] Scene {scene_cfg['scene_id']:02d} DONE -> {total_frames} frames in {elapsed}s ({out_mp4.name})")


def render_all_animated_scenes() -> bool:
    """
    Renders all scenes frame-by-frame at 24 FPS with multi-day checkpointing.
    Returns True if ALL scenes are complete, or False if paused safely for next cloud run.
    """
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

    print(f"[04_Animator] Booting Quantum 24-FPS Engine (Style: {anim_style})...")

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

            if sid in completed and out_mp4.exists() and out_mp4.stat().st_size > 10000:
                print(f"[04_Animator] Scene {sid:02d} already rendered (checkpoint) -> skipping.")
                continue

            # Multi-day cloud checkpoint check BEFORE starting a new scene
            if should_checkpoint_exit(buffer_seconds=480):
                print(f"[04_Animator] Cloud time safety reached before Scene {sid:02d}. Saving checkpoint for next run!")
                state["completed_scenes"] = sorted(completed)
                save_project_state(state)
                browser.close()
                return False

            sc_meta = script_map.get(sid, {})
            d_meta = dir_map.get(sid, {})
            light_code = d_meta.get("lighting_code", "LIGHT-01")
            light_obj = LIGHTING_CODES.get(light_code, LIGHTING_CODES["LIGHT-01"])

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
                "environment": d_meta.get("environment", "misty_village_road"),
                "camera_code": d_meta.get("camera_code", "CAM-01"),
                "hero_action": d_meta.get("hero_action", "walking_cautiously"),
                "ghost_action": d_meta.get("ghost_action", "hidden"),
                "weather_fx": d_meta.get("weather_fx", "mist"),
                "lantern_flicker": d_meta.get("lantern_flicker", 0.35),
                "min_brightness_boost": d_meta.get("min_brightness_boost", 1.18),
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

    print(f"[04_Animator] ALL {len(timeline['scenes'])} ANIMATED SCENES COMPLETE!")
    return True


if __name__ == "__main__":
    render_all_animated_scenes()
