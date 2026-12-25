import { textos } from "./textos.js";
import { crearEscena } from "./escena.js";

const $ = (id) => document.getElementById(id);
const llave = document.querySelector("meta[name=llave]").content;
const ANCHO = 320, ALTO = 172;
const lienzo = $("lienzo"), ctx = lienzo.getContext("2d");   // la imagen de la pantalla; el 3D la usa de textura

let idioma = localStorage.idioma || (navigator.language.startsWith("es") ? "es" : "en");
let t = textos[idioma];
let estado = null, caido = false, aviso = "";
let hueco = 0, foto = null, enviada = null;     // enviada: la foto del trabajo en curso
const vista = { zoom: 1, x: 0.5, y: 0.5 };      // x, y: qué parte de la foto queda al centro (0 a 1)

/* ---------- vista previa ---------- */
function pintar(c = ctx, w = lienzo.width, h = lienzo.height) {
  const img = foto || actual[hueco];
  c.fillStyle = "#0c0d0f";
  c.fillRect(0, 0, w, h);
  if (c === ctx) escena?.imagenLista();
  if (!img) {
    c.fillStyle = "#fff";
    c.font = "500 34px Rubik";
    c.textAlign = "center";
    c.fillText(t.vacio, w / 2, h / 2 + 12);
    return;
  }
  const v = foto ? vista : { zoom: 1, x: 0.5, y: 0.5 };
  const e = Math.max(w / img.width, h / img.height) * v.zoom;
  const iw = img.width * e, ih = img.height * e;
  c.imageSmoothingQuality = "high";
  c.drawImage(img, -(iw - w) * v.x, -(ih - h) * v.y, iw, ih);
}

/** Matiz dominante de lo que se ve, pesado por saturación: de ahí sale el color del neón. */
function tenir() {
  if (!foto && !actual[hueco]) return;
  const m = Object.assign(document.createElement("canvas"), { width: 40, height: 22 });
  const c = m.getContext("2d", { willReadFrequently: true });
  c.drawImage(lienzo, 0, 0, 40, 22);
  const p = c.getImageData(0, 0, 40, 22).data;
  let a = 0, b = 0;
  for (let i = 0; i < p.length; i += 4) {
    const [r, g, z] = [p[i], p[i + 1], p[i + 2]].map((v) => (v / 255) ** 2.2);
    const L = Math.cbrt(.4122 * r + .5363 * g + .0515 * z), M = Math.cbrt(.2119 * r + .6807 * g + .1074 * z), S = Math.cbrt(.0883 * r + .2817 * g + .63 * z);
    const oa = 1.978 * L - 2.4286 * M + .4506 * S, ob = .0259 * L + .7828 * M - .8087 * S, peso = Math.hypot(oa, ob);
    a += oa * peso; b += ob * peso;
  }
  if (Math.hypot(a, b) < 0.5) return;               // foto casi gris: se queda el color anterior
  const tono = ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360;
  document.documentElement.style.setProperty("--tono", tono);
  escena?.tono(tono);
}

function mover(dx, dy) {
  const e = Math.max(lienzo.width / foto.width, lienzo.height / foto.height) * vista.zoom;
  const sx = foto.width * e - lienzo.width, sy = foto.height * e - lienzo.height;
  const tope = (v) => Math.min(1, Math.max(0, v));
  if (sx > 0.5) vista.x = tope(vista.x - dx / sx);
  if (sy > 0.5) vista.y = tope(vista.y - dy / sy);
  pintar();
}
function acercar(z) {
  vista.zoom = Math.min(4, Math.max(1, z));
  $("zoom").value = vista.zoom;
  pintar();
}

async function usar(archivo) {
  if (!archivo) return;
  try {
    foto = await createImageBitmap(archivo);
  } catch {
    aviso = t.noImagen;
    return dibujar();
  }
  Object.assign(vista, { x: 0.5, y: 0.5 });
  aviso = "";
  acercar(1);
  tenir();
  dibujar();
}

$("archivo").onchange = (e) => { usar(e.target.files[0]); e.target.value = ""; };
$("zoom").oninput = (e) => acercar(+e.target.value);
$("zoom").onchange = tenir;
$("quitar").onclick = () => { foto = null; pintar(); tenir(); dibujar(); $("archivo").focus(); };

let escena = null;
try {
  escena = crearEscena($("tresd"), lienzo, { alMover: (dx, dy) => foto && mover(dx, dy), alSoltar: tenir });
} catch {
  $("tresd").hidden = true;      // sin WebGL: el mismo estuche, plano
  $("plano").hidden = false;
  lienzo.tabIndex = 0;
}
const vistaPrevia = escena ? $("tresd") : lienzo;
document.fonts.load("500 34px Rubik").then(() => pintar());

function vestir(color) {
  localStorage.color = document.documentElement.dataset.estuche = color;
  escena?.color(color);
}
const colorInicial = localStorage.color in t.colores ? localStorage.color : "blanco";
for (const color of Object.keys(t.colores)) {
  const l = document.createElement("label"), i = Object.assign(document.createElement("input"), { type: "radio", name: "color", value: color });
  l.className = color;
  i.checked = color === colorInicial;
  i.onchange = () => vestir(color);
  l.append(i);
  $("colores").append(l);
}
vestir(colorInicial);
// Sin la ventana al frente, los pétalos se quedan quietos y no gastan.
addEventListener("blur", () => document.body.classList.add("pausa"));
addEventListener("focus", () => document.body.classList.remove("pausa"));
lienzo.onpointermove = (e) => {
  if (!foto || !(e.buttons & 1)) return;
  lienzo.setPointerCapture(e.pointerId);
  const k = lienzo.width / lienzo.clientWidth;
  mover(e.movementX * k, e.movementY * k);
};
lienzo.onpointerup = () => foto && tenir();
vistaPrevia.onkeydown = (e) => {
  const d = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[e.key];
  if (!foto || !(d || "+-".includes(e.key))) return;
  e.preventDefault();
  d ? mover(...d) : acercar(vista.zoom + (e.key === "+" ? 0.1 : -0.1));
};
const zona = $("escenario");
zona.ondragover = (e) => { e.preventDefault(); zona.classList.add("encima"); };
zona.ondragleave = (e) => zona.contains(e.relatedTarget) || zona.classList.remove("encima");
zona.ondrop = (e) => { e.preventDefault(); zona.classList.remove("encima"); usar(e.dataTransfer.files[0]); };

/* ---------- fondos que tiene el estuche ---------- */
let actual = [], marca = 0;
async function cargarFondos() {
  marca = estado.marca;
  actual = await Promise.all([0, 1, 2, 3, 4].map(async (n) => {
    const r = await fetch(`/api/fondo/${n}?${marca}`);
    return r.ok ? createImageBitmap(await r.blob()) : null;
  }));
  pintar();
  tenir();
  dibujar();
}

function elegirHueco(n, enfocar) {
  if (n !== hueco && !enfocar) escena?.brincar();   // con teclado se repite mucho: sin salto
  hueco = n;
  if (!foto) { pintar(); tenir(); }
  dibujar();
  if (enfocar) $("fila").children[n].focus();
}
for (let n = 0; n < 5; n++) {
  const b = Object.assign(document.createElement("button"), { type: "button", className: "hueco" });
  b.setAttribute("role", "radio");
  b.append(document.createElement("span"), document.createElement("span"));
  b.firstChild.append(document.createElement("i"));
  b.onclick = () => elegirHueco(n);
  b.onkeydown = (e) => {
    const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: 4, ArrowUp: 4 }[e.key];
    if (d) { e.preventDefault(); elegirHueco((n + d) % 5, true); }
  };
  $("fila").append(b);
}

/* ---------- riesgos y consentimiento ---------- */
const riesgos = await (await fetch("aviso.json")).json();   // el mismo texto que muestra la consola
/** Abre el aviso. Responde true solo si la persona marcó todo y aceptó ahora. */
async function leerAviso() {
  const a = riesgos[idioma], ya = !!estado.consentimiento, d = $("aviso");
  poner($("t-aviso"), a.titulo);
  poner($("aviso-intro"), a.intro);
  poner($("aviso-resp"), a.responsabilidad);
  poner($("aviso-no"), ya ? t.cerrar : a.no);
  poner($("aviso-si"), a.aceptar);
  $("aviso-puntos").replaceChildren(...a.puntos.map(([titulo, texto]) => {
    const li = document.createElement("li");
    li.append(Object.assign(document.createElement("strong"), { textContent: titulo }), Object.assign(document.createElement("span"), { textContent: texto }));
    return li;
  }));
  $("aviso-casillas").replaceChildren(...a.casillas.map((texto) => {
    const l = document.createElement("label"), c = Object.assign(document.createElement("input"), { type: "checkbox", disabled: true });
    c.onchange = () => { $("aviso-si").disabled = !!$("aviso-casillas").querySelector("input:not(:checked)"); };
    l.append(c, Object.assign(document.createElement("span"), { textContent: texto }));
    return l;
  }));
  $("aviso-casillas").hidden = $("aviso-si").hidden = $("aviso-registro").hidden = ya;
  $("aviso-si").disabled = true;
  d.returnValue = "no";
  d.showModal();
  // Las casillas se activan al llegar al final del texto: nadie acepta algo que no tuvo delante.
  const texto = d.querySelector(".aviso-texto");
  texto.scrollTop = 0;
  texto.onscroll = () => {
    if (texto.scrollTop + texto.clientHeight < texto.scrollHeight - 12) return;
    d.querySelectorAll("input").forEach((c) => { c.disabled = false; });
    if (!ya) poner($("aviso-registro"), a.registro);
  };
  if (!ya) poner($("aviso-registro"), a.baja);
  texto.onscroll();
  await new Promise((listo) => d.addEventListener("close", listo, { once: true }));
  if (ya || d.returnValue !== "si") return false;
  const r = await fetch(`/api/aceptar?${new URLSearchParams({ version: riesgos.version, idioma })}`, { method: "POST", headers: { "X-Budskin": llave } }).catch(() => null);
  await consultar();
  return !!r?.ok;
}
$("ver-aviso").onclick = leerAviso;

/* ---------- hablar con el servidor ---------- */
async function pedir(ruta, cuerpo) {
  aviso = "";
  if (!estado.consentimiento && !estado.reparacion && !(await leerAviso())) { enviada = null; return dibujar(); }
  const r = await fetch(ruta, { method: "POST", headers: { "X-Budskin": llave }, body: cuerpo }).catch(() => null);
  if (r && !r.ok) { const j = await r.json(); aviso = t.e[j.error] || t.e.otro; }
  await consultar();
}
async function instalar() {
  const c = Object.assign(document.createElement("canvas"), { width: ANCHO, height: ALTO });
  pintar(c.getContext("2d"), ANCHO, ALTO);
  enviada = foto;
  pedir(`/api/instalar?hueco=${hueco}`, await new Promise((ok) => c.toBlob(ok, "image/png")));
}
const restaurar = (n, copia) => pedir(`/api/restaurar?${new URLSearchParams({ hueco: n, copia })}`);

async function consultar() {
  const antes = estado?.trabajo?.estado;
  try {
    estado = await (await fetch("/api/estado")).json();
    caido = false;
  } catch {
    caido = true;
  }
  if (!caido && antes === "corriendo" && estado.trabajo.estado === "listo") {
    if (estado.trabajo.tipo === "instalar") escena?.celebrar();
    if (foto === enviada) foto = enviada = null;  // ya vive en el estuche: el escenario muestra lo instalado
    pintar();
  }
  dibujar();
  if (estado && estado.marca !== marca && estado.compatible) cargarFondos();
}

/* ---------- qué toca hacer ahora ---------- */
function situacion() {
  const e = estado, a = t.a;
  if (e.trabajo?.estado === "corriendo") return { txt: a.corriendo, pasos: true };
  if (e.faltan.length) return { txt: a.faltan, orden: e.faltan.includes("sg_raw") ? "# sg3_utils / sg3-utils\n./instalar.sh" : "./instalar.sh" };
  if (e.conexion === "sin_permiso") return { txt: a.permiso, orden: "./instalar.sh --permisos" };
  const puesto = ["normal", "descarga"].includes(e.conexion);
  if (e.reparacion) return { txt: puesto ? a.reparar : a.repararSinCable, hacer: puesto && (() => restaurar(e.reparacion.hueco, e.reparacion.copia)) };
  if (!puesto) return { txt: a.nada };
  if (e.compatible === null) return { txt: a.leer, hacer: () => pedir("/api/leer") };
  if (e.compatible === "") return { txt: a.otro, hacer: copiarInstrucciones };
  if (!foto) return { txt: a.elegir, acepto: true };
  return { txt: a.instalar(hueco + 1), hacer: instalar, acepto: true };
}
async function copiarInstrucciones() {
  await navigator.clipboard.writeText("https://github.com/sJonathan15/budskin/blob/main/AGENTS.md\n\n" +
    (idioma === "es" ? "Lee ese archivo y ayúdame a estudiar mi estuche en modo de solo lectura. Mis copias están en ~/.local/share/budskin/copias."
      : "Read that file and help me study my case in read-only mode. My copies are in ~/.local/share/budskin/copias."));
  aviso = t.copiado;
  dibujar();
}

const poner = (el, texto) => { if (el.textContent !== texto) el.textContent = texto; };
function dibujar() {
  if (!estado) return;
  const s = situacion(), tr = estado.trabajo, corriendo = tr?.estado === "corriendo";
  document.documentElement.lang = idioma;
  document.querySelectorAll("[data-t]").forEach((x) => poner(x, t[x.dataset.t]));
  poner($("t-idioma"), t.otro);
  poner($("conexion"), estado.demo ? t.demo : t.con[estado.conexion]);
  $("conexion").classList.toggle("si", ["normal", "descarga"].includes(estado.conexion));

  zona.inert = corriendo;
  poner($("t-archivo"), foto ? t.cambiar : t.elegir);
  $("caja-zoom").hidden = $("quitar").hidden = !foto;
  escena?.acomodar(!!foto && !corriendo);
  escena?.estado(corriendo ? "trabajando" : ["normal", "descarga"].includes(estado.conexion) ? "listo" : "nada");
  vistaPrevia.setAttribute("aria-label", t.lienzo(hueco + 1));
  $("colores").querySelectorAll("input").forEach((i) => i.setAttribute("aria-label", t.colores[i.value]));
  poner($("ayuda"), foto ? t.mover : t.soltar);

  [...$("fila").children].forEach((b, n) => {
    b.setAttribute("aria-checked", n === hueco);
    b.tabIndex = n === hueco ? 0 : -1;
    const url = estado.compatible ? `url("/api/fondo/${n}?${estado.marca}")` : "";
    if (b.dataset.url !== url) { b.dataset.url = url; b.querySelector("i").style.backgroundImage = url; }
    poner(b.lastChild, t.fondo(n + 1));
  });

  // Un trabajo terminado deja su resultado arriba hasta que se prepare otra foto.
  let [titulo, mensaje, boton] = s.txt, mal = false;
  const fin = tr && !corriendo && !estado.reparacion && !(foto && foto !== enviada) && (s.acepto || tr.aviso || tr.error);
  if (caido) { mensaje = t.caida; mal = true; }
  else if (fin && tr.error && tr.error !== "modelo_desconocido") { mensaje = t.e[tr.error] || `${t.e.otro} ${tr.detalle}`; mal = true; }
  else if (fin && !tr.error && estado.compatible) [titulo, mensaje] = [t.hechoT[tr.tipo], t.hecho[tr.tipo] + (tr.tipo === "instalar" ? ` ${t.luego}` : "")];
  poner($("t-accion"), titulo);
  poner($("mensaje"), mensaje);
  $("mensaje").classList.toggle("mal", mal);
  $("orden").hidden = !s.orden;
  poner($("orden"), s.orden || "");
  const c = estado.consentimiento;
  $("caja-acepto").hidden = corriendo;
  $("caja-acepto").classList.toggle("si", !!c);
  poner($("t-acepto"), c ? t.acepto(new Date(c.fecha).toLocaleDateString(idioma, { day: "numeric", month: "long", year: "numeric" })) : t.noAcepto);
  poner($("t-ver-aviso"), c ? t.volverAviso : t.verAviso);
  $("accion").hidden = !boton;
  poner($("accion"), boton || "");
  $("accion").disabled = !s.hacer || caido;
  $("accion").onclick = s.hacer || null;
  poner($("nota"), aviso || (!corriendo && tr?.aviso ? t.no_volvio : ""));

  $("pasos").hidden = !s.pasos;
  if (s.pasos) {
    const orden = tr.tipo === "leer" ? ["conectar", "copiar", "reiniciar"] : Object.keys(t.pasos);
    const i = orden.indexOf(tr.paso);
    $("pasos").replaceChildren(...orden.map((p, n) => {
      const li = Object.assign(document.createElement("li"), { textContent: t.pasos[p], className: n < i ? "hecho" : n === i ? "ahora" : "" });
      if (n === i) li.setAttribute("aria-current", "step");
      return li;
    }));
  }

  $("caja-copias").hidden = !estado.copias.length || !estado.compatible;
  poner($("t-copias"), t.copiasT(estado.copias.length));
  const firma = [idioma, hueco, corriendo, estado.conexion, estado.compatible, ...estado.copias].join();
  if ($("copias").dataset.firma !== firma) {
    $("copias").dataset.firma = firma;
    $("copias").replaceChildren(...estado.copias.map((c) => {
      const [, a, m, d, h, min] = c.match(/(\d+)-(\d+)-(\d+)_(\d\d)(\d\d)/);
      const cuando = new Date(a, m - 1, d, h, min).toLocaleString(idioma, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      const li = document.createElement("li");
      const img = Object.assign(new Image(), { src: `/api/copia/${c}/${hueco}`, alt: t.fondo(hueco + 1), loading: "lazy" });
      const b = Object.assign(document.createElement("button"), { type: "button", className: "pastilla", textContent: t.devolver });
      b.setAttribute("aria-label", `${t.devolver}: ${t.fondo(hueco + 1)}, ${cuando}`);
      b.disabled = corriendo || !["normal", "descarga"].includes(estado.conexion);
      b.onclick = () => {
        restaurar(hueco, c);
      };
      li.append(img, Object.assign(document.createElement("span"), { textContent: cuando }), b);
      return li;
    }));
  }
}
$("idioma").onclick = () => { idioma = localStorage.idioma = idioma === "es" ? "en" : "es"; t = textos[idioma]; pintar(); dibujar(); };
addEventListener("beforeunload", (e) => estado?.trabajo?.estado === "corriendo" && e.preventDefault());

(async function ciclo() {
  await consultar();
  setTimeout(ciclo, estado?.trabajo?.estado === "corriendo" ? 500 : 1500);
})();
