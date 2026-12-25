/* Lo que se le hace a la foto. Todo se dibuja en medidas de la pantalla real, 320x172, y se escala al lienzo pedido:
   así la vista previa y lo que se instala salen de las mismas órdenes. */
export const ANCHO = 320, ALTO = 172;
export const NUEVO = { filtro: "original", marco: "ninguno", texto: "", color: "blanco", tam: 30, x: .5, y: .82 };

/** css: ajuste del navegador. velo: [color, mezcla] encima de la foto. */
export const FILTROS = {
  original: {},
  vivo: { css: "saturate(1.45) contrast(1.1)" },
  calido: { css: "saturate(1.1) contrast(1.04)", velo: ["rgb(255 150 60 / .34)", "soft-light"] },
  frio: { css: "saturate(.95) contrast(1.05)", velo: ["rgb(40 120 255 / .42)", "soft-light"] },
  noche: { css: "brightness(.8) contrast(1.12)", velo: ["rgb(70 40 190 / .5)", "overlay"] },
  retro: { css: "sepia(.45) contrast(.92) brightness(1.06)", velo: ["rgb(255 90 120 / .2)", "soft-light"] },
  gris: { css: "grayscale(1) contrast(1.12)" },
};

const TINTAS = { blanco: "#ffffff", noche: "#0b1033", neon: (tono) => `oklch(.84 .16 ${tono})`, sol: "#ffd84d", rosa: "#ff8ac4", rojo: "#ff4d57" };
export const COLORES = Object.keys(TINTAS);
export const tinta = (color, tono) => (typeof TINTAS[color] === "string" ? TINTAS[color] : TINTAS[color](tono));

const borde = (c, i, r) => { c.beginPath(); c.roundRect(i, i, ANCHO - i * 2, ALTO - i * 2, r); };
export const MARCOS = {
  ninguno() {},
  linea(c) { c.strokeStyle = "#fff"; c.lineWidth = 2; borde(c, 9, 15); c.stroke(); },
  neon(c, k, tono) {
    const color = tinta("neon", tono);
    c.strokeStyle = color; c.shadowColor = color;
    for (const [grueso, brillo] of [[4, 16], [3, 7]]) { c.lineWidth = grueso; c.shadowBlur = brillo * k; borde(c, 10, 16); c.stroke(); }
    c.shadowBlur = 0; c.strokeStyle = "#fff"; c.lineWidth = 1; c.stroke();
  },
  instantanea(c) {
    c.fillStyle = "#f7f4ec";
    c.beginPath(); c.rect(0, 0, ANCHO, ALTO); c.roundRect(11, 11, ANCHO - 22, ALTO - 46, 3); c.fill("evenodd");
  },
  cine(c) {
    c.fillStyle = "#08090c"; c.fillRect(0, 0, ANCHO, 20); c.fillRect(0, ALTO - 20, ANCHO, 20);
    c.fillStyle = "#e9e6dc"; c.beginPath();
    for (let x = 7; x < ANCHO; x += 22) for (const y of [6, ALTO - 14]) c.roundRect(x, y, 13, 8, 2);
    c.fill();
  },
  petalos(c) {
    // [x, y, tamaño, giro]: dos esquinas opuestas, para dejar libre el centro.
    for (const [x, y, t, g] of [[14, 14, 17, .4], [42, 9, 12, 1.9], [11, 43, 11, 5], [70, 15, 8, .9], [31, 34, 7, 3.6],
      [306, 158, 17, 3.5], [277, 163, 12, 5.2], [309, 128, 11, 2.2], [249, 157, 8, 4.1], [289, 138, 7, .6]]) flor(c, x, y, t, g);
  },
};
function flor(c, x, y, t, giro) {
  c.save(); c.translate(x, y); c.rotate(giro);
  for (let n = 0; n < 5; n++) {
    c.rotate(Math.PI * 2 / 5);
    c.fillStyle = n % 2 ? "#ffb3d9" : "#ffc9e5";
    c.beginPath(); c.moveTo(0, 0); c.bezierCurveTo(-t * .62, -t * .35, -t * .45, -t, -t * .1, -t * .97);
    c.lineTo(0, -t * .82); c.lineTo(t * .1, -t * .97); c.bezierCurveTo(t * .45, -t, t * .62, -t * .35, 0, 0); c.fill();
  }
  c.fillStyle = "#e0508f"; c.beginPath(); c.arc(0, 0, t * .17, 0, 7); c.fill();
  c.restore();
}

function escribir(c, ed, tono) {
  let tam = ed.tam;
  const fuente = () => { c.font = `700 ${tam}px Rubik, sans-serif`; };
  fuente();
  const largo = c.measureText(ed.texto).width;
  if (largo > ANCHO - 24) { tam *= (ANCHO - 24) / largo; fuente(); }     // siempre cabe en una línea
  c.textAlign = "center"; c.textBaseline = "middle"; c.lineJoin = "round";
  c.lineWidth = Math.max(2.5, tam * .16);
  c.strokeStyle = ed.color === "noche" ? "rgb(255 255 255 / .85)" : "rgb(6 9 34 / .72)";
  c.fillStyle = tinta(ed.color, tono);
  c.strokeText(ed.texto, ed.x * ANCHO, ed.y * ALTO);
  c.fillText(ed.texto, ed.x * ANCHO, ed.y * ALTO);
}

export function componer(c, w, h, img, vista, ed, tono) {
  const e = Math.max(w / img.width, h / img.height) * vista.zoom, iw = img.width * e, ih = img.height * e, k = w / ANCHO;
  const { css, velo } = FILTROS[ed.filtro];
  c.save();
  c.imageSmoothingQuality = "high";
  c.filter = css || "none";
  c.drawImage(img, -(iw - w) * vista.x, -(ih - h) * vista.y, iw, ih);
  c.filter = "none";
  if (velo) {
    [c.fillStyle, c.globalCompositeOperation] = velo;
    c.fillRect(0, 0, w, h);
    c.globalCompositeOperation = "source-over";
  }
  c.scale(k, k);
  MARCOS[ed.marco](c, k, tono);
  if (ed.texto.trim()) escribir(c, ed, tono);
  c.restore();
}

/** La hora y los iconos que el estuche pone encima al bloquearse. Solo se dibuja en la vista previa. */
export function dibujarBloqueo(c, w, [x, y]) {
  c.save();
  c.scale(w / ANCHO, w / ANCHO);
  c.shadowColor = "rgb(0 0 0 / .55)"; c.shadowBlur = 8;
  c.fillStyle = c.strokeStyle = "#fff";
  c.textAlign = "center"; c.textBaseline = "middle";
  c.font = "600 50px Rubik, sans-serif"; c.fillText("12:30", x + 86, y + 26);
  c.lineWidth = 2;
  for (const [letra, cx] of [["L", 52], ["R", 192]]) {
    c.beginPath(); c.arc(cx, 22, 13, 0, 7); c.stroke();
    c.font = "600 15px Rubik, sans-serif"; c.fillText(letra, cx, 23);
    c.font = "500 14px Rubik, sans-serif"; c.fillText("100%", cx + 40, 23);
  }
  c.lineWidth = 4; c.lineCap = c.lineJoin = "round";
  for (const d of [32, 44]) { c.beginPath(); c.moveTo(d, 89); c.lineTo(d + 10, 99); c.lineTo(d, 109); c.stroke(); }
  c.lineWidth = 3; c.beginPath(); c.arc(274, 93, 6.5, Math.PI, 0); c.lineTo(280.500, 98); c.moveTo(267.500, 93); c.lineTo(267.500, 98); c.stroke();
  c.beginPath(); c.roundRect(263, 98, 22, 16, 3); c.fill();
  c.restore();
}
