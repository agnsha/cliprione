// Cliprione site: the scroll story (layered room photo + a Three.js phone that lifts out of it) and the 3D app icon.
// The story is a pure function of p (0..1 through .story); ?p=0.4 freezes it for checks.
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const Q = new URLSearchParams(location.search), FROZEN = Q.has("p") ? +Q.get("p") : null;
const CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const smooth = (t) => t * t * (3 - 2 * t);
const span = (p, a, b) => smooth(clamp((p - a) / (b - a)));
const mix = (a, b, t) => a + (b - a) * t;

// ---------- video sources ----------
const vid = (src, preload = "auto") => { const v = document.createElement("video"); Object.assign(v, { src, muted: true, loop: true, playsInline: true, crossOrigin: "anonymous", preload }); v.setAttribute("playsinline", ""); return v; };
const STYLES = ["story", "versus", "stickman", "ps2", "pixel", "chat", "stats", "tier", "meme", "quiz", "terminal"];

// ---------- one phone: glossy body, rounded screen playing a video ----------
function roundedRectShape(w, h, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s;
}
function screenGeo(w, h, r) {
  const g = new THREE.ShapeGeometry(roundedRectShape(w, h, r), 12), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) + w / 2) / w, (p.getY(i) + h / 2) / h);
  return g;
}
const PH = { w: 1, h: 1.8, d: 0.1 }; // screen 0.92 x 1.636 plus an even 0.04-0.08 bezel
const bodyGeo = new RoundedBoxGeometry(PH.w, PH.h, PH.d, 6, 0.12);
const scrGeo = screenGeo(0.92, 0.92 * 16 / 9, 0.09);
function makePhone(video, bodyMat) {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(bodyGeo, bodyMat));
  const name = video.src.split("/").pop().replace(".mp4", "");
  const mat = new THREE.MeshBasicMaterial({ color: 0x111111, toneMapped: false });
  const poster = new THREE.TextureLoader().load(`v2/media/posters/${name}.jpg`, () => { if (!mat.map) { mat.map = poster; mat.color.set(0xffffff); mat.needsUpdate = true; } });
  poster.colorSpace = THREE.SRGBColorSpace;
  const tex = new THREE.VideoTexture(video); tex.colorSpace = THREE.SRGBColorSpace;
  const swap = () => { if (mat.map !== tex && video.readyState >= 2 && !video.paused) { mat.map = tex; mat.color.set(0xffffff); mat.needsUpdate = true; } };
  video.addEventListener("playing", swap); video.addEventListener("loadeddata", swap);
  const scr = new THREE.Mesh(scrGeo, mat);
  scr.position.z = PH.d / 2 + 0.002; g.add(scr);
  g.userData = { video, scr };
  return g;
}

function renderer(canvas, alpha = true) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: true, alpha, powerPreference: "high-performance" });
  r.setPixelRatio(Math.min(devicePixelRatio, innerWidth < 760 ? 1.5 : 2)); r.toneMapping = THREE.ACESFilmicToneMapping; r.outputColorSpace = THREE.SRGBColorSpace;
  return r;
}
function glOK() { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch { return false; } }

// =====================================================================
// the story
// =====================================================================
const story = document.querySelector(".story"), stage = document.getElementById("stage"), room = document.getElementById("room");
const hero = document.getElementById("hero"), glow = document.getElementById("glow"), cue = document.getElementById("cue");
const beats = [...document.querySelectorAll(".beat")].map((el) => ({ el, a: +el.dataset.in, b: +el.dataset.out }));
const ticks = [...document.querySelectorAll(".rail i")];
const progress = () => FROZEN ?? clamp(-story.getBoundingClientRect().top / Math.max(1, story.offsetHeight - stage.clientHeight));

function layout(p) {
  // the room: a slow dive toward the monitor (the back layer moves least)
  const s = mix(1, 2.5, span(p, 0, 0.32));
  room.style.transform = `scale(${s})`;
  room.style.opacity = String(1 - 0.75 * span(p, 0.06, 0.3) - 0.25 * span(p, 0.45, 0.6));
  room.style.filter = `blur(${(6 * span(p, 0.08, 0.3)).toFixed(2)}px)`;
  glow.style.opacity = String(span(p, 0.25, 0.4));
  // the hero copy leaves first and fastest
  const h = span(p, 0.02, 0.12);
  hero.style.opacity = String(1 - h); hero.style.transform = `translateY(${-h * 18}vh)`; hero.style.visibility = h > 0.995 ? "hidden" : "visible";
  hero.inert = h > 0.5;
  cue.style.opacity = String(1 - span(p, 0, 0.04));
  for (const b of beats) {
    const t = span(p, b.a, b.a + 0.04) * (1 - span(p, b.b - 0.04, b.b));
    b.el.style.opacity = String(t); b.el.style.visibility = t > 0.01 ? "visible" : "hidden";
    b.el.style.transform = `translateY(${(1 - t) * (p < b.a + 0.04 ? 4 : -4)}vh)`; b.el.inert = t < 0.5;
  }
  ticks.forEach((t, i) => t.style.setProperty("--f", span(p, beats[i].a, beats[i].b - 0.04).toFixed(3)));
}

function startStory() {
  if (!glOK()) { stage.classList.add("nogl"); return null; }
  const canvas = document.getElementById("gl"), R = renderer(canvas);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(30, 1, 0.1, 100); cam.position.set(0, 0, 10);
  const pm = new THREE.PMREMGenerator(R); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xffffff, 1.4); key.position.set(-3, 4, 6); scene.add(key);
  const rim = new THREE.PointLight(0xffd84d, 18, 12); rim.position.set(2.5, 1.5, 1); scene.add(rim);
  const bodyMat = new THREE.MeshPhysicalMaterial({ color: 0x0d0e11, metalness: 0.55, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.12 });

  const main = makePhone(vid("v2/media/clip.mp4"), bodyMat); scene.add(main);
  const ring = new THREE.Group(); scene.add(ring);
  const ringPhones = STYLES.slice(0, innerWidth < 760 ? 7 : STYLES.length).map((s) => { const ph = makePhone(vid(`v2/media/${s}.mp4`, "metadata"), bodyMat); ring.add(ph); return ph; });

  // screen point (px) at depth z -> world position; and world height for a px height at that depth
  const v3 = new THREE.Vector3();
  const toWorld = (x, y, z) => {
    v3.set((x / W) * 2 - 1, -(y / H) * 2 + 1, 0.5).unproject(cam).sub(cam.position).normalize();
    return cam.position.clone().add(v3.multiplyScalar((z - cam.position.z) / v3.z));
  };
  const worldH = (px, z) => (px / H) * 2 * (cam.position.z - z) * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));

  // where the phone stands in the photo (1920x1080 source: centre 1675,670, ~200px tall), through background-size: cover
  const photoPhone = () => {
    const sc = Math.max(W / 1920, H / 1080), ox = (W - 1920 * sc) * 0.635, oy = (H - 1080 * sc) * 0.4;
    return { x: ox + 1675 * sc, y: oy + 670 * sc, h: 215 * sc };
  };

  let W = 0, H = 0;
  const size = () => { const w = stage.clientWidth, h = stage.clientHeight; if (w === W && h === H) return; W = w; H = h; R.setSize(W, H, false); cam.aspect = W / H; cam.updateProjectionMatrix(); };
  size(); addEventListener("resize", size);

  let mx = 0, my = 0, tx = 0, ty = 0, sp = progress(), playing = new Set();
  if (matchMedia("(pointer: fine)").matches && !CALM) addEventListener("pointermove", (e) => { tx = e.clientX / innerWidth - 0.5; ty = e.clientY / innerHeight - 0.5; }, { passive: true });
  const play = (ph, on) => { const v = ph.userData.video; if (on && !playing.has(v)) { v.play().catch(() => {}); playing.add(v); } else if (!on && playing.has(v)) { v.pause(); playing.delete(v); } };

  function frame(p) {
    const phone = W < 760;
    // main phone keyframes: photo spot -> hero spot -> showcase -> into the ring
    const a = photoPhone(), z0 = 0;
    const show = phone ? { x: W * 0.5, y: H * 0.72, h: H * 0.42 } : { x: W * 0.68, y: H * 0.52, h: H * 0.72 };
    const rc = phone ? { x: W * 0.5, y: H * 0.74 } : { x: W * 0.74, y: H * 0.52 };
    const t1 = span(p, 0.03, 0.2);
    const x = mix(a.x, show.x, t1), y = mix(a.y, show.y, t1), hp = mix(a.h, show.h, t1);
    const ringT = span(p, 0.52, 0.66);
    const pos = toWorld(x, y, z0), sc = worldH(hp, z0) / PH.h;
    main.position.copy(pos); main.scale.setScalar(sc * mix(1, phone ? 0.62 : 0.7, ringT));
    main.position.lerp(toWorld(rc.x, rc.y, 0), ringT);
    main.rotation.set(mix(0.04, 0, t1) + my * 0.15, mix(-0.5, -0.22, t1) + mix(0, 0.22, span(p, 0.3, 0.5)) + mx * 0.35, mix(-0.13, 0, t1));
    main.visible = p < 0.995;
    // the ring of styles: fans out from behind the main phone, turns with the scroll
    const fan = span(p, 0.52, 0.68), spin = span(p, 0.52, 1);
    // ring centre and radius keep the left text column clear: it spans from 52% of the width to the right edge
    const R0 = phone ? toWorld(W * 0.92, rc.y, 0).x - toWorld(rc.x, rc.y, 0).x : toWorld(W * 0.97, rc.y, 0).x - toWorld(rc.x, rc.y, 0).x;
    ring.position.copy(toWorld(rc.x, rc.y, 0)); ring.position.z = -R0 * 0.75;
    ring.rotation.set(-0.12 + my * 0.1, spin * Math.PI * 1.1 + mx * 0.3, 0);
    const n = ringPhones.length, ringScale = Math.min(sc * (phone ? 0.5 : 0.56), (2 * Math.PI * R0 / n) / (PH.w * 1.35));
    ringPhones.forEach((ph, i) => {
      const ang = (i / ringPhones.length) * Math.PI * 2;
      const r = R0 * fan;
      ph.position.set(Math.sin(ang) * r, Math.sin(i * 1.7) * 0.25 * fan, Math.cos(ang) * r);
      ph.rotation.y = ang; ph.scale.setScalar(ringScale * fan + 0.0001);
      ph.visible = fan > 0.01; play(ph, fan > 0.05 && p < 0.99);
    });
    play(main, p < 0.99);
    // post beat: the whole set leans back and dims into the page
    const out = span(p, 0.9, 1);
    R.domElement.style.opacity = String(1 - out * 0.85);
    rim.intensity = 18 + 14 * span(p, 0.2, 0.4);
  }

  const tick = () => {
    const t = progress();
    sp = CALM || FROZEN !== null ? t : sp + (t - sp) * 0.12;
    mx += (tx - mx) * 0.06; my += (ty - my) * 0.06;
    layout(sp);
    if (stage.getBoundingClientRect().bottom > 0) { frame(sp); R.render(scene, cam); }
    requestAnimationFrame(tick);
  };
  tick();
  return true;
}

// =====================================================================
// the 3D app icon: tile, 9:16 reel and play triangle share one centre
// =====================================================================
function startIcon() {
  const host = document.getElementById("icon3d");
  if (!glOK()) return;
  const canvas = document.createElement("canvas"); host.prepend(canvas);
  const R = renderer(canvas), scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(28, 1, 0.1, 50); cam.position.set(0, 0, 9);
  const pm = new THREE.PMREMGenerator(R); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const dl = new THREE.DirectionalLight(0xffffff, 1.2); dl.position.set(-2, 3, 5); scene.add(dl);
  const rim = new THREE.PointLight(0xffd84d, 30, 10); rim.position.set(2.2, -1, 2); scene.add(rim);
  const icon = new THREE.Group(); scene.add(icon);
  const T = 2.4; // tile size; inner sizes follow build/icon.svg (960 tile -> 360x640 reel, triangle 208 wide)
  icon.add(new THREE.Mesh(new RoundedBoxGeometry(T, T, 0.36, 8, 0.5), new THREE.MeshPhysicalMaterial({ color: 0x15171c, metalness: 0.4, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.1 })));
  const k = T / 960, rw = 360 * k, rh = 640 * k;
  const reel = new THREE.Mesh(new THREE.ExtrudeGeometry(roundedRectShape(rw, rh, 64 * k), { depth: 0.08, bevelEnabled: true, bevelThickness: 0.025, bevelSize: 0.02, bevelSegments: 4, curveSegments: 12 }),
    new THREE.MeshPhysicalMaterial({ color: 0xffd84d, metalness: 0.1, roughness: 0.25, clearcoat: 1 }));
  reel.position.z = 0.18; icon.add(reel);
  const tri = new THREE.Shape(); const tw = 208 * k, th = 240 * k;
  tri.moveTo(-tw / 2, -th / 2); tri.lineTo(-tw / 2, th / 2); tri.lineTo(tw / 2, 0); tri.closePath();
  const play = new THREE.Mesh(new THREE.ExtrudeGeometry(tri, { depth: 0.04, bevelEnabled: true, bevelThickness: 0.015, bevelSize: 0.012, bevelSegments: 3 }),
    new THREE.MeshPhysicalMaterial({ color: 0x15171c, roughness: 0.3, clearcoat: 1 }));
  play.position.z = 0.18 + 0.08 + 0.02; icon.add(play);
  const size = () => { const s = host.clientWidth; R.setSize(s, s, false); cam.aspect = 1; cam.updateProjectionMatrix(); };
  size(); addEventListener("resize", size);
  document.getElementById("icon-fallback").remove();
  let mx = 0, my = 0, tx = 0, ty = 0, on = false;
  new IntersectionObserver(([e]) => (on = e.isIntersecting)).observe(host);
  host.addEventListener("pointermove", (e) => { const r = host.getBoundingClientRect(); tx = (e.clientX - r.left) / r.width - 0.5; ty = (e.clientY - r.top) / r.height - 0.5; });
  host.addEventListener("pointerleave", () => { tx = ty = 0; });
  const t0 = performance.now();
  const tick = (now) => {
    if (on || FROZEN !== null) {
      const t = (now - t0) / 1000; mx += (tx - mx) * 0.08; my += (ty - my) * 0.08;
      icon.rotation.y = (CALM ? -0.35 : Math.sin(t * 0.6) * 0.45) + mx * 0.8;
      icon.rotation.x = (CALM ? 0.12 : Math.sin(t * 0.45) * 0.12) + my * 0.6;
      icon.position.y = CALM ? 0 : Math.sin(t * 0.9) * 0.06;
      R.render(scene, cam);
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

const roomImg = document.getElementById("room-img");
const reveal = () => { roomImg.classList.add("in"); requestAnimationFrame(() => stage.classList.remove("wait")); };
(roomImg.complete ? roomImg.decode().catch(() => {}) : new Promise((r) => { roomImg.onload = roomImg.onerror = r; })).then(reveal);
setTimeout(reveal, 3500); // never hold the page longer than this on a slow line
const ok = startStory();
if (!ok) { const t = () => { layout(progress()); requestAnimationFrame(t); }; t(); }
startIcon();
