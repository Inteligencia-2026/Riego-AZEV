"""Dashboard de seguimiento de las reparaciones de riego.

Lee los registros que envía la app (registros/**/*.json) y genera un archivo
HTML independiente con indicadores, gráficos, mapa y tablas de seguimiento.

Uso:
    python scripts/dashboard.py
    python scripts/dashboard.py --registros registros --salida datos/dashboard.html --repo usuario/repositorio

--repo (opcional) agrega enlaces a las fotos en GitHub.
En el repositorio de datos se ejecuta solo con GitHub Actions cada vez que llega un servicio.
"""
import argparse, base64, datetime as dt, json, pathlib, sys
from mantenimiento import leer_anulados, duplicados

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CAMPOS = ['folio', 'fecha', 'prioridad', 'tecnicos', 'cuadrilla', 'zona', 'finca', 'lote', 'motor', 'sistema', 'danos', 'causas',
          'acciones', 'materiales', 'hinicio', 'hfin', 'duracion_min', 'estado', 'descripcion', 'observaciones', 'creado']


def leer(carpeta, anulados=None):
    regs, errores = [], []
    anulados = anulados or {}
    for p in sorted(pathlib.Path(carpeta).rglob('*.json')):
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
        except Exception as e:
            errores.append(f'{p.name}: {e}')
            continue
        if str(d.get('folio', '')).upper() in anulados:
            continue
        r = {k: d.get(k) for k in CAMPOS}
        if not r['tecnicos']:
            r['tecnicos'] = [t.strip() for t in (d.get('tecnico') or '').split(',') if t.strip()]
        for k in ('danos', 'causas', 'acciones', 'materiales'):
            r[k] = r[k] or []
        g = d.get('gps') or {}
        r['lat'], r['lon'] = g.get('lat'), g.get('lon')
        fotos = d.get('fotos') or []
        r['nfotos'] = len(fotos)
        r['carpeta'] = str(pathlib.PurePosixPath(fotos[0]['ruta']).parent) if fotos else ''
        regs.append(r)
    return regs, errores


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--registros', default=str(RAIZ / 'registros'))
    ap.add_argument('--salida', default=str(RAIZ / 'datos' / 'dashboard.html'))
    ap.add_argument('--repo', default='', help='usuario/repositorio de GitHub, para enlazar las fotos')
    ap.add_argument('--rama', default='main')
    ap.add_argument('--logo', default=str(pathlib.Path(__file__).resolve().parent / 'logo_el_viejo.png'))
    a, _ = ap.parse_known_args()  # tolera argumentos extra (por ejemplo, al correrlo desde Jupyter)

    anulados = leer_anulados(pathlib.Path(a.registros).resolve().parent)
    regs, errores = leer(a.registros, anulados)
    dups = [[{k: r.get(k) for k in ('folio', 'fecha', 'finca', 'lote', 'danos', 'tecnicos', 'estado', 'creado')} for r in g] for g in duplicados(regs)]
    logo = pathlib.Path(a.logo)
    logo_tag = (f'<img class="logo" alt="El Viejo" src="data:image/png;base64,{base64.b64encode(logo.read_bytes()).decode()}">'
                if logo.exists() else '')
    datos = {'r': regs, 'dups': dups, 'nanul': len(anulados), 'repo': a.repo, 'rama': a.rama, 'generado': dt.datetime.now().strftime('%Y-%m-%d %H:%M')}
    html = PLANTILLA.replace('__LOGO__', logo_tag).replace('__DATOS__', json.dumps(datos, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))
    salida = pathlib.Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding='utf-8')
    print(f'Dashboard: {salida} ({len(regs)} servicios)')
    for e in errores:
        print('ERROR', e, file=sys.stderr)


PLANTILLA = r'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Seguimiento de reparaciones de riego</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
:root{--navy:#002856;--menta:#83BDC0;--fg:#14213D;--muted:#5d6b7a;--line:#E3E8EE;--panel:#F4F7FA;--ok:#2E7D32;--pend:#C77700;--seg:#B3261E}
*{box-sizing:border-box;min-width:0}body{margin:0;background:#fff;color:var(--fg);font:14px/1.45 Calibri,"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif}
header{background:#fff;border-top:6px solid var(--navy);border-bottom:1px solid var(--line);padding:16px 28px;display:flex;align-items:center;gap:22px}
header h1{margin:0;font-size:24px;font-weight:700;color:var(--navy)}header p{margin:3px 0 0;color:var(--muted);font-size:13px}
header .corte{margin-left:auto;text-align:right;font-size:12px;color:var(--muted);padding-right:18px;border-right:1px solid var(--line);white-space:nowrap}header .corte b{display:block;color:var(--navy);font-size:15px}
.logo{height:56px}
@media(max-width:760px){header{flex-wrap:wrap;padding:12px 16px}.logo{height:40px}.fbar{position:static}}
.fbar{position:sticky;top:0;z-index:1000;background:#fff;padding:12px 0 6px}
.fbar div{max-width:1320px;margin:0 auto;padding:12px 14px;background:var(--panel);border-radius:8px;display:flex;gap:10px 14px;align-items:end;flex-wrap:wrap}
.fbar label{font-size:11px;color:var(--muted);display:flex;flex-direction:column;gap:4px;text-transform:uppercase;letter-spacing:.04em}
select,button,input{font:inherit;text-transform:none;letter-spacing:0;padding:6px 8px;border:1px solid #C9D2DB;border-radius:6px;background:#fff;color:var(--fg);max-width:100%}
button{cursor:pointer;color:var(--navy);font-weight:700}
#nSel{font-size:12px;color:var(--muted);align-self:center}
main{max-width:1320px;margin:0 auto;padding:12px 16px 40px;display:grid;gap:16px}
.lead{margin:0;font-size:15px;background:var(--panel);border-left:5px solid var(--navy);border-radius:8px;padding:14px 18px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card{background:#fff;border-top:1px solid var(--line);padding:16px 4px}
.kpi{background:var(--panel);border:0;border-left:5px solid var(--navy);border-radius:8px;padding:14px 16px}.kl{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.kv{font-size:30px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums;color:var(--navy)}.kv small{font-size:13px;color:var(--muted);font-weight:400;margin-left:3px}
.kn{font-size:12px;color:var(--muted)}
h2{margin:0 0 2px;font-size:17px;font-weight:700;color:var(--navy)}.sub{margin:0 0 10px;color:var(--muted);font-size:12.5px}
.row2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));gap:16px}
.row3{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:16px}
.split{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.35fr);gap:24px;align-items:start}@media(max-width:1000px){.split{grid-template-columns:1fr}}
.chart{position:relative;min-height:60px}.chart svg{display:block}
.leg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--muted);margin:0 0 6px;padding:0;list-style:none}.leg i{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.tip{position:absolute;pointer-events:none;background:#fff;border:1px solid var(--line);box-shadow:0 4px 14px rgba(0,0,0,.12);border-radius:8px;padding:6px 9px;font-size:12px;white-space:nowrap;z-index:5;display:none}
#mapa{height:420px;border-radius:8px;border:1px solid var(--line)}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{font-size:11.5px;color:var(--navy);background:var(--panel);border-bottom:2px solid #C9D2DB;font-weight:700;cursor:pointer;position:sticky;top:0;z-index:1}
td.n,th.n{text-align:right}td.w{white-space:normal;min-width:200px}tr.tot td{font-weight:700;background:var(--panel);border-top:2px solid var(--navy)}
.st{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.st.Terminado{background:#EAF5EB;color:#1F6B42}.st.Pendiente{background:#FDF3E4;color:#8A5A00}.st.Seg{background:#FBEAE8;color:#9b1c1c}
.pr{font-weight:700}.pr.Alta{color:#B3261E}.pr.Media{color:#8A5A00}.pr.Baja{color:#5d6b7a}
.vieja{color:#B3261E;font-weight:700}
.mini{display:inline-block;width:64px;height:7px;background:var(--line);border-radius:4px;vertical-align:middle;margin-right:6px;overflow:hidden}.mini i{display:block;height:100%;background:var(--ok)}
.com{margin:12px 0 0;background:var(--panel);border-left:4px solid var(--navy);border-radius:0 6px 6px 0;padding:9px 12px;font-size:13px;line-height:1.5}.com b:first-child{color:var(--navy)}
.aviso{background:#FDF3E4;border-left:4px solid var(--pend);border-radius:0 6px 6px 0;padding:10px 12px;font-size:13px;margin:0 0 10px}
.vacio{padding:40px;text-align:center;color:var(--muted)}
footer{max-width:1320px;margin:0 auto;padding:0 16px 30px;color:var(--muted);font-size:12px}
a{color:#1f6fb2}
@media print{.fbar{position:static}.card{break-inside:avoid}}
</style></head><body>
<header><div><h1>Seguimiento de reparaciones de riego</h1><p id="hdr"></p></div><div class="corte">Actualizado<b id="corteB"></b></div>__LOGO__</header>
<nav class="fbar"><div>
<label>Desde <input type="date" id="fDesde"></label><label>Hasta <input type="date" id="fHasta"></label>
<label>Zona <select id="fZona"></select></label><label>Finca / sector <select id="fFinca"></select></label>
<label>Motor <select id="fMot"></select></label><label>Cuadrilla <select id="fCuad"></select></label><label>Técnico <select id="fTec"></select></label>
<label>Estado <select id="fEst"></select></label><label>Prioridad <select id="fPri"></select></label>
<button id="bR" type="button">Quitar filtros</button><span id="nSel"></span></div></nav>
<main>
<p class="lead" id="lead"></p>
<section class="kpis" id="kpis"></section>
<section class="card"><h2>Reparaciones por zona</h2><p class="sub">Servicios de cada zona según su estado, horas de reparación y lugares atendidos.</p>
 <ul class="leg" id="legZon"></ul><div class="split"><div class="chart" id="gZon"></div><div class="scroll"><table id="tbZon"><thead></thead><tbody></tbody></table></div></div><p class="com" id="cZon"></p></section>
<section class="card"><h2>Motores atendidos</h2><p class="sub">Servicios por código de motor (campo «Código motor» de Ubicación). Barra oscura = servicios abiertos.</p>
 <div id="avMot"></div><div class="split"><div class="chart" id="gMot"></div><div class="scroll" style="max-height:420px"><table id="tbMot"><thead></thead><tbody></tbody></table></div></div><p class="com" id="cMot"></p></section>
<section class="row2">
 <div class="card"><h2>Servicios por semana</h2><p class="sub">Número de servicios levantados por semana (lunes), según su estado actual.</p><ul class="leg" id="legEst"></ul><div class="chart" id="gSem"></div><p class="com" id="cSem"></p></div>
 <div class="card"><h2>Ubicación de los servicios</h2><p class="sub">Cada punto es un servicio con GPS. Color según estado; borde grueso = prioridad alta.</p><div id="mapa"></div><p class="com" id="cMap"></p></div>
</section>
<section class="card"><h2>Servicios abiertos</h2><p class="sub">Pendientes y que requieren seguimiento, del más antiguo al más reciente. En rojo, más de 7 días abiertos.</p>
 <div class="scroll" style="max-height:420px"><table id="tbAb"><thead></thead><tbody></tbody></table></div><p class="com" id="cAb"></p></section>
<section class="row3">
 <div class="card"><h2>Tipo de daño</h2><p class="sub">Veces que se reportó cada daño (un servicio puede tener varios).</p><div class="chart" id="gDan"></div><p class="com" id="cDan"></p></div>
 <div class="card"><h2>Causa probable</h2><p class="sub">Veces que se reportó cada causa.</p><div class="chart" id="gCau"></div><p class="com" id="cCau"></p></div>
 <div class="card" id="cardAcc"><h2>Acciones realizadas</h2><p class="sub">Veces que se realizó cada acción.</p><div class="chart" id="gAcc"></div></div>
</section>
<section class="row3">
 <div class="card"><h2>Fincas / sectores con más servicios</h2><p class="sub">Los 12 con más servicios; barra oscura = abiertos.</p><div class="chart" id="gFin"></div><p class="com" id="cFin"></p></div>
 <div class="card"><h2>Técnicos</h2><p class="sub">Servicios atendidos (barra) y horas de trabajo (número). Un servicio con dos técnicos cuenta para ambos.</p><div class="chart" id="gTec"></div></div>
 <div class="card"><h2>Cuadrillas y sistemas de riego</h2><p class="sub">Servicios por cuadrilla (arriba) y por sistema de riego (abajo).</p><div class="chart" id="gCua"></div><div class="chart" id="gSis" style="margin-top:12px"></div></div>
</section>
<section class="row2">
 <div class="card"><h2>Tiempo de reparación</h2><p class="sub">Duración promedio (hora fin − hora inicio) por tipo de daño, en minutos. Solo servicios con ambas horas.</p><div class="chart" id="gDur"></div><p class="com" id="cDur"></p></div>
 <div class="card"><h2>Materiales y repuestos usados</h2><p class="sub">Cantidad total por material y unidad.</p><div class="scroll" style="max-height:360px"><table id="tbMat"><thead></thead><tbody></tbody></table></div></div>
</section>
<section class="card" id="secDup"><h2>Posibles duplicados</h2><p class="sub">Servicios con la misma fecha, finca, estación y tipo de daño, guardados con menos de 3 horas de diferencia. Para quitar uno, agregue su folio al archivo <b>anulados.txt</b> del repositorio.</p>
 <div class="scroll" style="max-height:360px"><table id="tbDup"><thead></thead><tbody></tbody></table></div><p class="com" id="cDup"></p></section>
<section class="card"><h2>Detalle de servicios</h2><p class="sub">Clic en un encabezado para ordenar.</p>
 <div class="scroll" style="max-height:520px"><table id="tbD"><thead></thead><tbody></tbody></table></div></section>
</main>
<footer id="pie"></footer>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
{
const D=__DATOS__;
const $=s=>document.querySelector(s),NS='http://www.w3.org/2000/svg';
const el=(t,a={},...k)=>{const e=document.createElement(t);for(const[n,v]of Object.entries(a))e.setAttribute(n,v);k.forEach(x=>e.append(x instanceof Node?x:document.createTextNode(x??'')));return e};
const S=(t,a={},x)=>{const e=document.createElementNS(NS,t);for(const[n,v]of Object.entries(a))e.setAttribute(n,v);if(x!=null)e.textContent=x;return e};
const fm=(v,d=0)=>v==null||isNaN(v)?'—':v.toLocaleString('es-CR',{minimumFractionDigits:d,maximumFractionDigits:d});
const B=t=>el('b',{},t);function com(id,...p){$(id).replaceChildren(B('Análisis: '),...p)}
const MES=['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'],fL=s=>{if(!s)return'—';const[y,m,d]=s.split('-');return(+d)+' '+MES[+m-1]};
const HOY=new Date().toISOString().slice(0,10),dias=(a,b)=>Math.round((Date.parse(b)-Date.parse(a))/864e5);
const lunes=s=>{const d=new Date(s+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-((d.getUTCDay()+6)%7));return d.toISOString().slice(0,10)};
const COL={Terminado:'#2E7D32',Pendiente:'#C77700','Requiere seguimiento':'#B3261E'},EST=['Terminado','Pendiente','Requiere seguimiento'];
const abierto=r=>r.estado!=='Terminado';
function tip(box){const t=el('div',{class:'tip'});box.append(t);return{show(ev,rows){const r=box.getBoundingClientRect();t.replaceChildren(...rows.map((x,i)=>i?el('div',{},x):el('b',{},x)));t.style.display='block';t.style.left=Math.max(0,Math.min(box.clientWidth-t.offsetWidth,ev.clientX-r.left+12))+'px';t.style.top=Math.max(0,ev.clientY-r.top-t.offsetHeight-8)+'px'},hide(){t.style.display='none'}}}
const cuenta=(ls,f)=>{const m=new Map();ls.forEach(r=>[].concat(f(r)).filter(v=>v!=null&&v!=='').forEach(v=>m.set(v,(m.get(v)||0)+1)));return[...m].sort((a,b)=>b[1]-a[1])};
const nl=s=>String(s??'').trim();

// ---------- filtros ----------
const R=D.r.map(r=>({...r,cuadrilla:nl(r.cuadrilla)||'(sin cuadrilla)',zona:nl(r.zona)||'(sin zona)',motor:nl(r.motor)}));
const fechas=R.map(r=>r.fecha).filter(Boolean).sort();
const opts=(id,vals,t)=>$(id).replaceChildren(new Option(t,''),...vals.map(v=>new Option(v,v)));
const uni=f=>[...new Set(R.flatMap(r=>[].concat(f(r))).filter(v=>v!=null&&v!==''))].sort((a,b)=>String(a).localeCompare(String(b),'es'));
opts('#fZona',uni(r=>r.zona),'Todas');opts('#fFinca',uni(r=>r.finca),'Todas');opts('#fCuad',uni(r=>r.cuadrilla),'Todas');opts('#fMot',uni(r=>r.motor),'Todos');opts('#fTec',uni(r=>r.tecnicos),'Todos');
opts('#fEst',EST.filter(e=>R.some(r=>r.estado===e)),'Todos');opts('#fPri',['Alta','Media','Baja'].filter(e=>R.some(r=>r.prioridad===e)),'Todas');
const FI=['#fDesde','#fHasta','#fZona','#fFinca','#fMot','#fCuad','#fTec','#fEst','#fPri'];
let LS=[];
function filtrar(){const v=Object.fromEntries(FI.map(id=>[id,$(id).value]));
 LS=R.filter(r=>(!v['#fDesde']||r.fecha>=v['#fDesde'])&&(!v['#fHasta']||r.fecha<=v['#fHasta'])&&(!v['#fZona']||r.zona===v['#fZona'])&&(!v['#fFinca']||r.finca===v['#fFinca'])
  &&(!v['#fMot']||r.motor===v['#fMot'])&&(!v['#fCuad']||r.cuadrilla===v['#fCuad'])&&(!v['#fTec']||(r.tecnicos||[]).includes(v['#fTec']))&&(!v['#fEst']||r.estado===v['#fEst'])&&(!v['#fPri']||r.prioridad===v['#fPri']));
 todo()}
FI.forEach(id=>$(id).onchange=filtrar);$('#bR').onclick=()=>{FI.forEach(id=>$(id).value='');filtrar()};
$('#hdr').textContent='Área de Riego · '+R.length+' servicios registrados'+(D.nanul?' · '+D.nanul+' anulados':'')+(fechas.length?' · del '+fL(fechas[0])+' al '+fL(fechas[fechas.length-1])+' de '+fechas[fechas.length-1].slice(0,4):'');$('#corteB').textContent=fL(D.generado.slice(0,10))+' · '+D.generado.slice(11);
$('#pie').textContent='Fuente: registros enviados por la app Reparaciones de Riego'+(D.repo?' al repositorio '+D.repo:'')+'. Días abiertos = días desde la fecha del servicio hasta hoy. Generado el '+D.generado+'.';
['#legEst','#legZon'].forEach(id=>$(id).replaceChildren(...EST.map(e=>el('li',{},el('i',{style:'background:'+COL[e]}),e))));

// ---------- gráficos ----------
function hbar(id,rows,{fmt=v=>fm(v),color='#1f6fb2',extra=null,max=12,unidad='servicios'}={}){
 const box=$(id);box.replaceChildren();rows=rows.slice(0,max);if(!rows.length){box.append(el('p',{class:'sub'},'Sin datos con estos filtros.'));return}
 const W=Math.max(280,box.clientWidth),rh=26,lw=Math.min(200,W*.42),der=extra?110:44,H=rows.length*rh+6,mx=Math.max(...rows.map(r=>r[1]))||1,x=v=>(W-lw-der)*v/mx,maxc=Math.floor((lw-10)/6.6);
 const svg=S('svg',{width:'100%',viewBox:`0 0 ${W} ${H}`,role:'img'});box.append(svg);const tp=tip(box);
 rows.forEach(([k,v,v2],i)=>{const y=i*rh+3,g=S('g');const lab=String(k).length>maxc?String(k).slice(0,maxc-1)+'…':String(k);
  g.append(S('text',{x:lw-8,y:y+rh/2+1,'text-anchor':'end','dominant-baseline':'middle','font-size':12,fill:'#1d2733'},lab));
  g.append(S('rect',{x:lw,y:y+4,width:W-lw-der,height:rh-8,rx:2,fill:'#EEF1F4'}));g.append(S('rect',{x:lw,y:y+4,width:Math.max(1,x(v)),height:rh-8,rx:2,fill:color}));
  if(v2!=null&&v2>0)g.append(S('rect',{x:lw,y:y+4,width:Math.max(1,x(v2)),height:rh-8,rx:2,fill:'#002856'}));
  g.append(S('text',{x:W-der+6,y:y+rh/2+1,'dominant-baseline':'middle','font-size':12,'font-weight':600,fill:'#1d2733'},fmt(v)+(extra?extra(k,v,v2):'')));
  g.addEventListener('pointermove',ev=>tp.show(ev,[String(k),fmt(v)+' '+unidad+(v2!=null?' · '+v2+' abiertos':'')]));g.addEventListener('pointerleave',()=>tp.hide());svg.append(g)})}

function semanas(){const box=$('#gSem');box.replaceChildren();const g={};LS.forEach(r=>{if(!r.fecha)return;const s=lunes(r.fecha);(g[s]=g[s]||{Terminado:0,Pendiente:0,'Requiere seguimiento':0,n:0});g[s][r.estado]=(g[s][r.estado]||0)+1;g[s].n++});
 const ks=Object.keys(g).sort();if(!ks.length){box.append(el('p',{class:'sub'},'Sin datos.'));$('#cSem').replaceChildren();return}
 // completar semanas sin servicios
 const all=[];for(let d=new Date(ks[0]+'T00:00:00Z');d.toISOString().slice(0,10)<=ks[ks.length-1];d.setUTCDate(d.getUTCDate()+7))all.push(d.toISOString().slice(0,10));
 const W=Math.max(300,box.clientWidth),H=260,m={t:18,r:10,b:30,l:36},mx=Math.max(...all.map(k=>g[k]?.n||0),1),st=(W-m.l-m.r)/all.length,bw=Math.min(38,st*.7),y=v=>H-m.b-(H-m.t-m.b)*v/mx;
 const svg=S('svg',{width:'100%',viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':'Servicios por semana'});box.append(svg);const tp=tip(box);
 const paso=mx>40?10:mx>20?5:mx>8?2:1;for(let v=0;v<=mx;v+=paso){svg.append(S('line',{x1:m.l,x2:W-m.r,y1:y(v),y2:y(v),stroke:'#edf1f5'}));svg.append(S('text',{x:m.l-6,y:y(v)+4,'text-anchor':'end','font-size':11,fill:'#5d6b7a'},v))}
 const cada=Math.ceil(all.length/((W-m.l-m.r)/46));
 all.forEach((k,i)=>{const cx=m.l+st*i+st/2,o=g[k]||{n:0},gg=S('g');let acc=0;EST.forEach(e=>{const v=o[e]||0;if(!v)return;gg.append(S('rect',{x:cx-bw/2,y:y(acc+v),width:bw,height:y(acc)-y(acc+v),fill:COL[e]}));acc+=v});
  if(o.n)gg.append(S('text',{x:cx,y:y(o.n)-4,'text-anchor':'middle','font-size':11,'font-weight':600,fill:'#1d2733'},o.n));
  if(i%cada===0)gg.append(S('text',{x:cx,y:H-10,'text-anchor':'middle','font-size':11,fill:'#5d6b7a'},fL(k)));
  gg.append(S('rect',{x:cx-st/2,y:m.t,width:st,height:H-m.t-m.b,fill:'transparent'}));
  gg.addEventListener('pointermove',ev=>tp.show(ev,['Semana del '+fL(k),o.n+' servicios',...EST.map(e=>e+': '+(o[e]||0))]));gg.addEventListener('pointerleave',()=>tp.hide());svg.append(gg)});
 const ult=all[all.length-1],pen=all.length>1?all[all.length-2]:null,prom=LS.length/all.length;
 com('#cSem','En promedio se levantan ',B(fm(prom,1)+' servicios por semana'),'. La semana del '+fL(ult)+' lleva '+(g[ult]?.n||0)+(pen?' y la anterior tuvo '+(g[pen]?.n||0):'')+'. '+(g[ult]&&(g[ult].Pendiente||g[ult]['Requiere seguimiento'])?'De la última semana quedan '+((g[ult].Pendiente||0)+(g[ult]['Requiere seguimiento']||0))+' abiertos.':''))}

let mapa,capa;
function mapaServ(){const con=LS.filter(r=>r.lat!=null&&r.lon!=null);
 if(!window.L){$('#mapa').replaceChildren(el('div',{class:'vacio'},'El mapa necesita conexión a internet.'));com('#cMap',con.length+' de '+LS.length+' servicios tienen GPS.');return}
 if(!mapa){mapa=L.map('mapa',{scrollWheelZoom:false});L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(mapa);}
 if(capa)capa.remove();capa=L.featureGroup().addTo(mapa);
 con.forEach(r=>{const c=L.circleMarker([r.lat,r.lon],{radius:7,color:r.prioridad==='Alta'?'#1d2733':'#fff',weight:r.prioridad==='Alta'?3:1.5,fillColor:COL[r.estado]||'#888',fillOpacity:.9});
  c.bindPopup(`<b>${r.folio}</b><br>${r.finca} · estación ${r.lote||'—'}${r.motor?' · motor '+r.motor:''}<br>${fL(r.fecha)} · ${r.estado} · prioridad ${r.prioridad}<br>${(r.danos||[]).join(', ')}<br>${(r.tecnicos||[]).join(', ')}`+(r.carpeta&&D.repo?`<br><a target="_blank" rel="noopener" href="https://github.com/${D.repo}/tree/${D.rama}/${r.carpeta}">Ver fotos</a>`:''));capa.addLayer(c)});
 if(con.length)mapa.fitBounds(capa.getBounds().pad(.15),{maxZoom:15});else mapa.setView([10.45,-85.35],10);
 setTimeout(()=>mapa.invalidateSize(),50);
 com('#cMap',B(con.length+' de '+LS.length),' servicios tienen GPS'+(LS.length-con.length?'; '+(LS.length-con.length)+' se guardaron sin ubicación.':'.'))}

let ordAb=['dias',-1],ordD=['fecha',-1];
function tabla(id,cols,rows,ord,setOrd){const t=$(id);
 t.tHead.replaceChildren(el('tr',{},...cols.map(([k,tt,cl])=>{const th=el('th',{class:cl||''},tt+(ord[0]===k?(ord[1]>0?' ▲':' ▼'):''));th.onclick=()=>setOrd(k);return th})));
 const v=(r,k)=>{const x=r[k];return Array.isArray(x)?x.join(', '):x??''};
 rows.sort((a,b)=>{const A=v(a,ord[0]),Bv=v(b,ord[0]);return(typeof A==='number'&&typeof Bv==='number'?A-Bv:String(A).localeCompare(String(Bv),'es'))*ord[1]});
 t.tBodies[0].replaceChildren(...rows.map(r=>el('tr',{},...cols.map(([k,,cl,f])=>{const c=el('td',{class:cl||''});const x=f?f(r):v(r,k);if(x instanceof Node)c.append(x);else c.textContent=x;return c}))))}
const stTag=e=>el('span',{class:'st '+(e==='Requiere seguimiento'?'Seg':e)},e||'—'),prTag=p=>el('span',{class:'pr '+p},p||'—');
const foto=r=>r.carpeta&&D.repo?(()=>{const a=el('a',{href:`https://github.com/${D.repo}/tree/${D.rama}/${r.carpeta}`,target:'_blank',rel:'noopener'},r.nfotos+' fotos');return a})():(r.nfotos?r.nfotos+' fotos':'—');
function abiertos(){const ab=LS.filter(abierto).map(r=>({...r,dias:r.fecha?dias(r.fecha,HOY):null}));
 tabla('#tbAb',[['dias','Días abiertos','n',r=>{const s=el('span',{class:r.dias>7?'vieja':''},fm(r.dias));return s}],['prioridad','Prioridad','',r=>prTag(r.prioridad)],['estado','Estado','',r=>stTag(r.estado)],['folio','Folio'],['fecha','Fecha','',r=>fL(r.fecha)],
  ['finca','Finca / sector'],['lote','Estación'],['danos','Daño','w'],['tecnicos','Técnicos','w'],['observaciones','Observaciones','w'],['nfotos','Fotos','',foto]],ab,ordAb,k=>{ordAb=[k,ordAb[0]===k?-ordAb[1]:-1];abiertos()});
 if(!ab.length){com('#cAb','No hay servicios abiertos con estos filtros.');return}
 const viejos=ab.filter(r=>r.dias>7),alta=ab.filter(r=>r.prioridad==='Alta');
 com('#cAb',B(ab.length+' servicios abiertos'),' ('+ab.filter(r=>r.estado==='Pendiente').length+' pendientes y '+ab.filter(r=>r.estado==='Requiere seguimiento').length+' en seguimiento). ',
  viejos.length?B(viejos.length+' llevan más de 7 días'):'Ninguno lleva más de 7 días',viejos.length?' (el más antiguo: '+Math.max(...viejos.map(r=>r.dias))+' días). ':'. ',alta.length?alta.length+' son de prioridad alta.':'')}

function dur(){const box=$('#gDur'),con=LS.filter(r=>r.duracion_min!=null&&r.duracion_min>0),g={};con.forEach(r=>(r.danos||[]).forEach(d=>(g[d]=g[d]||[]).push(r.duracion_min)));
 const rows=Object.entries(g).map(([k,v])=>[k,v.reduce((a,b)=>a+b,0)/v.length,v.length]).sort((a,b)=>b[1]-a[1]);
 hbar('#gDur',rows.map(r=>[r[0],r[1]]),{fmt:v=>fm(v),color:'#83BDC0',unidad:'min promedio',extra:(k)=>' min ('+(g[k]?.length||0)+')'});
 if(!con.length){com('#cDur','Ningún servicio tiene hora de inicio y fin.');return}
 const tot=con.reduce((a,r)=>a+r.duracion_min,0);
 com('#cDur','Duración promedio por servicio: ',B(fm(tot/con.length)+' min'),' ('+fm(tot/60,1)+' horas en total, '+con.length+' servicios con horas). '+(rows.length?'El daño que más tarda es '+rows[0][0]+' ('+fm(rows[0][1])+' min).':''))}

function materiales(){const g=new Map();LS.forEach(r=>(r.materiales||[]).forEach(m=>{if(!m.material)return;const k=m.material+'|'+(m.unidad||'');const o=g.get(k)||{material:m.material,unidad:m.unidad||'',cant:0,serv:0};o.cant+=+m.cantidad||0;o.serv++;g.set(k,o)}));
 const rows=[...g.values()].sort((a,b)=>b.serv-a.serv);const t=$('#tbMat');
 t.tHead.replaceChildren(el('tr',{},el('th',{},'Material'),el('th',{class:'n'},'Cantidad'),el('th',{},'Unidad'),el('th',{class:'n'},'Servicios')));
 t.tBodies[0].replaceChildren(...(rows.length?rows.map(o=>el('tr',{},el('td',{},o.material),el('td',{class:'n'},fm(o.cant,o.cant%1?1:0)),el('td',{},o.unidad),el('td',{class:'n'},fm(o.serv)))):[el('tr',{},el('td',{colspan:4},'Sin materiales registrados.'))]))}

function kpis(){const n=LS.length,t=LS.filter(r=>r.estado==='Terminado').length,ab=LS.filter(abierto),alta=ab.filter(r=>r.prioridad==='Alta').length,
  viejos=ab.filter(r=>r.fecha&&dias(r.fecha,HOY)>7).length,con=LS.filter(r=>r.duracion_min>0),hrs=con.reduce((a,r)=>a+r.duracion_min,0)/60,
  sem=LS.filter(r=>r.fecha&&dias(r.fecha,HOY)<7).length;
 $('#kpis').replaceChildren(...[['Servicios',fm(n),'',sem+' en los últimos 7 días','#002856'],['Terminados',fm(n?100*t/n:0),'%',t+' de '+n+' servicios','#2e7d32'],
  ['Abiertos',fm(ab.length),'',viejos+' con más de 7 días','#d98e04'],['Abiertos prioridad alta',fm(alta),'','pendientes o en seguimiento','#c0392b'],
  ['Horas de reparación',fm(hrs,1),'h',(con.length?fm(hrs*60/con.length)+' min por servicio':'sin horas registradas'),'#83BDC0'],
  ['Zonas atendidas',fm(new Set(LS.map(r=>r.zona)).size),'',new Set(LS.map(r=>r.finca)).size+' fincas · '+new Set(LS.map(r=>r.lote).filter(Boolean)).size+' estaciones','#1F4E79'],
  ['Motores atendidos',fm(new Set(LS.map(r=>r.motor).filter(Boolean)).size),'',LS.filter(r=>!r.motor).length+' servicios sin código de motor','#5B8FC7']]
  .map(([l,v,u,s,c])=>{const k=el('div',{class:'card kpi'},el('div',{class:'kl'},l),el('div',{class:'kv'},v,el('small',{},u)),el('div',{class:'kn'},s));k.style.borderLeftColor=c;return k}));
 const d1=cuenta(LS,r=>r.danos)[0],f1=cuenta(LS,r=>r.finca)[0];
 $('#lead').replaceChildren('Con los filtros actuales hay ',B(n+' servicios'),': '+fm(n?100*t/n:0)+' % terminados y ',B(ab.length+' abiertos'),alta?' ('+alta+' de prioridad alta)':'','. '+(d1?'El daño más frecuente es '+d1[0]+' ('+d1[1]+' veces)':'')+(f1?' y la finca con más servicios es '+f1[0]+' ('+f1[1]+').':''))}

function dupl(){const sec=$('#secDup'),G=(D.dups||[]);if(!G.length){sec.style.display='none';return}sec.style.display='';
 const t=$('#tbDup');t.tHead.replaceChildren(el('tr',{},...['Grupo','Sugerencia','Folio','Fecha','Finca / sector','Estación','Daño','Técnicos','Estado','Guardado'].map(x=>el('th',{},x))));
 t.tBodies[0].replaceChildren(...G.flatMap((g,i)=>g.map((r,j)=>el('tr',{},el('td',{class:'n'},String(i+1)),el('td',{},j?el('span',{class:'st Seg'},'Posible duplicado'):el('span',{class:'st Terminado'},'Conservar')),
  el('td',{},r.folio||''),el('td',{},fL(r.fecha)),el('td',{},r.finca||''),el('td',{},r.lote||''),el('td',{class:'w'},(r.danos||[]).join(', ')),el('td',{class:'w'},(r.tecnicos||[]).join(', ')),el('td',{},r.estado||''),el('td',{},(r.creado||'').replace('T',' ').slice(0,16))))));
 const n=G.reduce((a,g)=>a+g.length-1,0);com('#cDup',B(G.length+(G.length===1?' grupo':' grupos')),' con '+n+(n===1?' posible duplicado.':' posibles duplicados.')+' Revise cada grupo y, si es repetido, copie el folio marcado como «Posible duplicado» en anulados.txt. El dashboard se actualiza solo al guardar el archivo.')}
const grupoDe=(ls,f)=>{const m=new Map();ls.forEach(r=>{const k=f(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)});return m};
const horas=ls=>ls.reduce((a,r)=>a+(r.duracion_min>0?r.duracion_min:0),0)/60;
const top1=(ls,f)=>{const c=cuenta(ls,f)[0];return c?c[0]+(c[1]>1?' ('+c[1]+')':''):'—'};
function tablaSimple(id,cab,filas,tot){const t=$(id);t.tHead.replaceChildren(el('tr',{},...cab.map(([x,cl])=>el('th',{class:cl||''},x))));
 const fila=(f,cls)=>el('tr',{class:cls||''},...f.map((x,i)=>{const c=el('td',{class:cab[i][1]||''});if(x instanceof Node)c.append(x);else c.textContent=x;return c}));
 t.tBodies[0].replaceChildren(...filas.map(f=>fila(f)),...(tot?[fila(tot,'tot')]:[]))}
const pctBar=(t,n)=>{const s=el('span',{});const b=el('span',{class:'mini'});const i=el('i');i.style.width=(n?100*t/n:0)+'%';b.append(i);s.append(b,fm(n?100*t/n:0)+' %');return s};
function zonas(){const G=[...grupoDe(LS,r=>r.zona)].sort((a,b)=>b[1].length-a[1].length||a[0].localeCompare(b[0],'es'));
 const box=$('#gZon');box.replaceChildren();const W=Math.max(280,box.clientWidth),rh=34,lw=90,der=40,H=G.length*rh+4,mx=Math.max(...G.map(g=>g[1].length),1),x=v=>(W-lw-der)*v/mx;
 const svg=S('svg',{width:'100%',viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':'Servicios por zona'});box.append(svg);const tp=tip(box);
 G.forEach(([z,ls],i)=>{const y=i*rh+2,g=S('g');g.append(S('text',{x:0,y:y+rh/2+1,'dominant-baseline':'middle','font-size':13,'font-weight':700,fill:'#14213D'},z));
  g.append(S('rect',{x:lw,y:y+7,width:W-lw-der,height:rh-14,fill:'#EEF1F4',rx:2}));let a=0;
  EST.forEach(e=>{const v=ls.filter(r=>r.estado===e).length;if(!v)return;g.append(S('rect',{x:lw+x(a),y:y+7,width:x(v),height:rh-14,fill:COL[e],stroke:'#fff','stroke-width':1}));a+=v});
  g.append(S('text',{x:W-der+6,y:y+rh/2+1,'dominant-baseline':'middle','font-size':13,'font-weight':700,fill:'#14213D'},ls.length));
  g.addEventListener('pointermove',ev=>tp.show(ev,[z,ls.length+' servicios',...EST.map(e=>e+': '+ls.filter(r=>r.estado===e).length),fm(horas(ls),1)+' h de reparación']));g.addEventListener('pointerleave',()=>tp.hide());svg.append(g)});
 const cab=[['Zona'],['Servicios','n'],['Terminados'],['Abiertos','n'],['Alta abiertos','n'],['Horas','n'],['Fincas','n'],['Estaciones','n'],['Motores','n'],['Daño principal','w']];
 const fz=ls=>[String(ls.length),pctBar(ls.filter(r=>r.estado==='Terminado').length,ls.length),String(ls.filter(abierto).length),String(ls.filter(r=>abierto(r)&&r.prioridad==='Alta').length),fm(horas(ls),1),
   String(new Set(ls.map(r=>r.finca)).size),String(new Set(ls.map(r=>r.lote).filter(Boolean)).size),String(new Set(ls.map(r=>r.motor).filter(Boolean)).size),top1(ls,r=>r.danos)];
 tablaSimple('#tbZon',cab,G.map(([z,ls])=>[z,...fz(ls)]),G.length>1?['Total',...fz(LS)]:null);
 const z1=G[0],zAb=G.map(([z,ls])=>[z,ls.filter(abierto).length]).sort((a,b)=>b[1]-a[1])[0],zH=G.map(([z,ls])=>[z,horas(ls)]).sort((a,b)=>b[1]-a[1])[0];
 com('#cZon',B(z1[0]),' concentra '+z1[1].length+' de '+LS.length+' servicios ('+fm(100*z1[1].length/LS.length)+' %). '+(zH&&zH[1]>0?'La zona con más horas de reparación es '+zH[0]+' ('+fm(zH[1],1)+' h). ':'')+(zAb&&zAb[1]>0?'La zona con más servicios abiertos es '+zAb[0]+' ('+zAb[1]+').':'No hay servicios abiertos.'))}
function motores(){const con=LS.filter(r=>r.motor),sin=LS.length-con.length;
 $('#avMot').replaceChildren(...(sin?[el('p',{class:'aviso'},B(sin+' de '+LS.length+' servicios'),' no tienen código de motor. Ese campo se agregó en la versión 1.9 de la app: los servicios guardados antes, o donde se dejó vacío, no aparecen en esta sección.')]:[]));
 if(!con.length){$('#gMot').replaceChildren(el('p',{class:'sub'},'Todavía no hay servicios con código de motor en esta selección.'));$('#tbMot').tHead.replaceChildren();$('#tbMot').tBodies[0].replaceChildren();com('#cMot','Cuando los técnicos seleccionen el código de motor en la app, aquí aparecerá cuántas veces se atendió cada motor.');return}
 const G=[...grupoDe(con,r=>r.motor)].map(([m,ls])=>({m,ls,n:ls.length,ab:ls.filter(abierto).length,ult:ls.map(r=>r.fecha).sort().pop()})).sort((a,b)=>b.n-a.n||(b.ult||'').localeCompare(a.ult||''));
 hbar('#gMot',G.map(o=>[o.m,o.n,o.ab]),{color:'#5B8FC7',extra:(k,v,a)=>a?' ('+a+' ab.)':'',max:15});
 tablaSimple('#tbMot',[['Motor'],['Zona'],['Finca / sector'],['Estaciones'],['Servicios','n'],['Abiertos','n'],['Último servicio'],['Horas','n'],['Daño principal','w']],
  G.map(o=>[o.m,[...new Set(o.ls.map(r=>r.zona))].join(', '),[...new Set(o.ls.map(r=>r.finca))].join(', '),[...new Set(o.ls.map(r=>r.lote).filter(Boolean))].join(', '),String(o.n),String(o.ab),fL(o.ult),fm(horas(o.ls),1),top1(o.ls,r=>r.danos)]));
 const rep=G.filter(o=>o.n>1);
 com('#cMot',B(G.length+(G.length===1?' motor atendido':' motores atendidos')),' en '+con.length+' servicios. '+(rep.length?'Con más de un servicio: '+rep.slice(0,5).map(o=>o.m+' ('+o.n+')').join(', ')+'. ':'Ningún motor se ha atendido más de una vez. ')+(G.some(o=>o.ab)?'Motores con servicios abiertos: '+G.filter(o=>o.ab).map(o=>o.m).join(', ')+'.':''))}
function todo(){$('#nSel').textContent=LS.length+' servicios seleccionados';
 if(!LS.length){['#gSem','#gDan','#gCau','#gAcc','#gFin','#gTec','#gCua','#gSis','#gDur','#gZon','#gMot'].forEach(id=>$(id).replaceChildren(el('p',{class:'sub'},'Sin servicios con estos filtros.')));
  ['#cSem','#cDan','#cCau','#cFin','#cDur','#cAb','#cMap','#cZon','#cMot'].forEach(id=>$(id).replaceChildren());$('#kpis').replaceChildren();$('#lead').textContent='No hay servicios con estos filtros.';}
 else{kpis();zonas();motores();semanas();
 const dn=cuenta(LS,r=>r.danos);hbar('#gDan',dn,{color:'#1F4E79',unidad:'veces'});com('#cDan',dn.length?B(dn[0][0]):'—',dn.length?' es el daño más reportado ('+dn[0][1]+' veces, '+fm(100*dn[0][1]/LS.length)+' % de los servicios).':'');
 const ca=cuenta(LS,r=>r.causas);hbar('#gCau',ca,{color:'#5B8FC7',unidad:'veces'});const sinC=LS.filter(r=>!(r.causas||[]).length).length;com('#cCau',ca.length?B(ca[0][0]):'Sin causas',ca.length?' es la causa más frecuente ('+ca[0][1]+' veces).':'.',sinC?' '+sinC+' servicios no indican causa.':'');
 const ac=cuenta(LS,r=>r.acciones);$('#cardAcc').style.display=ac.length?'':'none';hbar('#gAcc',ac,{color:'#2E7D32',unidad:'veces'});
 const fi=cuenta(LS,r=>r.finca).map(([k,v])=>[k,v,LS.filter(r=>r.finca===k&&abierto(r)).length]);hbar('#gFin',fi,{color:'#83BDC0',extra:(k,v,a)=>a?' ('+a+(a===1?' abierto)':' abiertos)'):''});
 const top3=fi.slice(0,3).reduce((a,r)=>a+r[1],0);com('#cFin','Las 3 fincas con más servicios concentran ',B(fm(100*top3/LS.length)+' %'),' de los servicios: '+fi.slice(0,3).map(r=>r[0]).join(', ')+'.');
 const th={};LS.forEach(r=>(r.tecnicos||[]).forEach(t=>{th[t]=th[t]||[0,0];th[t][0]++;th[t][1]+=(r.duracion_min||0)/60}));
 hbar('#gTec',Object.entries(th).map(([k,v])=>[k,v[0]]).sort((a,b)=>b[1]-a[1]),{color:'#1F4E79',extra:k=>' · '+fm(th[k][1],1)+' h',max:20});
 hbar('#gCua',cuenta(LS,r=>r.cuadrilla),{color:'#002856'});hbar('#gSis',cuenta(LS,r=>r.sistema),{color:'#5b8fc7'});
 dur();}
 abiertos();materiales();mapaServ();dupl();
 detalle();
}
const colsD=()=>[['fecha','Fecha','',r=>fL(r.fecha)],['folio','Folio'],['estado','Estado','',r=>stTag(r.estado)],['prioridad','Prioridad','',r=>prTag(r.prioridad)],['zona','Zona'],['finca','Finca / sector'],['lote','Estación'],['motor','Motor'],['sistema','Sistema'],
  ['danos','Daño','w'],['causas','Causa','w'],['acciones','Acciones','w'],['tecnicos','Técnicos','w'],['cuadrilla','Cuadrilla'],['duracion_min','Min','n'],['nfotos','Fotos','',foto]];
function detalle(){tabla('#tbD',colsD(),LS.slice(),ordD,k=>{ordD=[k,ordD[0]===k?-ordD[1]:1];detalle()})}
if(!R.length){document.querySelector('main').replaceChildren(el('div',{class:'card vacio'},'Todavía no hay servicios registrados. El dashboard se llenará cuando la app envíe el primero.'))}
else filtrar();
let rt;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(()=>{if(R.length)todo()},200)});
}
</script>
</body></html>'''

if __name__ == '__main__':
    main()
