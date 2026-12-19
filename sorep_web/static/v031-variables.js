"use strict";
/* OGIAS 0.31 — Tableau de bord et table de variables unifiée.
   Les mutations passent EXCLUSIVEMENT par l'API existante et le moteur d'adressage. */
function vueDashboardV31(){
 Coque.ruban(null);   // lot 5g
 const o=E.ouvrage||{}, a=E.accueil||{}, r=E.recetteDashboard, es=E.esDashboard, vs=E.variablesDashboard;
 const equipConnus=Array.isArray(o.equipements), equip=equipConnus?o.equipements:[];
 const esConnues=Array.isArray(es?.points)||(equipConnus&&equip.length===0);
 const variablesConnues=Array.isArray(vs?.lignes);
 const recetteConnue=Number.isFinite(r?.erreurs)&&r.erreurs>=0&&Number.isFinite(r?.alertes)&&r.alertes>=0;
 const points=Array.isArray(es?.points)?es.points:[], variables=variablesConnues?vs.lignes:[];
 const valides=variables.filter(x=>x.validee).length, anomalies=recetteConnue?r.erreurs+r.alertes:null;
 const equipValides=equip.filter(x=>x.valide).length, contenusValides=points.filter(x=>x.contenu_valide).length;
 const stats=[
  ['Équipements',equipConnus?equip.length:null,!equipConnus?'Inventaire indisponible':equipValides?`${equipValides} validé(s)`:equip.length?'Paramétrage à valider':'','cpu','Aucun équipement'],
  ['E/S physiques',esConnues?points.length:null,!esConnues?'Liste des E/S indisponible':contenusValides?`${contenusValides} contenu(s) validé(s)`:points.length?'Contenu à valider':'','bolt','Aucune E/S'],
  ['Variables validées',variablesConnues?valides:null,variablesConnues?(variables.length?`sur ${variables.length}`:''):'Variables indisponibles','list',variables.length?'Aucune variable validée':'Aucune variable'],
  ['Points à traiter',anomalies,recetteConnue?[[r.erreurs,'erreur(s)'],[r.alertes,'alerte(s)']].filter(([n])=>n>0).map(([n,label])=>`${n} ${label}`).join(', '):'Recette indisponible','alert','Aucun point à traiter']
 ];
 const card=(v,i)=>`<section class="v31-kpi ${i===3?'v31-attention':''}"><div class="v31-kpi-label"><span class="v31-kpi-icon">${V31.icon(v[3])}</span><strong>${v[0]}</strong></div>
    ${v[1]===null?'<div class="v31-kpi-empty">Non disponible</div>':v[1]===0?`<div class="v31-kpi-empty">${v[4]}</div>`:`<div class="v31-kpi-value">${v[1]}</div>`}<div class="v31-muted">${v[2]}</div></section>`;
 const cats=['ET','ST','EA','SA'];const counts=cats.map(c=>[c,points.filter(p=>p.point===c).length]);const total=points.length||1;
 // Lot O11 (V1) : points à traiter GROUPÉS PAR RÈGLE (synthèse par_regle de /api/recette, celle de la Recette « Par règle »),
 // triés par gravité ; 3 groupes visibles, les autres derrière « Afficher les N autres ». Repli : regroupement local.
 const groupes=dashGroupes(r);
 // Un pourcentage de règles respectées n'est pas un avancement : on dit combien de règles sont en défaut, sur combien.
 const pct=recetteConnue&&Number.isFinite(r?.controles_total)&&r.controles_total>0&&Number.isFinite(r?.controles_conformes)&&r.controles_conformes>=0&&r.controles_conformes<=r.controles_total?Math.round(r.controles_conformes/r.controles_total*100):null;
 const enDefaut=pct===null?0:r.controles_total-r.controles_conformes;
 const route=g=>(typeof ROUTE_ETAPE!=='undefined'&&ROUTE_ETAPE[g.etape])||'#/recette';
 const libEtape=g=>({'#/inventaire':'Équipements','#/materiel':'Matériel','#/variables':'Variables','#/es':'Liste des E/S'})[route(g)]||'la recette';
 const ligneGroupe=g=>`<li class="v31-groupe" data-regle="${V31.esc(g.regle||'')}"><span class="v31-pill ${g.niveau==='Erreur'?'error':'warning'}">${V31.esc(g.niveau)}</span>
   <span class="v31-groupe-texte"><b>${V31.esc(g.detail?.titre||g.exemple||g.etape||'')} <span class="v31-groupe-n">${g.nombre} constat${g.nombre>1?'s':''}</span></b><small><span class="mono">${V31.esc(g.regle||'—')}</span> · ex. ${V31.esc(g.exemple||'')}</small></span>
   <button type="button" class="lien" data-dash-regle="${V31.esc(g.regle||'')}" title="Voir les ${g.nombre} constat(s) de cette règle dans la Recette">Détail</button>
   <button type="button" data-nav="${route(g)}">Ouvrir ${V31.esc(libEtape(g))}</button></li>`;
 const listePoints=groupes.length?`<ul class="v31-groupes">${groupes.slice(0,3).map(ligneGroupe).join('')}</ul>${groupes.length>3?`<details class="v31-groupes-plus"><summary>Afficher les ${groupes.length-3} autre(s) règle(s)</summary><ul class="v31-groupes">${groupes.slice(3).map(ligneGroupe).join('')}</ul></details>`:''}`
   :`<div class="v31-muted v31-groupes-vide">${!recetteConnue?'Bilan indisponible tant que la recette ne peut pas être consultée.':anomalies===0?'Aucune anomalie détectée par la recette actuelle.':'Des points restent à traiter : ouvrez la recette pour consulter leur détail.'}</div>`;
 const regles=pct===null?`<div class="v31-blank">${recetteConnue?'Le taux de conformité est indisponible. Consultez les points à traiter ci-dessous.':'Recette indisponible : ouvrez la recette pour consulter les contrôles.'}</div>`
   :`<div class="v31-regles ${enDefaut?'defaut':'ok'}" role="meter" aria-label="Règles de contrôle respectées" aria-valuemin="0" aria-valuemax="${r.controles_total}" aria-valuenow="${r.controles_conformes}">
     <span class="v31-regles-texte">${enDefaut?`<b>${enDefaut} règle${enDefaut>1?'s':''} en défaut</b> sur ${r.controles_total} contrôlées`:`<b>Les ${r.controles_total} règles</b> sont respectées`}<small>${anomalies?`${anomalies} constat(s) à corriger, regroupés par règle ci-dessous`:'aucun constat'}</small></span></div>`;
 const faits=E.activiteDashboard?.faits||[];
 const dateCourte=q=>{const m=/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(q||'');return m?`${m[3]}/${m[2]} ${m[4]}:${m[5]}`:(q||'');};
 document.getElementById('vue').innerHTML=`<section class="v31-dashboard" aria-label="Tableau de bord de l'ouvrage">
 ${dashBandeau(o,r,recetteConnue,groupes)}
 <div class="v31-kpi-grid">${stats.map(card).join('')}</div>
 <div class="v31-dash-grid v31-dash-o11">
 <section class="v31-card v31-dash-recette"><header><h2>Points à traiter</h2>${groupes.length?`<span class="v31-muted">${groupes.length} règle(s) · ${anomalies} constat(s)</span>`:''}</header>
 ${regles}${listePoints}</section>
 <section class="v31-card v31-dash-activity"><h2>E/S par nature</h2><p class="v31-muted">${!esConnues?'Répartition E/S indisponible':points.length?`${points.length} E/S physiques renseignées`:'Aucune E/S physique renseignée'}</p>
 ${!esConnues?'<div class="v31-blank">Ouvrez la liste des E/S pour consulter les contrôles à résoudre.</div>':points.length? `<div class="v31-stack">${counts.map(([name,n]) => n ? `<div class="v31-stack-piece v31-f-${name}" title="${name}: ${n}" style="width:${(n / total) * 100}%"></div>` : "").join("")}</div><div class="v31-stack-legend">${counts.filter(x=>x[1]).map(([name,n]) => `<span>${name} ${n}</span>`).join("")}</div>` : `<div class="v31-blank">Aucune E/S affectée à l’ouvrage.</div>`}
 ${faits.length?`<details class="v31-activite-details"><summary>Activité récente (${faits.length})</summary><ul class="v31-activite">${faits.map(x=>`<li data-nature="${V31.esc(x.nature)}"><time class="mono" title="${V31.esc(x.quand)}">${V31.esc(dateCourte(x.quand))}</time> ${V31.esc(x.texte)}</li>`).join('')}</ul></details>`:''}
 <h3>Accès rapides</h3><div class="v31-quick"><button data-nav="#/inventaire">Équipements ${V31.icon('chevron',14)}</button><button data-nav="#/es">Liste des E/S ${V31.icon('chevron',14)}</button><button data-nav="#/variables">Variables ${V31.icon('chevron',14)}</button><button data-nav="#/recette">Recette ${V31.icon('chevron',14)}</button></div></section></div></section>`;
 document.querySelectorAll('[data-dash-regle]').forEach(b=>b.onclick=()=>{E.filtreRegle=b.dataset.dashRegle;E.rcVue='detail';E.filtreRecette='';naviguer('#/recette');});
 document.querySelectorAll('[data-open]').forEach(b=>b.onclick=async()=>{try{await agir(apiOuvrir(b.dataset.open));E.ficheDraft=null;E.ficheDirty=false;naviguer('#/dashboard');}catch(e){}});
 // Lot 5g : les accès rapides deviennent le groupe « Parcours » du ruban (mêmes boutons, mêmes destinations)
 const icones={'#/inventaire':'equipement','#/es':'es','#/variables':'variable','#/recette':'recette'};
 Coque.ruban([{nom:'Parcours',commandes:[...document.querySelectorAll('#vue .v31-quick [data-nav]')].map(b=>({el:b,icone:icones[b.dataset.nav],grand:true,libelle:b.textContent.trim()}))}]);
 document.querySelectorAll('#vue .v31-quick').forEach(x=>{if(!x.querySelector('button')){x.previousElementSibling?.remove();x.remove();}});
}
/* Lot O11 (V1) : groupes « par règle » de la recette (serveur) ou, à défaut, regroupés ici depuis les constats. */
function dashGroupes(r){
 if(Array.isArray(r?.par_regle)&&r.par_regle.length)return r.par_regle.filter(g=>g.niveau==='Erreur'||g.niveau==='Alerte');
 const m=new Map();(r?.controles||[]).filter(c=>c.niveau==='Erreur'||c.niveau==='Alerte').forEach(c=>{const k=(c.regle||c.message)+'|'+c.niveau;
  const g=m.get(k)||m.set(k,{regle:c.regle||'',niveau:c.niveau,etape:c.etape,nombre:0,exemple:c.message,detail:c.regle_detail}).get(k);g.nombre++;});
 return [...m.values()].sort((a,b)=>(a.niveau!=='Erreur')-(b.niveau!=='Erreur')||b.nombre-a.nombre);
}
/* Lot O11 (V7) : bandeau de synthèse du tableau de bord — première étape non terminée du parcours, une action. */
function dashBandeau(o,r,recetteConnue,groupes){
 if(typeof bandeauSynthese!=='function')return '';
 const etapes=E.parcoursDashboard||[], route={ouvrage:'#/inventaire',es:'#/es',materiel:'#/materiel',variables:'#/variables',recette:'#/recette'};
 const et=etapes.find(x=>(x.bloquants||[]).length);
 if(et){const b=et.bloquants, autres=b.length-1;
  return bandeauSynthese({cls:'al',etiquette:`Étape ${et.etape} · ${et.libelle}`,texte:`${V31.esc(b[0].message)}${autres?` <span class="v31-muted">(+ ${autres} autre${autres>1?'s':''} point${autres>1?'s':''})</span>`:''}`,
   action:{libelle:`Ouvrir ${et.libelle}`,nav:route[et.vue]||'#/inventaire',id:'dash-action'},
   details:`<ul class="bs-liste">${b.map(p=>`<li>${V31.esc(p.message)}</li>`).join('')}</ul>`});}
 if(recetteConnue&&r.erreurs)return bandeauSynthese({cls:'err',etiquette:'Recette',texte:`${r.erreurs} erreur(s) à corriger avant la livraison (${groupes.length} règle(s)).`,action:{libelle:'Ouvrir la recette',nav:'#/recette',id:'dash-action'}});
 if(etapes.length)return bandeauSynthese({cls:'ok',etiquette:'Prêt',texte:'Toutes les étapes sont prêtes : la livraison peut être préparée.',action:{libelle:'Ouvrir la recette',nav:'#/recette',id:'dash-action'}});
 return '';
}
function v31Status(t){const kind=t==='validée'?'success':t==='en conflit'||t==='non résolue'?'error':t==='à valider'?'warning':'info';return `<span class="v31-pill ${kind}">${V31.esc(t||'non résolue')}</span>`;}
function v31VarFilter(rows){const st=E.v31Status||'',sn=E.v31Sens||'',q=(E.v31Query||'').toLocaleLowerCase('fr');
 return rows.filter(v=>{if(st&&v.etat_adressage!==st)return false;if(sn&&v.sens!==sn)return false;if(q&&!`${v.nom} ${v.libelle||''} ${v.commentaire||''} ${v.source_es} ${v.famille} ${v.sens||''} ${v.regle}`.toLocaleLowerCase('fr').includes(q))return false;
  return true;});}
function v31EmptyColumns(){
 const cell=document.querySelector('.v31-table tbody td[colspan]');
 if(!cell)return;
 const headers=cell.closest('table').tHead.rows[0].cells;
 cell.colSpan=[...headers].filter(h=>getComputedStyle(h).display!=='none').length||1;
}
window.addEventListener('resize',v31EmptyColumns);
function v31CloseVariableDetail(){
 const selected=E.v31Selected;
 E.v31VarDetail=false;vueVariablesV31();
 const row=[...document.querySelectorAll('.v31-variable-row')].find(r=>r.dataset.variable===selected);
 (row||document.querySelector('#v31-var-search'))?.focus();
}
document.addEventListener('keydown',ev=>{
 if(ev.key!=='Escape'||document.querySelector('#modale:not([hidden])')||document.querySelector('#v31-search-dialog'))return;
 const close=document.querySelector('#v31-close-detail');
 if(close){ev.preventDefault();close.click();}
},true); // Lire l'état des fenêtres avant leur fermeture par les gestionnaires en phase de bulle.
/* Lot 5d : pages de 150 lignes (budget du banc : 5000 variables affichées en moins de 0,2 s). Le tri du tableau dense
   porte sur toute la liste filtrée : la colonne triée est appliquée aux données avant le découpage en pages. */
const V31_PAGE=150;
// Même texte que les cellules affichées (« — » compris), pour que le tri de la page par le tableau dense suive cet ordre.
const V31_COLONNES={1:v=>v.nom,2:v=>v.famille,3:v=>v.type||'—',4:v=>v.libelle||v.commentaire||'—',5:(v,t)=>v31AdresseTele(v,t),
 6:v=>v.etat_adressage||'non résolue',7:v=>v.motif||v.regle||'—'};
/* Retour du 18/11 (19 h 59) : une seule colonne « Adresse télétransmission », en %MW : c'est l'adresse que lit la
   supervision. Sans décalage, c'est l'adresse automate ; avec le décalage Modbus réglé par l'utilisateur (écran
   Adressage), c'est elle qui est décalée. Projet existant (pas de plan de télétransmission) : adresse historique. */
function v31AdresseTele(v,t){
 if(!t||!t.nom)return v.adresse||v.adresse_proposee||'—';
 const reg=t.adresse_protocole_actuelle||t.adresse_protocole_proposee||'';
 return reg?'%MW'+reg:'—';
}
function v31Trier(rows,teleMap){
 const tri=Composants.triMemorise('variables');if(!tri||!V31_COLONNES[tri[0]])return rows;
 const [col,sens]=tri,val=v=>String(V31_COLONNES[col](v,teleMap.get(v.nom)||{})||'');
 return rows.map((v,k)=>[v,val(v),k]).sort((a,b)=>{if(!a[1]!==!b[1])return a[1]?-1:1;return (sens==='asc'?Composants.comparer(a[1],b[1]):Composants.comparer(b[1],a[1]))||a[2]-b[2];}).map(x=>x[0]);
}
function vueVariablesV31(){
 if(typeof Coque!=='undefined')Coque.ruban(null);   // lot 5d : boutons du rendu précédent retirés du ruban
 const d=E.detailEtape||{}, rows=d.lignes||[], neuf=d.mode==='Neuf',selected=E.v31Selected||'', opened=!!E.v31VarDetail;
 const teleMap=new Map((E.v31Tele?.lignes||[]).map(x=>[x.nom,x]));
 const shown=v31Trier(v31VarFilter(rows),teleMap);const page=Math.max(0,Math.min(E.v31Page||0,Math.floor(Math.max(shown.length-1,0)/V31_PAGE)));E.v31Page=page;const pageRows=shown.slice(page*V31_PAGE,(page+1)*V31_PAGE);const selectedVar=rows.find(x=>x.nom===selected)||null;
 const counts=['proposée','à valider','en conflit','validée','non résolue'].map(status=>[status,rows.filter(x=>x.etat_adressage===status).length]).filter(x=>x[1]);
 const withDetail=opened&&!!selectedVar;
 const body=pageRows.map(v=>{const t=teleMap.get(v.nom)||{};
   return `<tr class="v31-variable-row ${withDetail&&v.nom===selected?'selected':''}" tabindex="0" data-variable="${V31.esc(v.nom)}" title="Ouvrir le détail de ${V31.esc(v.nom)}">
     <td><input type="checkbox" class="v31-choose" data-ident="${V31.esc(v.ident_eq||'')}" data-cle="${V31.esc(v.cle||'')}" aria-label="Sélectionner ${V31.esc(v.nom)}" ${!neuf?'disabled':''}></td>
     <td class="mono" title="${V31.esc(v.nom)}">${V31.esc(v.nom)}</td><td><span class="v31-family" title="Sens : ${V31.esc(v.sens||'—')}">${V31.esc(v.famille)}</span></td><td class="mono">${V31.esc(v.type||'—')}</td>
     <td class="v31-libelle" title="${V31.esc(v.libelle||v.commentaire||'')}">${V31.esc(v.libelle||v.commentaire||'—')}</td>
     <td class="mono" title="Adresse lue par la supervision (décalage Modbus compris)">${V31.esc(v31AdresseTele(v,t))}${v.validee?` <span title="Adresse validée et protégée">${V31.icon('shield',13)}</span>`:''}</td>
     <td>${v31Status(v.etat_adressage)}</td>
     <td class="v31-rule" title="${V31.esc(v.motif||v.regle||'')}">${V31.esc(v.motif||v.regle||'—')}</td></tr>`;}).join('');
 const available=rows.filter(x=>x.etat_adressage==='proposée'&&!x.validee).length;
 const validable=rows.filter(x=>x.etat_adressage==='à valider'&&!x.validee).length;
 const blocked=!neuf||rows.some(x=>x.etat_adressage==='en conflit')||(!available&&!validable);
 const sensCompte=['lecture','commande','consigne','retour'].map(s=>[s,rows.filter(x=>x.sens===s).length]).filter(x=>x[1]);
 const sens=sensCompte.length?`<span class="v31-sens-groupe" role="group" aria-label="Sens de la variable">${sensCompte.map(([s,n])=>`<button type="button" class="v31-filter ${E.v31Sens===s?'active':''}" data-var-sens="${s}" aria-pressed="${E.v31Sens===s}">${s} ${n}</button>`).join('')}</span>`:'';
 const statuses=counts.map(([name,n])=>`<button type="button" class="v31-filter ${E.v31Status===name?'active':''}" data-var-status="${V31.esc(name)}">${V31.esc(name)} ${n}</button>`).join('');
 const detail=withDetail?`<aside class="v31-variable-detail" aria-label="Variable sélectionnée"><div class="v31-detail-heading"><span>Variable sélectionnée</span><button type="button" id="v31-close-detail" aria-label="Fermer le détail">${V31.icon('close',18)}</button></div>
 <h2 class="mono">${V31.esc(selectedVar.nom)}</h2><p>${V31.esc(selectedVar.commentaire||selectedVar.libelle||selectedVar.repere||'')}</p><div class="v31-detail-badges">${v31Status(selectedVar.etat_adressage)} <span class="v31-pill neutral">${V31.esc(selectedVar.famille)} · ${V31.esc(selectedVar.type)}</span></div>
 ${Composants.grille([   // lot 5d : grille de propriétés commune (mêmes valeurs qu'avant)
  {titre:'Chaîne',proprietes:[{libelle:'Sens',valeur:selectedVar.sens||'—'},{libelle:'E/S source',mono:true,valeur:selectedVar.source_es||'Fonction calculée'},
   {libelle:'Voie physique',mono:true,valeur:selectedVar.source_es?(selectedVar.voie_es||'Non placée — Matériel'):'Sans objet'}]},
  {titre:'Adressage',proprietes:[{libelle:'Adresse télétransmission',mono:true,valeur:v31AdresseTele(selectedVar,teleMap.get(selectedVar.nom)||{})},
   {libelle:'Origine',valeur:selectedVar.origine_adressage||'—'},{libelle:'Règle appliquée',valeur:selectedVar.regle||selectedVar.motif||'Non définie'}]},
  {titre:'Validation',proprietes:[{libelle:'Validation',valeur:(selectedVar.validee_le||'Non validée')+(selectedVar.validee_par?' · '+selectedVar.validee_par:'')}]}])}
 <div class="v31-detail-actions"><button type="button" id="v31-validate-single" class="v31-primary" ${!neuf||!selectedVar.adresse||selectedVar.validee?'disabled':''} title="Une proposition doit d’abord être appliquée avec l’empreinte du plan">${V31.icon('check',16)} Valider l'adresse</button>
 <button type="button" id="v31-edit-single" ${!neuf?'disabled':''}>Saisir / éditer</button>
 <button type="button" id="v31-unlock-single" ${!neuf||!selectedVar.validee?'disabled':''} title="${selectedVar.validee?'Retirer la validation de cette adresse, avec un motif':'Adresse non validée : rien à déverrouiller'}">Déverrouiller…</button>
 <button type="button" id="v31-reserve-single" ${!neuf||!selectedVar.adresse?'disabled':''} title="Réserver le mot de cette variable : le moteur ne l'attribue plus à une autre">Réserver…</button></div>
 ${selectedVar.ident_eq?'<button type="button" class="v31-text-button" id="v31-source-equip">Ouvrir la fiche équipement</button>':''}</aside>`:'';
 const errCount=rows.filter(x=>['en conflit','non résolue'].includes(x.etat_adressage)).length;
 document.getElementById('vue').innerHTML=`<section class="v31-variable-screen ${withDetail?'has-detail':''}"><div class="v31-card v31-main-table">
 <div class="v31-table-toolbar"> <label class="v31-search-field">${V31.icon('search',16)}<input id="v31-var-search" value="${V31.esc(E.v31Query||'')}" aria-label="Filtrer les variables" placeholder="Filtrer"></label>
 <div class="v31-status-filters">${statuses}${sens}</div>
 <div class="v31-actions"><button type="button" class="v31-secondary" id="v31-calculate" ${!neuf?'disabled':''} title="Calculer un aperçu sans appliquer les adresses">${V31.icon('spark',15)} Calculer</button>
 <button type="button" class="v31-primary" id="v31-validate-proposed" ${blocked?'disabled':''} title="${blocked?(!neuf?'Adresses historiques conservées':errCount?'Résoudre les conflits avant validation':'Aucune proposition à valider'):'Aperçu, application contrôlée puis validation explicite'}">${V31.icon('check',16)} ${available?`Valider les propositions · ${available}`:`Valider les adresses · ${validable}`}</button>
 <button type="button" id="v31-validate-selection" ${!neuf?'disabled':''} title="Valider les adresses des variables cochées">Valider la sélection</button>
 <button type="button" id="v31-livrables" title="La table des variables se télécharge dans Recette et livrables">Livrables</button></div></div>
 ${!neuf?'<div class="v31-inform">Projet existant : les adresses historiques sont conservées, sans réaffectation automatique.</div>':''}
 ${errCount?`<div class="v31-inform warning" id="v31-blocage">${errCount} point(s) bloquant(s) ou non résolu(s). Les conflits doivent être corrigés avant la validation. <button type="button" class="v31-text-button" data-nav="#/recette">Voir dans la Recette</button></div>`:''}
 ${(()=>{if(!neuf||errCount||!blocked)return '';   // bouton principal désactivé : la raison et le lien vers la correction restent visibles
   const toutes=rows.length&&rows.every(x=>x.validee);
   return !rows.length?`<div class="v31-inform" id="v31-blocage">Aucune variable : retenez d'abord les propositions des équipements. <button type="button" class="v31-text-button" data-nav="#/inventaire">Ouvrir les équipements</button></div>`
    :toutes?`<div class="v31-inform" id="v31-blocage">Toutes les adresses sont validées et protégées. Rien à valider.</div>`
    :`<div class="v31-inform" id="v31-blocage">Aucune proposition à valider : appliquez d'abord un calcul d'adresses (bouton Calculer) ou terminez les équipements. <button type="button" class="v31-text-button" data-nav="#/inventaire">Ouvrir les équipements</button></div>`;})()}
 <div class="v31-table-area"><table class="v31-table" data-o-tableau="sans-selection" data-o-cle="variables"><thead><tr><th data-o-non-triable><input type="checkbox" id="v31-select-all" aria-label="Tout sélectionner" ${!neuf?'disabled':''}></th><th>Variable</th><th>Famille</th><th>Type</th><th class="v31-libelle">Libellé</th><th>Adresse télétransmission</th><th>Statut</th><th class="v31-rule">Règle</th></tr></thead><tbody>
 ${body||`<tr><td colspan="8"><div class="v31-blank">Aucune variable à afficher avec ces filtres.</div></td></tr>`}</tbody></table></div>
 <footer class="v31-table-footer"><span>${rows.length?`${rows.length} variable(s) · ${shown.length?`${shown.length} filtrée(s)`:'Aucun résultat'}`:'Aucune variable'} · page ${page+1}/${Math.max(1,Math.ceil(shown.length/V31_PAGE))}</span><div class="v31-page-controls"><button type="button" id="v31-prev-page" ${page===0?'disabled':''}>Précédent</button><button type="button" id="v31-next-page" ${(page+1)*V31_PAGE>=shown.length?'disabled':''}>Suivant</button></div>
 <button type="button" id="v31-adr-settings" class="v31-text-button">Paramètres d’adressage</button></footer></div>${detail}</section>`;
 // Tableau dense amélioré tout de suite, avant toute mise en page : une seule mise en page par rendu (banc des 5000 variables).
 Composants.ameliorer(document.getElementById('vue'));
 v31EmptyColumns();
 // Tri sur plusieurs pages : la liste entière est retriée et l'on revient à la première page.
 document.querySelector('table.v31-table')?.addEventListener('o-tri',()=>{if(shown.length>V31_PAGE){E.v31Page=0;vueVariablesV31();}});
 document.querySelectorAll('[data-var-sens]').forEach(el=>el.onclick=()=>{E.v31Sens=E.v31Sens===el.dataset.varSens?'':el.dataset.varSens;E.v31Page=0;vueVariablesV31();});
 document.querySelectorAll('[data-var-status]').forEach(el=>el.onclick=()=>{E.v31Status=E.v31Status===el.dataset.varStatus?'':el.dataset.varStatus;E.v31Page=0;vueVariablesV31();});
 document.getElementById('v31-var-search').oninput=e=>{E.v31Query=e.target.value;E.v31Page=0;vueVariablesV31();const inp=document.getElementById('v31-var-search');inp.focus();inp.setSelectionRange(inp.value.length,inp.value.length);};
 document.querySelectorAll('.v31-variable-row').forEach(row=>{const pick=()=>{E.v31Selected=row.dataset.variable;E.v31VarDetail=true;vueVariablesV31();};row.onclick=ev=>{if(!ev.target.closest('input'))pick();};row.onkeydown=ev=>{if(ev.target===row&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();pick();}};});
 document.querySelector('#v31-close-detail')?.addEventListener('click',v31CloseVariableDetail);
 document.querySelector('#v31-select-all')?.addEventListener('change',ev=>{document.querySelectorAll('.v31-choose:not(:disabled)').forEach(c=>c.checked=ev.target.checked);});
 document.querySelector('#v31-validate-single')?.addEventListener('click',async()=>{try{const v=selectedVar;if(!v||!v.adresse||!neuf)return;
   const res=await api('/api/variables/action',{action:'valider',paires:[{ident_eq:v.ident_eq,cle:v.cle}]});if(res.refus?.length)throw Error(res.refus.join(' | '));toast('Adresse validée et protégée.');await v31ReloadVariables();}catch(e){toast(e.message,true);}});
 const motifVariable=(titre,texte,bouton,action)=>{const v=selectedVar;if(!v||!neuf)return;
  const m=ouvrirModale(`<div class="boite-tete"><h2>${titre} · <span class="mono">${V31.esc(v.nom)}</span></h2><p>${texte}</p></div>
   <div class="boite-corps std-formulaire"><label for="mv-motif">Motif (obligatoire)</label><input id="mv-motif" maxlength="120"><div class="erreur-form" id="mv-err" role="alert"></div></div>
   <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="mv-ok">${bouton}</button></div>`);
  m.querySelector('#mv-ok').onclick=async()=>{const motif=m.querySelector('#mv-motif').value.trim();if(!motif)return m.querySelector('#mv-err').textContent='Indiquez le motif.';
   try{await api('/api/variables/action',{action,ident_eq:v.ident_eq,cle:v.cle,motif});fermerModale();toast(action==='deverrouiller'?'Adresse déverrouillée : elle redevient à valider.':'Mot réservé.');await v31ReloadVariables();}catch(e){m.querySelector('#mv-err').textContent=e.message;}};};
 document.querySelector('#v31-unlock-single')?.addEventListener('click',()=>motifVariable('Déverrouiller l’adresse','L’adresse n’est pas modifiée : elle repasse « à valider » et le motif est tracé.','Déverrouiller','deverrouiller'));
 document.querySelector('#v31-reserve-single')?.addEventListener('click',()=>motifVariable('Réserver le mot','Le mot %MW de cette variable ne sera plus attribué à une autre variable par le moteur.','Réserver','reserver'));
 document.querySelector('#v31-edit-single')?.addEventListener('click',()=>{if(neuf&&selectedVar)editerVariableV29(selectedVar);});
 document.querySelector('#v31-source-equip')?.addEventListener('click',()=>allerOuvrage({nature:'eq',valeur:selectedVar.ident_eq}));
 document.getElementById('v31-calculate').onclick=async()=>{try{const plan=await api('/api/adressage');E.v31Plan=plan;toast(`Aperçu recalculé : ${(plan.affectations||[]).filter(a=>a.niveau==='automate'&&a.etat==='proposée').length} proposition(s), ${(plan.conflits||[]).length} conflit(s).`);await v31ReloadVariables();}catch(e){toast(e.message,true);}};
 document.getElementById('v31-validate-proposed').onclick=()=>v31ValidateProposals();
 document.getElementById('v31-adr-settings').onclick=()=>naviguer('#/adressage');
 document.getElementById('v31-validate-selection').onclick=()=>v31ValidateSelection();
 document.getElementById('v31-livrables').onclick=()=>naviguer('#/recette');
 document.getElementById('v31-prev-page').onclick=()=>{E.v31Page--;vueVariablesV31();};
 document.getElementById('v31-next-page').onclick=()=>{E.v31Page++;vueVariablesV31();};
 // Retour du 16/11 (15 h 08) : l'écran Variables n'avait pas de pied d'étape, donc pas de bouton vers la Recette.
 // Il est reconstruit à chaque rendu de l'écran (filtres, pages, détail compris).
 if(typeof piedEtape==='function')requestAnimationFrame(()=>piedEtape());
 if(typeof Coque!=='undefined')Coque.majFil();   // lot 4 : fil de la variable ouverte
 rubanVariablesV31();
}
async function v31ReloadVariables(){E.detailEtape=await api('/api/variables');try{E.v31Tele=await api('/api/supervision');}catch(_){E.v31Tele={lignes:[]};}vueVariablesV31();}
async function v31ValidateProposals(){
 try{
  if(E.detailEtape?.mode!=='Neuf')throw Error('Projet existant : adressage historique en lecture seule.');
  const plan=await api('/api/adressage');const conflicts=plan.conflits||[];
  if(conflicts.length)throw Error(`${conflicts.length} conflit(s) bloquant(s) : corrigez-les avant de valider.`);
  const affected=(plan.affectations||[]).filter(a=>a.niveau==='automate'&&a.etat==='proposée');
  const pending=(plan.affectations||[]).filter(a=>a.niveau==='automate'&&a.etat==='à valider');
  const pairs=[...new Map([...affected,...pending].map(a=>[`${a.ident_eq}|${a.cle}`,{ident_eq:a.ident_eq,cle:a.cle}])).values()];
  if(!pairs.length)throw Error('Aucune adresse disponible pour validation.');
  const msg=`${affected.length} adresse(s) seront appliquées avec l'empreinte du plan, puis ${pairs.length} adresse(s) seront soumises à validation. Les adresses déjà validées ne changent pas.`;
  confirmer(`Valider ${pairs.length} adresse(s) ?`,msg,'Appliquer et valider',async()=>{
   try{
    if(affected.length)await api('/api/adressage/action',{action:'appliquer',empreinte:plan.empreinte,niveaux:['automate']});
    const result=await api('/api/adressage/action',{action:'valider',niveau:'automate',paires:pairs});
    toast(`${result.n||0} adresse(s) validée(s).`);await v31ReloadVariables();
   }catch(e){toast('Validation interrompue : '+e.message,true);await v31ReloadVariables();}
  });
 }catch(e){toast(e.message,true);}
}
/* Lot 5d : l'ancien menu « Autres actions » (···) cachait trois commandes. Valider la sélection est au ruban ;
   « Réserver une plage » ouvrait les paramètres d'adressage, déjà au ruban ; l'export de la table des variables est
   dans Recette et livrables (retour du 18/11 : un seul endroit pour livrer). */
function v31ValidateSelection(){
 const pairs=[...document.querySelectorAll('.v31-choose:checked')].map(x=>({ident_eq:x.dataset.ident,cle:x.dataset.cle}));
 if(!pairs.length)return toast('Sélectionnez d’abord une ou plusieurs variables.',true);
 confirmer(`Valider ${pairs.length} adresse(s) ?`,'Seules les adresses déjà attribuées, contrôlées et non conflictuelles seront validées.','Valider',async()=>{try{const r=await api('/api/variables/action',{action:'valider',paires:pairs});if(r.refus?.length)toast(r.refus.join(' | '),true);else toast(`${r.validees} adresse(s) validée(s).`);await v31ReloadVariables();}catch(e){toast(e.message,true);}});
}
function rubanVariablesV31(){
 const id=x=>document.getElementById(x);
 Coque.ruban([
  {nom:'Adressage',commandes:[{el:id('v31-calculate'),icone:'variable',grand:true,libelle:'Calculer'},
   {el:id('v31-validate-proposed'),icone:'valider',grand:true},
   {el:id('v31-validate-selection'),icone:'valider'},{el:id('v31-adr-settings'),icone:'modifier',libelle:'Paramètres d’adressage'}]},
  {nom:'Livrables',commandes:[{el:id('v31-livrables'),icone:'recette',grand:true}]}]);
 document.querySelectorAll('#vue .v31-actions').forEach(x=>{if(!x.querySelector('button'))x.style.display='none';});
}
function vueAccueilV31(){
 Coque.ruban(null);   // lot 5g
 const a=E.accueil||{},ouvrages=a.ouvrages||[];
 // Le plus récent d'abord, par la valeur de la date (jj/mm/aaaa hh:mm triait par le jour : corrigé au lot 5g)
 const iso=d=>{const m=String(d||'').match(/^(\d{2})\/(\d{2})\/(\d{4})(.*)$/);return m?`${m[3]}-${m[2]}-${m[1]}${m[4]}`:String(d||'');};
 const recent=ouvrages.slice().sort((x,y)=>iso(y.date).localeCompare(iso(x.date)));
 /* Lot 5g : les ouvrages en tableau dense (repère, ouvrage, mode, équipements, date), triable et filtrable, au lieu
    de cartes ; commandes au ruban. Date triée par sa valeur (aaaa-mm-jj) et non par son texte. */
 const rows=recent.map(f=>`<tr class="v31-project-row" data-project="${V31.esc(f.chemin)}" tabindex="0" aria-label="Ouvrir ${V31.esc(f.libelle||f.repere)}" title="Ouvrir ${V31.esc(f.repere)}">
   <td class="mono"><b>${V31.esc(f.repere)}</b></td><td>${V31.esc(f.libelle||'')}</td><td>${V31.esc(f.mode)}</td>
   <td class="num">${f.equipements||0}</td><td class="mono" data-o-valeur="${V31.esc(iso(f.date))}">${V31.esc(f.date||'')}</td>
   <td class="act"><button type="button" class="lien danger v31-project-delete" data-delete="${V31.esc(f.chemin)}" data-repere="${V31.esc(f.repere)}" title="Déplacer vers la corbeille">Déplacer vers la corbeille</button></td></tr>`).join('');
 document.querySelector('#vue').innerHTML=`<div class="v31-home"><div class="v31-home-actions"><button type="button" class="v31-primary" id="v31-new-project">${V31.icon('folder',17)} Créer un ouvrage neuf</button>
   <button type="button" class="v31-secondary" id="v31-import-project">Reprendre un ouvrage existant</button><button type="button" class="v31-text-button" id="v31-ref-open">Référentiel métier</button></div>
 <div class="v31-project-header"><h2>Ouvrages enregistrés</h2>${ouvrages.length?`<span class="v31-project-count">${ouvrages.length} ouvrage(s)</span><label class="v31-search-field">${V31.icon('search',16)} <input id="v31-filter-projects" placeholder="Rechercher un ouvrage" aria-label="Rechercher parmi les ouvrages"></label>`:''}</div>
 ${recent.length?`<div class="v31-project-list"><table class="v31-project-table" data-o-tableau="sans-selection" data-o-cle="ouvrages"><thead><tr><th>Repère</th><th>Ouvrage</th><th>Mode</th><th>Équipements</th><th>Modifié le</th><th data-o-non-triable><span class="o-masque">Actions</span></th></tr></thead><tbody>${rows}</tbody></table></div>`:`<section class="v31-home-empty"><div class="v31-empty-symbol">${V31.icon('folder',34)}</div><h2>Votre espace est prêt</h2>
 <p>Créez votre premier ouvrage ou reprenez les données d'une installation existante.</p><button type="button" class="v31-primary" id="v31-first-project">Créer un ouvrage</button></section>`}</div>`;
 const create=async mode=>{try{await agir(api('/api/nouveau',{mode}));E.ficheDraft=null;E.ficheDirty=false;allerOuvrage({nature:'ouvrage',valeur:''});}catch(_){}};
 document.querySelector('#v31-new-project').onclick=()=>create('Neuf');
 document.querySelector('#v31-first-project')?.addEventListener('click',()=>create('Neuf'));
 document.querySelector('#v31-import-project').onclick=()=>create('Existant');
 document.querySelector('#v31-ref-open').onclick=()=>allerReferentiel();
 const open=async f=>{try{await agir(apiOuvrir(f));E.ficheDraft=null;E.ficheDirty=false;naviguer('#/dashboard');}catch(_){}};
 document.querySelectorAll('[data-project]').forEach(c=>{c.onclick=e=>{if(!e.target.closest('[data-delete]'))open(c.dataset.project);};c.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();open(c.dataset.project);}};});
 document.querySelectorAll('[data-delete]').forEach(b=>b.onclick=()=>confirmer(`Déplacer ${b.dataset.repere} vers la corbeille ?`,'L’ouvrage sera placé dans la corbeille du dossier Projets.','Déplacer vers la corbeille',async()=>{await agir(api('/api/supprimer_ouvrage',{chemin:b.dataset.delete}),'Ouvrage déplacé vers la corbeille.');allerAccueil();}));
 document.querySelector('#v31-filter-projects')?.addEventListener('input',e=>{const q=e.target.value.toLocaleLowerCase('fr');document.querySelectorAll('[data-project]').forEach(card=>{card.hidden=!card.textContent.toLocaleLowerCase('fr').includes(q);});});
 Coque.ruban([{nom:'Ouvrage',commandes:[{el:document.getElementById('v31-new-project'),icone:'plus',grand:true,libelle:'Créer un ouvrage neuf'},
   {el:document.getElementById('v31-import-project'),icone:'importer',grand:true,libelle:'Reprendre un ouvrage existant'}]},
  {nom:'Référentiel',commandes:[{el:document.getElementById('v31-ref-open'),icone:'referentiel',grand:true,libelle:'Référentiel métier'}]}]);
 document.querySelectorAll('#vue .v31-home-actions').forEach(x=>{if(!x.querySelector('button'))x.remove();});
}
