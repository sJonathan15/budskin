/* Guía 3D del rescate con ESP32. Medidas en milímetros, "y" hacia arriba. Solo dibuja cuando algo se mueve. */
import * as T from "./vendor/three.js";
import { guia } from "./rescate-textos.js";

const $ = (id) => document.getElementById(id);
const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
let idioma = localStorage.idioma || (navigator.language.startsWith("es") ? "es" : "en"), t = guia[idioma];

/* ---------- escena ---------- */
let r = null;
try { r = new T.WebGLRenderer({ antialias: true }); } catch { /* sin 3D quedan los textos, que son los que mandan */ }
const escena = new T.Scene(), camara = new T.PerspectiveCamera(32, 1, 1, 5000);
escena.background = new T.Color("#0a1038");
const V = (x, y, z) => new T.Vector3(x, y, z);
const M = (color, o = {}) => new T.MeshStandardMaterial({ color, roughness: .55, metalness: .05, ...o });
const ORO = M("#d8b45a", { metalness: .7, roughness: .3 }), ACERO = M("#d3d6da", { metalness: .6, roughness: .3 }), COBRE = M("#d98448", { metalness: .5, roughness: .35 });
const NEGRO = M("#1a1b22"), HUECO = M("#0b0b10", { roughness: .9 }), ALUMINIO = M("#aeb7d6", { metalness: .4, roughness: .4 });
function caja(w, h, d, mat, x, y, z, padre = escena, redondo = 0) {
  const m = new T.Mesh(redondo ? new T.RoundedBoxGeometry(w, h, d, 4, redondo) : new T.BoxGeometry(w, h, d), mat);
  m.position.set(x, y + h / 2, z); m.castShadow = m.receiveShadow = true; padre.add(m);
  return m;
}
function lienzo(w, h, ppm, pinta) {
  const c = Object.assign(document.createElement("canvas"), { width: w * ppm, height: h * ppm }), g = c.getContext("2d");
  pinta(g, c.width, c.height);
  const x = new T.CanvasTexture(c); x.colorSpace = T.SRGBColorSpace; x.anisotropy = 8;
  return x;
}
const rotulos = {};
function rotulo(clave, x, y, z, clase = "") {
  const e = Object.assign(document.createElement("span"), { className: clase });
  $("rotulos").append(e);
  rotulos[clave] = { e, p: V(x, y, z) };
}

escena.add(new T.HemisphereLight("#dfe6ff", "#27306e", 1.7));
const sol = new T.DirectionalLight("#fff", 2.4); sol.position.set(140, 380, 240); sol.castShadow = true;
sol.shadow.mapSize.set(2048, 2048); sol.shadow.bias = -.0004;
Object.assign(sol.shadow.camera, { left: -320, right: 320, top: 320, bottom: -320, near: 40, far: 1200 });
escena.add(sol);
const mesa = new T.Mesh(new T.PlaneGeometry(2400, 2400), M("#1c2452", { roughness: .95 }));
mesa.rotation.x = -Math.PI / 2; mesa.receiveShadow = true; escena.add(mesa);

// Portátil
const LX = -215, LZ = -30;
caja(150, 9, 105, ALUMINIO, LX, 0, LZ, escena, 3); caja(128, .6, 46, M("#2a2b34"), LX, 9, LZ - 14); caja(46, .6, 26, M("#99a2c4"), LX, 9, LZ + 30);
const tapa = new T.Group(); tapa.position.set(LX, 9, LZ - 52); tapa.rotation.x = -.32; escena.add(tapa);
caja(150, 98, 5, ALUMINIO, 0, 0, -2.5, tapa, 2);
const pantalla = new T.Mesh(new T.PlaneGeometry(138, 84), new T.MeshBasicMaterial({ map: lienzo(138, 84, 4, (g, W, H) => {
  g.fillStyle = "#070b26"; g.fillRect(0, 0, W, H); g.fillStyle = "#7de9c0"; g.font = "600 26px ui-monospace, monospace";
  ["$ ./budskin.sh restaurar 3 …", "  verde  Copia", "  rojo   Conexión", "$ _"].forEach((l, i) => g.fillText(l, 26, 56 + i * 46));
}) }));
pantalla.position.set(0, 50, .2); tapa.add(pantalla);
const pc1 = V(LX + 75, 4.5, LZ - 10), pc2 = V(LX + 75, 4.5, LZ + 18);
for (const p of [pc1, pc2]) caja(1, 5, 12, HUECO, p.x, 2, p.z);
rotulo("pc", LX, 118, LZ - 70); rotulo("usb1", pc1.x + 12, 18, pc1.z - 8); rotulo("usb2", pc2.x + 12, 18, pc2.z + 10);

// Protoboard: los 5 agujeros a-e de cada columna están unidos por dentro
const BH = 9, PASO = 2.54, colX = (n) => -37 + (n - 1) * PASO, FILA = { a: 13.2, c: 8.12, e: 3.04 };
caja(86, BH, 56, M("#f1f1f4", { roughness: .7 }), 0, 0, 0, escena, 1.2);
caja(86, .3, 2.2, M("#e14b4b"), 0, BH, -25.5); caja(86, .3, 2.2, M("#3c6fd8"), 0, BH, 25.5); caja(86, .4, 2.6, M("#cfd0d8"), 0, BH - .2, 0);
const hoyos = new T.InstancedMesh(new T.BoxGeometry(1, .4, 1), HUECO, 300), mtx = new T.Matrix4();
for (let i = 0, k = 0; i < 30; i++) for (let j = 0; j < 5; j++) for (const s of [1, -1]) hoyos.setMatrixAt(k++, mtx.setPosition(colX(i + 1), BH + .05, s * (3.04 + j * PASO)));
escena.add(hoyos);
const hoyo = (n, fila) => V(colX(n), BH, FILA[fila]);
// El color dice qué hace cada cable, no de qué color es el de verdad.
const HILOS = { v5: { col: 6, color: "#e0364a" }, gnd: { col: 11, color: "#15161c" }, d1: { col: 16, color: "#2bd08e" }, d2: { col: 21, color: "#f2f4ff" } };
for (const h of Object.values(HILOS)) caja(PASO * .9, .25, 14, new T.MeshBasicMaterial({ color: h.color, transparent: true, opacity: .4 }), colX(h.col), BH + .02, 8.1).castShadow = false;
rotulo("proto", 20, 16, -30); rotulo("v5", colX(6) - 6, 30, 20, "v5");

// ESP32 de 38 pines, con el USB hacia atrás
const EX = 105, EY = 12, ET = 1.6;
for (const s of [-9, 9]) caja(10, EY, 52, M("#3b4270", { roughness: .9 }), EX + s, 0, 0);
const esp = new T.Group(); esp.position.set(EX, EY, 0); escena.add(esp);
caja(28, ET, 58, M("#15171f"), 0, 0, 0, esp); caja(18, 3.2, 25, ACERO, 0, ET, 6, esp, .4); caja(18, .6, 7, M("#1b4fb7"), 0, ET, 25, esp); caja(9, 3.2, 7, ACERO, 0, ET, -26, esp, .6);
const PINES = ["3V3", "EN", "SP", "SN", "G34", "G35", "G32", "G33", "G25", "G26", "G27", "G14", "G12", "GND", "G13", "SD2", "SD3", "CMD", "5V"], pin = {};
PINES.forEach((n, k) => {
  const z = 22.86 - k * PASO, usado = ["G25", "G26", "GND"].includes(n);
  for (const x of [-12.7, 12.7]) { caja(2.4, 2.4, 2.4, NEGRO, x, ET, z, esp); caja(.64, 6, .64, ORO, x, ET + 2.4, z, esp); }
  const letra = new T.Mesh(new T.PlaneGeometry(6, 2.3), new T.MeshBasicMaterial({ map: lienzo(6, 2.3, 24, (g, W, H) => {
    g.fillStyle = usado ? "#7cc4ff" : "#15171f"; g.fillRect(0, 0, W, H); g.fillStyle = usado ? "#050926" : "#fff";
    g.font = "bold 44px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(n, W / 2, H / 2 + 2); }) }));
  letra.rotation.x = -Math.PI / 2; letra.position.set(-7.7, ET + .05, z); esp.add(letra);
  pin[n] = V(EX - 12.7, EY + ET + 8.4, z);
});
rotulo("esp", EX - 8, 22, 40); rotulo("pines", 62, 50, 4);

// Estuche acostado, con la pantalla hacia arriba
const SX = -20, SZ = 120;
caja(66, 24, 50, M("#e9ecfa", { roughness: .35 }), SX, 0, SZ, escena, 11.5); caja(52, .8, 28, M("#07080f", { roughness: .2 }), SX, 23.6, SZ);
const luz = new T.Mesh(new T.PlaneGeometry(49, 25), new T.MeshBasicMaterial({ color: "#7c8dff", transparent: true, opacity: .15 }));
luz.rotation.x = -Math.PI / 2; luz.position.set(SX, 24.6, SZ); escena.add(luz);
const puerto = V(SX, 7, SZ - 25);
rotulo("estuche", SX, 44, SZ + 16);

const cables = {};
function cable(id, color, pts, grueso, puntas) {
  const g = new T.TubeGeometry(new T.CatmullRomCurve3(pts, false, "centripetal"), 160, grueso, 10), m = new T.Mesh(g, M(color, { roughness: .42 }));
  m.castShadow = true; escena.add(m);
  const cab = puntas.map(([p, hacia, tipo]) => {
    const v = hacia.clone().sub(p).normalize();
    const h = new T.Mesh(tipo === "cobre" ? new T.CylinderGeometry(.45, .45, 5, 8) : tipo === "usb" ? new T.BoxGeometry(7, 14, 4) : new T.BoxGeometry(2.6, 14, 2.6),
      tipo === "cobre" ? COBRE : tipo === "usb" ? M("#4b5170") : NEGRO);
    h.position.copy(p).addScaledVector(v, tipo === "cobre" ? -1.5 : -7 * (tipo === "usb" ? 1 : -1));
    h.quaternion.setFromUnitVectors(V(0, 1, 0), v); h.castShadow = true; escena.add(h);
    return h;
  });
  cables[id] = { m, cab, total: g.index.count, va: 0, meta: 0 };
}
const cortePC = V(-46, 4, -40), corteE = V(-28, 4, 64);
cable("mitadPC", "#5b6286", [pc1.clone().add(V(8, 0, 0)), V(-110, 4, -26), V(-75, 4, -48), cortePC], 2.2, [[pc1.clone().add(V(8, 0, 0)), V(-110, 4, -10), "usb"]]);
cable("mitadE", "#5b6286", [puerto.clone().add(V(0, 0, -6)), V(-22, 4, 84), corteE], 2.2, [[puerto.clone().add(V(0, 0, -6)), V(SX, 7, 40), "usb"]]);
Object.entries(HILOS).forEach(([k, { col, color }], i) => {
  const off = (i - 1.5) * 1.7, e = hoyo(col, "e"), a = hoyo(col, "a"), sube = V(0, 6, 0);
  // Sin unir, los cuatro hilos quedan abiertos en abanico.
  cable(`sueltoPC-${k}`, color, [cortePC.clone().add(V(0, 0, off)), cortePC.clone().add(V(8, 3, off * 2)), cortePC.clone().add(V(18, 5, off * 4))], .8, [[cortePC.clone().add(V(20, 5.4, off * 4.5)), cortePC.clone().add(V(8, 3, off * 2)), "cobre"]]);
  cable(`sueltoE-${k}`, color, [corteE.clone().add(V(off, 0, 0)), corteE.clone().add(V(off * 2, 3, -8)), corteE.clone().add(V(off * 4, 5, -18))], .8, [[corteE.clone().add(V(off * 4.5, 5.4, -20)), corteE.clone().add(V(off * 2, 3, -8)), "cobre"]]);
  cable(`pc-${k}`, color, [cortePC.clone().add(V(0, 0, off)), V(cortePC.x + 12, 7, -32 + off * 2), V(e.x, 15, e.z - 10), e.clone().add(sube), e], .8, [[e, e.clone().add(sube), "cobre"]]);
  cable(`e-${k}`, color, [corteE.clone().add(V(off, 0, 0)), V(corteE.x + off * 3 + 8, 7, 42), V(a.x, 15, a.z + 10), a.clone().add(sube), a], .8, [[a, a.clone().add(sube), "cobre"]]);
});
Object.entries({ d1: "G25", d2: "G26", gnd: "GND" }).forEach(([k, n], i) => {
  const c = hoyo(HILOS[k].col, "c"), p = pin[n];
  cable(`esp-${k}`, HILOS[k].color, [c, c.clone().add(V(0, 12, 0)), V((c.x + p.x) / 2, 36 + i * 5, (c.z + p.z) / 2 + 4), p.clone().add(V(0, 12, 0)), p], .8,
    [[c, c.clone().add(V(0, 10, 0)), "puente"], [p, p.clone().add(V(0, 12, 0)), "puente"]]);
});
cable("usbESP", "#5b6286", [V(EX, EY + 3, -34), V(EX, 6, -72), V(0, 4, -95), V(-110, 4, 10), pc2.clone().add(V(8, 0, 0))], 1.7,
  [[pc2.clone().add(V(8, 0, 0)), V(-110, 4, 10), "usb"], [V(EX, EY + 3, -34), V(EX, 8, -60), "usb"]]);

const con = (p) => Object.keys(HILOS).map((k) => p + k), CORTADO = ["mitadPC", "mitadE"], UNIDO = [...CORTADO, ...con("pc-"), ...con("e-")], ESP = ["esp-d1", "esp-d2", "esp-gnd"];
const PASOS = [
  { cam: [-42, 480, 530], ve: [-74, 0, 18], cables: [...UNIDO, ...ESP, "usbESP"], rotulos: ["pc", "proto", "esp", "estuche"] },
  { cam: [-42, 470, 480], ve: [-74, 0, -16], cables: ["usbESP"], rotulos: ["pc", "esp", "usb2"] },
  { cam: [-10, 190, 165], ve: [-24, 0, 14], cables: [...CORTADO, ...con("sueltoPC-"), ...con("sueltoE-")], rotulos: [] },
  { cam: [-10, 130, 190], ve: [-22, 0, 82], cables: [...CORTADO, ...con("sueltoPC-"), ...con("sueltoE-")], rotulos: [] },
  { cam: [-2, 150, 140], ve: [-4, 4, 6], cables: UNIDO, rotulos: ["proto", "v5"] },
  { cam: [30, 215, 215], ve: [32, 6, 2], cables: [...UNIDO, ...ESP], rotulos: ["pines", "v5", "esp"] },
  { cam: [-42, 480, 530], ve: [-74, 0, 18], cables: [...UNIDO, ...ESP, "usbESP"], rotulos: ["usb1", "usb2", "estuche", "esp"], parpadea: true },
];

/* ---------- figura de la punta USB-C ---------- */
const CONTACTOS = { 1: "gnd", 4: "v5", 5: "x", 6: "d1", 7: "d2", 9: "v5", 12: "gnd" }, PINTA = { v5: "#ff5a6e", gnd: "#8f9bd0", d1: "#2bd08e", d2: "#f2f4ff", x: "#59628f" };
function punta() {
  const svg = (n, a, texto) => { const e = document.createElementNS("http://www.w3.org/2000/svg", n); for (const k in a) e.setAttribute(k, a[k]); if (texto) e.textContent = texto; return e; };
  $("contactos").replaceChildren(...Array.from({ length: 12 }, (_, i) => {
    const g = svg("g", {}), x = 40.5 + i * 22.45, que = CONTACTOS[i + 1];
    g.append(svg("rect", { x: x - 6, y: 27, width: 12, height: 36, rx: 3, fill: PINTA[que] || "#262b4c" }));
    return g;
  }), ...[[40.5, "GND"], [107.85, "5 V"], [164, t.datos], [220.1, "5 V"], [287.45, "GND"]].map(([x, s]) => svg("text", { x, y: 106 }, s)));
  $("punta").setAttribute("aria-label", t.figura);
}

/* ---------- pasos ---------- */
let paso = 0, viaje = null, pedido = 0, ultimo = 0, control = null;
const suave = (x) => (x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);
const mover = () => { if (r && !pedido) pedido = requestAnimationFrame(cuadro); };
function escribir() {
  const p = t.pasos[paso];
  document.documentElement.lang = idioma;
  document.title = `${t.titulo} · Budskin`;
  $("escena").setAttribute("aria-label", t.escena);
  $("volver").textContent = t.volver; $("idioma").textContent = t.otro;
  $("cuenta").textContent = t.cuenta(paso + 1, PASOS.length);
  $("titulo").textContent = p.titulo; $("texto").textContent = p.texto;
  $("lista").replaceChildren(...p.lista.map((x) => { const li = document.createElement("li"); li.append(Object.assign(document.createElement("span"), { textContent: x })); return li; }));
  $("bien").textContent = p.bien || ""; $("ojo").textContent = p.ojo || "";
  $("orden").hidden = !p.orden; $("orden").textContent = p.orden || "";
  $("punta").toggleAttribute("hidden", paso !== 3);
  $("antes").textContent = t.antes; $("antes").disabled = !paso;
  $("despues").textContent = paso === PASOS.length - 1 ? t.fin : t.despues;
  for (const [k, x] of Object.entries(rotulos)) x.e.textContent = t.rotulos[k];
  punta();
}
function ir(n, foco) {
  paso = Math.max(0, Math.min(PASOS.length - 1, n));
  history.replaceState(null, "", `#${paso + 1}`);
  escribir();
  $("cuerpo").scrollTop = 0;
  if (foco) $("cuerpo").focus({ preventScroll: true });
  const p = PASOS[paso];
  for (const [id, c] of Object.entries(cables)) { c.meta = +p.cables.includes(id); if (!c.meta || quieto || !paso) c.va = c.meta; }
  for (const [k, x] of Object.entries(rotulos)) x.e.style.opacity = +p.rotulos.includes(k);
  if (control) {
    viaje = { x: quieto ? 1 : 0, deC: camara.position.clone(), deV: control.target.clone(), aC: V(...p.cam), aV: V(...p.ve) };
    // Si queda poco ancho libre, la cámara se aleja lo justo.
    const libre = innerWidth > 760 ? (innerWidth - 426) / innerHeight : innerWidth / innerHeight;
    viaje.aC.sub(viaje.aV).multiplyScalar(Math.max(1, 1.08 / libre)).add(viaje.aV);
  }
  mover();
}
function cuadro(ahora) {
  pedido = 0;
  const dt = Math.min(.05, (ahora - ultimo) / 1000 || .016), p = PASOS[paso]; ultimo = ahora;
  let vivo = false;
  if (viaje) {
    viaje.x = Math.min(1, viaje.x + dt / .9);
    camara.position.lerpVectors(viaje.deC, viaje.aC, suave(viaje.x)); control.target.lerpVectors(viaje.deV, viaje.aV, suave(viaje.x));
    if (viaje.x === 1) viaje = null;
    vivo = true;
  }
  const crece = Object.values(cables).find((c) => c.meta && c.va < 1);     // los cables se tienden de uno en uno
  if (crece) { crece.va = Math.min(1, crece.va + dt / .3); vivo = true; }
  for (const c of Object.values(cables)) {
    c.m.visible = c.va > 0;
    c.m.geometry.setDrawRange(0, Math.floor(c.total * c.va / 6) * 6);
    for (const h of c.cab) h.visible = c.va === 1;
  }
  luz.material.opacity = p.parpadea && !quieto ? .15 + .3 * Math.max(0, Math.sin(ahora / 420)) : .15;
  if (p.parpadea && !quieto) vivo = true;
  vivo = control.update() || vivo;
  r.render(escena, camara);
  const v = V(0, 0, 0);
  for (const { e, p } of Object.values(rotulos)) {
    v.copy(p).project(camara);
    e.style.transform = `translate(${(v.x + 1) / 2 * innerWidth}px, ${(1 - v.y) / 2 * innerHeight}px) translate(-50%, -100%)`;
  }
  if (vivo) mover();
}
if (r) {
  r.shadowMap.enabled = true; r.toneMapping = T.NeutralToneMapping;
  $("escena").append(r.domElement);
  camara.position.set(...PASOS[0].cam);
  control = new T.OrbitControls(camara, r.domElement);
  Object.assign(control, { enableDamping: !quieto, minDistance: 40, maxDistance: 900, maxPolarAngle: Math.PI * .48 });
  control.addEventListener("change", mover);
  control.addEventListener("start", () => { viaje = null; });
  const medir = () => {
    r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.setSize(innerWidth, innerHeight);
    camara.aspect = innerWidth / innerHeight;
    // La hoja tapa un lado: el dibujo se centra en lo que queda libre.
    if (innerWidth > 760) camara.setViewOffset(innerWidth, innerHeight, -213, 0, innerWidth, innerHeight);
    else camara.setViewOffset(innerWidth, innerHeight, 0, innerHeight * .28, innerWidth, innerHeight);
    camara.updateProjectionMatrix();
    mover();
  };
  addEventListener("resize", medir); medir();
} else $("rotulos").hidden = true;
$("antes").onclick = () => ir(paso - 1, true);
$("despues").onclick = () => (paso === PASOS.length - 1 ? location.assign("/") : ir(paso + 1, true));
$("idioma").onclick = () => { idioma = localStorage.idioma = idioma === "es" ? "en" : "es"; t = guia[idioma]; escribir(); mover(); };
addEventListener("keydown", (e) => { if (e.target.closest("canvas, #cuerpo, body") && !e.ctrlKey && !e.altKey && !e.metaKey) { if (e.key === "ArrowRight") ir(paso + 1); if (e.key === "ArrowLeft") ir(paso - 1); } });
ir((parseInt(location.hash.slice(1)) || 1) - 1);
