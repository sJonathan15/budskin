/* El estuche en 3D. Medidas en milímetros; la pantalla guarda la proporción real de 320x172.
   Solo dibuja cuando algo se mueve: quieto no gasta GPU. */
import * as T from "./vendor/three.js";

const ANCHO = 66, ALTO = 51, FONDO = 25, REDONDO = 21, BISEL = 9;
const CORTE = 13.5;                       // altura donde la tapa se separa del cuerpo
const PANTALLA = { w: 46, h: 46 * 172 / 320, y: -5.2, r: 3.4 };
const COLORES = { blanco: "#f2f4fd", negro: "#1d1f2b", rosa: "#f58fc0", celeste: "#62c8f5" };

function redondeado(w, h, r) {
  const s = new T.Shape(), x = w / 2, y = h / 2;
  s.moveTo(-x + r, -y); s.lineTo(x - r, -y); s.absarc(x - r, -y + r, r, -Math.PI / 2, 0);
  s.lineTo(x, y - r); s.absarc(x - r, y - r, r, 0, Math.PI / 2);
  s.lineTo(-x + r, y); s.absarc(-x + r, y - r, r, Math.PI / 2, Math.PI);
  s.lineTo(-x, -y + r); s.absarc(-x + r, -y + r, r, Math.PI, Math.PI * 1.5);
  return s;
}
/** Placa redondeada con UV de 0 a 1, para pegarle la imagen. */
function placa(w, h, r) {
  const g = new T.ShapeGeometry(redondeado(w, h, r), 20), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + .5, p.getY(i) / h + .5);
  return g;
}
const canica = () => {
  const g = new T.ExtrudeGeometry(redondeado(ANCHO - BISEL * 2, ALTO - BISEL * 2, REDONDO - BISEL),
    { depth: FONDO - BISEL * 2, bevelThickness: BISEL, bevelSize: BISEL, bevelSegments: 24, curveSegments: 32 });
  g.translate(0, 0, -(FONDO - BISEL * 2) / 2);
  return g;
};

const BLANCO = new T.Color("#fff");

/** Resorte amortiguado: conserva la velocidad si lo interrumpen. */
class Resorte {
  constructor(v = 0, rigidez = 120, freno = 17) { Object.assign(this, { v, meta: v, vel: 0, rigidez, freno }); }
  paso(dt) {
    this.vel += ((this.meta - this.v) * this.rigidez - this.vel * this.freno) * dt;
    this.v += this.vel * dt;
    if (Math.abs(this.vel) < 1e-4 && Math.abs(this.meta - this.v) < 1e-4) { this.v = this.meta; this.vel = 0; return false; }
    return true;
  }
}

export function crearEscena(lienzo3d, imagen, { alMover, alSoltar }) {
  const r = new T.WebGLRenderer({ canvas: lienzo3d, antialias: true, alpha: true });
  r.toneMapping = T.NeutralToneMapping;
  r.localClippingEnabled = true;
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const escena = new T.Scene(), camara = new T.PerspectiveCamera(24, 1, 10, 800);
  const pmrem = new T.PMREMGenerator(r);
  escena.environment = pmrem.fromScene(new T.RoomEnvironment(), .03).texture;
  escena.environmentIntensity = .42;
  // Noche: luz de luna fría al frente, violeta por detrás y el neón de la plataforma desde abajo.
  const luna = new T.DirectionalLight("#dfe6ff", 1.7); luna.position.set(-50, 80, 90);
  const violeta = new T.DirectionalLight("#9a5bff", 2.6); violeta.position.set(90, 30, -50);
  const abajo = new T.PointLight("#fff", 2400, 170); abajo.position.set(0, -14, 62);
  escena.add(luna, violeta, abajo, new T.HemisphereLight("#8ea2ff", "#141a4a", .7));

  // La tapa y el cuerpo son la misma forma cortada por un plano, así la unión queda perfecta.
  const cortes = { cuerpo: new T.Plane(), tapa: new T.Plane(), labio: new T.Plane() };
  const plastico = (corte) => new T.MeshPhysicalMaterial({ color: COLORES.blanco, roughness: .3, clearcoat: 1, clearcoatRoughness: .1,
    side: T.DoubleSide, clippingPlanes: [corte] });
  const mCuerpo = plastico(cortes.cuerpo), mTapa = plastico(cortes.tapa), forma = canica();
  const estuche = new T.Group(), bisagra = new T.Group();
  estuche.add(new T.Mesh(forma, mCuerpo), bisagra);
  bisagra.position.set(0, CORTE, -FONDO / 2 + 1.5);
  const tapa = new T.Mesh(forma, mTapa);
  tapa.position.copy(bisagra.position).negate();
  bisagra.add(tapa);
  // Labio interior: rellena la ranura con sombra y se ve al abrir.
  const labio = new T.Mesh(forma, new T.MeshStandardMaterial({ color: "#a9a49b", roughness: .7, side: T.DoubleSide, clippingPlanes: [cortes.labio] }));
  labio.scale.set(.975, 1, .94);
  estuche.add(labio);

  // Interior: bandeja y los dos audífonos.
  const mInterior = new T.MeshStandardMaterial({ color: "#e9e6e0", roughness: .6 });
  const bandeja = new T.Mesh(placa(ANCHO - 3.4, FONDO - 3.4, 10), mInterior);
  bandeja.rotation.x = -Math.PI / 2; bandeja.position.y = CORTE - 1.2;
  estuche.add(bandeja);
  const mBud = new T.MeshPhysicalMaterial({ color: COLORES.blanco, roughness: .25, clearcoat: 1 });
  const mOscuro = new T.MeshStandardMaterial({ color: "#1b1c1f", roughness: .5 });
  for (const lado of [-1, 1]) {
    const bud = new T.Group();
    const cabeza = new T.Mesh(new T.SphereGeometry(6.2, 40, 28), mBud); cabeza.scale.set(1, .92, .95);
    const goma = new T.Mesh(new T.SphereGeometry(3.4, 28, 20), mInterior); goma.position.set(-lado * 5.6, .6, 1.2); goma.scale.set(.8, 1, 1);
    const tallo = new T.Mesh(new T.CapsuleGeometry(2.5, 12, 10, 24), mBud); tallo.position.set(lado * 2.6, -8, 0);
    const micro = new T.Mesh(new T.CapsuleGeometry(.7, 2.4, 6, 12), mOscuro); micro.position.set(lado * 2.6, 1.6, 5.4);
    bud.add(cabeza, goma, tallo, micro);
    bud.position.set(lado * 14, CORTE + 2.6, 0);
    estuche.add(bud);
  }

  // Pantalla: vidrio negro, imagen encendida encima y una luz de estado.
  const frente = FONDO / 2;
  const vidrio = new T.Mesh(placa(PANTALLA.w + 2.6, PANTALLA.h + 2.6, PANTALLA.r + 1.3),
    new T.MeshPhysicalMaterial({ color: "#08090a", roughness: .12, clearcoat: 1, clearcoatRoughness: .04 }));
  vidrio.position.set(0, PANTALLA.y, frente + .04);
  const textura = new T.CanvasTexture(imagen);
  textura.colorSpace = T.SRGBColorSpace; textura.anisotropy = 8;
  const mPantalla = new T.MeshBasicMaterial({ map: textura, toneMapped: false });
  const pantalla = new T.Mesh(placa(PANTALLA.w, PANTALLA.h, PANTALLA.r), mPantalla);
  pantalla.position.set(0, PANTALLA.y, frente + .1);
  const mLuz = new T.MeshBasicMaterial({ color: "#c9c6c0", toneMapped: false });
  const luz = new T.Mesh(new T.CircleGeometry(.55, 24), mLuz); luz.position.set(0, PANTALLA.y - PANTALLA.h / 2 - 3.6, frente + .06);
  const puerto = new T.Mesh(placa(9, 3.2, 1.6), mOscuro); puerto.rotation.x = Math.PI / 2; puerto.position.y = -ALTO / 2 - .03;
  estuche.add(vidrio, pantalla, luz, puerto);
  const mundo = new T.Group();              // estuche y plataforma se inclinan juntos
  mundo.add(estuche);
  escena.add(mundo);

  // Plataforma con dos aros de neón y un aro grande detrás. El brillo es una textura, no un filtro: casi no cuesta.
  const suelo = -ALTO / 2 - 1.2;
  const mBase = new T.MeshStandardMaterial({ color: "#0a1038", roughness: .42, metalness: .3, envMapIntensity: .35 });
  const mNeon = new T.MeshBasicMaterial({ toneMapped: false });
  const halo = (radio, ancho, fuerza) => {
    const k = Object.assign(document.createElement("canvas"), { width: 512, height: 512 }), d = k.getContext("2d");
    const lado = (radio + ancho) * 2, a = Math.max(0, (radio - ancho) / (lado / 2)), m = radio / (lado / 2);
    const g = d.createRadialGradient(256, 256, 0, 256, 256, 256);
    g.addColorStop(a, "rgba(255,255,255,0)");
    g.addColorStop(a + (m - a) * .65, `rgba(255,255,255,${fuerza * .22})`);
    g.addColorStop(m, `rgba(255,255,255,${fuerza})`);
    g.addColorStop(m + (1 - m) * .35, `rgba(255,255,255,${fuerza * .22})`);
    g.addColorStop(1, "rgba(255,255,255,0)");
    d.fillStyle = g; d.fillRect(0, 0, 512, 512);
    return new T.Mesh(new T.PlaneGeometry(lado, lado), new T.MeshBasicMaterial({ map: new T.CanvasTexture(k), transparent: true,
      depthWrite: false, blending: T.AdditiveBlending, toneMapped: false }));
  };
  for (const [r1, r2, alto, y] of [[46, 47, 2.6, 0], [50, 51, 2.2, -2.6]]) {
    const disco = new T.Mesh(new T.CylinderGeometry(r1, r2, alto, 128), mBase);
    disco.position.y = suelo + y - alto / 2;
    mundo.add(disco);
  }
  const halos = [];
  for (const [radio, y, grosor, ancho] of [[41, .1, .42, 9], [50.4, -2.6, .22, 12]]) {
    const aro = new T.Mesh(new T.TorusGeometry(radio, grosor, 10, 160), mNeon), h = halo(radio, ancho, .5);
    aro.rotation.x = h.rotation.x = -Math.PI / 2;
    aro.position.y = suelo + y; h.position.y = suelo + y + .12;
    mundo.add(aro, h); halos.push(h);
  }
  const aroGrande = new T.Mesh(new T.TorusGeometry(43, .32, 10, 200), mNeon), haloGrande = halo(43, 13, .5);
  aroGrande.position.set(20, 6, -60); haloGrande.position.set(20, 6, -60.5);
  escena.add(aroGrande, haloGrande); halos.push(haloGrande);

  // El neón toma el color de la foto; el navegador convierte de oklch.
  const neon = new T.Color("#22d3ff"), neonMeta = neon.clone();
  const muestra = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  function encender() {
    mNeon.color.copy(neon).lerp(BLANCO, .35);
    abajo.color.copy(neon);
    for (const h of halos) h.material.color.copy(neon);
  }
  encender();

  // Sombra de contacto pintada una sola vez: más barata que calcularla en cada cuadro.
  const s = Object.assign(document.createElement("canvas"), { width: 256, height: 256 }), c = s.getContext("2d");
  const g = c.createRadialGradient(128, 128, 0, 128, 128, 128);
  g.addColorStop(0, "rgba(0,2,20,.85)"); g.addColorStop(.5, "rgba(0,2,20,.45)"); g.addColorStop(1, "rgba(0,2,20,0)");
  c.fillStyle = g; c.fillRect(0, 0, 256, 256);
  const sombra = new T.Mesh(new T.PlaneGeometry(76, 40), new T.MeshBasicMaterial({ map: new T.CanvasTexture(s), transparent: true, depthWrite: false }));
  sombra.rotation.x = -Math.PI / 2; sombra.position.y = suelo + .06;
  mundo.add(sombra);

  /* ---------- movimiento ---------- */
  const giroY = new Resorte(-.42), giroX = new Resorte(.17), abierta = new Resorte(0, 70, 11), lejos = new Resorte(0, 60, 15), brillo = new Resorte(1, 90, 19), salto = new Resorte(0, 170, 13);
  const todos = [giroY, giroX, abierta, lejos, brillo, salto];
  let reposo = [-.42, .17], distancia = 200, pedido = 0, ultimo = 0, latido = false;
  const v = new T.Vector3();

  function cuadro(ahora) {
    pedido = 0;
    const dt = Math.min((ahora - ultimo) / 1000 || .016, .033); ultimo = ahora;
    let vivo = false;
    for (const x of todos) {
      if (quieto) { x.v = x.meta; x.vel = 0; } else for (let i = 0; i < 4; i++) vivo = x.paso(dt / 4) || vivo;
    }
    mundo.rotation.x = giroX.v;
    estuche.rotation.y = giroY.v;
    if (!neon.equals(neonMeta)) {
      neon.lerp(neonMeta, quieto ? 1 : .09);
      if (Math.abs(neon.r - neonMeta.r) + Math.abs(neon.g - neonMeta.g) + Math.abs(neon.b - neonMeta.b) < .004) neon.copy(neonMeta);
      encender();
      vivo = true;
    }
    estuche.position.y = salto.v;
    camara.position.set(0, 6 + lejos.v * 5, distancia * (1 + lejos.v * .14));
    camara.lookAt(0, .5 + lejos.v * 6, 0);
    bisagra.rotation.x = -abierta.v * 1.75;
    mPantalla.color.setScalar(Math.max(0, brillo.v));
    if (latido) mLuz.color.set("#ffb224").multiplyScalar(quieto ? 1 : .55 + .45 * Math.sin(ahora / 260));
    mundo.updateMatrixWorld(true);
    // Los planos de corte viven en el mundo: siguen al cuerpo y a la tapa por separado.
    cortes.cuerpo.set(v.set(0, -1, 0), CORTE - .2).applyMatrix4(estuche.matrixWorld);
    cortes.labio.set(v.set(0, -1, 0), CORTE + .9).applyMatrix4(estuche.matrixWorld);
    cortes.tapa.set(v.set(0, 1, 0), -CORTE - .2).applyMatrix4(tapa.matrixWorld);
    r.render(escena, camara);
    if (vivo || (latido && !quieto)) mover();
  }
  const mover = () => { if (!pedido) pedido = requestAnimationFrame(cuadro); };

  function medir() {
    const { clientWidth: w, clientHeight: h } = lienzo3d;
    if (!w || !h) return;
    r.setPixelRatio(2);   // siempre al doble: bordes lisos también en pantallas normales
    r.setSize(w, h, false);
    camara.aspect = w / h;
    const t = Math.tan((camara.fov / 2) * Math.PI / 180);
    distancia = Math.max(49 / t, 57 / (t * camara.aspect));   // que quepa la plataforma; al abrir la tapa se aleja
    camara.updateProjectionMatrix();
    mover();
  }
  new ResizeObserver(medir).observe(lienzo3d);

  /* ---------- manos ---------- */
  const rayo = new T.Raycaster(), punto = new T.Vector2();
  function tocar(e, quien) {
    const b = lienzo3d.getBoundingClientRect();
    punto.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
    rayo.setFromCamera(punto, camara);
    return rayo.intersectObject(quien, true)[0];
  }
  let agarre = null, conFoto = false;
  const mirar = (y, x) => { giroY.meta = y; giroX.meta = x; mover(); };
  lienzo3d.onpointerdown = (e) => {
    if (agarre || e.button) return;
    const t = conFoto && tocar(e, pantalla);
    if (!t && !tocar(e, estuche)) return;
    agarre = t ? { foto: true, uv: t.uv.clone() } : { x: e.clientX, y: e.clientY, gy: giroY.v, gx: giroX.v, t: e.timeStamp, v: 0 };
    if (t) mirar(0, .02);
    lienzo3d.setPointerCapture(e.pointerId);
    lienzo3d.classList.add("agarrando");
  };
  lienzo3d.onpointermove = (e) => {
    if (agarre?.foto) {
      const t = tocar(e, vidrio);
      if (t) { alMover((t.uv.x - agarre.uv.x) * imagen.width, -(t.uv.y - agarre.uv.y) * imagen.height); agarre.uv.copy(t.uv); }
    } else if (agarre) {
      // Pegado al dedo, sin retraso; arriba y abajo cede como un elástico en vez de frenar en seco.
      const x = agarre.gx + (e.clientY - agarre.y) / 170, tope = Math.max(0, Math.min(.6, x)), pasa = x - tope;
      const dt = Math.max(1, e.timeStamp - agarre.t) / 1000, y = agarre.gy + (e.clientX - agarre.x) / 130;
      agarre.v = .6 * (y - giroY.v) / dt + .4 * agarre.v;
      agarre.t = e.timeStamp;
      giroY.v = y; giroY.vel = 0;
      giroX.v = tope + pasa * .16 / (.16 + .55 * Math.abs(pasa)) * .55; giroX.vel = 0;
      mirar(giroY.v, giroX.v);
    } else {
      lienzo3d.style.cursor = tocar(e, estuche) ? "grab" : "";
    }
  };
  const soltar = (e) => {
    if (!agarre) return;
    if (agarre.foto) alSoltar();
    // Conserva el impulso de la mano: con un tirón fuerte da una vuelta más antes de volver.
    else if (!quieto && e.timeStamp - agarre.t < 60) giroY.vel = Math.max(-26, Math.min(26, agarre.v));
    // Vuelve al frente por el camino corto, aunque le hayan dado varias vueltas.
    giroY.v -= Math.round((giroY.v + giroY.vel * .22) / (2 * Math.PI)) * 2 * Math.PI;
    agarre = null;
    lienzo3d.classList.remove("agarrando");
    mirar(...reposo);
  };
  lienzo3d.onpointerup = lienzo3d.onpointercancel = soltar;

  return {
    imagenLista() { textura.needsUpdate = true; mover(); },
    /** De frente para acomodar la foto; de tres cuartos cuando solo se mira. */
    acomodar(si) {
      conFoto = si;
      reposo = si ? [-.16, .13] : [-.42, .17];
      if (!agarre && !abierta.meta) mirar(...reposo);
    },
    color(nombre) {
      for (const m of [mCuerpo, mTapa, mBud]) m.color.set(COLORES[nombre] || COLORES.blanco);
      mover();
    },
    tono(grados) {
      muestra.fillStyle = `oklch(.8 .16 ${grados})`;
      muestra.fillRect(0, 0, 1, 1);
      const [r, g, b] = muestra.getImageData(0, 0, 1, 1).data;
      neonMeta.setRGB(r / 255, g / 255, b / 255, T.SRGBColorSpace);
      mover();
    },
    /** nada | listo | trabajando */
    estado(cual) {
      latido = cual === "trabajando";
      if (!latido) mLuz.color.set(cual === "listo" ? "#2bf5b0" : "#5b6488");
      brillo.meta = latido ? .16 : 1;
      mover();
    },
    brincar() { if (!quieto) { salto.vel = 46; mover(); } },
    celebrar() {
      this.posar(-.3, .3, 1);
      setTimeout(() => this.posar(...reposo, 0), 2600);
    },
    posar(y, x, tapaAbierta) { abierta.meta = lejos.meta = tapaAbierta; mirar(y, x); },
  };
}
