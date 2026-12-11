// The README's moving picture: the Ringmast4r top hat turns in the middle of four cell sites. Three are lattice towers with sector
// antennas. The fourth is a small mast on a tripod, in the red of the dashboard's alerts. The hat stands for the modem: one site
// serves it at a time, and the link goes round all four in one loop. The hat is the one from the Ringmast4r profile page (same
// proportions, measured from the brand photo of the hat). The towers are modelled here, in code.
//
// Everything repeats after exactly one loop, so the last frame meets the first: the hat turns once, the link has been to every
// site, every ring has gone out twice.
//
// The canvas is TRANSPARENT; render_hero.py adds the ground, the reflection, the glow and the type.
// window.renderFrame(phase, layer): 'solid' = hat, towers and the link; 'mirror' = the same, upside down under the floor;
// 'fx' = the rings and the sparks (hidden where something solid is in front of them).

import * as THREE from 'three';

const q = new URLSearchParams(location.search);
const W = +(q.get('w') || 1200), H = +(q.get('h') || 630);
const TAU = Math.PI * 2, ACCENT = 0x1C6879;                       // 1C6879, the colour of this repository
const FLOOR = -1.22;
const canvas = document.getElementById('hero');
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, premultipliedAlpha: false });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.setClearColor(0x000000, 0);
renderer.autoClear = false;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(24, W / H, 0.1, 100);
camera.position.set(0, 2.25, 9.3);
camera.lookAt(0, -0.42, 0);
camera.updateMatrixWorld();
const world = new THREE.Group(); scene.add(world);            // everything solid; mirrored for the reflection

// ---------- light: a dark room, a warm box above, teal strips left and right, a cold light from behind ----------
function stageEnv() {
  const env = new THREE.Scene();
  env.add(new THREE.Mesh(new THREE.SphereGeometry(20, 32, 16),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(0.011, 0.014, 0.018), side: THREE.BackSide })));
  const card = (w, h, x, y, z, rgb, k) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(...rgb).multiplyScalar(k), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); env.add(m);
  };
  card(7, 7, 0, 11, 1, [1, 0.96, 0.90], 3.4);
  card(9, 2.2, 0, 3.2, 12, [1, 0.94, 0.86], 2.0);
  card(3, 6, -8, 2, 7, [0.94, 0.97, 1], 1.9);
  card(1.4, 12, 9, 1, 2, [0.12, 0.72, 0.86], 4.5);
  card(1.4, 12, -9, 1, -2, [0.10, 0.62, 0.78], 3.6);
  card(4, 8, 3, 3, -10, [0.75, 0.86, 1], 2.0);
  card(20, 6, 0, -9, 0, [0.012, 0.07, 0.09], 1);
  const pm = new THREE.PMREMGenerator(renderer);
  const tex = pm.fromScene(env, 0.02).texture;
  pm.dispose();
  return tex;
}
scene.environment = stageEnv();
const key = new THREE.SpotLight(0xfff1dc, 80, 30, 0.5, 0.6, 1.2); key.position.set(0.5, 9, 3.5); key.target.position.set(0, 0, 0);
const rimB = new THREE.DirectionalLight(0x3fc4dc, 1.8); rimB.position.set(5, 2, -4);
const rimW = new THREE.DirectionalLight(0xdfe9ff, 1.4); rimW.position.set(-4, 4, -5);
scene.add(key, key.target, rimB, rimW);

const M = o => new THREE.MeshPhysicalMaterial(o);
const gold = M({ color: 0xd9a64e, metalness: 1, roughness: 0.28, envMapIntensity: 1.25 });
const glow = (c, k = 1) => { const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k) }); m.toneMapped = false; return m; };
function mulberry32(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// ---------- the hat (from the Ringmast4r profile page; crown base radius 1, brim at y = 0) ----------
const HAT_SCALE = 0.66, HAT_Y = -0.58;
const CH = 1.62, TOP = 1.245, BRIM = 1.5;
const rc = y => 1 + (TOP - 1) * Math.pow(Math.max(0, y) / CH, 1.35);
const spin = new THREE.Group(); world.add(spin);
const hat = new THREE.Group(); hat.scale.setScalar(HAT_SCALE); spin.add(hat);
const feltTop = M({ color: 0x070709, roughness: 0.85, sheen: 0.5, sheenColor: 0x24222a, sheenRoughness: 0.6, envMapIntensity: 0.6, side: THREE.DoubleSide });
const felt = M({ color: 0x0b0b0e, roughness: 0.78, sheen: 1, sheenColor: 0x4a4650, sheenRoughness: 0.45, envMapIntensity: 0.9, side: THREE.DoubleSide });
const satin = M({ color: 0xa00c14, roughness: 0.32, sheen: 0.5, sheenColor: 0xd83a3a, sheenRoughness: 0.35, clearcoat: 0.2, clearcoatRoughness: 0.3,
  anisotropy: 0.75, anisotropyRotation: Math.PI / 2, envMapIntensity: 0.75 });
const goldCord = M({ color: 0xc89a4c, metalness: 0.85, roughness: 0.45, envMapIntensity: 1.1 });
const socket = M({ color: 0x050403, roughness: 0.6 });

function crown() {
  const pts = [];
  for (let i = 0; i <= 60; i++) { const y = -0.02 + (CH - 0.05 + 0.02) * i / 60; pts.push(new THREE.Vector2(rc(y), y)); }
  const f = 0.05, cx = rc(CH) - f, cy = CH - f;
  for (let i = 1; i <= 10; i++) { const a = i / 10 * Math.PI / 2; pts.push(new THREE.Vector2(cx + f * Math.cos(a), cy + f * Math.sin(a))); }
  const lid = [new THREE.Vector2(cx, CH)];
  for (let i = 1; i <= 12; i++) { const r = cx * (1 - i / 12); lid.push(new THREE.Vector2(r, CH + 0.012 * Math.sin(i / 12 * Math.PI / 2))); }
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 192), felt), new THREE.Mesh(new THREE.LatheGeometry(lid, 192), feltTop));
  return g;
}
const brimTop = r => 0.16 * Math.pow((r - 0.96) / (BRIM - 0.96), 2.6);
function brim() {
  const pts = [];
  for (let i = 0; i <= 40; i++) { const r = 0.96 + (BRIM - 0.96) * i / 40; pts.push(new THREE.Vector2(r, brimTop(r))); }
  const lip = 0.024, ly = brimTop(BRIM) - lip;
  for (let i = 1; i < 12; i++) { const a = Math.PI / 2 - i / 12 * Math.PI; pts.push(new THREE.Vector2(BRIM + lip * Math.cos(a), ly + lip * Math.sin(a))); }
  for (let i = 0; i <= 40; i++) { const r = BRIM - (BRIM - 0.96) * i / 40; pts.push(new THREE.Vector2(r, brimTop(r) - 2 * lip)); }
  pts.push(pts[0].clone());
  return new THREE.Mesh(new THREE.LatheGeometry(pts, 192), felt);
}
const PHI = 60 * Math.PI / 180;
function bandShape(y0, y1) {
  const rr = rc((y0 + y1) / 2), Sx = PHI * rr, rcorner = Math.min(0.11, (y1 - y0) / 2);
  const clip = s => {
    const e = Math.abs(s) - (Sx - rcorner);
    if (e <= 0) return [y0, y1];
    const dy = rcorner - Math.sqrt(Math.max(0, rcorner * rcorner - e * e));
    return [y0 + dy, y1 - dy];
  };
  return { rr, Sx, rcorner, clip };
}
function band(y0, y1) {
  const { rr, Sx, clip } = bandShape(y0, y1);
  const NU = 160, NV = 20, P = [], UV = [], I = [];
  for (let i = 0; i <= NU; i++) {
    const s = -Sx + 2 * Sx * i / NU, phi = s / rr;
    const [a, b] = clip(s * 0.999);
    const end = Math.min(1, (Sx - Math.abs(s)) / 0.12);
    for (let j = 0; j <= NV; j++) {
      const v = j / NV, y = a + (b - a) * v;
      const r = rc(y) + 0.008 + 0.022 * Math.sin(Math.PI * v) * Math.sqrt(end);
      P.push(r * Math.sin(phi), y, r * Math.cos(phi)); UV.push(i / NU, v);
    }
  }
  for (let i = 0; i < NU; i++) for (let j = 0; j < NV; j++) { const a = i * (NV + 1) + j, b = a + NV + 1; I.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2));
  g.setIndex(I); g.computeVertexNormals();
  return new THREE.Mesh(g, satin);
}
function rope(y0, y1) {
  const { rr, Sx, rcorner } = bandShape(y0, y1);
  const pad = 0.02, outline = [];
  const X = Sx + pad, Y0 = y0 - pad, Y1 = y1 + pad, R = rcorner + pad;
  const seg = (ax, ay, bx, by, n) => { for (let i = 0; i < n; i++) outline.push([ax + (bx - ax) * i / n, ay + (by - ay) * i / n]); };
  const arc = (cx, cy, a0, n) => { for (let i = 0; i < n; i++) { const a = a0 + i / n * Math.PI / 2; outline.push([cx + R * Math.cos(a), cy + R * Math.sin(a)]); } };
  seg(-X + R, Y0, X - R, Y0, 300); arc(X - R, Y0 + R, -Math.PI / 2, 30);
  seg(X, Y0 + R, X, Y1 - R, 30); arc(X - R, Y1 - R, 0, 30);
  seg(X - R, Y1, -X + R, Y1, 300); arc(-X + R, Y1 - R, Math.PI / 2, 30);
  seg(-X, Y1 - R, -X, Y0 + R, 30); arc(-X + R, Y0 + R, Math.PI, 30);
  const rho = 0.013, lift = 0.02;
  const pos = outline.map(([s, y]) => { const phi = s / rr, r = rc(y) + lift; return V(r * Math.sin(phi), y, r * Math.cos(phi)); });
  const n = pos.length, group = new THREE.Group();
  let len = 0; for (let i = 0; i < n; i++) len += pos[i].distanceTo(pos[(i + 1) % n]);
  const twists = Math.round(len / 0.055);
  for (let k = 0; k < 3; k++) {
    const pts = [];
    for (let i = 0; i < n; i++) {
      const p = pos[i], t = pos[(i + 1) % n].clone().sub(pos[(i - 1 + n) % n]).normalize();
      const out = V(p.x, 0, p.z).normalize();
      const nrm = out.clone().sub(t.clone().multiplyScalar(out.dot(t))).normalize();
      const bin = V().crossVectors(t, nrm);
      const th = i / n * twists * TAU + k * TAU / 3;
      pts.push(p.clone().addScaledVector(nrm, rho * Math.cos(th)).addScaledVector(bin, rho * Math.sin(th)));
    }
    group.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, true), Math.round(n * 1.6), rho * 0.95, 6, true), gold));
  }
  return group;
}
function skull() {
  const g = new THREE.Group();
  const add = (geo, mat, x, y, z, sx = 1, sy = 1, sz = 1) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.scale.set(sx, sy, sz); g.add(m); };
  const ball = new THREE.SphereGeometry(1, 24, 16), box = new THREE.BoxGeometry(1, 1, 1);
  add(ball, gold, 0, 0.012, 0, 0.05, 0.054, 0.028);
  add(ball, gold, -0.024, -0.012, 0.01, 0.02, 0.018, 0.018); add(ball, gold, 0.024, -0.012, 0.01, 0.02, 0.018, 0.018);
  add(box, gold, 0, -0.034, 0.006, 0.034, 0.02, 0.022);
  add(ball, socket, -0.019, 0.002, 0.024, 0.017, 0.019, 0.01); add(ball, socket, 0.019, 0.002, 0.024, 0.017, 0.019, 0.01);
  add(ball, socket, 0, -0.018, 0.026, 0.007, 0.01, 0.006);
  add(box, socket, 0, -0.033, 0.0175, 0.03, 0.0028, 0.002);
  for (let i = -2; i <= 2; i++) add(box, socket, i * 0.0066, -0.033, 0.0175, 0.0016, 0.015, 0.002);
  return g;
}
function fringe() {
  const rng = mulberry32(5), P = [], N = [], I = [];
  for (let k = 0; k < 300; k++) {
    const phi = rng() * TAU, r = 0.99 + rng() * 0.02, L = 0.2 + rng() * 0.34, dphi = (rng() - 0.5) * 0.6, pts = [];
    for (let i = 0; i <= 6; i++) {
      const t = i / 6, rr = r + L * t, ph = phi + dphi * t * t + (rng() - 0.5) * 0.03;
      pts.push(V(rr * Math.sin(ph), brimTop(Math.min(rr, BRIM)) + 0.012 + 0.03 * Math.sin(t * Math.PI) * rng() + (i === 0 ? 0.03 : 0), rr * Math.cos(ph)));
    }
    const geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 16, 0.0055 + rng() * 0.003, 5, false);
    const base = P.length / 3;
    P.push(...geo.attributes.position.array); N.push(...geo.attributes.normal.array);
    for (const x of geo.index.array) I.push(base + x);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  g.setIndex(I);
  return new THREE.Mesh(g, goldCord);
}
function buildHat() {
  hat.add(crown(), brim());
  for (const [y0, y1] of [[1.14, 1.4], [0.7, 0.96], [0.26, 0.52]]) {
    hat.add(band(y0, y1), rope(y0, y1));
    const { rr, Sx } = bandShape(y0, y1), ym = (y0 + y1) / 2;
    for (const side of [-1, 1]) {
      const phi = side * (Sx - 0.15) / rr, r = rc(ym) + 0.055;
      const s = skull(); s.position.set(r * Math.sin(phi), ym, r * Math.cos(phi)); s.rotation.y = phi * 0.35; s.scale.setScalar(2.0);
      hat.add(s);
    }
  }
  hat.add(fringe());
}


// ---------- the towers: three lattice masts with sector antennas, and one small mast on a tripod that does not belong ----------
// The modem in the middle (the hat) is served by one of them at a time. The link goes round all four in one loop, as it does on a
// drive, and the fourth is the one Tower // Hunter is there to notice: the pop-up mast, drawn in the red of the dashboard's alerts.
const HOT = 0x3fc4dc, ROGUE = 0xff4757;
const steel = M({ color: 0x2c343c, metalness: 0.95, roughness: 0.30, envMapIntensity: 1.7 });
const dark = M({ color: 0x14181c, metalness: 0.7, roughness: 0.45, envMapIntensity: 1.2 });
const panel = M({ color: 0xbcc7cd, metalness: 0.05, roughness: 0.42, envMapIntensity: 0.9 });
const drum = M({ color: 0x6d7a82, metalness: 0.35, roughness: 0.5, envMapIntensity: 0.9 });
const hotPanel = M({ color: 0x2a0b0f, metalness: 0.2, roughness: 0.4, emissive: 0xff2a3c, emissiveIntensity: 0.9 });
const fade = (c, k = 1) => { const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), transparent: true, opacity: 0, depthWrite: false }); m.toneMapped = false; return m; };
const unit = new THREE.CylinderGeometry(1, 1, 1, 6), up = V(0, 1, 0), turn = new THREE.Quaternion(), where = new THREE.Matrix4(), size = V();
function struts(list, material) {                                // each strut runs from a to b with radius r
  const mesh = new THREE.InstancedMesh(unit, material, list.length); mesh.frustumCulled = false;
  list.forEach(([a, b, r], i) => {
    const d = b.clone().sub(a), len = d.length();
    turn.setFromUnitVectors(up, d.normalize());
    mesh.setMatrixAt(i, where.compose(a.clone().add(b).multiplyScalar(0.5), turn, size.set(r, len, r)));
  });
  return mesh;
}
function lattice(height) {
  const g = new THREE.Group(), list = [], levels = 9, b0 = 0.30, b1 = 0.062;
  const at = k => { const t = k / levels; return [height * (1 - Math.pow(1 - t, 1.25)), b0 + (b1 - b0) * t]; };   // tall bays below, short ones above
  const corner = (k, i) => { const [y, h] = at(k); return V(h * (i === 0 || i === 3 ? -1 : 1), y, h * (i < 2 ? -1 : 1)); };
  for (let k = 0; k < levels; k++) for (let i = 0; i < 4; i++) {
    const j = (i + 1) % 4;
    list.push([corner(k, i), corner(k + 1, i), 0.0155], [corner(k + 1, i), corner(k + 1, j), 0.0075]);
    list.push([corner(k, i), corner(k + 1, j), 0.0058], [corner(k, j), corner(k + 1, i), 0.0058]);
  }
  list.push([V(0, height, 0), V(0, height + 0.40, 0), 0.011]);                                  // the mast above the head
  g.add(struts(list, steel));
  for (const y of [height - 0.03, height - 0.27]) { const ring = new THREE.Mesh(new THREE.TorusGeometry(0.135, 0.0085, 6, 40), steel); ring.rotation.x = Math.PI / 2; ring.position.y = y; g.add(ring); }
  for (let s = 0; s < 3; s++) {                                                                 // three sectors
    const a = s / 3 * TAU + 0.5, p = new THREE.Mesh(new THREE.BoxGeometry(0.082, 0.40, 0.032), panel);
    p.position.set(0.17 * Math.sin(a), height - 0.15, 0.17 * Math.cos(a)); p.rotation.set(0.07, a, 0, 'YXZ'); g.add(p);
  }
  const dish = new THREE.Mesh(new THREE.CylinderGeometry(0.072, 0.072, 0.05, 28), drum);         // the link to the next site
  dish.rotation.z = Math.PI / 2; dish.position.set(0.19, height * 0.60, 0); g.add(dish);
  return g;
}
function popUp(height) {
  const g = new THREE.Group(), list = [[V(0, 0, 0), V(0, height, 0), 0.013]];
  for (let s = 0; s < 3; s++) { const a = s / 3 * TAU + 0.4; list.push([V(0.34 * Math.sin(a), 0, 0.34 * Math.cos(a)), V(0, 0.58, 0), 0.010]); }
  g.add(struts(list, dark));
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.15, 0.17), dark); box.position.set(0.02, 0.075, 0.16); g.add(box);
  const p = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.34, 0.032), hotPanel); p.position.set(0, height - 0.15, 0.03); g.add(p);
  return g;
}

// where each one stands, how tall it is, and its turn in the loop
const SITES = [
  { x: -2.78, z: 0.25, h: 2.24, slot: 0 },
  { x: -1.42, z: -3.05, h: 2.06, slot: 1 },
  { x: 1.50, z: -2.30, h: 1.46, slot: 2, rogue: true },
  { x: 2.78, z: 0.25, h: 2.24, slot: 3 },
];
const fx = new THREE.Group(); scene.add(fx);
const glass = [];                                                 // what glows in the air: it hides nothing behind it
const ringMat = (c, o) => { const m = new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, depthWrite: false, side: THREE.DoubleSide }); m.toneMapped = false; return m; };
const HAT_TOP = V(0, HAT_Y + CH * HAT_SCALE + 0.10, 0);
function buildSites() {
  for (const s of SITES) {
    const colour = s.rogue ? ROGUE : HOT;
    const g = s.rogue ? popUp(s.h) : lattice(s.h); g.position.set(s.x, FLOOR, s.z); g.rotation.y = s.x * 0.35; world.add(g);
    s.head = V(s.x, FLOOR + s.h - (s.rogue ? 0.15 : 0.15), s.z);
    s.lamp = new THREE.Mesh(new THREE.SphereGeometry(s.rogue ? 0.034 : 0.027, 16, 12), glow(colour, 1)); s.lamp.position.set(s.x, FLOOR + s.h + (s.rogue ? 0.04 : 0.42), s.z); world.add(s.lamp);
    const mid = HAT_TOP.clone().add(s.head).multiplyScalar(0.5); mid.y += 0.50 + HAT_TOP.distanceTo(s.head) * 0.14;
    s.curve = new THREE.QuadraticBezierCurve3(HAT_TOP, mid, s.head);
    s.beam = new THREE.Mesh(new THREE.TubeGeometry(s.curve, 90, 0.0095, 8, false), fade(colour, 1.15));
    s.packets = new THREE.InstancedMesh(new THREE.SphereGeometry(0.036, 14, 10), fade(colour, 1.7), 7); s.packets.frustumCulled = false;
    world.add(s.beam, s.packets); glass.push(s.beam, s.packets);
    s.rings = [0, 1 / 3, 2 / 3].map(off => {                      // what it sends out, at the height of its antennas
      const m = new THREE.Mesh(new THREE.RingGeometry(0.975, 1, 120), ringMat(colour, 0)); m.rotation.x = -Math.PI / 2; m.position.copy(s.head); fx.add(m); return { m, off };
    });
  }
}
const smooth = t => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const serving = (slot, p) => {                                    // 1 while this site serves the modem, 0 otherwise, with a short handover
  const d = Math.abs((((p - (slot + 0.5) / 4) % 1) + 1.5) % 1 - 0.5);
  return smooth((0.125 + 0.022 - d) / 0.044);
};
function setSites(p) {
  for (const s of SITES) {
    const w = serving(s.slot, p);
    s.beam.material.opacity = 0.62 * w; s.packets.material.opacity = w; s.beam.visible = s.packets.visible = w > 0.003;
    for (let j = 0; j < 7; j++) { const u = (j / 7 + 2 * p) % 1; s.packets.setMatrixAt(j, where.makeTranslation(s.curve.getPoint(u))); }
    s.packets.instanceMatrix.needsUpdate = true;
    const blink = 0.5 + 0.5 * Math.sin(TAU * (p * (s.rogue ? 8 : 4) + s.slot * 0.31));
    s.lamp.material.color.set(s.rogue ? ROGUE : HOT).multiplyScalar(0.35 + 0.9 * blink + 0.9 * w);
    const reach = s.rogue ? 1.55 : 1.05, loud = s.rogue ? 0.95 : 0.50 + 0.45 * w;
    for (const r of s.rings) { const t = (p * 2 + r.off + s.slot * 0.17) % 1; r.m.scale.setScalar(0.14 + t * reach); r.m.material.opacity = Math.pow(1 - t, 1.6) * loud * Math.min(1, t * 10); }
  }
}

// ---------- fx: rings on the floor under the modem, sparks rising from the floor ----------
const flat = (r0, r1, mat, y) => { const m = new THREE.Mesh(new THREE.RingGeometry(r0, r1, 200), mat); m.rotation.x = -Math.PI / 2; m.position.y = FLOOR + y; fx.add(m); return m; };
flat(1.30, 1.335, ringMat(HOT, 0.80), 0.002); flat(1.42, 1.43, ringMat(0xffffff, 0.20), 0.002);
const rings = [0, 1 / 3, 2 / 3].map(off => ({ m: flat(0.986, 1, ringMat(HOT, 0), 0.003), off }));
function sprite() {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.30, 'rgba(255,255,255,.85)'); r.addColorStop(0.6, 'rgba(255,255,255,.20)'); r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c);
}
const SPARKS = 260, hot = new THREE.Color(0xe6fbff), mid = new THREE.Color(HOT), cold = new THREE.Color(ACCENT).multiplyScalar(0.5), tint = new THREE.Color();
const sparkGeo = new THREE.BufferGeometry();
sparkGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(SPARKS * 3), 3)); sparkGeo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(SPARKS * 4), 4));
const sparks = new THREE.Points(sparkGeo, new THREE.PointsMaterial({ size: 0.15, map: sprite(), transparent: true, depthWrite: false, toneMapped: false, vertexColors: true }));   // three.js counts point sizes as if the lens were 90 degrees wide
sparks.frustumCulled = false; fx.add(sparks);
const rnd = mulberry32(41), seeds = Array.from({ length: SPARKS }, () => [rnd(), rnd(), rnd(), rnd(), rnd()]);
function setSparks(p) {
  const v = V();
  seeds.forEach((s, i) => {                                      // born and gone within the loop, once or twice
    const t = (p * (1 + Math.floor(s[4] * 2)) + s[0]) % 1, a = s[1] * TAU, r = 0.9 + 2.9 * s[2];
    v.set(Math.sin(a) * r + 0.10 * Math.sin(TAU * (t * 2 + s[0])), FLOOR + t * (0.7 + 1.9 * s[3]), Math.cos(a) * r * 0.8);
    const age = 0.2 + 0.8 * t, alpha = 0.80 * Math.min(1, t * 8) * (1 - t) ** 1.1;
    tint.copy(hot).lerp(mid, Math.min(1, age * 2.2)).lerp(cold, Math.max(0, age * 1.6 - 0.6));
    sparkGeo.attributes.position.setXYZ(i, v.x, v.y, v.z); sparkGeo.attributes.color.setXYZW(i, tint.r, tint.g, tint.b, alpha);
  });
  sparkGeo.attributes.position.needsUpdate = true; sparkGeo.attributes.color.needsUpdate = true;
}

function setPhase(p) {
  spin.position.set(0, HAT_Y + 0.022 * Math.sin(p * TAU * 2), 0);
  spin.rotation.set(0, TAU * p - 0.62 * Math.sin(TAU * p), 0);      // one turn, slow while face-on
  setSites(p);
  for (const r of rings) { const t = (p + r.off) % 1; r.m.scale.setScalar(0.9 + t * 0.9); r.m.material.opacity = Math.pow(1 - t, 1.5) * 0.7 * Math.min(1, t * 8); }
  setSparks(p);
}

const depthOnly = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide });
window.renderFrame = (p, layer = 'solid') => {
  setPhase(p); renderer.clear();
  if (layer === 'fx') {
    const shown = glass.map(m => m.visible); for (const m of glass) m.visible = false;
    fx.visible = false; world.visible = true; scene.overrideMaterial = depthOnly; renderer.render(scene, camera); scene.overrideMaterial = null;
    fx.visible = true; world.visible = false; renderer.render(scene, camera); world.visible = true;
    glass.forEach((m, i) => { m.visible = shown[i]; });
  } else {
    const upside = layer === 'mirror'; fx.visible = false;
    world.scale.y = upside ? -1 : 1; world.position.y = upside ? 2 * FLOOR : 0; world.updateMatrixWorld(true);
    renderer.render(scene, camera);
    world.scale.y = 1; world.position.y = 0; world.updateMatrixWorld(true);
  }
  return canvas.toDataURL('image/png');
};
window.floorY = () => { const v = V(0, FLOOR, 0).project(camera); return (1 - v.y) / 2 * H; };
window.glInfo = () => { const gl = renderer.getContext(), e = gl.getExtension('WEBGL_debug_renderer_info'); return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER); };

try { buildHat(); buildSites(); setPhase(0); document.body.dataset.ready = '1'; }
catch (e) { document.body.dataset.error = String(e && e.stack || e); }
