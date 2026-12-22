const PAUSA = 'M3 2H6.5V14H3Z M9.5 2H13V14H9.5Z', SEGUIR = 'M4 2L14 8L4 14Z', APAGADA = '#5E6886';
const limpio = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const pct = (v) => { const t = Math.abs(v * 100).toFixed(1); return (t === '0.0' ? '' : v < 0 ? '−' : '+') + t + '%'; };
const lienzo = (contenido) => `<svg class="lienzo" viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">${contenido}</svg>`;
const neon = (d, color, claro = color) => lienzo(`<path d="${d}" stroke="${color}" stroke-width="14" stroke-opacity=".18"/><path d="${d}" stroke="${claro}" stroke-width="4" style="filter: drop-shadow(0 0 8px ${color})"/>`);

function dibujar(raiz, { acciones, mezcla, cero, dias }) {
  const paso = 182 / acciones.length;
  const columnas = acciones.map((a, i) => {
    const x = 19 + paso * (i + .5);
    return `<path class="col" data-i="${i}" d="M${x} 92V214"/><rect class="col" data-i="${i}" x="${x - 9}" y="102" width="18" height="102" rx="3"/><rect class="llena" x="${x - 9}" y="102" width="18" height="102" rx="3" fill="${a.color}"/>`;
  }).join('');
  raiz.innerHTML = `
    <div class="cabeza"><div><div class="nombre"></div><div class="numero"></div></div><p class="que"></p></div>
    <div class="escena"><div class="halo"></div>
      ${lienzo(`<path d="M0 ${cero}H400 M600 600H1000" stroke="#FF5C6E" stroke-opacity=".6" stroke-width="1.2" stroke-dasharray="6 5"/>${acciones.map((a) => `<path d="${a.trazo}" stroke="${a.color}" stroke-width="1.8" stroke-opacity=".5"/>`).join('')}<path d="${mezcla}" stroke="#3FB4FF" stroke-width="2" stroke-opacity=".45"/>`)}
      ${acciones.map((a) => `<div class="capa accion"><div>${neon(a.trazo, a.color)}</div></div>`).join('')}
      <div class="capa mezcla"><div>${neon(mezcla, '#3FB4FF', '#9AD8FF')}</div></div>
      <div class="templo"><svg viewBox="0 0 220 250" role="img" aria-label="Templo de Delfos: cada columna es una acción y se llena según su peso">
        <path class="techo" d="M4 78L110 8L216 78Z"/><path class="techo" d="M57 55H163"/><path class="piedra" d="M14 78V91H206V78"/>
        <rect x="16" y="92" width="188" height="122" fill="#10131C"/>${columnas}<path class="piedra" d="M14 215H206V226H14Z M4 226H216V238H4Z"/></svg></div></div>
    <div class="lados"><div><b>El pasado</b><p>Un año de precios de ${acciones.length} acciones</p></div><div><b>La prueba</b><p>La mezcla en los ${dias} días siguientes</p></div></div>
    <div class="botones" role="group" aria-label="Elige qué ver"><button type="button" class="pausa"><svg width="16" height="16" viewBox="0 0 16 16" fill="#9AD8FF" aria-hidden="true"><path/></svg></button>${[...acciones, { nombre: 'La mezcla', color: '#3FB4FF' }].map((a) => `<button type="button" class="ficha" style="--c: ${a.color}">${limpio(a.nombre)}</button>`).join('')}</div>`;
}

export default function ({ data, parentElement }) {
  const raiz = parentElement.querySelector('.portada'), firma = JSON.stringify(data);
  // Streamlit vuelve a llamar en cada recarga: con los mismos datos, la animación sigue.
  if (raiz.firma === firma) return raiz.detener;
  raiz.detener?.();
  raiz.firma = firma;
  dibujar(raiz, data);

  const { acciones, total, dias, estrategia } = data, ultima = acciones.length;
  const uno = (s) => raiz.querySelector(s), todos = (s) => [...raiz.querySelectorAll(s)];
  const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let k = quieto ? ultima : 0, anda = !quieto, segundos = 0;

  const pintar = () => {
    const mezcla = k === ultima, a = acciones[k];
    raiz.style.setProperty('--tono', mezcla ? '#9AD8FF' : a.color);
    uno('.nombre').textContent = mezcla ? `La mezcla, en ${dias} días de prueba` : `${a.nombre}, en un año`;
    uno('.numero').textContent = pct(mezcla ? total : a.cambio);
    uno('.que').textContent = mezcla
      ? `Cada columna se llena según cuánto pesa esa acción en la estrategia «${estrategia}».`
      : `Delfos revisa su historia y decide cuánto debe pesar: ${(a.peso * 100).toFixed(0)}% de la mezcla.`;
    todos('.accion').forEach((e, i) => { e.classList.toggle('ver', i === k); e.classList.toggle('todas', mezcla); });
    uno('.capa.mezcla').classList.toggle('ver', mezcla);
    todos('.col').forEach((e) => { const i = +e.dataset.i; e.style.stroke = mezcla || i === k ? acciones[i].color : APAGADA; });
    todos('.llena').forEach((e, i) => { const v = mezcla ? acciones[i].lleno : +(i === k); e.style.transform = `scaleY(${v})`; e.style.opacity = +(v > 0); });
    todos('.ficha').forEach((e, i) => e.setAttribute('aria-pressed', i === k));
    uno('.pausa path').setAttribute('d', anda ? PAUSA : SEGUIR);
    uno('.pausa').setAttribute('aria-label', anda ? 'Pausar la animación' : 'Reanudar la animación');
  };
  todos('.ficha').forEach((e, i) => { e.onclick = () => { k = i; anda = false; pintar(); }; });
  uno('.pausa').onclick = () => { anda = !anda; segundos = 0; pintar(); };
  const reloj = setInterval(() => {
    if (!anda || document.hidden) return;
    if (++segundos >= (k === ultima ? 6 : 3)) { segundos = 0; k = (k + 1) % (ultima + 1); pintar(); }
  }, 1000);
  raiz.detener = () => { clearInterval(reloj); raiz.firma = null; };
  pintar();
  return raiz.detener;
}
