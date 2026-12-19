"use strict";
/* Interface web OGIAS — aucune règle métier ici : chaque action appelle le serveur (moteur genvar). */

const E = {vue: "accueil", sel: {nature: "ouvrage", valeur: ""}, ouvrage: null, accueil: null, ref: null,
           refType: "", refModele: "", filtreRole: "Toutes", recherche: "", listes: null, ficheDraft: null, ficheDirty: false};
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const ROLES_ORDRE = ["TS", "DEF", "ALA", "EVI", "TC", "TR", "RTR", "TM", "TMC", "CPT"];
const classeRole = r => ["TS", "DEF", "ALA", "EVI", "TC", "TR", "RTR"].includes(r) ? "r-" + r : "";

/* ------------------------------------------------------------------ échanges */
/* Retour visible de chaque action (V1-4-48) : un indicateur « En cours… » apparaît si une requête dure plus de 300 ms ;
   le succès et l'erreur (cause et solution) s'affichent par toast ; un serveur injoignable a son propre message. */
const ENCOURS = {n: 0, minuteur: 0};
function indicateurEncours(delta) {
  ENCOURS.n = Math.max(0, ENCOURS.n + delta);
  clearTimeout(ENCOURS.minuteur);
  const montrer = () => {
    let el = document.getElementById("o-encours");
    if (!el) { el = document.createElement("div"); el.id = "o-encours"; el.setAttribute("role", "status"); el.textContent = "En cours…"; document.body.appendChild(el); }
    el.hidden = !ENCOURS.n; document.body.toggleAttribute("aria-busy", ENCOURS.n > 0);
  };
  if (ENCOURS.n) ENCOURS.minuteur = setTimeout(montrer, 300); else if (document.getElementById("o-encours")) montrer();
}
function messageRefus(statut) {
  return `Le serveur a refusé la demande (HTTP ${statut}) : réessayez ; si cela persiste, consultez Aide › Journal technique.`;
}
async function api(chemin, donnees) {
  const opt = donnees === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(donnees)};
  indicateurEncours(1);
  try {
    let r;
    try { r = await fetch(chemin, opt); }
    catch (_) { throw new Error("OGIAS ne répond plus : vérifiez que la fenêtre du serveur est ouverte, puis recommencez."); }
    const j = await r.json().catch(() => ({erreur: "Réponse illisible du serveur."}));
    if (!r.ok) { const e = new Error(j.erreur || messageRefus(r.status)); e.donnees = j; throw e; }
    // Lot 3b / 5 : une sélection déconseillée par le standard du référentiel est acceptée, avec un avertissement visible.
    if (j && Array.isArray(j.avertissements_politique)) j.avertissements_politique.forEach(t => toast("Avertissement : " + t, false, true));
    return j;
  } finally { indicateurEncours(-1); }
}
/* Ordre d'export des variables d'un équipement (V1-5-02, option B) : il ne vaut que pour les tables exportées
   (XSY, Excel, table d'études, formats appris, modèles) ; les adresses ne changent jamais. */
async function modaleOrdreExport(ident) {
  let d; try { d = await api("/api/equipement/ordre-export?ident=" + encodeURIComponent(ident)); } catch (e) { return toast(e.message, true); }
  let liste = d.variables.slice();
  const m = ouvrirModale(`<div class="boite-tete"><h2>Ordre d'export — ${esc(d.repere)}</h2><p>Ordre des variables de cet équipement dans les tables exportées (XSY, Excel, table d'études, formats appris, modèles). <b>Les adresses ne changent pas.</b> La table TOPKAPI garde l'ordre des registres.</p></div>
    <div class="boite-corps"><ol class="ordre-export" id="oe-liste"></ol></div>
    <div class="boite-pied"><button type="button" class="gauche" id="oe-ref">Ordre du référentiel</button><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="oe-ok">Enregistrer l'ordre</button></div>`, true);
  const dessiner = focus => {
    m.querySelector("#oe-liste").innerHTML = liste.map((v, i) => `<li><span class="tag">${esc(v.famille)}</span> <span class="mono">${esc(v.nom)}</span> <span class="aide">${esc(v.libelle || "")}</span>
      <span class="oe-actions"><button type="button" data-oe="${i}" data-sens="-1" aria-label="Monter ${esc(v.nom)}" ${i ? "" : "disabled"}>↑</button><button type="button" data-oe="${i}" data-sens="1" aria-label="Descendre ${esc(v.nom)}" ${i < liste.length - 1 ? "" : "disabled"}>↓</button></span></li>`).join("");
    m.querySelectorAll("[data-oe]").forEach(b => b.onclick = () => {
      const i = +b.dataset.oe, j = i + +b.dataset.sens; [liste[i], liste[j]] = [liste[j], liste[i]];
      dessiner(`[data-oe="${j}"][data-sens="${b.dataset.sens}"]`);
    });
    if (focus) (m.querySelector(focus) || m.querySelector(`[data-oe]:not([disabled])`))?.focus();
  };
  dessiner();
  const enregistrer = async cles => {
    try { await api("/api/equipement/ordre-export/definir", {ident, cles}); fermerModale(); toast(cles.length ? "Ordre d'export enregistré : les adresses n'ont pas changé." : "Ordre du référentiel rétabli."); }
    catch (e) { toast(e.message, true); }
  };
  m.querySelector("#oe-ok").onclick = () => enregistrer(liste.map(v => v.cle));
  m.querySelector("#oe-ref").onclick = () => enregistrer([]);
}
/* Annulation (V1-4-47) : l'état d'avant chaque modification de l'ouvrage est gardé (30 pas) ; un indice livré
   n'est jamais annulé. L'écran courant est redessiné après l'annulation. */
async function ogiasHistorique(route, verbe) {
  if (!E.ouvrage?.ouvert) return;
  if (E.ficheDirty || E.esFormDirty) return toast("Enregistrez ou abandonnez d'abord la saisie en cours.", true);
  try { const r = await api(route, {}); toast(`${verbe} : ${r.annule || r.retabli}.`); await afficher(); }
  catch (e) { toast(e.message, true); }
}
window.ogiasAnnuler = () => ogiasHistorique("/api/annuler", "Annulé");
window.ogiasRetablir = () => ogiasHistorique("/api/retablir", "Rétabli");
/* Copies horodatées (V1-7-03) : OGIAS copie l'ouvrage avant chaque opération lourde ; ici on les consulte et on
   restaure l'une d'elles (une copie de l'état courant est faite d'abord ; Ctrl+Z annule aussi la restauration). */
window.afficherCopiesSauvegarde = async () => {
  let d; try { d = await api("/api/ouvrage/copies"); } catch (e) { return toast(e.message, true); }
  const m = ouvrirModale(`<div class="boite-tete"><h2>Copies de sauvegarde</h2><p>OGIAS copie l'ouvrage avant chaque opération lourde (adressage, implantation, matériel, import, adoption…). Restaurer une copie la recharge ; l'état actuel est d'abord copié lui aussi.</p></div>
    <div class="boite-corps">${d.copies.length ? `<table data-o-tableau="sans-selection" data-o-cle="copies"><thead><tr><th>Date</th><th>Copie</th><th class="num">Taille</th><th></th></tr></thead><tbody>
      ${d.copies.map(c => `<tr><td class="mono">${esc(c.le)}</td><td>${esc(c.libelle)}</td><td class="num">${Math.max(1, Math.round(c.taille / 1024))} Ko</td><td style="text-align:right"><button type="button" data-copie="${esc(c.nom)}">Restaurer</button></td></tr>`).join("")}</tbody></table>`
      : '<div class="vide-bloc">Aucune copie : elles sont créées avant la première opération lourde.</div>'}</div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button></div>`, true);
  m.querySelectorAll("[data-copie]").forEach(b => b.onclick = () => {
    const c = d.copies.find(x => x.nom === b.dataset.copie);
    confirmer("Restaurer cette copie ?", `L'ouvrage revient à son état du ${c.le} (${c.libelle.toLowerCase()}). L'état actuel est copié d'abord ; Ctrl+Z annule aussi la restauration.`, "Restaurer",
      async () => { try { await api("/api/ouvrage/restaurer-copie", {nom: c.nom}); toast(`Copie du ${c.le} restaurée.`); await afficher(); } catch (e) { toast(e.message, true); } });
  });
};
/* Journal technique (V1-7-06) : démarrages, ouvertures, exports, reprises de verrou et erreurs inattendues. */
window.afficherJournalTechnique = async () => {
  let d; try { d = await api("/api/journal"); } catch (e) { return toast(e.message, true); }
  ouvrirModale(`<div class="boite-tete"><h2>Journal technique</h2><p>Fichier <span class="mono">journal.log</span> du dossier de données (${esc(d.dossier)}), renouvelé au-delà de ${Math.round(d.taille_max / 1e6)} Mo ; ${d.anciens} fichiers précédents gardés. À joindre à une demande d'assistance.</p></div>
    <div class="boite-corps"><pre class="ml-apercu journal-technique">${esc(d.lignes.join("\n") || "Journal vide.")}</pre></div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button></div>`, true);
};
/* Verrou d'ouvrage (V1-7-04) : un ouvrage ouvert sur un autre poste n'est repris que sur demande explicite ;
   le poste qui le perd ne peut plus enregistrer. */
async function apiOuvrir(chemin) {
  try { return await api("/api/ouvrir", {chemin}); }
  catch (e) {
    if (!e.donnees || !e.donnees.verrou) throw e;
    return new Promise((ok, ko) => confirmer("Ouvrage déjà ouvert", `${e.message} Si vous le reprenez, l'autre poste ne pourra plus enregistrer ses modifications : prévenez son utilisateur.`,
      "Reprendre l'ouvrage", async () => { try { ok(await api("/api/ouvrir", {chemin, forcer: true})); } catch (x) { ko(x); } },
      () => ko(new Error("Ouverture annulée."))));
  }
}
function toast(texte, err, alerte) {
  // Lot O11 : un message technique brut (erreur JavaScript) est traduit ; son texte d'origine reste au journal, replié.
  const m = err ? messageClair(texte) : {clair: String(texte ?? ""), technique: ""};
  if (typeof Coque !== "undefined") Coque.journal(m.clair, err, m.technique);     // lot 2b : chaque message reste au journal
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : alerte ? " alerte" : "");
  t.textContent = m.clair;
  if (err || alerte) t.setAttribute("role", "alert");
  const pile = $("#toasts");
  while (pile.children.length >= 3) pile.firstChild.remove();
  pile.appendChild(t);
  setTimeout(() => t.remove(), err || alerte ? 10000 : 3200);
}
async function agir(promesse, succes) {
  try { const r = await promesse; if (succes) toast(succes); return r; }
  catch (e) { toast(e.message, true); e.dejaAffiche = true; throw e; }
}
// Un refus métier déjà affiché (toast) interrompt l'action en cours : ce n'est pas une erreur de l'interface.
window.addEventListener("unhandledrejection", ev => { if (ev.reason && ev.reason.dejaAffiche) ev.preventDefault(); });
function lireFichier(input) {
  return new Promise((ok, ko) => {
    const f = input.files[0];
    if (!f) return ko(new Error("Aucun fichier choisi."));
    const lecteur = new FileReader();
    lecteur.onload = () => ok({nom: f.name, contenu: lecteur.result.split(",")[1]});
    lecteur.onerror = () => ko(new Error("Lecture du fichier impossible."));
    lecteur.readAsDataURL(f);
  });
}

/* ------------------------------------------------------------------ navigation */
/* Jeton de navigation : seule la dernière navigation demandée peut afficher son écran. La réponse tardive
   d'un écran quitté (clic rapide sur une autre étape) est ignorée au lieu de remplacer l'écran demandé. */
let jetonNav = 0;
function perime(j) { return j !== undefined && j !== jetonNav; }
async function _accueil(j) {
  E.ficheDraft = null; E.ficheDirty = false;
  const accueil = await api("/api/accueil");
  if (perime(j)) return;
  E.vue = "accueil"; E.accueil = accueil; rendre();
}
async function _dashboard(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return _accueil(j);
  E.accueil = await api("/api/accueil");
  try { E.recetteDashboard = await api("/api/recette"); } catch (_) { E.recetteDashboard = null; }
  try { E.esDashboard = await api("/api/es"); } catch (_) { E.esDashboard = null; }
  try { E.variablesDashboard = await api("/api/variables"); } catch (_) { E.variablesDashboard = null; }
  try { E.activiteDashboard = await api("/api/activite"); } catch (_) { E.activiteDashboard = null; }
  try { E.parcoursDashboard = (await api("/api/parcours")).etapes || []; } catch (_) { E.parcoursDashboard = []; }   // lot O11 : bandeau
  if (perime(j)) return;
  E.vue = "dashboard"; rendre();
}
async function _ouvrage(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return sansOuvrage(j);
  E.listes = await api("/api/listes-ouvrage");
  if (perime(j)) return;
  E.vue = "ouvrage"; rendre();
}
function sansOuvrage(j) {
  if (perime(j)) return;
  toast("Aucun ouvrage ouvert : ouvrez ou créez un ouvrage.", true);
  history.replaceState(null, "", "#/ouvrages");
  return _accueil(j);
}
async function recharger() { E.ouvrage = await api("/api/ouvrage"); E.listes = await api("/api/listes-ouvrage");
  if (E.vue === "grille") E.grille = await api("/api/grille");                 // grille d'ingénierie (lot 5) après un import
  rendre(); }
async function _es(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return sansOuvrage(j);
  if (E.ouvrage.en_conception) { if (!perime(j)) toast("Confirmez d’abord la création de l’ouvrage.", true); return _ouvrage(j); }
  const aValider = (E.ouvrage.equipements || []).filter(e => !e.valide);
  if (E.ouvrage.identification.mode === 'Neuf' && (aValider.length || !E.ouvrage.equipements.length)) {
    if (perime(j)) return;
    E.sel = aValider.length ? {nature: 'eq', valeur: aValider[0].ident} : {nature:'ouvrage',valeur:''};
    toast(aValider.length ? `Validez le paramétrage des ${aValider.length} équipement(s) avant de construire la liste des E/S.`
      : 'Ajoutez et validez au moins un équipement avant la liste des E/S.', true);
    return _ouvrage(j);
  }
  const es = await api("/api/es");
  if (perime(j)) return;
  E.es = es; E.vue = "es"; rendre();
}
// Étape 3 : matériel calculé depuis les E/S au contenu validé (cartes, racks, implantation, livrables).
async function _materiel(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return sansOuvrage(j);
  if (E.ouvrage.en_conception) { if (!perime(j)) toast("Confirmez d’abord la création de l’ouvrage.", true); return _ouvrage(j); }
  let es;
  try { es = await api("/api/es"); }
  catch (e) { if (!perime(j)) toast(e.message, true); return _ouvrage(j); }          // équipements non validés : retour à l'étape 1
  const mat = await api("/api/materiel");
  await chargerPolitiqueMateriel();                  // lot 5 : statuts de la politique de sélection
  if (perime(j)) return;
  E.es = es; E.mat = mat; E.vue = "materiel"; rendre();
}
async function rechargerMateriel() {
  [E.es, E.mat, E.ouvrage] = await Promise.all([api("/api/es"), api("/api/materiel"), api("/api/ouvrage"), chargerPolitiqueMateriel()]); rendre();
}
async function _aVenir(etape, j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return sansOuvrage(j);
  if (E.ouvrage.en_conception) { if (!perime(j)) toast("Confirmez d’abord la création de l’ouvrage.", true); return _ouvrage(j); }
  const url = {variables: "/api/variables", supervision: "/api/supervision", recette: "/api/recette", adressage: "/api/adressage"}[etape];
  const detail = await api(url);
  let tele = E.v31Tele;
  if (etape === "variables") { try { tele = await api("/api/supervision"); } catch (_) { tele = {lignes: []}; } }
  if (perime(j)) return;
  E.detailEtape = detail; E.v31Tele = tele; E.vue = etape; rendre();
}
async function rechargerES() { E.es = await api("/api/es"); E.ouvrage = await api("/api/ouvrage"); rendre(); }
async function _grille(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return _accueil(j);
  E.grille = await api("/api/grille");
  if (perime(j)) return;
  E.vue = "grille"; rendre();
}
async function _standards(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (perime(j)) return;
  E.vue = "standards";
  E.standards = await api("/api/standards");
  E.modelesLivrables = await api("/api/modeles-livrables");
  E.formatsAppris = await api("/api/formats-appris");
  E.gammesMateriel = await api("/api/gammes-materiel");
  E.attributsAtelier = await api("/api/attributs");
  if (perime(j)) return;
  rendre();
}
async function _apprentissage(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (perime(j)) return;
  E.vue = "apprentissage";
  E.formatsAppris = await api("/api/formats-appris");
  if (perime(j)) return;
  rendre();
}
async function _rapprochement(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (!E.ouvrage.ouvert) return _accueil(j);
  let d;
  try { d = await api("/api/rapprochement"); }
  catch (e) { if (!perime(j)) toast(e.message, true); return _dashboard(j); }
  if (perime(j)) return;
  E.rapprochement = d; E.vue = "rapprochement"; rendre();
}
async function _referentiel(j) {
  E.ouvrage = await api("/api/ouvrage");
  if (perime(j)) return;
  E.vue = "referentiel";
  await chargerReferentiel();
  if (perime(j)) return;
  rendre();
}
async function chargerReferentiel() {
  await chargerListeReferentiels();                  // lot 5 : référentiel affiché et sélecteur discret
  E.cycle = await api("/api/referentiel/cycle");
  const source = E.cycle.brouillon && E.refSource !== "publie" ? "brouillon" : "publie";
  E.ref = await api("/api/referentiel/vue?source=" + source);
  if (!E.refType || !E.ref.types.find(t => t.code === E.refType)) E.refType = (E.ref.types[0] || {}).code || "";
}
/* Navigation par adresse (#/…) : chaque écran a son adresse, le bouton « Retour » du navigateur fonctionne,
   et la barre du haut donne accès à tous les écrans depuis n'importe où. */
const ROUTES = {"#/ouvrages": _accueil, "#/dashboard": _dashboard, "#/inventaire": _ouvrage, "#/es": _es, "#/materiel": _materiel, "#/referentiel": _referentiel, "#/standards": _standards, "#/apprentissage": _apprentissage, "#/rapprochement": _rapprochement, "#/grille": _grille,
                "#/variables": j => _aVenir("variables", j), "#/supervision": j => _aVenir("supervision", j), "#/adressage": j => _aVenir("adressage", j), "#/recette": j => _aVenir("recette", j),
                "#/controles": j => _aVenir("recette", j), "#/exports": j => _aVenir("recette", j)};
async function naviguer(route) {
  if (route !== "#/inventaire" && E.ficheDirty) {
    if (!window.confirm("Des modifications de la fiche ne sont pas enregistrées. Les abandonner ?")) return;
    E.ficheDirty = false; E.ficheDraft = null;
  }
  if (E.esFormDirty) {
    if (!window.confirm("Des modifications du point E/S ne sont pas enregistrées. Les abandonner ?")) return;
    E.esFormDirty = false;
  }
  if (route !== "#/inventaire" && E.ouvrage?.creation_en_attente) {
    await api("/api/fermer", {}); E.ouvrage = null;
  }
  E.apresFermeture = null; fermerModale();
  if (location.hash === route) afficher(); else location.hash = route;
}
window.addEventListener("beforeunload", e => {
  if (E.ficheDirty || E.esFormDirty || E.ouvrage?.creation_en_attente) { e.preventDefault(); e.returnValue = ""; }
});
async function afficher() {
  E.apresFermeture = null; fermerModale();
  document.querySelectorAll("#toasts .toast.err, #toasts .err").forEach(t => t.remove());   // une erreur d'un autre écran ne doit pas rester affichée   // une fenêtre ouverte ne doit jamais bloquer un changement d'écran
  const j = ++jetonNav;
  const f = ROUTES[location.hash] || _accueil;
  try { await f(j); } catch (e) { if (!perime(j)) toast(e.message, true); }
  if (!perime(j)) window.scrollTo(0, 0);
}
window.addEventListener("hashchange", afficher);
function allerAccueil() { naviguer("#/ouvrages"); }
function allerOuvrage(sel) { if (sel) E.sel = sel; naviguer("#/inventaire"); }
function allerReferentiel() { naviguer("#/referentiel"); }
// État vide de l'étape 1 (retour d'essai 6) : l'action principale est visible sans ouvrir la structure.
document.addEventListener("click", ev => {
  if (ev.target.closest("#vide-ajout-eq")) return modaleEquipement(null, typeof ufSelectionnee === "function" ? ufSelectionnee() : undefined);
  if (ev.target.closest("#vide-structure")) document.getElementById("v31-tree-trigger")?.click();
});
document.addEventListener("click", ev => {
  const a = ev.target.closest("[data-nav]");
  if (!a) return;
  ev.preventDefault();
  naviguer(a.dataset.nav);
});

/* ------------------------------------------------------------------ rendu général */
/* Lot O11 (V7, docs/AUDIT_VUES.md P1) : bandeau de synthèse commun « où j'en suis, quoi faire ». Une ligne : une
   étiquette d'état, une phrase, au plus UNE action (le seul bouton plein de l'écran) et, si besoin, « Détails » qui
   déplie le reste. Généralise .prochaine-action (fiche équipement, matériel) : mêmes classes, mêmes jetons.
   cls : ok | info | al | err. action : {libelle, id?, nav?, titre?, primaire? (true par défaut), desactive?}. */
function bandeauSynthese({cls = "info", etiquette, texte, action, details, id}) {
  const etiq = etiquette || ({ok: "Terminé", err: "Bloqué", al: "À faire"})[cls] || "Prochaine action";
  const a = action ? `<button type="button" class="${action.primaire === false ? "" : "prim"}" ${action.id ? `id="${esc(action.id)}"` : ""}
      ${action.nav ? `data-nav="${esc(action.nav)}"` : ""} ${action.titre ? `title="${esc(action.titre)}"` : ""} ${action.desactive ? "disabled" : ""}>${esc(action.libelle)}</button>` : "";
  const d = details ? `<button type="button" class="lien bs-details-bascule" aria-expanded="false" data-bs-details>Détails <span aria-hidden="true">▾</span></button>` : "";
  return `<div class="bandeau-synthese-zone"${id ? ` id="${esc(id)}"` : ""}><div class="prochaine-action bandeau-synthese pa-${esc(cls)}" role="status">
    <span class="pa-etiq">${esc(etiq)}</span><span class="pa-texte">${texte}</span>${d}${a}</div>
    ${details ? `<div class="bs-details" hidden>${details}</div>` : ""}</div>`;
}
document.addEventListener("click", ev => {
  const b = ev.target.closest("[data-bs-details]");
  if (!b) return;
  const zone = b.closest(".bandeau-synthese-zone")?.querySelector(".bs-details");
  if (!zone) return;
  zone.hidden = !zone.hidden;
  b.setAttribute("aria-expanded", String(!zone.hidden));
});
/* Lot O11 (audit § 3.15) : un message technique brut (TypeError, « Cannot read properties… ») n'est jamais montré
   tel quel. Il devient une phrase claire ; le texte d'origine reste consultable dans le Journal (repli « détails »). */
function messageClair(texte) {
  const t = String(texte ?? "").trim();
  const technique = /^(?:Uncaught\s+)?(?:TypeError|ReferenceError|RangeError|SyntaxError|Error)\b|Cannot read propert|is not a function|is not defined|(?:null|undefined) \(reading|Failed to fetch|NetworkError|Unexpected token|JSON\.parse/i;
  if (!t) return {clair: "Erreur inattendue de l'interface.", technique: ""};
  if (/Failed to fetch|NetworkError|Load failed/i.test(t))
    return {clair: "OGIAS ne répond pas : vérifiez que la fenêtre du serveur OGIAS est toujours ouverte, puis réessayez.", technique: t};
  if (/Unexpected token|JSON\.parse|is not valid JSON/i.test(t))
    return {clair: "Réponse illisible du serveur OGIAS : réessayez ; si le problème persiste, consultez le journal technique (Aide).", technique: t};
  if (technique.test(t))
    return {clair: "Erreur inattendue de l'interface : l'action n'a pas abouti. Réessayez ou rechargez l'écran (F5) ; vos données enregistrées ne sont pas touchées.", technique: t};
  return {clair: t, technique: ""};
}
// Pied d'étape commun : précédent / état / suivant, ajouté à chaque écran du parcours.
function piedEtape() {
  const o = E.ouvrage, i = ETAPES.findIndex(x => x[1] === vueEtape(E.vue));
  const zone = document.querySelector("#vue .contenu") || document.querySelector("#vue > .v31-variable-screen");
  if (!o || !o.ouvert || i < 0 || !zone || o.en_conception) return;
  zone.querySelector(".pied-etape")?.remove();
  const prec = ETAPES[i - 1], suiv = ETAPES[i + 1], statut = etatEtape(vueEtape(E.vue), o);
  const nonValides = (o.equipements || []).filter(e => !e.valide).length;
  const av = o.avancement || {};
  const note = E.vue === "ouvrage" && nonValides ? `${nonValides} équipement(s) à valider avant la liste des E/S`
             : E.vue === "es" && av.contenu_non_valide ? `${av.contenu_non_valide} E/S à valider avant le calcul du matériel`
             : E.vue === "materiel" && !av.materiel_valide ? "Matériel à valider avant les variables"
             : `Étape ${i + 1} sur ${ETAPES.length} · ${statut}`;
  const bloque = (E.vue === "ouvrage" && nonValides) || (E.vue === "es" && av.contenu_non_valide) || (E.vue === "materiel" && !av.materiel_valide);
  /* Lot O11 (V4) : « Étape suivante » est désactivée tant que l'étape est bloquée, et son motif est AFFICHÉ (au centre
     du pied, relié au bouton par aria-describedby) en plus de l'infobulle. Elle n'est le bouton plein de l'écran
     que lorsque l'étape est terminée : sinon, l'action principale est dans l'écran (un seul bouton plein). */
  const suivantBloque = !!bloque && !!suiv;
  const plein = statut === "validée" && !suivantBloque;
  const pied = document.createElement("div");
  pied.className = "pied-etape";
  pied.innerHTML = `${prec ? `<button data-nav="${prec[0]}">← ${esc(prec[2])}</button>` : "<span></span>"}
    <span class="etat-etape ${statut === "validée" ? "ok" : bloque ? "al" : ""}" id="pied-motif">${suivantBloque ? `<span class="pied-bloque">Étape suivante bloquée :</span> ` : ""}${esc(note)}</span>
    ${suiv ? `<button class="${plein ? "prim" : ""}" data-nav="${suiv[0]}" ${suivantBloque ? `disabled aria-describedby="pied-motif" title="${esc(note)}"` : ""}>Étape suivante : ${esc(suiv[2])} →</button>` : `<button class="${plein ? "prim" : ""}" data-nav="#/ouvrages">Terminer et revenir à mes ouvrages</button>`}`;
  zone.appendChild(pied);
  panneauParcours(vueEtape(E.vue), zone);
}
// Parcours guidé (retours 4, 5, 7) : ce qui empêche de passer à l'étape suivante, avec un lien vers l'endroit à corriger.
const ROUTE_VUE = {ouvrage: "#/inventaire", es: "#/es", materiel: "#/materiel", variables: "#/variables", recette: "#/recette"};
async function panneauParcours(vue, zone) {
  let etapes;
  try { etapes = (await api("/api/parcours")).etapes || []; } catch (e) { return; }
  if (vueEtape(E.vue) !== vue) return;                    // écran quitté pendant la lecture du parcours
  const et = etapes.find(x => x.vue === vue);
  zone.querySelector(".parcours-points")?.remove();
  // Refonte, lot 2b : les contrôles de l'étape sont dans le panneau de sortie, en bas de la fenêtre.
  const n = et ? et.bloquants.length + et.a_verifier.length : 0;
  const cible = zone.querySelector("#pt-controles");
  if (cible) {
    cible.innerHTML = `<p class="pt-cat-aide">${n ? `${n} point(s) de contrôle pour cette étape : ` : "Aucun point de contrôle pour cette étape. "}ils sont listés dans le panneau de sortie, en bas de la fenêtre.</p><button type="button" class="lien" data-o-voir-sortie>Afficher les contrôles</button>`;
    cible.querySelector("[data-o-voir-sortie]").onclick = () => Coque.sortie();
    const t = zone.querySelector('[data-pt-onglet="controles"] .pt-compte'); if (t) t.textContent = n;
  }
  if (!et) return Coque.controles(null);
  const precedente = etapes.find(x => x.etape < et.etape && !x.pret);
  const ligne = p => `<li><button type="button" class="lien" data-pp-vue="${esc(p.vue)}" data-pp-eq="${esc(p.ident_eq || "")}">${esc(p.message)}</button></li>`;
  const bloc = document.createElement("div");
  bloc.className = "parcours-points";
  bloc.innerHTML = (et.bloquants.length ? `<div class="pp-bloquants"><h3>Pour passer à l'étape suivante (${et.bloquants.length})</h3><ul>${et.bloquants.map(ligne).join("")}</ul></div>`
      : `<div class="pp-pret"><b>${precedente ? "Cette étape est prête ; terminez d'abord l'étape « " + esc(precedente.libelle) + " »." : "Étape prête : vous pouvez passer à la suivante."}</b></div>`)
    + (et.a_verifier.length ? `<details class="pp-verifier"><summary>À vérifier (${et.a_verifier.length})</summary><ul>${et.a_verifier.map(ligne).join("")}</ul></details>` : "");
  bloc.querySelectorAll("[data-pp-vue]").forEach(b => b.onclick = () => {
    if (b.dataset.ppVue === "ouvrage" && b.dataset.ppEq)
      return allerOuvrage({nature: "eq", valeur: b.dataset.ppEq});
    naviguer(ROUTE_VUE[b.dataset.ppVue] || "#/inventaire");
  });
  const resume = et.bloquants.length ? `${et.bloquants.length} point(s) à régler pour passer à l'étape suivante`
    : precedente ? `Étape prête ; terminez d'abord « ${precedente.libelle} »` : "Étape prête";
  Coque.controles(bloc, n, resume, et.bloquants.length > 0);
}
function rendre() {
  enTete();
  requestAnimationFrame(() => { piedEtape(); V31.refresh(E,ETAPES,etatEtape,vueEtape); });
  if (E.vue === "accueil") return vueAccueilV31();
  if (E.vue === "dashboard") return vueDashboardV31();
  if (E.vue === "referentiel") return vueReferentiel();
  if (E.vue === "standards") return vueStandards();
  if (E.vue === "apprentissage") return vueApprentissage();
  if (E.vue === "rapprochement") return vueRapprochement();
  if (E.vue === "grille") return vueGrille();
  if (E.vue === "es") return vueES();
  if (E.vue === "materiel") return vueMateriel();
  if (E.vue === "variables") return vueVariablesV31();
  if (E.vue === "supervision") return vueSupervision();
  if (E.vue === "adressage") return vueAdressage();
  if (E.vue === "recette") return vueRecette();
  vueOuvrage();
}
// Parcours métier ; les écrans pas encore implémentés restent explicitement signalés.
const ETAPES = [["#/inventaire", "ouvrage", "Équipements", "Ouvrage et inventaire des équipements"],
                ["#/es", "es", "Liste des E/S", "Contenu des entrées / sorties physiques"],
                ["#/materiel", "materiel", "Matériel", "Racks, cartes, implantation et liste d'E/S"],
                ["#/variables", "variables", "Variables", "Variables de supervision et télétransmission"],
                ["#/recette", "recette", "Recette", "Contrôles et livrables"]];
// Vue → étape (l'écran Télétransmission appartient à l'étape Variables).
const vueEtape = v => v === "supervision" || v === "adressage" ? "variables" : v;
function etatEtape(v, o) {
  if (!o || !o.ouvert) return 'à faire';
  const av = o.avancement || {};
  if (v === 'es') return !av.es ? 'à faire' : av.contenu_non_valide ? 'en cours' : 'validée';
  if (v === 'materiel') return !av.cartes ? 'à faire' : (av.materiel_valide && !av.voies_non_validees && !av.sans_adresse) ? 'validée' : 'en cours';
  if (v === 'ouvrage') {
    if (o.creation_en_attente || !ouvrageIdentifie(o) || !o.identification.libelle) return 'en cours';
    if (!o.equipements.length || o.equipements.some(e => !e.valide)) return 'en cours';
    return 'validée';
  }
  if (v === 'variables') {
    if (E.vue === 'variables' && E.detailEtape?.lignes)
      return E.detailEtape.lignes.length && E.detailEtape.lignes.every(x => x.validee) ? 'validée' : 'en cours';
    if (E.vue === 'supervision') return 'en cours'; // contrôles métier à faire, export jamais qualifié implicitement
    if (E.vue === 'adressage' && E.detailEtape?.synthese)
      return Object.values(E.detailEtape.synthese).some(x => x.total) ? 'en cours' : 'à faire';
  }
  if (v === 'recette' && E.vue === 'recette') return E.detailEtape?.erreurs ? 'en cours' : 'à qualifier';
  return 'à faire';
}
// Indicateur chiffré des écrans Variables et Recette (non cliquable).
function ind(cle, val, lib, grav) {
  return `<div class="chiffre" data-ind="${esc(cle)}"><b style="${grav ? "color:var(--" + grav + ")" : ""}">${val}</b><span>${esc(lib)}</span></div>`;
}
/* ------------------------------------------------------------------ moteur d'adressage (trois niveaux, deux phases) */
const NIVEAUX_ADR = [["physique", "E/S physiques", "voies des cartes"], ["automate", "Variables automate", "table d'échange %MW"],
                     ["teletransmission", "Télétransmission", "points et adresses protocolaires"]];
const ETAT_ADR = {"validée": "b-ok", "à valider": "b-al", "proposée": "b-n", "non résolue": "b-al", "en conflit": "b-err"};
function vueAdressage() {
  const d = E.detailEtape, s = d.synthese, niv = E.nivAdr || "physique", f = E.filtreAdr || "";
  const s4w = /S4W/i.test(d.automate || "") || d.affectations.some(a => a.plateforme === "S4W");
  const niveaux = s4w ? NIVEAUX_ADR.map(x => x[0] === "automate"
    ? ["automate", "Identification S4W-Tools", "identification non connue : aucune adresse mémoire proposée"] : x) : NIVEAUX_ADR;
  const nav = ongletsVariables();
  const prop = d.affectations.filter(a => a.etat === "proposée" && a.niveau !== "teletransmission").length;
  const touchees = d.affectations.filter(a => a.etat === "proposée" && a.actuelle).length;   // impact sur l'existant : doit rester 0
  const lignes = d.affectations.filter(a => a.niveau === niv && (!f || a.etat === f));
  const appliquable = !!prop && !d.conflits.length;   // lot O11 (V4) : un seul bouton plein, celui de l'action attendue
  // Lot O11 (V2) : chaque carte dit « validées / total » et seulement les compteurs non nuls ; couleur d'alerte au-delà de 0.
  const carte = ([k, lib, sous]) => { const x = s[k]; const bad = x.conflits ? "err" : x.non_resolues ? "al" : x.proposees || x.a_valider ? "n" : "ok";
    const autres = [[x.a_valider, "à valider", ""], [x.proposees, "proposée(s)", ""], [x.non_resolues, "non résolue(s)", "c-al"], [x.conflits, "conflit(s)", "c-err"]]
      .filter(([n]) => n > 0).map(([n, t, c]) => c ? `<i class="${c}">${n} ${t}</i>` : `${n} ${t}`);
    return `<button type="button" class="carte-niv ${niv === k ? "on" : ""} ${bad}" data-niv="${k}"><b>${esc(lib)}</b><small>${esc(sous)}</small>
      <span><i class="${x.total && x.validees === x.total ? "c-ok" : ""}">${x.validees} / ${x.total} validée(s)</i>${autres.length ? " · " + autres.join(" · ") : ""}</span></button>`; };
  $("#vue").innerHTML = `<section class="contenu v29-page">${rubanVariables("adressage")}${nav}
   <div class="titre"><div><h1>Adressage automatique</h1><div class="sous">Plateforme ${esc(d.automate || "non renseignée")} · ${esc(d.mode)} · calcul déterministe : rien n'est modifié avant « Appliquer ». Une adresse existante n'est jamais déplacée ; une donnée manquante laisse l'affectation non résolue.</div></div>
     <div class="actions"><button id="ad-recalc" title="Recalcul en lecture seule (aucune adresse écrite)">Recalculer l’aperçu</button><button id="ad-tpk">Exporter TOPKAPI (non qualifié)</button>
     <button class="${appliquable ? "prim" : ""}" id="ad-app" ${appliquable ? "" : `disabled title="${esc(d.conflits.length ? "Conflits bloquants à résoudre d'abord" : "Aucune proposition à appliquer")}"`}>Appliquer ${prop} proposition(s)</button></div></div>
   <div class="niveaux-adr">${niveaux.map(carte).join("")}</div>
   ${d.conflits.length ? `<div class="bloc"><div class="bloc-tete"><h2>Conflits bloquants</h2><span class="aide">l'application est refusée tant qu'il en reste</span></div><ul class="liste-controles">${d.conflits.map(([n, m]) => `<li class="c-err"><b>${esc((niveaux.find(x => x[0] === n) || [, n])[1])}</b> — ${esc(m)}</li>`).join("")}</ul></div>` : ""}
   ${d.besoins.length ? `<div class="avert"><b>Simulation matérielle (rien n'est ajouté) :</b> ${d.besoins.map(b => `${b.manquantes} ${esc(b.nature)} sans voie → ${b.cartes} × ${esc(b.reference)}`).join(" ; ")}. <button class="lien" data-nav="#/materiel">Ouvrir l'étape Matériel</button></div>` : ""}
   ${d.alertes.length ? `<div class="avert">${d.alertes.map(esc).join("<br>")}</div>` : ""}
   <div class="note">Impact sur les données validées : <b>${touchees}</b> adresse existante modifiée (le moteur n'en déplace aucune) · ${d.reservations.length} réservation(s) respectée(s) · empreinte du plan <span class="mono">${esc(d.empreinte)}</span></div>
   <div class="bloc"><div class="bloc-tete"><h2>${esc(niveaux.find(x => x[0] === niv)[1])}</h2>
     <span class="aide">${lignes.length} affectation(s)</span>
     <div class="droite"><select id="ad-filtre" aria-label="Filtrer"><option value="">Tous les états</option>${Object.keys(ETAT_ADR).map(k => `<option ${k === f ? "selected" : ""}>${k}</option>`).join("")}</select>
     ${niv !== "teletransmission" ? `<button id="ad-val" class="${!appliquable && lignes.some(a => a.etat === "à valider") ? "prim" : ""}" ${lignes.some(a => a.etat === "à valider") ? "" : "disabled"}>Valider les ${lignes.filter(a => a.etat === "à valider").length} affichée(s) à valider</button>` : ""}</div></div>
   ${lignes.length ? `<div class="defile"><table class="t-adr"><thead><tr><th>État</th><th>Repère</th><th>Signal</th><th>Nature</th>${niv === "physique" ? "<th>Carte · voie</th>" : ""}<th>Actuelle</th><th>Proposée</th><th>Origine</th><th>Justification / donnée manquante</th></tr></thead><tbody>
     ${lignes.map(a => `<tr><td><span class="badge ${ETAT_ADR[a.etat] || "b-n"}">${esc(a.etat)}</span></td><td class="mono">${esc(a.repere)}</td><td class="mono">${esc(a.nom)}</td><td><span class="tag">${esc(a.nature)}</span>${a.type_logique ? " " + esc(a.type_logique) : ""}</td>
       ${niv === "physique" ? `<td class="mono">${esc(a.module ? a.module + " · " + a.voie : "—")}</td>` : ""}<td class="mono">${esc(a.actuelle || "—")}</td><td class="mono">${esc(a.proposee || "—")}</td>
       <td>${esc(a.origine || "—")}${a.validee_par ? `<br><small>validée ${esc(a.validee_le)} par ${esc(a.validee_par)}</small>` : ""}</td><td class="justif">${esc(a.motif || a.regle || "")}</td></tr>`).join("")}</tbody></table></div>`
     : '<div class="vide-bloc">Aucune affectation pour ce filtre.</div>'}</div>
   <div class="grille-2">
    <div class="bloc"><div class="bloc-tete"><h2>Réservations</h2><span class="aide">jamais utilisées sans décision explicite</span></div>
     ${d.reservations.length ? `<table><tbody>${d.reservations.map(r => `<tr><td>${esc(r.niveau)}</td><td class="mono">${esc(r.cible)}</td><td>${esc(r.motif)}</td><td><small>${esc(r.par || "")} ${esc(r.le || "")}</small></td><td><button class="lien ad-lib" data-n="${esc(r.niveau)}" data-c="${esc(r.cible)}">Libérer</button></td></tr>`).join("")}</tbody></table>` : '<div class="vide-bloc">Aucune réservation.</div>'}
     <div class="formulaire-ligne"><select id="ad-rn"><option value="voie">Voie (0.3:12-15)</option>${s4w ? "" : `<option value="memoire">Mémoire (%MW1200-%MW1215)</option>`}<option value="protocole">Point / registre</option></select>
      <input id="ad-rc" placeholder="Cible"><input id="ad-rm" placeholder="Motif"><button id="ad-res">Réserver</button></div></div>
    <div class="bloc"><div class="bloc-tete"><h2>Conventions de l'ouvrage</h2><span class="aide">déclarées par l'automaticien, jamais déduites</span></div>
     ${s4w ? `<div class="avert">SOFREL S4W : l'identification des points et des adresses dans S4W-Tools n'est pas connue. Aucun %MW ni registre Schneider n'est proposé.</div>` : `
     <p class="aide">Les adresses de télétransmission (%MW lus par la supervision) reprennent l'adresse automate, décalée du nombre saisi ici (0 par défaut). Les E/S physiques ne sont jamais décalées.</p>
     <label class="case">Décalage Modbus des adresses de télétransmission <input id="ad-dec" type="number" step="1" inputmode="numeric" value="${esc(String(d.decalage || 0))}" style="width:8em"></label>
     ${d.mode === "Neuf" && d.plages ? `<h3 class="ad-plages-titre">Plan mémoire %MW par famille</h3>
     <p class="aide">Convention du maître d'ouvrage. Les adresses déjà validées ne bougent pas ; les nouvelles propositions suivent ces plages.</p>
     <table class="ad-plages"><thead><tr><th>Famille</th><th>Premier mot</th><th>Dernier mot</th><th>Par défaut</th></tr></thead><tbody>
     ${Object.entries(d.plages).map(([f, [deb, fin]]) => `<tr><td><b>${esc(f)}</b></td>
       <td><input class="mono" data-plage-debut="${esc(f)}" type="number" min="0" max="65535" step="1" value="${deb}" aria-label="Premier mot %MW de la famille ${esc(f)}"></td>
       <td><input class="mono" data-plage-fin="${esc(f)}" type="number" min="0" max="65535" step="1" value="${fin}" aria-label="Dernier mot %MW de la famille ${esc(f)}"></td>
       <td class="mono">%MW${d.plages_defaut[f][0]} à %MW${d.plages_defaut[f][1]}</td></tr>`).join("")}</tbody></table>
     <div class="boutons-ligne"><button id="ad-plages">Enregistrer les plages</button><button class="lien" id="ad-plages-defaut">Reprendre les plages par défaut</button></div>` : ""}
     ${d.mode === "Existant" ? `<label class="case"><input type="checkbox" id="ad-dispo" ${d.disponibilite_verifiee ? "checked" : ""}> L'import couvre toute la mémoire utilisée (disponibilité vérifiée)</label>` : ""}`}
     ${d.journal.length ? `<p class="aide">Dernières applications : ${d.journal.slice(-3).reverse().map(j => `${esc(j.le)} (${esc(j.par || "?")}) : ${j.physique || 0} voie(s), ${j.automate || 0} adresse(s)`).join(" · ")}</p>` : ""}</div>
   </div></section>`;
  Composants.colonnesVides(document.querySelector("#vue table.t-adr"));   // lot O11 (V2)
  const recharge = async () => { E.detailEtape = await api("/api/adressage"); vueAdressage(); };
  const act = async (corps, msg) => { await agir(api("/api/adressage/action", corps), msg); await recharge(); };
  document.querySelectorAll("[data-niv]").forEach(b => b.onclick = () => { E.nivAdr = b.dataset.niv; E.filtreAdr = ""; vueAdressage(); });
  $("#ad-filtre").onchange = ev => { E.filtreAdr = ev.target.value; vueAdressage(); };
  $("#ad-recalc").onclick = recharge;
  $("#v29-apercu").onclick = recharge;
  $("#v29-controle").onclick = () => naviguer("#/recette");
  $("#ad-tpk").onclick = () => confirmer("Export TOPKAPI non qualifié", "Fichier .$$t au format relevé sur un projet TOPKAPI réel, jamais encore importé dans TOPKAPI 6.3 : à essayer sur une COPIE d'application.", "Exporter", () => telecharger("topkapi"));
  $("#ad-app").onclick = () => confirmer(`Appliquer ${prop} proposition(s) ?`, "Seules les affectations proposées sont écrites, à l'état « à valider ». Le fichier de l'ouvrage est sauvegardé avant l'opération ; en cas d'erreur, rien n'est modifié.", "Appliquer",
    () => act({action: "appliquer", empreinte: d.empreinte}, "Affectations appliquées : à contrôler puis valider."));
  if ($("#ad-val")) $("#ad-val").onclick = () => { const paires = lignes.filter(a => a.etat === "à valider").map(a => ({ident_eq: a.ident_eq, cle: a.cle}));
    confirmer(`Valider ${paires.length} affectation(s) ?`, "Vous attestez ces adresses ; elles ne seront plus déplacées par le moteur.", "Valider", () => act({action: "valider", niveau: niv, paires}, "Affectations validées.")); };
  document.querySelectorAll(".ad-lib").forEach(b => b.onclick = () => act({action: "liberer", niveau: b.dataset.n, cible: b.dataset.c}, "Réservation libérée."));
  $("#ad-res").onclick = () => act({action: "reserver", niveau: $("#ad-rn").value, cible: $("#ad-rc").value, motif: $("#ad-rm").value}, "Réservation enregistrée.");
  // Retours du 18/11 : plus de convention à déclarer ; décalage saisi par l'utilisateur (entier, 0 par défaut).
  if($("#ad-dec")) $("#ad-dec").onchange = ev => act({action: "protocole", declare: true, decalage: ev.target.value}, "Décalage enregistré.");
  // 18/11 : plan mémoire modifiable (convention du maître d'ouvrage), contrôlé par le moteur avant écriture
  const lirePlages = () => Object.fromEntries(Object.keys(d.plages || {}).map(f => [f,
    [document.querySelector(`[data-plage-debut="${f}"]`).value, document.querySelector(`[data-plage-fin="${f}"]`).value]]));
  const enregistrerPlages = async plages => { try { const r = await api("/api/adressage/action", {action: "plages", plages});
      toast(r.alertes?.length ? r.alertes.join(" ") : "Plan mémoire enregistré.", !!r.alertes?.length); await recharge(); } catch (e) { toast(e.message, true); } };
  if ($("#ad-plages")) $("#ad-plages").onclick = () => enregistrerPlages(lirePlages());
  if ($("#ad-plages-defaut")) $("#ad-plages-defaut").onclick = () => confirmer("Reprendre les plages par défaut ?", "Les adresses déjà validées ne bougent pas.", "Reprendre", () => enregistrerPlages(d.plages_defaut));
  if ($("#ad-dispo")) $("#ad-dispo").onchange = ev => act({action: "disponibilite", verifiee: ev.target.checked}, "Disponibilité enregistrée.");
  piedEtape();
}
/* OGIAS V0.29 — Étape 4 : les voies physiques ne sont jamais des variables d'échange. */
function ongletsVariables() {
  return `<nav class="onglets-etape onglets-v29" aria-label="Étape 4 : Variables / Adressage">
   <a href="#/variables" data-nav="#/variables" class="${E.vue === "variables" ? "on" : ""}">Table d'échange</a>
   <a href="#/supervision" data-nav="#/supervision" class="${E.vue === "supervision" ? "on" : ""}">Télétransmission</a>
   <a href="#/adressage" data-nav="#/adressage" class="${E.vue === "adressage" ? "on" : ""}">Adressage automatique</a></nav>`;
}
function rubanVariables(action, exportable=false) {
  return `<div class="v29-ruban" aria-label="Ruban : variables et adressage">
    <div class="v29-ruban-tabs"><b>Général</b><span>Affichage</span><span>Outils</span><span>Variables</span></div>
    <div class="v29-ruban-commands">
      <div class="v29-group"><button type="button" class="v29-action" id="v29-apercu" title="Calcul de prévisualisation sans écriture"><strong aria-hidden="true">${V31.icon("spark", 14)}</strong> Proposer l'adressage</button><button type="button" class="v29-action" id="v29-controle"><strong aria-hidden="true">${V31.icon("check", 14)}</strong> Contrôler</button><small>Ingénierie</small></div>
      ${exportable ? `<div class="v29-group"><button type="button" class="v29-action" id="v29-export"><strong>⇩</strong> Exporter Excel</button><small>Livrables non qualifiés</small></div>` : ""}
      <div class="v29-group"><span class="v29-ruban-hint">Aucune proposition n'est appliquée sans confirmation.</span><small>Sécurité</small></div>
    </div>
  </div>`;
}
function bEtatVariable(etat) {
  const cls=ETAT_ADR[etat]||"b-n";
  return `<span class="badge ${cls}">${esc(etat || "non résolue")}</span>`;
}
function etatsVariable(lignes) {
  const types=["validée", "à valider", "proposée", "non résolue", "en conflit"];
  // Lot O11 (V2) : compteur nul masqué, sauf le compteur de référence « validée » (0 / N reste une information).
  return `<div class="v29-etats">${types.filter(k=>k==="validée"||lignes.some(x=>x.etat_adressage===k)).map(k=>`<button type="button" class="v29-etat" data-vstat="${esc(k)}"><span>${esc(k)}</span><b>${lignes.filter(x=>x.etat_adressage===k).length}</b></button>`).join("")}</div>`;
}
function largeurVueVariable(v) { return `${esc(v.type||"—")}${v.largeur ? ` (${esc(v.largeur)})` : ""}`; }
function filtrerTableV29(prefix, lignes) {
  const recherche=(E[prefix+'Recherche']||'').toLocaleLowerCase('fr');
  const etat=E[prefix+'Statut']||'';
  const famille=E[prefix+'Famille']||'';
  const equip=E[prefix+'Equip']||'';
  let nb=0;
  document.querySelectorAll('.v29-data-row').forEach(tr=>{
    const v=lignes[Number(tr.dataset.vid)];
    const oui=(!etat||v.etat_adressage===etat)&&(!famille||v.famille===famille)&&
      (!equip||(v.repere||v.ident_eq)===equip)&&
      (!recherche||[v.nom,v.famille,v.repere,v.libelle,v.adresse,v.adresse_proposee,
        v.adresse_protocole_proposee,v.information].some(x=>String(x||'').toLocaleLowerCase('fr').includes(recherche)));
    tr.hidden=!oui;
    if(oui)nb++;
  });
  const compte=$('#v29-visible'); if(compte)compte.textContent=`${nb} ligne(s) affichée(s)`;
  const vider=$('#v29-empty'); if(vider)vider.hidden=nb>0;
  document.querySelectorAll('[data-vstat]').forEach(b=>b.classList.toggle('on',!!etat&&b.dataset.vstat===etat));
}
function brancherFiltresV29(prefix,lignes,refresh) {
  const input=$('#v29-search');
  if(input)input.oninput=e=>{E[prefix+'Recherche']=e.target.value;filtrerTableV29(prefix,lignes);};
  for(const [id,key] of [['v29-family','Famille'],['v29-equip','Equip']]) {
    const sel=$('#'+id);
    if(sel)sel.onchange=e=>{E[prefix+key]=e.target.value;filtrerTableV29(prefix,lignes);};
  }
  document.querySelectorAll('[data-vstat]').forEach(b=>b.onclick=()=>{
    E[prefix+'Statut']=E[prefix+'Statut']===b.dataset.vstat?'':b.dataset.vstat;
    filtrerTableV29(prefix,lignes);
  });
  if($('#v29-reset'))$('#v29-reset').onclick=()=>{
    E[prefix+'Recherche']='';E[prefix+'Statut']='';E[prefix+'Famille']='';E[prefix+'Equip']='';refresh();
  };
  filtrerTableV29(prefix,lignes);
}
function filtresV29(prefix,lignes) {
  const familles=[...new Set(lignes.map(v=>v.famille).filter(Boolean))].sort();
  const equips=[...new Set(lignes.map(v=>v.repere||v.ident_eq).filter(Boolean))].sort();
  const opts=(arr,val)=>arr.map(x=>`<option value="${esc(x)}" ${val===x?'selected':''}>${esc(x)}</option>`).join('');
  return `<div class="v29-filtres">
    <label>Rechercher<input id="v29-search" type="search" autocomplete="off" value="${esc(E[prefix+'Recherche']||'')}" placeholder="Nom, variable, adresse, équipement…"></label>
    <label>Famille<select id="v29-family"><option value="">Toutes</option>${opts(familles,E[prefix+'Famille'])}</select></label>
    <label>Équipement<select id="v29-equip"><option value="">Tous</option>${opts(equips,E[prefix+'Equip'])}</select></label>
    <button type="button" id="v29-reset">Effacer les filtres</button></div>`;
}
function vueVariables() {
  const d=E.detailEtape,neuf=d.mode==='Neuf',lignes=d.lignes||[], prefix='var';
  const selected = Number.isInteger(E.varSel) && E.varSel >= 0 && E.varSel < lignes.length ? E.varSel : 0;
  E.varSel=selected;
  const v=lignes[selected];
  const ouvrir=E.varDetail!==false;
  const details=v && ouvrir ? `<aside class="v29-detail" aria-label="Détail de la variable">
    <div class="v29-detail-head"><h2>Détail de la variable</h2><button id="v29-close" aria-label="Replier le détail">×</button></div>
    <div class="v29-detail-inner"><p class="mono v29-strong">${esc(v.nom)}</p><p>${bEtatVariable(v.etat_adressage)}</p>
    <dl><dt>Équipement</dt><dd>${esc(v.repere||'—')}</dd><dt>Famille</dt><dd>${esc(v.famille||'—')}</dd>
    <dt>Type / largeur</dt><dd>${largeurVueVariable(v)}</dd>
    <dt>Adresse actuelle</dt><dd class="mono">${esc(v.adresse||'—')}</dd>
    <dt>Adresse proposée</dt><dd class="mono">${esc(v.adresse_proposee||'—')}</dd>
    <dt>Origine de l'adresse</dt><dd>${esc(v.origine_adressage||v.origine||'—')}</dd>
    <dt>Règle</dt><dd>${esc(v.regle||'—')}</dd><dt>Motif</dt><dd>${esc(v.motif||'—')}</dd>
    <dt>Source E/S (lecture seule)</dt><dd>${esc(v.source_es||'Aucune source E/S directe')}</dd>
    <dt>Voie physique</dt><dd>${esc(v.source_es?(v.voie_es||'voie non placée — étape Matériel'):'Sans objet')}</dd>
    <dt>Validation</dt><dd>${esc(v.validee_le||'Non validée')} ${v.validee_par?`par ${esc(v.validee_par)}`:''}</dd></dl>
    <div class="v29-detail-buttons">${neuf?'<button id="v29-edit-var">Contrôler / Éditer</button>':''}
    ${v.ident_eq?'<button id="v29-open-eq">Ouvrir la fiche équipement</button>':''}</div></div>
  </aside>`:'';
  $("#vue").innerHTML=`<section class="contenu v29-page">${rubanVariables('variables',true)}
    ${ongletsVariables()}<div class="v29-title"><div><h1>Table d'échange</h1><p>${esc(d.note)}</p></div>
    <button id="v29-toggle-detail" aria-expanded="${ouvrir}">${ouvrir?'Masquer':'Afficher'} le détail</button></div>
    ${!neuf?'<div class="avert">Projet existant : adresses historiques en lecture seule. Disponibilité non vérifiée tant qu’elle n’est pas attestée.</div>':''}
    ${etatsVariable(lignes)}${filtresV29(prefix,lignes)}
    <div class="v29-layout ${ouvrir?'with-detail':''}"><div class="bloc v29-tablebox">
    <div class="v29-tablehead"><h2>Variables et adresses d'échange</h2><span id="v29-visible"></span></div>
    <div class="v29-table-scroll"><table class="v29-table"><thead><tr><th>Variable</th><th>Famille</th><th>Type / largeur</th><th>Adresse actuelle</th><th>Adresse proposée</th><th>Origine</th><th>Règle</th><th>État</th></tr></thead><tbody>
    ${lignes.map((x,i)=>`<tr class="v29-data-row ${selected===i&&ouvrir?'v29-sel':''}" data-vid="${i}" tabindex="0" aria-label="Ouvrir ${esc(x.nom)}">
     <td class="mono">${esc(x.nom)}</td><td>${esc(x.famille||'—')}</td><td>${largeurVueVariable(x)}</td>
     <td class="mono">${esc(x.adresse||'—')}</td><td class="mono">${esc(x.adresse_proposee||'—')}</td>
     <td>${esc(x.origine_adressage||x.origine||'—')}</td><td title="${esc(x.regle||x.motif||'')}">${esc(x.regle||x.motif||'—')}</td>
     <td>${bEtatVariable(x.etat_adressage)}</td></tr>`).join('')}
    </tbody></table></div><div class="vide-bloc" id="v29-empty" hidden>Aucune ligne pour ces filtres.</div></div>${details}</div>
    <p class="note">Une E/S physique (ET/ST/EA/SA) n'est jamais une ligne de télétransmission : son nom et sa voie ne sont consultables que dans la source de la variable. Les adresses proposées ne sont pas appliquées.</p>
    <p class="note">Export Control Expert / XSY : non qualifié en environnement industriel.</p></section>`;
  $('#v29-toggle-detail').onclick=()=>{E.varDetail=!ouvrir;vueVariables();};
  if($('#v29-close'))$('#v29-close').onclick=()=>{E.varDetail=false;vueVariables();};
  brancherFiltresV29(prefix,lignes,vueVariables);
  document.querySelectorAll('.v29-data-row').forEach(tr=>{
    const select=()=>{E.varSel=Number(tr.dataset.vid);E.varDetail=true;vueVariables();};
    tr.onclick=select;tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}}
  });
  $('#v29-apercu').onclick=()=>naviguer('#/adressage');
  $('#v29-controle').onclick=()=>naviguer('#/recette');
  $('#v29-export').onclick=()=>telecharger('variables');
  if($('#v29-open-eq'))$('#v29-open-eq').onclick=()=>allerOuvrage({nature:'eq',valeur:v.ident_eq});
  if($('#v29-edit-var'))$('#v29-edit-var').onclick=()=>editerVariableV29(v);
  piedEtape();
}
function editerVariableV29(v) {
  const m=ouvrirModale(`<div class="boite-tete"><h2>Contrôler ${esc(v.nom)}</h2></div><div class="boite-corps"><div class="champs">
    <label>Adresse table d'échange</label><input id="v-adr" value="${esc(v.adresse)}" placeholder="%MW...">
    <label>Commentaire</label><input id="v-com" value="${esc(v.commentaire)}">
    <label>Libellé TOPKAPI</label><input id="v-lib" value="${esc(v.libelle)}"></div>
    <p class="note">L'adresse proposée dans l'aperçu n'est pas appliquée automatiquement. Une adresse validée ne change qu'après confirmation.</p>
    <div class="erreur-form" id="m-err"></div></div><div class="boite-pied"><button data-fermer>Annuler</button>
    <button id="v-save">Enregistrer</button><button class="prim" id="v-valid">Valider l'adresse</button></div>`);
  const refresh=async()=>{fermerModale();E.detailEtape=await api('/api/variables');vueVariables();};
  m.querySelector('#v-save').onclick=async()=>{try{
    const adresse=m.querySelector('#v-adr').value;
    if(adresse!==v.adresse){
      if(v.validee&&!window.confirm('Cette adresse est validée. Retirer sa validation et la modifier ?'))return;
      await api('/api/variables/action',{action:'adresse',ident_eq:v.ident_eq,cle:v.cle,adresse,confirmer_changement:v.validee});
    }
    await api('/api/variables/action',{action:'textes',ident_eq:v.ident_eq,cle:v.cle,
      commentaire:m.querySelector('#v-com').value,libelle:m.querySelector('#v-lib').value});
    await refresh();
  }catch(e){m.querySelector('#m-err').textContent=e.message;}};
  m.querySelector('#v-valid').onclick=async()=>{try{
    if(m.querySelector('#v-adr').value!==v.adresse){m.querySelector('#m-err').textContent='Enregistrez d’abord les modifications.';return;}
    const r=await api('/api/variables/action',{action:'valider',paires:[{ident_eq:v.ident_eq,cle:v.cle}]});
    if(r.refus.length){m.querySelector('#m-err').textContent=r.refus.join(' | ');return;}
    await refresh();
  }catch(e){m.querySelector('#m-err').textContent=e.message;}};
}
function vueSupervision() {
  const d=E.detailEtape,lignes=d.lignes||[],prefix='tel';
  const selected=Number.isInteger(E.telSel)&&E.telSel>=0&&E.telSel<lignes.length?E.telSel:0;
  E.telSel=selected;
  const v=lignes[selected],ouvrir=E.telDetail===true;   // lot O11 : détail fermé par défaut, ouvert à la sélection d'une ligne
  const details=v&&ouvrir?`<aside class="v29-detail" aria-label="Détail du point">
    <div class="v29-detail-head"><h2>Détail de la télétransmission</h2><button id="v29-close" aria-label="Replier le détail">×</button></div>
    <div class="v29-detail-inner"><p class="mono v29-strong">${esc(v.identifiant_point||v.nom)}</p>
    <p>${bEtatVariable(v.etat_adressage)}</p><dl><dt>Équipement</dt><dd>${esc(v.repere||'—')}</dd>
    <dt>Variable source</dt><dd class="mono">${esc(v.variable_source||v.nom)}</dd>
    <dt>Adresse de la source</dt><dd class="mono">${esc(v.adresse||'—')}</dd>
    <dt>Adresse protocolaire actuelle</dt><dd>${esc(v.adresse_protocole_actuelle||'—')}</dd>
    <dt>Adresse protocolaire proposée</dt><dd>${esc(v.adresse_protocole_proposee||'—')}</dd>
    <dt>Correspondance TR ↔ RTR</dt><dd>${esc(v.correspondance||'Sans objet / à vérifier')}</dd>
    <dt>Origine</dt><dd>${esc(v.origine_adressage||'—')}</dd>
    <dt>Règle</dt><dd>${esc(v.regle||'—')}</dd><dt>Motif</dt><dd>${esc(v.motif||'—')}</dd>
    <dt>Validation</dt><dd>${esc(v.validee_le||'Non renseignée')} ${v.validee_par?`par ${esc(v.validee_par)}`:''}</dd></dl>
    <div class="v29-detail-buttons">${v.ident_eq?'<button id="v29-open-eq">Ouvrir la fiche équipement</button>':''}</div></div></aside>`:'';
  $('#vue').innerHTML=`<section class="contenu v29-page">${rubanVariables('supervision',false)}${ongletsVariables()}
    <div class="v29-title"><div><h1>Télétransmission</h1><p>${esc(d.note)}</p></div>
    <button id="v29-toggle-detail" aria-expanded="${ouvrir}">${ouvrir?'Masquer':'Afficher'} le détail</button></div>
    <div class="avert">${esc(d.statut||'À rapprocher')} — Aucun format S4W-Tools ou TOPKAPI 6.3 n'est industriellement qualifié.</div>
    ${etatsVariable(lignes)}${filtresV29(prefix,lignes)}
    <div class="v29-layout ${ouvrir?'with-detail':''}"><div class="bloc v29-tablebox">
    <div class="v29-tablehead"><h2>Points et correspondances</h2><span id="v29-visible"></span></div>
    <div class="v29-table-scroll"><table class="v29-table"><thead><tr><th>Point</th><th>Famille</th><th>Variable source</th><th>Adresse source</th><th>Protocole (actuelle)</th><th>Protocole (proposée)</th><th>TR ↔ RTR</th><th>État</th></tr></thead><tbody>
    ${lignes.map((x,i)=>`<tr class="v29-data-row ${selected===i&&ouvrir?'v29-sel':''}" data-vid="${i}" tabindex="0" aria-label="Voir le point ${esc(x.nom)}">
    <td class="mono">${esc(x.identifiant_point||x.nom)}</td><td>${esc(x.famille)}</td>
    <td class="mono">${esc(x.variable_source||'—')}</td><td class="mono">${esc(x.adresse||'—')}</td>
    <td>${esc(x.adresse_protocole_actuelle||'—')}</td><td>${esc(x.adresse_protocole_proposee||'—')}</td>
    <td class="mono">${esc(x.correspondance||'—')}</td><td>${bEtatVariable(x.etat_adressage)}</td></tr>`).join('')}
    </tbody></table></div><div class="vide-bloc" id="v29-empty" hidden>Aucun point pour ces filtres.</div></div>${details}</div>
    <p class="note">Le point de télétransmission et son adresse protocolaire sont distincts de la variable source ; aucune adresse n'est inventée lorsque la convention est inconnue.</p></section>`;
  $('#v29-toggle-detail').onclick=()=>{E.telDetail=!ouvrir;vueSupervision();};
  if($('#v29-close'))$('#v29-close').onclick=()=>{E.telDetail=false;vueSupervision();};
  brancherFiltresV29(prefix,lignes,vueSupervision);
  Composants.colonnesVides(document.querySelector('#vue .v29-table'));   // lot O11 (V2) : colonnes entièrement vides masquées
  document.querySelectorAll('.v29-data-row').forEach(tr=>{
    const select=()=>{E.telSel=Number(tr.dataset.vid);E.telDetail=true;vueSupervision();};
    tr.onclick=select;tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}};
  });
  $('#v29-apercu').onclick=()=>naviguer('#/adressage');
  $('#v29-controle').onclick=()=>naviguer('#/recette');
  if($('#v29-open-eq'))$('#v29-open-eq').onclick=()=>allerOuvrage({nature:'eq',valeur:v.ident_eq});
  piedEtape();
}

const ROUTE_ETAPE = {"Ouvrage": "#/inventaire", "Équipements": "#/inventaire", "Liste des E/S et matériel": "#/materiel", "Variables": "#/variables"};
/* Recette et livrables (retour du 16/11, 16 h 32 : page « luxueuse et de très grande qualité »).
   En tête : l'état de la livraison en une phrase et le dossier complet. Puis les livrables, groupés par
   destination (Automate, Télégestion SOFREL, Supervision / IHM, Documents), chacun avec ses formats, son état
   (prêt, non qualifié, à régler, non disponible) et la raison quand il n'est pas prêt — mêmes conditions que
   l'export côté serveur. Un format qu'OGIAS ne sait pas produire est nommé, jamais simulé. Les contrôles
   viennent ensuite, repliés quand rien ne bloque. */
const LIVRABLES = [
  {groupe: "automate", titre: "Automate", icone: "cpu", sous: "Fichiers à importer dans Control Expert", cartes: [
    {titre: "Liste des entrées / sorties", texte: "Au format automate : variables d'E/S, voies de réserve comprises.", formats: [["XSY", "es_xsy"], ["TXT", "es_txt"]], qualif: true},
    {titre: "Table de télétransmission", texte: "Table d'échange au format automate (mots %MW), prête à importer.", formats: [["XSY", "xsy"]], qualif: true}]},
  {groupe: "sofrel", titre: "Télégestion SOFREL", icone: "bolt", sous: "Poste de télégestion", cartes: [
    {titre: "Liste des entrées / sorties SOFREL", texte: "Au format d'import SOFREL.", formats: [], sofrel: true}]},
  {groupe: "supervision", titre: "Supervision / IHM", icone: "pie", sous: "Fichiers à importer dans la supervision", cartes: [
    {titre: "Table de télétransmission TOPKAPI", texte: "Fichiers d'import des variables TOPKAPI, avec le compte rendu des points exclus.", formats: [["ZIP", "topkapi"]], qualif: true},
    {titre: "Table de télétransmission IHM Vijeo", texte: "Variables pour Vijeo Designer.", formats: [], indispo: "Format d'import Vijeo Designer pas encore décrit dans OGIAS : fournissez un export de référence pour le reproduire à l'identique."}]},
  {groupe: "documents", titre: "Documents", icone: "clipboard", sous: "Formats d'études, pour les échanges avec les autres entreprises", cartes: [
    {titre: "Liste des entrées / sorties", texte: "Architecture des racks, une feuille par carte, colonne de validation SAT.", formats: [["XLSX", "es_cartes"]], second: ["Tableau de travail (une ligne par E/S)", "liste_es"]},
    {titre: "Table de télétransmission", texte: "Repère, famille, adresse, registre Modbus, alarme et priorité, libellés automate et TOPKAPI.", formats: [["XLSX", "tele_etudes"]]},
    {titre: "Table des variables", texte: "Toutes les variables, leurs adresses et leurs anomalies ; projet existant : table de correspondance avec l'existant.", formats: [["XLSX", "variables"]]},
    {titre: "Cartes d'E/S", texte: "Un onglet par carte, une ligne par voie, voies libres en réserve ; colonne de validation à remplir à la recette.", formats: [["XLSX", "cartes"]]},
    {titre: "Nomenclature", texte: "Configuration matérielle : références, quantités et rôles, à confirmer à la commande.", formats: [["XLSX", "nomenclature"]]}]}];
/* Livrables à partir des modèles de l'utilisateur (lot 1, 19/11) : chaque modèle de la bibliothèque, rempli pour
   l'ouvrage ouvert. Un modèle à corriger est montré avec sa raison, jamais généré. */
/* Cahier de recette entrées-sorties et matériel automatismes, FAT et SAT (lot 3, 19/11 ; renommé et exporté en Word
   et PDF au lot O9) : vérification des E/S et du matériel DÉCLARÉS, jamais un test fonctionnel (le cahier de test issu
   de l'analyse fonctionnelle est hors périmètre). Édition (Word, PDF, classeur de report), report des résultats saisis
   (aperçu puis confirmation), avancement. Un résultat n'est jamais déduit par OGIAS ; une adresse changée depuis
   l'essai remet le point « à refaire ». */
const LIEU_RECETTE = {FAT: "recette en usine", SAT: "recette sur site"};
async function blocEssaisRecette() {
  const zone = $("#rc-essais"); if (!zone) return;
  let d; try { d = await api("/api/essais"); } catch (e) { zone.innerHTML = `<div class="vide-bloc">${esc(e.message)}</div>`; return; }
  if (!document.body.contains(zone)) return;
  const carte = (n, e) => { const c = e.compte, faits = c.Conforme + c["Non conforme"] + c["Sans objet"], vide = e.total ? "" : "disabled title=\"Aucun point à vérifier\"";
    return `<div class="rc-essai" data-essai="${n}"><div class="rc-essai-tete"><h3>${n} · ${LIEU_RECETTE[n]}</h3><span class="aide">${esc(e.titre.split(" : ")[1] || "")}</span></div>
      <div class="rc-jauge" role="meter" aria-label="Points vérifiés ${n}" aria-valuemin="0" aria-valuemax="${e.total}" aria-valuenow="${faits}"><span class="rc-jauge-barre"><i style="width:${e.total ? Math.round(faits / e.total * 100) : 0}%"></i></span><b>${faits}</b><span>/ ${e.total} vérifiés</span></div>
      <p class="rc-essai-compte">${[[c.Conforme, "b-ok", "conforme(s)"], [c["Non conforme"], "b-err", "non conforme(s)"], [c["Sans objet"], "b-n", "sans objet"], [c["à faire"], "b-n", "à faire"], [c["à refaire"], "b-al", "à refaire"]]
        .filter(([v]) => v > 0).map(([v, cl, t]) => `<span class="badge ${cl}">${v} ${t}</span>`).join(" ")}</p>
      ${blocReferencesEssais(n, e.references || [])}
      ${e.a_voir.length ? `<ul class="rc-essai-liste">${e.a_voir.slice(0, 8).map(x => `<li><span class="mono">${esc(x.nom)}</span> · ${esc(x.etat)}${x.remarque ? ` — ${esc(x.remarque)}` : ""}${x.visa ? ` <span class="aide">(${esc(x.visa)}${x.date ? `, ${esc(x.date)}` : ""})</span>` : ""}</li>`).join("")}${e.a_voir.length > 8 ? `<li class="aide">… et ${e.a_voir.length - 8} autre(s), dans le cahier.</li>` : ""}</ul>` : ""}
      ${n === "FAT" ? reglageRegroupement(rec) : blocMaterielSite(rec)}
      <div class="boutons-ligne"><button type="button" data-cahier-recette="${n}" data-format="docx" ${vide}>Cahier de recette (Word)</button><button type="button" data-cahier-recette="${n}" data-format="pdf" ${vide}>Cahier de recette (PDF)</button></div>
      <div class="boutons-ligne"><button type="button" data-essai-cahier="${n}" ${vide} title="Classeur à remplir puis à reporter dans OGIAS : mêmes points, mêmes identifiants d'essai">Classeur de report (Excel)</button><button type="button" data-essai-reporter="${n}" ${e.total ? "" : "disabled"}>Reporter un cahier rempli…</button></div></div>`; };
  const rec = d.recette || {regroupement_fat: "equipement", regroupements: {}, materiel_site: []};
  zone.innerHTML = `<div class="rc-groupe-tete"><span class="rc-icone">${V31.icon("clipboard", 16)}</span><h2>Cahier de recette entrées-sorties et matériel automatismes</h2><p>Vérification des E/S et du matériel automatismes déclarés, en usine (FAT) puis sur site (SAT). Ce n'est pas un test fonctionnel : le cahier de test issu de l'analyse fonctionnelle est hors périmètre. OGIAS ne déduit aucun résultat.</p>
      <button type="button" class="rc-perso" id="rc-personnaliser" title="Logo, entreprise, client, couleur et pied de page du cahier Word et PDF (réglages de ce poste)">Personnaliser (logo, nom)…</button></div>
    <div class="rc-essais-grille">${carte("FAT", d.FAT)}${carte("SAT", d.SAT)}</div>`;
  zone.querySelectorAll("[data-cahier-recette]").forEach(b => b.onclick = () => telecharger(`cahier_recette_${b.dataset.cahierRecette.toLowerCase()}_${b.dataset.format}`));
  zone.querySelectorAll("[data-essai-cahier]").forEach(b => b.onclick = () => telecharger("essais_" + b.dataset.essaiCahier.toLowerCase()));
  zone.querySelectorAll("[data-essai-reporter]").forEach(b => b.onclick = () => modaleReporterEssais(b.dataset.essaiReporter));
  zone.querySelectorAll("[data-essai-rapport]").forEach(b => b.onclick = () => telecharger(`rapport_essais&generation=${encodeURIComponent(b.dataset.essaiRapport)}&retour=${encodeURIComponent(b.dataset.retour)}`));
  $("#rc-personnaliser").onclick = modalePersonnalisation;
  const regroupement = zone.querySelector("#rc-regroupement");
  if (regroupement) regroupement.onchange = async () => {
    try { await api("/api/recette/action", {action: "regroupement", valeur: regroupement.value});
      toast(`Cahier FAT : entrées-sorties regroupées ${regroupement.value === "carte" ? "par carte puis par voie" : "par équipement"} (Word, PDF et classeur).`); }
    catch (e) { toast(e.message, true); blocEssaisRecette(); }
  };
  const site = zone.querySelector("#rc-materiel-site");
  if (site) site.onclick = () => modaleMaterielSite(rec);
}
/* Lot O10 : regroupement des E/S du cahier FAT (par équipement, ou par carte puis par voie : ordre de câblage). Même
   choix pour le Word, le PDF et le classeur ; les identifiants d'essai et la comparaison à la référence ne changent pas. */
function reglageRegroupement(rec) {
  const options = Object.entries(rec.regroupements || {equipement: "par équipement", carte: "par carte puis par voie"});
  return `<div class="rc-reglage"><label for="rc-regroupement">Regrouper par</label><select id="rc-regroupement">${options.map(([v]) =>
    `<option value="${esc(v)}" ${v === rec.regroupement_fat ? "selected" : ""}>${v === "carte" ? "carte et voie (ordre de câblage)" : "équipement"}</option>`).join("")}</select>
    <span class="aide">Word, PDF et classeur ; mêmes identifiants d'essai.</span></div>`;
}
/* Lot O10 : matériel propre au site (armoire, télégestion, équipements absents du catalogue OGIAS), repris dans le
   cahier SAT. Saisi par l'opérateur, enregistré avec l'ouvrage, annulable (Ctrl+Z). */
function blocMaterielSite(rec) {
  const n = (rec.materiel_site || []).length;
  return `<div class="rc-reglage"><span>Matériel propre au site : <b>${n ? `${n} ligne(s)` : "aucun"}</b></span>
    <button type="button" id="rc-materiel-site">${n ? "Modifier le matériel du site…" : "Saisir le matériel du site…"}</button></div>`;
}
function modaleMaterielSite(rec) {
  const L = rec.limites_site || {designation: 120, repere: 40, reference: 80, observation: 200, lignes: 200, quantite: 9999};
  let lignes = (rec.materiel_site || []).map(x => ({...x}));
  const vide = () => ({designation: "", repere: "", reference: "", quantite: 1, observation: ""});
  const m = ouvrirModale(`<div class="boite-tete"><h2>Matériel propre au site</h2><p>Armoire, télégestion, alimentation secourue, équipements absents du catalogue OGIAS : repris dans le cahier de recette SAT (Word, PDF et classeur), à cocher C / NC sur site. Rien n'en est déduit.</p></div>
    <div class="boite-corps"><div class="ms-defile"><table class="ms-table" data-o-tableau="sans-selection"><caption class="aide">Cliquez dans une cellule pour la modifier. La désignation est obligatoire ; la quantité vaut 1 si elle est vide.</caption>
      <thead><tr><th scope="col">N°</th><th scope="col">Désignation *</th><th scope="col">Repère</th><th scope="col">Fabricant / référence</th><th scope="col">Qté</th><th scope="col">Observation</th><th scope="col"><span class="aide">Retirer</span></th></tr></thead><tbody id="ms-corps"></tbody></table></div>
      <div class="boutons-ligne"><button type="button" id="ms-ajouter">Ajouter une ligne</button><button type="button" id="ms-vider" ${lignes.length ? "" : "disabled"}>Vider le tableau…</button></div>
      <div id="ms-confirmation"></div><div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok">Enregistrer</button></div>`, true);
  const corps = m.querySelector("#ms-corps"), err = m.querySelector("#m-err");
  const champ = (i, k, x, attrs = "") => `<input class="ms-cel${k === "repere" ? " mono" : ""}" data-i="${i}" data-k="${k}" value="${esc(x[k] ?? "")}" ${attrs} aria-label="${esc({designation: "Désignation", repere: "Repère", reference: "Fabricant / référence", quantite: "Quantité", observation: "Observation"}[k])} ligne ${i + 1}">`;
  const dessiner = () => {
    corps.innerHTML = lignes.map((x, i) => `<tr><td class="num">${i + 1}</td><td>${champ(i, "designation", x, `maxlength="${L.designation}"`)}</td>
      <td>${champ(i, "repere", x, `maxlength="${L.repere}"`)}</td><td>${champ(i, "reference", x, `maxlength="${L.reference}"`)}</td>
      <td>${champ(i, "quantite", x, `type="number" min="1" max="${L.quantite}" step="1"`)}</td><td>${champ(i, "observation", x, `maxlength="${L.observation}"`)}</td>
      <td><button type="button" class="lien" data-ms-retirer="${i}" aria-label="Retirer la ligne ${i + 1}">Retirer</button></td></tr>`).join("")
      || '<tr><td colspan="7" class="vide">Aucun matériel propre au site. « Ajouter une ligne » pour commencer.</td></tr>';
    corps.querySelectorAll(".ms-cel").forEach(c => c.oninput = () => { lignes[+c.dataset.i][c.dataset.k] = c.value; });
    corps.querySelectorAll("[data-ms-retirer]").forEach(b => b.onclick = () => { lignes.splice(+b.dataset.msRetirer, 1); dessiner(); });
    m.querySelector("#ms-vider").disabled = !lignes.length && !(rec.materiel_site || []).length;
  };
  m.querySelector("#ms-ajouter").onclick = () => {
    if (lignes.length >= L.lignes) { err.textContent = `${L.lignes} lignes au plus.`; return; }
    lignes.push(vide()); dessiner(); corps.querySelector(`[data-i="${lignes.length - 1}"][data-k="designation"]`)?.focus();
  };
  m.querySelector("#ms-vider").onclick = () => {
    const zone = m.querySelector("#ms-confirmation");
    zone.innerHTML = `<div class="avert"><p>Retirer toutes les lignes du matériel propre au site de cet ouvrage ? Annulable ensuite par Ctrl+Z.</p>
      <div class="boutons-ligne"><button type="button" id="ms-vider-non">Garder</button><button type="button" class="prim" id="ms-vider-oui">Vider le tableau</button></div></div>`;
    zone.querySelector("#ms-vider-non").onclick = () => { zone.innerHTML = ""; };
    zone.querySelector("#ms-vider-oui").onclick = async () => {
      try { await api("/api/recette/action", {action: "vider_materiel_site", confirmer: true}); fermerModale(); toast("Matériel propre au site vidé."); blocEssaisRecette(); }
      catch (e) { err.textContent = e.message; }
    };
    zone.querySelector("#ms-vider-oui").focus();
  };
  m.querySelector("#m-ok").onclick = async () => {
    err.textContent = "";
    try { const r = await api("/api/recette/action", {action: "materiel_site", lignes});
      fermerModale(); toast(`Matériel propre au site enregistré : ${r.materiel_site.length} ligne(s), repris dans le cahier SAT.`); blocEssaisRecette(); }
    catch (e) { err.textContent = e.message; }
  };
  if (!lignes.length) lignes.push(vide());
  dessiner();
}
/* Lot O9 : personnalisation du cahier de recette (logo, entreprise, client, couleur, pied de page). Réglages du
   poste, rangés avec ses données ; le logo est contrôlé et réécrit en PNG par le serveur, jamais envoyé ailleurs. */
async function modalePersonnalisation() {
  let d; try { d = await api("/api/personnalisation"); } catch (e) { return toast(e.message, true); }
  const L = d.limites;
  const o = d.ouvrage;
  const source = !o ? "" : o.source === "client"
    ? `<div class="pc-source" id="pc-source"><p><b>Cet ouvrage prend la fiche de son client</b> « ${esc(o.client || o.referentiel_nom)} » (référentiel « ${esc(o.referentiel_nom)} », fiche v${esc(o.version)}) : logo, couleur et pied de page. Seule l'entreprise ci-dessous vient du poste.</p>
        <button type="button" id="pc-fiche">Modifier la fiche du client…</button></div>`
    : `<div class="pc-source" id="pc-source"><p><b>Cet ouvrage prend les réglages du poste</b>${o.fiche_possible ? ` : son client (référentiel « ${esc(o.referentiel_nom)} ») n'a pas encore de fiche.` : " (ouvrage de l'Atelier, sans client)."}</p>
        ${o.fiche_possible ? '<button type="button" id="pc-fiche">Créer la fiche du client (logo chargé une seule fois)…</button>' : ""}</div>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Personnaliser le cahier de recette</h2><p>Page de garde et en-tête du cahier Word et PDF. Le logo, la couleur et le pied de page appartiennent au client : ils se règlent une fois dans la fiche du client (Référentiel › Gérer les référentiels). Les réglages ci-dessous sont ceux du poste : entreprise, et repli pour un ouvrage sans fiche client. Rien n'est envoyé ailleurs.</p></div>
    ${source ? `<div class="boite-corps pc-source-corps">${source}</div>` : ""}
    <div class="boite-corps std-formulaire pc-corps"><div class="pc-champs">
      <label for="pc-entreprise">Entreprise</label><input id="pc-entreprise" maxlength="${L.entreprise}" value="${esc(d.entreprise)}" placeholder="Ex. votre société">
      <label for="pc-client">Client</label><input id="pc-client" maxlength="${L.client}" value="${esc(d.client)}" placeholder="Ex. maître d'ouvrage">
      <label for="pc-couleur">Couleur d'accent</label><input type="color" id="pc-couleur" value="${esc(d.couleur)}">
      <label for="pc-pied">Pied de page</label><input id="pc-pied" maxlength="${L.pied}" value="${esc(d.pied)}" placeholder="Vide : titre et référence du cahier">
      <label for="pc-fichier">Logo (PNG ou JPEG, ${L.logo_ko % 1024 ? L.logo_ko + " Ko" : L.logo_ko / 1024 + " Mo"} au plus, ${L.cote_min} à ${L.cote_max} pixels de côté)</label>
      <div class="boutons-ligne"><input type="file" id="pc-fichier" accept=".png,.jpg,.jpeg,image/png,image/jpeg"><button type="button" id="pc-retirer" ${d.logo ? "" : "disabled"}>Retirer le logo</button></div>
      <div class="erreur-form" id="pc-err" role="alert"></div></div>
      <figure class="pc-apercu" id="pc-apercu" aria-label="Aperçu de la page de garde"></figure></div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button><button type="button" class="prim" id="pc-ok">Enregistrer</button></div>`, true);
  const err = m.querySelector("#pc-err"), val = id => m.querySelector(id).value;
  const apercu = () => { m.querySelector("#pc-apercu").innerHTML = `<div class="pc-page" style="--pc-accent:${esc(val("#pc-couleur"))}">
      ${d.logo_apercu ? `<img src="${d.logo_apercu}" alt="Logo enregistré">` : '<span class="pc-sans-logo">Sans logo</span>'}
      <b class="pc-ent">${esc(val("#pc-entreprise") || "Entreprise")}</b><strong class="pc-titre">Cahier de recette entrées-sorties et matériel automatismes</strong>
      <span class="pc-sous">FAT · recette en usine</span><span class="pc-client">Client : ${esc(val("#pc-client") || "—")}</span>
      <span class="pc-pied">${esc(val("#pc-pied") || "Titre et référence du cahier")}</span></div><figcaption class="aide">Aperçu simplifié de la page de garde</figcaption>`; };
  ["#pc-entreprise", "#pc-client", "#pc-couleur", "#pc-pied"].forEach(id => m.querySelector(id).oninput = apercu);
  const fiche = m.querySelector("#pc-fiche");
  if (fiche) fiche.onclick = () => rcFicheClient({ident: o.referentiel, nom: o.referentiel_nom}, modalePersonnalisation);
  const majLogo = r => { d = {...d, ...r}; m.querySelector("#pc-retirer").disabled = !r.logo; apercu(); };
  m.querySelector("#pc-fichier").onchange = async ev => {
    err.textContent = "";
    try { const f = await lireFichier(ev.target); majLogo(await api("/api/personnalisation/action", {action: "logo", nom: f.nom, contenu: f.contenu})); toast("Logo enregistré."); }
    catch (e) { err.textContent = e.message; }
    ev.target.value = "";
  };
  m.querySelector("#pc-retirer").onclick = async () => {
    try { majLogo(await api("/api/personnalisation/action", {action: "retirer_logo"})); toast("Logo retiré."); } catch (e) { err.textContent = e.message; }
  };
  m.querySelector("#pc-ok").onclick = async () => {
    try { await api("/api/personnalisation/action", {action: "enregistrer", entreprise: val("#pc-entreprise"), client: val("#pc-client"), couleur: val("#pc-couleur"), pied: val("#pc-pied")});
      fermerModale(); toast("Personnalisation du cahier de recette enregistrée."); }
    catch (e) { err.textContent = e.message; }
  };
  apercu();
}
/* Préparation FAT (lot 6) : chaque édition d'un cahier fige un document de référence ; un cahier rendu est comparé à
   SA référence initiale. Conformité DOCUMENTAIRE seulement : jamais une preuve de conformité fonctionnelle. */
function blocReferencesEssais(n, refs) {
  if (!refs.length) return "";
  const r = refs[0];
  const ref = r.referentiel && r.referentiel.identifiee ? `${esc(r.referentiel.nom || r.referentiel.ident)} R${String(r.referentiel.revision).padStart(4, "0")}` : "révision du référentiel non identifiable";
  return `<p class="aide rc-essai-ref">Dernière édition : ${esc((r.cree_le || "").slice(0, 16).replace("T", " "))} · ${r.essais} essai(s) · ${ref} · ouvrage indice ${esc(r.ouvrage?.indice || "")}${r.intacte ? "" : ' · <b class="std-erreur">document de référence altéré</b>'}
    ${r.dernier_retour ? ` · <button type="button" class="lien" data-essai-rapport="${esc(r.generation)}" data-retour="${r.dernier_retour}">Rapport documentaire du retour n° ${r.dernier_retour}</button>` : " · aucun retour reporté"}</p>`;
}
function apercuReferenceEssais(ref) {
  if (!ref) return "";
  if (!ref.disponible) return `<div class="avert"><b>Comparaison documentaire impossible :</b> ${esc(ref.motif)}</div>`;
  const d = ref.documentaire, s = ref.suivi;
  return `<div class="${d.conforme ? "aide" : "avert"}"><p><b>Comparaison au document de référence</b> du ${esc((ref.reference.cree_le || "").slice(0, 16).replace("T", " "))} (${ref.reference.essais} essai(s)) :
      ${d.conforme ? "aucun écart documentaire." : `${d.modifié} modifié(s), ${d.supprimé} supprimé(s), ${d.manquant} manquant(s), ${d.ajoutés} ajouté(s), ${d.doublons} en double.`}
      Suivi : ${s.renseignés} résultat(s) renseigné(s) sur ${s.total}, ${s["Non conforme"]} réserve(s).</p>
    ${ref.ecarts.length ? `<ul>${ref.ecarts.slice(0, 12).map(x => `<li><span class="mono">${esc(x.id)}</span> · ${esc(x.etat)}${x.modifications.length ? ` (${x.modifications.map(m => esc(m.champ)).join(", ")})` : ""}</li>`).join("")}</ul>` : ""}
    <p class="aide">${esc(ref.avertissement)}</p></div>`;
}
function modaleReporterEssais(nature) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Reporter le cahier ${nature} rempli</h2><p>OGIAS lit la colonne Résultat de chaque feuille et montre ce qui changera. Rien n'est enregistré avant « Confirmer » ; une cellule vide ne change rien.</p></div>
    <div class="boite-corps std-formulaire"><label for="essai-fichier">Cahier rempli (.xlsx)</label><input type="file" id="essai-fichier" accept=".xlsx,.xlsm,.ods">
     <div id="essai-apercu" aria-live="polite"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="essai-ok" disabled>Confirmer</button></div>`, true);
  let source = null;
  const zone = m.querySelector("#essai-apercu"), ok = m.querySelector("#essai-ok");
  m.querySelector("#essai-fichier").onchange = async ev => {
    ok.disabled = true; zone.textContent = "Lecture du cahier…";
    try { source = await lireFichier(ev.target);
      const r = await api("/api/essais/reporter", {nature, nom: source.nom, contenu: source.contenu});
      zone.innerHTML = `<p>${r.resultats.length} résultat(s) nouveau(x) ou modifié(s) · ${r.inchanges} inchangé(s) · ${r.vides} ligne(s) sans résultat.</p>
        ${apercuReferenceEssais(r.reference)}
        ${r.erreurs.length ? `<div class="avert"><b>À corriger dans le fichier avant de reporter :</b><ul>${r.erreurs.slice(0, 12).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
        ${r.resultats.length ? `<table><thead><tr><th>Point</th><th>Avant</th><th>Reporté</th><th>Remarque</th></tr></thead><tbody>${r.resultats.slice(0, 200).map(x => `<tr><td class="mono">${esc(x.nom)}</td><td>${esc(x.avant || "—")}</td><td><span class="badge ${x.resultat === "Conforme" ? "b-ok" : x.resultat === "Non conforme" ? "b-err" : "b-n"}">${esc(x.resultat)}</span></td><td>${esc(x.remarque || "")}</td></tr>`).join("")}</tbody></table>` : ""}`;
      ok.disabled = !!r.erreurs.length || !r.resultats.length;
      ok.textContent = r.resultats.length ? `Confirmer : reporter ${r.resultats.length} résultat(s)` : "Rien à reporter";
    } catch (e) { zone.textContent = e.message; }
  };
  ok.onclick = async () => {
    ok.disabled = true;
    try { const r = await api("/api/essais/reporter", {nature, nom: source.nom, contenu: source.contenu, confirme: true});
      fermerModale(); toast(`${r.reportes} résultat(s) reporté(s) dans le cahier ${nature}. Copie de sécurité faite avant.`); blocEssaisRecette();
    } catch (e) { zone.insertAdjacentHTML("afterbegin", `<p class="std-erreur">${esc(e.message)}</p>`); }
  };
}
/* Indices de livraison (22/11) : chaque indice livré fige une photo de l'ouvrage ; la liste des modifications
   (équipements, E/S, variables, cartes, identification) se lit ici et s'exporte en Excel. */
async function blocIndicesRecette(q) {
  const zone = $("#rc-indices"); if (!zone) return;
  let d; try { d = await api("/api/revisions" + (q || "")); } catch (e) { zone.innerHTML = `<div class="avert">${esc(e.message)}</div>`; return; }
  if (!document.body.contains(zone) || !d.ouvert) return;
  const c = d.comparaison, cats = d.categories;
  const total = c ? c.modifications.length : 0;
  /* Lot O11 (V4) : tant que la recette compte des erreurs, « Livrer » est désactivé et son motif est affiché. La
     livraison reste possible, explicitement, par « Livrer malgré tout » (diffusion provisoire, case à cocher). */
  const nbErr = (E.vue === "recette" && E.detailEtape?.erreurs) || 0;
  const motifBloque = `Livraison bloquée : ${nbErr} erreur(s) de recette à corriger d'abord (voir « Contrôles consolidés »).`;
  const bilan = c ? Object.entries(c.bilan).filter(([, b]) => b.ajouté + b.supprimé + b.modifié).map(([k, b]) =>
    `<span class="chip">${esc(cats[k])}${b.ajouté ? ` <b class="ri-aj">+${b.ajouté}</b>` : ""}${b.supprimé ? ` <b class="ri-sup">−${b.supprimé}</b>` : ""}${b.modifié ? ` <b class="ri-mod">~${b.modifié}</b>` : ""}</span>`).join(" ") : "";
  const choix = (id, val, avecEnCours) => `<select id="${id}" aria-label="${id === "ri-depuis" ? "Depuis l'indice" : "Jusqu'à"}">${avecEnCours ? `<option value="">${esc(d.revision)} (en cours)</option>` : ""}${d.indices.map(x => `<option value="${esc(x.indice)}" ${x.indice === val ? "selected" : ""}>Indice ${esc(x.indice)}</option>`).join("")}</select>`;
  zone.innerHTML = `<div class="rc-groupe-tete"><span class="rc-icone">${V31.icon("clipboard", 16)}</span><h2>Indices de livraison</h2>
      <p>Indice en cours : <b>${esc(d.revision)}</b>${d.livre ? " (livré)" : ""} · ${d.indices.length} indice(s) livré(s) · chaque indice livré fige l'ouvrage et ne change plus</p></div>
    <div class="boutons-ligne">${d.livre ? (d.suivant ? `<button id="ri-suivant">Passer à l'indice ${esc(d.suivant)}</button>` : '<span class="aide">Saisissez l\'indice suivant dans la fiche de l\'ouvrage.</span>')
      : nbErr ? `<button id="ri-livrer" disabled aria-describedby="ri-motif-bloque" title="${esc(motifBloque)}">Livrer l'indice ${esc(d.revision)}…</button>
          <span class="ri-bloque" id="ri-motif-bloque">${esc(motifBloque)}</span><button type="button" class="lien" id="ri-livrer-malgre">Livrer malgré tout (diffusion provisoire)…</button>`
      : `<button id="ri-livrer">Livrer l'indice ${esc(d.revision)}…</button>`}
      ${c ? `<button id="ri-export" ${total ? "" : "disabled"}>Liste des modifications (Excel) ↓</button>` : ""}</div>
    ${d.indices.length ? `<table data-o-tableau="sans-selection" data-o-cle="indices"><thead><tr><th>Indice</th><th>Livré le</th><th>Objet</th><th>Par</th></tr></thead><tbody>${d.indices.map(x => `<tr><td><b>${esc(x.indice)}</b></td><td>${esc(x.le.replace("T", " ").slice(0, 16))} UTC</td><td>${esc(x.motif)}</td><td>${esc(x.auteur || "—")}</td></tr>`).join("")}</tbody></table>` : '<div class="vide-bloc">Aucun indice livré : la liste des modifications commence après la première livraison.</div>'}
    ${c ? `<div class="ri-comparaison"><div class="ri-choix">Modifications depuis ${choix("ri-depuis", c.depuis, false)} jusqu'à ${choix("ri-vers", c.vers.includes("en cours") ? "" : c.vers, true)}</div>
      ${total ? `<p>${total} élément(s) modifié(s) : ${bilan}</p>
      <details class="ri-detail" ${total <= 40 ? "open" : ""}><summary>Détail des modifications</summary><table data-o-tableau="sans-selection" data-o-cle="modifications"><thead><tr><th>Catégorie</th><th>Élément</th><th>État</th><th>Champ</th><th>Indice ${esc(c.depuis)}</th><th>${esc(c.vers)}</th></tr></thead><tbody>
      ${c.modifications.slice(0, 300).map(x => (x.champs.length ? x.champs : [{libelle: "", avant: "", apres: ""}]).map((ch, i) => `<tr class="ri-${x.etat === "ajouté" ? "aj" : x.etat === "supprimé" ? "sup" : "mod"}">${i ? '<td></td><td></td><td></td>' : `<td>${esc(x.categorie_libelle)}</td><td class="mono">${esc(x.element)}</td><td>${esc(x.etat)}</td>`}<td>${esc(ch.libelle)}</td><td class="mono">${esc(ch.avant)}</td><td class="mono">${esc(ch.apres)}</td></tr>`).join("")).join("")}</tbody></table>${total > 300 ? '<p class="aide">Affichage limité aux 300 premiers éléments : la liste complète est dans le fichier Excel.</p>' : ""}</details>`
      : '<p class="aide">Aucune modification entre ces deux états.</p>'}</div>` : ""}`;
  const livrer = malgre => {
    const m = ouvrirModale(`<div class="boite-tete"><h2>Livrer l'indice ${esc(d.revision)}</h2><p>OGIAS fige une photo de l'ouvrage (équipements, E/S, variables, adresses, cartes). Cet indice ne changera plus ; les modifications suivantes seront listées par rapport à lui.</p></div>
      <div class="boite-corps std-formulaire">${malgre ? `<div class="avert">${esc(motifBloque)}</div><label class="case"><input type="checkbox" id="ri-malgre"> Je livre cet indice malgré ${nbErr} erreur(s) de recette (diffusion provisoire)</label>` : ""}
      <label for="ri-motif">Objet de la livraison</label><input id="ri-motif" maxlength="300" placeholder="Ex. Première diffusion pour visa">
      <label for="ri-auteur">Livré par (facultatif)</label><input id="ri-auteur" maxlength="60"><div class="erreur-form" id="ri-err" role="alert"></div></div>
      <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="ri-ok">Livrer l'indice ${esc(d.revision)}</button></div>`);
    m.querySelector("#ri-ok").onclick = async () => {
      if (malgre && !m.querySelector("#ri-malgre").checked) { m.querySelector("#ri-err").textContent = "Cochez la case pour livrer malgré les erreurs de recette."; return; }
      try { await api("/api/revisions/action", {action: "livrer", motif: m.querySelector("#ri-motif").value, auteur: m.querySelector("#ri-auteur").value}); fermerModale(); toast(`Indice ${d.revision} livré.`); blocIndicesRecette(); }
      catch (e) { m.querySelector("#ri-err").textContent = e.message; }
    };
  };
  if ($("#ri-livrer")) $("#ri-livrer").onclick = () => livrer(false);
  if ($("#ri-livrer-malgre")) $("#ri-livrer-malgre").onclick = () => livrer(true);
  if ($("#ri-suivant")) $("#ri-suivant").onclick = () => confirmer(`Passer à l'indice ${d.suivant} ?`, `Les prochaines modifications seront livrées sous l'indice ${d.suivant} et listées par rapport à l'indice ${d.revision}.`, `Passer à l'indice ${d.suivant}`,
    async () => { try { await api("/api/revisions/action", {action: "suivant"}); toast(`Indice ${d.suivant} en cours.`); E.detailEtape = await api('/api/recette'); rendre(); } catch (e) { toast(e.message, true); } });
  const filtre = () => `?depuis=${encodeURIComponent($("#ri-depuis").value)}&vers=${encodeURIComponent($("#ri-vers").value)}`;
  if ($("#ri-depuis")) $("#ri-depuis").onchange = $("#ri-vers").onchange = () => blocIndicesRecette(filtre());
  if ($("#ri-export")) $("#ri-export").onclick = () => telecharger("modifications&depuis=" + encodeURIComponent($("#ri-depuis").value) + "&vers=" + encodeURIComponent($("#ri-vers").value));
}
async function blocFormatsRecette() {
  const zone = $("#rc-formats"); if (!zone) return;
  let d; try { d = await api("/api/formats-appris"); } catch (e) { zone.querySelector(".vide-bloc").textContent = e.message; return; }
  if (!document.body.contains(zone)) return;
  const corps = zone.querySelector(".vide-bloc"); if (!corps) return;
  const retenus = d.formats.filter(f => f.retenu), autres = d.formats.length - retenus.length;
  corps.outerHTML = retenus.length ? `<table class="rc-table"><colgroup><col class="rc-c-livrable"><col class="rc-c-formats"><col class="rc-c-etat"><col><col class="rc-c-actions"></colgroup><thead class="o-masque"><tr><th>Livrable</th><th>Format</th><th>État</th><th>Remarque</th><th>Téléchargement</th></tr></thead><tbody>
    ${retenus.map(f => { const ok = f.controle?.pret; return `<tr class="rc-carte ${ok ? "pret" : "bloque"}" data-fa-recette="${esc(f.ident)}"><td class="rc-livrable"><h3>${esc(f.nom)}</h3><p class="rc-texte">${esc(f.nature_libelle)} pour ${esc(f.logiciel)}</p></td>
      <td class="rc-formats"><span class="rc-format">${esc(f.logiciel)}</span></td>
      <td><span class="rc-etat ${ok ? "pret" : "bloque"}">${!ok ? "Export impossible" : f.qualifie ? "Conforme au format qualifié" : "Conforme, non qualifié"}</span></td>
      <td><p class="rc-motif">${esc(f.controle?.statut || "")}</p></td>
      <td class="rc-carte-pied"><button class="${ok ? "prim" : ""}" data-format-appris="${esc(f.ident)}" ${ok ? "" : "disabled"}>Exporter <span aria-hidden="true">↓</span></button></td></tr>`; }).join("")}</tbody></table>`
    : `<div class="vide-bloc">${d.formats.length ? `Aucun format appris pour les outils de cet ouvrage (${autres} format(s) pour d'autres logiciels).` : "Aucun format appris."} Apprenez celui de votre outil dans <a href="#/standards">Standards d'ingénierie › Formats d'export appris</a>.</div>`;
  zone.querySelectorAll("[data-format-appris]").forEach(b => b.onclick = () => telecharger("format_appris&ident=" + encodeURIComponent(b.dataset.formatAppris)));
}
async function blocModelesRecette() {
  const zone = $("#rc-modeles"); if (!zone) return;
  let d; try { d = await api("/api/modeles-livrables"); } catch (e) { zone.querySelector(".vide-bloc").textContent = e.message; return; }
  if (!document.body.contains(zone)) return;
  const corps = zone.querySelector(".vide-bloc, .rc-table"); if (!corps) return;
  corps.outerHTML = d.modeles.length ? `<table class="rc-table"><colgroup><col class="rc-c-livrable"><col class="rc-c-formats"><col class="rc-c-etat"><col><col class="rc-c-actions"></colgroup><thead class="o-masque"><tr><th>Livrable</th><th>Format</th><th>État</th><th>Remarque</th><th>Téléchargement</th></tr></thead><tbody>
    ${d.modeles.map(m => { const ok = !m.erreurs.length, pour = ok && m.retenu; return `<tr class="rc-carte ${ok ? "pret" : "bloque"}" data-ml-retenu="${m.retenu ? "oui" : "non"}"><td class="rc-livrable"><h3>${esc(m.nom)}</h3><p class="rc-texte">${esc(m.description || `Modèle importé de ${m.fichier_origine || "votre outil"}`)}</p></td>
      <td class="rc-formats"><span class="rc-format">${esc(m.extension.toUpperCase())}</span>${m.logiciel ? ` <span class="rc-format">${esc(m.logiciel)}</span>` : ""}</td>
      <td><span class="rc-etat ${pour ? "pret" : "bloque"}">${!ok ? "Modèle à corriger" : m.retenu ? "Conforme au modèle" : "Autre logiciel"}</span></td>
      <td>${!ok ? `<p class="rc-motif">${esc(m.erreurs[0])}</p>` : m.retenu ? "" : `<p class="rc-motif">${esc(m.motif_non_retenu)} Non inclus dans « Tous les livrables ».</p>`}</td>
      <td class="rc-carte-pied"><button class="${pour ? "prim" : ""}" data-modele-livrable="${esc(m.ident)}" ${ok ? "" : "disabled"}>Générer ${esc(m.extension.toUpperCase())} <span aria-hidden="true">↓</span></button></td></tr>`; }).join("")}</tbody></table>`
    : `<div class="vide-bloc">Aucun modèle pour l'instant. Déposez un fichier de votre outil avec ses variables dans <a href="#/standards">Standards d'ingénierie › Modèles de livrables</a>.</div>`;
  if (d.manques.length) zone.querySelector(".rc-table, .vide-bloc").insertAdjacentHTML("afterend", `<div class="avert rc-manques"><b>Briques manquantes</b> (rien n'est produit à leur place) :<ul>${d.manques.map(x => `<li>${esc(x.message)}</li>`).join("")}</ul></div>`);
  zone.querySelectorAll("[data-modele-livrable]").forEach(b => b.onclick = () => telecharger("modele_livrable&ident=" + encodeURIComponent(b.dataset.modeleLivrable)));
}
function vueRecette() {
  Coque.ruban(null);   // lot 5e : boutons du rendu précédent retirés du ruban
  const d = E.detailEtape, f = E.filtreRecette || "", L = d.livrables || {};
  const etapes = [...new Set(d.controles.map(c => c.etape))];
  const nb = (et, niv) => d.controles.filter(c => c.etape === et && (!niv || c.niveau === niv)).length;
  // 18/11 : vue « Par règle » (une ligne par règle, nombre de constats) ou « Détail » (un constat par ligne) ;
  // une règle ouverte depuis la synthèse filtre le détail sur elle.
  const vueRc = E.rcVue || "regles", fr = E.filtreRegle || "";
  const vis = d.controles.filter(c => (!f || c.etape === f) && (!fr || c.regle === fr));
  const groupes = (d.par_regle || []).filter(g => !f || g.etape === f);
  const auto = ((E.ouvrage || {}).identification || {}).automate || "";
  // État de chaque carte : prête, à régler (motif du serveur), non disponible (format non décrit)
  const etatCarte = c => {
    if (c.indispo) return {cls: "indispo", badge: "Non disponible", motif: c.indispo};
    if (c.sofrel) return L.sofrel_configure
      ? {cls: "indispo", badge: "Non disponible", motif: "Format d'import SOFREL pas encore décrit dans OGIAS : fournissez un export de référence (SOFTOOLS) pour le reproduire."}
      : {cls: "sans-objet", badge: "Sans objet", motif: `Aucun poste SOFREL configuré (source d'acquisition : ${auto || "non renseignée"}).`};
    const motifs = c.formats.map(([, q]) => (L[q] || {}).motif).filter(Boolean);
    if (motifs.length === c.formats.length) return {cls: "bloque", badge: "À régler", motif: motifs[0]};
    return {cls: "pret", badge: c.qualif ? "Prêt · non qualifié" : "Prêt", motif: c.qualif ? "Conforme aux exemples fournis ; import à essayer dans le logiciel cible." : ""};
  };
  const toutes = LIVRABLES.flatMap(g => g.cartes.map(c => ({c, e: etatCarte(c)}))).filter(x => x.e.cls !== "sans-objet");
  const prets = toutes.filter(x => x.e.cls === "pret").length;
  const titre = d.erreurs ? `${d.erreurs} point${d.erreurs > 1 ? "s" : ""} à régler avant la livraison` : prets === toutes.length ? "Tous les livrables sont prêts" : "Livraison presque prête";
  /* Lot 5e : livrables en lignes denses, groupés par destination (mêmes états, motifs et boutons qu'avant) ;
     les commandes de la livraison passent au ruban ; l'en-tête garde l'état en une phrase et la jauge. */
  // Lot O11 (V4/V5) : livrables en lignes compactes (description sur une ligne, entière au survol), téléchargements en
  // boutons secondaires, livrables « Sans objet » / « Non disponible » repliés derrière « Afficher les N non applicables ».
  const na = e => e.cls === "sans-objet" || e.cls === "indispo";
  const carte = c => { const e = etatCarte(c);
    return `<tr class="rc-carte ${e.cls}${na(e) ? " rc-na" : ""}">
      <td class="rc-livrable"><h3 title="${esc(c.texte)}">${c.titre}</h3><p class="rc-texte" title="${esc(c.texte)}">${c.texte}</p></td>
      <td class="rc-formats">${c.formats.map(([fmt]) => `<span class="rc-format">${fmt}</span>`).join("") || '<span class="rc-format vide">—</span>'}</td>
      <td><span class="rc-etat ${e.cls}">${e.badge}</span></td>
      <td>${e.motif ? `<p class="rc-motif">${esc(e.motif)}</p>` : ""}</td>
      <td class="rc-carte-pied">${c.formats.map(([fmt, q]) => `<button data-export="${q}" ${(L[q] || {}).pret ? "" : `disabled title="${esc((L[q] || {}).motif || "")}"`}>Télécharger ${fmt} <span aria-hidden="true">↓</span></button>`).join("")}
        ${c.second ? `<button class="lien" data-export="${c.second[1]}" ${(L[c.second[1]] || {}).pret ? "" : "disabled"}>${c.second[0]}</button>` : ""}</td></tr>`; };
  const part = toutes.length ? Math.round(prets / toutes.length * 100) : 0;
  const nbNa = LIVRABLES.flatMap(g => g.cartes).filter(c => na(etatCarte(c))).length;
  // Lot O11 (V7) : l'en-tête devient le bandeau de synthèse de la Recette : état en une phrase et UNE action — corriger la
  // première règle en défaut tant qu'il y a des erreurs ; sinon « Tous les livrables » (ruban) est le bouton plein.
  const premiere = (d.par_regle || []).find(g => g.niveau === "Erreur");
  const routeCorr = premiere ? (ROUTE_ETAPE[premiere.etape] || "#/inventaire") : "";
  const nomCorr = ({"#/inventaire": "Équipements", "#/materiel": "Matériel", "#/variables": "Variables"})[routeCorr] || "l'étape";
  const corrigerHtml = premiere ? `<div class="rc-hero-action"><button type="button" class="prim" id="rc-corriger" data-nav="${routeCorr}" title="${esc(premiere.detail?.corriger || "")}">Corriger : ouvrir ${esc(nomCorr)}</button></div>` : "";
  $("#vue").innerHTML = `<section class="contenu recette-lux">
   <header class="rc-hero ${d.erreurs ? "a-regler" : "pret"}">
     <div class="rc-hero-texte"><span class="rc-surtitre">Recette et livrables · révision ${esc(d.revision)}</span>
       <h1>${titre}</h1>
       <p>${prets} livrable${prets > 1 ? "s" : ""} prêt${prets > 1 ? "s" : ""} sur ${toutes.length}${d.erreurs ? ` · ${d.erreurs} erreur(s)` : ""}${d.alertes ? ` · ${d.alertes} alerte(s)` : ""} · source d'acquisition : ${esc(auto || "non renseignée")}</p></div>
     <div class="rc-jauge" role="meter" aria-label="Livrables prêts" aria-valuemin="0" aria-valuemax="${toutes.length}" aria-valuenow="${prets}">
       <span class="rc-jauge-barre"><i style="width:${part}%"></i></span><b>${prets}</b><span>/ ${toutes.length} prêts</span></div>
     ${corrigerHtml}
     <div class="rc-hero-actions"><button id="r-dossier" title="Zip : sommaire imprimable en PDF, équipements, E/S, cartes, variables et formats cibles">Dossier de recette complet (zip)</button>
       <button id="r-groupe" class="${d.erreurs ? "" : "v31-primary"}" title="Un zip rangé par destination : formats automate et supervision, documents, cahiers de recette E/S et matériel, vos modèles, avec le journal de ce qui a été produit ou refusé">Tous les livrables (zip)</button>
       <button id="r-actualiser">Actualiser les contrôles</button></div>
   </header>
   <details class="rc-controles" ${d.erreurs ? "open" : ""}><summary><h2>Contrôles consolidés</h2>
     <span class="rc-compte">${d.erreurs ? `<span class="badge b-err">${d.erreurs} erreur(s)</span>` : '<span class="badge b-ok">aucune erreur</span>'} ${d.alertes ? `<span class="badge b-al">${d.alertes} alerte(s)</span>` : ""}</span>
     <span class="aide">chaque constat se corrige à l'endroit indiqué</span></summary>
   ${etapes.length ? `<div class="compteurs"><span class="chip ${f ? "" : "on"}" data-et="">Toutes<b>${d.controles.length}</b></span>${etapes.map(et => `<span class="chip ${f === et ? "on" : ""}" data-et="${esc(et)}">${esc(et)}<b>${nb(et)}</b>${nb(et, "Erreur") ? `<i class="pt-err">${nb(et, "Erreur")}</i>` : ""}</span>`).join("")}</div>` : ""}
   ${d.controles.length ? `<div class="rc-vues" role="group" aria-label="Présentation des constats"><button type="button" class="${vueRc === "regles" ? "on" : ""}" data-rc-vue="regles" aria-pressed="${vueRc === "regles"}">Par règle</button><button type="button" class="${vueRc === "detail" ? "on" : ""}" data-rc-vue="detail" aria-pressed="${vueRc === "detail"}">Détail</button>
     ${fr && vueRc === "detail" ? `<span class="rc-filtre-regle">Règle <b class="mono">${esc(fr)}</b> <button type="button" class="lien" data-rc-regle="">Toutes les règles</button></span>` : ""}</div>` : ""}
   ${vueRc === "regles" && groupes.length ? `<table data-o-tableau="sans-selection" data-o-cle="recette-regles" class="rc-par-regle"><thead><tr><th style="width:90px">Niveau</th><th style="width:96px">Règle</th><th>Titre et correction</th><th style="width:90px">Constats</th><th>Exemple</th><th style="width:150px"></th></tr></thead><tbody>${groupes.map(g => `<tr><td><span class="badge ${g.niveau === 'Erreur' ? 'b-err' : 'b-al'}">${esc(g.niveau)}</span></td>
     <td class="mono rc-regle"><abbr title="${esc(g.detail?.pourquoi || "")}">${esc(g.regle || "—")}</abbr></td><td><b>${esc(g.detail?.titre || g.etape)}</b>${g.detail?.corriger ? `<div class="rc-corriger">${esc(g.detail.corriger)}</div>` : ""}</td>
     <td class="num">${g.nombre}</td><td class="rc-exemple" title="${esc(g.exemple)}">${esc(g.exemple)}</td>
     <td style="text-align:right"><button class="lien" data-rc-regle="${esc(g.regle)}">Voir les ${g.nombre} constat${g.nombre > 1 ? "s" : ""}</button></td></tr>`).join("")}</tbody></table>`
   : vis.length ? `<table data-o-tableau data-o-cle="recette-controles"><thead><tr><th style="width:90px">Niveau</th><th style="width:96px">Règle</th><th style="width:190px">Étape</th><th>Constat</th><th style="width:110px"></th></tr></thead><tbody>${vis.map(c => `<tr><td><span class="badge ${c.niveau === 'Erreur' ? 'b-err' : 'b-al'}">${esc(c.niveau)}</span></td>
     <td class="mono rc-regle">${c.regle ? `<abbr title="${esc(c.regle_detail?.titre ? `${c.regle_detail.titre}. Pourquoi : ${c.regle_detail.pourquoi} Corriger : ${c.regle_detail.corriger}` : "")}">${esc(c.regle)}</abbr>` : "—"}</td><td>${esc(c.etape)}</td><td>${esc(c.message)}${c.regle_detail?.corriger ? `<div class="rc-corriger">${esc(c.regle_detail.corriger)}</div>` : ""}</td>
     <td style="text-align:right"><button class="lien r-corr" data-i="${d.controles.indexOf(c)}">${c.ident && ["Équipements", "Ouvrage"].includes(c.etape) ? "Ouvrir la fiche" : "Aller à l'étape"}</button></td></tr>`).join('')}</tbody></table>`
     : '<div class="vide-bloc">Aucune anomalie détectée par les contrôles automatisés.</div>'}
   ${d.tronque ? '<div class="avert">Affichage limité aux 500 premiers contrôles.</div>' : ''}</details>
   <section class="rc-indices" id="rc-indices" aria-label="Indices de livraison"><div class="vide-bloc">Chargement des indices…</div></section>
   <div class="rc-livrables-tete"><h2>Livrables</h2><span class="aide">${prets} prêt${prets > 1 ? "s" : ""} sur ${toutes.length}</span>
     ${nbNa ? `<button type="button" class="lien" id="rc-voir-na" aria-expanded="false">Afficher les ${nbNa} non applicable${nbNa > 1 ? "s" : ""}</button>` : ""}</div>
   <div class="rc-groupes">${LIVRABLES.map(g => { const tousNa = g.cartes.every(c => na(etatCarte(c)));
     return `<section class="rc-groupe${tousNa ? " rc-groupe-na" : ""}" data-groupe="${g.groupe}"><div class="rc-groupe-tete"><span class="rc-icone">${V31.icon(g.icone, 16)}</span>
       <h2>${g.titre}</h2><p>${g.sous}${tousNa ? ` · <span class="rc-na-resume">${g.cartes.length > 1 ? `${g.cartes.length} livrables non applicables` : "non applicable"}</span>` : ""}</p></div>
     <table class="rc-table"><colgroup><col class="rc-c-livrable"><col class="rc-c-formats"><col class="rc-c-etat"><col><col class="rc-c-actions"></colgroup><thead class="o-masque"><tr><th>Livrable</th><th>Formats</th><th>État</th><th>Remarque</th><th>Téléchargement</th></tr></thead>
       <tbody>${g.cartes.map(carte).join("")}</tbody></table></section>`; }).join("")}
     <section class="rc-groupe" data-groupe="formats" id="rc-formats"><div class="rc-groupe-tete"><span class="rc-icone">${V31.icon("clipboard", 16)}</span>
       <h2>Formats appris</h2><p>E/S, télétransmission et IHM au format des outils de l'ouvrage · chaque export est relu et contrôlé</p></div>
       <div class="vide-bloc">Chargement…</div></section>
     <section class="rc-groupe" data-groupe="modeles" id="rc-modeles"><div class="rc-groupe-tete"><span class="rc-icone">${V31.icon("clipboard", 16)}</span>
       <h2>Vos modèles</h2><p>Fichiers de vos outils remplis par OGIAS · conformes au modèle fourni, à essayer dans l'outil cible</p></div>
       <div class="vide-bloc">Chargement…</div></section></div>
   <section class="rc-essais" id="rc-essais" aria-label="Cahier de recette entrées-sorties et matériel automatismes"><div class="vide-bloc">Chargement du cahier de recette…</div></section>
   <p class="rc-note">Statut industriel : NON QUALIFIÉ. Une recette sans erreur ne vaut pas validation des fichiers dans Control Expert, SOFREL, TOPKAPI ou Vijeo : chaque import reste à essayer dans le logiciel cible.</p></section>`;
  document.querySelectorAll("[data-export]").forEach(b => b.onclick = () => telecharger(b.dataset.export));
  const voirNa = $("#rc-voir-na");
  if (voirNa) voirNa.onclick = () => { const voir = voirNa.getAttribute("aria-expanded") !== "true";
    $("#vue .rc-groupes").classList.toggle("voir-na", voir); voirNa.setAttribute("aria-expanded", String(voir));
    voirNa.textContent = voir ? "Masquer les non applicables" : `Afficher les ${nbNa} non applicable${nbNa > 1 ? "s" : ""}`; };
  blocIndicesRecette();
  blocFormatsRecette();
  blocModelesRecette();
  blocEssaisRecette();
  $("#r-actualiser").onclick = async () => { E.detailEtape = await api('/api/recette'); rendre(); };
  $("#r-groupe").onclick = modaleGenerationGroupee;
  $("#r-dossier").onclick = () => confirmer("Constituer le dossier de recette ?", "Archive zip des livrables à partir des exports existants, avec un sommaire imprimable en PDF (empreintes, pièces non produites et leur motif, points restant à traiter). Exports non qualifiés : à vérifier dans les logiciels cibles.", "Télécharger le dossier", () => telecharger("dossier_recette"));
  document.querySelectorAll("[data-et]").forEach(x => x.onclick = () => { E.filtreRecette = x.dataset.et; vueRecette(); });
  document.querySelectorAll("[data-rc-vue]").forEach(x => x.onclick = () => { E.rcVue = x.dataset.rcVue; if (E.rcVue === "regles") E.filtreRegle = ""; vueRecette(); });
  document.querySelectorAll("[data-rc-regle]").forEach(x => x.onclick = () => { E.filtreRegle = x.dataset.rcRegle; E.rcVue = "detail"; vueRecette(); });
  document.querySelectorAll(".r-corr").forEach(b => b.onclick = () => {
    const c = d.controles[+b.dataset.i];
    if (c.ident && (c.etape === "Équipements" || c.etape === "Ouvrage")) { E.sel = {nature: "eq", valeur: c.ident}; location.hash = "#/inventaire"; }
    else location.hash = ROUTE_ETAPE[c.etape] || "#/inventaire";
  });
  rubanRecette();
}
/* Génération groupée (lot 6, 19/11) : un zip rangé par destination, chaque pièce produite par l'export unitaire
   (mêmes contrôles, mêmes refus), journal des pièces produites et non produites avec leur motif. */
const FAMILLES_GROUPE = [
  ["automate", "Automate", "E/S et table de télétransmission au format Control Expert, formats appris de l'automate"],
  ["sofrel", "Télégestion SOFREL", "Format non décrit dans OGIAS : seulement signalé au journal"],
  ["supervision", "Supervision / IHM", "Table TOPKAPI ; Vijeo signalé comme non disponible"],
  ["documents", "Documents d'études", "E/S, télétransmission, variables, cartes, nomenclature, liste des équipements"],
  ["essais", "Cahiers de recette E/S et matériel", "FAT et SAT (classeurs de report), résultats déjà reportés compris"],
  ["modeles", "Vos modèles", "Chaque modèle de la bibliothèque, rempli pour cet ouvrage"]];
function modaleGenerationGroupee() {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Générer tous les livrables</h2>
    <p>Un zip rangé par destination, avec un journal (00_journal.html, imprimable en PDF) : chaque pièce produite avec son empreinte, chaque pièce non produite avec son motif. Les contrôles sont ceux des exports unitaires : rien n'est assoupli.</p></div>
    <div class="boite-corps"><fieldset class="gg-familles"><legend>Destinations à inclure</legend>
    ${FAMILLES_GROUPE.map(([k, t, d]) => `<label class="gg-famille"><input type="checkbox" value="${k}" checked><span><b>${esc(t)}</b><small>${esc(d)}</small></span></label>`).join("")}
    </fieldset><p class="gg-note">Exports Control Expert, TOPKAPI et modèles non qualifiés : à importer et vérifier dans les logiciels cibles.</p>
    <div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Générer le zip</button></div>`);
  m.querySelector("#m-ok").onclick = async () => {
    const choix = [...m.querySelectorAll(".gg-familles input:checked")].map(x => x.value);
    if (!choix.length) { m.querySelector("#m-err").textContent = "Choisissez au moins une destination."; return; }
    fermerModale();
    await telecharger("generation_groupee&familles=" + encodeURIComponent(choix.join(",")));
  };
}
function rubanRecette() {
  const id = x => document.getElementById(x);
  Coque.ruban([{nom: "Livraison", commandes: [{el: id("r-dossier"), icone: "dossier", grand: true, libelle: "Dossier de recette"},
    {el: id("r-groupe"), icone: "importer", grand: true, libelle: "Tous les livrables"},
    {el: id("r-actualiser"), icone: "valider", grand: true, libelle: "Actualiser les contrôles"}]}]);
  document.querySelectorAll("#vue .rc-hero-actions").forEach(x => { if (!x.querySelector("button")) x.remove(); });
}
function enTete() { V31.render(E, ETAPES, etatEtape, vueEtape); }
/* ------------------------------------------------------------------ ouvrage : explorateur */
function eqParIdent(i) { return E.ouvrage.equipements.find(e => e.ident === i); }
function vueOuvrage() {
  if (E.ouvrage.en_conception) {
    $("#vue").innerHTML = `<section class="creation-page"><div class="creation-intro"><div class="creation-fil">Mes ouvrages &nbsp;›&nbsp; Création</div><h1>Créer un ouvrage</h1><p>Renseignez l'identité de l'installation avant de commencer le projet.</p></div><section class="contenu creation-contenu" id="contenu"></section></section>`;
    contenu();
    return;
  }
  Coque.ruban(null);                      // lot 5a : retire les anciennes commandes avant de reconstruire l'écran
  $("#vue").innerHTML = `<aside><div class="aside-tete"><div class="aside-titre"><h2>Arborescence de l'ouvrage</h2><span class="aside-compte" title="Équipements de l'ouvrage">${E.ouvrage.equipements.length} éq.</span></div>
      ${E.ouvrage.en_conception ? `<p class="aide-champs">Validez d’abord la création de l’ouvrage avant d’ajouter des équipements.</p>` : `<label class="aside-recherche" title="Rechercher un repère, un libellé, un type">${V31.icon("search",14)}<input id="recherche" placeholder="Filtrer : repère, libellé, type…" aria-label="Rechercher un repère, un libellé, un type" value="${esc(E.recherche)}"></label>`}
      <div class="aside-btns" role="toolbar" aria-label="Commandes de l'arborescence" ${E.ouvrage.en_conception ? "hidden" : ""}><button class="prim" id="b-eq" title="Ajouter un équipement">+ Équipement</button><button id="b-uf" title="Ajouter une unité fonctionnelle">+ UF</button>
      <button id="b-import" title="Importer une liste d'équipements">Importer…</button>
      <button id="b-export-eq" title="Exporter la liste des équipements vers Excel, pour la compléter puis la réimporter (aller-retour)">Exporter la liste</button></div></div><div class="arbre" id="arbre"></div></aside>
    <section class="contenu" id="contenu"></section>`;
  if (!E.ouvrage.en_conception) {
    $("#recherche").oninput = ev => { E.recherche = ev.target.value; arbre(); };
    $("#b-uf").onclick = () => modaleUF();
    $("#b-eq").onclick = () => choisirModele(ufSelectionnee());
    $("#b-import").onclick = () => modaleImport(E.ouvrage.equipements.length ? "equipements_aller_retour" : "inventaire");
    $("#b-export-eq").onclick = () => E.ouvrage.equipements.length ? telecharger("equipements") : toast("Aucun équipement à exporter.", true);
    rubanEquipements();
  }
  arbre(); contenu();
}
/* Lot 5a : ruban de l'écran Équipements. Les commandes de l'arborescence (ajout, UF, import) et celles de
   l'élément sélectionné (menu « ⋯ » de la fiche, commandes de l'UF) sont rangées par tâche. Boutons déplacés,
   jamais recréés : écouteurs et états restent ceux posés par l'écran. */
const COMMANDES_SELECTION = ["e-val", "e-mod", "e-dup", "e-ordre", "e-dep", "e-sup", "g-mod", "g-ren", "g-sup"];
function rubanEquipements() {
  const id = x => document.getElementById(x);
  const c = document.getElementById("contenu");
  // Commande de la sélection : encore dans la fiche (premier rendu) ou déjà au ruban (rendu suivant). Les anciennes
  // commandes sont retirées du ruban avant chaque nouvelle fiche (contenu(), detailEquipement()).
  const fiche = x => c?.querySelector("#" + x) || document.querySelector(`#o-ruban #${x}`);
  Coque.ruban([
    {nom: "Inventaire", commandes: [{el: id("b-eq"), icone: "plus", grand: true, libelle: "Nouvel équipement"},
      {el: id("b-uf"), icone: "groupe", libelle: "Unité fonctionnelle"},
      {el: id("b-import"), icone: "importer", libelle: "Importer une liste"},
      {el: id("b-export-eq"), icone: "importer", libelle: "Exporter la liste"}]},
    {nom: "Équipement sélectionné", commandes: [{el: fiche("e-val"), icone: "valider", grand: true},
      {el: fiche("e-mod"), icone: "modifier", libelle: "Modifier"}, {el: fiche("e-dup"), icone: "dupliquer", libelle: "Dupliquer"},
      {el: fiche("e-ordre"), icone: "variable", libelle: "Ordre d'export"},
      {el: fiche("e-dep"), icone: "ranger", libelle: "Ranger dans une UF"},
      {el: fiche("e-sup"), icone: "supprimer", libelle: "Supprimer", danger: true}]},
    {nom: "Unité fonctionnelle", commandes: [{el: fiche("g-mod"), icone: "modifier", libelle: "Modifier l'UF"},
      {el: fiche("g-ren"), icone: "modifier", libelle: "Renommer le groupe"},
      {el: fiche("g-sup"), icone: "supprimer", libelle: "Supprimer l'UF", danger: true}]}]);
  c?.querySelectorAll(".menu-eq").forEach(m => { m.hidden = true; });   // menu « ⋯ » vide : tout est au ruban
  document.querySelectorAll("#vue .aside-btns").forEach(x => { x.style.display = x.querySelector("button") ? "" : "none"; });
}
/* Ajouter un équipement (retour du 16/11, 13 h 40) : deux temps. 1) choisir ce qu'on ajoute dans une liste de
   modèles classée par domaine, avec filtre ; 2) fenêtre courte pré-remplie (type, modèle, UF, numéro libre) où il
   ne reste que le libellé. « Saisie libre » garde l'ancien formulaire complet. */
function choisirModele(uf) {
  const o = E.ouvrage;
  if (!ouvrageIdentifie(o)) return modaleEquipement(null, uf);
  const parDomaine = {};
  (o.types || []).forEach(t => (parDomaine[t.domaine || "Autres"] ||= []).push(t));
  const domaines = Object.keys(parDomaine).sort((a, b) => a === "Autres" ? 1 : b === "Autres" ? -1 : a.localeCompare(b, "fr"));
  const ufLib = uf ? ` dans ${esc(uf)}` : "";
  const item = (t, m) => `<button type="button" class="choix-modele" data-eq-type="${esc(t.code)}" data-eq-modele="${esc(m || "")}"
      data-filtre="${esc((t.code + " " + t.designation + " " + (m || "") + " " + (t.domaine || "")).toLowerCase())}">
      <span class="tag">${esc(t.code.replace(/--$/, ""))}</span><b>${esc(m || t.designation)}</b><small>${esc(m && m !== t.designation ? t.designation : "")}</small></button>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Ajouter un équipement${ufLib}</h2><p>Choisissez ce que vous ajoutez. Ses E/S et ses informations viennent du modèle.</p></div>
    <div class="boite-corps choix-modeles"><input type="search" id="cm-q" placeholder="Rechercher : vanne, pompe, débit, PM…" aria-label="Rechercher un modèle" autocomplete="off">
      <div class="cm-liste">${domaines.map(d => `<section class="cm-domaine"><h3>${esc(d)}</h3><div class="cm-grille">
        ${parDomaine[d].map(t => (t.modeles && t.modeles.length ? t.modeles : [""]).map(mo => item(t, mo)).join("")).join("")}</div></section>`).join("")}
        <p class="cm-vide" hidden>Aucun modèle ne correspond. Essayez un autre mot ou utilisez la saisie libre.</p></div></div>
    <div class="boite-pied"><button class="lien" id="cm-libre">Saisie libre…</button><span class="gauche"></span><button data-fermer>Annuler</button></div>`, true);
  const q = m.querySelector("#cm-q");
  q.oninput = () => { const v = q.value.trim().toLowerCase();
    m.querySelectorAll(".choix-modele").forEach(b => b.hidden = !!v && !b.dataset.filtre.includes(v));
    m.querySelectorAll(".cm-domaine").forEach(sct => sct.hidden = ![...sct.querySelectorAll(".choix-modele")].some(b => !b.hidden));
    m.querySelector(".cm-vide").hidden = [...m.querySelectorAll(".choix-modele")].some(b => !b.hidden); };
  m.querySelectorAll(".choix-modele").forEach(b => b.onclick = () => modaleEquipement(null, uf, {type: b.dataset.eqType, modele: b.dataset.eqModele}));
  m.querySelector("#cm-libre").onclick = () => modaleEquipement(null, uf);
  setTimeout(() => q.focus(), 0);
}
function ufSelectionnee() {
  const s = E.sel;
  if (s.nature === "uf") return s.valeur;
  if (s.nature === "eq") { const e = eqParIdent(s.valeur); return e ? e.uf : ""; }
  return "";
}
function arbre() {
  const o = E.ouvrage, q = E.recherche.toLowerCase();
  const visibles = o.equipements.filter(e => !q || (e.pcf + " " + e.libelle + " " + e.type + " " + e.designation).toLowerCase().includes(q));
  const sel = (n, v) => E.sel.nature === n && E.sel.valeur === v ? " sel" : "";
  const charte = o.format_repere === "12";        // format compact à 12 caractères : repère sans sous-ensemble
  const listeEq = (eqs, sansUf) => {
    let h = "", se = null;
    eqs.forEach(e => {
      if (e.se !== se) { se = e.se; const lib = (o.sous_ensembles.find(x => x.code === se) || {}).libelle;
        if (!(charte && se === "00" && !lib)) h += `<div class="separateur-se${sansUf ? " sans-uf" : ""}">${esc(se)}${lib ? " · " + esc(lib) : ""}</div>`; }
      h += `<div class="noeud eq${sansUf ? " sans-uf" : ""}${sel("eq", e.ident)}" data-n="eq" data-v="${e.ident}">
        <span class="tag ${e.etat === "à coder" ? "acoder" : ""}">${esc(e.type.replace(/--$/, ""))}</span>
        <span class="mono">${esc(e.pcf.slice(charte ? 8 : 6))}</span><span class="lib" title="${esc(e.libelle || e.designation)}">${esc(e.libelle || e.designation)}</span>${pointEtat(e)}</div>`;
    });
    return h;
  };
  let h = `<div class="noeud racine${sel("ouvrage", "")}" data-n="ouvrage" data-v="">▾ ${esc(o.prefixe || "Nouvel ouvrage")}
    <span class="lib" style="font-weight:400" title="${esc(o.identification.libelle)}">${esc(o.identification.libelle)}</span><span class="nb">${o.equipements.length}</span></div>`;
  if (o.unites.length) {
    o.unites.forEach(u => {
      const eqs = visibles.filter(e => e.uf === u.code);
      h += `<div class="noeud uf${sel("uf", u.code)}" data-n="uf" data-v="${esc(u.code)}">▾ ${esc(u.code)} — ${esc(u.libelle || "sans libellé")}
        <span class="nb">${o.equipements.filter(e => e.uf === u.code).length}</span></div>${listeEq(eqs, false)}
        <div class="ajout" data-ajout-uf="${esc(u.code)}">+ Ajouter un équipement dans ${esc(u.code)}</div>`;
    });
    const codes = new Set(o.unites.map(u => u.code)), communs = visibles.filter(e => !codes.has(e.uf));
    if (communs.length) h += `<div class="noeud uf${sel("commun", "")}" data-n="commun" data-v="">▾ ${esc(o.libelle_communs)}
        <span class="nb">${communs.length}</span></div>${listeEq(communs, false)}`;
  } else {
    h += listeEq(visibles, true);
  }
  if (!o.en_conception) h += `<div class="ajout" style="padding-left:22px" data-ajout-uf-nouvelle="1">+ Ajouter une unité fonctionnelle</div>`;
  if (!o.equipements.length) h += `<div class="vide-bloc">${o.en_conception ? "Confirmez la fiche ouvrage avant de construire l’inventaire." : "Aucun équipement.<br>« + Équipement » ou « Importer une liste… »."}</div>`;
  $("#arbre").innerHTML = h;
  document.querySelectorAll("#arbre .noeud").forEach(n => {
    n.onclick = () => { E.sel = {nature: n.dataset.n, valeur: n.dataset.v}; E.filtreRole = "Toutes"; arbre(); contenu(); };
    if (n.dataset.n === "eq") n.ondblclick = () => modaleEquipement(eqParIdent(n.dataset.v));
  });
  document.querySelectorAll("[data-ajout-uf]").forEach(a => a.onclick = () => choisirModele(a.dataset.ajoutUf));
  const ajouterUF = document.querySelector("[data-ajout-uf-nouvelle]");
  if (ajouterUF) ajouterUF.onclick = () => modaleUF();
}

/* ------------------------------------------------------------------ ouvrage : détail */
async function contenu() {
  // Lot 5a : les commandes de la sélection précédente quittent le ruban AVANT le rendu de la nouvelle fiche, pour
  // que ses écouteurs se posent sur ses propres boutons (même identifiants).
  COMMANDES_SELECTION.forEach(x => document.querySelector(`#o-ruban #${x}`)?.remove());
  await contenuDetail(); piedEtape();
  if (E.vue === "ouvrage" && !E.ouvrage?.en_conception && document.getElementById("b-eq")) rubanEquipements();
  Coque.majFil();
}
/* Grille d'ingénierie (lot 5, 19/11) : tous les équipements de l'ouvrage en un tableau ; désignation, UF, local et
   attributs se modifient dans la cellule ou en masse sur une sélection (tout ou rien, confirmation). Type, numéro et
   modèle restent sur la fiche : ils changent signaux, noms et adresses. */
const VUES_GRILLE = {identification: "Identification", attributs: "Attributs", tout: "Tout"};
function vueGrille() {
  Coque.ruban(null);
  const d = E.grille || {lignes: [], attributs: [], ufs: [], champs: {}};
  E.grilleVue = VUES_GRILLE[E.grilleVue] ? E.grilleVue : (d.attributs.length ? "tout" : "identification");
  E.grilleSel = E.grilleSel instanceof Set ? E.grilleSel : new Set();
  const idents = new Set(d.lignes.map(l => l.ident));
  [...E.grilleSel].forEach(i => { if (!idents.has(i)) E.grilleSel.delete(i); });
  const filtre = (E.grilleFiltre || "").toLowerCase(), typeF = E.grilleType || "";
  const lignes = d.lignes.filter(l => (!typeF || l.type === typeF) && (!filtre || [l.repere, l.libelle, l.designation, l.local, l.uf, l.modele, ...Object.values(l.attributs).filter(Boolean)].join(" ").toLowerCase().includes(filtre)));
  const voirId = E.grilleVue !== "attributs", voirAt = E.grilleVue !== "identification" && d.attributs.length;
  const types = [...new Set(d.lignes.map(l => l.type))].sort();
  const optUf = v => `<option value="">— sans UF —</option>${d.ufs.map(u => `<option value="${esc(u.code)}" ${u.code === v ? "selected" : ""}>${esc(u.code)} ${esc(u.libelle)}</option>`).join("")}`;
  const champAttr = (a, v, attrs) => {
    if (v === null) return '<span class="g-so" title="Sans objet pour ce type">—</span>';
    const base = `data-g-champ="attr:${esc(a.code)}" aria-label="${esc(a.nom)}"`;
    if (a.type === "liste" || a.type === "oui_non") {
      const vals = a.type === "oui_non" ? ["Oui", "Non"] : a.valeurs;
      return `<select ${base} ${attrs}><option value="">—</option>${vals.map(x => `<option ${x === v ? "selected" : ""}>${esc(x)}</option>`).join("")}${v && !vals.includes(v) ? `<option selected>${esc(v)}</option>` : ""}</select>`;
    }
    return `<input ${base} ${attrs} value="${esc(v || "")}" ${a.type === "nombre" ? 'inputmode="decimal"' : ""} placeholder="${esc(a.defaut || "")}">`;
  };
  const colonnesMasse = [...(voirId ? Object.entries(d.champs) : []), ...(voirAt ? d.attributs.map(a => ["attr:" + a.code, a.nom]) : [])];
  E.grilleColonne = colonnesMasse.some(([k]) => k === E.grilleColonne) ? E.grilleColonne : colonnesMasse[0]?.[0];
  const toutCoche = lignes.length && lignes.every(l => E.grilleSel.has(l.ident));
  $("#vue").innerHTML = `<section class="contenu grille-ingenierie">
   <div class="grille-barre">
    <input type="search" id="g-filtre" placeholder="Filtrer : repère, désignation, local, valeur…" value="${esc(E.grilleFiltre || "")}" aria-label="Filtrer les équipements">
    <select id="g-type" aria-label="Type d'équipement"><option value="">Tous les types</option>${types.map(t => `<option ${t === typeF ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
    <div class="o-segments" role="group" aria-label="Colonnes affichées">${Object.entries(VUES_GRILLE).map(([k, l]) => `<button type="button" data-g-vue="${k}" class="${k === E.grilleVue ? "on" : ""}" aria-pressed="${k === E.grilleVue}">${l}</button>`).join("")}</div>
    <span class="aide">${lignes.length} / ${d.lignes.length} équipement(s)</span>
    <span class="droite"><button type="button" id="g-export">Exporter (Excel)</button><button type="button" id="g-import">Importer une liste…</button></span>
   </div>
   <div class="grille-masse" ${E.grilleSel.size ? "" : "hidden"}><b>${E.grilleSel.size} sélectionné(s)</b>
    <label for="g-m-col">Colonne</label><select id="g-m-col">${colonnesMasse.map(([k, l]) => `<option value="${esc(k)}" ${k === E.grilleColonne ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
    <label for="g-m-val">Valeur</label><span id="g-m-champ"></span>
    <button type="button" class="prim" id="g-m-ok">Appliquer à la sélection</button><button type="button" class="lien" id="g-m-aucun">Tout désélectionner</button></div>
   ${d.lignes.length ? `<div class="grille-cadre"><table class="grille-table"><thead><tr><th class="g-coche"><input type="checkbox" id="g-tout" ${toutCoche ? "checked" : ""} aria-label="Tout sélectionner (lignes filtrées)"></th><th>Repère</th><th>Type</th>
     ${voirId ? "<th>Désignation</th><th>Modèle</th><th>UF</th><th>Local</th>" : ""}${voirAt ? d.attributs.map(a => `<th title="${esc(a.description || "")}">${esc(a.nom)}${a.unite ? ` <span class="aide">${esc(a.unite)}</span>` : ""}${a.obligatoire ? ' <span class="oblig">*</span>' : ""}</th>`).join("") : ""}<th>Contrôles</th></tr></thead>
    <tbody>${lignes.map(l => { const a = `data-g-ident="${l.ident}"`; return `<tr class="${E.grilleSel.has(l.ident) ? "g-sel" : ""}"><td class="g-coche"><input type="checkbox" data-g-sel="${l.ident}" ${E.grilleSel.has(l.ident) ? "checked" : ""} aria-label="Sélectionner ${esc(l.repere)}"></td>
      <td><button type="button" class="lien mono" data-g-fiche="${l.ident}">${esc(l.repere)}</button></td><td title="${esc(l.designation)}"><span class="tag">${esc(l.type)}</span></td>
      ${voirId ? `<td><input data-g-champ="libelle" ${a} value="${esc(l.libelle)}" maxlength="32" aria-label="Désignation ${esc(l.repere)}"></td><td class="g-lecture">${esc(l.modele || "—")}</td>
        <td><select data-g-champ="uf" ${a} aria-label="UF ${esc(l.repere)}">${optUf(l.uf)}</select></td><td><input data-g-champ="local" ${a} value="${esc(l.local)}" maxlength="40" aria-label="Local ${esc(l.repere)}"></td>` : ""}
      ${voirAt ? d.attributs.map(at => `<td>${champAttr(at, l.attributs[at.code], a)}</td>`).join("") : ""}
      <td class="g-ctrl" title="${esc(l.controles.join("\n"))}">${l.erreurs ? `<span class="badge b-err">${l.erreurs}</span> ` : ""}${l.alertes ? `<span class="badge b-al">${l.alertes}</span>` : ""}${!l.erreurs && !l.alertes ? '<span class="aide">—</span>' : ""}</td></tr>`; }).join("")}</tbody></table></div>`
     : '<div class="vide-bloc">Aucun équipement : ajoutez-en dans Équipements, ou importez une liste.</div>'}
  </section>`;
  const recharger = async () => { E.grille = await api("/api/grille"); vueGrille(); };
  $("#g-filtre").oninput = ev => { E.grilleFiltre = ev.target.value; const pos = ev.target.selectionStart; vueGrille(); const f = $("#g-filtre"); f.focus(); f.setSelectionRange(pos, pos); };
  $("#g-type").onchange = ev => { E.grilleType = ev.target.value; vueGrille(); };
  document.querySelectorAll("[data-g-vue]").forEach(b => b.onclick = () => { E.grilleVue = b.dataset.gVue; vueGrille(); });
  $("#g-export").onclick = () => d.lignes.length ? telecharger("equipements") : toast("Aucun équipement à exporter.", true);
  $("#g-import").onclick = async () => { await modaleImport(d.lignes.length ? "equipements_aller_retour" : "inventaire"); };
  document.querySelectorAll("[data-g-fiche]").forEach(b => b.onclick = () => { E.sel = {nature: "eq", valeur: b.dataset.gFiche}; naviguer("#/inventaire"); });
  document.querySelectorAll("[data-g-sel]").forEach(c => c.onchange = () => { c.checked ? E.grilleSel.add(c.dataset.gSel) : E.grilleSel.delete(c.dataset.gSel); vueGrille(); });
  if ($("#g-tout")) $("#g-tout").onchange = ev => { lignes.forEach(l => ev.target.checked ? E.grilleSel.add(l.ident) : E.grilleSel.delete(l.ident)); vueGrille(); };
  // Saisie dans la cellule : enregistrée au changement ; refusée = valeur d'avant rétablie
  document.querySelectorAll("[data-g-champ][data-g-ident]").forEach(ch => ch.onchange = async () => {
    const ligne = d.lignes.find(l => l.ident === ch.dataset.gIdent), champ = ch.dataset.gChamp;
    const avant = champ.startsWith("attr:") ? (ligne.attributs[champ.slice(5)] || "") : ligne[champ];
    try { const r = await api("/api/grille/appliquer", {idents: [ligne.ident], champ, valeur: ch.value});
      ch.value = r.valeur; if (champ.startsWith("attr:")) ligne.attributs[champ.slice(5)] = r.valeur; else ligne[champ] = r.valeur;
      ch.classList.add("g-ok"); setTimeout(() => ch.classList.remove("g-ok"), 900);
      if (r.modifies) { E.grille = await api("/api/grille"); const t = E.grille.lignes.find(l => l.ident === ligne.ident); const td = ch.closest("tr").lastElementChild;
        if (t && td) { td.title = t.controles.join("\n"); td.innerHTML = `${t.erreurs ? `<span class="badge b-err">${t.erreurs}</span> ` : ""}${t.alertes ? `<span class="badge b-al">${t.alertes}</span>` : ""}${!t.erreurs && !t.alertes ? '<span class="aide">—</span>' : ""}`; } }
    } catch (err) { ch.value = avant; toast(err.message, true); }
  });
  // Modification en masse
  const champMasse = () => {
    const k = $("#g-m-col")?.value; if (!k) return;
    E.grilleColonne = k;
    const zone = $("#g-m-champ");
    if (k === "uf") zone.innerHTML = `<select id="g-m-val">${optUf("")}</select>`;
    else if (k.startsWith("attr:")) { const a = d.attributs.find(x => "attr:" + x.code === k); zone.innerHTML = champAttr(a, "", 'id="g-m-val"').replace(/data-g-champ="[^"]*"/, ""); }
    else zone.innerHTML = `<input id="g-m-val" maxlength="${k === "libelle" ? 32 : 40}">`;
  };
  if ($("#g-m-col")) { $("#g-m-col").onchange = champMasse; champMasse(); }
  if ($("#g-m-aucun")) $("#g-m-aucun").onclick = () => { E.grilleSel.clear(); vueGrille(); };
  if ($("#g-m-ok")) $("#g-m-ok").onclick = () => {
    const champ = $("#g-m-col").value, valeur = $("#g-m-val").value, n = E.grilleSel.size;
    const nom = colonnesMasse.find(([k]) => k === champ)?.[1] || champ;
    confirmer("Modifier en masse ?", `« ${nom} » = « ${valeur || "(vide)"} » pour ${n} équipement(s) sélectionné(s). Tout est contrôlé avant d'écrire : en cas de refus, rien n'est modifié.`, "Appliquer", async () => {
      try { const r = await api("/api/grille/appliquer", {idents: [...E.grilleSel], champ, valeur});
        toast(`${r.modifies} équipement(s) modifié(s)${r.inchanges ? `, ${r.inchanges} déjà à cette valeur` : ""}${r.sans_objet ? `, ${r.sans_objet} sans objet pour leur type` : ""}.`);
        await recharger();
      } catch (err) { toast(err.message, true); }
    });
  };
}
/* Standards d'ingénierie (19/11) : un standard par client = assemblage de briques (référentiel métier, charte,
   plan d'adressage, chaîne d'outils). Choisi à la création de l'ouvrage, copié dans l'ouvrage. Étape 2 : bibliothèques
   de plans d'adressage et de chaînes d'outils, création d'un standard, nouvelle version (motif), archivage. Aucune de
   ces actions ne modifie un ouvrage ; une brique ne se modifie pas (on en crée une autre). */
const STANDARD_EXEMPLE = "standard-initial";        // ident technique stable du standard livré « Exemple OGIAS »
function vueStandards() {
  if (E.stdEd) return vueEditeurStandard();          // lot O8 : éditeur du standard ouvert
  Coque.ruban(null);
  const d = E.standards || {standards: [], familles: {}, bibliotheque: {}, choisissables: []};
  const sel = d.standards.find(s => s.ident === E.standardSel) || d.standards[0];
  if (sel) E.standardSel = sel.ident;
  const plagesTable = b => `<table class="std-plages"><tbody>${Object.entries(b.plages || {}).map(([fam, [deb, fin]]) =>
      `<tr><th>${esc(fam)}</th><td class="mono">%MW${deb} à %MW${fin}</td></tr>`).join("")}<tr><th>Décalage</th><td class="mono">${esc(String(b.decalage_modbus || 0))}</td></tr></tbody></table>`;
  const brique = (f, b) => {
    if (f === "adressage") return plagesTable(b);
    if (f === "outils") return `<dl class="std-dl"><dt>Supervision</dt><dd>${esc(b.supervision || "aucune")}</dd><dt>IHM</dt><dd>${esc(b.ihm || "aucune")}</dd>
      <dt>Automate</dt><dd>choisi pour chaque ouvrage (il dépend du site)</dd></dl>`;
    if (f === "charte") return blocCharte(b);
    if (f === "nommage") return blocNommage(b);
    if (f === "referentiel") return `<p>Le référentiel métier publié de l'atelier, copié dans l'ouvrage à sa création. <a href="#/referentiel">Ouvrir le référentiel métier</a></p>`;
    return "";
  };
  const actifs = d.standards.filter(s => s.statut === "actif").length;
  const biblio = (f, titre, bouton) => `<div class="bloc std-biblio"><div class="bloc-tete"><h2>${titre}</h2><button type="button" data-nouvelle-brique="${f}">${bouton}</button></div>
    <table data-o-tableau="sans-selection" data-o-cle="briques-${f}"><thead><tr><th>Brique</th><th>Contenu</th><th>Standards</th></tr></thead><tbody>
    ${(d.bibliotheque[f] || []).map(b => `<tr><td><b>${esc(b.nom)}</b></td><td>${f === "charte"
      ? `<span class="mono">${esc(b.exemple.equipement)}</span>${b.ogias ? "" : ' · <span class="aide">charte du client</span>'}`
      : f === "nommage"
      ? `<span class="mono">${esc(b.apercu?.echange || "")}</span> · <span class="mono">${esc(b.apercu?.es || "")}</span>`
      : f === "adressage"
      ? `<span class="mono">${Object.entries(b.plages).map(([x, [deb, fin]]) => `${esc(x)} ${deb}–${fin}`).join(" · ")}</span>${b.decalage_modbus ? ` · décalage ${esc(String(b.decalage_modbus))}` : ""}`
      : `Supervision ${esc(b.supervision || "aucune")} · IHM ${esc(b.ihm || "aucune")}`}</td><td class="num">${b.standards}</td></tr>`).join("")}</tbody></table></div>`;
  $("#vue").innerHTML = `<section class="contenu standards">
   <div class="std-intro"><p>Un standard d'ingénierie réunit les réglages d'un client : référentiel métier, charte de nommage, plan d'adressage, chaîne d'outils et nommage des variables. On le choisit à la création d'un ouvrage ; l'ouvrage en garde une copie, qui ne change pas si le standard évolue ensuite. Plusieurs standards peuvent partager une même brique.</p>
    <p class="std-exemple-avis">OGIAS est un outil ouvert : « Exemple OGIAS » et ses briques ne sont qu'un exemple livré pour démarrer, pas une norme. Chacun définit son propre standard : créez vos briques (charte de nommage, plan d'adressage, chaîne d'outils, nommage des variables), puis « Nouveau standard… » ; vos lieux et listes se gèrent dans la fiche ouvrage (« Gérer les listes »).</p></div>
   <div class="std-grille">
    <div class="bloc std-liste"><div class="bloc-tete"><h2>Standards</h2><button type="button" class="prim" id="std-nouveau">Nouveau standard…</button></div>
     <table data-o-tableau="sans-selection" data-o-cle="standards"><thead><tr><th>Standard</th><th>Version</th><th>État</th><th>Ouvrages</th></tr></thead><tbody>
     ${d.standards.map(s => `<tr class="cliquable ${s.ident === E.standardSel ? "o-ligne-active" : ""}" data-std="${esc(s.ident)}" tabindex="0"><td><b>${esc(s.nom)}</b></td><td class="mono">v${esc(String(s.version))}</td><td>${esc(s.statut)}</td><td class="num">${s.ouvrages}</td></tr>`).join("")}</tbody></table>
     ${d.anterieurs ? `<p class="aide">${d.anterieurs} ouvrage(s) créé(s) avant les standards : leurs réglages ne changent pas.</p>` : ""}</div>
    ${sel ? `<div class="bloc std-detail"><div class="bloc-tete"><h2>${esc(sel.nom)} <span class="mono">v${esc(String(sel.version))}</span>${sel.statut !== "actif" ? ` <span class="std-archive">${esc(sel.statut)}</span>` : ""}</h2>
      <div class="boutons-ligne"><button type="button" id="std-modifier">Modifier ce standard</button><button type="button" id="std-exporter">Exporter pour modifier (Excel)</button><button type="button" id="std-importer">Importer le fichier modifié</button><button type="button" id="std-reviser">Nouvelle version…</button>
      ${sel.statut === "actif" ? `<button type="button" id="std-archiver" ${actifs < 2 ? 'disabled title="Il faut garder au moins un standard actif"' : ""}>Archiver</button>` : `<button type="button" id="std-reactiver">Réactiver</button>`}</div></div>
     <p>${esc(sel.description || "")} <span class="aide">${sel.ouvrages} ouvrage(s) créé(s) selon ce standard.</span></p>
     ${sel.briques.charte?.ogias === false ? `<p class="std-evolue">Charte de nommage propre au client : les exports n'ont pas été qualifiés avec cette charte (aucun fichier de référence du client).</p>` : ""}
     <div class="std-briques">${Object.entries(d.familles).map(([f, nom]) => `<section class="std-brique"><h3>${esc(nom)}</h3><p class="std-nom">${esc(sel.briques[f]?.nom || "—")}</p>${brique(f, sel.briques[f] || {})}</section>`).join("")}</div>
     ${(sel.historique || []).length ? `<div class="std-historique"><h3>Versions précédentes</h3><ul>${sel.historique.slice().reverse().map(h => `<li><span class="mono">v${esc(String(h.version))}</span> jusqu'au ${esc(h.jusqu_au)} : ${esc(Object.values(h.briques || {}).join(" · "))} <span class="aide">— ${esc(h.motif)}</span></li>`).join("")}</ul></div>` : ""}</div>` : ""}
   </div>
   <div class="std-grille std-bibliotheque">
    ${biblio("charte", "Chartes de nommage", "Nouvelle charte de nommage…")}
    ${biblio("adressage", "Plans d'adressage", "Nouveau plan d'adressage…")}
    ${biblio("outils", "Chaînes d'outils", "Nouvelle chaîne d'outils…")}
    ${biblio("nommage", "Nommages des variables", "Nouveau nommage des variables…")}
   </div>
   ${blocGammesMateriel(E.gammesMateriel)}
   <p class="aide std-renvoi">Les formats d'export des outils des constructeurs s'apprennent dans l'onglet <a href="#/apprentissage">Apprentissage des formats</a>.</p>
   ${blocModelesLivrables(E.modelesLivrables)}
   ${blocAttributsAtelier(E.attributsAtelier)}</section>`;
  document.querySelectorAll("[data-std]").forEach(r => { r.onclick = () => { E.standardSel = r.dataset.std; vueStandards(); };
    r.onkeydown = ev => { if (ev.key === "Enter") r.click(); }; });
  const agir = async (corps, message) => {
    try { const r = await api("/api/standards/action", corps); E.standards = r; if (r.ident) E.standardSel = r.ident;
      fermerModale(); toast(message + (r.alertes?.length ? " " + r.alertes.join(" ") : ""), !!r.alertes?.length); vueStandards(); return true; }
    catch (e) { toast(e.message, true); return false; }
  };
  $("#std-nouveau").onclick = () => modaleStandard(d, null, agir);
  if ($("#std-reviser")) $("#std-reviser").onclick = () => modaleStandard(d, sel, agir);
  if ($("#std-modifier")) $("#std-modifier").onclick = () => ouvrirEditeurStandard(sel.ident);
  if ($("#std-exporter")) $("#std-exporter").onclick = () => telecharger("standard&ident=" + encodeURIComponent(sel.ident));
  if ($("#std-importer")) $("#std-importer").onclick = () => modaleImportStandard();
  if ($("#std-archiver")) $("#std-archiver").onclick = () => agir({action: "statut", ident: sel.ident, statut: "archivé"},
    `« ${sel.nom} » archivé : il n'est plus proposé à la création. Les ouvrages créés selon ce standard ne changent pas.`);
  if ($("#std-reactiver")) $("#std-reactiver").onclick = () => agir({action: "statut", ident: sel.ident, statut: "actif"}, `« ${sel.nom} » réactivé.`);
  document.querySelectorAll("[data-nouvelle-brique]").forEach(b => b.onclick = () => modaleBrique(d, b.dataset.nouvelleBrique, agir));
  brancherGammesMateriel();
  brancherModelesLivrables();
  brancherAttributsAtelier();
}
/* Lot O8 (09/12/2026) : modifier un standard FACILEMENT, dans OGIAS ou dans Excel (docs/AUDIT_OUVERTURE.md § 13).
   « Modifier ce standard » ouvre un éditeur plein écran : un onglet par brique, cellules modifiables en place, ajout
   de ligne en un clic, suppression avec confirmation, « Annuler la dernière modification », recherche dans les listes.
   Chaque saisie est contrôlée PAR LE SERVEUR (mêmes contrôles qu'à l'import d'un classeur) : différences et erreurs
   s'affichent en bas, en direct. « Enregistrer » crée, en un geste, une nouvelle version du standard (ou un nouveau
   standard) : de nouvelles briques, jamais une brique ni un ouvrage modifiés. « Exporter pour modifier (Excel) » et
   « Importer le fichier modifié » font le même aller-retour par un classeur, avec aperçu des différences. */
const SE_ONGLETS = [["charte", "Format du repère"], ["nommage", "Nommage des variables"], ["adressage", "Plan d'adressage"],
                    ["outils", "Chaîne d'outils"], ["listes", "Listes de valeurs"], ["general", "Nom et description"]];
const seChemin = (p, chemin) => chemin.split(".").reduce((o, k) => (o == null ? undefined : o[k]), p);
function sePoser(p, chemin, valeur) {
  const k = chemin.split("."), dernier = k.pop();
  const o = k.reduce((x, c) => { if (x[c] == null) x[c] = {}; return x[c]; }, p);
  o[dernier] = valeur;
}
async function ouvrirEditeurStandard(ident) {
  try {
    const r = await api("/api/standards/action", {action: "proposition", ident});
    const s = E.standards.standards.find(x => x.ident === ident);
    E.stdEd = {ident, nom: s.nom, version: s.version, exemple: r.exemple, groupes: r.groupes, caracteres: r.caracteres,
               origines: r.origines, p: r.proposition, p0: JSON.stringify(r.proposition), pile: [], onglet: "charte",
               analyse: null, mode: r.exemple ? "nouveau" : "version", nomNouveau: r.exemple ? "" : `${s.nom} (copie)`,
               motif: "", filtre: "", demande: 0};
    vueStandards();
  } catch (e) { toast(e.message, true); }
}
function seModifie() { return E.stdEd && JSON.stringify(E.stdEd.p) !== E.stdEd.p0; }
function vueEditeurStandard() {
  Coque.ruban(null);
  const ed = E.stdEd, d = E.standards, p = ed.p, meta = d.charte_meta, nm = d.nommage_meta;
  const cat = Object.fromEntries((meta.catalogue || []).map(s => [s.type, s]));
  const opts = (paires, v) => paires.map(([k, l]) => `<option value="${esc(k)}" ${String(k) === String(v ?? "") ? "selected" : ""}>${esc(l)}</option>`).join("");
  const champ = (chemin, attrs = "", classe = "") => `<input data-se="${chemin}" value="${esc(seChemin(p, chemin) ?? "")}" ${attrs} class="se-cell ${classe}">`;
  let corps = "";
  if (ed.onglet === "charte") {
    const c = p.charte;
    const ligneSeg = (partie, s, i) => {
      const base = `charte.${partie}.${i}`, def = cat[s.type] || {}, n = c[partie].length;
      const carac = (def.caracteres || []).length > 1 && s.caracteres !== undefined
        ? `<select data-se="${base}.caracteres" class="se-cell" aria-label="Caractères ${esc(def.libelle)}">${opts(def.caracteres.map(k => [k, ed.caracteres[k]]), s.caracteres)}</select>`
        : `<span class="aide">${esc(s.caracteres ? ed.caracteres[s.caracteres] : "—")}</span>`;
      const origine = s.source !== undefined && (def.sources || []).length > 1
        ? `<select data-se="${base}.source" class="se-cell" aria-label="Origine ${esc(def.libelle)}">${opts(def.sources.map(k => [k, ed.origines[k] || k]), s.source)}</select>`
        : `<span class="aide">${s.type === "texte" ? "texte fixe" : s.source ? esc(ed.origines[s.source] || s.source) : ["lieu", "type_ouvrage"].includes(s.type) ? "liste de codes" : "automatique"}</span>`;
      const longueur = ["equipement", "code_equipement", "texte"].includes(s.type) ? '<span class="aide">fixe</span>'
        : `<input data-se="${base}.longueur" value="${esc(s.longueur ?? "")}" inputmode="numeric" class="se-cell se-court" aria-label="Longueur ${esc(def.libelle)}">`;
      return `<tr><td>${partie === "ouvrage" ? "Ouvrage" : "Équipement"}</td><td><b>${esc(def.libelle || s.type)}</b>${s.type === "texte" ? ` ${champ(base + ".valeur", 'maxlength="8" aria-label="Texte fixe"', "se-court mono")}` : ""}</td>
        <td>${longueur}</td><td>${carac}</td><td>${origine}</td>
        <td class="se-actions"><button type="button" class="lien" data-se-bouger="${partie}:${i}:-1" ${i === 0 ? "disabled" : ""} aria-label="Monter">↑</button><button type="button" class="lien" data-se-bouger="${partie}:${i}:1" ${i === n - 1 ? "disabled" : ""} aria-label="Descendre">↓</button><button type="button" class="lien danger" data-se-retirer="${partie}:${i}">Retirer</button></td></tr>`;
    };
    const ajout = partie => { const presents = new Set(c[partie].map(s => s.type));
      const libres = (meta.catalogue || []).filter(s => (s.partie === partie || s.partie === "les deux") && (s.type === "texte" || !presents.has(s.type)));
      return `<select data-se-ajouter="${partie}" aria-label="Ajouter un segment (${partie})"><option value="">+ Ajouter un segment ${partie === "ouvrage" ? "d'ouvrage" : "d'équipement"}…</option>${libres.map(s => `<option value="${esc(s.type)}">${esc(s.libelle)}</option>`).join("")}</select>`; };
    const fam = c.equipement.find(s => s.type === "famille_equipement");
    corps = `<div class="se-ligne-reglages"><label>Séparateur <select data-se="charte.separateur" class="se-cell">${opts(Object.entries(meta.separateurs), c.separateur)}</select></label>
        <label>Longueur maximale du repère ${champ("charte.longueur_max_repere", 'inputmode="numeric"', "se-court")}</label>
        <span class="se-repere" id="se-repere" aria-live="polite"></span>
        <button type="button" id="se-composeur">Composer avec le grand aperçu…</button></div>
      <table class="se-table" data-o-tableau="sans-selection"><thead><tr><th>Partie</th><th>Segment</th><th>Longueur</th><th>Caractères</th><th>Origine de la valeur</th><th></th></tr></thead><tbody>
      ${c.ouvrage.map((s, i) => ligneSeg("ouvrage", s, i)).join("")}${c.equipement.map((s, i) => ligneSeg("equipement", s, i)).join("")}</tbody></table>
      <div class="se-ajouts">${ajout("ouvrage")}${ajout("equipement")}</div>
      ${fam ? `<label for="se-familles">Familles d'équipement (une par ligne : CODE;Libellé;TYPES)</label><textarea id="se-familles" rows="4" class="mono">${esc((fam.valeurs || []).map(v => `${v.code};${v.libelle || ""};${(Array.isArray(v.types) ? v.types : String(v.types || "").split(/[ ,;]+/)).join(" ")}`).join("\n"))}</textarea>` : ""}`;
  } else if (ed.onglet === "nommage") {
    const pref = (cle, codes) => codes.map(code => `<label class="se-pref"><span class="mono">${esc(code)}</span>${champ(`nommage.prefixes.${cle}.${code}`, `maxlength="8" placeholder="${esc(code)}" aria-label="Préfixe ${esc(code)}"`, "se-court mono")}</label>`).join("");
    corps = `<div class="se-formulaire">${Object.entries(nm.natures).map(([k, l]) => `<label>Gabarit des ${esc(l)} ${champ("nommage.modeles." + k, 'maxlength="120"', "mono se-large")}</label>`).join("")}
        <label>Séparateur <select data-se="nommage.separateur" class="se-cell">${opts(Object.entries(nm.separateurs), p.nommage.separateur)}</select></label>
        <label>Casse <select data-se="nommage.casse" class="se-cell">${opts(Object.entries(nm.casses), p.nommage.casse)}</select></label>
        <label>Longueur maximale d'un nom (${nm.longueur_nom.join(" à ")}) ${champ("nommage.longueur_nom", 'inputmode="numeric"', "se-court")}</label>
        <label>Longueur maximale d'un libellé (${nm.longueur_libelle.join(" à ")}) ${champ("nommage.longueur_libelle", 'inputmode="numeric"', "se-court")}</label></div>
      <p class="aide">Champs permis : ${Object.keys(nm.jetons).map(j => `<abbr class="mono" title="${esc(nm.jetons[j])}">{${esc(j)}}</abbr>`).join(" ")}. Le séparateur se place de lui-même entre deux éléments.</p>
      <h3>Préfixes des familles <span class="aide">(vide = le code)</span></h3><div class="se-prefixes">${pref("familles", nm.familles)}</div>
      <h3>Préfixes des E/S</h3><div class="se-prefixes">${pref("points", nm.points)}</div>
      <p class="std-exemple" id="se-noms" aria-live="polite"></p>`;
  } else if (ed.onglet === "adressage") {
    corps = `<table class="se-table" data-o-tableau="sans-selection"><thead><tr><th>Famille</th><th>Premier mot (%MW)</th><th>Dernier mot (%MW)</th></tr></thead><tbody>
      ${Object.keys(p.adressage.plages).map(f => `<tr><th>${esc(f)}</th><td>${champ(`adressage.plages.${f}.0`, `inputmode="numeric" aria-label="Premier mot ${esc(f)}"`, "se-court")}</td><td>${champ(`adressage.plages.${f}.1`, `inputmode="numeric" aria-label="Dernier mot ${esc(f)}"`, "se-court")}</td></tr>`).join("")}</tbody></table>
      <div class="se-formulaire"><label>Décalage Modbus des adresses de télétransmission ${champ("adressage.decalage_modbus", 'inputmode="numeric"', "se-court")}</label></div>`;
  } else if (ed.onglet === "outils") {
    const liste = (valeurs, v) => [["", "— Aucune —"], ...[...new Set([...(v ? [v] : []), ...valeurs])].map(x => [x, x])];
    corps = `<div class="se-formulaire"><label>Supervision <select data-se="outils.supervision" class="se-cell">${opts(liste(d.supervisions, p.outils.supervision), p.outils.supervision)}</select></label>
      <label>IHM <select data-se="outils.ihm" class="se-cell">${opts(liste(d.ihms, p.outils.ihm), p.outils.ihm)}</select></label>
      <p class="aide">L'automate se choisit pour chaque ouvrage (il dépend du site). Une supervision ou une IHM absente de ces listes s'ajoute d'abord par « Gérer les listes ».</p></div>`;
  } else if (ed.onglet === "listes") {
    const q = ed.filtre.toLowerCase(), noms = Object.fromEntries(ed.groupes);
    const lignes = p.listes.map((x, i) => [x, i]).filter(([x]) => !q || `${noms[x.groupe]} ${x.code} ${x.libelle} ${x.regroupement}`.toLowerCase().includes(q));
    corps = `<div class="se-ligne-reglages"><label for="se-filtre">Rechercher</label><input id="se-filtre" type="search" value="${esc(ed.filtre)}" placeholder="Code, libellé, liste…">
        <span class="aide">${p.listes.length} valeur(s) · communes à tous les standards ; une valeur retirée reste dans les ouvrages qui l'emploient.</span>
        <button type="button" class="prim" id="se-liste-ajouter">+ Ajouter une valeur</button></div>
      <table class="se-table" data-o-tableau="sans-selection"><thead><tr><th>Liste</th><th>Code</th><th>Libellé</th><th>Regroupement (lieux)</th><th></th></tr></thead><tbody>
      ${lignes.map(([x, i]) => `<tr class="${x.supprimer ? "se-supprime" : ""}${x.id ? "" : " se-nouveau"}" data-se-ligne="${i}">
        <td>${x.id ? esc(noms[x.groupe] || x.groupe) : `<select data-se="listes.${i}.groupe" class="se-cell" aria-label="Liste">${opts(ed.groupes, x.groupe)}</select>`}</td>
        <td>${x.id ? `<span class="mono">${esc(x.code)}</span>` : champ(`listes.${i}.code`, 'maxlength="8" aria-label="Code"', "se-court mono")}</td>
        <td>${champ(`listes.${i}.libelle`, `maxlength="100" aria-label="Libellé ${esc(x.code)}" ${x.supprimer ? "disabled" : ""}`, "se-large")}</td>
        <td>${x.groupe === "lieux" ? champ(`listes.${i}.regroupement`, `maxlength="40" aria-label="Regroupement ${esc(x.code)}" ${x.supprimer ? "disabled" : ""}`, "se-court") : ""}</td>
        <td class="se-actions">${x.supprimer ? `<button type="button" class="lien" data-se-retablir="${i}">Rétablir</button>` : `<button type="button" class="lien danger" data-se-supprimer="${i}">Supprimer</button>`}</td></tr>`).join("") || '<tr><td colspan="5" class="vide">Aucune valeur pour cette recherche.</td></tr>'}</tbody></table>`;
  } else {
    corps = `<div class="se-formulaire"><label>Nom du standard <input value="${esc(ed.nom)}" disabled class="se-large"></label>
      <label>Description <textarea data-se="description" rows="3" maxlength="400" class="se-cell se-large">${esc(p.description || "")}</textarea></label>
      <p class="aide">Le nom d'un standard ne change pas ; pour un autre nom, choisissez « Nouveau standard » en bas de l'écran.</p></div>`;
  }
  $("#vue").innerHTML = `<section class="contenu standards std-editeur">
    <div class="fil"><button class="lien" id="se-retour">Standards d'ingénierie</button> › Modifier « ${esc(ed.nom)} »</div>
    <div class="se-tete"><h1>Modifier « ${esc(ed.nom)} » <span class="mono">v${esc(String(ed.version))}</span></h1>
      <div class="boutons-ligne"><button type="button" id="se-exporter">Exporter pour modifier (Excel)</button><button type="button" id="se-importer">Importer le fichier modifié</button></div></div>
    <p class="aide se-intro">Cliquez dans une cellule pour la modifier. Chaque saisie est contrôlée aussitôt ; rien n'est enregistré avant « Enregistrer ». Les ouvrages déjà créés gardent leur copie du standard : ils ne changent pas.</p>
    <nav class="onglets-ref" aria-label="Briques du standard">${SE_ONGLETS.map(([k, n]) => `<button type="button" data-se-onglet="${k}" class="${k === ed.onglet ? "on" : ""}">${n}</button>`).join("")}</nav>
    <div class="bloc se-corps">${corps}</div>
    <div class="se-pied" role="region" aria-label="Enregistrement">${piedEditeurStandard()}</div></section>`;
  brancherEditeurStandard();
}
function piedEditeurStandard() {
  const ed = E.stdEd;
  const a = ed.analyse, nErr = a ? a.erreurs.length : 0, nDiff = a ? a.differences.length : 0;
  const etat = !a ? '<span class="aide">Contrôle en cours…</span>'
    : nErr ? `<span class="badge b-err">${nErr} erreur(s)</span> <ul class="liste-controles se-erreurs">${a.erreurs.slice(0, 4).map(x => `<li class="c-err">${esc(x)}</li>`).join("")}</ul>`
    : nDiff ? `<span class="badge b-ok">${nDiff} changement(s) prêt(s)</span>` : '<span class="badge b-n">Aucun changement</span>';
  return `<div class="se-etat" id="se-etat" aria-live="polite">${etat}${a && !nErr && nDiff ? `<details class="se-diff"><summary>Voir les différences</summary>${tableDifferences(a.differences)}</details>` : ""}${a && a.alertes.length ? `<ul class="liste-controles">${a.alertes.slice(0, 3).map(x => `<li class="c-al">${esc(x)}</li>`).join("")}</ul>` : ""}</div>
      <div class="se-enregistrer">
        <fieldset class="se-mode"><legend>Enregistrer comme</legend>
          <label><input type="radio" name="se-mode" value="version" ${ed.mode === "version" ? "checked" : ""}> nouvelle version (v${ed.version + 1})</label>
          <label><input type="radio" name="se-mode" value="nouveau" ${ed.mode === "nouveau" ? "checked" : ""}> nouveau standard</label></fieldset>
        ${ed.mode === "nouveau" ? `<label>Nom <input id="se-nom" value="${esc(ed.nomNouveau)}" maxlength="60" placeholder="Ex. Client B"></label>` : `<label>Motif <input id="se-motif" value="${esc(ed.motif)}" maxlength="200" placeholder="Ex. Plages TS élargies"></label>`}
        <div class="boutons-ligne"><button type="button" id="se-annuler" ${ed.pile.length ? "" : "disabled"}>Annuler la dernière modification</button>
          <button type="button" id="se-quitter">Quitter</button>
          <button type="button" class="prim" id="se-enregistrer" ${a && !nErr && nDiff ? "" : "disabled"}>${ed.mode === "nouveau" ? "Créer le standard" : `Enregistrer la version ${ed.version + 1}`}</button></div></div>`;
}
function seAnalyser(immediat) {
  const ed = E.stdEd; if (!ed) return Promise.resolve();
  clearTimeout(ed.minuterie);
  return new Promise(ok => { ed.minuterie = setTimeout(async () => {
    const n = ++ed.demande;
    try {
      const r = await api("/api/standards/action", {action: "edition_apercu", proposition: ed.p});
      let ex = null;
      if (ed.onglet === "charte") try { ex = await api("/api/standards/charte-apercu", {charte: ed.p.charte}); } catch (_) { ex = null; }
      if (n !== ed.demande || E.stdEd !== ed) return ok();
      ed.analyse = r; ed.repere = ex; seRafraichirEtat();
    } catch (e) { if (n === ed.demande) { ed.analyse = {erreurs: [e.message], alertes: [], differences: []}; seRafraichirEtat(); } }
    ok();
  }, immediat ? 0 : 250); });
}
function seRafraichirEtat() {
  // Seuls le pied (état, différences, enregistrement) et les aperçus sont refaits : la saisie en cours garde le focus.
  const pied = document.querySelector(".std-editeur .se-pied");
  if (!pied) return;
  pied.innerHTML = piedEditeurStandard();
  brancherPiedStandard();
  seApercus();
}
function seEmpiler(entree) { E.stdEd.pile.push(entree); if (E.stdEd.pile.length > 200) E.stdEd.pile.shift(); }
function seStructure(action) {
  // Changement de structure (ajout, retrait, déplacement) : l'état précédent est gardé pour « Annuler ».
  seEmpiler({instantane: JSON.stringify(E.stdEd.p)}); action(E.stdEd.p); vueEditeurStandard(); seAnalyser();
}
function brancherEditeurStandard() {
  const ed = E.stdEd, v = $("#vue"), d = E.standards;
  const q = s => v.querySelector(s);
  q("#se-retour").onclick = () => {
    const sortir = () => { E.stdEd = null; vueStandards(); };
    if (seModifie()) confirmer("Quitter sans enregistrer ?", "Les modifications de cet écran seront perdues. Le standard reste tel qu'il était.", "Quitter sans enregistrer", sortir);
    else sortir();
  };
  v.querySelectorAll("[data-se-onglet]").forEach(b => b.onclick = () => { ed.onglet = b.dataset.seOnglet; vueEditeurStandard(); if (ed.onglet === "charte" || ed.onglet === "nommage") seAnalyser(true); });
  v.querySelectorAll("[data-se]").forEach(x => {
    x.onfocus = () => { if (ed.avant?.chemin !== x.dataset.se) ed.avant = {chemin: x.dataset.se, valeur: JSON.stringify(seChemin(ed.p, x.dataset.se) ?? "")}; };
    const poser = () => sePoser(ed.p, x.dataset.se, x.value);
    x.oninput = () => { poser(); seAnalyser(); };
    x.onchange = () => { poser(); const avant = ed.avant?.chemin === x.dataset.se ? ed.avant.valeur : undefined;
      if (avant !== undefined && avant !== JSON.stringify(x.value)) { seEmpiler({chemin: x.dataset.se, valeur: JSON.parse(avant)}); ed.avant = {chemin: x.dataset.se, valeur: JSON.stringify(x.value)}; }
      seAnalyser(); if (x.tagName === "SELECT") vueEditeurStandard(); };
    x.onkeydown = ev => { if (ev.key === "Enter" && x.tagName === "INPUT") { x.dispatchEvent(new Event("change")); } };
  });
  v.querySelectorAll("[data-se-bouger]").forEach(b => b.onclick = () => { const [partie, i, sens] = b.dataset.seBouger.split(":");
    seStructure(p => { const l = p.charte[partie], a = Number(i), c = a + Number(sens); [l[a], l[c]] = [l[c], l[a]]; }); });
  v.querySelectorAll("[data-se-retirer]").forEach(b => b.onclick = () => { const [partie, i] = b.dataset.seRetirer.split(":");
    seStructure(p => p.charte[partie].splice(Number(i), 1)); });
  v.querySelectorAll("[data-se-ajouter]").forEach(s => s.onchange = () => { const t = s.value; if (!t) return;
    seStructure(p => p.charte[s.dataset.seAjouter].push(JSON.parse(JSON.stringify(d.charte_meta.neufs[t])))); });
  const fam = q("#se-familles");
  if (fam) { fam.onfocus = () => { fam.dataset.avant = JSON.stringify(ed.p); };
    fam.oninput = () => { const seg = ed.p.charte.equipement.find(s => s.type === "famille_equipement");
      seg.valeurs = fam.value.split(/\r?\n/).filter(x => x.trim()).map(x => { const [code, libelle, types] = x.split(/;|\t/).map(y => (y || "").trim());
        return {code: (code || "").toUpperCase(), libelle: libelle || "", types: (types || "").toUpperCase().split(/[ ,;]+/).filter(Boolean)}; });
      seAnalyser(); };
    fam.onchange = () => { if (fam.dataset.avant && fam.dataset.avant !== JSON.stringify(ed.p)) seEmpiler({instantane: fam.dataset.avant}); }; }
  if (q("#se-composeur")) q("#se-composeur").onclick = () => modaleFormatRepere(d, (r, brique) => {
    const b = (r.bibliotheque.charte || []).find(x => x.ident === brique); fermerModale(); E.standards = {...E.standards, bibliotheque: r.bibliotheque};
    if (b) { seEmpiler({instantane: JSON.stringify(ed.p)});
      ed.p.charte = {ouvrage: b.ouvrage, equipement: b.equipement, separateur: b.separateur || "", longueur_max_repere: b.longueur_max_repere || d.charte_meta.longueur_max};
      ed.p.noms.charte = b.nom; }
    vueStandards(); seAnalyser(true);
  }, () => { fermerModale(); }, ed.p.charte);
  if (q("#se-filtre")) q("#se-filtre").oninput = ev => { ed.filtre = ev.target.value; vueEditeurStandard(); const f = q("#se-filtre") || $("#se-filtre"); f.focus(); f.setSelectionRange(99, 99); };
  if (q("#se-liste-ajouter")) q("#se-liste-ajouter").onclick = () => {
    const groupe = "lieux";                       // liste la plus courante ; modifiable dans la ligne ajoutée
    ed.filtre = ""; seStructure(p => p.listes.push({id: "", groupe, code: "", libelle: "", regroupement: "", supprimer: false}));
    $(`[data-se="listes.${ed.p.listes.length - 1}.code"]`)?.focus();
  };
  v.querySelectorAll("[data-se-supprimer]").forEach(b => b.onclick = () => { const i = Number(b.dataset.seSupprimer), x = ed.p.listes[i];
    if (!x.id) return seStructure(p => p.listes.splice(i, 1));            // ligne ajoutée ici : retirée sans autre question
    confirmer(`Supprimer « ${x.code} » de la liste ?`, "Elle ne sera plus proposée après l'enregistrement ; les ouvrages qui l'emploient la gardent.", "Supprimer",
      () => seStructure(p => { p.listes[i].supprimer = true; })); });
  v.querySelectorAll("[data-se-retablir]").forEach(b => b.onclick = () => seStructure(p => { p.listes[Number(b.dataset.seRetablir)].supprimer = false; }));
  brancherPiedStandard();
  seApercus();
  if (!ed.analyse) seAnalyser(true);
}
function brancherPiedStandard() {
  const ed = E.stdEd, v = document.querySelector(".std-editeur");
  if (!ed || !v) return;
  const q = s => v.querySelector(s);
  q("#se-quitter").onclick = () => q("#se-retour").click();
  v.querySelectorAll('input[name="se-mode"]').forEach(r => r.onchange = () => { ed.mode = r.value; vueEditeurStandard(); });
  if (q("#se-nom")) q("#se-nom").oninput = ev => { ed.nomNouveau = ev.target.value; };
  if (q("#se-motif")) q("#se-motif").oninput = ev => { ed.motif = ev.target.value; };
  q("#se-annuler").onclick = () => { const x = ed.pile.pop(); if (!x) return;
    if (x.instantane) ed.p = JSON.parse(x.instantane); else sePoser(ed.p, x.chemin, x.valeur);
    vueEditeurStandard(); seAnalyser(true); toast("Dernière modification annulée."); };
  q("#se-exporter").onclick = () => telecharger("standard&ident=" + encodeURIComponent(ed.ident));
  q("#se-importer").onclick = () => modaleImportStandard();
  q("#se-enregistrer").onclick = async () => {
    await seAnalyser(true);
    const a = ed.analyse;
    if (!a || a.erreurs.length || !a.differences.length) return toast(a && a.erreurs.length ? "Corrigez d'abord les erreurs signalées en bas de l'écran." : "Aucun changement à enregistrer.", true);
    if (ed.mode === "version" && (ed.motif || "").trim().length < 5) { ed.motif = ed.motif || "Modifié dans OGIAS"; }
    try {
      const r = await api("/api/standards/action", {action: "appliquer_modifications", empreinte: a.empreinte, confirmer: true,
                                                    mode: ed.mode, nom: ed.nomNouveau, motif: ed.motif});
      E.standards = r; E.standardSel = r.ident; E.stdEd = null; vueStandards();
      toast(`Standard enregistré : ${r.standards.find(s => s.ident === r.ident)?.nom || ""} v${r.standards.find(s => s.ident === r.ident)?.version || ""}. Les ouvrages existants ne changent pas.` + (r.alertes?.length ? " " + r.alertes.join(" ") : ""));
    } catch (e) { toast(e.message, true); }
  };
}
function seApercus() {
  const ed = E.stdEd, q = s => document.querySelector(".std-editeur " + s);
  if (ed.onglet === "charte" && ed.repere) { const z = q("#se-repere");
    if (z) z.innerHTML = ed.repere.erreur ? `<span class="std-erreur">${esc(ed.repere.erreur)}</span>` : `Repère d'exemple : <b class="mono">${esc(ed.repere.exemple.equipement)}</b> · nom : <span class="mono">${esc(ed.repere.noms?.echange || "")}</span>`; }
  if (ed.onglet === "nommage" && q("#se-noms")) {
    api("/api/standards/nommage-apercu", {nommage: ed.p.nommage, charte: ""}).then(r => { const z = $("#se-noms"); if (z) z.innerHTML = r.erreur ? `<span class="std-erreur">${esc(r.erreur)}</span>` : `Exemple : échange <span class="mono">${esc(r.apercu.echange)}</span> · E/S <span class="mono">${esc(r.apercu.es)}</span> · interne <span class="mono">${esc(r.apercu.interne)}</span>`; }).catch(() => {});
  }
}
/* Import d'un classeur de standard : contrôle complet (rien n'est écrit en cas d'erreur, messages par onglet et par
   ligne), aperçu des différences, application seulement après confirmation explicite. */
function modaleImportStandard() {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Importer le fichier modifié (standard)</h2>
    <p>Classeur exporté depuis OGIAS (« Exporter pour modifier »), puis modifié. Il est entièrement contrôlé et comparé au standard en service : rien n'est enregistré avant « Appliquer ». Une nouvelle version (ou un nouveau standard) est créée ; les ouvrages existants ne changent pas.</p></div>
    <div class="boite-corps"><div class="v30-file-select"><label for="si-f" class="v30-file-button">Choisir le classeur modifié…</label><input type="file" id="si-f" accept=".xlsx" aria-label="Sélectionner le classeur du standard"><span id="si-nom" role="status" aria-live="polite">Aucun fichier sélectionné</span></div>
      <div id="si-res" class="si-res"></div><div class="erreur-form" id="si-err"></div></div>
    <div class="boite-pied"><span class="gauche" id="si-bilan"></span><button data-fermer>Annuler</button><button class="prim" id="si-ok" disabled>Appliquer</button></div>`, true);
  let analyse = null;
  const q = s => m.querySelector(s);
  const ligneErreur = x => { const i = x.indexOf(" : "); return `<li class="c-err">${i > 0 ? `<b>${esc(x.slice(0, i))}</b> : ${esc(x.slice(i + 3))}` : esc(x)}</li>`; };
  const etatBouton = () => { q("#si-ok").disabled = !analyse || !analyse.integrable || analyse.erreurs.length > 0 || !q("#si-relu")?.checked; };
  q("#si-f").onchange = async ev => {
    q("#si-nom").textContent = ev.target.files[0]?.name || "Aucun fichier sélectionné";
    q("#si-err").textContent = ""; analyse = null; etatBouton();
    q("#si-res").innerHTML = '<div class="vide">Lecture et contrôle du classeur…</div>';
    try {
      analyse = await api("/api/standards/action", {action: "importer_apercu", ...(await lireFichier(ev.target))});
      const n = {}; analyse.differences.forEach(x => n[x.action] = (n[x.action] || 0) + 1);
      q("#si-bilan").innerHTML = analyse.erreurs.length ? `<span class="badge b-err">${analyse.erreurs.length} erreur(s) bloquante(s)</span>`
        : Object.entries(n).map(([k, v]) => `<span class="badge ${(ACTION_DIFF[k] || ["b-n"])[0]}">${v} ${k}(s)</span>`).join(" ") || '<span class="badge b-n">aucune différence</span>';
      const cible = analyse.nouveau ? `Standard inconnu sur ce poste : il sera créé sous le nom « ${esc(analyse.nom)} ».`
        : `Standard en service : <b>${esc(analyse.standard.nom)}</b> v${esc(String(analyse.standard.version))}.`;
      const renomme = !analyse.nouveau && analyse.nom !== analyse.standard.nom;
      q("#si-res").innerHTML = `<p>${cible}</p>`
        + (analyse.erreurs.length ? `<div class="bloc"><div class="bloc-tete"><h3>Erreurs bloquantes : rien ne sera enregistré</h3><span class="aide">corrigez le classeur (onglet et ligne indiqués) puis importez-le de nouveau</span></div><ul class="liste-controles">${analyse.erreurs.map(ligneErreur).join("")}</ul></div>` : "")
        + (analyse.alertes.length ? `<ul class="liste-controles">${analyse.alertes.map(x => `<li class="c-al">${esc(x)}</li>`).join("")}</ul>` : "")
        + (analyse.erreurs.length ? "" : tableDifferences(analyse.differences))
        + (analyse.integrable ? `<fieldset class="se-mode"><legend>Enregistrer comme</legend>
            ${analyse.nouveau ? "" : `<label><input type="radio" name="si-mode" value="version" ${renomme || analyse.exemple ? "" : "checked"}> nouvelle version de « ${esc(analyse.standard.nom)} » (v${analyse.standard.version + 1})</label>`}
            <label><input type="radio" name="si-mode" value="nouveau" ${analyse.nouveau || renomme || analyse.exemple ? "checked" : ""}> nouveau standard</label></fieldset>
          <div class="champs"><label for="si-nom-std">Nom du nouveau standard</label><input id="si-nom-std" maxlength="60" value="${esc(analyse.nouveau || renomme ? analyse.nom : analyse.nom + " (copie)")}">
          <label for="si-motif">Motif de la nouvelle version</label><input id="si-motif" maxlength="200" value="${esc(analyse.motif || "Classeur Excel importé")}"></div>
          <label class="case"><input type="checkbox" id="si-relu"> J'ai relu les différences ; je confirme leur application.</label>` : "");
      if (q("#si-relu")) q("#si-relu").onchange = etatBouton;
      etatBouton();
    } catch (e) { q("#si-res").innerHTML = ""; q("#si-err").textContent = e.message; }
  };
  q("#si-ok").onclick = async () => {
    const mode = m.querySelector('input[name="si-mode"]:checked')?.value || "nouveau";
    try {
      const r = await api("/api/standards/action", {action: "appliquer_modifications", empreinte: analyse.empreinte, confirmer: true, mode,
                                                    nom: q("#si-nom-std").value, motif: q("#si-motif").value});
      fermerModale(); E.standards = r; E.standardSel = r.ident; E.stdEd = null; vueStandards();
      toast("Classeur appliqué : " + (r.standards.find(s => s.ident === r.ident)?.nom || "") + " v" + (r.standards.find(s => s.ident === r.ident)?.version || "") + ". Les ouvrages existants ne changent pas." + (r.alertes?.length ? " " + r.alertes.join(" ") : ""));
    } catch (e) { q("#si-err").textContent = e.message; }
  };
}
/* Gammes de matériel de l'atelier (22/11) : chaque client a un automate différent. L'atelier déclare une fois la
   gamme (texte de reconnaissance, racks, cartes) ; OGIAS calcule ensuite racks, cartes, nomenclature et contrôles
   comme pour une gamme livrée. Les listes se saisissent une ligne par élément (copier-coller depuis Excel accepté). */
function blocGammesMateriel(d) {
  if (!d) return "";
  const lignes = d.gammes.map(g => `<tr class="cliquable" data-gm="${esc(g.ident)}" tabindex="0"><td><b class="mono">${esc(g.code)}</b>${g.livree ? ' <span class="badge b-ok">Livrée</span>' : ""}</td><td>${esc(g.nom)}</td><td>${esc(g.constructeur)}</td><td class="mono">${esc(g.motifs.join(", "))}</td>
    <td>${d.natures.map(n => `<span class="tag p-${n}">${n} ${g.cartes_par_nature[n]}</span>`).join(" ")}</td><td class="num">${g.racks.length}</td></tr>`).join("");
  const ouv = d.ouvrage && d.ouvrage.automate && !d.ouvrage.gamme ? `<div class="avert" id="gm-ouvrage">L'automate de l'ouvrage ouvert, <b>${esc(d.ouvrage.automate)}</b>, n'appartient à aucune gamme décrite : déclarez sa gamme pour qu'OGIAS propose son matériel. <button type="button" class="lien" id="gm-pour-ouvrage">Déclarer cette gamme…</button></div>` : "";
  return `<div class="bloc std-gammes"><div class="bloc-tete"><h2>Gammes de matériel</h2>
    <div class="boutons-ligne"><button type="button" id="gm-nouvelle">Déclarer une gamme…</button></div></div>
    <p class="aide">Gammes livrées : ${d.livrees.map(esc).join(", ")}. Pour tout autre automate (Wago, Allen-Bradley, Omron…), déclarez une fois sa gamme : le texte qui la reconnaît dans le champ Automate de l'ouvrage, ses racks et ses cartes d'E/S. OGIAS calcule ensuite les racks, les cartes, la nomenclature et les contrôles comme pour une gamme livrée.</p>
    ${ouv}
    ${d.gammes.length ? `<table data-o-tableau="sans-selection" data-o-cle="gammes-materiel"><thead><tr><th>Code</th><th>Gamme</th><th>Constructeur</th><th>Reconnue par</th><th>Cartes</th><th class="num">Racks</th></tr></thead><tbody>${lignes}</tbody></table>`
      : '<div class="vide-bloc">Aucune gamme déclarée par l\'atelier.</div>'}</div>`;
}
function brancherGammesMateriel() {
  const d = E.gammesMateriel; if (!d) return;
  if ($("#gm-nouvelle")) $("#gm-nouvelle").onclick = () => modaleGamme(null);
  if ($("#gm-pour-ouvrage")) $("#gm-pour-ouvrage").onclick = () => modaleGamme(null, d.ouvrage.automate);
  document.querySelectorAll("[data-gm]").forEach(r => { r.onkeydown = ev => { if (ev.key === "Enter") r.click(); };
    r.onclick = () => modaleGamme(d.gammes.find(g => g.ident === r.dataset.gm)); });
  if (E.gammePourAutomate) { const a = E.gammePourAutomate; E.gammePourAutomate = ""; modaleGamme(null, a); }
}
const gmLignes = texte => texte.split(/\r?\n/).map(l => l.split(/\t|;/).map(x => x.trim())).filter(x => x[0]);
function modaleGamme(g, automate) {
  const d = E.gammesMateriel;
  const lignes = (liste, f) => (liste || []).map(f).join("\n");
  const motifProp = automate ? automate.replace(/^[A-Za-z]{2,4}\s*-\s*/, "").toUpperCase() : "";
  const lecture = !!g?.livree;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${g ? `Gamme ${esc(g.code)}${lecture ? " (livrée, lecture seule)" : ""}` : "Déclarer une gamme de matériel"}</h2>
    ${lecture ? `<p>${esc(g.statut)}</p><details class="gm-sources"><summary>Sources (${g.sources.length})</summary><ul>${g.sources.map(s => `<li class="mono">${esc(s)}</li>`).join("")}</ul></details>${g.extension ? `<p class="aide">${esc(g.extension)}</p>` : ""}` : ""}
    <p ${lecture ? "hidden" : ""}>Une ligne par élément ; colonnes séparées par un point-virgule ou une tabulation (copier-coller depuis Excel accepté). Les références et capacités sont celles de la documentation du constructeur : OGIAS ne les devine pas et les marque « à vérifier ».</p></div>
    <div class="boite-corps std-formulaire gm-formulaire">
     <label for="gm-code">Code de la gamme</label><input id="gm-code" maxlength="12" class="mono" value="${esc(g?.code || motifProp.slice(0, 12))}" placeholder="Ex. S7-1500">
     <label for="gm-nom">Nom</label><input id="gm-nom" maxlength="60" value="${esc(g?.nom || "")}" placeholder="Ex. Siemens S7-1500">
     <label for="gm-constructeur">Constructeur</label><input id="gm-constructeur" maxlength="40" value="${esc(g?.constructeur || "")}">
     <label for="gm-motifs">Reconnue quand le champ Automate de l'ouvrage contient (un texte par ligne)</label><textarea id="gm-motifs" rows="2" class="mono">${esc(g ? g.motifs.join("\n") : motifProp)}</textarea>
     <label for="gm-cpu">Emplacements pris par le processeur dans le rack local</label><input id="gm-cpu" type="number" min="0" max="4" value="${g ? g.emplacements_cpu : 1}">
     <label for="gm-racks">Racks : référence ; nombre d'emplacements</label><textarea id="gm-racks" rows="3" class="mono" placeholder="Rail 160 mm ; 8">${esc(lignes(g?.racks, r => `${r.reference} ; ${r.positions}`))}</textarea>
     <label for="gm-cartes">Cartes d'E/S : référence ; nature (ET, ST, EA, SA) ; voies ; description</label><textarea id="gm-cartes" rows="7" class="mono" placeholder="DI 32x24VDC ; ET ; 32 ; 32 entrées TOR">${esc(lignes(g?.cartes, c => `${c.reference} ; ${c.nature} ; ${c.voies}${c.description ? " ; " + c.description : ""}`))}</textarea>
     <label for="gm-defaut">Carte par défaut quand une nature en a plusieurs : nature ; référence</label><textarea id="gm-defaut" rows="2" class="mono" placeholder="ET ; DI 32x24VDC">${esc(lignes(Object.entries(g?.defaut || {}), ([n, r]) => `${n} ; ${r}`))}</textarea>
     <label for="gm-cpus">Processeurs (facultatif) : référence ; description</label><textarea id="gm-cpus" rows="2" class="mono">${esc(lignes(g?.processeurs, x => `${x.reference}${x.description ? " ; " + x.description : ""}`))}</textarea>
     <label for="gm-alims">Alimentations (facultatif) : référence ; description</label><textarea id="gm-alims" rows="2" class="mono">${esc(lignes(g?.alimentations, x => `${x.reference}${x.description ? " ; " + x.description : ""}`))}</textarea>
     <label for="gm-remarque">Remarque (source, version du catalogue…)</label><input id="gm-remarque" maxlength="300" value="${esc(g?.remarque || "")}">
     <div class="erreur-form" id="gm-err" role="alert"></div></div>
    <div class="boite-pied">${lecture ? '<button type="button" data-fermer>Fermer</button>' : `${g ? '<button type="button" class="danger gauche" id="gm-supprimer">Supprimer la gamme</button>' : ""}<button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="gm-ok">${g ? "Enregistrer les modifications" : "Déclarer la gamme"}</button>`}</div>`, true);
  if (lecture) { m.querySelectorAll(".gm-formulaire input, .gm-formulaire textarea").forEach(x => { x.readOnly = true; }); return; }
  const v = id => m.querySelector(id).value;
  const gamme = () => ({code: v("#gm-code"), nom: v("#gm-nom"), constructeur: v("#gm-constructeur"),
    motifs: v("#gm-motifs").split(/\r?\n|,/).map(x => x.trim()).filter(Boolean), emplacements_cpu: v("#gm-cpu"),
    racks: gmLignes(v("#gm-racks")).map(([reference, positions]) => ({reference, positions})),
    cartes: gmLignes(v("#gm-cartes")).map(([reference, nature, voies, description]) => ({reference, nature, voies, description})),
    defaut: Object.fromEntries(gmLignes(v("#gm-defaut")).map(([n, r]) => [n.toUpperCase(), r])),
    processeurs: gmLignes(v("#gm-cpus")).map(([reference, description]) => ({reference, description})),
    alimentations: gmLignes(v("#gm-alims")).map(([reference, description]) => ({reference, description})), remarque: v("#gm-remarque")});
  const agir = async (corps, message) => {
    try { E.gammesMateriel = await api("/api/gammes-materiel/action", corps); fermerModale(); toast(message); vueStandards(); }
    catch (e) { m.querySelector("#gm-err").textContent = e.message; }
  };
  m.querySelector("#gm-ok").onclick = () => agir({action: "enregistrer", ident: g?.ident || "", gamme: gamme()},
    g ? "Gamme modifiée : les ouvrages gardent les cartes déjà retenues." : "Gamme déclarée : OGIAS propose désormais le matériel des ouvrages de cet automate.");
  if (m.querySelector("#gm-supprimer")) m.querySelector("#gm-supprimer").onclick = () => confirmer("Supprimer cette gamme ?", `La gamme ${g.code} ne sera plus reconnue. Les ouvrages gardent les cartes déjà retenues ; leur matériel ne sera plus recalculé.`, "Supprimer",
    () => agir({action: "supprimer", ident: g.ident}, "Gamme supprimée."));
}
/* Formats d'export appris (22/11) : OGIAS ouvert à tout constructeur. L'atelier fait apprendre une fois le format
   d'un fichier exporté par l'outil du constructeur (liste des E/S physiques) ; OGIAS exporte ensuite chaque ouvrage
   dans ce format, relit le fichier pour le contrôler, et le déclare conforme au format qualifié après un premier
   essai réel confirmé. Un format appris ne se modifie pas : on en apprend un autre. */
const faQualif = f => f.qualifie ? `<span class="badge b-ok" title="${esc(f.qualification.compte_rendu)}">Qualifié · ${esc(f.qualification.version)}</span>` : '<span class="badge b-al">Non qualifié</span>';
function blocFormatsAppris(d) {
  if (!d) return "";
  const lignes = d.formats.map(f => `<tr class="cliquable" data-fa="${esc(f.ident)}" tabindex="0"><td><b>${esc(f.nom)}</b></td><td>${esc(f.nature_libelle)}</td><td><b>${esc(f.logiciel)}</b></td><td class="mono">${esc(f.fichier_origine || "—")}</td><td>${faQualif(f)}</td>
    <td>${!d.ouvert ? "—" : !f.retenu ? `<span class="badge b-al" title="${esc(f.motif_non_retenu)}">Autre logiciel</span>` : f.controle?.pret ? '<span class="badge b-ok">Contrôle réussi</span>' : `<span class="badge b-err" title="${esc(f.controle?.statut || "")}">Export impossible</span>`}</td></tr>`).join("");
  const livres = d.livres.map(f => `<tr><td><b>${esc(f.nom)}</b></td><td>${esc(d.natures[f.nature])}</td><td><b>${esc(f.logiciel)}</b></td><td colspan="2"><span class="aide">Format livré avec OGIAS</span></td><td>—</td></tr>`).join("");
  return `<div class="bloc std-formats"><div class="bloc-tete"><h2>Formats d'export appris</h2></div>
    <p class="aide">OGIAS n'est lié à aucun constructeur. Pour la <b>liste des E/S physiques</b> (automate), la <b>télétransmission</b> (supervision) et l'<b>IHM</b>, donnez une fois un fichier exporté par l'outil (n'importe quel projet) : OGIAS apprend ses colonnes, la forme des adresses et les valeurs attendues, puis exporte chaque ouvrage dans ce format. Chaque export est relu et contrôlé ; après un premier essai réel confirmé, le format est <b>qualifié</b>.</p>
    <table data-o-tableau="sans-selection" data-o-cle="formats-appris"><thead><tr><th>Format</th><th>Fichier</th><th>Logiciel cible</th><th>Exemple d'origine</th><th>Qualification</th><th>Pour l'ouvrage ouvert</th></tr></thead><tbody>${lignes}${livres}</tbody></table></div>`;
}
/* Rapprochement d'un projet existant (V1-6-02, V1-6-05) : pour chaque information attendue, la variable source du programme
   existant que propose OGIAS, avec son niveau de confiance et sa raison. Rien n'est confirmé sans geste humain ; la
   confirmation en lot ne retient que les confiances élevées, elle est tracée et annulable. */
function vueRapprochement() {
  Coque.ruban(null);
  const d = E.rapprochement, b = d.bilan, filtre = E.rapFiltre || "", page = E.rapPage || 0, PAGE = 100;
  const etats = ["Validée", "À compléter", "Sans source", "Incohérence", "Non accessible"];
  const visibles = d.lignes.filter(l => !filtre || l.statut === filtre);
  const pages = Math.max(1, Math.ceil(visibles.length / PAGE)), p = Math.min(page, pages - 1);
  const classeStatut = s => ({"Validée": "b-ok", "Incohérence": "b-err", "Non accessible": "b-n"}[s] || "b-al");
  const confiance = l => !l.variable_source ? "—" : l.confiance
    ? `<span class="badge ${l.confiance === "élevée" ? "b-ok" : "b-al"}" title="${esc(l.raison)}">${esc(l.confiance === "élevée" ? "Confiance élevée" : "À rapprocher manuellement")}</span> <small class="aide">${esc(l.raison)}</small>`
    : `<small class="aide">${esc(l.origine || "Association manuelle")}</small>`;
  const ligne = l => {
    const cle = `data-eq="${esc(l.ident_eq)}" data-cle="${esc(l.cle)}"`;
    const actions = l.non_accessible ? `<span class="aide">${esc(l.motif_non_accessible)}</span> <button type="button" data-rap="rouvrir" ${cle}>Rouvrir</button>` : !l.variable_source
      ? (l.candidats.length ? `<select data-rap-assoc ${cle} aria-label="Associer une variable à ${esc(l.nom_standard)}"><option value="">Associer…</option>${l.candidats.map(c => `<option value="${esc(c.variable)}">${esc(c.variable)} · ${c.score}/100</option>`).join("")}</select>` : "")
      : `${l.fonction_validee ? `<button type="button" data-rap="retirer_confirmation" ${cle}>Retirer la confirmation</button>` : `<button type="button" class="prim" data-rap="confirmer" ${cle}>Confirmer</button>`}
         <button type="button" data-rap-acces ${cle} aria-label="Accès de ${esc(l.nom_standard)}">${l.acces_verifie ? "Accès vérifié" : "Accès…"}</button>
         <button type="button" data-rap="dissocier" ${cle} aria-label="Dissocier ${esc(l.variable_source)}">Dissocier</button>`;
    const nonAcc = l.non_accessible ? "" : `<button type="button" class="lien" data-rap-nonacc ${cle} aria-label="Déclarer ${esc(l.nom_standard)} non accessible">Non accessible…</button>`;
    return `<tr data-rap-ligne="${esc(l.nom_standard)}"><td class="mono">${esc(l.nom_standard)}<br><small class="aide">${esc(l.repere)} · ${esc(l.information)}</small></td>
      <td class="mono">${esc(l.variable_source || "—")}${l.adresse_source ? `<br><small class="aide">${esc(l.adresse_source)}</small>` : ""}</td>
      <td>${confiance(l)}</td><td><span class="badge ${classeStatut(l.statut)}" title="${esc(l.motif)}">${esc(l.fonction_validee && l.statut === "À compléter" ? "Fonction confirmée" : l.statut)}</span></td>
      <td class="rap-actions">${actions} ${nonAcc}</td></tr>`;
  };
  const sansEquipement = !d.equipements, sansTable = d.equipements && !d.lignes.length;
  $("#vue").innerHTML = `<section class="contenu rapprochement">
   <div class="std-intro"><p>Le programme existant est relu ligne à ligne : pour chaque information que l'ouvrage doit télétransmettre, OGIAS propose la variable du programme qui la porte, avec son niveau de confiance et sa raison. <b>Rien n'est appliqué sans votre confirmation.</b> ${d.variables} variable(s) importée(s), ${d.equipements} équipement(s) déclaré(s).</p></div>
   ${d.detectes.length ? `<div class="bloc"><div class="bloc-tete"><h2>Équipements détectés dans les noms (${d.detectes.length})</h2>
     <div class="boutons-ligne"><button type="button" class="prim" id="rap-detectes">Choisir et déclarer…</button></div></div>
     <p class="aide">Trouvés dans les noms des variables importées, jamais créés sans votre accord.</p></div>` : ""}
   ${d.lignes.length ? `<div class="bloc"><div class="bloc-tete"><h2>Rapprochement des informations</h2><div class="boutons-ligne">
     <button type="button" id="rap-proposer">Proposer les associations</button>
     <button type="button" class="prim" id="rap-lot" ${d.confirmables ? "" : "disabled"} title="${d.confirmables ? "Confirme en un geste les lignes de confiance élevée ; annulable" : "Aucune ligne de confiance élevée à confirmer"}">Confirmer en lot · ${d.confirmables}</button></div></div>
     <div class="compteurs" role="group" aria-label="Filtrer par état"><span class="chip ${filtre ? "" : "on"}" data-rap-etat="">Toutes<b>${d.lignes.length}</b></span>${etats.filter(s => b[s] || filtre === s).map(s => `<span class="chip ${filtre === s ? "on" : ""}" data-rap-etat="${esc(s)}">${esc(s)}<b>${b[s] || 0}</b></span>`).join("")}</div>
     ${d.cloture.length ? `<details class="rap-cloture"><summary>Avant de valider l'ouvrage : ${d.cloture.length} point(s) à traiter</summary><ul>${d.cloture.map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : '<p class="aide"><span class="badge b-ok">Table close</span> Toutes les informations sont validées ou déclarées non accessibles.</p>'}
     ${d.lots.length ? `<p class="aide">Confirmations en lot : ${d.lots.map(x => `n° ${x.id} (${x.n} ligne(s), ${esc(x.le.replace("T", " ").slice(0, 16))}) <button type="button" class="lien" data-rap-annuler="${x.id}">Annuler ce lot</button>`).join(" · ")}</p>` : ""}
     <table data-o-tableau="sans-selection" data-o-cle="rapprochement"><thead><tr><th>Information attendue</th><th>Variable du programme</th><th>Confiance et raison</th><th>État</th><th>Action</th></tr></thead>
      <tbody>${visibles.slice(p * PAGE, (p + 1) * PAGE).map(ligne).join("") || '<tr><td colspan="5"><div class="vide">Aucune ligne dans cet état.</div></td></tr>'}</tbody></table>
     ${pages > 1 ? `<div class="ligne-actions" style="display:flex;gap:10px;align-items:center;justify-content:space-between;margin-top:10px"><button type="button" id="rap-prec" ${p ? "" : "disabled"}>← Précédent</button><span>Page ${p + 1} / ${pages}</span><button type="button" id="rap-suiv" ${p < pages - 1 ? "" : "disabled"}>Suivant →</button></div>` : ""}</div>`
    : `<div class="bloc"><div class="bloc-tete"><h2>${sansEquipement ? "Aucun équipement déclaré" : "Table non construite"}</h2></div>
     <p class="aide">${sansEquipement ? "Déclarez d'abord les équipements du programme existant (équipements détectés ci-dessus, ou saisie dans Équipements)." : "Construisez la table : une ligne par information attendue de chaque équipement."}</p>
     ${sansEquipement ? "" : '<div class="boutons-ligne"><button type="button" class="prim" id="rap-construire">Construire la table</button></div>'}</div>`}
  </section>`;
  const agir = async (corps, message) => {
    try { E.rapprochement = await api("/api/rapprochement/action", corps); if (message) toast(message); vueRapprochement(); }
    catch (e) { toast(e.message, true); }
  };
  document.querySelectorAll("[data-rap]").forEach(bt => bt.onclick = () => agir({action: bt.dataset.rap, ident_eq: bt.dataset.eq, cle: bt.dataset.cle},
    {confirmer: "Fonction confirmée.", retirer_confirmation: "Confirmation retirée.", dissocier: "Variable dissociée.", rouvrir: "Ligne rouverte."}[bt.dataset.rap]));
  document.querySelectorAll("[data-rap-nonacc]").forEach(bt => bt.onclick = () => {
    const m = ouvrirModale(`<div class="boite-tete"><h2>Information non accessible</h2><p>Décision motivée : l'information n'existe pas dans le programme (absente, non câblée, à créer lors des travaux). Aucune adresse n'est inventée.</p></div>
      <div class="boite-corps std-formulaire"><label for="na-motif">Pourquoi n'est-elle pas accessible ?</label><input id="na-motif" maxlength="200"><div class="erreur-form" id="na-err" role="alert"></div></div>
      <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="na-ok">Déclarer non accessible</button></div>`);
    m.querySelector("#na-ok").onclick = () => { const motif = m.querySelector("#na-motif").value.trim(); if (!motif) return m.querySelector("#na-err").textContent = "Indiquez le motif.";
      fermerModale(); agir({action: "non_accessible", ident_eq: bt.dataset.eq, cle: bt.dataset.cle, motif}, "Information déclarée non accessible."); };
  });
  document.querySelectorAll("[data-rap-acces]").forEach(bt => bt.onclick = () => {
    const l = d.lignes.find(x => x.ident_eq === bt.dataset.eq && x.cle === bt.dataset.cle); if (!l) return;
    const m = ouvrirModale(`<div class="boite-tete"><h2>Accès TOPKAPI · ${esc(l.nom_standard)}</h2><p>Adresse ou tag effectivement utilisé pour l'acquisition, et protocole. « Vérifié » atteste que l'accès a été essayé dans l'outil de supervision ; modifier l'adresse ou le protocole retire cette attestation.</p></div>
      <div class="boite-corps std-formulaire"><label for="ac-adr">Adresse ou tag d'acquisition${l.adresse_source ? ` (vide : adresse de la source ${esc(l.adresse_source)})` : ""}</label><input id="ac-adr" class="mono" maxlength="80" value="${esc(l.adresse_acquisition)}">
       <label for="ac-proto">Protocole</label><select id="ac-proto"><option value="">Celui de l'ouvrage</option>${d.protocoles.map(x => `<option ${x === l.protocole ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>
       <label><input type="checkbox" id="ac-ver" ${l.acces_verifie ? "checked" : ""}> Accès vérifié dans l'outil de supervision</label><div class="erreur-form" id="ac-err" role="alert"></div></div>
      <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="ac-ok">Enregistrer</button></div>`);
    m.querySelector("#ac-ok").onclick = async () => {
      try { E.rapprochement = await api("/api/rapprochement/action", {action: "acces", ident_eq: l.ident_eq, cle: l.cle, adresse_acquisition: m.querySelector("#ac-adr").value,
              protocole: m.querySelector("#ac-proto").value, verifie: m.querySelector("#ac-ver").checked}); fermerModale(); toast("Accès enregistré."); vueRapprochement(); }
      catch (e) { m.querySelector("#ac-err").textContent = e.message; }
    };
  });
  document.querySelectorAll("[data-rap-assoc]").forEach(s => s.onchange = () => s.value && agir({action: "associer", ident_eq: s.dataset.eq, cle: s.dataset.cle, variable: s.value}, "Variable associée : à confirmer."));
  document.querySelectorAll("[data-rap-etat]").forEach(c => c.onclick = () => { E.rapFiltre = c.dataset.rapEtat; E.rapPage = 0; vueRapprochement(); });
  document.querySelectorAll("[data-rap-annuler]").forEach(bt => bt.onclick = () => confirmer("Annuler cette confirmation en lot ?", "Chaque ligne encore confirmée avec la même source redevient « à confirmer ».", "Annuler le lot",
    () => agir({action: "annuler_lot", id: bt.dataset.rapAnnuler}, "Lot annulé.")));
  if ($("#rap-proposer")) $("#rap-proposer").onclick = () => agir({action: "proposer"}, "Associations proposées : aucune n'est confirmée.");
  if ($("#rap-lot")) $("#rap-lot").onclick = () => confirmer(`Confirmer ${d.confirmables} ligne(s) ?`, "Seules les lignes de confiance élevée sont confirmées. L'opération est tracée et annulable.", "Confirmer en lot",
    () => agir({action: "lot"}, "Confirmation en lot faite : elle reste annulable."));
  if ($("#rap-construire")) $("#rap-construire").onclick = () => agir({action: "construire"}, "Table construite.");
  if ($("#rap-prec")) $("#rap-prec").onclick = () => { E.rapPage = p - 1; vueRapprochement(); };
  if ($("#rap-suiv")) $("#rap-suiv").onclick = () => { E.rapPage = p + 1; vueRapprochement(); };
  if ($("#rap-detectes")) $("#rap-detectes").onclick = () => {
    const m = ouvrirModale(`<div class="boite-tete"><h2>Équipements détectés</h2><p>Cochez ceux qui existent réellement : ils sont déclarés dans l'ouvrage.</p></div>
      <div class="boite-corps"><table><thead><tr><th></th><th>Équipement</th><th>Variables trouvées</th></tr></thead><tbody>${d.detectes.map(x => `<tr><td><input type="checkbox" data-det="${esc(x.cle)}" checked aria-label="Déclarer ${esc(x.type)}${esc(x.numero)}"></td>
        <td><b>${esc(x.type)}${esc(x.numero)}</b> · ${esc(x.designation)} (SE ${esc(x.se)})</td><td class="mono">${x.noms.map(esc).join(" · ")}</td></tr>`).join("")}</tbody></table></div>
      <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="det-ok">Déclarer les équipements cochés</button></div>`, true);
    m.querySelector("#det-ok").onclick = () => { const cles = [...m.querySelectorAll("[data-det]:checked")].map(x => x.dataset.det); fermerModale(); agir({action: "detectes", cles}, "Équipements déclarés."); };
  };
}
/* Onglet « Apprentissage des formats » : on exporte depuis l'outil du constructeur, on importe le fichier ici, on dit
   de quel format il s'agit ; OGIAS exporte ensuite chaque ouvrage dans ce format. */
function vueApprentissage() {
  Coque.ruban(null);
  const d = E.formatsAppris || {formats: [], livres: [], natures: {}};
  const q = d.formats.filter(f => f.qualifie).length;
  $("#vue").innerHTML = `<section class="contenu apprentissage">
   <div class="std-intro"><p>OGIAS n'est lié à aucun constructeur : il apprend le format de chaque outil à partir d'un fichier que <b>vous</b> exportez. Seuls trois fichiers sont concernés : la <b>liste des E/S physiques</b> de chaque automate, la <b>télétransmission</b> de chaque supervision et l'<b>IHM</b>.</p></div>
   <ol class="ap-etapes" aria-label="Parcours d'apprentissage">
    <li><span class="ap-num">1</span><div><b>Exportez</b><p>Dans le logiciel du constructeur (Control Expert, TIA Portal, TOPKAPI…), exportez la table de variables d'un projet quelconque.</p></div></li>
    <li><span class="ap-num">2</span><div><b>Importez</b><p>Déposez ce fichier dans OGIAS (CSV, TXT ou classeur Excel). Rien n'est enregistré à ce stade.</p></div></li>
    <li><span class="ap-num">3</span><div><b>Dites de quel format il s'agit</b><p>Nature du fichier, logiciel cible, contenu de chaque colonne, forme des adresses : vous confirmez, OGIAS apprend.</p></div></li>
    <li><span class="ap-num">4</span><div><b>Qualifiez</b><p>Après un premier essai réel dans l'outil, le format est « qualifié » : chaque export suivant est contrôlé automatiquement.</p></div></li></ol>
   <div class="boutons-ligne ap-action"><button type="button" class="prim" id="fa-apprendre">Importer un fichier et apprendre son format…</button>
    <span class="aide">${d.formats.length} format(s) appris dont ${q} qualifié(s)</span></div>
   ${blocFormatsAppris(d)}</section>`;
  brancherFormatsAppris();
}
function brancherFormatsAppris() {
  const recharger = (r, message) => { E.formatsAppris = r; toast(message); vueApprentissage(); };
  const action = async (corps, message) => { try { const r = await api("/api/formats-appris/action", corps); fermerModale(); recharger(r, message); } catch (e) { toast(e.message, true); } };
  if ($("#fa-apprendre")) $("#fa-apprendre").onclick = () => modaleApprendreFormat(recharger);
  document.querySelectorAll("[data-fa]").forEach(r => { r.onkeydown = ev => { if (ev.key === "Enter") r.click(); };
    r.onclick = () => {
      const d = E.formatsAppris, f = d.formats.find(x => x.ident === r.dataset.fa); if (!f) return;
      const table = (titre, t) => `<tr><th>${titre}</th>${f.cles.map(n => `<td class="mono">${esc(t[n] || "—")}</td>`).join("")}</tr>`;
      const m = ouvrirModale(`<div class="boite-tete"><h2>${esc(f.nom)}</h2><p>${esc(f.nature_libelle)} pour <b>${esc(f.logiciel)}</b> · appris le ${esc(f.cree_le)} depuis ${esc(f.fichier_origine || "un exemple")} · ${f.type_fichier === "xlsx" ? `classeur Excel, feuille « ${esc(f.feuille)} », autres feuilles : ${f.autres_feuilles === "conserver" ? "conservées" : "vidées"}` : `${esc(f.encodage)} · ${esc(f.separateur)}`}</p></div>
        <div class="boite-corps">${d.ouvert && !f.retenu ? `<div class="avert">${esc(f.motif_non_retenu)}</div>` : ""}${f.controle && !f.controle.pret ? `<div class="avert">${esc(f.controle.statut)}</div>` : ""}
         <h3>Colonnes</h3><table><thead><tr><th>Colonne du fichier</th><th>Contenu écrit par OGIAS</th></tr></thead><tbody>${f.colonnes.map(c => `<tr><td class="mono">${esc(c.titre)}</td><td>${esc(c.champ_libelle)}${c.champ === "fixe" ? ` : <span class="mono">${esc(c.valeur)}</span>` : ""}</td></tr>`).join("")}</tbody></table>
         <h3>Conversions</h3><table><thead><tr><th></th>${f.cles.map(n => `<th>${n}</th>`).join("")}</tr></thead><tbody>${table("Adresse", f.adresse.gabarits)}${table("Type", f.types)}${table(esc(f.libelle_sens), f.sens)}</tbody></table>
         ${f.nature === "es_physiques" ? `<p class="aide">Décalage ${f.adresse.decalage}, ${f.adresse.taille} octet(s) par emplacement.</p>` : `<p class="aide">Alarme : « ${esc(f.alarme.oui || "Oui")} » / « ${esc(f.alarme.oui ? f.alarme.non : "Non")} ».</p>`}
         <h3>Qualification</h3>${f.qualifie ? `<p>${faQualif(f)} le ${esc(f.qualification.le)}${f.qualification.auteur ? ` par ${esc(f.qualification.auteur)}` : ""} : ${esc(f.qualification.compte_rendu)}</p><p class="aide">Chaque export est désormais contrôlé automatiquement contre ce format qualifié.</p>`
          : `<p class="aide">Importez une fois un fichier produit par OGIAS dans ${esc(f.logiciel)}, puis décrivez l'essai : le format passe « qualifié » et chaque export suivant est contrôlé automatiquement.</p>
           <div class="std-formulaire"><label for="faq-version">Version du logiciel essayée</label><input id="faq-version" maxlength="60" placeholder="Ex. V16 SP1">
           <label for="faq-cr">Compte rendu de l'essai réel</label><input id="faq-cr" maxlength="600" placeholder="Fichier importé, nombre d'E/S créées, anomalies éventuelles">
           <label for="faq-auteur">Essai réalisé par (facultatif)</label><input id="faq-auteur" maxlength="60">
           <div class="boutons-ligne"><button type="button" id="faq-ok">Confirmer la qualification</button></div></div>`}</div>
        <div class="boite-pied"><button type="button" class="danger gauche" id="fa-supprimer">Supprimer le format</button>${f.qualifie ? '<button type="button" id="faq-retirer">Retirer la qualification</button>' : ""}${d.ouvert && f.retenu && f.controle?.pret ? '<button type="button" id="fa-exporter">Exporter l\'ouvrage ouvert</button>' : ""}<button type="button" data-fermer>Fermer</button></div>`, true);
      if (m.querySelector("#faq-ok")) m.querySelector("#faq-ok").onclick = () => action({action: "qualifier", ident: f.ident, version: m.querySelector("#faq-version").value, compte_rendu: m.querySelector("#faq-cr").value, auteur: m.querySelector("#faq-auteur").value}, "Format qualifié : les exports suivants sont contrôlés automatiquement.");
      if (m.querySelector("#faq-retirer")) m.querySelector("#faq-retirer").onclick = () => action({action: "retirer_qualification", ident: f.ident}, "Qualification retirée.");
      if (m.querySelector("#fa-exporter")) m.querySelector("#fa-exporter").onclick = () => telecharger("format_appris&ident=" + encodeURIComponent(f.ident));
      m.querySelector("#fa-supprimer").onclick = () => confirmer("Supprimer ce format ?", `« ${f.nom} » sera retiré de la bibliothèque. Les fichiers déjà exportés ne changent pas.`, "Supprimer",
        () => action({action: "supprimer", ident: f.ident}, "Format supprimé."));
    }; });
}
function modaleApprendreFormat(recharger) {
  const d = E.formatsAppris;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Apprendre un format d'export</h2>
    <p>Donnez un fichier exporté par l'outil du constructeur (un projet quelconque suffit). OGIAS en apprend la structure ; vous confirmez ce que contient chaque colonne et la forme des adresses. Rien n'est enregistré avant votre accord.</p></div>
    <div class="boite-corps std-formulaire">
     <label for="fa-nature">De quel format s'agit-il ? (nature du fichier)</label><select id="fa-nature">${Object.entries(d.natures).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select>
     <label for="fa-fichier">Fichier exemple exporté par l'outil (CSV, TXT ou classeur Excel .xlsx, ex. table de variables TIA Portal)</label><input type="file" id="fa-fichier">
     <div class="boutons-ligne"><button type="button" id="fa-analyser">Analyser le fichier</button></div>
     <div id="fa-resultat" class="as-resultat" aria-live="polite"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="fa-ok" disabled>Enregistrer le format</button></div>`, true);
  let source = null, analyse = null;
  const zone = m.querySelector("#fa-resultat");
  const spec = () => d.specs[m.querySelector("#fa-nature").value];
  const reglages = () => { const cles = spec().cles; return {
    colonnes: [...zone.querySelectorAll("[data-fa-col]")].map(s => s.value),
    adresse: {gabarits: Object.fromEntries(cles.map(n => [n, zone.querySelector(`#fa-adr-${n}`).value])),
              decalage: zone.querySelector("#fa-decalage")?.value || 0, taille: zone.querySelector("#fa-taille")?.value || 4},
    types: Object.fromEntries(cles.map(n => [n, zone.querySelector(`#fa-type-${n}`).value])),
    sens: Object.fromEntries(cles.map(n => [n, zone.querySelector(`#fa-sens-${n}`).value])),
    alarme: zone.querySelector("#fa-alarme-oui") ? {oui: zone.querySelector("#fa-alarme-oui").value, non: zone.querySelector("#fa-alarme-non").value} : null,
    autres_feuilles: zone.querySelector("#fa-autres")?.value || "vider",
    encodage: zone.querySelector("#fa-encodage")?.dataset.choisi ? zone.querySelector("#fa-encodage").value : ""}; };   // choix explicite seulement
  const corps = extra => ({fichier: source.nom, contenu: source.contenu, nature: m.querySelector("#fa-nature").value, entete_index: analyse ? zone.querySelector("#fa-entete")?.value : "",
                           feuille: analyse ? zone.querySelector("#fa-feuille")?.value || "" : "", ...extra});
  const ligne = (id, t) => spec().cles.map(n => `<td><input id="fa-${id}-${n}" class="mono" maxlength="60" value="${esc(t[n] || "")}" aria-label="${id} ${n}"></td>`).join("");
  const afficher = a => {
    analyse = a;
    const sp = spec(), es = a.nature === "es_physiques";
    const xlsx = a.type_fichier === "xlsx";
    zone.innerHTML = `<p class="aide">${xlsx ? `Classeur Excel · feuille « ${esc(a.feuille)} » · le classeur d'exemple sert de gabarit` : `${esc(a.encodage)} · séparateur « ${esc(a.separateur === "\t" ? "tabulation" : a.separateur)} » · ${a.guillemets ? "valeurs entre guillemets" : "sans guillemets"}`} · ${a.lignes_total} ligne(s) de données dans l'exemple</p>
      ${xlsx ? `<label for="fa-feuille">Feuille de la table</label><select id="fa-feuille">${a.feuilles.map(f => `<option ${f === a.feuille ? "selected" : ""}>${esc(f)}</option>`).join("")}</select>
       <label for="fa-autres">Autres feuilles du classeur (${a.feuilles.filter(f => f !== a.feuille).map(esc).join(", ") || "aucune"})</label><select id="fa-autres"><option value="vider">Vider sous leur première ligne : rien du projet d'exemple n'est livré (recommandé)</option><option value="conserver">Conserver telles quelles</option></select>` : ""}
      ${xlsx ? "" : `<label for="fa-encodage">Encodage du fichier produit${a.encodage_certain ? "" : " (exemple sans accent : encodage supposé, à confirmer)"}</label><select id="fa-encodage">${[["utf-8", "UTF-8"], ["utf-8-sig", "UTF-8 avec BOM"], ["cp1252", "Windows-1252"]].map(([k, l]) => `<option value="${k}" ${k === a.encodage ? "selected" : ""}>${l}</option>`).join("")}</select>`}
      <label for="fa-entete">Ligne d'en-tête</label><select id="fa-entete">${a.lignes_entete.map(l => `<option value="${l.index}" ${l.index === a.entete_index ? "selected" : ""}>${l.index + 1} : ${esc(l.texte)}</option>`).join("")}</select>
      ${a.alertes.length ? `<div class="avert"><ul>${a.alertes.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      <h3>Que contient chaque colonne ?</h3><table class="fa-colonnes"><thead><tr><th>Colonne de l'exemple</th><th>Valeurs de l'exemple</th><th>OGIAS y écrira</th></tr></thead><tbody>
      ${a.colonnes.map((c, i) => `<tr><td class="mono">${esc(c.titre)}</td><td class="mono">${esc(c.exemples.join(" · ") || "(vide)")}</td><td><select data-fa-col="${i}" aria-label="Contenu de la colonne ${esc(c.titre)}">${Object.entries(sp.champs).map(([k, l]) => `<option value="${k}" ${k === c.champ ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></td></tr>`).join("")}</tbody></table>
      <h3>Conversions par ${es ? "nature de voie" : "famille de variable"}</h3>
      <p class="aide">Adresse : écrivez sa forme avec les jetons ${Object.entries(sp.jetons).map(([k, l]) => `<abbr class="mono" title="${esc(l)}">{${k}}</abbr>`).join(" ")}. ${a.adresse.reconnue ? `Forme reconnue : <b>${esc(a.adresse.reconnue)}</b>.` : "Forme non reconnue : à décrire."} Type et ${esc(sp.sens.toLowerCase())} : la valeur que l'outil attend (vide : celle d'OGIAS).</p>
      <table class="fa-conversions"><thead><tr><th></th>${sp.cles.map(n => `<th>${n}</th>`).join("")}</tr></thead><tbody>
       <tr><th>Adresse</th>${ligne("adr", a.adresse.gabarits)}</tr><tr><th>Type</th>${ligne("type", a.types)}</tr><tr><th>${esc(sp.sens)}</th>${ligne("sens", a.sens)}</tr></tbody></table>
      ${es ? `<div class="fa-params"><label for="fa-decalage">Décalage (octets)</label><input id="fa-decalage" type="number" min="0" max="65535" value="${a.adresse.decalage}">
       <label for="fa-taille">Octets par emplacement</label><input id="fa-taille" type="number" min="1" max="256" value="${a.adresse.taille}"></div>`
       : `<div class="fa-params"><label for="fa-alarme-oui">Alarme : valeur pour « oui »</label><input id="fa-alarme-oui" maxlength="40" value="${esc(a.alarme.oui)}" placeholder="Oui">
       <label for="fa-alarme-non">pour « non »</label><input id="fa-alarme-non" maxlength="40" value="${esc(a.alarme.non)}" placeholder="Non"></div>`}
      <div class="boutons-ligne"><button type="button" id="fa-apercu">Aperçu sur l'ouvrage ouvert</button></div>
      <div id="fa-apercu-zone"></div>
      <label for="fa-logiciel">${es ? "Automate ou logiciel cible (comme dans la fiche de l'ouvrage, ex. Control Expert, TIA Portal)" : `${a.nature === "ihm" ? "IHM" : "Supervision"} cible (comme dans la fiche de l'ouvrage, ex. ${a.nature === "ihm" ? "Vijeo Designer" : "TOPKAPI, PcVue"})`}</label><input id="fa-logiciel" maxlength="40" value="${esc(m.querySelector("#fa-logiciel")?.value || "")}">
      <label for="fa-nom">Nom du format</label><input id="fa-nom" maxlength="60" value="${esc(m.querySelector("#fa-nom")?.value || "")}" placeholder="Ex. Liste des E/S – TIA Portal">`;
    m.querySelector("#fa-ok").disabled = false;
    zone.querySelector("#fa-entete").onchange = analyser;
    if (zone.querySelector("#fa-feuille")) zone.querySelector("#fa-feuille").onchange = () => { zone.querySelector("#fa-entete").value = ""; analyserFeuille(); };
    zone.querySelector("#fa-apercu").onclick = apercu;
    if (zone.querySelector("#fa-encodage")) zone.querySelector("#fa-encodage").onchange = ev => { ev.target.dataset.choisi = "1"; };
  };
  const analyser = async () => {
    const f = m.querySelector("#fa-fichier");
    if (!source) { if (!f.files.length) return toast("Choisissez le fichier exemple.", true); source = await lireFichier(f); }
    try { afficher((await api("/api/formats-appris/action", corps({action: "analyser"}))).analyse); }
    catch (e) { analyse = null; m.querySelector("#fa-ok").disabled = true; zone.innerHTML = `<div class="avert">${esc(e.message)}</div>`; }
  };
  const analyserFeuille = async () => {
    try { afficher((await api("/api/formats-appris/action", {...corps({action: "analyser"}), entete_index: ""})).analyse); }
    catch (e) { toast(e.message, true); }
  };
  const apercu = async () => {
    const z = zone.querySelector("#fa-apercu-zone");
    try {
      const r = await api("/api/formats-appris/action", corps({action: "apercu", reglages: reglages()}));
      z.innerHTML = !r.apercu ? `<p class="aide">${esc(r.motif)}</p>` : `${[...r.refus, ...r.ecarts].length ? `<div class="avert"><ul>${[...r.refus, ...r.ecarts].map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>` : '<p><span class="badge b-ok">Relu sans écart</span></p>'}
        <div class="fa-comparaison"><div><h4>Exemple</h4><pre class="ml-apercu">${esc([...analyse.preambule, analyse.entete, ...analyse.lignes_exemple].join("\n"))}</pre></div>
        <div><h4>Ouvrage ouvert dans ce format</h4><pre class="ml-apercu">${esc(r.apercu.join("\n"))}</pre></div></div>`;
    } catch (e) { z.innerHTML = `<div class="avert">${esc(e.message)}</div>`; }
  };
  m.querySelector("#fa-fichier").onchange = () => { source = null; analyse = null; };
  m.querySelector("#fa-nature").onchange = () => { if (source) { analyse = null; analyser(); } };
  m.querySelector("#fa-analyser").onclick = analyser;
  m.querySelector("#fa-ok").onclick = async () => {
    if (!analyse) return;
    try {
      const r = await api("/api/formats-appris/action", corps({action: "enregistrer", reglages: reglages(), nature: m.querySelector("#fa-nature").value,
        logiciel: zone.querySelector("#fa-logiciel").value, nom: zone.querySelector("#fa-nom").value}));
      fermerModale(); recharger(r, "Format appris : il sert aux ouvrages dont l'automate correspond.");
    } catch (e) { toast(e.message, true); }
  };
}
/* Attributs d'équipement de l'atelier (lot 4, 19/11) : code et type figés à la création ; on archive, on ne
   supprime pas (les valeurs restent sur les équipements). */
function blocAttributsAtelier(d) {
  if (!d) return "";
  const types = d.types_attribut;
  return `<div class="bloc std-attributs"><div class="bloc-tete"><h2>Attributs d'équipement</h2>
    <div class="boutons-ligne"><button type="button" id="at-nouveau">Nouvel attribut…</button></div></div>
    <p class="aide">Des champs propres à votre façon de travailler (puissance, alimentation, marque…), par type d'équipement ou pour tous. Ils se saisissent sur la fiche de l'équipement ou par l'aller-retour Excel, et se reprennent dans les modèles de livrables (<span class="mono">&lt;#ATTR_CODE#&gt;</span>).</p>
    ${d.attributs.length ? `<table data-o-tableau="sans-selection" data-o-cle="attributs-atelier"><thead><tr><th>Code</th><th>Nom</th><th>Type</th><th>Types d'équipement</th><th>Obligatoire</th><th>État</th></tr></thead><tbody>
      ${d.attributs.map(a => `<tr class="cliquable" data-at="${esc(a.code)}" tabindex="0"><td class="mono">${esc(a.code)}</td><td><b>${esc(a.nom)}</b>${a.unite ? ` <span class="aide">(${esc(a.unite)})</span>` : ""}</td>
        <td>${esc(types[a.type])}${a.type === "liste" ? ` <span class="aide">${esc(a.valeurs.join(" · "))}</span>` : ""}</td><td>${a.types.length ? esc(a.types.join(", ")) : "tous"}</td><td>${a.obligatoire ? "oui" : "—"}</td>
        <td>${a.archive ? '<span class="badge b-n">archivé</span>' : '<span class="badge b-ok">actif</span>'}</td></tr>`).join("")}</tbody></table>`
      : '<div class="vide-bloc">Aucun attribut pour l\'instant.</div>'}</div>`;
}
function brancherAttributsAtelier() {
  const d = E.attributsAtelier; if (!d) return;
  const envoyer = async (corps, message) => {
    try { E.attributsAtelier = await api("/api/attributs/action", corps); fermerModale(); toast(message); vueStandards(); }
    catch (err) { toast(err.message, true); }
  };
  const modale = a => {
    const t = a?.type || "texte";
    const m = ouvrirModale(`<div class="boite-tete"><h2>${a ? `Attribut ${esc(a.code)}` : "Nouvel attribut d'équipement"}</h2><p>${a ? "Le code et le type ne changent plus : les modèles et les fichiers les emploient." : "Le code et le type seront figés après la création."}</p></div>
      <div class="boite-corps std-formulaire">
       <label for="at-code">Code (variable <span class="mono">&lt;#ATTR_CODE#&gt;</span>)</label><input id="at-code" maxlength="20" value="${esc(a?.code || "")}" ${a ? "disabled" : ""} placeholder="Ex. PUISSANCE_KW" style="text-transform:uppercase">
       <label for="at-nom">Nom</label><input id="at-nom" maxlength="60" value="${esc(a?.nom || "")}">
       <label for="at-type">Type</label><select id="at-type" ${a ? "disabled" : ""}>${Object.entries(d.types_attribut).map(([k, l]) => `<option value="${k}" ${k === t ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
       <label for="at-valeurs">Valeurs de la liste (une par ligne)</label><textarea id="at-valeurs" rows="3">${esc((a?.valeurs || []).join("\n"))}</textarea>
       <label for="at-unite">Unité (nombre)</label><input id="at-unite" maxlength="12" value="${esc(a?.unite || "")}">
       <label for="at-types">Types d'équipement concernés (codes séparés par des virgules ; vide = tous)</label><input id="at-types" value="${esc((a?.types || []).join(", "))}" list="at-types-liste"><datalist id="at-types-liste">${d.types_equipement.map(x => `<option value="${esc(x)}">`).join("")}</datalist>
       <label for="at-defaut">Valeur proposée à la saisie (facultative)</label><input id="at-defaut" value="${esc(a?.defaut || "")}">
       <label class="case"><input type="checkbox" id="at-oblig" ${a?.obligatoire ? "checked" : ""}> Obligatoire (signalé par la règle R-ATT-01 s'il manque)</label>
       <label for="at-description">Description</label><input id="at-description" maxlength="200" value="${esc(a?.description || "")}"></div>
      <div class="boite-pied">${a ? `<button type="button" class="gauche" id="at-archiver">${a.archive ? "Réactiver" : "Archiver"}</button>` : ""}<button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="at-ok">${a ? "Enregistrer" : "Créer l'attribut"}</button></div>`);
    const lire = () => ({code: m.querySelector("#at-code").value, nom: m.querySelector("#at-nom").value, type: m.querySelector("#at-type").value,
      valeurs: m.querySelector("#at-valeurs").value.split("\n"), unite: m.querySelector("#at-unite").value,
      types: m.querySelector("#at-types").value.split(",").map(x => x.trim()).filter(Boolean), defaut: m.querySelector("#at-defaut").value,
      obligatoire: m.querySelector("#at-oblig").checked, description: m.querySelector("#at-description").value});
    m.querySelector("#at-ok").onclick = () => a ? envoyer({action: "modifier", code: a.code, definition: lire()}, "Attribut enregistré.")
      : envoyer({action: "creer", definition: lire()}, "Attribut créé.");
    if (a) m.querySelector("#at-archiver").onclick = () => envoyer({action: a.archive ? "reactiver" : "archiver", code: a.code}, a.archive ? "Attribut réactivé." : "Attribut archivé : valeurs conservées.");
  };
  if ($("#at-nouveau")) $("#at-nouveau").onclick = () => modale(null);
  document.querySelectorAll("[data-at]").forEach(r => { r.onclick = () => modale(d.attributs.find(x => x.code === r.dataset.at)); r.onkeydown = ev => { if (ev.key === "Enter") r.click(); }; });
}
/* Modèles de livrables (lot 1, 19/11) : fichiers tirés des outils du client, avec des variables <#…#> qu'OGIAS
   remplit. Le format vient du fichier fourni ; OGIAS n'en invente aucun. */
/* Lot 8 : chaque modèle peut déclarer sa destination et son logiciel (TOPKAPI, PcVue…) ; l'ouvrage ne retient que
   les modèles de ses logiciels et OGIAS signale les types d'équipement sans brique, sans rien inventer. */
const mlCible = (d, m) => m.destination ? `${esc(d.destinations[m.destination] || m.destination)} · <b>${esc(m.logiciel)}</b>` : `<span class="aide">${esc(d.destinations[""] || "Tout ouvrage")}</span>`;
const mlTypes = m => !m.types.length ? "—" : m.types[0] === "*" ? "Tous" : m.types.map(esc).join(", ");
function mlChampsCible(d, prefixe, m) {
  return `<label for="${prefixe}-destination">Destination</label><select id="${prefixe}-destination">${Object.entries(d.destinations).map(([k, l]) => `<option value="${k}" ${(m?.destination || "") === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
    <label for="${prefixe}-logiciel">Logiciel cible (nom de votre outil, ex. TOPKAPI, PcVue, Control Expert)</label><input id="${prefixe}-logiciel" maxlength="40" value="${esc(m?.logiciel || "")}" placeholder="Laisser vide pour « Tout ouvrage »">`;
}
const mlCibleLue = (zone, prefixe) => ({destination: zone.querySelector(`#${prefixe}-destination`).value, logiciel: zone.querySelector(`#${prefixe}-logiciel`).value});
function blocCouvertureModeles(d) {
  if (!d.couverture.length && !d.manques.length) return "";
  const lignes = d.couverture.map(g => `<tr><td>${esc(d.destinations[g.destination])}</td><td><b>${esc(g.logiciel)}</b></td><td class="num">${g.modeles}</td><td>${g.types[0] === "*" ? "Tous les types" : g.types.map(esc).join(", ") || "—"}</td><td>${g.en_erreur ? `<span class="badge b-err">${g.en_erreur} en erreur</span>` : '<span class="badge b-ok">Aucun</span>'}</td></tr>`).join("");
  return `<h3>Couverture par logiciel</h3>
    ${d.couverture.length ? `<table data-o-tableau="sans-selection" data-o-cle="modeles-couverture"><thead><tr><th>Destination</th><th>Logiciel</th><th class="num">Modèles</th><th>Types couverts</th><th>Modèles en erreur</th></tr></thead><tbody>${lignes}</tbody></table>` : ""}
    ${d.manques.length ? `<div class="avert" id="ml-manques"><b>Briques manquantes pour l'ouvrage ouvert</b> (rien n'est produit à leur place) :<ul>${d.manques.map(x => `<li>${esc(x.message)}</li>`).join("")}</ul></div>` : ""}`;
}
function blocModelesLivrables(d) {
  if (!d) return "";
  return `<div class="bloc std-modeles"><div class="bloc-tete"><h2>Modèles de livrables</h2>
    <div class="boutons-ligne"><button type="button" id="ml-assistant" title="Partir d'un fichier exporté de votre outil pour un équipement : OGIAS y reconnaît ses valeurs et propose le modèle">Créer depuis un export…</button><button type="button" id="ml-importer">Importer un modèle…</button><button type="button" id="ml-variables">Variables disponibles</button>
    ${d.modeles.some(m => m.nom.startsWith("Exemple - ")) ? "" : '<button type="button" class="lien" id="ml-exemple">Ajouter l\'exemple CSV</button>'}</div></div>
    <p class="aide">Le plus simple : <b>Créer depuis un export</b>. Exportez de votre outil (supervision, automate…) le fichier d'un seul équipement déjà décrit dans l'ouvrage ouvert, par exemple une pompe : OGIAS y reconnaît le repère, les variables, les adresses et les libellés, et propose le modèle qui le reproduit pour toutes les pompes. Vous pouvez aussi écrire le modèle vous-même (variables <span class="mono">&lt;#NOM#&gt;</span>) et l'importer.</p>
    ${d.modeles.length ? `<table data-o-tableau="sans-selection" data-o-cle="modeles-livrables"><thead><tr><th>Modèle</th><th>Pour</th><th>Types</th><th>Fichier d'origine</th><th>Encodage</th><th>Variables</th><th>État</th></tr></thead><tbody>
      ${d.modeles.map(m => `<tr class="cliquable" data-ml="${esc(m.ident)}" tabindex="0"><td><b>${esc(m.nom)}</b></td><td>${mlCible(d, m)}</td><td>${mlTypes(m)}</td><td class="mono">${esc(m.fichier_origine || "—")}</td><td>${esc(m.encodage)}</td><td class="num">${m.variables.length}</td>
        <td>${m.erreurs.length ? `<span class="badge b-err">${m.erreurs.length} à corriger</span>` : !m.retenu ? `<span class="badge b-al" title="${esc(m.motif_non_retenu)}">Non retenu pour cet ouvrage</span>` : '<span class="badge b-ok">Prêt</span>'}</td></tr>`).join("")}</tbody></table>`
      : '<div class="vide-bloc">Aucun modèle. Importez un fichier de votre outil, ou ajoutez l\'exemple CSV pour essayer le principe.</div>'}
    ${blocCouvertureModeles(d)}</div>`;
}
function brancherModelesLivrables() {
  const recharger = async (r, message) => { E.modelesLivrables = r; toast(message); vueStandards(); };
  const action = async (corps, message) => { try { const r = await api("/api/modeles-livrables/action", corps); fermerModale(); await recharger(r, message); } catch (e) { toast(e.message, true); } };
  if ($("#ml-exemple")) $("#ml-exemple").onclick = () => action({action: "exemple"}, "Exemple ajouté : générez-le dans Recette et livrables.");
  if ($("#ml-variables")) $("#ml-variables").onclick = () => {
    const d = E.modelesLivrables;
    ouvrirModale(`<div class="boite-tete"><h2>Variables disponibles</h2><p>Écrivez-les sous la forme <span class="mono">&lt;#NOM#&gt;</span>. Les blocs se répètent : <span class="mono">&lt;#DEBUT_EQUIPEMENTS#&gt; … &lt;#FIN_EQUIPEMENTS#&gt;</span> (filtre : type d'équipement, ex. <span class="mono">DEBUT_EQUIPEMENTS_PM</span>), <span class="mono">VARIABLES</span> (filtre : ${d.blocs.VARIABLES.join(", ")}, ex. <span class="mono">DEBUT_VARIABLES_TS</span>) et <span class="mono">ES</span> (filtre : ${d.blocs.ES.join(", ")}). Un bloc VARIABLES ou ES placé dans EQUIPEMENTS ne parcourt que l'équipement. Une balise de bloc seule sur sa ligne n'ajoute pas de ligne.</p></div>
      <div class="boite-corps ml-variables">${d.variables.map(g => `<h3>${esc(g.groupe)}</h3><table><tbody>${g.liste.map(v => `<tr><td class="mono">&lt;#${esc(v.nom)}#&gt;</td><td>${esc(v.description)}</td></tr>`).join("")}</tbody></table>`).join("")}</div>
      <div class="boite-pied"><button type="button" data-fermer>Fermer</button></div>`, true);
  };
  if ($("#ml-assistant")) $("#ml-assistant").onclick = () => modaleAssistantModele(recharger);
  if ($("#ml-importer")) $("#ml-importer").onclick = () => {
    const d = E.modelesLivrables;
    const m = ouvrirModale(`<div class="boite-tete"><h2>Importer un modèle de livrable</h2><p>Fichier texte de votre outil (CSV, TXT, XML, SCL…, 2 Mo au plus) où les valeurs sont remplacées par des variables. L'encodage (UTF-8 ou Windows) est conservé à la génération.</p></div>
      <div class="boite-corps std-formulaire"><label for="ml-nom">Nom du modèle</label><input id="ml-nom" maxlength="60" placeholder="Ex. Import variables supervision client B">
       <label for="ml-fichier">Fichier modèle</label><input type="file" id="ml-fichier">
       <label for="ml-echappement">Échappement des valeurs</label><select id="ml-echappement">${Object.entries(d.echappements).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select>
       ${mlChampsCible(d, "ml")}
       <label for="ml-description">Description (facultative)</label><input id="ml-description" maxlength="300"></div>
      <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="ml-ok">Importer</button></div>`);
    m.querySelector("#ml-ok").onclick = async () => {
      const f = m.querySelector("#ml-fichier");
      if (!f.files.length) return toast("Choisissez le fichier modèle.", true);
      const source = await lireFichier(f);
      action({action: "importer", nom: m.querySelector("#ml-nom").value, fichier: source.nom, contenu: source.contenu,
              echappement: m.querySelector("#ml-echappement").value, description: m.querySelector("#ml-description").value, ...mlCibleLue(m, "ml")}, "Modèle importé.");
    };
  };
  document.querySelectorAll("[data-ml]").forEach(r => { r.onkeydown = ev => { if (ev.key === "Enter") r.click(); };
    r.onclick = async () => {
      const md = E.modelesLivrables.modeles.find(x => x.ident === r.dataset.ml); if (!md) return;
      let t = ""; try { t = (await api("/api/modeles-livrables/texte?ident=" + encodeURIComponent(md.ident))).texte; } catch (e) { t = e.message; }
      const m = ouvrirModale(`<div class="boite-tete"><h2>${esc(md.nom)}</h2><p>${esc(md.description || "")} Importé le ${esc(md.importe_le)} · ${esc(md.fichier_origine || "")} · ${esc(md.encodage)} · échappement ${esc(md.echappement)}</p></div>
        <div class="boite-corps">${md.erreurs.length ? `<div class="avert"><b>À corriger avant de générer :</b><ul>${md.erreurs.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
         ${!md.retenu ? `<div class="avert">${esc(md.motif_non_retenu)}</div>` : ""}
         <h3>Pour quel logiciel</h3><div class="std-formulaire">${mlChampsCible(E.modelesLivrables, "mlc", md)}<p class="aide">Types d'équipement produits : ${mlTypes(md)}.</p>
          <div class="boutons-ligne"><button type="button" id="mlc-ok">Enregistrer la destination</button></div></div>
         <h3>Variables du modèle</h3><table><thead><tr><th>Variable</th><th>Portée</th><th>Emplois</th><th>Signification</th></tr></thead><tbody>${md.variables.map(v => `<tr><td class="mono">&lt;#${esc(v.nom)}#&gt;</td><td>${v.connue ? esc(v.portee) : `<span class="badge b-err">${esc(v.portee)}</span>`}</td><td class="num">${v.nombre}</td><td>${esc(v.description || "—")}</td></tr>`).join("")}</tbody></table>
         <h3>Contenu du fichier</h3><pre class="ml-apercu">${esc(t)}</pre></div>
        <div class="boite-pied"><button type="button" class="danger gauche" id="ml-supprimer">Supprimer le modèle</button><button type="button" data-fermer>Fermer</button></div>`, true);
      m.querySelector("#mlc-ok").onclick = () => action({action: "cible", ident: md.ident, ...mlCibleLue(m, "mlc")}, "Destination du modèle enregistrée.");
      m.querySelector("#ml-supprimer").onclick = () => confirmer("Supprimer ce modèle ?", `« ${md.nom} » sera retiré de la bibliothèque. Les livrables déjà téléchargés ne changent pas.`, "Supprimer",
        () => action({action: "supprimer", ident: md.ident}, "Modèle supprimé."));
    }; });
}
/* Lot 7 (19/11) : assistant « créer un modèle depuis un export ». Le fichier d'UN équipement de référence est analysé
   côté serveur ; chaque substitution proposée peut être refusée (nouvelle analyse) ; l'enregistrement n'est possible
   que si le modèle, rempli pour l'équipement de référence, n'est pas en erreur. */
function modaleAssistantModele(recharger) {
  const d = E.modelesLivrables;
  if (!d.ouvert || !d.equipements.length) return toast("Ouvrez d'abord un ouvrage qui contient l'équipement de référence (ex. la pompe dont vous avez l'export).", true);
  const m = ouvrirModale(`<div class="boite-tete"><h2>Créer un modèle depuis un export</h2>
    <p>Exportez de votre outil le fichier d'<b>un seul équipement</b> déjà décrit dans cet ouvrage. OGIAS reconnaît ses valeurs (repère, variables, adresses, libellés) et propose un modèle qui produira le même fichier pour chaque équipement du même type. Rien n'est enregistré avant votre accord.</p></div>
    <div class="boite-corps std-formulaire">
     <label for="as-fichier">Fichier exporté (texte : CSV, TXT, XML…)</label><input type="file" id="as-fichier">
     <label for="as-eq">Équipement de référence (celui de l'export)</label><select id="as-eq">${d.equipements.map(e => `<option value="${esc(e.ident)}">${esc(e.repere)} — ${esc(e.libelle)}</option>`).join("")}</select>
     <label for="as-echap">Échappement des valeurs</label><select id="as-echap"><option value="">Détecter (XML si le fichier commence par une balise)</option>${Object.entries(d.echappements).map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select>
     <div class="boutons-ligne"><button type="button" id="as-analyser">Analyser l'export</button></div>
     <div id="as-resultat" class="as-resultat" aria-live="polite"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="as-ok" disabled>Enregistrer le modèle</button></div>`, true);
  let source = null, refus = [], dernier = null;
  const corps = extra => ({action: "assistant", fichier: source.nom, contenu: source.contenu, ident_eq: m.querySelector("#as-eq").value,
                           echappement: m.querySelector("#as-echap").value, refus, ...extra});
  const zone = m.querySelector("#as-resultat");
  const ETATS = {identique: ["b-ok", "Reproduit à l'identique"], ordre: ["b-al", "Même contenu, autre ordre"], complete: ["b-al", "Reproduit, avec des lignes en plus"],
                 different: ["b-err", "Différences à examiner"], erreur: ["b-err", "Modèle en erreur"]};
  const afficher = r => {
    dernier = r;
    const [cl, lib] = ETATS[r.verification.etat] || ["b-al", r.verification.etat];
    const liste = (titre, l) => l.length ? `<h4>${titre}</h4><pre class="ml-apercu">${esc(l.join("\n"))}</pre>` : "";
    zone.innerHTML = `<div class="as-verif"><span class="badge ${cl}">${esc(lib)}</span> ${esc(r.verification.message)}</div>
      ${liste("Lignes d'origine non reproduites", r.verification.manquantes)}${liste("Lignes produites en plus ou différentes", r.verification.en_plus)}
      <p class="aide">Repère de référence <b class="mono">${esc(r.equipement)}</b> · ${r.lignes.entete} ligne(s) d'en-tête, ${r.lignes.corps} répétée(s) pour chaque ${esc(r.type)}, ${r.lignes.pied} de pied · blocs : ${esc(r.blocs.join(", ") || "aucun")} · échappement ${esc(r.echappement)} · ${esc(r.encodage)}</p>
      ${r.alertes.length ? `<div class="avert"><ul>${r.alertes.map(a => `<li>${esc(a)}</li>`).join("")}</ul></div>` : ""}
      <h3>Valeurs reconnues</h3><p class="aide">Décochez une valeur qui doit rester écrite telle quelle : le modèle est recalculé.</p>
      <table class="as-props"><thead><tr><th></th><th>Variable</th><th>Signification</th><th class="num">Remplacements</th><th>Exemples trouvés</th></tr></thead><tbody>
      ${r.propositions.map(p => `<tr${p.refusee ? ' class="refusee"' : ""}><td><input type="checkbox" data-as-var="${esc(p.variable)}" ${p.refusee ? "" : "checked"} aria-label="Remplacer par ${esc(p.variable)}"></td>
        <td class="mono">&lt;#${esc(p.variable)}#&gt;</td><td>${esc(p.description || "—")}</td><td class="num">${p.refusee ? "—" : p.occurrences}</td><td class="mono">${esc(p.exemples.join(" · ") || "laissé tel quel")}</td></tr>`).join("")}</tbody></table>
      <h3>Modèle proposé</h3><pre class="ml-apercu">${esc(r.gabarit)}</pre>
      <label for="as-nom">Nom du modèle</label><input id="as-nom" maxlength="60" value="${esc(m.querySelector("#as-nom")?.value || "")}" placeholder="Ex. Pompe – supervision client B">
      <div class="std-formulaire">${mlChampsCible(d, "as", {destination: m.querySelector("#as-destination")?.value || "", logiciel: m.querySelector("#as-logiciel")?.value || ""})}</div>`;
    m.querySelector("#as-ok").disabled = r.verification.etat === "erreur";
    zone.querySelectorAll("[data-as-var]").forEach(c => c.onchange = () => {
      const v = c.dataset.asVar; refus = c.checked ? refus.filter(x => x !== v) : [...refus, v]; analyser();
    });
  };
  const analyser = async () => {
    const f = m.querySelector("#as-fichier");
    if (!source) { if (!f.files.length) return toast("Choisissez le fichier exporté.", true); source = await lireFichier(f); }
    try { afficher(await api("/api/modeles-livrables/action", corps())); }
    catch (e) { dernier = null; m.querySelector("#as-ok").disabled = true; zone.innerHTML = `<div class="avert">${esc(e.message)}</div>`; }
  };
  m.querySelector("#as-fichier").onchange = () => { source = null; refus = []; };
  m.querySelector("#as-eq").onchange = m.querySelector("#as-echap").onchange = () => { if (source) analyser(); };
  m.querySelector("#as-analyser").onclick = analyser;
  m.querySelector("#as-ok").onclick = async () => {
    if (!dernier) return;
    try {
      const r = await api("/api/modeles-livrables/action", corps({action: "assistant_enregistrer", nom: m.querySelector("#as-nom").value, ...mlCibleLue(m, "as")}));
      fermerModale(); recharger(r, `Modèle « ${r.modele.nom} » enregistré : générez-le dans Recette et livrables.`);
    } catch (e) { toast(e.message, true); }
  };
}
function modaleStandard(d, sel, agir, pre = {}) {
  const retenu = f => pre[f] || (sel && sel.briques[f]?.ident);
  const choix = (f, nom) => `<label for="std-${f}">${esc(nom)}</label><select id="std-${f}">${(d.bibliotheque[f] || []).map(b =>
    `<option value="${esc(b.ident)}" ${retenu(f) === b.ident ? "selected" : ""}>${esc(b.nom)}</option>`).join("")}</select>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${sel ? `Nouvelle version de « ${esc(sel.nom)} »` : "Nouveau standard d'ingénierie"}</h2>
    <p>${sel ? `La version ${esc(String(sel.version + 1))} remplace la version ${esc(String(sel.version))} pour les prochains ouvrages. Les ouvrages déjà créés gardent leurs réglages ; OGIAS leur signale l'évolution.`
      : "Choisissez une brique par famille. Le référentiel métier n'a qu'une brique : la bibliothèque publiée de l'atelier."}</p></div>
    <div class="boite-corps std-formulaire">
     ${sel ? "" : `<label for="std-nom">Nom du standard</label><input id="std-nom" maxlength="60" placeholder="Ex. Client B" value="${esc(pre.nom || "")}">`}
     <label for="std-description">Description</label><input id="std-description" maxlength="400" value="${esc(pre.description ?? sel?.description ?? "")}">
     ${choix("charte", "Charte de nommage (format du repère)")}
     <div class="std-composer"><button type="button" id="std-composer">Composer le format du repère…</button>
      <span class="aide">Choisissez vos segments (lieu, site, unité, fonction, équipement…), leur ordre et leur longueur : le format créé est retenu ici.</span></div>
     ${choix("adressage", "Plan d'adressage")}${choix("outils", "Chaîne d'outils")}${choix("nommage", "Nommage des variables")}
     ${sel ? `<label for="std-motif">Motif de la nouvelle version</label><input id="std-motif" maxlength="200" value="${esc(pre.motif || "")}">` : ""}
    </div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="std-ok">${sel ? "Créer la version" : "Créer le standard"}</button></div>`);
  const garder = () => ({nom: m.querySelector("#std-nom")?.value || "", description: m.querySelector("#std-description").value,
    motif: m.querySelector("#std-motif")?.value || "", ...Object.fromEntries(["charte", "adressage", "outils", "nommage"].map(f => [f, m.querySelector(`#std-${f}`).value]))});
  m.querySelector("#std-composer").onclick = () => { const g = garder();
    modaleFormatRepere(d, (r, brique) => modaleStandard(r, sel && r.standards.find(s => s.ident === sel.ident), agir, {...g, charte: brique}),
                       () => modaleStandard(d, sel, agir, g)); };
  m.querySelector("#std-ok").onclick = () => {
    const corps = {choix: {charte: m.querySelector("#std-charte").value, adressage: m.querySelector("#std-adressage").value, outils: m.querySelector("#std-outils").value, nommage: m.querySelector("#std-nommage").value},
                   description: m.querySelector("#std-description").value};
    if (sel) agir({...corps, action: "reviser", ident: sel.ident, motif: m.querySelector("#std-motif").value}, `« ${sel.nom} » : version ${sel.version + 1} créée.`);
    else agir({...corps, action: "creer", nom: m.querySelector("#std-nom").value}, "Standard créé.");
  };
}
function modaleBrique(d, famille, agir) {
  if (famille === "charte") return modaleFormatRepere(d, () => { fermerModale(); vueStandards(); });
  if (famille === "nommage") return modaleNommage(d, agir);
  const corps = famille === "adressage"
    ? `<label for="brique-nom">Nom du plan d'adressage</label><input id="brique-nom" maxlength="60">
       <label for="brique-depart">Partir de</label><select id="brique-depart">${(d.bibliotheque.adressage || []).map(b => `<option value="${esc(b.ident)}">${esc(b.nom)}</option>`).join("")}</select>
       <table class="ad-plages"><thead><tr><th>Famille</th><th>Premier mot</th><th>Dernier mot</th></tr></thead><tbody>
       ${Object.keys(d.plages_defaut).map(f => `<tr><th>${esc(f)}</th><td><input data-brique-debut="${esc(f)}" inputmode="numeric" aria-label="Premier mot ${esc(f)}"></td><td><input data-brique-fin="${esc(f)}" inputmode="numeric" aria-label="Dernier mot ${esc(f)}"></td></tr>`).join("")}</tbody></table>
       <label for="brique-decalage">Décalage Modbus des adresses de télétransmission</label><input id="brique-decalage" inputmode="numeric" value="0">`
    : `<label for="brique-nom">Nom de la chaîne d'outils</label><input id="brique-nom" maxlength="60">
       <label for="brique-supervision">Supervision</label><select id="brique-supervision"><option value="">— Aucune —</option>${d.supervisions.map(x => `<option>${esc(x)}</option>`).join("")}</select>
       <label for="brique-ihm">IHM</label><select id="brique-ihm"><option value="">— Aucune —</option>${d.ihms.map(x => `<option>${esc(x)}</option>`).join("")}</select>
       <p class="aide">Une supervision ou une IHM absente de ces listes s'ajoute d'abord par « Gérer les listes ».</p>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${famille === "adressage" ? "Nouveau plan d'adressage" : "Nouvelle chaîne d'outils"}</h2>
    <p>La brique rejoint la bibliothèque ; elle ne se modifie plus ensuite (pour changer, on en crée une autre). Aucun ouvrage n'est touché.</p></div>
    <div class="boite-corps std-formulaire">${corps}</div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="brique-ok">Ajouter à la bibliothèque</button></div>`);
  if (famille === "adressage") {
    const remplir = () => { const b = d.bibliotheque.adressage.find(x => x.ident === m.querySelector("#brique-depart").value) || {plages: d.plages_defaut, decalage_modbus: 0};
      Object.entries(b.plages).forEach(([f, [deb, fin]]) => { m.querySelector(`[data-brique-debut="${f}"]`).value = deb; m.querySelector(`[data-brique-fin="${f}"]`).value = fin; });
      m.querySelector("#brique-decalage").value = b.decalage_modbus || 0; };
    m.querySelector("#brique-depart").onchange = remplir; remplir();
  }
  m.querySelector("#brique-ok").onclick = () => {
    const nom = m.querySelector("#brique-nom").value;
    const contenu = famille === "adressage"
      ? {plages: Object.fromEntries(Object.keys(d.plages_defaut).map(f => [f, [m.querySelector(`[data-brique-debut="${f}"]`).value, m.querySelector(`[data-brique-fin="${f}"]`).value]])),
         decalage_modbus: m.querySelector("#brique-decalage").value}
      : {supervision: m.querySelector("#brique-supervision").value, ihm: m.querySelector("#brique-ihm").value};
    agir({action: "brique", famille, nom, contenu}, `« ${nom.trim()} » ajouté à la bibliothèque.`);
  };
}
/* Charte de nommage d'un client (19/11) : le repère est une suite de segments, dans l'ordre voulu. Aperçu fictif en
   direct (XTST, RV, PM01) contrôlé par le serveur ; rien n'est écrit avant « Ajouter à la bibliothèque ». */
function blocCharte(b) {
  return `<ul class="std-segments">${(b.description || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>
    <p class="std-exemple">Exemple : <span class="mono">${esc(b.exemple?.ouvrage || "")}</span> · <span class="mono">${esc(b.exemple?.equipement || "")}</span></p>
`;
}
/* Nommage des variables (lot O2) : gabarits par nature de nom, préfixes, séparateur, casse et longueurs fixées par le
   standard. Aperçu fictif contrôlé par le serveur (champs inconnus, doublons, longueur) ; rien n'est écrit avant
   « Ajouter à la bibliothèque ». La limite de chaque logiciel cible est signalée à l'export, pas ici. */
function blocNommage(b) {
  return `<ul class="std-segments">${(b.description || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>
    <p class="std-exemple">Exemple : <span class="mono">${esc(b.apercu?.echange || "")}</span> · <span class="mono">${esc(b.apercu?.es || "")}</span></p>`;
}
function modaleNommage(d, agir) {
  const meta = d.nommage_meta, briques = d.bibliotheque.nommage || [], chartes = d.bibliotheque.charte || [];
  // Lot O5 : les segments élargis du format du repère (site, unité, zone…) sont des champs du gabarit.
  const jetonsSeg = meta.jetons_segments || [], jetonsBase = Object.keys(meta.jetons).filter(j => !jetonsSeg.includes(j));
  const opts = (table, v) => Object.entries(table).map(([k, l]) => `<option value="${esc(k)}" ${k === v ? "selected" : ""}>${esc(l)}</option>`).join("");
  const prefixes = (cle, codes) => `<table class="std-plages"><tbody>${codes.map(c => `<tr><th>${esc(c)}</th><td><input data-prefixe="${cle}" data-code="${esc(c)}" maxlength="8" class="std-court" aria-label="Préfixe ${esc(c)}" placeholder="${esc(c)}"></td></tr>`).join("")}</tbody></table>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Nouveau nommage des variables</h2>
    <p>Gabarits des noms : jetons entre accolades (${jetonsBase.map(j => `<abbr class="mono" title="${esc(meta.jetons[j])}">{${esc(j)}}</abbr>`).join(", ")}) et texte fixe ; le séparateur se place de lui-même entre deux éléments. Segments du format du repère, utilisables aussi : ${jetonsSeg.map(j => `<abbr class="mono" title="${esc(meta.jetons[j])}">{${esc(j)}}</abbr>`).join(", ")} (le format du standard doit contenir le segment). La longueur fixée ici est celle du standard ; la limite de chaque logiciel cible (Control Expert, TOPKAPI) est signalée à l'export. La brique ne se modifie plus ensuite ; aucun ouvrage n'est touché.</p></div>
    <div class="boite-corps std-formulaire std-nommage">
     <label for="brique-nom">Nom du nommage</label><input id="brique-nom" maxlength="60" placeholder="Ex. Nommage client B">
     <label for="nommage-depart">Partir de</label><select id="nommage-depart">${briques.map(b => `<option value="${esc(b.ident)}">${esc(b.nom)}</option>`).join("")}</select>
     ${Object.entries(meta.natures).map(([k, l]) => `<label for="nommage-${k}">Gabarit des ${esc(l)}</label><input id="nommage-${k}" data-modele="${k}" maxlength="120" class="mono">`).join("")}
     <label for="nommage-separateur">Séparateur</label><select id="nommage-separateur">${opts(meta.separateurs)}</select>
     <label for="nommage-casse">Casse</label><select id="nommage-casse">${opts(meta.casses)}</select>
     <label for="nommage-longueur-nom">Longueur maximale d'un nom</label><input id="nommage-longueur-nom" inputmode="numeric" class="std-court">
     <label for="nommage-longueur-libelle">Longueur maximale d'un libellé</label><input id="nommage-longueur-libelle" inputmode="numeric" class="std-court">
     <label>Préfixes des familles</label>${prefixes("familles", meta.familles)}
     <label>Préfixes des E/S</label>${prefixes("points", meta.points)}
     <label for="nommage-charte">Aperçu avec le format</label><select id="nommage-charte"><option value="">Repère d'exemple (XTST RV01)</option>${chartes.map(c => `<option value="${esc(c.ident)}">${esc(c.nom)}</option>`).join("")}</select>
     <div id="nommage-apercu" class="std-apercu" aria-live="polite"></div>
    </div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="brique-ok">Ajouter à la bibliothèque</button></div>`, true);
  const lire = () => {
    const pref = cle => Object.fromEntries([...m.querySelectorAll(`[data-prefixe="${cle}"]`)].filter(x => x.value.trim()).map(x => [x.dataset.code, x.value.trim()]));
    return {modeles: Object.fromEntries([...m.querySelectorAll("[data-modele]")].map(x => [x.dataset.modele, x.value])),
            prefixes: {familles: pref("familles"), points: pref("points")},
            separateur: m.querySelector("#nommage-separateur").value, casse: m.querySelector("#nommage-casse").value,
            longueur_nom: m.querySelector("#nommage-longueur-nom").value, longueur_libelle: m.querySelector("#nommage-longueur-libelle").value};
  };
  const zone = m.querySelector("#nommage-apercu");
  let minuterie;
  const apercu = () => { clearTimeout(minuterie); minuterie = setTimeout(async () => {
    try { const r = await api("/api/standards/nommage-apercu", {nommage: lire(), charte: m.querySelector("#nommage-charte").value});
      zone.innerHTML = r.erreur ? `<p class="std-erreur">${esc(r.erreur)}</p>`
        : `<p>Échange : <span class="mono">${esc(r.apercu.echange)}</span> · E/S : <span class="mono">${esc(r.apercu.es)}</span> · interne : <span class="mono">${esc(r.apercu.interne)}</span> <span class="aide">(exemple fictif)</span></p>${r.avis ? `<p class="std-erreur">${esc(r.avis)}</p>` : ""}`; }
    catch (e) { zone.textContent = e.message; } }, 150); };
  const remplir = () => {
    const b = briques.find(x => x.ident === m.querySelector("#nommage-depart").value) || briques[0] || {};
    m.querySelectorAll("[data-modele]").forEach(x => { x.value = (b.modeles || {})[x.dataset.modele] || ""; });
    m.querySelector("#nommage-separateur").value = b.separateur ?? "_";
    m.querySelector("#nommage-casse").value = b.casse || "conserver";
    m.querySelector("#nommage-longueur-nom").value = b.longueur_nom ?? 32;
    m.querySelector("#nommage-longueur-libelle").value = b.longueur_libelle ?? 40;
    m.querySelectorAll("[data-prefixe]").forEach(x => { x.value = ((b.prefixes || {})[x.dataset.prefixe] || {})[x.dataset.code] || ""; });
    apercu();
  };
  m.querySelectorAll("input, select").forEach(x => { if (x.id !== "brique-nom" && x.id !== "nommage-depart") x.oninput = x.onchange = apercu; });
  m.querySelector("#nommage-depart").onchange = remplir;
  remplir();
  m.querySelector("#brique-ok").onclick = () => {
    const nom = m.querySelector("#brique-nom").value;
    agir({action: "brique", famille: "nommage", nom, contenu: lire()}, `« ${nom.trim()} » ajouté à la bibliothèque.`);
  };
}
/* Lot O7 (09/12/2026) : « Composer le format du repère » sur UN SEUL écran (remplace le parcours en quatre étapes du
   lot O3 ; docs/AUDIT_OUVERTURE.md § 12). En haut, le grand aperçu du repère, segment par segment avec sa légende,
   recalculé PAR LE SERVEUR à chaque clic ou saisie (aucune règle n'est recopiée ici) : repère de l'ouvrage, repère
   d'un équipement d'exemple et nom de variable obtenu. Puis les modèles prêts à l'emploi (un clic), les segments en
   pastilles réordonnables (glisser-déposer ou flèches) avec leur longueur, le séparateur ; réglages avancés repliés
   (caractères, liste ou saisie, longueur maximale, listes de valeurs, familles). Un format incomplet n'est jamais un
   blocage confus : le serveur dit ce qui manque et propose de le compléter d'un clic. Rien n'est écrit avant
   « Enregistrer le format » (sauf les listes importées, communes). Aucun ouvrage n'est touché : un ouvrage garde la
   charte copiée à sa création. */
function modaleFormatRepere(d, apres, annuler, chartePartie) {
  const meta = d.charte_meta, chartes = d.bibliotheque.charte || [], modeles = meta.modeles || [];
  const cat = Object.fromEntries((meta.catalogue || []).map(s => [s.type, s]));
  const copie = c => JSON.parse(JSON.stringify({ouvrage: c.ouvrage || [], equipement: c.equipement || [], separateur: c.separateur || "", longueur_max_repere: c.longueur_max_repere || meta.longueur_max}));
  const initial = modeles.find(x => x.ident === "exemple") || modeles[0];
  // Lot O8 : « chartePartie » (facultatif) = format en cours de modification dans l'éditeur de standard.
  let etat = copie(chartePartie || (initial ? initial.charte : chartes[0] || {})), listes = null, dernier = null, demande = 0, minuterie, focusApres = "", glisse = null;
  const partieDe = type => cat[type].partie === "equipement" ? "equipement" : "ouvrage";
  const nomSeg = s => cat[s.type]?.libelle || s.type;
  const present = type => [...etat.ouvrage, ...etat.equipement].some(s => s.type === type);
  const opts = (liste, v, libelle) => liste.map(k => `<option value="${esc(k)}" ${k === v ? "selected" : ""}>${esc(libelle(k))}</option>`).join("");
  // Segment ajouté : réglages par défaut donnés par le serveur ; familles reprises de la liste commune s'il y en a.
  const neuf = type => { const s = JSON.parse(JSON.stringify(meta.neufs[type]));
    if (type === "famille_equipement") s.valeurs = (listes?.valeurs_segments?.famille_equipement || []).map(v => ({...v}));
    return s; };
  const m = ouvrirModale(`<div class="boite-tete"><h2>Composer le format du repère</h2>
    <p>Le repère est l'adresse d'un équipement : où il se trouve, dans quel ouvrage, puis lequel. Choisissez un modèle, ajustez les segments : l'aperçu suit chaque clic. Le format rejoint la bibliothèque ; aucun ouvrage existant n'est touché.</p></div>
    <div class="boite-corps std-formulaire fr-corps">
     <section id="charte-apercu" class="fr-grand" aria-live="polite" aria-label="Aperçu du repère"></section>
     <section class="fr-bloc" aria-labelledby="fr-titre-modeles"><h3 id="fr-titre-modeles">Partir d'un modèle</h3>
      <div class="fr-modeles">${modeles.map(x => `<button type="button" class="fr-modele" data-modele="${esc(x.ident)}" aria-pressed="false"><b>${esc(x.nom)}</b><span class="mono">${esc(x.exemple.equipement)}</span><small>${esc(x.aide)}</small></button>`).join("")}</div>
      ${chartes.length ? `<div class="fr-depart"><label for="charte-depart">Ou reprendre un format de la bibliothèque</label><select id="charte-depart"><option value="">— Choisir —</option>${chartes.map(b => `<option value="${esc(b.ident)}">${esc(b.nom)}</option>`).join("")}</select></div>` : ""}</section>
     <section class="fr-bloc" aria-labelledby="fr-titre-segments"><h3 id="fr-titre-segments">Ajuster les segments</h3>
      <p class="aide">Glissez une pastille, ou utilisez ses flèches, pour changer l'ordre ; « − » et « + » règlent son nombre de caractères. Survolez un segment pour son rôle.</p>
      <div id="fr-segments"></div></section>
     <details class="fr-avance" id="fr-avance"><summary>Réglages avancés : caractères, liste ou saisie, longueur maximale, listes de valeurs</summary><div id="fr-avance-corps"></div></details>
    </div>
    <div class="boite-pied fr-pied"><label for="brique-nom">Nom du format</label><input id="brique-nom" maxlength="60" placeholder="Ex. Codification client B">
     <p id="fr-message" class="fr-message" role="alert"></p><span class="fr-espace"></span>
     <button type="button" id="fr-annuler">Annuler</button><button type="button" class="prim" id="fr-enregistrer">Enregistrer le format</button></div>`, true);
  const zoneApercu = m.querySelector("#charte-apercu"), zoneSeg = m.querySelector("#fr-segments"), avance = m.querySelector("#fr-avance");
  // Grand aperçu : segments séparés et colorés (ouvrage / équipement), légende sous chacun, puis repères et nom.
  const afficher = r => {
    const p = r.partiel || {segments: [], separateur: "", ouvrage: "", equipement: ""};
    const blocs = p.segments.map((s, i) => `${i && p.separateur ? `<span class="fr-sep-car mono" aria-hidden="true">${esc(p.separateur)}</span>` : ""}<span class="fr-seg ${s.partie === "equipement" ? "eq" : "ouv"}${s.erreur ? " en-erreur" : ""}"${s.erreur ? ` title="${esc(s.erreur)}"` : ""}><b class="mono">${esc(s.valeur)}</b><small>${esc(s.court)}</small></span>`).join("");
    const rep = r.exemple || p, maxi = r.longueur_max || +etat.longueur_max_repere || meta.longueur_max, n = rep.equipement.length;
    zoneApercu.innerHTML = `<div class="fr-grand-tete"><span class="fr-legende"><span class="fr-puce ouv"></span>Repère de l'ouvrage<span class="fr-puce eq"></span>Suite pour un équipement</span>
        <span class="fr-jauge${n > maxi ? " trop" : ""}">${n} / ${maxi} caractères</span></div>
      <div class="fr-repere-grand">${blocs || `<span class="aide">Aucun segment : choisissez un modèle.</span>`}</div>
      <dl class="fr-resultat"><div><dt>Ouvrage</dt><dd class="mono">${esc(rep.ouvrage || "—")}</dd></div>
        <div><dt>Équipement : ${esc(r.exemple_libelle || "exemple")}</dt><dd class="mono">${esc(rep.equipement || "—")}</dd></div>
        ${r.noms ? `<div><dt>Nom de variable obtenu (nommage d'exemple)</dt><dd class="mono">${esc(r.noms.echange)}</dd></div>` : ""}</dl>
      ${r.erreur ? `<div class="fr-etat a-completer" id="fr-etat"><p><b>Format à compléter.</b> ${esc(r.erreur)}</p>
          ${r.completer ? `<button type="button" class="prim" id="fr-completer">Compléter automatiquement : ${esc(r.completer.actions.join(" ; "))}</button>` : ""}</div>`
        : `<div class="fr-etat complet" id="fr-etat"><p><b>Format complet, prêt à enregistrer.</b> ${esc((r.bilan || [])[0] || "")}</p>
          ${r.avis_noms ? `<p class="std-evolue">${esc(r.avis_noms)}</p>` : ""}
          <details><summary>Contrôles réussis et description du format</summary><div id="fr-bilan"><ul class="fr-bilan">${(r.bilan || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>
            <ul class="std-segments">${(r.description || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>${r.avis ? `<p class="aide">${esc(r.avis)}</p>` : ""}</div></details></div>`}`;
    m.querySelectorAll("[data-modele]").forEach(b => b.setAttribute("aria-pressed", String(!r.erreur && r.modele === b.dataset.modele)));
    const comp = m.querySelector("#fr-completer");
    if (comp) comp.onclick = () => { etat = copie({...r.completer.charte, longueur_max_repere: etat.longueur_max_repere}); rendre(); m.querySelector("#brique-nom").focus(); };
  };
  // Aperçu en temps réel : chaque clic l'envoie aussitôt, une frappe après 80 ms ; seule la dernière réponse s'affiche.
  const apercu = immediat => { clearTimeout(minuterie); const n = ++demande;
    const lancer = async () => { try { const r = await api("/api/standards/charte-apercu", {charte: etat}); if (n === demande) { dernier = r; afficher(r); } }
      catch (e) { if (n === demande) zoneApercu.textContent = e.message; } };
    if (immediat) lancer(); else minuterie = setTimeout(lancer, 80); };
  // Pastilles d'une partie du repère
  const pastille = (cle, s, i, n) => {
    const c = cat[s.type] || {longueur: [1, 8], aide: ""}, [mini, maxi] = c.longueur, ici = `${cle}:${i}`, libelle = esc(nomSeg(s));
    const reglage = s.type === "texte" ? `<input data-champ="valeur" data-cle="v:${ici}" value="${esc(s.valeur || "")}" maxlength="8" class="mono fr-texte" aria-label="Texte fixe">`
      : (s.type === "equipement" || s.type === "code_equipement") ? `<span class="fr-fixe">${s.type === "equipement" ? 4 : 2} car. fixes</span>`
      : `<button type="button" class="icone" data-long="-1" data-cle="l-:${ici}" ${+s.longueur <= mini ? "disabled" : ""} aria-label="Raccourcir ${libelle}">−</button><span class="fr-long">${esc(String(s.longueur))} car.</span><button type="button" class="icone" data-long="1" data-cle="l+:${ici}" ${+s.longueur >= maxi ? "disabled" : ""} aria-label="Allonger ${libelle}">+</button>`;
    return `<li class="fr-pastille ${cle === "equipement" ? "eq" : "ouv"}" draggable="true" data-partie="${cle}" data-i="${i}" title="${esc(c.aide)}">
      <span class="fr-p-tete"><b>${libelle}</b><button type="button" class="icone" data-retirer data-cle="x:${ici}" aria-label="Retirer ${libelle}">${V31.icon("close", 14)}</button></span>
      <span class="fr-p-corps"><button type="button" class="icone" data-bouger="-1" data-cle="b-1:${ici}" ${i ? "" : "disabled"} aria-label="Déplacer ${libelle} vers la gauche">←</button>${reglage}<button type="button" class="icone" data-bouger="1" data-cle="b1:${ici}" ${i < n - 1 ? "" : "disabled"} aria-label="Déplacer ${libelle} vers la droite">→</button></span></li>`;
  };
  const rangee = (cle, titre) => {
    const libres = meta.catalogue.filter(s => s.type !== "texte" && partieDe(s.type) === cle && !present(s.type));
    return `<div class="fr-rangee" data-rangee="${cle}"><h4>${titre}</h4><ol class="fr-pastilles">${etat[cle].map((s, i) => pastille(cle, s, i, etat[cle].length)).join("")}
      <li class="fr-ajout"><select data-ajouter="${cle}" data-cle="a:${cle}" aria-label="Ajouter un segment : ${esc(titre)}"><option value="">+ Ajouter un segment…</option>${libres.map(s => `<option value="${esc(s.type)}">${esc(s.libelle)}</option>`).join("")}<option value="texte">Texte fixe</option></select></li></ol></div>`;
  };
  const separateur = () => `<fieldset class="fr-separateur"><legend>Séparateur entre les segments</legend>${Object.entries(meta.separateurs).map(([k, l]) =>
    `<label class="fr-sep-choix"><input type="radio" name="fr-sep" value="${esc(k)}" data-cle="s:${esc(k)}" ${k === etat.separateur ? "checked" : ""}><span class="mono">${k ? esc(k) : "aucun"}</span>${/\((.*)\)/.test(l) ? `<small>${esc(l.match(/\((.*)\)/)[1])}</small>` : ""}</label>`).join("")}</fieldset>`;
  // Réglages avancés (repliés) : caractères et origine de la valeur, longueur maximale, listes de valeurs, familles.
  const listesHtml = () => {
    const avecListe = [...etat.ouvrage, ...etat.equipement].filter(s => s.source === "liste" || ["lieu", "type_ouvrage", "famille_equipement"].includes(s.type));
    if (!avecListe.length) return `<p class="aide">Aucun segment de ce format ne prend sa valeur dans une liste. Les valeurs en saisie libre se renseignent sur la fiche de chaque ouvrage, contrôlées par le format.</p>`;
    if (!listes) return `<p class="aide">Chargement des listes…</p>`;
    return avecListe.map(s => {
      if (s.type === "famille_equipement") {
        const texte = (s.valeurs || []).map(v => `${v.code};${v.libelle || ""};${(Array.isArray(v.types) ? v.types : String(v.types || "").split(/[\s,]+/)).join(" ")}`).join("\n");
        return `<section class="fr-liste"><h4>${esc(nomSeg(s))}</h4><p class="aide">Une ligne par famille : CODE;Libellé;types d'équipement du référentiel (ex. <span class="mono">P;Pompes;PM SU</span>). La table est figée dans le format : un ouvrage ne change jamais de famille en silence.</p>
          <textarea id="fr-familles" rows="4" class="mono" aria-label="Familles d'équipement">${esc(texte)}</textarea>
          ${(listes.valeurs_segments?.famille_equipement || []).length ? `<button type="button" id="fr-familles-commune">Reprendre la liste commune (${listes.valeurs_segments.famille_equipement.length})</button>` : ""}</section>`;
      }
      const groupe = s.type === "lieu" ? "lieux" : s.type === "type_ouvrage" ? "types_ouvrage" : `segment:${s.type}`;
      const valeurs = s.type === "lieu" ? listes.lieux : s.type === "type_ouvrage" ? listes.types_ouvrage : (listes.valeurs_segments?.[s.type] || []);
      const nonConformes = valeurs.filter(v => s.longueur && String(v.code).length !== +s.longueur).length;
      return `<section class="fr-liste"><h4>${esc(nomSeg(s))} <span class="aide">${valeurs.length} valeur(s) dans la liste commune</span></h4>
        ${valeurs.length ? `<p class="mono fr-valeurs">${valeurs.slice(0, 12).map(v => esc(v.code) + (v.libelle ? " — " + esc(v.libelle) : "")).join(" · ")}${valeurs.length > 12 ? " …" : ""}</p>` : ""}
        ${nonConformes ? `<p class="std-evolue">${nonConformes} code(s) n'ont pas ${esc(String(s.longueur))} caractères : ils seront refusés sur la fiche d'un ouvrage de ce format.</p>` : ""}
        ${s.type === "type_ouvrage" ? `<p class="aide">Les types d'ouvrage se gèrent dans « Gérer les listes » de la fiche ouvrage.</p>`
          : `<label for="fr-import-${esc(s.type)}">Ajouter des valeurs (une ligne « CODE;Libellé », copier-coller depuis Excel accepté)</label>
             <textarea id="fr-import-${esc(s.type)}" rows="2" class="mono" placeholder="${esc("X".repeat(+s.longueur || 2))};Libellé"></textarea>
             <button type="button" data-importer="${esc(groupe)}" data-zone="fr-import-${esc(s.type)}">Importer dans la liste</button>`}</section>`;
    }).join("");
  };
  const avanceHtml = () => {
    const lignes = ["ouvrage", "equipement"].flatMap(cle => etat[cle].map((s, i) => { const c = cat[s.type] || {caracteres: [], sources: []};
      const car = s.caracteres && c.caracteres.length > 1 ? `<select data-champ="caracteres" data-cle="c:${cle}:${i}" aria-label="Caractères ${esc(nomSeg(s))}">${opts(c.caracteres, s.caracteres, k => meta.caracteres[k])}</select>`
        : esc(meta.caracteres[s.caracteres || c.caracteres[0]] || "—");
      const src = s.source && c.sources.length > 1 ? `<select data-champ="source" data-cle="o:${cle}:${i}" aria-label="Valeur ${esc(nomSeg(s))}">${opts(c.sources, s.source, k => k === "liste" ? "liste de codes" : "saisie libre")}</select>`
        : esc(s.source ? (s.source === "liste" ? "liste de codes" : "saisie libre") : ["lieu", "type_ouvrage"].includes(s.type) ? "liste de codes" : "—");
      return `<tr class="fr-av-ligne" data-partie="${cle}" data-i="${i}"><th scope="row">${esc(nomSeg(s))}</th><td>${car}</td><td>${src}</td><td class="aide">${esc(c.aide || "")}</td></tr>`; }));
    return `<div class="fr-av-max"><label for="charte-longueur-max">Longueur maximale du repère (8 à ${meta.longueur_max})</label><input id="charte-longueur-max" inputmode="numeric" class="std-court" value="${esc(String(etat.longueur_max_repere ?? meta.longueur_max))}"></div>
      <div class="fr-av-defile"><table class="o-tableau fr-av-table"><thead><tr><th>Segment</th><th>Caractères</th><th>Valeur</th><th>Rôle</th></tr></thead><tbody>${lignes.join("")}</tbody></table></div>
      <h4>Listes de valeurs</h4>${listesHtml()}`;
  };
  const deplacer = (cle, i, j) => { if (i === j || j < 0 || j >= etat[cle].length) return; const [s] = etat[cle].splice(i, 1); etat[cle].splice(j, 0, s); rendre(); };
  const rendre = () => {
    const garde = focusApres || document.activeElement?.dataset?.cle || ""; focusApres = "";
    zoneSeg.innerHTML = rangee("ouvrage", "Repère de l'ouvrage") + rangee("equipement", "Suite du repère pour un équipement") + separateur();
    m.querySelector("#fr-avance-corps").innerHTML = avanceHtml();
    if (etat.equipement.some(s => s.type === "famille_equipement" && !(s.valeurs || []).length)) avance.open = true;   // table à remplir
    brancher();
    const cible = garde && m.querySelector(`[data-cle="${CSS.escape(garde)}"]`);
    if (cible && !cible.disabled) cible.focus(); else if (garde) (m.querySelector(`[data-cle="${CSS.escape(garde.replace(/^b-?1/, garde.startsWith("b-1") ? "b1" : "b-1"))}"]`) || m.querySelector("[data-ajouter]"))?.focus();
    apercu(true);
  };
  const brancher = () => {
    m.querySelectorAll(".fr-pastille").forEach(li => {
      const cle = li.dataset.partie, liste = etat[cle], i = +li.dataset.i, s = liste[i];
      li.querySelectorAll("[data-champ]").forEach(ch => ch.oninput = () => { s[ch.dataset.champ] = ch.value.toUpperCase(); apercu(false); });
      li.querySelectorAll("[data-long]").forEach(b => b.onclick = () => { const pas = +b.dataset.long;
        s.longueur = s.type === "annee" ? (pas > 0 ? 4 : 2) : +s.longueur + pas; rendre(); });
      li.querySelectorAll("[data-bouger]").forEach(b => b.onclick = () => { const j = i + +b.dataset.bouger; focusApres = `b${b.dataset.bouger}:${cle}:${j}`; deplacer(cle, i, j); });
      li.querySelector("[data-retirer]").onclick = () => { liste.splice(i, 1); focusApres = `a:${cle}`; rendre(); };
      li.ondragstart = ev => { glisse = {cle, i}; li.classList.add("glisse"); try { ev.dataTransfer.effectAllowed = "move"; ev.dataTransfer.setData("text/plain", String(i)); } catch (_) { /* navigateur sans transfert */ } };
      li.ondragend = () => { glisse = null; li.classList.remove("glisse"); };
      li.ondragover = ev => { if (glisse && glisse.cle === cle) { ev.preventDefault(); li.classList.add("cible"); } };
      li.ondragleave = () => li.classList.remove("cible");
      li.ondrop = ev => { ev.preventDefault(); li.classList.remove("cible"); if (glisse && glisse.cle === cle) deplacer(cle, glisse.i, i); };
    });
    m.querySelectorAll("[data-ajouter]").forEach(sel => sel.onchange = () => { const type = sel.value, cle = sel.dataset.ajouter; if (!type) return;
      if (type === "texte") etat[cle].push(neuf("texte"));
      else { // segment rangé à sa place habituelle (ordre du catalogue), puis librement déplaçable
        const rang = x => meta.catalogue.findIndex(s => s.type === x), ici = etat[cle].findIndex(s => s.type !== "texte" && rang(s.type) > rang(type));
        etat[cle].splice(ici < 0 ? etat[cle].length : ici, 0, neuf(type)); }
      focusApres = `a:${cle}`; rendre(); });
    m.querySelectorAll('input[name="fr-sep"]').forEach(r => r.onchange = () => { etat.separateur = r.value; apercu(true); });
    m.querySelectorAll(".fr-av-ligne").forEach(tr => tr.querySelectorAll("[data-champ]").forEach(ch => ch.onchange = () => { etat[tr.dataset.partie][+tr.dataset.i][ch.dataset.champ] = ch.value; rendre(); }));
    const lg = m.querySelector("#charte-longueur-max"); if (lg) lg.oninput = () => { etat.longueur_max_repere = lg.value; apercu(false); };
    const fam = m.querySelector("#fr-familles"), segFam = etat.equipement.find(s => s.type === "famille_equipement");
    if (fam) fam.oninput = () => { segFam.valeurs = fam.value.split(/\r?\n/).filter(x => x.trim()).map(x => { const [code, libelle, types] = x.split(/;|\t/).map(y => (y || "").trim());
      return {code, libelle: libelle || "", types: types || ""}; }); apercu(false); };
    const famC = m.querySelector("#fr-familles-commune");
    if (famC) famC.onclick = () => { segFam.valeurs = listes.valeurs_segments.famille_equipement.map(v => ({...v})); rendre(); };
    m.querySelectorAll("[data-importer]").forEach(b => b.onclick = async () => {
      const texte = m.querySelector("#" + b.dataset.zone).value;
      try { const r = await api("/api/listes-ouvrage/importer", {groupe: b.dataset.importer, texte}); listes = r; E.listes = r;
        toast(`${r.ajoutees} valeur(s) ajoutée(s) à la liste${r.ignorees ? `, ${r.ignorees} déjà présente(s)` : ""}.`); rendre(); }
      catch (e) { toast(e.message, true); } });
  };
  m.querySelectorAll("[data-modele]").forEach(b => b.onclick = () => { etat = copie(modeles.find(x => x.ident === b.dataset.modele).charte); rendre(); });
  const depart = m.querySelector("#charte-depart");
  if (depart) depart.onchange = () => { const b = chartes.find(x => x.ident === depart.value); if (b) { etat = copie(b); rendre(); } };
  m.querySelector("#fr-enregistrer").onclick = async () => {
    const nom = m.querySelector("#brique-nom").value, message = m.querySelector("#fr-message");
    message.textContent = "";
    try { const r = await api("/api/standards/action", {action: "brique", famille: "charte", nom, contenu: etat});
      const fam = etat.equipement.find(s => s.type === "famille_equipement");
      if (fam && (fam.valeurs || []).length)        // familles reprises dans la liste commune (réutilisables), jamais remplacées
        try { await api("/api/listes-ouvrage/importer", {groupe: "segment:famille_equipement", texte: fam.valeurs.map(v => `${v.code};${v.libelle || v.code};${Array.isArray(v.types) ? v.types.join(" ") : v.types}`).join("\n")}); } catch (_) { /* liste commune facultative */ }
      E.standards = r; vueStandards(); toast(`Format « ${nom.trim()} » ajouté à la bibliothèque.`);       // l'avis « charte du client » est montré sous l'aperçu
      apres(r, r.brique); }
    catch (e) { message.textContent = e.message; (/^Nom/.test(e.message) ? m.querySelector("#brique-nom") : m.querySelector("#fr-completer") || m.querySelector("#fr-enregistrer")).focus(); }
  };
  m.querySelector("#fr-annuler").onclick = () => { if (annuler) annuler(); else fermerModale(); };
  api("/api/listes-ouvrage").then(r => { listes = r; m.querySelector("#fr-avance-corps").innerHTML = avanceHtml(); brancher(); }).catch(() => {});
  rendre();
  m.querySelector(".fr-modele")?.focus();
}
async function choixStandard(c) {
  const s = c.querySelector("#standard-choix"); if (!s) return;
  let d; try { d = await api("/api/standards"); } catch (e) { s.innerHTML = `<option value="">${esc(e.message)}</option>`; return; }
  const actifs = d.standards.filter(x => x.statut === "actif");
  const garde = E.standardCreation && actifs.some(x => x.ident === E.standardCreation) ? E.standardCreation : actifs[0]?.ident;
  s.innerHTML = actifs.map(x => `<option value="${esc(x.ident)}" ${x.ident === garde ? "selected" : ""}>${esc(x.nom)} (v${esc(String(x.version))})</option>`).join("");
  const premiere = !E.standardsListe;
  E.standardsListe = actifs; E.standardCreation = garde;
  // La charte du standard choisi règle la saisie du lieu, du type et du numéro, et l'aperçu du repère (19/11).
  s.onchange = () => { E.standardCreation = s.value; if (E.ficheDraft) E.ficheDraft.numero_ouvrage = ""; detailOuvrage(c); };
  // Lot 5 : le standard choisi détermine le référentiel de l'ouvrage (lecture seule).
  const ref = c.querySelector("#standard-referentiel"), choisi = actifs.find(x => x.ident === garde);
  const lie = E.ouvrage?.referentiel?.rattachement;
  if (ref) ref.textContent = lie && !lie.implicite ? `Référentiel de l'ouvrage : ${lie.nom} (déjà rattaché).`
    : choisi ? `Référentiel de l'ouvrage : ${referentielDuStandard(choisi)} (déterminé par le standard).` : "";
  // Lot O1 : le standard livré n'est qu'un exemple ; le dire sans rien imposer (aucune étape obligatoire).
  const avisExemple = c.querySelector("#standard-exemple");
  if (avisExemple) avisExemple.innerHTML = choisi && choisi.ident === STANDARD_EXEMPLE
    ? `Exemple livré avec OGIAS, à copier et adapter : définissez votre propre standard (codification, plan d'adressage, outils) dans <a href="#/standards">Outils › Standards d'ingénierie</a>.` : "";
  if (premiere && charteCourante().charte) detailOuvrage(c);
}
/* Appliquer un standard à un ouvrage existant (19/11) : seulement à la demande, après aperçu de ce qui change. */
async function modaleAppliquerStandard(c, preselection) {
  let d; try { d = await api("/api/standards"); } catch (e) { return toast(e.message, true); }
  const actifs = d.standards.filter(x => x.statut === "actif");
  const m = ouvrirModale(`<div class="boite-tete"><h2>Appliquer un standard d'ingénierie</h2>
    <p>Le plan mémoire, le décalage Modbus, la supervision et l'IHM de l'ouvrage prennent les valeurs du standard. L'identification, l'automate, les équipements et les adresses déjà validées ne changent pas.</p></div>
    <div class="boite-corps std-formulaire"><label for="appliquer-standard">Standard</label><select id="appliquer-standard">${actifs.map(x => `<option value="${esc(x.ident)}" ${x.ident === preselection ? "selected" : ""}>${esc(x.nom)} (v${esc(String(x.version))})</option>`).join("")}</select>
     <div id="appliquer-apercu" class="std-apercu" aria-live="polite"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="appliquer-ok">Appliquer</button></div>`);
  const sel = m.querySelector("#appliquer-standard"), zone = m.querySelector("#appliquer-apercu");
  const apercu = async () => {
    zone.textContent = "…";
    try { const r = await api("/api/standards/appliquer", {ident: sel.value});
      zone.innerHTML = r.apercu.length ? `<b>Ce qui changera sur l'ouvrage :</b><ul>${r.apercu.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`
        : "<p>Aucun réglage ne change : seule la référence au standard est mise à jour.</p>"; }
    catch (e) { zone.textContent = e.message; }
  };
  sel.onchange = apercu; apercu();
  m.querySelector("#appliquer-ok").onclick = async () => {
    try { const r = await api("/api/standards/appliquer", {ident: sel.value, confirme: true}); fermerModale();
      toast(`Standard « ${r.nom} » v${r.version} appliqué` + (r.applique.length ? ` : ${r.applique.length} réglage(s) modifié(s).` : ".") + (r.alertes.length ? " " + r.alertes.join(" ") : ""), !!r.alertes.length);
      await recharger(); } catch (e) { toast(e.message, true); }
  };
}
/* Outils d'ingénierie de l'ouvrage (18/11 : un logiciel universel) : l'utilisateur choisit les outils réellement
   utilisés ; OGIAS affiche les règles qui en découlent. La source d'acquisition et la communication restent saisies
   dans la fiche d'identification ; la supervision et l'IHM se choisissent ici, dans les listes du référentiel. */
/* Lot O11 (P4) : état replié / déplié du bloc Outils mémorisé sur le poste (replié par défaut). */
function outilsOuverts() { try { return localStorage.getItem("ogias-o11-outils") === "ouvert"; } catch (e) { return false; } }
async function blocOutils(c) {
  const zone = c.querySelector("#bloc-outils"); if (!zone) return;
  const memoriser = ouvert => { try { localStorage.setItem("ogias-o11-outils", ouvert ? "ouvert" : "replie"); } catch (e) { /* stockage indisponible */ } };
  // L'événement « toggle » est asynchrone : un rechargement juste après le clic pouvait perdre l'état. On l'écrit donc
  // tout de suite, au clic sur le résumé (l'état d'arrivée est l'inverse de l'état courant), et à chaque bascule.
  // L'écouteur est posé sur le bloc (qui reste en place) et non sur le résumé, que le rendu ci-dessous remplace.
  zone.addEventListener("click", ev => { if (ev.target.closest && ev.target.closest("summary")) memoriser(!zone.open); });
  zone.ontoggle = () => memoriser(zone.open);
  let t; try { t = await api("/api/outils"); } catch (e) { zone.querySelector(".vide-bloc").textContent = e.message; return; }
  if (!document.body.contains(zone)) return;
  const choix = (id, libelle, valeur, liste, vide) => `<label for="${id}">${libelle}</label><select id="${id}"><option value="">${vide}</option>
    ${[...new Set([...liste, ...(valeur ? [valeur] : [])])].map(x => `<option ${x === valeur ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>`;
  // Lot O11 (V3) : bloc repliable ; replié, il se résume en une ligne (automate · supervision · IHM · règles propres).
  const resume = [t.automate || "automate non renseigné", t.supervision || "supervision aucune", `IHM ${t.ihm || "aucune"}`,
    `${t.contraintes.length} règle${t.contraintes.length > 1 ? "s" : ""} propre${t.contraintes.length > 1 ? "s" : ""}`].map(esc).join(" · ");
  zone.innerHTML = `<summary class="bloc-tete"><h2>Outils d'ingénierie</h2><span class="fiche-resume">${resume}</span></summary>
   <p class="aide outils-aide">Les outils réellement utilisés sur l'ouvrage ; OGIAS applique les règles qui leur sont propres.</p>
   <div class="outils-grille">
    <div class="outil"><span class="outil-cat">Automate / source d'acquisition</span><b>${esc(t.automate || "non renseigné")}</b><small>${t.gamme ? `gamme ${esc(t.gamme)}` : "gamme non décrite dans OGIAS : aucune règle propre"} · fiche d'identification</small></div>
    <div class="outil"><span class="outil-cat">Communication</span><b>${esc(t.telegestion || "non renseignée")}</b><small>fiche d'identification</small></div>
    <div class="outil">${choix("outil-supervision", "Supervision", t.supervision, t.supervisions, "— Aucune —")}</div>
    <div class="outil">${choix("outil-ihm", "IHM", t.ihm, t.ihms, "— Aucune —")}</div>
   </div>
   <p class="outils-standard">${t.standard ? `Créé selon le standard <a href="#/standards"><b>${esc(t.standard.nom)}</b> v${esc(String(t.standard.version))}</a> le ${esc(t.standard.applique_le)}${t.standard_a_evolue ? ' · <span class="std-evolue">le standard a évolué depuis</span>' : ""}${t.standard_ecarts.length ? ` · ${t.standard_ecarts.length} réglage(s) modifié(s) sur cet ouvrage : ${t.standard_ecarts.map(esc).join(" ; ")}` : ""}` : "Ouvrage créé avant les standards d'ingénierie : ses réglages sont ceux affichés ici."}</p>
   <div class="boutons-ligne outils-actions"><button type="button" id="outils-appliquer-standard">${t.standard_a_evolue ? `Appliquer la version ${esc(String(t.standard_version_actuelle))} du standard…` : "Appliquer un standard…"}</button><button type="button" id="outils-reprendre">Reprendre les réglages d'un autre ouvrage…</button><button type="button" class="lien" id="outils-plages">Plan mémoire %MW (Adressage)</button></div>
   <div class="outils-regles"><b>Règles propres aux outils choisis</b>${t.contraintes.length ? `<ul>${t.contraintes.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "<p>Aucune : les outils choisis ne sont pas décrits dans OGIAS, aucune contrainte n'est supposée.</p>"}</div>`;
  const enregistrer = async corps => { try { await api("/api/outils/action", corps); toast("Outils de l'ouvrage enregistrés."); blocOutils(c); } catch (e) { toast(e.message, true); blocOutils(c); } };
  zone.querySelector("#outil-supervision").onchange = ev => enregistrer({supervision: ev.target.value});
  zone.querySelector("#outil-ihm").onchange = ev => enregistrer({ihm: ev.target.value});
  zone.querySelector("#outils-plages").onclick = () => naviguer("#/adressage");
  zone.querySelector("#outils-appliquer-standard").onclick = () => modaleAppliquerStandard(c, t.standard?.ident);
  zone.querySelector("#outils-reprendre").onclick = async () => {
    let s; try { s = await api("/api/reglages/sources"); } catch (e) { return toast(e.message, true); }
    if (!s.ouvrages.length) return toast("Aucun autre ouvrage enregistré.", true);
    const m = ouvrirModale(`<div class="boite-tete"><h2>Reprendre les réglages d'un autre ouvrage</h2>
      <p>Repris : supervision, IHM, plan mémoire %MW et décalage Modbus. L'automate et la communication ne sont repris que s'ils ne sont pas encore renseignés ici. Les équipements et les adresses ne sont jamais copiés.</p></div>
      <div class="boite-corps"><label for="reprendre-source">Ouvrage source</label><select id="reprendre-source">${s.ouvrages.map(x => `<option value="${esc(x.chemin)}">${esc(x.repere)} · ${esc(x.libelle)}${x.automate && x.automate !== "—" ? ` · ${esc(x.automate)}` : ""}</option>`).join("")}</select></div>
      <div class="boite-pied"><button type="button" id="reprendre-annuler">Annuler</button><button type="button" class="prim" id="reprendre-ok">Reprendre</button></div>`);
    m.querySelector("#reprendre-annuler").onclick = fermerModale;
    m.querySelector("#reprendre-ok").onclick = async () => {
      try { const r = await api("/api/reglages/reprendre", {chemin: m.querySelector("#reprendre-source").value}); fermerModale();
        toast("Repris : " + r.repris.join(", ") + "." + (r.alertes.length ? " " + r.alertes.join(" ") : ""), !!r.alertes.length);
        await recharger(); } catch (e) { toast(e.message, true); }
    };
  };
}
async function contenuDetail() {
  const c = $("#contenu"), s = E.sel;
  if (s.nature === "eq" && eqParIdent(s.valeur)) {
    const fiche = await api("/api/equipement?ident=" + s.valeur);
    if (!document.body.contains(c) || E.sel !== s) return;    // l'écran a changé pendant le chargement
    return detailEquipement(fiche);
  }
  if (s.nature === "uf" || s.nature === "commun") return detailGroupe();
  E.sel = {nature: "ouvrage", valeur: ""};
  detailOuvrage(c);
}
function champ(id, label, valeur, attrs = "") { return `<label for="${id}">${label}</label><input id="${id}" data-champ="${id}" value="${esc(valeur)}" ${attrs}>`; }
function selectListe(id, label, valeur, options, vide = "— Non défini —") {
  const entries = options.map(o => typeof o === "string" ? {code: o, libelle: o} : o);
  const ancien = valeur && !entries.some(o => o.code === valeur) ? `<option value="${esc(valeur)}" selected>${esc(valeur)} (valeur historique)</option>` : "";
  const opt = o => `<option value="${esc(o.code)}" ${o.code === valeur ? "selected" : ""}>${esc(o.code)}${o.libelle && o.libelle !== o.code ? " — " + esc(o.libelle) : ""}</option>`;
  // Lieux classés par leur regroupement (choisi par l'utilisateur : exploitant, secteur...), « Autres lieux » en dernier.
  const groupesLieux = [...new Set(entries.map(o => (o.regie || "AUTRE").toUpperCase()))].sort((a, b) => (a === "AUTRE") - (b === "AUTRE"));
  const choix = id === "lieu"
    ? groupesLieux.map(code => {
          const lignes = entries.filter(o => (o.regie || "AUTRE").toUpperCase() === code);
          return lignes.length ? `<optgroup label="${esc(code === "AUTRE" ? "Autres lieux" : code)}">${lignes.map(opt).join("")}</optgroup>` : "";
        }).join("")
    : id === "automate"
    // Sources classées : automate, télégestion, E/S déportées (catégories du référentiel d'identification).
    ? CATEGORIES_SOURCES.map(cat => {
          const lignes = entries.filter(o => categorieSource(o.code) === cat);
          return lignes.length ? `<optgroup label="${esc(cat === "Autres" ? "Autres sources" : cat)}">${lignes.map(opt).join("")}</optgroup>` : "";
        }).join("")
    : entries.map(opt).join("");
  return `<label for="${id}">${esc(label)}</label><div class="select-avec-aide"><select id="${id}" data-choix="${id}">
    <option value="">${esc(vide)}</option>${choix}${ancien}</select></div>`;
}
/* Charte de nommage qui s'applique à la fiche (19/11) : celle de l'ouvrage ; en création, celle du standard choisi.
   charte null : charte OGIAS (motifs, messages et aperçu d'avant). */
function charteCourante() {
  const o = E.ouvrage || {};
  if (o.en_conception && E.standardsListe) {
    const s = E.standardsListe.find(x => x.ident === E.standardCreation) || E.standardsListe[0];
    if (s) { const ch = s.briques.charte; return {charte: ch && ch.ogias === false ? ch : null, motifs: s.motifs, nom: ch?.nom || ""}; }
  }
  return {charte: o.charte_client || null, motifs: o.charte_motifs, nom: o.charte_client?.nom || ""};
}
const selonMotif = (motif, valeur) => new RegExp(`^(?:${motif})$`).test(valeur || "");
/* Lot O4 : le lieu n'est obligatoire que si la charte contient un segment lieu (charte d'exemple : toujours). */
const lieuRequis = motifs => !motifs || motifs.lieu_requis !== false;
const lieuAccepte = (motifs, lieu) => selonMotif(motifs.lieu.motif, lieu) || (!lieuRequis(motifs) && !lieu);
const ouvrageIdentifie = o => !!o.identification.code_ouvrage && (!!o.identification.lieu || !lieuRequis(o.charte_motifs));
function repereSelon(ch, lieu, code, numero, avecEquipement, segments = {}) {
  const v = s => ({lieu, type_ouvrage: code, numero_ouvrage: numero, texte: s.valeur, sous_ensemble: "00", equipement: "PM01"})[s.type] ?? segments[s.type];
  return [...ch.ouvrage, ...(avecEquipement ? ch.equipement : [])].map(v).filter(Boolean).join(ch.separateur || "");
}
function detailOuvrage(c) {
  const o = E.ouvrage, i = E.ficheDraft || o.identification, l = E.listes || {lieux:[], types_ouvrage:[], automates:[], protocoles:[]};
  const cc = charteCourante(), nChiffres = cc.motifs.longueur_numero;
  const okLieu = lieuAccepte(cc.motifs, i.lieu), okCode = selonMotif(cc.motifs.code_ouvrage.motif, i.code_ouvrage);
  const etoileLieu = lieuRequis(cc.motifs) ? " *" : " (facultatif)";
  const placeNumero = cc.charte ? `${nChiffres} chiffre(s)` : "01 à 99";
  const actuelNumero = i.numero_ouvrage || "";
  const parDomaine = {};
  o.equipements.forEach(e => parDomaine[e.domaine || "Non classé"] = (parDomaine[e.domaine || "Non classé"] || 0) + 1);
  const acoder = o.equipements.filter(e => e.etat === "à coder").length;
  const typeActuel = l.types_ouvrage.find(t => t.code === i.code_ouvrage);
  // Fiche enregistrée et complète : repliée sur une ligne de résumé pour laisser la place aux équipements.
  // Elle reste dépliée si elle est incomplète, modifiée et non enregistrée, ou si l'utilisateur l'a ouverte.
  const ficheOuverte = o.en_conception || E.ficheDirty || !okLieu || !okCode || E.ficheOuverte === true;
  // Lot O3 : segments élargis demandés par la charte (site, unité, zone, ligne, fonction, niveau, année).
  const segsCharte = cc.motifs.segments || [], valSegs = i.segments || {};
  const champSegment = sg => sg.source === "liste"
    ? selectListe(`seg-${sg.type}`, `${sg.libelle} *`, valSegs[sg.type] || "", (l.valeurs_segments || {})[sg.type] || [], `— ${sg.libelle} (${sg.consigne}) —`)
    : `<label for="seg-${esc(sg.type)}">${esc(sg.libelle)} *</label><input id="seg-${esc(sg.type)}" data-champ="seg" value="${esc(valSegs[sg.type] || "")}" maxlength="${sg.longueur}" placeholder="${esc(sg.consigne)}">`;
  const champsSegments = segsCharte.map(sg => `<div class="creation-champ">${champSegment(sg)}</div>`).join("");
  const ancienType = i.code_ouvrage && !typeActuel ? `<option value="${esc(i.code_ouvrage)}" selected>${esc(i.code_ouvrage)} — ${esc(i.type_ouvrage || "Ancien type hors référentiel")}</option>` : "";
  c.innerHTML = `<div class="fil">${esc(o.prefixe || "Nouvel ouvrage")} · ${o.en_conception ? (o.creation_en_attente ? "Création non confirmée" : "Brouillon") : "Fiche enregistrée"}</div>
   ${avisReferentielOuvrage(o)}
   ${o.referentiel?.sauvegarde_adoption ? `<div class="note adoption-retour"><b>Sauvegarde avant adoption</b>
     <a id="ref-sauvegarde" href="/api/export?quoi=sauvegarde_adoption" download>Télécharger la sauvegarde du projet</a>
     ${o.referentiel.adoption_annulable ? `<button id="ref-annuler-adoption">Annuler l'adoption</button>` : ""}
     ${o.referentiel.sauvegarde_annulation_adoption ? `<a href="/api/export?quoi=sauvegarde_annulation_adoption" download>Télécharger l'état avant annulation</a>` : ""}</div>` : ""}
   ${!o.en_conception && (!okLieu || !okCode) ? `<div class="avert" id="fiche-identification-avert">Pour commencer : sélectionnez ${lieuRequis(cc.motifs) ? `un lieu (${cc.charte ? esc(cc.motifs.lieu.consigne) : "4 caractères"}) et ` : ""}un type d'ouvrage (${cc.charte ? esc(cc.motifs.code_ouvrage.consigne) : "code à 2 lettres"}). Vous pouvez enrichir ces listes avec « Gérer les listes ».</div>` : ""}
   ${o.en_conception ? `<div class="bloc">` : `<details class="bloc fiche-ouvrage" id="fiche-ouvrage" ${ficheOuverte ? "open" : ""}>`}${o.en_conception ? `<div class="bloc-tete">` : `<summary class="bloc-tete" title="Afficher ou replier la fiche d'identification">`}<h2>Identification de l'ouvrage</h2><span class="aide">${esc(i.mode === "Existant" ? "Projet existant" : "Projet neuf")}</span>${o.en_conception ? "" : `<span class="fiche-resume"><b class="mono">${esc(o.prefixe || "")}</b> · ${esc(i.libelle || "sans libellé")} · source ${esc(i.automate || "non renseignée")} · révision ${esc(i.revision || "—")}</span>`}<div class="droite"><button id="gerer-listes" type="button">${V31.icon("settings",14)} Gérer les listes…</button></div>${o.en_conception ? `</div>` : `</summary>`}
     ${o.en_conception ? `<div class="creation-identite">
       <div class="creation-projet">${esc(i.mode === "Existant" ? "Projet existant — conservation des adresses" : "Projet neuf — génération et adressage")}</div>
       <div class="creation-grille">
        <div class="creation-champ">${selectListe("lieu", "Lieu" + etoileLieu, i.lieu, l.lieux, lieuRequis(cc.motifs) ? "— Sélectionner un lieu —" : "— Aucun lieu (absent du format) —")}</div>
        <div class="creation-champ"><label for="type_ouvrage">Type d'ouvrage *</label><select id="type_ouvrage"><option value="">— Sélectionner un type —</option>${l.types_ouvrage.map(t => `<option value="${esc(t.code)}" ${t.code === i.code_ouvrage ? "selected" : ""}>${esc(t.libelle)} (${esc(t.code)})</option>`).join("")}${ancienType}</select></div>
        <div class="creation-champ">${champ("libelle", "Libellé de l'ouvrage *", i.libelle, 'placeholder="Désignation de l’ouvrage"')}</div>
        <div class="creation-champ"><label for="numero_ouvrage">Numéro d'ouvrage *</label><div class="numero-ouvrage-choix"><input id="numero_ouvrage" data-champ="numero_ouvrage" value="${esc(E.ficheDraft?.numero_ouvrage ?? actuelNumero)}" maxlength="${nChiffres}" inputmode="numeric" placeholder="${placeNumero}" title="Proposé automatiquement et modifiable"><button type="button" id="proposer-numero">Proposer</button></div></div>
        <div class="creation-champ"><label for="code-ouvrage-affiche">Code généré</label><div class="code-ouvrage-affiche" id="code-ouvrage-affiche" aria-live="polite"></div><input id="code_ouvrage" type="hidden" value="${esc(i.code_ouvrage)}"></div>
        ${champsSegments}
        <div class="creation-champ">${champ("localisation", "Localisation précise", i.localisation, 'placeholder="Adresse, site ou précision géographique"')}</div>
       </div>
       <details class="creation-avance"><summary>Paramètres du projet <span>facultatifs au démarrage</span></summary>
        <div class="creation-grille">
          <div class="creation-champ">${selectListe("automate", "Source d'acquisition", i.automate, l.automates, "— Automate, télégestion ou E/S déportées —")}</div>
          <div class="creation-champ"><label for="communication-choix">Communication</label><button class="selection-multiple" id="communication-choix" data-valeur="${esc(i.communication || "")}" type="button">${esc(i.communication || "— Choisir les protocoles —")} <span aria-hidden="true">▾</span></button></div>
          <div class="creation-champ">${champ("revision", "Révision", i.revision, 'maxlength="4" title="Règle documentaire conservée"')}</div>
        </div>
       </details>
       <div class="creation-champ creation-standard"><label for="standard-choix">Standard d'ingénierie</label><select id="standard-choix"><option value="">Chargement…</option></select>
         <small>Réglages du client copiés dans l'ouvrage à sa création. <a href="#/standards">Voir les standards</a></small>
         <small class="rc-reference-creation" id="standard-referentiel" aria-live="polite"></small>
         <small class="std-exemple-avis" id="standard-exemple" aria-live="polite"></small></div>
      </div>` : `<div class="formulaire formulaire-ouvrage">
       ${selectListe("lieu", lieuRequis(cc.motifs) ? "Lieu" : "Lieu (facultatif)", i.lieu, l.lieux, lieuRequis(cc.motifs) ? "— Sélectionner un lieu —" : "— Aucun lieu (absent du format) —")}
       <label for="type_ouvrage">Type d'ouvrage</label><select id="type_ouvrage"><option value="">— Sélectionner un type —</option>${l.types_ouvrage.map(t => `<option value="${esc(t.code)}" ${t.code === i.code_ouvrage ? "selected" : ""}>${esc(t.libelle)} (${esc(t.code)})</option>`).join("")}${ancienType}</select>
       ${champ("libelle", "Libellé de l’ouvrage", i.libelle, 'placeholder="Désignation de l’ouvrage"')}
       <label for="numero_ouvrage">Numéro d’ouvrage</label><div class="numero-ouvrage-choix"><input id="numero_ouvrage" data-champ="numero_ouvrage" value="${esc(E.ficheDraft?.numero_ouvrage ?? actuelNumero)}" maxlength="${nChiffres}" inputmode="numeric" placeholder="${placeNumero}" title="Proposé automatiquement et modifiable"><button type="button" id="proposer-numero">Proposer</button></div>
       <label for="code-ouvrage-affiche">Code généré</label><div class="code-ouvrage-affiche" id="code-ouvrage-affiche" aria-live="polite"></div>
       <input id="code_ouvrage" type="hidden" value="${esc(i.code_ouvrage)}">
       ${segsCharte.map(champSegment).join("")}
       ${champ("localisation", "Localisation précise", i.localisation, 'placeholder="Adresse, site ou précision géographique"')}
       ${selectListe("automate", "Source d'acquisition", i.automate, l.automates, "— Automate, télégestion ou E/S déportées —")}
       <label for="communication-choix">Communication</label><button class="selection-multiple" id="communication-choix" data-valeur="${esc(i.communication || "")}" type="button">${esc(i.communication || "— Choisir les protocoles —")} <span aria-hidden="true">▾</span></button>
       ${champ("revision", "Révision", i.revision, 'maxlength="4" title="Règle documentaire à valider : non modifiée automatiquement"')}
</div>`}
     <p class="aide-champs">${cc.charte ? `Code selon la charte « ${esc(cc.nom)} » du standard choisi : ${lieuRequis(cc.motifs) ? `lieu (${esc(cc.motifs.lieu.consigne)}), ` : "lieu facultatif (absent du format), "}type (${esc(cc.motifs.code_ouvrage.consigne)}), numéro (${esc(cc.motifs.numero_ouvrage.consigne)})${segsCharte.map(sg => `, ${esc(sg.libelle.toLowerCase())} (${esc(sg.consigne)})`).join("")}.` : "Code : lieu (4) + type (2) + numéro (2)."} Le numéro est proposé automatiquement et peut être modifié ; aucune modification n'est enregistrée sans confirmation.</p>
     <div id="fiche-erreur" class="erreur-form" role="alert"></div>
     <div class="fiche-actions">
       <span id="fiche-etat" class="etat-fiche">${o.creation_en_attente ? "Non enregistré — complétez puis confirmez" : (o.en_conception ? "Brouillon enregistré" : "Fiche enregistrée")}</span>
       <button type="button" id="fiche-annuler">Annuler</button>
       ${o.en_conception ? `<button type="button" id="fiche-brouillon">Enregistrer brouillon</button><button type="button" class="prim" id="fiche-creer">Créer l'ouvrage</button>`
         : `<button type="button" id="fiche-modifier" disabled>Enregistrer les modifications</button>`}
     </div>
     ${o.en_conception ? "" : `<div class="repere-live">${texteRepere(i.lieu || "????", i.code_ouvrage || "??", actuelNumero || "--", okLieu, okCode)}</div>`}
   ${o.en_conception ? `</div>` : `</details>`}
   ${ligneReferentielOuvrage(o)}
   ${o.en_conception ? "" : `<details class="bloc outils-ouvrage" id="bloc-outils" aria-label="Outils d'ingénierie de l'ouvrage" ${outilsOuverts() ? "open" : ""}><summary class="bloc-tete"><h2>Outils d'ingénierie</h2>
     <span class="fiche-resume">chargement…</span></summary><div class="vide-bloc">Chargement…</div></details>`}
   ${o.en_conception ? "" : `   <div class="chiffres">
     <div class="chiffre"><b>${o.equipements.length}</b><span>équipements</span></div>
     ${o.unites.length ? `<div class="chiffre"><b>${o.unites.length}</b><span>unités fonctionnelles</span></div>` : ""}
     ${o.sous_ensembles.length ? `<div class="chiffre"><b>${o.sous_ensembles.length}</b><span>sous-ensembles</span></div>` : ""}
     <div class="chiffre"><b style="color:${o.equipements.every(e => e.valide) && o.equipements.length ? "var(--ok)" : "var(--al)"}">${o.equipements.filter(e => e.valide).length} / ${o.equipements.length}</b><span>équipements validés${acoder ? ` · ${acoder} à coder` : ""}</span></div>
   </div>
   ${o.equipements.some(e => !e.valide) ? `<div class="bloc"><div class="bloc-tete"><h2>Reste à faire sur les équipements</h2>
     <span class="aide">${["erreur", "incomplet", "configuré"].map(k => `${o.equipements.filter(e => e.etat_param === k).length} ${ETATS_EQ[k][1]}`).join(" · ")}</span></div>
     <table data-o-tableau><thead><tr><th>Repère</th><th>Libellé</th><th>État</th><th>Ce qui manque</th></tr></thead><tbody>
     ${o.equipements.filter(e => !e.valide).sort((x, y) => ["erreur", "incomplet", "configuré"].indexOf(x.etat_param) - ["erreur", "incomplet", "configuré"].indexOf(y.etat_param))
       .map(e => `<tr class="cliquable" data-eq="${e.ident}"><td class="mono">${esc(e.pcf)}</td><td>${esc(e.libelle || e.designation)}</td><td>${badgeEtat(e)}</td><td>${esc(e.detail_etat || "")}</td></tr>`).join("")}</tbody></table></div>` : ""}
   ${o.equipements.length ? `<details class="bloc repartition-domaines"><summary class="bloc-tete"><h2>Répartition par domaine</h2><span class="fiche-resume">${Object.keys(parDomaine).length} domaine(s) · détails</span></summary>` : `<div class="bloc"><div class="bloc-tete"><h2>Répartition par domaine</h2></div>`}
     ${o.equipements.length ? `<table data-o-tableau><thead><tr><th>Domaine</th><th>Équipements</th></tr></thead><tbody>${Object.entries(parDomaine).sort().map(([d, n]) => `<tr><td>${esc(d)}</td><td>${n}</td></tr>`).join("")}</tbody></table></details>`
       : `<div class="etat-vide"><h3>Aucun équipement pour l'instant</h3><p>Commencez l'inventaire : ajoutez le premier équipement, ou importez la liste de l'ouvrage.</p>
          <div class="boutons-ligne"><button class="prim" type="button" id="vide-ajout-eq">+ Ajouter le premier équipement</button><button type="button" id="vide-structure">Structure / ajouter…</button></div></div></div>`}` }`;
  function recueillir() {
    const donnees = {};
    for (const nom of ["lieu", "libelle", "type_ouvrage", "numero_ouvrage", "automate", "localisation", "revision"]) {
      donnees[nom] = c.querySelector("#" + nom).value;
    }
    donnees.code_ouvrage = c.querySelector("#code_ouvrage").value;
    donnees.type_ouvrage = l.types_ouvrage.find(t => t.code === donnees.code_ouvrage)?.libelle || i.type_ouvrage || "";
    donnees.communication = c.querySelector("#communication-choix").dataset.valeur || "";
    donnees.segments = Object.fromEntries(segsCharte.map(sg => [sg.type, (c.querySelector(`#seg-${sg.type}`)?.value || "").trim().toUpperCase()]));
    return donnees;
  }
  function miseAJour() {
    E.ficheDraft = {...recueillir(), mode: o.identification.mode, statut: o.identification.statut};
    E.ficheDirty = ["lieu", "code_ouvrage", "numero_ouvrage", "libelle", "automate", "localisation", "communication", "revision"].some(
      cle => String(E.ficheDraft[cle] || "") !== String(o.identification[cle] || ""))
      || segsCharte.some(sg => (E.ficheDraft.segments[sg.type] || "") !== ((o.identification.segments || {})[sg.type] || ""));
    if (o.creation_en_attente) E.ficheDirty = true;
    c.querySelector("#fiche-etat").textContent = E.ficheDirty ? "Modifications non enregistrées" : (o.en_conception ? "Brouillon enregistré" : "Fiche enregistrée");
    const avertissement = c.querySelector("#fiche-identification-avert");
    if (avertissement) avertissement.style.display = lieuAccepte(cc.motifs, E.ficheDraft.lieu) && selonMotif(cc.motifs.code_ouvrage.motif, E.ficheDraft.code_ouvrage) ? "none" : "";
    const bouton = c.querySelector("#fiche-modifier"); if (bouton) { bouton.disabled = !E.ficheDirty; bouton.classList.toggle("prim", !!E.ficheDirty); }   // lot O11 : plein seulement s'il y a à enregistrer
    const code = E.ficheDraft.code_ouvrage || "??", lieu = E.ficheDraft.lieu || (lieuRequis(cc.motifs) ? "????" : ""), numero = E.ficheDraft.numero_ouvrage || "--";
    const numValide = selonMotif(cc.motifs.numero_ouvrage.motif, numero);
    const segsOk = segsCharte.every(sg => selonMotif(sg.motif, E.ficheDraft.segments[sg.type]));
    const complet = lieuAccepte(cc.motifs, lieu) && selonMotif(cc.motifs.code_ouvrage.motif, code) && numValide && segsOk;
    const codeAffiche = c.querySelector("#code-ouvrage-affiche");
    codeAffiche.textContent = complet ? (cc.charte ? repereSelon(cc.charte, lieu, code, numero, false, E.ficheDraft.segments) : lieu + code + numero)
      : segsCharte.length ? `Choisissez ${[lieuRequis(cc.motifs) ? "le lieu, le type et le numéro" : "le type et le numéro", ...segsCharte.map(sg => sg.libelle.toLowerCase())].join(", ")}` : "Choisissez le lieu, le type et le numéro";
    codeAffiche.classList.toggle("en-attente", !complet);
    const apercuRepere = c.querySelector(".repere-live"); if (apercuRepere) apercuRepere.innerHTML = texteRepere(lieu, code, numero, true, true);
  }
  c.querySelectorAll("[data-champ], [data-choix]").forEach(inp => {
    inp.oninput = miseAJour; inp.onchange = miseAJour;
  });
  async function suggererNumero(force = false) {
    const lieu = c.querySelector("#lieu").value;
    const type = c.querySelector("#code_ouvrage").value;
    const inp = c.querySelector("#numero_ouvrage");
    if (!lieuAccepte(cc.motifs, lieu) || !selonMotif(cc.motifs.code_ouvrage.motif, type) || (!force && inp.value)) return;
    const attendu = lieu + type;
    // Lot O4 : numéro proposé selon la clé d'unicité complète (segments élargis de la charte compris).
    const segs = segsCharte.map(sg => `&seg_${encodeURIComponent(sg.type)}=${encodeURIComponent((c.querySelector(`#seg-${sg.type}`)?.value || "").trim().toUpperCase())}`).join("");
    try {
      const r = await api("/api/numero-ouvrage?lieu=" + encodeURIComponent(lieu) + "&type=" + encodeURIComponent(type) + segs
        + (o.en_conception && E.standardCreation ? "&standard=" + encodeURIComponent(E.standardCreation) : ""));
      if (c.querySelector("#lieu").value + c.querySelector("#code_ouvrage").value !== attendu) return;
      if (r.numero && (force || !inp.value)) { inp.value = r.numero; miseAJour(); }
      else if (!r.disponible) toast(cc.charte ? (lieuRequis(cc.motifs) ? "Plus aucun numéro libre pour ce lieu et ce type." : "Plus aucun numéro libre pour ce type et ces segments.") : "Tous les numéros de 01 à 99 sont déjà attribués pour ce lieu et ce type.", true);
    } catch(e) { toast(e.message, true); }
  }
  c.querySelector("#proposer-numero").onclick = () => suggererNumero(true);
  c.querySelector("#lieu").addEventListener("change", () => {
    if (o.en_conception) { c.querySelector("#numero_ouvrage").value = ""; suggererNumero(); }
  });
  c.querySelector("#type_ouvrage").onchange = ev => {
    c.querySelector("#code_ouvrage").value = ev.target.value;
    if (o.en_conception) { c.querySelector("#numero_ouvrage").value = ""; suggererNumero(); }
    miseAJour();
  };
  if (o.en_conception && !actuelNumero && !E.ficheDraft?.numero_ouvrage) suggererNumero();
  miseAJour();
  c.querySelector("#gerer-listes").onclick = ev => { ev.preventDefault(); E.ficheDraft = recueillir(); modaleListes("lieux"); };
  if (!o.en_conception) { blocOutils(c); annoterSourcesAcquisition(c); }
  else choixStandard(c);
  brancherReferentielOuvrage(c);
  c.querySelector("#fiche-ouvrage")?.addEventListener("toggle", ev => { E.ficheOuverte = ev.target.open; });
  c.querySelector("#communication-choix").onchange = miseAJour;
  c.querySelector("#communication-choix").onclick = ev => deroulantCommunications(ev.currentTarget, () => { E.ficheDraft = recueillir(); });
  c.querySelector("#fiche-annuler").onclick = async () => {
    if (E.ficheDirty && !window.confirm("Abandonner les modifications non enregistrées ?")) return;
    E.ficheDirty = false; E.ficheDraft = null;
    if (o.en_conception) {
      await api("/api/fermer", {}); E.ouvrage = null;
      allerAccueil();
    } else await recharger();
  };
  async function enregistrerFiche(action) {
    const donnees = recueillir();
    const changeRepere = donnees.lieu !== o.identification.lieu || donnees.code_ouvrage !== o.identification.code_ouvrage || donnees.numero_ouvrage !== o.identification.numero_ouvrage
      || segsCharte.some(sg => (donnees.segments[sg.type] || "") !== ((o.identification.segments || {})[sg.type] || ""));
    let confirmer_changement = false;
    if (changeRepere && o.equipements.length) {
      if (!window.confirm("Ce changement modifiera les repères de tous les équipements. Confirmer ?")) return;
      confirmer_changement = true;
    }
    const boutons = [...c.querySelectorAll(".fiche-actions button")];
    boutons.forEach(b => b.disabled = true);
    try {
      await api("/api/fiche-ouvrage", {action, identification: donnees, confirmer_changement, standard: c.querySelector("#standard-choix")?.value || ""});
      E.ficheDraft = null; E.ficheDirty = false;
      E.sel = {nature: "ouvrage", valeur: ""};
      await recharger();
      toast(action === "creer" ? "Ouvrage créé. Vous pouvez construire les UF et les équipements."
        : action === "brouillon" ? "Brouillon enregistré." : "Modifications de la fiche enregistrées.");
    } catch (e) {
      const zone = c.querySelector("#fiche-erreur");
      zone.textContent = e.message;
      // Un code ouvrage déjà attribué n'est pas une panne : aider à retrouver
      // l'ouvrage concerné, sans créer de doublon ni perdre le brouillon sans accord.
      if (action === "creer" && e.message.includes("utilise déjà le code")) {
        try {
          const accueil = await api("/api/accueil");
          const ccr = charteCourante();
          const repere = ccr.charte ? repereSelon(ccr.charte, donnees.lieu, donnees.code_ouvrage, donnees.numero_ouvrage, false, donnees.segments) : donnees.lieu + donnees.code_ouvrage + donnees.numero_ouvrage;
          const existant = (accueil.ouvrages || []).find(x => x.repere === repere &&
            x.statut !== "Brouillon" && !x.erreur);
          if (existant) {
            zone.appendChild(document.createTextNode(" Ouvrage existant : « " + existant.libelle + " ». "));
            const ouvrir = document.createElement("button");
            ouvrir.type = "button";
            ouvrir.className = "ouvrir-doublon";
            ouvrir.textContent = "Ouvrir cet ouvrage";
            ouvrir.onclick = async () => {
              if (!window.confirm("Abandonner la fiche non enregistrée et ouvrir l’ouvrage existant ?")) return;
              try {
                await apiOuvrir(existant.chemin);
                E.ficheDraft = null; E.ficheDirty = false;
                E.sel = {nature: "ouvrage", valeur: ""};
                await recharger();
              } catch (erreur) { toast(erreur.message, true); }
            };
            zone.appendChild(ouvrir);
          }
        } catch (_) { /* Message métier conservé même si le registre est inaccessible. */ }
      }
      boutons.forEach(b => b.disabled = false);
      toast(e.message, true);
    }
  }
  c.querySelectorAll("tr[data-eq]").forEach(tr => tr.onclick = () => { E.sel = {nature: "eq", valeur: tr.dataset.eq}; arbre(); contenu(); });
  if (c.querySelector("#ref-adopter")) c.querySelector("#ref-adopter").onclick = () => adoptionControlee(o.referentiel);
  if (c.querySelector("#ref-annuler-adoption")) c.querySelector("#ref-annuler-adoption").onclick = () => confirmer(
    "Annuler l'adoption du référentiel ?",
    "Le projet reviendra à son état avant la dernière adoption, y compris les modifications effectuées ensuite. L'état courant sera sauvegardé séparément. Disponible dans cette session seulement.",
    "Annuler l'adoption", async () => {
      await agir(api("/api/referentiel/annuler-adoption", {}), "Adoption annulée : le fichier d'origine est restauré.");
      await recharger();
    });
  if (c.querySelector("#fiche-brouillon")) c.querySelector("#fiche-brouillon").onclick = () => enregistrerFiche("brouillon");
  if (c.querySelector("#fiche-creer")) c.querySelector("#fiche-creer").onclick = () => enregistrerFiche("creer");
  if (c.querySelector("#fiche-modifier")) c.querySelector("#fiche-modifier").onclick = () => enregistrerFiche("modifier");
}

// État de paramétrage d'un équipement (calculé par le serveur) : un seul vocabulaire partout.
const ETATS_EQ = {"validé": ["b-ok", "validé"], "configuré": ["b-n", "prêt à valider"],
                  "incomplet": ["b-al", "incomplet"], "erreur": ["b-err", "en erreur"]};
function badgeEtat(e) {
  const [cl, txt] = ETATS_EQ[e.etat_param] || (e.valide ? ETATS_EQ["validé"] : ["b-al", "à valider"]);
  return `<span class="badge ${cl}" title="${esc(e.detail_etat || "")}">${txt}</span>`;
}
function pointEtat(e) {
  const k = e.etat_param || (e.valide ? "validé" : "incomplet");
  return `<span class="pt-etat pt-${k === "validé" ? "ok" : k === "erreur" ? "err" : k === "incomplet" ? "al" : "n"}" title="${esc((ETATS_EQ[k] || [, k])[1] + (e.detail_etat ? " — " + e.detail_etat : ""))}"></span>`;
}
function tableEquipements(eqs) {
  if (!eqs.length) return `<div class="vide-bloc">Aucun équipement dans ce groupe.</div>`;
  return `<table><thead><tr><th>Repère</th><th>Type</th><th>Libellé</th><th>Modèle</th><th>E/S</th><th>À décider</th><th>État</th></tr></thead><tbody>
    ${eqs.map(e => `<tr class="cliquable" data-eq="${e.ident}"><td class="mono">${esc(e.pcf)}</td><td><span class="tag">${esc(e.type.replace(/--$/, ""))}</span> ${esc(e.designation)}</td>
      <td>${esc(e.libelle)}</td><td>${esc(e.modele) || '<span class="vide">aucun</span>'}</td><td>${e.nb_es}</td>
      <td>${e.a_decider ? `<span class="badge b-al">${e.a_decider}</span>` : '<span class="vide">—</span>'}</td><td>${badgeEtat(e)}</td></tr>`).join("")}</tbody></table>`;
}
function detailGroupe() {
  const o = E.ouvrage, s = E.sel, c = $("#contenu");
  const u = o.unites.find(x => x.code === s.valeur), codes = new Set(o.unites.map(x => x.code));
  const eqs = s.nature === "uf" ? o.equipements.filter(e => e.uf === s.valeur) : o.equipements.filter(e => !codes.has(e.uf));
  c.innerHTML = `<div class="fil">${esc(o.prefixe)} › ${s.nature === "uf" ? esc(s.valeur) : "équipements hors UF"}</div>
    <div class="bloc"><div class="titre"><div><h1>${s.nature === "uf" ? esc(u.code + " — " + (u.libelle || "sans libellé")) : esc(o.libelle_communs)}</h1>
      <div class="sous">${s.nature === "uf" ? `Unité fonctionnelle · sous-ensemble proposé aux nouveaux équipements : <b>${esc(u.se || "aucun")}</b>` : "Équipements rattachés à aucune UF (armoire, automate…)"}</div></div>
      <div class="actions">${s.nature === "uf" ? `<button id="g-mod">Modifier l'UF…</button><button class="danger" id="g-sup">Supprimer l'UF</button>` : `<button id="g-ren">Renommer…</button>`}
      ${eqs.some(e => !e.valide) ? `<button id="g-val">Valider les ${eqs.filter(e => !e.valide).length} équipement(s)</button>` : ""}
      <button class="prim" id="g-eq">+ Équipement</button></div></div></div>
    <div class="bloc"><div class="bloc-tete"><h2>Équipements</h2><span class="aide">${eqs.length}</span></div>${tableEquipements(eqs)}</div>`;
  c.querySelectorAll("tr[data-eq]").forEach(tr => tr.onclick = () => { E.sel = {nature: "eq", valeur: tr.dataset.eq}; arbre(); contenu(); });
  $("#g-eq").onclick = () => modaleEquipement(null, s.nature === "uf" ? s.valeur : "");
  if ($("#g-val")) $("#g-val").onclick = () => { const ids = eqs.filter(e => !e.valide).map(e => e.ident);
    confirmer(`Valider ${ids.length} équipement(s) ?`, "Vous attestez qu'ils existent sur le terrain et que leurs lignes sont justes.", "Valider",
      async () => { await agir(api("/api/equipement/valider", {idents: ids, valide: true}), `${ids.length} équipement(s) validé(s).`); recharger(); }); };
  if (s.nature === "uf") {
    $("#g-mod").onclick = () => modaleUF(u);
    $("#g-sup").onclick = () => confirmer(`Supprimer l'UF ${u.code} ?`, `Ses ${eqs.length} équipement(s) sont conservés, hors UF.`, "Supprimer",
      async () => { await agir(api("/api/uf", {action: "supprimer", code: u.code}), "UF supprimée."); E.sel = {nature: "ouvrage", valeur: ""}; recharger(); });
  } else {
    $("#g-ren").onclick = () => modaleSaisie("Renommer le groupe", "Nom du groupe des équipements hors UF", o.libelle_communs,
      async v => { await agir(api("/api/uf", {action: "renommer_communs", libelle: v})); recharger(); });
  }
}
/* Attributs de l'atelier sur la fiche d'un équipement (lot 4, 19/11) : saisie contrôlée, enregistrée à chaque
   changement ; la valeur par défaut est proposée en exemple, jamais écrite d'office. */
function blocAttributsEquipement(e) {
  const liste = e.attributs || [];
  if (!liste.length) return "";
  const champ = a => {
    const id = `attr-${a.code}`, v = a.valeur || "";
    if (a.archive) return `<span class="mono">${esc(v)}</span> <span class="aide">attribut archivé</span>`;
    if (a.type === "liste" || a.type === "oui_non") {
      const valeurs = a.type === "oui_non" ? ["Oui", "Non"] : a.valeurs;
      const hors = v && !valeurs.includes(v);
      return `<select id="${id}" data-attribut="${esc(a.code)}" aria-label="${esc(a.nom)}"><option value="">—</option>${valeurs.map(x => `<option ${x === v ? "selected" : ""}>${esc(x)}</option>`).join("")}${hors ? `<option selected>${esc(v)}</option>` : ""}</select>${hors ? ' <span class="badge b-al">hors liste</span>' : ""}`;
    }
    return `<input id="${id}" data-attribut="${esc(a.code)}" value="${esc(v)}" ${a.type === "nombre" ? 'inputmode="decimal"' : ""} placeholder="${esc(a.defaut ? "ex. " + a.defaut : "")}" aria-label="${esc(a.nom)}">${a.unite ? ` <span class="aide">${esc(a.unite)}</span>` : ""}`;
  };
  return `<div class="bloc attributs-eq" id="attributs-eq"><div class="bloc-tete"><h2>Attributs</h2><span class="aide">champs déclarés par l'atelier pour ce type · variables <span class="mono">&lt;#ATTR_…#&gt;</span> des modèles de livrables</span></div>
    <div class="attributs-grille">${liste.map(a => `<div class="attribut"><label for="attr-${esc(a.code)}">${esc(a.nom)}${a.obligatoire ? ' <span class="oblig" title="Obligatoire">*</span>' : ""}</label>
      <span class="attribut-champ">${champ(a)}</span>${a.description ? `<small>${esc(a.description)}</small>` : ""}</div>`).join("")}</div></div>`;
}
function brancherAttributsEquipement(e) {
  document.querySelectorAll("#attributs-eq [data-attribut]").forEach(ch => ch.onchange = async () => {
    try { const r = await api("/api/equipement/attribut", {ident_eq: e.ident, code: ch.dataset.attribut, valeur: ch.value});
      ch.value = r.valeur; toast("Attribut enregistré."); }
    catch (err) { toast(err.message, true); ch.value = (e.attributs.find(x => x.code === ch.dataset.attribut) || {}).valeur || ""; }
  });
}
function detailEquipement(e) {
  COMMANDES_SELECTION.forEach(x => document.querySelector(`#o-ruban #${x}`)?.remove());   // lot 5a, voir contenu()
  const c = $("#contenu"), o = E.ouvrage;
  const roles = {}; e.informations.forEach(i => roles[i.role] = (roles[i.role] || 0) + 1);
  const liste = Object.keys(roles).sort((a, b) => ((ROLES_ORDRE.indexOf(a) + 99) % 99) - ((ROLES_ORDRE.indexOf(b) + 99) % 99));
  const vis = e.informations.filter(i => E.filtreRole === "Toutes" || i.role === E.filtreRole);
  const uf = o.unites.find(u => u.code === e.uf);
  const se = o.sous_ensembles.find(x => x.code === e.se) || {};
  const badgeOrigine = x => x === "ajoutée" ? '<span class="badge b-ok">ajoutée</span>' : x === "modifiée" ? '<span class="badge b-al">modifiée</span>' : '<span class="badge b-n">modèle</span>';
  c.innerHTML = `<div class="fil">${esc(o.prefixe)} › ${esc(uf ? uf.code : (o.unites.length ? "hors UF" : "équipements"))} › ${esc(e.pcf)}</div>
   <div class="bloc entete-eq"><div class="titre"><div class="entete-eq-texte"><h1 class="mono">${esc(e.pcf)} ${badgeEtat(e)}</h1>
       <div class="sous">${esc(e.libelle || "libellé à renseigner")} · ${esc(e.designation)} · modèle ${esc(e.modele) || "aucun"} · SE ${esc(e.se)}${se.libelle ? " " + esc(se.libelle) : ""} · ${esc(e.domaine || "non classé")} · ${e.nb_es} E/S
       ${e.alerte_modele ? ` · <button class="lien alerte-modele" data-nav="#/referentiel" title="${esc(e.alerte_modele)}">Référentiel à contrôler</button>` : ""}</div></div>
     <details class="menu-eq"><summary title="Autres commandes de l'équipement" aria-label="Autres commandes de l'équipement">⋯</summary><div class="menu-eq-liste" role="menu">
       <button id="e-mod" role="menuitem">Modifier type, modèle, numéro…</button><button id="e-dup" role="menuitem" title="Même paramétrage, numéro libre suivant ; aucune adresse ni voie n'est reprise">Dupliquer l'équipement</button><button id="e-ordre" role="menuitem" title="Ordre des variables de l'équipement dans les exports ; les adresses ne changent pas">Ordre d'export des variables…</button><button id="e-dep" role="menuitem">Ranger dans une UF…</button>
       ${e.valide ? '<button id="e-val" data-v="0" role="menuitem">Repasser à contrôler</button>' : '<button id="e-val" data-v="1" role="menuitem">Valider le paramétrage</button>'}
       <button class="danger" id="e-sup" role="menuitem">Supprimer l'équipement</button></div></details></div></div>
   ${!e.modele_a_jour ? `<div class="avert">Le modèle « ${esc(e.modele)} » a changé dans le référentiel depuis l'ajout de cet équipement. <button class="lien" id="e-act">Reprendre la nouvelle version</button></div>` : ""}
   ${(e.erreurs || []).length || (e.alertes || []).length ? `<details class="controles-eq" id="controles-eq" ${(e.erreurs || []).length ? "open" : ""}><summary>Contrôles de cet équipement :
     ${(e.erreurs || []).length ? `<span class="badge b-err">${(e.erreurs || []).length} erreur(s)</span>` : ""} ${(e.alertes || []).length ? `<span class="badge b-al">${(e.alertes || []).length} alerte(s)</span>` : ""}</summary>
     <ul class="liste-controles">${(e.erreurs || []).map(m => `<li class="c-err">${esc(m)}</li>`).join("")}${(e.alertes || []).map(m => `<li class="c-al">${esc(m)}</li>`).join("")}</ul></details>` : ""}
   ${blocAttributsEquipement(e)}`;
  brancherAttributsEquipement(e);
  const blocLignes = `   <div class="bloc" id="lignes-supervision"><div class="bloc-tete"><h2>Lignes du modèle de supervision</h2><span class="aide">libellés et mnémoniques du modèle choisi · ${e.informations.length} ligne(s)${e.adapte ? " · adaptées pour cet équipement" : ""}</span>
     <div class="droite">${e.adapte ? '<button id="l-ret">Revenir au modèle</button>' : ""}<button class="danger" id="l-sup" disabled>Supprimer la sélection</button><button class="prim" id="l-add">+ Ajouter une ligne</button></div></div>
   ${e.informations.length ? `<div class="compteurs"><span class="chip ${E.filtreRole === "Toutes" ? "on" : ""}" data-r="Toutes">Toutes<b>${e.informations.length}</b></span>
     ${liste.map(r => `<span class="chip ${E.filtreRole === r ? "on" : ""}" data-r="${r}">${r}<b>${roles[r]}</b></span>`).join("")}</div>
   <table><thead><tr><th style="width:28px"><input type="checkbox" id="l-tout" aria-label="Tout sélectionner"></th><th>Rôle</th><th>Libellé</th><th>Mnémonique</th><th>Format</th><th>Unité</th><th>Origine</th><th style="width:90px"></th></tr></thead><tbody>
   ${vis.map(i => `<tr><td><input type="checkbox" class="l-coche" value="${i.id}" aria-label="Sélectionner ${esc(i.libelle || i.mnemonique || i.role)}"></td><td><span class="role ${classeRole(i.role)}">${esc(i.role)}</span></td>
     <td>${esc(i.libelle)}</td><td class="mono">${esc(i.mnemonique)}</td><td>${esc(i.format)}</td><td>${esc(i.unite)}</td><td>${badgeOrigine(i.origine)}</td>
     <td style="text-align:right"><button class="lien" data-lmod="${i.id}">Modifier</button></td></tr>`).join("")}</tbody></table>`
   : `<div class="vide-bloc">${e.modele ? "Ce modèle n'a pas encore de ligne." : "Aucun modèle choisi pour cet équipement."}<br>
      Ajoutez les lignes ici (« + Ajouter une ligne ») ou choisissez un modèle (« Modifier… »). Les modèles se créent dans « Référentiel ».</div>`}</div>`;
  // Configuration des E/S physiques : partie intégrante de la fiche du modèle d'équipement.
  const choixES = e.signaux_es || [], extrasES = e.es_personnalisees || [], optionsES = e.options_es || [], portees = e.es_portees || [];
  const unitesM = e.unites_mesures || [];        // unités au choix (décision du 06/12/2026)
  const pointsAnal = choixES.filter(x => x.retenu && ['EA','SA'].includes(x.point))
    .concat(extrasES.filter(x => ['EA','SA'].includes(x.point))).concat(portees.filter(x => ['EA','SA'].includes(x.point)));
  c.insertAdjacentHTML('beforeend', `<div class="bloc" id="configuration-es">
    <div class="bloc-tete"><h2>Paramétrage des entrées / sorties de l'équipement</h2>
      <div class="droite"><button id="e-add-es">+ E/S personnalisée</button></div></div>
    <details class="aide-pliable"><summary>Comment paramétrer les E/S ?</summary><p>Le modèle propose les E/S physiques possibles. Les contacts de défaut, de sens et les impulsions ne sont retenus que si le débitmètre ou l'équipement les possède réellement.
      Choisissez les options, puis renseignez les échelles analogiques. La validation confirme ce paramétrage, pas les adresses physiques (elles se placent à l'étape « Matériel »).</p></details>
    ${optionsES.length ? `<div class="options-eq"><span class="options-titre">Options présentes sur cet équipement</span><div class="options-liste" role="group" aria-label="Options de l'équipement">${optionsES.map(o => `<label class="option-eq ${o.active ? 'on' : ''}"><input type="checkbox" class="e-option" data-option="${esc(o.nom)}" ${o.active ? 'checked' : ''}> ${esc(o.nom)}</label>`).join('')}</div></div>` : ''}
    ${choixES.length || portees.length ? `<table><thead><tr><th>Retenue</th><th>Point</th><th>Information physique proposée</th><th>Présence</th><th>Configuration</th></tr></thead><tbody>
     ${choixES.map(x => `<tr><td><input type="checkbox" class="e-es-choix" data-cle="${esc(x.cle)}" aria-label="Retenir : ${esc(x.information)} (${esc(x.point)})" ${x.retenu ? 'checked' : ''} ${x.presence === 'Obligatoire' || !x.disponible ? 'disabled' : ''}></td>
     <td><span class="tag">${esc(x.point)}</span></td><td>${esc(x.information)}</td><td>${esc(x.presence === 'Option' ? x.option : x.presence)}</td>
     <td>${['EA','SA'].includes(x.point) && x.retenu ? `<button class="lien e-analogique" data-cle="${esc(x.cle)}">${x.analogique ? 'Modifier l’échelle' : 'Définir l’échelle 4–20 mA'}</button>` : (x.retenu && x.cle === 'ES_IMP' ? `<button class="lien e-impulsion" data-cle="${esc(x.cle)}">${x.impulsion ? 'Modifier les impulsions' : 'Paramétrer les impulsions'}</button>` : (x.retenu ? '<span class="aide">Signal retenu</span>' : '—'))}</td></tr>`).join('')}
     ${portees.map(x => `<tr><td><input type="checkbox" checked disabled aria-label="Contact câblé porté par l'information ${esc(x.cle)} (${esc(x.point)})" title="Contact câblé porté par l'information ${esc(x.cle)}"></td><td><span class="tag">${esc(x.point)}</span></td>
       <td>${esc(x.information)} <span class="aide">· câblée, portée par <span class="mono">${esc(x.cle)}</span></span></td><td>Modèle</td>
       <td>${['EA','SA'].includes(x.point) ? `<button class="lien e-analogique" data-cle="${esc(x.cle)}">${x.analogique ? 'Modifier l’échelle' : 'Définir l’échelle 4–20 mA'}</button>` : '<span class="aide">Signal retenu</span>'}</td></tr>`).join('')}</tbody></table>`
      : '<div class="avert">Aucune E/S prédéfinie pour ce type dans le catalogue : créez une E/S personnalisée si nécessaire.</div>'}
    ${extrasES.length ? `<div style="padding:12px 14px"><b>E/S personnalisées</b><table><tbody>${extrasES.map(x => `<tr><td><span class="tag">${esc(x.point)}</span></td><td>${esc(x.nom)}</td><td>${['EA','SA'].includes(x.point) ? `<button class="lien e-analogique" data-cle="${esc(x.cle)}">${x.analogique ? 'Modifier l’échelle' : 'Définir l’échelle'}</button>` : ''}</td><td><button class="lien e-sup-es" data-cle="${esc(x.cle)}">Retirer</button></td></tr>`).join('')}</tbody></table></div>` : ''}
    ${unitesM.length ? `<div class="unites-mesures" id="unites-mesures" style="padding:12px 14px"><b>Unité des mesures</b>
      <span class="aide">liste proposée par le référentiel ou saisie libre ; aucune valeur n'est convertie</span>
      <table><tbody>${unitesM.map(u => `<tr><td class="mono">${esc(u.cle)}</td><td>${esc(u.information)}</td>
        <td><input class="e-unite" data-cle="${esc(u.cle)}" list="dl-unite-${esc(u.cle)}" value="${esc(u.unite)}" placeholder="à choisir" maxlength="24" aria-label="Unité : ${esc(u.information)}">
        <datalist id="dl-unite-${esc(u.cle)}">${u.possibles.map(x => `<option value="${esc(x)}"></option>`).join('')}</datalist></td>
        <td>${u.unite ? (u.choisie ? '<span class="aide">choisie</span>' : '<span class="aide">par défaut</span>') : '<span class="badge b-al">à choisir</span>'}</td></tr>`).join('')}</tbody></table></div>` : ''}
    ${pointsAnal.length ? `<div class="avert">${pointsAnal.filter(x => !x.analogique).length} échelle(s) analogique(s) restent à configurer avant de valider cet équipement.</div>` : ''}
    <div class="bloc-tete"><span class="aide">E/S physiques sélectionnées : ${choixES.filter(x => x.retenu).length + extrasES.length + portees.length}. Les TS, TM, TC et CP du modèle restent des informations fonctionnelles distinctes ; aucune ST pour initialiser le compteur d’un débitmètre.</span>
      <div class="droite"><button class="prim" id="e-fin-config" ${e.valide ? 'disabled' : ''}>${e.valide ? 'Paramétrage validé' : 'Valider le paramétrage'}</button></div></div>
  </div>`);
  c.insertAdjacentHTML('beforeend', blocFonctionnelles(e) + blocLignes);
  parcoursEquipement(e, c, {
    retenues: choixES.filter(x => x.retenu).length + extrasES.length + portees.length,
    echelles: pointsAnal.filter(x => !x.analogique).length, options: optionsES.length});
  brancherFonctionnelles(e, c);
  c.querySelectorAll('.e-option').forEach(x => x.onchange = async () => {
    try { await api('/api/equipement/configurer', {action:'option',ident_eq:e.ident,option:x.dataset.option,active:x.checked}); await recharger(); }
    catch(err){toast(err.message,true); x.checked=!x.checked;}
  });
  c.querySelectorAll('.e-es-choix').forEach(x => x.onchange = async () => {
    try { await api('/api/equipement/configurer', {action:'selection_es',ident_eq:e.ident,cle:x.dataset.cle,retenu:x.checked}); await recharger(); }
    catch(err){toast(err.message,true); x.checked=!x.checked;}
  });
  c.querySelectorAll('.e-unite').forEach(x => x.onchange = async () => {
    try { const r = await api('/api/equipement/configurer', {action:'unite',ident_eq:e.ident,cle:x.dataset.cle,unite:x.value});
      toast(r.unite ? `${x.dataset.cle} : unité ${r.unite}${r.hors_liste ? ' (hors liste proposée)' : ''}.` : `${x.dataset.cle} : unité à choisir.`); await recharger(); }
    catch(err){toast(err.message,true);}
  });
  c.querySelectorAll('.e-analogique').forEach(x => x.onclick = () => {
    const pt = [...choixES, ...extrasES, ...portees].find(z => z.cle === x.dataset.cle);
    modaleEchelleAnalogique(e, pt);
  });
  c.querySelectorAll('.e-impulsion').forEach(x => x.onclick = () => {
    const pt = choixES.find(z => z.cle === x.dataset.cle);
    modaleComptageImpulsions(e, pt);
  });
  c.querySelectorAll('.e-sup-es').forEach(x => x.onclick = () => confirmer('Retirer cette E/S personnalisée ?', 'Ses paramètres et son adressage seront supprimés.', 'Retirer', async () => {
    await agir(api('/api/equipement/configurer',{action:'retirer_es',ident_eq:e.ident,cle:x.dataset.cle}), 'E/S retirée.'); recharger();
  }));
  c.querySelector('#e-add-es').onclick = () => modaleESPersonnalisee(e);
  c.querySelector('#e-fin-config').onclick = async () => {
    try { await api('/api/equipement/valider',{idents:[e.ident],valide:true});
      toast('Paramétrage de l’équipement validé. Il restera à adresser et valider les voies physiques.'); await recharger(); }
    catch(err){toast(err.message,true);}
  };
  c.querySelectorAll(".chip").forEach(ch => ch.onclick = () => { E.filtreRole = ch.dataset.r; detailEquipement(e); });
  const recharge = async () => { await recharger(); };
  const menu = c.querySelector(".menu-eq");
  if (menu) { menu.querySelectorAll("button").forEach(b => b.addEventListener("click", () => menu.open = false));
  }
  if (!E.menuEqEcoute) { E.menuEqEcoute = true;          // un seul écouteur : ferme le menu « ⋯ » au clic ailleurs
    document.addEventListener("click", ev => document.querySelectorAll(".menu-eq[open]").forEach(x => { if (!x.contains(ev.target)) x.open = false; }), {capture: true}); }
  $("#e-val").onclick = async () => { const v = $("#e-val").dataset.v === "1";
    await agir(api("/api/equipement/valider", {idents: [e.ident], valide: v}), v ? "Équipement validé." : "Équipement repassé à valider."); recharge(); };
  $("#e-mod").onclick = () => modaleEquipement(eqParIdent(e.ident));
  $("#e-ordre").onclick = () => modaleOrdreExport(e.ident);
  $("#e-dup").onclick = async () => {        // V1-5-01 : même paramétrage, numéro libre, aucune adresse reprise
    try { const r = await api("/api/equipement/dupliquer", {ident: e.ident});
      toast(`${r.repere} créé à partir de ${e.pcf} : sans adresse ni voie, à valider.`); E.sel = {nature: "eq", valeur: r.ident}; await recharger(); }
    catch (err) { toast(err.message, true); }
  };
  $("#e-sup").onclick = () => confirmer(`Supprimer ${e.pcf} ?`, "L'équipement est retiré de l'ouvrage avec ses lignes.", "Supprimer",
    async () => { await agir(api("/api/equipement/supprimer", {idents: [e.ident]}), "Équipement supprimé."); E.sel = {nature: "ouvrage", valeur: ""}; recharger(); });
  $("#e-dep").onclick = () => modaleChoix("Ranger dans une UF", `UF de ${e.pcf}`,
    [["", "— aucune (hors UF) —"]].concat(o.unites.map(u => [u.code, u.code + " — " + u.libelle])), e.uf,
    async v => { await agir(api("/api/equipement/deplacer", {idents: [e.ident], uf: v})); recharger(); });
  const coches = () => [...c.querySelectorAll(".l-coche:checked")].map(x => x.value);
  const majSup = () => { const n = coches().length; $("#l-sup").disabled = !n; $("#l-sup").textContent = n ? `Supprimer la sélection (${n})` : "Supprimer la sélection"; };
  c.querySelectorAll(".l-coche").forEach(x => x.onchange = majSup);
  if ($("#l-tout")) $("#l-tout").onchange = ev => { c.querySelectorAll(".l-coche").forEach(x => x.checked = ev.target.checked); majSup(); };
  $("#l-sup").onclick = () => { const ids = coches(); confirmer(`Supprimer ${ids.length} ligne(s) ?`, "Seul cet équipement est concerné : le modèle du référentiel n'est pas modifié.", "Supprimer",
    async () => { await agir(api("/api/equipement/ligne", {action: "supprimer", ident_eq: e.ident, ids}), "Ligne(s) supprimée(s)."); recharge(); }); };
  $("#l-add").onclick = () => modaleLigne(e.roles, e.formats, null, o.prefixe ? e.pcf.slice(4) : "", async champs => {
    await api("/api/equipement/ligne", {action: "ajouter", ident_eq: e.ident, champs}); toast("Ligne ajoutée."); recharge(); });
  c.querySelectorAll("[data-lmod]").forEach(b => b.onclick = () => {
    const l = e.informations.find(x => x.id === b.dataset.lmod);
    modaleLigne(e.roles, e.formats, l, e.pcf.slice(4), async champs => {
      await api("/api/equipement/ligne", {action: "modifier", ident_eq: e.ident, id: l.id, champs}); toast("Ligne modifiée."); recharge(); });
  });
  if ($("#l-ret")) $("#l-ret").onclick = () => confirmer("Revenir au modèle ?", "Les lignes ajoutées, modifiées ou supprimées pour cet équipement sont annulées.", "Revenir au modèle",
    async () => { await agir(api("/api/equipement/ligne", {action: "retablir", ident_eq: e.ident}), "Lignes du modèle rétablies."); recharge(); });
  if ($("#e-act")) $("#e-act").onclick = () => confirmer("Actualiser le modèle dans cet ouvrage ?",
    "Tous les équipements qui partagent ce modèle dans cet ouvrage seront remis à valider. Les repères et adresses restent conservés ; aucune migration automatique des anciens projets.",
    "Actualiser", async () => { await agir(api("/api/equipement/ligne", {action: "actualiser", ident_eq: e.ident}), "Modèle actualisé : équipements à revalider."); recharge(); });
  if (document.getElementById("b-eq")) rubanEquipements();
}
/* Retour du 16/11 (11 h 03) : la fiche d'un équipement était une longue page sans fil conducteur. Elle
   devient un parcours en trois onglets (E/S physiques → informations fonctionnelles → lignes de
   supervision), chacun avec son état, et une ligne « prochaine action » unique. Rien n'est retiré : les
   trois blocs restent dans la page (attribut hidden), avec leurs identifiants et leurs commandes. */
function parcoursEquipement(e, c, n) {
  const f = e.fonctionnelles || [], aDecider = f.filter(x => x.etat === "proposée").length;
  const retenuesF = f.filter(x => x.etat === "retenue").length, nbErr = (e.erreurs || []).length;
  const onglets = [
    {id: "es", bloc: "#configuration-es", titre: "E/S physiques", etat: n.echelles ? `${n.echelles} échelle(s) à définir` : `${n.retenues} E/S retenue(s)`, al: n.echelles > 0},
    {id: "fonc", bloc: "#infos-fonctionnelles", titre: "Informations fonctionnelles", etat: aDecider ? `${aDecider} à décider` : `${retenuesF} retenue(s)`, al: aDecider > 0},
    {id: "lignes", bloc: "#lignes-supervision", titre: "Lignes de supervision", etat: `${e.informations.length} ligne(s)`, al: false},
    // Lot 5a : vue d'ensemble en lecture seule, une ligne par information avec toute sa chaîne
    {id: "fil", bloc: "#fil-informations", titre: "Fil des informations", etat: "vue d'ensemble", al: false, symbole: "fil"}];
  if (!c.querySelector("#fil-informations")) c.insertAdjacentHTML("beforeend", `<div class="bloc" id="fil-informations" hidden data-ident="${esc(e.ident)}">
     <div class="bloc-tete"><h2>Fil des informations</h2><span class="aide">chaque information de l'équipement, de son E/S physique à sa supervision · lecture seule</span></div>
     <p class="aide fi-chargement">Chargement…</p></div>`);
  // Prochaine action : une seule, dans l'ordre du travail
  let action;
  if (e.valide) action = {cls: "ok", texte: "Paramétrage validé. Les voies physiques se placent à l'étape « Matériel ».", bouton: ["Liste des E/S →", () => location.hash = "#/es"]};
  else if (n.echelles) action = {cls: "al", texte: `Définissez ${n.echelles} échelle(s) analogique(s) 4–20 mA dans l'onglet « E/S physiques ».`, onglet: "es"};
  else if (aDecider) action = {cls: "al", texte: `Décidez ${aDecider} information(s) fonctionnelle(s) proposée(s) : retenir ou écarter avec un motif.`, onglet: "fonc"};
  else if (nbErr) action = {cls: "err", texte: `Corrigez ${nbErr} erreur(s) signalée(s) ci-dessus avant de valider.`};
  else if (e.etat_param === "incomplet" && e.detail_etat) action = {cls: "al", texte: e.detail_etat};
  else action = {cls: "info", texte: n.options ? "Cochez les options présentes sur l'équipement, vérifiez les E/S, puis validez." : "Vérifiez les E/S proposées, puis validez.",
                 bouton: ["Valider le paramétrage", () => $("#e-val")?.click()]};
  E.ongletEq ||= {};
  let actif = E.ongletEq[e.ident] || action.onglet || "es";
  if (!onglets.some(o => o.id === actif)) actif = "es";
  const barre = document.createElement("div");
  barre.className = "parcours-eq";
  barre.innerHTML = `<div class="prochaine-action bandeau-synthese pa-${action.cls}" role="status"><span class="pa-etiq">${e.valide ? "Terminé" : "Prochaine action"}</span><span class="pa-texte">${esc(action.texte)}</span>
      ${action.onglet ? `<button class="prim" data-pa-onglet="${action.onglet}">Ouvrir</button>` : action.bouton ? `<button class="${e.valide ? "" : "prim"}" id="pa-bouton">${esc(action.bouton[0])}</button>` : ""}</div>
    <div class="onglets-eq" role="tablist" aria-label="Paramétrage de l'équipement">${onglets.map((o, i) => `<button role="tab" id="onglet-eq-${o.id}" data-onglet-eq="${o.id}" aria-selected="${o.id === actif}" aria-controls="${o.bloc.slice(1)}" class="${o.id === actif ? "on" : ""}">
      <span class="oe-num ${o.symbole ? "oe-symbole" : ""}">${o.symbole ? Coque.symbole(o.symbole, 14) : i + 1}</span><span class="oe-titre" title="${esc(o.titre.replace(/<[^>]*>/g, ""))}">${o.titre}</span><span class="oe-etat ${o.al ? "al" : ""}">${esc(o.etat)}</span></button>`).join("")}</div>`;
  c.querySelector("#configuration-es").before(barre);
  const montrer = (id, choisi = true) => { if (choisi) E.ongletEq[e.ident] = id;
    onglets.forEach(o => { const b = c.querySelector(o.bloc), t = barre.querySelector(`[data-onglet-eq="${o.id}"]`);
      if (b) { b.hidden = o.id !== id; b.setAttribute("role", "tabpanel"); b.setAttribute("aria-labelledby", "onglet-eq-" + o.id); }
      t.classList.toggle("on", o.id === id); t.setAttribute("aria-selected", String(o.id === id)); });
    if (id === "fil") filInformations(c.querySelector("#fil-informations"), e); };
  barre.querySelectorAll("[data-onglet-eq]").forEach(t => t.onclick = () => montrer(t.dataset.ongletEq));
  barre.querySelector("[role=tablist]").onkeydown = ev => {
    if (!["ArrowLeft", "ArrowRight"].includes(ev.key)) return;
    const i = onglets.findIndex(o => o.id === barre.querySelector('[data-onglet-eq].on').dataset.ongletEq), j = (i + (ev.key === "ArrowRight" ? 1 : onglets.length - 1)) % onglets.length;
    montrer(onglets[j].id); barre.querySelector(`[data-onglet-eq="${onglets[j].id}"]`).focus(); };
  barre.querySelectorAll("[data-pa-onglet]").forEach(b => b.onclick = () => montrer(b.dataset.paOnglet));
  if (barre.querySelector("#pa-bouton")) barre.querySelector("#pa-bouton").onclick = action.bouton[1];
  montrer(actif, false);
}
/* Lot 5a : « Fil des informations » de la fiche équipement. Une ligne par information avec toute sa chaîne :
   E/S physique, voie, variable automate, type, adresse posée, libellé de supervision, état. Lecture seule
   (/api/fil?detail=1) ; tableau dense du lot 3 : tri, filtres, copie vers Excel. */
async function filInformations(bloc, e) {
  if (!bloc || bloc.dataset.charge === e.ident) return;
  let f;
  try { f = await api(`/api/fil?ident=${encodeURIComponent(e.ident)}&detail=1`); }
  catch (err) { bloc.querySelector(".fi-chargement").textContent = err.message; return; }
  if (!document.body.contains(bloc)) return;
  bloc.dataset.charge = e.ident;
  const lignes = f.lignes || [], vide = '<span class="fi-vide">—</span>';
  const cls = {"validée": "ok", "à valider": "al", "sans adresse": "", "E/S seule": "n"};
  const cablees = lignes.filter(x => x.es).length;
  bloc.querySelector(".fi-chargement")?.remove();
  bloc.insertAdjacentHTML("beforeend", lignes.length ? `<p class="aide fi-resume">${lignes.length} information(s) · ${cablees} lue(s) sur une E/S câblée, ${lignes.length - cablees} calculée(s) par l'automate · clic droit ou Ctrl C pour copier vers Excel</p>
    <div class="fi-defile"><table data-o-tableau class="t-fil"><thead><tr><th>Information</th><th>Fam.</th><th>E/S physique</th><th>Voie</th><th>Variable automate</th><th>Type</th><th>Adresse</th><th>Libellé de supervision</th><th>État</th></tr></thead><tbody>
    ${lignes.map(x => `<tr><td>${esc(x.information) || vide}</td><td><span class="tag">${esc(x.famille)}</span></td>
      <td class="mono">${x.es ? esc(x.es) : '<span class="fi-vide">calculée</span>'}</td><td class="mono">${esc(x.voie) || vide}</td>
      <td class="mono">${esc(x.variable) || vide}</td><td>${esc(x.type) || vide}</td><td class="mono">${esc(x.adresse) || vide}</td>
      <td>${esc(x.libelle) || vide}</td><td><span class="fi-etat ${cls[x.etat] ?? ""}">${esc(x.etat)}</span></td></tr>`).join("")}</tbody></table></div>`
    : '<div class="vide-bloc">Aucune information pour cet équipement : validez d\'abord son paramétrage.</div>');
}
/* Informations fonctionnelles (TS, TM, CP, TC, TR, RTR) : ce que l'automate calcule ou reçoit, distinct
   des E/S câblées. Une information proposée par une règle se retient ou s'écarte avec un motif : rien
   n'est oublié en silence (ex. discordance d'une vanne à deux fins de course). */
const ORDRE_ETATS_F = {"proposée": 0, "retenue": 1, "écartée": 2, "non retenue": 3};
function blocFonctionnelles(e) {
  const f = (e.fonctionnelles || []).slice().sort((a, b) => ORDRE_ETATS_F[a.etat] - ORDRE_ETATS_F[b.etat]);
  const nb = k => f.filter(x => x.etat === k).length;
  const visibles = f.filter(x => x.etat !== "non retenue"), autres = f.filter(x => x.etat === "non retenue");
  const etat = x => x.etat === "proposée" ? '<span class="badge b-al">à décider</span>'
    : x.etat === "retenue" ? '<span class="badge b-ok">retenue</span>' : x.etat === "écartée" ? '<span class="badge b-n">écartée</span>'
    : '<span class="badge b-n">non retenue</span>';
  const justif = x => [x.sources.length ? `<div><small>Si</small> ${x.sources.map(s => `<span class="mono">${esc(s)}</span>`).join(" + ")}</div>` : "",
    x.logique ? `<div class="logique">${esc(x.logique)}</div>` : "", x.motif ? `<div><small>Motif</small> ${esc(x.motif)}</div>` : ""].join("");
  const action = x => x.etat === "proposée" ? `<button class="prim f-ret" data-cle="${esc(x.cle)}">Retenir</button> <button class="f-eca" data-cle="${esc(x.cle)}">Écarter…</button>`
    : x.decidable && x.etat === "retenue" ? `<button class="lien f-eca" data-cle="${esc(x.cle)}">Écarter…</button>`
    : x.decidable && x.etat === "écartée" ? `<button class="lien f-rou" data-cle="${esc(x.cle)}">Revoir</button>` : "";
  const ligne = x => `<tr class="${x.etat === "proposée" ? "a-decider" : ""}"><td>${etat(x)}</td>
    <td><span class="role">${esc(x.famille)}</span> <span class="mono">${esc(x.code)}</span></td><td>${esc(x.information)}${x.alarme ? ' <span class="tag">alarme</span>' : ""}</td>
    <td>${esc(x.origine)}</td><td class="justif">${justif(x)}</td><td style="text-align:right;white-space:nowrap">${action(x)}</td></tr>`;
  return `<div class="bloc" id="infos-fonctionnelles"><div class="bloc-tete"><h2>Informations fonctionnelles</h2>
    <span class="aide">${nb("retenue")} retenue(s) · ${nb("proposée")} à décider · ${nb("écartée")} écartée(s)</span>
    <div class="droite">${nb("proposée") ? `<button id="f-tout">Retenir les ${nb("proposée")} proposée(s)</button>` : ""}</div></div>
    <details class="aide-pliable"><summary>À quoi servent ces informations ?</summary><p>Informations calculées par l'automate ou échangées avec la supervision (TS, TM, CP, TC, TR, RTR), déduites des E/S retenues par les règles du référentiel.
      Une information <b>proposée</b> demande une logique automate : retenez-la, ou écartez-la en écrivant pourquoi. La validation de l'équipement attend ces décisions.</p></details>
    ${visibles.length ? `<table class="t-fonctionnelles"><thead><tr><th style="width:96px">État</th><th style="width:120px">Information</th><th>Libellé</th><th>Provenance</th><th>Justification</th><th></th></tr></thead>
      <tbody>${visibles.map(ligne).join("")}</tbody></table>` : '<div class="vide-bloc">Aucune information fonctionnelle retenue pour ce paramétrage.</div>'}
    ${autres.length ? `<details class="non-retenues"><summary>${autres.length} information(s) prévue(s) par le modèle mais non retenue(s) (option non choisie ou conditions non réunies)</summary>
      <table class="t-fonctionnelles"><tbody>${autres.map(ligne).join("")}</tbody></table></details>` : ""}</div>`;
}
function brancherFonctionnelles(e, c) {
  const decider = async (corps, msg) => { try { await api("/api/equipement/proposition", {ident_eq: e.ident, ...corps}); toast(msg); await recharger(); } catch (err) { toast(err.message, true); } };
  c.querySelectorAll(".f-ret").forEach(b => b.onclick = () => decider({cle: b.dataset.cle, decision: "retenir"}, `${b.dataset.cle} retenue : elle sera générée.`));
  c.querySelectorAll(".f-rou").forEach(b => b.onclick = () => decider({cle: b.dataset.cle, decision: "reouvrir"}, `${b.dataset.cle} de nouveau à décider.`));
  c.querySelectorAll(".f-eca").forEach(b => b.onclick = () => modaleSaisie(`Écarter ${b.dataset.cle}`, "Motif (obligatoire, ex. « traité par le poste local »)", "",
    async v => { await api("/api/equipement/proposition", {ident_eq: e.ident, cle: b.dataset.cle, decision: "ecarter", motif: v}); toast(`${b.dataset.cle} écartée.`); await recharger(); }));
  c.querySelectorAll(".t-fonctionnelles .logique").forEach(x => { x.title = "Cliquer pour lire toute la logique"; x.onclick = () => x.classList.toggle("ouverte"); });
  const tout = c.querySelector("#f-tout");
  if (tout) tout.onclick = () => decider({decision: "retenir"}, "Informations proposées retenues.");
}
function modaleEchelleAnalogique(eq, p) {
  const a = p.analogique || {}, m = ouvrirModale(`<div class="boite-tete"><h2>Échelle analogique — ${esc(p.information || p.nom || p.cle)}</h2>
    <p>Deux points de correspondance signal/mesure physique. Aucun décompte brut n'est supposé : il dépend du module et de sa configuration.</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Type de signal</label><select id="an-type"><option value="courant" ${a.signal_type !== "tension" ? "selected" : ""}>Courant (4-20 mA)</option><option value="tension" ${a.signal_type === "tension" ? "selected" : ""}>Tension (0-10 V)</option></select>
      <label id="an-lmin">Signal du point bas (${a.signal_type === "tension" ? "V" : "mA"})</label><input id="an-smin" inputmode="decimal" value="${esc(a.signal_min ?? (a.signal_type === "tension" ? 0 : 4))}">
      <label>Valeur physique à ce point</label><input id="an-pmin" inputmode="decimal" value="${esc(a.phys_min ?? '')}" placeholder="ex. 0">
      <label id="an-lmax">Signal du point haut (${a.signal_type === "tension" ? "V" : "mA"})</label><input id="an-smax" inputmode="decimal" value="${esc(a.signal_max ?? (a.signal_type === "tension" ? 10 : 20))}">
      <label>Valeur physique à ce point</label><input id="an-pmax" inputmode="decimal" value="${esc(a.phys_max ?? '')}" placeholder="ex. 500">
      <label>Unité physique</label><input id="an-uni" value="${esc(a.unite ?? '')}" placeholder="ex. m³/h">
      <label>Valeur brute automate au point bas</label><input id="an-bmin" inputmode="decimal" value="${esc(a.brut_min ?? '')}" placeholder="facultatif — dépend du module">
      <label>Valeur brute automate au point haut</label><input id="an-bmax" inputmode="decimal" value="${esc(a.brut_max ?? '')}" placeholder="facultatif — dépend du module">
    </div><div class="aide">Adresse physique, rack et voie : à l'étape « Liste des E/S », après validation du paramétrage.</div><div class="erreur-form" id="an-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button id="an-save" class="prim">Enregistrer l’échelle</button></div>`);
  const q = x => m.querySelector(x);
  q('#an-type').onchange = () => {                       // 4-20 mA ou 0-10 V : unités et valeurs usuelles
    const tension = q('#an-type').value === 'tension';
    q('#an-lmin').textContent = `Signal du point bas (${tension ? 'V' : 'mA'})`; q('#an-lmax').textContent = `Signal du point haut (${tension ? 'V' : 'mA'})`;
    q('#an-smin').value = tension ? 0 : 4; q('#an-smax').value = tension ? 10 : 20;
  };
  q('#an-save').onclick = async () => {
    const params = {signal_type:q('#an-type').value,signal_min:q('#an-smin').value,signal_max:q('#an-smax').value,
      phys_min:q('#an-pmin').value,phys_max:q('#an-pmax').value,unite:q('#an-uni').value,
      brut_min:q('#an-bmin').value,brut_max:q('#an-bmax').value};
    try { await api('/api/equipement/configurer',{action:'analogique',ident_eq:eq.ident,cle:p.cle,params});
      fermerModale(); toast('Échelle enregistrée. Revalidez le paramétrage de l’équipement.'); recharger(); }
    catch(err){q('#an-err').textContent=err.message;}
  };
}
function modaleComptageImpulsions(eq, p) {
  const a = p.impulsion || {}, m = ouvrirModale(`<div class="boite-tete"><h2>Paramétrage des impulsions — ${esc(eq.pcf)}</h2>
    <p>Valeurs constructeur / câblage à confirmer. Ne pas inventer le poids d'une impulsion.</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Volume par impulsion</label><input id="im-poids" inputmode="decimal" value="${esc(a.poids ?? '')}" placeholder="ex. 0,1">
      <label>Unité de volume</label><input id="im-uni" value="${esc(a.unite ?? 'm³')}" placeholder="m³">
      <label>Front de comptage</label><select id="im-front"><option value="">— À définir —</option>
        <option value="Montant" ${a.front === 'Montant' ? 'selected' : ''}>Montant</option>
        <option value="Descendant" ${a.front === 'Descendant' ? 'selected' : ''}>Descendant</option></select>
    </div><div class="erreur-form" id="im-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="im-save">Enregistrer</button></div>`);
  m.querySelector('#im-save').onclick = async () => {
    const q = x => m.querySelector(x);
    const poids = q('#im-poids').value.replace(',', '.');
    try { await api('/api/equipement/configurer', {action:'impulsion',ident_eq:eq.ident,cle:p.cle,
      params:{poids,unite:q('#im-uni').value,front:q('#im-front').value}});
      fermerModale(); toast('Comptage enregistré. Revalidez l’équipement.'); recharger();
    } catch(err){q('#im-err').textContent=err.message;}
  };
}
function modaleESPersonnalisee(eq) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Ajouter une E/S à ${esc(eq.pcf)}</h2><p>Ajoutez uniquement un signal physique réellement prévu sur l'équipement.</p></div>
  <div class="boite-corps"><div class="champs"><label>Nature de l'E/S</label><select id="pe-point"><option>ET</option><option>ST</option><option>EA</option><option>SA</option></select>
  <label>Code</label><input id="pe-code" placeholder="ex. IMP_BIS"><label>Désignation</label><input id="pe-des" placeholder="ex. Sortie impulsion de comptage"></div><div class="erreur-form" id="pe-err"></div></div>
  <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="pe-add">Ajouter l'E/S</button></div>`);
  m.querySelector('#pe-add').onclick=async()=>{try{
    await api('/api/equipement/configurer',{action:'ajouter_es',ident_eq:eq.ident,
      point:m.querySelector('#pe-point').value,code:m.querySelector('#pe-code').value.toUpperCase().trim(),designation:m.querySelector('#pe-des').value});
    fermerModale();toast('E/S ajoutée. Pensez à valider le paramétrage.');recharger();
  }catch(err){m.querySelector('#pe-err').textContent=err.message;}};
}
function modaleLigne(roles, formats, l, repereNom, action) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>${l ? "Modifier la ligne" : "Nouvelle ligne"}</h2>
    <p>Le mnémonique est calculé : rôle + repère + suffixe.</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Rôle</label><select id="l-role">${roles.map(r => `<option ${l && l.role === r ? "selected" : ""}>${r}</option>`).join("")}</select>
      <label>Libellé</label><input id="l-lib" value="${esc(l ? l.libelle : "")}" placeholder="ex. Vanne ouverte">
      <label>Suffixe</label><input id="l-suf" value="${esc(l ? l.suffixe : "")}" placeholder="ex. OUV" style="text-transform:uppercase">
      <label>Format</label><select id="l-fmt">${formats.map(f => `<option ${l && l.format === f ? "selected" : ""}>${f}</option>`).join("")}</select>
      <label>Unité</label><input id="l-uni" value="${esc(l ? l.unite : "")}" placeholder="m, bar, m3/h…">
      <label>Commentaire</label><input id="l-com" value="${esc(l ? l.commentaire : "")}">
      <label>Mnémonique</label><div class="mono" id="l-mn" style="font-weight:600"></div>
    </div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">${l ? "Enregistrer" : "Ajouter la ligne"}</button></div>`);
  const q = x => m.querySelector(x);
  const maj = () => q("#l-mn").textContent = repereNom ? `${q("#l-role").value}_${repereNom}_${q("#l-suf").value.toUpperCase() || "…"}` : `${q("#l-role").value}_<repère>_${q("#l-suf").value.toUpperCase() || "…"}`;
  q("#l-role").onchange = maj; q("#l-suf").oninput = maj; maj();
  q("#m-ok").onclick = async () => {
    const champs = {role: q("#l-role").value, libelle: q("#l-lib").value, suffixe: q("#l-suf").value.toUpperCase(),
                    format: q("#l-fmt").value, unite: q("#l-uni").value, commentaire: q("#l-com").value};
    try { await action(champs); fermerModale(); } catch (err) { q("#m-err").textContent = err.message; }
  };
}
/* ------------------------------------------------------------------ modales */
/* Piège de focus commun aux fenêtres modales (Tab et Maj+Tab restent dans la boîte). */
function piegerTab(boite, ev) {
  if (ev.key !== "Tab") return;
  const focusables = [...boite.querySelectorAll("button,input,select,textarea,summary,a[href],[tabindex]:not([tabindex='-1'])")].filter(e => !e.disabled && e.getClientRects().length);
  if (!focusables.length) { ev.preventDefault(); return; }
  const premier = focusables[0], dernier = focusables.at(-1);
  if (ev.shiftKey && (document.activeElement === premier || !boite.contains(document.activeElement))) { ev.preventDefault(); dernier.focus(); }
  else if (!ev.shiftKey && (document.activeElement === dernier || !boite.contains(document.activeElement))) { ev.preventDefault(); premier.focus(); }
}
function ouvrirModale(html, large) {
  const m = $("#modale");
  if (m.hidden || !E.focusAvant) E.focusAvant = document.activeElement;     // mémorisé une seule fois en cas de fenêtres enchaînées
  E.apresFermeture = null;                         // chaque fenêtre déclare elle-même ce qui suit sa fermeture
  m.innerHTML = `<div class="boite${large ? " large" : ""}">${html}</div>`;
  m.hidden = false;
  const boite = m.querySelector(".boite"), titre = boite.querySelector(".boite-tete h2");
  boite.setAttribute("role", "dialog"); boite.setAttribute("aria-modal", "true");
  if (titre) { titre.id = "modale-titre"; boite.setAttribute("aria-labelledby", "modale-titre"); }
  boite.addEventListener("keydown", ev => piegerTab(boite, ev));
  m.onclick = ev => { if (ev.target === m) fermerModale(); };
  (m.querySelector("input:not(:disabled),select:not(:disabled),textarea:not(:disabled)") || m.querySelector("[data-fermer]") || boite).focus();
  m.querySelectorAll("[data-fermer]").forEach(b => b.onclick = fermerModale);
  return m;
}
function fermerModale() {
  const ouverte = !$("#modale").hidden;
  $("#modale").hidden = true; $("#modale").innerHTML = "";
  const suite = E.apresFermeture; E.apresFermeture = null;
  const retour = E.focusAvant; E.focusAvant = null;
  if (ouverte && retour && retour.isConnected && typeof retour.focus === "function") retour.focus();
  if (ouverte && suite) suite();                 // ex. rafraîchir la liste des E/S après les cartes, quelle que soit la façon de fermer
}
document.addEventListener("keydown", ev => { if (ev.key === "Escape" && !$("#modale").hidden) fermerModale(); });
// Adoption contrôlée du référentiel : type par type, renommages affichés et décochés par défaut.
function adoptionControlee(ref) {
  const types = ref.adoption || [];
  const paire = (label, noms) => noms[0] !== noms[1] ? `<div><b>${label}</b> <code>${esc(noms[0] || "—")}</code> → <code>${esc(noms[1] || "—")}</code></div>` : "";
  const equipement = (e, type) => `<details class="adoption-equipement" data-adoption-eq="${esc(e.ident)}" open>
    <summary><b>${esc(e.repere)}</b>${e.modele ? ` · ${esc(e.modele)}` : ""}</summary>
    ${e.modele_fige ? `<p class="aide">Modèle figé conservé : cette adoption du catalogue ne met pas ses signaux à jour.</p>` : ""}
    ${e.ajoutees.length ? `<p>Ajouts au catalogue : <code>${esc(e.ajoutees.join(", "))}</code></p>` : ""}
    ${e.retirees.length ? `<p>Retraits du catalogue : <code>${esc(e.retirees.join(", "))}</code></p>` : ""}
    ${e.modifiees.length ? `<p class="aide">Définitions modifiées : <code>${esc(e.modifiees.join(", "))}</code></p>` : ""}
    ${e.renommages.map(r => `<label class="adoption-renommage"><input type="checkbox" data-confirmation="${esc(r.id)}" data-confirmation-type="${esc(type.type)}" ${type.adoptable ? "" : "disabled"}>
      <span>${paire("Physique", r.physique)}${paire("Fonctionnel", r.fonctionnel)}
      <span class="aide">Adresse d'échange : <code>${esc(r.adresse || "non renseignée")}</code> · voie physique : <code>${esc(r.adresse_es || "non renseignée")}</code> — conservées</span></span></label>`).join("") || `<p class="aide">Aucun renommage pour cet équipement.</p>`}</details>`;
  const ligne = x => {
    const bloc = x.bloquants.map(b => `<li class="erreur-form">${esc(b)}</li>`).join("");
    return `<fieldset class="adoption-type"><legend><label><input type="checkbox" data-type="${esc(x.type)}" ${x.adoptable ? "" : "disabled"}>
      ${esc(x.type)} (${x.equipements.length} équipement(s))</label></legend>
      <p>Catalogue : ${x.ajoutees.length} ajout(s), ${x.retirees.length} retrait(s), ${x.modifiees.length} définition(s) modifiée(s), ${x.regles.length} règle(s) modifiée(s).
      ${(x.details_equipements || []).reduce((n, e) => n + e.renommages.length, 0)} renommage(s) à confirmer par équipement.</p>
      ${x.regles.length ? `<p class="aide">Règles : ${esc(x.regles.join(", "))}</p>` : ""}
      ${(x.details_equipements || []).map(e => equipement(e, x)).join("")}
      ${bloc ? `<ul>${bloc}</ul>` : ""}</fieldset>`;
  };
  const m = ouvrirModale(`<div class="boite-tete"><h2>Adopter le référentiel actuel</h2>
    <p>Choisissez les types, puis confirmez chaque renommage par équipement. Les adresses et correspondances restent conservées ; les équipements adoptés seront à revalider.</p>
    <p>Une sauvegarde du fichier précède l'adoption. Son téléchargement et « Annuler l'adoption » seront accessibles sur la fiche de l'ouvrage, dans cette session.</p></div>
    <div class="boite-corps">${types.map(ligne).join("") || "<p>Aucun écart.</p>"}
    <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Adopter les types cochés</button></div>`, true);
  const boite = m.querySelector(".boite");
  boite.classList.add("adoption-boite");
  E.apresFermeture = () => document.querySelector("#ref-adopter")?.focus();
  m.querySelector("#m-ok").onclick = async () => {
    const choisis = [...m.querySelectorAll("input[data-type]:checked")].map(i => i.dataset.type);
    if (!choisis.length) { m.querySelector("#m-err").textContent = "Cochez au moins un type."; return; }
    const lignes = [...m.querySelectorAll("[data-confirmation]")].filter(i => choisis.includes(i.dataset.confirmationType));
    if (lignes.some(i => !i.checked)) { m.querySelector("#m-err").textContent = "Confirmez chaque renommage des équipements des types cochés."; return; }
    const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
    try {
      await api("/api/referentiel/adopter", {types: choisis, renommages_confirmes: true,
        confirmations: lignes.map(i => i.dataset.confirmation), empreinte: ref.empreinte_adoption});
      fermerModale(); toast("Référentiel adopté pour " + choisis.join(", ") + " : équipements à revalider."); await recharger();
    } catch (e) { if (m.querySelector("#m-err")) m.querySelector("#m-err").textContent = e.message; bouton.disabled = false; }
  };
}
function confirmer(titre, texte, bouton, action, annulation) {
  let accepte = false;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${esc(titre)}</h2><p>${esc(texte)}</p></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">${esc(bouton)}</button></div>`);
  if (annulation) E.apresFermeture = () => { if (!accepte) annulation(); };    // fermeture sans confirmation : la promesse en attente est rejetée
  m.querySelector("#m-ok").onclick = async () => { accepte = true; fermerModale(); try { await action(); } catch (e) { /* toast déjà affiché */ } };
}
function modaleSaisie(titre, label, valeur, action) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>${esc(titre)}</h2></div><div class="boite-corps"><div class="champs">
    <label>${esc(label)}</label><input id="m-v" value="${esc(valeur)}"></div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Valider</button></div>`);
  m.querySelector("#m-ok").onclick = async () => { try { await action(m.querySelector("#m-v").value); fermerModale(); } catch (e) { m.querySelector("#m-err").textContent = e.message; } };
}
function modaleChoix(titre, label, options, valeur, action) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>${esc(titre)}</h2></div><div class="boite-corps"><div class="champs">
    <label>${esc(label)}</label><select id="m-v">${options.map(([v, t]) => `<option value="${esc(v)}" ${v === valeur ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div>
    <div class="erreur-form" id="m-err"></div></div><div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Valider</button></div>`);
  m.querySelector("#m-ok").onclick = async () => { try { await action(m.querySelector("#m-v").value); fermerModale(); } catch (e) { m.querySelector("#m-err").textContent = e.message; } };
}
/* ------------------------------------------------------------------ listes d'identification, indépendantes des projets */
const GROUPES_LISTES = [["lieux", "Lieux"], ["types_ouvrage", "Types d'ouvrages"], ["automates", "Sources d'acquisition"], ["protocoles", "Protocoles"], ["supervisions", "Supervisions"], ["ihm", "IHM"]];
const CATEGORIES_SOURCES = ["Automate", "Télégestion", "E/S déportées", "Autres"];
const categorieSource = v => (E.listes?.categories_sources || {})[v] || "Autres";
// Explication du repère d'équipement selon le format de l'ouvrage (charte du 9 novembre : 12 caractères).
function texteRepere(lieu, code, numero, okLieu, okCode) {
  const cc = charteCourante();
  if (cc.charte) return `Repère selon la charte « ${esc(cc.nom)} » : <span class="mono">${esc(repereSelon(cc.charte, lieu, code, numero, false))}</span> — repère d'un équipement, exemple : <span class="mono">${esc(repereSelon(cc.charte, lieu, code, numero, true))}</span>`;
  const charte = (E.ouvrage || {}).format_repere === "12";
  const se = charte ? "" : ` + <b>SE</b> sous-ensemble (2)`;
  const exemple = (/^[A-Z0-9]{4}$/.test(lieu) ? lieu : "XXXX") + (/^[A-Z]{2}$/.test(code) ? code : "YY") + (/^\d{2}$/.test(numero) ? numero : "01") + (charte ? "" : "11") + "HV01";
  return `Repère d'un équipement = <b class="${okLieu ? "ok" : "ko"}">${esc(lieu)}</b> lieu + <b class="${okCode ? "ok" : "ko"}">${esc(code)}</b> type d'ouvrage + <b>${esc(numero)}</b> numéro d’ouvrage${se} + <b>type et numéro</b> d'équipement (4) — exemple : <span class="mono">${esc(exemple)}</span>`;
}
function modaleListes(groupe = "lieux", edition = "") {
  const l = E.listes || {lieux:[], types_ouvrage:[], automates:[], protocoles:[], supervisions:[], ihm:[]};
  // Lot O3 : listes de valeurs des segments de charte (site, unité, zone, fonction, famille…), communes comme les lieux.
  const segment = groupe.startsWith("segment:") ? groupe.slice(8) : "";
  const tab = segment ? ((l.valeurs_segments || {})[segment] || []) : (l[groupe] || []), codeLibelle = groupe === "lieux" || groupe === "types_ouvrage" || !!segment;
  const segsCharte = E.ouvrage ? (charteCourante().motifs?.segments || []) : [];
  const ongletsSegments = Object.entries(l.segments_listes || {}).filter(([t]) => t === segment || segsCharte.some(s => s.type === t && s.source === "liste")
    || ((l.valeurs_segments || {})[t] || []).length).map(([t, nom]) => [`segment:${t}`, nom]);
  const enEdition = tab.find(x => (codeLibelle ? x.code : x) === edition);
  const old = enEdition ? (codeLibelle ? enEdition.code : enEdition) : "";
  const m = ouvrirModale(`<div class="boite-tete"><h2>Référentiel — identification de l'ouvrage</h2><p>Les changements de liste ne modifient jamais les ouvrages déjà enregistrés.</p></div>
    <div class="boite-corps"><div class="onglets-listes">${[...GROUPES_LISTES, ...ongletsSegments].map(([id, nom]) => `<button class="${groupe === id ? "active" : ""}" data-liste="${id}">${nom}</button>`).join("")}</div>
    <div class="liste-config">${tab.length ? `<table><thead><tr><th>${codeLibelle ? "Code" : "Valeur"}</th>${codeLibelle ? `<th>${groupe === "lieux" ? "Nom du lieu" : "Libellé"}</th>` : ""}${groupe === "lieux" ? "<th>Regroupement</th>" : ""}${groupe === "automates" ? "<th>Catégorie</th>" : ""}<th>Actions</th></tr></thead><tbody>
      ${tab.map(x => { const v = codeLibelle ? x.code : x; return `<tr><td class="mono">${esc(v)}</td>${codeLibelle ? `<td>${esc(x.libelle)}</td>` : ""}${groupe === "lieux" ? `<td>${esc((x.regie || "AUTRE").toUpperCase() === "AUTRE" ? "—" : x.regie)}</td>` : ""}${groupe === "automates" ? `<td>${esc(categorieSource(v))}</td>` : ""}<td><button data-edit-ref="${esc(v)}">Modifier</button> <button class="danger" data-sup-ref="${esc(v)}">Retirer</button></td></tr>`; }).join("")}</tbody></table>` : `<div class="vide-bloc">Liste vide : ajoutez la première valeur.</div>`}</div>
    <h3>${enEdition ? "Modifier une valeur" : "Ajouter une valeur"}</h3><div class="champs">
      ${groupe === "lieux" ? `<label for="ref-libelle">Nom du lieu</label><input id="ref-libelle" value="${esc(enEdition ? enEdition.libelle : "")}" maxlength="100" placeholder="ex. nom de la commune ou du site">` : ""}
      <label for="ref-code">${codeLibelle ? "Code" : "Valeur"}</label><div class="code-lieu"><input id="ref-code" value="${esc(old)}" ${groupe === "lieux" ? 'maxlength="8" style="text-transform:uppercase" placeholder="code selon votre charte (exemple : 4 caractères)"' : groupe === "types_ouvrage" || segment ? 'maxlength="8" style="text-transform:uppercase" placeholder="code selon votre charte (exemple : 2 lettres)"' : 'maxlength="100"'}>${groupe === "lieux" ? '<span class="aide" id="ref-prop">Un code est proposé à partir du nom (règle d’abréviation d’exemple) ; vous restez libre de saisir le vôtre.</span>' : ""}</div>
      ${groupe === "automates" ? `<label for="ref-regie">Catégorie</label><select id="ref-regie">${CATEGORIES_SOURCES.map(c => `<option ${categorieSource(old) === c ? "selected" : ""}>${c}</option>`).join("")}</select>` : ""}
      ${groupe === "types_ouvrage" || segment ? `<label for="ref-libelle">Libellé</label><input id="ref-libelle" value="${esc(enEdition ? enEdition.libelle : "")}" maxlength="100">` : ""}
      ${segment === "famille_equipement" ? `<label for="ref-types">Types d'équipement de la famille</label><input id="ref-types" class="mono" value="${esc((enEdition?.types || []).join(" "))}" placeholder="ex. PM SU">` : ""}
      ${groupe === "lieux" ? `<label for="ref-regie">Regroupement</label><input id="ref-regie" list="ref-regroupements" maxlength="40" style="text-transform:uppercase" value="${esc((enEdition?.regie || "AUTRE").toUpperCase() === "AUTRE" ? "" : enEdition.regie)}" placeholder="facultatif : exploitant, secteur..."><datalist id="ref-regroupements">${[...new Set(tab.map(x => (x.regie || "AUTRE").toUpperCase()).filter(x => x !== "AUTRE"))].map(x => `<option value="${esc(x)}">`).join("")}</datalist>` : ""}
    </div><div class="erreur-form" id="ref-err"></div></div>
    <div class="boite-pied"><span class="gauche">Les anciennes valeurs restent dans les projets.</span>${enEdition ? '<button id="ref-annuler">Annuler la modification</button>' : ""}<button data-fermer>Fermer</button><button id="ref-ok" class="prim">${enEdition ? "Enregistrer" : "Ajouter"}</button></div>`, true);
  const actualiser = async () => { E.listes = await api("/api/listes-ouvrage"); if (E.vue === "ouvrage") await recharger(); modaleListes(groupe); };
  m.querySelectorAll("[data-liste]").forEach(b => b.onclick = () => modaleListes(b.dataset.liste));
  m.querySelectorAll("[data-edit-ref]").forEach(b => b.onclick = () => modaleListes(groupe, b.dataset.editRef));
  m.querySelectorAll("[data-sup-ref]").forEach(b => b.onclick = () => confirmer("Retirer du référentiel ?", `« ${b.dataset.supRef} » ne sera plus proposé dans la liste. Les projets existants ne seront pas modifiés.`, "Retirer", async () => {
    try { await api("/api/listes-ouvrage/action", {action:"supprimer", groupe, ancien:b.dataset.supRef}); await actualiser(); }
    catch (e) { toast(e.message, true); }
  }));
  if (m.querySelector("#ref-annuler")) m.querySelector("#ref-annuler").onclick = () => modaleListes(groupe);
  if (groupe === "lieux") proposerCodeLieu(m, old);
  m.querySelector("#ref-ok").onclick = async () => {
    const payload = {action: enEdition ? "modifier" : "ajouter", groupe, ancien: old, code:m.querySelector("#ref-code").value, libelle:codeLibelle ? m.querySelector("#ref-libelle").value : "", regie:(groupe === "lieux" || groupe === "automates") ? m.querySelector("#ref-regie").value : "", types: m.querySelector("#ref-types")?.value || ""};
    try { await api("/api/listes-ouvrage/action", payload); await actualiser(); toast("Référentiel mis à jour."); }
    catch (e) { m.querySelector("#ref-err").textContent = e.message; }
  };
}
// Proposition du code lieu (règle d'abréviation d'exemple, doublons refusés) : une aide, jamais une obligation.
function proposerCodeLieu(m, ancien) {
  const lib = m.querySelector("#ref-libelle"), code = m.querySelector("#ref-code"), aide = m.querySelector("#ref-prop");
  let auto = "", minuterie = null, demande = 0;
  const afficher = r => {
    if (!r.code) { aide.className = "aide"; aide.textContent = r.message || "Saisissez le nom du lieu."; return; }
    if (!code.value || code.value.toUpperCase() === auto) { code.value = r.code; auto = r.code; }
    const origine = r.origine === "exception" ? "exception enregistrée" : "règle d'abréviation d'exemple";
    if (r.conflit) {
      aide.className = "aide al";
      aide.innerHTML = `${esc(r.code)} (${origine}) est déjà utilisé. Codes libres : ${r.variantes.map(v => `<button type="button" class="lien" data-var="${esc(v)}">${esc(v)}</button>`).join(" ") || "aucun, saisissez un code"}`;
      aide.querySelectorAll("[data-var]").forEach(b => b.onclick = () => { code.value = b.dataset.var; auto = b.dataset.var; });
    } else { aide.className = "aide ok"; aide.textContent = `${r.code} : ${origine}.`; }
  };
  const demander = async () => {
    const n = ++demande;
    try { const r = await api(`/api/lieu-proposition?nom=${encodeURIComponent(lib.value)}&ancien=${encodeURIComponent(ancien || "")}`); if (n === demande) afficher(r); }
    catch (e) { aide.textContent = e.message; }
  };
  lib.addEventListener("input", () => { clearTimeout(minuterie); minuterie = setTimeout(demander, 200); });
  if (ancien) auto = ""; else if (lib.value) demander();
}
// Retour d'essai 3 : choix des protocoles dans une liste déroulante à cases à cocher, sans fenêtre.
// Une ancienne valeur hors référentiel reste cochée et grisée : elle n'est jamais effacée en silence.
function deroulantCommunications(bouton, avantGestion) {
  const ouvert = document.querySelector(".deroulant-protocoles");
  if (ouvert) { ouvert.remove(); if (ouvert.dataset.pour === bouton.id) return; }
  const refs = (E.listes || {}).protocoles || [];
  const actuels = (bouton.dataset.valeur || "").split(",").map(x => x.trim()).filter(Boolean);
  const inconnus = actuels.filter(x => !refs.includes(x));
  const d = document.createElement("div");
  d.className = "deroulant-protocoles"; d.dataset.pour = bouton.id; d.setAttribute("role", "listbox"); d.setAttribute("aria-multiselectable", "true");
  d.innerHTML = (refs.length || inconnus.length ? [...refs, ...inconnus].map(x => `<label><input type="checkbox" value="${esc(x)}" ${actuels.includes(x) ? "checked" : ""} ${inconnus.includes(x) ? "disabled" : ""}> ${esc(x)}${inconnus.includes(x) ? " <small>(hors référentiel, conservé)</small>" : ""}</label>`).join("")
      : `<div class="vide">Aucun protocole déclaré.</div>`) + `<div class="pied"><button type="button" class="lien" data-gerer>Gérer les protocoles…</button><button type="button" data-fermer-liste>Fermer</button></div>`;
  document.body.appendChild(d);
  const r = bouton.getBoundingClientRect();
  d.style.left = r.left + "px"; d.style.top = (r.bottom + 4) + "px"; d.style.minWidth = Math.max(260, r.width) + "px";
  const maj = () => {
    const choix = [...d.querySelectorAll("input:checked")].map(x => x.value);
    bouton.dataset.valeur = choix.join(", ");
    bouton.innerHTML = `${esc(bouton.dataset.valeur || "— Choisir les protocoles —")} <span aria-hidden="true">▾</span>`;
    bouton.dispatchEvent(new Event("change"));
  };
  d.querySelectorAll("input").forEach(x => x.onchange = maj);
  d.querySelector("[data-gerer]").onclick = () => { d.remove(); avantGestion?.(); modaleListes("protocoles"); };
  d.querySelector("[data-fermer-liste]").onclick = () => d.remove();
  setTimeout(() => document.addEventListener("click", function hors(ev) {
    if (!d.isConnected) return document.removeEventListener("click", hors);
    if (!d.contains(ev.target) && ev.target !== bouton) { d.remove(); document.removeEventListener("click", hors); }
  }), 0);
}
function modaleUF(u) {
  const o = E.ouvrage;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${u ? "Modifier l'unité fonctionnelle" : "Nouvelle unité fonctionnelle"}</h2>
    <p>Une UF regroupe des équipements (ex. UF01 Stockage). Son code n'entre pas dans les repères.</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Code</label><input id="u-code" maxlength="6" value="${esc(u ? u.code : "UF" + String(o.unites.length + 1).padStart(2, "0"))}" style="text-transform:uppercase">
      <label>Libellé</label><input id="u-lib" value="${esc(u ? u.libelle : "")}" placeholder="ex. Stockage, Pompage, Électricité">
      <label>Sous-ensemble</label><input id="u-se" maxlength="2" value="${esc(u ? u.se : "")}" placeholder="ex. 11" style="text-transform:uppercase" list="liste-se">
      <div class="aide">Facultatif : proposé aux équipements créés dans cette UF (2 caractères du repère). Créé s'il n'existe pas.</div>
    </div><datalist id="liste-se">${o.sous_ensembles.map(x => `<option value="${esc(x.code)}">${esc(x.libelle)}</option>`).join("")}</datalist>
    <div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">${u ? "Enregistrer" : "Créer l'UF"}</button></div>`);
  m.querySelector("#m-ok").onclick = async () => {
    const d = {code: u ? u.code : m.querySelector("#u-code").value.toUpperCase(), nouveau_code: m.querySelector("#u-code").value.toUpperCase(),
               libelle: m.querySelector("#u-lib").value, se: m.querySelector("#u-se").value.toUpperCase(), action: u ? "modifier" : "ajouter"};
    try { await api("/api/uf", d); fermerModale(); toast(u ? "UF modifiée." : "UF créée."); E.sel = {nature: "uf", valeur: d.nouveau_code}; recharger(); }
    catch (e) { m.querySelector("#m-err").textContent = e.message; }
  };
}
function modaleEquipement(eq, ufDefaut, depuisCatalogue) {
  const o = E.ouvrage;
  if (!eq && !ouvrageIdentifie(o)) {
    toast(lieuRequis(o.charte_motifs) ? "Renseignez d'abord le lieu et le code de l'ouvrage (identification)." : "Renseignez d'abord le code de l'ouvrage (identification).", true);
    E.sel = {nature: "ouvrage", valeur: ""}; return rendre();
  }
  const uf = eq ? eq.uf : (ufDefaut || "");
  const seUf = (o.unites.find(u => u.code === uf) || {}).se || "";
  const m = ouvrirModale(`<div class="boite-tete"><h2>${eq ? "Modifier " + esc(eq.pcf) : "Nouvel équipement"}</h2>
    <p>Choisir le type puis le modèle d’équipement : ses E/S physiques et ses informations de télétransmission en découlent.</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Type</label><select id="q-type"><option value="">— choisir —</option>${o.types.map(t => `<option value="${esc(t.code)}">${esc(t.code.replace(/--$/, ""))} — ${esc(t.designation)}${t.domaine ? " (" + esc(t.domaine) + ")" : ""}</option>`).join("")}</select>
      <label>Modèle</label><select id="q-modele"></select>
      <label>Unité fonctionnelle</label><select id="q-uf"><option value="">— aucune (hors UF) —</option>${o.unites.map(u => `<option value="${esc(u.code)}">${esc(u.code)} — ${esc(u.libelle)}</option>`).join("")}</select>
      <label>Sous-ensemble</label><input id="q-se" maxlength="2" list="liste-se2" style="text-transform:uppercase" placeholder="${o.format_repere === "12" ? "facultatif" : "ex. P1"}">
      ${o.format_repere === "12" ? '<span class="aide">Regroupement dans l’inventaire : n’entre pas dans le repère (format à 12 caractères).</span>' : ""}
      <label>Numéro</label><input id="q-num" maxlength="2" placeholder="01">
      ${eq ? "" : `<label for="q-qte">Quantité</label><input id="q-qte" type="number" min="1" max="50" value="1" aria-describedby="q-qte-aide"><span class="aide" id="q-qte-aide">Plus de 1 : crée plusieurs équipements du même type, à partir de ce numéro (ou du premier libre), avec le même libellé.</span>`}
      <label>Libellé</label><input id="q-lib" maxlength="32" placeholder="32 caractères au plus">
      <label>Repère</label><div class="mono" id="q-rep" style="font-size:15px;font-weight:600"></div>
    </div><datalist id="liste-se2">${o.sous_ensembles.map(x => `<option value="${esc(x.code)}">${esc(x.libelle)}</option>`).join("")}</datalist>
    <div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">${eq ? "Enregistrer" : "Ajouter l'équipement"}</button></div>`);
  const q = s => m.querySelector(s);
  q("#q-type").value = eq ? eq.type : ""; q("#q-uf").value = uf; q("#q-se").value = eq ? eq.se : seUf;
  q("#q-num").value = eq ? eq.numero : ""; q("#q-lib").value = eq ? eq.libelle : "";
  const majModeles = garder => {
    const t = o.types.find(x => x.code === q("#q-type").value);
    const mods = t ? t.modeles : [];
    q("#q-modele").innerHTML = mods.length ? mods.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("") : `<option value="">— aucun modèle pour ce type —</option>`;
    if (garder && eq) q("#q-modele").value = eq.modele;
  };
  const majRepere = () => {
    const t = q("#q-type").value, n = q("#q-num").value.padStart(2, "0"), se = q("#q-se").value.toUpperCase() || "??";
    const fin = t ? (t.includes("--") ? t : t + "--").replace("--", n) : "????";
    q("#q-rep").textContent = (o.prefixe || "??????") + (o.format_repere === "12" ? "" : se) + fin;
  };
  const numeroLibre = async () => {
    if (eq || !q("#q-type").value || (!q("#q-se").value && o.format_repere !== "12")) return majRepere();
    const r = await api(`/api/numero?type=${encodeURIComponent(q("#q-type").value)}&se=${encodeURIComponent(q("#q-se").value.toUpperCase())}`);
    q("#q-num").value = r.numero; majRepere();
  };
  majModeles(true); majRepere();
  if (!eq && depuisCatalogue && depuisCatalogue.type) {        // ajout depuis le catalogue des modèles
    q("#q-type").value = depuisCatalogue.type; majModeles(false);
    if (depuisCatalogue.modele) q("#q-modele").value = depuisCatalogue.modele;
    // Le choix est déjà fait : il est résumé en tête, les listes type / modèle restent dans la page, masquées.
    const t = o.types.find(x => x.code === depuisCatalogue.type) || {designation: ""};
    ["#q-type", "#q-modele"].forEach(id => { q(id).hidden = true; q(id).previousElementSibling.hidden = true; });
    q(".champs").insertAdjacentHTML("afterbegin", `<span class="cm-choisi-etiq">Équipement</span><div class="cm-choisi"><span class="tag">${esc(depuisCatalogue.type.replace(/--$/, ""))}</span>
      <b>${esc(depuisCatalogue.modele || t.designation)}</b><button type="button" class="lien" id="cm-changer">Changer</button></div>`);
    q("#cm-changer").onclick = () => choisirModele(q("#q-uf").value);
    m.querySelector(".boite-tete p").textContent = "Il reste à donner un numéro et un libellé. Le repère se construit tout seul.";
    numeroLibre(); setTimeout(() => q("#q-lib").focus(), 0);
  }
  q("#q-type").onchange = () => { majModeles(false); numeroLibre(); };
  q("#q-se").oninput = numeroLibre; q("#q-num").oninput = majRepere;
  q("#q-uf").onchange = () => { const s = (o.unites.find(u => u.code === q("#q-uf").value) || {}).se; if (s && !eq) { q("#q-se").value = s; numeroLibre(); } };
  q("#m-ok").onclick = async () => {
    const d = {type: q("#q-type").value, modele: q("#q-modele").value, uf: q("#q-uf").value, se: q("#q-se").value.toUpperCase(),
               numero: q("#q-num").value, libelle: q("#q-lib").value};
    if (!d.type) return q("#m-err").textContent = "Choisissez le type.";
    const qte = eq ? 1 : parseInt(q("#q-qte").value, 10) || 1;
    if (qte > 1) {
      try {
        const r = await api("/api/equipement/ajouter-serie", {...d, quantite: qte, depart: d.numero});
        fermerModale(); toast(`${r.idents.length} équipements créés : ${r.reperes[0]} à ${r.reperes[r.reperes.length - 1]}.`);
        E.sel = {nature: "eq", valeur: r.idents[0]}; recharger();
      } catch (e) { q("#m-err").textContent = e.message; }
      return;
    }
    try {
      const r = await api(eq ? "/api/equipement/modifier" : "/api/equipement/ajouter", eq ? {...d, ident: eq.ident} : d);
      fermerModale(); toast(eq ? "Équipement modifié." : "Équipement ajouté.");
      E.sel = {nature: "eq", valeur: r.ident}; recharger();
    } catch (e) { q("#m-err").textContent = e.message; }
  };
}
/* Profil d'import : on montre les premières lignes du fichier, on choisit la ligne d'en-tête, puis pour chaque champ
   d'OGIAS la colonne du fichier qui le contient. Seuls des libellés de colonnes sont enregistrés. */
async function decrireColonnes(source, nature, champs, apres, retour) {
  let r;
  try { r = await api("/api/profils-import/action", {action: "entetes", nature, nom: source.nom, contenu: source.contenu}); }
  catch (e) { return toast(e.message, true); }
  const feuille = r.feuilles.find(f => f.lignes.length) || r.feuilles[0];
  if (!feuille || !feuille.lignes.length) return toast("Aucune ligne lisible dans ce fichier.", true);
  const m = ouvrirModale(`<div class="boite-tete"><h2>Décrire les colonnes du fichier</h2>
    <p>Choisissez la ligne qui contient les titres de colonnes, puis associez chaque champ d'OGIAS à sa colonne. Rien n'est importé : l'aperçu reste à confirmer.</p></div>
    <div class="boite-corps std-formulaire">
     ${r.feuilles.length > 1 ? `<label for="pc-feuille">Feuille</label><select id="pc-feuille">${r.feuilles.map((f, i) => `<option value="${i}">${esc(f.nom)}</option>`).join("")}</select>` : ""}
     <label for="pc-ligne">Ligne des titres de colonnes</label><select id="pc-ligne"></select>
     <div id="pc-champs"></div>
     <label for="pc-nom">Nom du profil</label><input id="pc-nom" maxlength="60" placeholder="Ex. Inventaire du client Durand">
     <div class="erreur-form" id="pc-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" id="pc-annuler">Annuler</button><button type="button" class="prim" id="pc-ok">Enregistrer le profil</button></div>`, true);
  m.querySelector("#pc-annuler").onclick = () => { fermerModale(); retour(); };
  const feuilleCourante = () => r.feuilles[+(m.querySelector("#pc-feuille")?.value || 0)];
  const dessinerChamps = () => {
    const l = feuilleCourante().lignes.find(x => String(x.index) === m.querySelector("#pc-ligne").value);
    const cellules = l ? l.cellules : [];
    m.querySelector("#pc-champs").innerHTML = champs.map(c => `<label for="pc-${esc(c.cle)}">${esc(c.libelle)}${c.obligatoire ? " (obligatoire)" : ""}</label>
      <select id="pc-${esc(c.cle)}" data-champ="${esc(c.cle)}"><option value="">— aucune colonne —</option>${cellules.filter(x => x).map(x => `<option>${esc(x)}</option>`).join("")}</select>`).join("");
  };
  const dessinerLignes = () => {
    m.querySelector("#pc-ligne").innerHTML = feuilleCourante().lignes.map(l => `<option value="${l.index}">${l.index + 1} : ${esc(l.cellules.filter(x => x).join(" · ").slice(0, 90))}</option>`).join("");
    dessinerChamps();
  };
  dessinerLignes();
  m.querySelector("#pc-ligne").onchange = dessinerChamps;
  if (m.querySelector("#pc-feuille")) m.querySelector("#pc-feuille").onchange = dessinerLignes;
  m.querySelector("#pc-ok").onclick = async () => {
    const correspondances = Object.fromEntries([...m.querySelectorAll("[data-champ]")].filter(s => s.value).map(s => [s.dataset.champ, s.value]));
    try {
      const res = await api("/api/profils-import/action", {action: "enregistrer", nom: m.querySelector("#pc-nom").value, nature, correspondances});
      fermerModale(); toast("Profil enregistré : il sert aux fichiers de même forme."); apres(res.ident);
    } catch (e) { m.querySelector("#pc-err").textContent = e.message; }
  };
}
function modaleImport(natureInitiale = "inventaire", reprise = null) {
  const types = [
    ["equipements_aller_retour", "Liste des équipements (aller-retour : comparer et mettre à jour)"],
    ["inventaire", "Inventaire des équipements (ajouts seulement)"],
    ["variables_existantes", "Variables automate existantes"],
    ["liste_es_existante", "Liste d’E/S existante"]
  ];
  const m = ouvrirModale(`<div class="boite-tete"><h2>Importer et vérifier des données</h2>
    <p>OGIAS analyse toutes les lignes avant intégration. Un doublon ou une erreur bloque l'import ; les données du projet ne changent pas pendant l'aperçu.</p></div>
    <div class="boite-corps">
      <div class="champs"><label>Nature des données</label><select id="i-nature">${types.map(([v,l]) => `<option value="${v}">${l}</option>`).join("")}</select>
      <label>Fichier source</label><input type="file" id="i-f" accept=".xlsx,.xlsm,.ods,.csv,.txt,.scy">
      <label for="i-profil">Profil de colonnes</label><span class="i-profil-ligne"><select id="i-profil"><option value="">Reconnaissance automatique</option></select>
       <button type="button" id="i-profil-sup" hidden>Supprimer ce profil</button></span></div>
      <div id="i-res" style="margin-top:14px" aria-live="polite"></div>
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><span class="gauche" id="i-bilan"></span><button data-fermer>Annuler</button>
      <button class="prim" id="m-ok" disabled>Confirmer l’import</button></div>`, true);
  const select = m.querySelector("#i-nature"), file = m.querySelector("#i-f");
  const output = m.querySelector("#i-res"), errors = m.querySelector("#m-err");
  const action = m.querySelector("#m-ok"), summary = m.querySelector("#i-bilan");
  select.value = types.some(x => x[0] === natureInitiale) ? natureInitiale : "inventaire";
  let token = "";
  const reset = () => { token = ""; action.disabled = true; summary.innerHTML = ""; output.innerHTML = ""; errors.textContent = ""; };
  const dessinerLignes = lignes => lignes.map(r => {
    const id = r.donnees.repere || r.donnees.nom || "—";
    const msg = r.diagnostics.map(d => `${d.code} : ${d.message}`).join(" ; ");
    const cls = {a_creer:"b-ok", a_modifier:"b-al", deja_present:"b-n", refuse:"b-err", ligne_vide:"b-n"};
    const labels = {a_creer:"À créer", a_modifier:"À modifier", deja_present: select.value === "equipements_aller_retour" ? "Inchangé" : "Déjà présent", refuse:"Refusé", ligne_vide:"Vide"};
    const changement = r.action === "a_modifier" && r.donnees.changements ? r.donnees.changements : "";
    return `<tr><td>${r.ligne}</td><td class="mono">${esc(id)}</td>
      <td><span class="badge ${cls[r.action] || 'b-al'}">${labels[r.action] || esc(r.action)}</span></td>
      <td>${esc([changement, msg].filter(Boolean).join(" · ") || "—")}</td></tr>`;
  }).join("");
  let pageActive = 1;
  let pagesTotal = 1;
  const etatPages = () => {
    const precedent = output.querySelector("#i-prec"), suivant = output.querySelector("#i-suiv");
    if (!precedent || !suivant) return;
    precedent.disabled = pageActive <= 1;
    suivant.disabled = pageActive >= pagesTotal;
    output.querySelector("#i-page-label").textContent = `Page ${pageActive} / ${pagesTotal}`;
  };
  const changerPage = async nouvellePage => {
    if (!token || nouvellePage < 1 || nouvellePage > pagesTotal) return;
    const ancienToken = token;
    const precedent = output.querySelector("#i-prec"), suivant = output.querySelector("#i-suiv");
    precedent.disabled = true; suivant.disabled = true;
    try {
      const result = await api(`/api/inbound/lignes?jeton=${encodeURIComponent(ancienToken)}&page=${nouvellePage}`);
      if (ancienToken !== token) return;
      output.querySelector("#i-lignes").innerHTML = dessinerLignes(result.lignes_affichees);
      pageActive = result.pagination.page;
    } catch (e) { errors.textContent = e.message; }
    finally { if (ancienToken === token) etatPages(); }
  };
  // Profils d'import (V1-5-04) : libellés de colonnes propres au fichier d'un client, décrits une fois, réutilisables.
  const profilSel = m.querySelector("#i-profil"), profilSup = m.querySelector("#i-profil-sup");
  let profils = {profils: [], champs: {}};
  const chargerProfils = async (choisi = "") => {
    try { profils = await api("/api/profils-import"); } catch (_) { profils = {profils: [], champs: {}}; }
    const garde = choisi || profilSel.value;          // un profil déjà choisi n'est pas perdu par un rechargement de la liste
    const propres = profils.profils.filter(p => p.nature === select.value);
    profilSel.innerHTML = '<option value="">Reconnaissance automatique</option>' + propres.map(p => `<option value="${esc(p.ident)}">${esc(p.nom)}</option>`).join("");
    profilSel.value = propres.some(p => p.ident === garde) ? garde : "";
    profilSup.hidden = !profilSel.value;
  };
  let sourceReprise = reprise ? reprise.source : null;     // fichier déjà lu : on revient ici après avoir décrit ses colonnes
  chargerProfils(reprise?.profil || "").then(() => { if (sourceReprise) analyser(); });
  select.onchange = () => { reset(); chargerProfils(); };
  profilSel.onchange = () => { profilSup.hidden = !profilSel.value; if (file.files.length || sourceReprise) analyser(); };
  profilSup.onclick = () => confirmer("Supprimer ce profil ?", "Les fichiers déjà importés ne changent pas ; ce profil ne sera plus proposé.", "Supprimer", async () => {
    try { await api("/api/profils-import/action", {action: "supprimer", ident: profilSel.value}); toast("Profil supprimé."); await chargerProfils(); if (file.files.length || sourceReprise) analyser(); }
    catch (e) { toast(e.message, true); } });
  const analyser = async () => {
    reset();
    if (!file.files.length && !sourceReprise) return;
    output.innerHTML = '<div class="vide">Analyse et validation du fichier…</div>';
    try {
      const source = file.files.length ? await lireFichier(file) : sourceReprise;
      const report = await api("/api/inbound/apercu", {...source, nature: select.value, ...(profilSel.value ? {profil: profilSel.value} : {})});
      token = report.jeton;
      const stats = report.statistiques;
      pageActive = report.pagination.page;
      pagesTotal = report.pagination.pages;
      summary.textContent = `${stats.total} lignes · ${stats.erreurs} erreur(s) · ${stats.avertissements} avertissement(s)`;
      const obsoletes = report.obsoletes || [];
      const blocObsoletes = obsoletes.length ? `<div class="import-obsoletes"><h3>Absents du fichier (${obsoletes.length})</h3>
        <p class="aide">Ces équipements de l'ouvrage ne figurent plus dans le fichier. Ils sont gardés, sauf si vous choisissez de les supprimer.</p>
        <table><thead><tr><th>Repère</th><th>Désignation</th><th>Action</th></tr></thead><tbody>${obsoletes.map(o => `<tr><td class="mono">${esc(o.repere)}</td><td>${esc(o.libelle || "—")}</td>
          <td>${o.protege ? `<span class="badge b-n" title="${esc(o.motif)}">Gardé · adresses validées</span>` : `<select data-obsolete="${esc(o.ident)}" aria-label="Action pour ${esc(o.repere)}"><option value="garder">Garder</option><option value="supprimer">Supprimer</option></select>`}</td></tr>`).join("")}</tbody></table></div>` : "";
      output.innerHTML = `<div class="note">${esc(report.fichier.split(/[\\/]/).pop())} · Feuille : ${esc(report.feuille)} · ${stats.a_creer} à créer${stats.a_modifier ? ` · ${stats.a_modifier} à modifier` : ""} · ${stats.deja_present} inchangées · ${stats.refuse} refusées${obsoletes.length ? ` · ${obsoletes.length} absent(s) du fichier` : ""}.</div>
        ${report.diagnostics_globaux.map(d => `<div class="note">${esc(d.gravite)} : ${esc(d.message)}</div>`).join("")}
        <div style="max-height:340px;overflow:auto"><table><thead><tr><th>Ligne</th><th>Identifiant</th><th>État</th><th>Diagnostic</th></tr></thead>
        <tbody id="i-lignes">${dessinerLignes(report.lignes_affichees)}</tbody></table></div>
        ${pagesTotal > 1 ? `<div class="ligne-actions" style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:10px">
          <button type="button" id="i-prec">← Précédent</button>
          <span id="i-page-label" aria-live="polite">Page ${pageActive} / ${pagesTotal}</span>
          <button type="button" id="i-suiv">Suivant →</button></div>` : ""}
        ${blocObsoletes}
        ${stats.erreurs ? '<div class="note note-erreur">Import bloqué : corrigez les erreurs dans le fichier puis relancez l’analyse.</div>' : ""}`;
      if (pagesTotal > 1) {
        output.querySelector("#i-prec").onclick = () => changerPage(pageActive - 1);
        output.querySelector("#i-suiv").onclick = () => changerPage(pageActive + 1);
        etatPages();
      }
      const libelleAction = () => {
        const sup = output.querySelectorAll('[data-obsolete]').length ? [...output.querySelectorAll('[data-obsolete]')].filter(s => s.value === "supprimer").length : 0;
        const parts = [stats.a_creer ? `${stats.a_creer} ajout(s)` : "", stats.a_modifier ? `${stats.a_modifier} modification(s)` : "", sup ? `${sup} suppression(s)` : ""].filter(Boolean);
        action.disabled = !report.integrable || !parts.length;
        action.textContent = !report.integrable ? "Import indisponible" : parts.length ? `Confirmer : ${parts.join(", ")}` : "Rien à appliquer";
      };
      output.querySelectorAll('[data-obsolete]').forEach(s => s.onchange = libelleAction);
      libelleAction();
    } catch (e) {
      token = ""; output.innerHTML = ""; errors.textContent = e.message;
      if (/olonne/i.test(e.message) && (file.files.length || sourceReprise)) {
        output.innerHTML = `<div class="note">Les colonnes de ce fichier ne sont pas reconnues. Décrivez-les une fois : ce profil servira aux fichiers de même forme.
          <div class="boutons-ligne"><button type="button" id="i-decrire">Décrire les colonnes de ce fichier…</button></div></div>`;
        output.querySelector("#i-decrire").onclick = async () => {
          try {
            const src = file.files.length ? await lireFichier(file) : sourceReprise, nature = select.value;
            decrireColonnes(src, nature, profils.champs[nature] || [], ident => modaleImport(nature, {source: src, profil: ident}), () => modaleImport(nature, {source: src}));
          } catch (err) { errors.textContent = err.message; }
        };
      }
    }
  };
  file.onchange = () => { sourceReprise = null; analyser(); };
  action.onclick = async () => {
    if (!token) return;
    action.disabled = true;
    try {
      const suppressions = [...output.querySelectorAll('[data-obsolete]')].filter(s => s.value === "supprimer").map(s => s.dataset.obsolete);
      const result = await api("/api/inbound/appliquer", {jeton:token, confirmer:true, suppressions});
      token = "";
      fermerModale();
      toast(result.nature === "equipements_aller_retour"
        ? `Liste appliquée : ${result.crees} ajout(s), ${result.modifies} modification(s), ${result.supprimes} suppression(s). Copie de sécurité faite avant l'import.`
        : `${result.crees} donnée(s) intégrée(s).`);
      E.sel = {nature:"ouvrage", valeur:""};
      await recharger();
    } catch (e) { token = ""; errors.textContent = e.message + " Relancez l’analyse du fichier."; }
  };
}

/* ------------------------------------------------------------------ référentiel */
/* ------------------------------------------------------------------ référentiel : un seul cycle publié → brouillon → publication
   Maquette validée le 9 novembre 2026 : consultation en lecture seule de la révision publiée ; toute modification
   dans un brouillon (écran, éditeur des modèles ou classeur Excel) ; contrôle, comparaison, publication motivée. */
const ONGLETS_REF = [["es", "E/S physiques"], ["fonct", "Informations fonctionnelles"], ["regles", "Règles"],
                     ["modeles", "Modèles et lignes"], ["usage", "Utilisation"], ["audit", "Contrôle de conception"]];
const PRESENCES_REF = ["Obligatoire", "Par défaut", "Option", "Règle"], TYPES_LOGIQUES_REF = ["BOOL", "EBOOL", "INT", "DINT", "REAL"];
const CHAMPS_SIGNAL_REF = ["information", "type_logique", "unite", "es", "alarme", "presence", "option", "statut", "remarque", "organe",
                           "source", "logique", "suffixe_es", "libelle_court", "unites_possibles"];
const presenceBadge = p => `<span class="badge ${p === "Règle" ? "b-al" : p === "Obligatoire" ? "b-ok" : "b-n"}">${esc(p)}</span>`;
function bandeauReferentiel() {
  const c = E.cycle, b = c.brouillon, enBrouillon = E.ref.source === "brouillon";
  const compteurs = [[c.compteurs.types,'types'],[c.compteurs.signaux,'signaux'],[c.compteurs.regles,'règles'],[c.compteurs.modeles,'modèles']].filter(([n])=>n>0).map(([n,nom])=>`${n} ${nom}`).join(' · ');
  if (enBrouillon) return `<section class="bandeau-ref brouillon"><div class="txt"><div class="ligne"><h1>Brouillon du référentiel${nomReferentielBandeau()}</h1>
      <span class="pilule al">Brouillon · basé sur R${String(b.base_revision).padStart(4, "0")}${b.restauration_de ? " · reprise de R" + String(b.restauration_de).padStart(4, "0") : ""}</span>
      ${b.etat === "validé" ? '<span class="pilule ok">validé, prêt à publier</span>' : ""}</div>
      ${E.ref.nb_modifications?`<div class="sous">${E.ref.nb_modifications} modification(s) depuis la révision publiée</div>`:''}
      ${b.perime ? '<p class="c-err">La révision publiée a changé : recréez le brouillon avant de publier.</p>' : ""}${barreReferentiels()}</div>
    <div class="actions"><button id="rf-voir-pub">Voir la révision publiée</button>
      <details class="v31-actions-more"><summary>Autres actions</summary><div class="v31-actions-menu"><button id="rf-exp-b">Exporter pour modifier (Excel)</button><button id="rf-imp">Importer le fichier modifié</button><button class="danger" id="rf-abandon">Supprimer le brouillon</button></div></details>
      <button class="prim" id="rf-pub">Contrôler et publier</button></div></section>`;
  return `<section class="bandeau-ref"><div class="txt"><div class="ligne"><h1>Référentiel métier${nomReferentielBandeau()}</h1>
      <span class="pilule ok">${c.revision ? "Révision R" + String(c.revision).padStart(4, "0") + " publiée" : "Référentiel livré"}</span>
      <span tabindex="0" role="img" aria-label="Informations sur la révision" title="${esc((c.publie_le?c.publie_le+' · ':'')+'Empreinte : '+c.empreinte+' · Toute modification passe par un brouillon.')}">${V31.icon('info',16)}</span></div>
      ${compteurs?`<div class="sous">${compteurs}</div>`:''}${c.incoherence ? `<p class="c-err">${esc(c.incoherence)}</p>` : ""}${barreReferentiels()}</div>
    <div class="actions"><button id="rf-hist">Historique des révisions</button><button id="rf-exp">Exporter pour modifier (Excel)</button>
      ${b ? "" : '<button id="rf-imp">Importer le fichier modifié</button>'}
      ${!b && (c.brouillons_supprimes || []).length ? '<button id="rf-recuperer">Récupérer un brouillon supprimé</button>' : ""}
      ${b ? '<button class="prim" id="rf-ouvrir-b">Reprendre le brouillon en cours</button>' : '<button class="prim" id="rf-creer">Modifier : créer un brouillon</button>'}</div></section>`;
}
async function vueReferentiel() {
  Coque.ruban(null);   // lot 5f : boutons du rendu précédent retirés du ruban
  if (E.refEcran === "publication" && E.cycle.brouillon) return vuePublicationReferentiel();
  if (E.refEcran === "historique") return vueHistoriqueReferentiel();
  if (["lexique", "dictionnaire_es", "correspondances"].includes(E.refObjet)) return vueCodesReferentiel();
  if (E.refObjet === "gammes") return vuePolitiqueMateriel();          // lot 5 : politique de sélection des matériels
  const r = E.ref, ed = r.source === "brouillon", q = (E.refQ || "").toLowerCase();
  const t = r.types.find(x => x.code === E.refType);
  const onglet = E.refOnglet || "fonct";
  const types = r.types.filter(x => !q || (x.code + " " + x.designation + " " + x.es.concat(x.fonctionnelles).map(s => s.code + " " + s.information).join(" ")).toLowerCase().includes(q))
                       .filter(x => !E.refFiltre || (E.refFiltre === "audit" ? x.audit.length : x.modifie));
  $("#vue").innerHTML = `${bandeauReferentiel()}${navigationObjetsReferentiel()}<div class="ref-corps">
    <aside class="ref-types"><div class="ref-types-tete"><label for="rf-q">Types d'équipement</label>
      <input id="rf-q" type="search" placeholder="Rechercher un type, un signal…" value="${esc(E.refQ || "")}">
      <div class="puces"><button class="${!E.refFiltre ? "on" : ""}" data-f="">Tous ${r.types.length}</button>
        <button class="${E.refFiltre === "audit" ? "on" : ""}" data-f="audit">À arbitrer ${r.types.filter(x => x.audit.length).length}</button>
        ${ed ? `<button class="${E.refFiltre === "modif" ? "on" : ""}" data-f="modif">Modifiés ${r.types.filter(x => x.modifie).length}</button>` : ""}</div></div>
      ${types.map(x => `<button type="button" class="ref-type${x.code === E.refType ? " sel" : ""}" data-t="${esc(x.code)}" title="${esc(x.code + " — " + (x.designation || "sans désignation"))}"><span class="tag">${esc(x.code)}</span>
        <span class="nom">${esc(x.designation || "sans désignation")}</span>${x.modifie ? '<span class="badge b-al" title="modifié dans le brouillon">modifié</span>' : ""}
        ${x.audit.length ? '<span class="pt-etat pt-al" title="point de conception à arbitrer"></span>' : ""}<span class="nb">${x.modeles.length}</span></button>`).join("")}
      ${types.length ? "" : '<div class="vide-bloc">Aucun type pour ce filtre.</div>'}</aside>
    <main class="ref-detail">${t ? detailTypeReferentiel(t, onglet, ed) : '<div class="vide-bloc">Référentiel vide.</div>'}</main></div>`;
  brancherReferentiel(t, ed);
}
function detailTypeReferentiel(t, onglet, ed) {
  const nbF = t.fonctionnelles.filter(s => s.famille !== "ES").length;
  const tete = `<div class="bloc ref-type-tete"><div><small>Type ${esc(t.code)} · ${esc(t.domaine || t.categorie || "")}</small><h2>${esc(t.designation)}</h2>
      <div class="sous">Options : ${t.options.length ? t.options.map(esc).join(" · ") : "aucune"}${ed ? ' · <button class="lien" id="rf-type-mod">Modifier le type</button>' : ""}
      ${ed&&t.archivable?`<button class="lien" id="rf-type-archive">${t.archive?'Réactiver le type':'Archiver le type'}</button>`:''}${t.archive?'<span class="badge b-n">Type de modèles archivé</span>':''}</div></div>
    <div class="compteurs-ref"><span><b>${t.es.length}</b> E/S physiques</span><span><b>${nbF}</b> informations</span><span><b>${t.regles.length}</b> règles</span><span><b>${t.modeles.length}</b> modèles</span></div></div>
    <nav class="onglets-ref" aria-label="Vues du type">${ONGLETS_REF.map(([k, n]) => `<button type="button" data-o="${k}" class="${k === onglet ? "on" : ""}">${n}${k === "audit" && t.audit.length ? ` <span class="badge b-al">${t.audit.length}</span>` : ""}</button>`).join("")}</nav>`;
  const marque = s => s.modifie ? ' class="modifie"' : "";
  const actionSig = s => ed ? `<td class="act"><button class="lien rf-sig" data-id="${esc(s.id)}">Détails…</button><button class="lien danger rf-sig-sup" data-id="${esc(s.id)}">Supprimer</button></td>` : "";
  let corps = "";
  // Lot O8 : dans le brouillon, les cellules courantes se modifient en place (enregistrement à la sortie de la cellule,
  // « Annuler la dernière modification »), une ligne d'ajout en bas du tableau, un filtre des lignes.
  const choixRef = (s, champ, liste, vide) => { const v = s[champ] || "", l = [...new Set([...(vide ? [""] : []), ...liste, ...(v ? [v] : [])])];
    return `<select class="rf-cell" data-sig="${esc(s.id)}" data-champ="${champ}" aria-label="${esc(champ)} ${esc(s.id)}">${l.map(x => `<option value="${esc(x)}" ${x === v ? "selected" : ""}>${esc(x || "—")}</option>`).join("")}</select>`; };
  const texteRef = (s, champ, large) => large
    ? `<textarea class="rf-cell" rows="2" data-sig="${esc(s.id)}" data-champ="${champ}" aria-label="${esc(champ)} ${esc(s.id)}">${esc(s[champ] || "")}</textarea>`
    : `<input class="rf-cell" data-sig="${esc(s.id)}" data-champ="${champ}" value="${esc(s[champ] || "")}" aria-label="${esc(champ)} ${esc(s.id)}">`;
  const presence = s => ed ? choixRef(s, "presence", PRESENCES_REF) : `${presenceBadge(s.presence)}${s.option ? ` <small>${esc(s.option)}</small>` : ""}`;
  const option = s => ed ? ` ${choixRef(s, "option", t.options, true)}` : "";
  const filtreLignes = `<div class="bloc-tete rf-outils-table"><input type="search" class="rf-filtre-lignes" value="${esc(E.refFiltreLignes || "")}" placeholder="Filtrer les lignes…" aria-label="Filtrer les lignes du tableau">
      ${ed ? `<span class="aide">Cliquez dans une cellule pour la modifier ; elle est enregistrée dans le brouillon en la quittant.</span>
      <button type="button" id="rf-annuler" ${(E.refAnnuler || []).length ? "" : "disabled"}>Annuler la dernière modification</button>` : ""}</div>`;
  const ajoutLigne = familles => ed ? `<tfoot><tr class="rf-nouvelle"><td>${familles.length > 1 ? `<select id="rf-n-fam" aria-label="Famille du nouveau signal">${familles.map(f => `<option>${f}</option>`).join("")}</select>` : `<span class="mono">${familles[0]}_</span>`}
      <input id="rf-n-code" class="mono rf-court" placeholder="CODE" maxlength="20" aria-label="Code du nouveau signal"></td>
      <td colspan="${onglet === "es" ? 2 : 3}"><input id="rf-n-info" placeholder="Information (ex. Défaut d'alimentation)" aria-label="Information du nouveau signal"></td>
      <td colspan="${onglet === "es" ? 3 : 2}">${onglet === "es" ? `<select id="rf-n-es" aria-label="Nature de la nouvelle E/S">${["ET", "ST", "EA", "SA"].map(x => `<option>${x}</option>`).join("")}</select>` : ""}
      <button type="button" class="prim" id="rf-n-ok">+ Ajouter la ligne</button></td><td></td></tr></tfoot>` : "";
  if (onglet === "es") corps = `<div class="bloc">${filtreLignes}<table data-o-tableau class="rf-table${ed ? " rf-editable" : ""}"><thead><tr><th>Identifiant</th><th>Nature</th><th>Information</th><th>Présence</th><th>Type</th><th>Paramètres d'installation</th>${ed ? "<th></th>" : ""}</tr></thead><tbody>
      ${t.es.map(s => `<tr${marque(s)}><td class="mono">${esc(s.id)}</td><td><span class="tag p-${esc(s.es)}">${esc(s.es)}</span></td><td>${ed ? texteRef(s, "information") : esc(s.information)}${s.famille !== "ES" ? ` <span class="aide">· contact câblé porté par ${esc(s.famille)}_${esc(s.code)}</span>` : ""}</td>
        <td>${presence(s)}${option(s)}</td><td>${ed ? choixRef(s, "type_logique", TYPES_LOGIQUES_REF) : esc(s.type_logique)}</td><td class="aide">dans la fiche de l'équipement</td>${actionSig(s)}</tr>`).join("") || '<tr><td colspan="7" class="vide">Aucune E/S physique déclarée pour ce type.</td></tr>'}</tbody>${ajoutLigne(["ES"])}</table>
      ${ed ? '<div class="pied-bloc"><button id="rf-add-es">Ajout détaillé…</button></div>' : ""}</div>`;
  if (onglet === "fonct") corps = `<div class="bloc">${filtreLignes}<table data-o-tableau class="rf-table${ed ? " rf-editable" : ""}"><thead><tr><th>Information</th><th>Famille</th><th>Libellé</th><th>Présence</th><th>Source</th><th>Logique à programmer</th>${ed ? "<th></th>" : ""}</tr></thead><tbody>
      ${t.fonctionnelles.filter(s => s.famille !== "ES").map(s => `<tr${marque(s)}><td class="mono">${esc(s.famille)}_${esc(s.code)}</td><td><span class="role">${esc(s.famille)}</span></td><td>${ed ? texteRef(s, "information") : esc(s.information)}${s.alarme ? ' <span class="tag">alarme</span>' : ""}</td>
        <td>${presence(s)}${option(s)}</td><td class="mono">${esc(s.source || (s.es && s.es !== "Interne" ? "câblée (" + s.es + ")" : "—"))}</td><td class="justif">${ed ? texteRef(s, "logique", true) : esc(s.logique || "")}</td>${actionSig(s)}</tr>`).join("")}</tbody>${ajoutLigne(["TS", "TM", "TC", "TR", "RTR", "CP"])}</table>
      ${ed ? '<div class="pied-bloc"><button id="rf-add-f">Ajout détaillé…</button></div>' : ""}</div>`;
  if (onglet === "regles") corps = `${t.regles.map(g => `<div class="bloc regle${g.modifie ? " modifie" : ""}"><div class="ligne"><b class="mono">${esc(g.id)}</b><span>${esc(g.libelle || "")}</span>
      <span class="badge ${g.mode === "auto" ? "b-ok" : "b-al"}">${g.mode === "auto" ? "automatique" : "proposition, à décider par équipement"}</span>
      ${ed && g.type !== "*" ? `<span class="droite"><button class="lien rf-reg" data-id="${esc(g.id)}">Modifier</button><button class="lien danger rf-reg-sup" data-id="${esc(g.id)}">Supprimer</button></span>` : ""}</div>
      <div class="aide">Si <span class="mono">${esc((g.si || []).join(" + "))}</span> → propose <span class="mono">${esc((g.propose || []).join(", "))}</span>${g.type === "*" ? " · règle commune à tous les types" : ""}</div>
      <div>${esc(g.logique || "")}</div></div>`).join("") || '<div class="vide-bloc">Aucune règle pour ce type.</div>'}
      ${ed ? '<div class="pied-bloc"><button id="rf-add-r">+ Ajouter une règle</button></div>' : ""}
      <p class="aide">Une règle décrit ce que l'automaticien doit programmer ; elle n'est jamais exécutée depuis Excel. Un nouvel algorithme se développe et se teste dans OGIAS.</p>`;
  if (onglet === "modeles") corps = `${t.modeles.map(m => `<div class="bloc"><div class="bloc-tete"><h3>${esc(m.nom)}</h3><span class="badge ${m.statut === "validé" ? "b-ok" : "b-al"}">${esc(m.statut)}</span>
        <span class="aide">${m.lignes.length} ligne(s) de supervision${m.signaux_propres ? " · signaux propres au modèle" : " · signaux du type"}</span>
        ${ed ? `<div class="droite"><button class="rf-mval" data-n="${esc(m.nom)}" data-v="${m.statut === "validé" ? 0 : 1}">${m.statut === "validé" ? "Repasser à valider" : "Valider le modèle"}</button><button class="rf-ladd" data-n="${esc(m.nom)}">+ Ligne</button><button class="rf-mdup" data-n="${esc(m.nom)}">Dupliquer</button><button class="rf-marc" data-n="${esc(m.nom)}" data-a="${m.statut === "archivé" ? 0 : 1}">${m.statut === "archivé" ? "Désarchiver" : "Archiver"}</button><button class="danger rf-msup" data-n="${esc(m.nom)}">Supprimer</button></div>` : ""}</div>
      <table><tbody>${m.lignes.map(l => `<tr><td><span class="role">${esc(l.role)}</span></td><td>${esc(l.libelle)}</td><td class="mono">${esc(l.suffixe)}</td><td>${esc(l.format)}</td><td>${esc(l.unite || "")}</td>
        ${ed ? `<td class="act"><button class="lien rf-lmod" data-n="${esc(m.nom)}" data-id="${esc(l.id)}">Modifier</button><button class="lien danger rf-lsup" data-n="${esc(m.nom)}" data-id="${esc(l.id)}">Supprimer</button></td>` : ""}</tr>`).join("") || '<tr><td class="vide">Aucune ligne.</td></tr>'}</tbody></table></div>`).join("") || '<div class="vide-bloc">Aucun modèle pour ce type.</div>'}
      ${ed ? '<div class="pied-bloc"><button id="rf-madd">+ Nouveau modèle pour ce type</button></div>' : ""}`;
  if (onglet === "usage") corps = `<div class="bloc"><table data-o-tableau><thead><tr><th>Ouvrage</th><th>Équipements</th><th>Référentiel figé</th></tr></thead><tbody>
      ${t.usages.map(u => `<tr><td class="mono">${esc(u.repere)}</td><td>${u.equipements}</td><td>${esc(u.revision)}</td></tr>`).join("") || '<tr><td colspan="3" class="vide">Aucun ouvrage enregistré n\'utilise ce type.</td></tr>'}</tbody></table>
      <p class="aide" style="padding:0 14px">Un ouvrage garde son référentiel figé ; il adopte une nouvelle révision depuis sa propre fiche, sur décision.</p></div>`;
  if (onglet === "audit") corps = `<div class="bloc">${t.audit.length ? `<ul class="liste-controles">${t.audit.map(x => `<li class="${x.gravite === "Erreur" ? "c-err" : "c-al"}"><b>${esc(x.code)}</b> — ${esc(x.message)}${x.cles.length ? ` <span class="mono">${esc(x.cles.join(", "))}</span>` : ""}</li>`).join("")}</ul>`
      : '<p class="c-ok" style="padding:12px 14px">Aucun point de conception à arbitrer pour ce type.</p>'}</div>`;
  return tete + corps;
}
const actionRef = async (corps, msg) => { await agir(api("/api/referentiel/cycle/action", corps), msg); await chargerReferentiel(); vueReferentiel(); };
const editionModeles = async (corps, msg) => { await agir(api("/api/referentiel/action", corps), msg); await chargerReferentiel(); vueReferentiel(); };
function brancherReferentiel(t, ed) {
  const v = $("#vue");
  brancherNavigationReferentiel();
  brancherBarreReferentiels();
  v.querySelectorAll("[data-t]").forEach(b => b.onclick = () => { E.refType = b.dataset.t; vueReferentiel(); });
  v.querySelectorAll("[data-o]").forEach(b => b.onclick = () => { E.refOnglet = b.dataset.o; vueReferentiel(); });
  v.querySelectorAll(".puces [data-f]").forEach(b => b.onclick = () => { E.refFiltre = b.dataset.f; vueReferentiel(); });
  if ($("#rf-q")) $("#rf-q").oninput = ev => { E.refQ = ev.target.value; vueReferentiel(); $("#rf-q").focus(); $("#rf-q").setSelectionRange(99, 99); };
  const on = (id, f) => { const x = v.querySelector(id); if (x) x.onclick = f; };
  on("#rf-creer", () => { E.refSource = ""; actionRef({action: "creer_brouillon"}, "Brouillon créé : la révision publiée reste en service."); });
  on("#rf-ouvrir-b", async () => { E.refSource = ""; await chargerReferentiel(); vueReferentiel(); });
  on("#rf-voir-pub", async () => { E.refSource = "publie"; await chargerReferentiel(); vueReferentiel(); });
  on("#rf-abandon", () => confirmer("Supprimer le brouillon ?", "Le brouillon est retiré ; une copie est gardée (5 au plus) et peut être récupérée. La révision publiée n'est pas touchée.", "Supprimer le brouillon", () => actionRef({action: "abandonner"}, "Brouillon supprimé : copie gardée, récupérable.")));
  on("#rf-recuperer", () => {
    const noms = E.cycle.brouillons_supprimes || [];
    const lib = n => n.replace(/^brouillon-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2}).*$/, "supprimé le $3/$2/$1 à $4:$5:$6");
    modaleChoix("Récupérer un brouillon supprimé", "Copie", noms.map(n => [n, lib(n)]), noms[0], nom => actionRef({action: "recuperer_brouillon", nom}, "Brouillon récupéré."));
  });
  on("#rf-exp", () => telecharger("referentiel&source=publie"));
  on("#rf-exp-b", () => telecharger("referentiel&source=brouillon"));
  on("#rf-imp", modaleImportReferentiel);
  on("#rf-hist", () => { E.refEcran = "historique"; vueReferentiel(); });
  on("#rf-pub", () => { E.refEcran = "publication"; vueReferentiel(); });
  rubanReferentiel();
  filtrerLignesReferentiel();
  const fl = v.querySelector(".rf-filtre-lignes");
  if (fl) fl.oninput = () => { E.refFiltreLignes = fl.value; filtrerLignesReferentiel(); };
  if (!ed) E.refAnnuler = [];                       // la pile d'annulation ne vaut que pour le brouillon affiché
  if (!t || !ed) return;
  on("#rf-type-mod", () => modaleTypeCatalogue(t));
  on("#rf-type-archive", () => confirmer(t.archive?'Réactiver ce type ?':'Archiver ce type ?',
    'Les ouvrages existants conservent leurs données. Le changement reste dans le brouillon jusqu’à sa publication.',
    t.archive?'Réactiver':'Archiver',()=>editionModeles({action:'archiver_type',code:t.code,archive:!t.archive},'Statut du type enregistré dans le brouillon.')));
  v.querySelectorAll(".rf-sig").forEach(b => b.onclick = () => modaleSignalRef(t, [...t.es, ...t.fonctionnelles].find(s => s.id === b.dataset.id)));
  v.querySelectorAll(".rf-sig-sup").forEach(b => b.onclick = () => confirmer(`Supprimer ${b.dataset.id} ?`, "Les ouvrages existants ne sont pas modifiés ; seuls les nouveaux l'ignoreront après publication. « Annuler la dernière modification » le rétablit.", "Supprimer",
    async () => { const sig = [...t.es, ...t.fonctionnelles].find(s => s.id === b.dataset.id);
      if (await editionEnPlace({action: "editer", modification: "supprimer_signal", cible: b.dataset.id}, `${b.dataset.id} supprimé du brouillon.`))
        refEmpiler({quoi: "suppression", signal: sig}); }));
  brancherEditionEnPlace(t);
  on("#rf-add-es", () => modaleSignalRef(t, null, "ES"));
  on("#rf-add-f", () => modaleSignalRef(t, null, "TS"));
  v.querySelectorAll(".rf-reg").forEach(b => b.onclick = () => modaleRegleRef(t, t.regles.find(g => g.id === b.dataset.id)));
  v.querySelectorAll(".rf-reg-sup").forEach(b => b.onclick = () => confirmer(`Supprimer la règle ${b.dataset.id} ?`, "Les informations qu'elle proposait ne seront plus proposées aux nouveaux équipements.", "Supprimer",
    () => actionRef({action: "editer", modification: "supprimer_regle", cible: b.dataset.id}, "Règle supprimée du brouillon.")));
  on("#rf-add-r", () => modaleRegleRef(t, null));
  v.querySelectorAll(".rf-mval").forEach(b => b.onclick = () => editionModeles({action: "valider_modele", nom: b.dataset.n, valide: b.dataset.v === "1"}, "Statut du modèle modifié dans le brouillon."));
  v.querySelectorAll(".rf-msup").forEach(b => b.onclick = () => confirmer(`Supprimer le modèle « ${b.dataset.n} » ?`, "Les équipements déjà créés gardent leur copie.", "Supprimer", () => editionModeles({action: "supprimer_modele", nom: b.dataset.n}, "Modèle supprimé du brouillon.")));
  v.querySelectorAll(".rf-mdup").forEach(b => b.onclick = () => {
    const m = ouvrirModale(`<div class="boite-tete"><h2>Dupliquer « ${esc(b.dataset.n)} »</h2><p>La copie reçoit de nouvelles lignes et repasse « à valider » ; l'original n'est pas modifié.</p></div>
      <div class="boite-corps"><label>Nom du nouveau modèle</label><input id="m-nom" value="${esc(b.dataset.n)} (copie)"><div class="erreur-form" id="m-err"></div></div>
      <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Dupliquer</button></div>`);
    m.querySelector("#m-ok").onclick = async () => {
      try { await api("/api/referentiel/action", {action: "dupliquer_modele", nom: b.dataset.n, nouveau_nom: m.querySelector("#m-nom").value}); fermerModale(); toast("Modèle dupliqué dans le brouillon."); await chargerReferentiel(); vueReferentiel(); }
      catch (e) { m.querySelector("#m-err").textContent = e.message; }
    };
  });
  v.querySelectorAll(".rf-marc").forEach(b => b.onclick = () => editionModeles({action: "archiver_modele", nom: b.dataset.n, archive: b.dataset.a === "1"},
    b.dataset.a === "1" ? "Modèle archivé : plus proposé aux nouveaux équipements." : "Modèle désarchivé (à valider)."));
  const modele = n => t.modeles.find(m => m.nom === n);
  v.querySelectorAll(".rf-ladd").forEach(b => b.onclick = () => modaleLigne(E.ref.roles, E.ref.formats, null, "", champs => editionModeles({action: "ajouter_ligne", nom: b.dataset.n, champs}, "Ligne ajoutée au brouillon.")));
  v.querySelectorAll(".rf-lmod").forEach(b => b.onclick = () => { const l = modele(b.dataset.n).lignes.find(x => x.id === b.dataset.id);
    modaleLigne(E.ref.roles, E.ref.formats, l, "", champs => editionModeles({action: "modifier_ligne", nom: b.dataset.n, id: l.id, champs}, "Ligne modifiée dans le brouillon.")); });
  v.querySelectorAll(".rf-lsup").forEach(b => b.onclick = () => editionModeles({action: "supprimer_lignes", nom: b.dataset.n, ids: [b.dataset.id]}, "Ligne supprimée du brouillon."));
  on("#rf-madd", () => modaleSaisie(`Nouveau modèle pour ${t.code}`, "Nom du modèle", "", nom => editionModeles({action: "creer_modele", type: t.code, nom, depuis_catalogue: true}, "Modèle créé dans le brouillon.")));
}
/* Lot O8 : édition en place du référentiel (brouillon). Chaque cellule s'enregistre dans le brouillon en la quittant
   (même modification « editer » que la fenêtre « Détails… »), l'ancienne valeur rejoint la pile d'annulation ; le
   focus et le défilement sont rendus après le nouveau rendu. Rien n'est publié : la publication reste motivée. */
function refEmpiler(x) { (E.refAnnuler = E.refAnnuler || []).push(x); if (E.refAnnuler.length > 100) E.refAnnuler.shift(); }
function filtrerLignesReferentiel() {
  const q = (E.refFiltreLignes || "").trim().toLowerCase();
  document.querySelectorAll("#vue .rf-table tbody tr").forEach(tr => {
    const texte = (tr.textContent + " " + [...tr.querySelectorAll("input,textarea,select")].map(x => x.value).join(" ")).toLowerCase();
    tr.hidden = !!q && !texte.includes(q);
  });
}
async function editionEnPlace(corps, message) {
  const a = document.activeElement, cle = a && a.dataset && a.dataset.sig ? [a.dataset.sig, a.dataset.champ] : a && a.id ? ["#", a.id] : null;
  const defile = window.scrollY;
  try { await api("/api/referentiel/cycle/action", corps); }
  catch (e) { toast(e.message, true); await chargerReferentiel(); vueReferentiel(); return false; }
  await chargerReferentiel(); vueReferentiel(); window.scrollTo(0, defile);
  const x = !cle ? null : cle[0] === "#" ? document.getElementById(cle[1]) : document.querySelector(`#vue [data-sig="${CSS.escape(cle[0])}"][data-champ="${cle[1]}"]`);
  if (x) x.focus();
  if (message) toast(message);
  return true;
}
function brancherEditionEnPlace(t) {
  const v = $("#vue");
  v.querySelectorAll(".rf-cell").forEach(x => {
    const avant = x.value;
    x.onchange = async () => {
      const champs = {[x.dataset.champ]: x.value};
      if (await editionEnPlace({action: "editer", modification: "modifier_signal", cible: x.dataset.sig, champs}))
        refEmpiler({quoi: "modification", cible: x.dataset.sig, champ: x.dataset.champ, valeur: avant});
    };
    x.onkeydown = ev => { if (ev.key === "Escape") { x.value = avant; x.blur(); }
      if (ev.key === "Enter" && x.tagName === "INPUT") x.blur(); };
  });
  const ajouter = async () => {
    const code = (v.querySelector("#rf-n-code").value || "").trim().toUpperCase(), information = (v.querySelector("#rf-n-info").value || "").trim();
    if (!code) { toast("Indiquez le code du nouveau signal (ex. DEFALIM).", true); v.querySelector("#rf-n-code").focus(); return; }
    const famille = v.querySelector("#rf-n-fam")?.value || "ES";
    const champs = {type: t.code, famille, code, information, ...(famille === "ES" ? {es: v.querySelector("#rf-n-es").value} : {es: "Interne"})};
    if (await editionEnPlace({action: "editer", modification: "ajouter_signal", champs}, `${t.code}.${famille}_${code} ajouté au brouillon.`)) {
      refEmpiler({quoi: "ajout", cible: `${t.code}.${famille}_${code}`});
      $("#rf-n-code")?.focus();
    }
  };
  if (v.querySelector("#rf-n-ok")) {
    v.querySelector("#rf-n-ok").onclick = ajouter;
    ["#rf-n-code", "#rf-n-info"].forEach(id => v.querySelector(id).onkeydown = ev => { if (ev.key === "Enter") ajouter(); });
  }
  const annuler = v.querySelector("#rf-annuler");
  if (annuler) annuler.onclick = async () => {
    const x = (E.refAnnuler || []).pop(); if (!x) return;
    const corps = x.quoi === "modification" ? {action: "editer", modification: "modifier_signal", cible: x.cible, champs: {[x.champ]: x.valeur}}
      : x.quoi === "ajout" ? {action: "editer", modification: "supprimer_signal", cible: x.cible}
      : {action: "editer", modification: "ajouter_signal", champs: {type: x.signal.type, famille: x.signal.famille, code: x.signal.code,
          ...Object.fromEntries(CHAMPS_SIGNAL_REF.filter(k => x.signal[k] !== undefined).map(k => [k, x.signal[k]]))}};
    if (!await editionEnPlace(corps, "Dernière modification annulée.")) E.refAnnuler.push(x);
  };
}
function modaleSignalRef(t, s, famille) {
  const nouveau = !s, opt = t.options;
  const sel = (id, val, liste) => `<select id="${id}">${liste.map(x => `<option ${x === val ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${nouveau ? "Nouveau signal pour " + esc(t.code) : "Modifier " + esc(s.id)}</h2>
    <p>Modification du brouillon seulement. Les identifiants ne se renomment pas : supprimez puis recréez.</p></div>
    <div class="boite-corps"><div class="champs">
      ${nouveau ? `<label>Famille</label>${sel("s-fam", famille, ["ES", "TS", "TM", "TC", "TR", "RTR", "CP"])}<label>Code</label><input id="s-code" style="text-transform:uppercase" placeholder="ex. DEFIMP">` : ""}
      <label>Information</label><input id="s-info" value="${esc(s ? s.information : "")}">
      <label>Nature E/S</label>${sel("s-es", s ? s.es : (famille === "ES" ? "ET" : "Interne"), ["ET", "ST", "EA", "SA", "Interne"])}
      <label>Type logique</label>${sel("s-tl", s ? s.type_logique : "BOOL", ["BOOL", "EBOOL", "INT", "DINT", "REAL"])}
      <label>Présence</label>${sel("s-pres", s ? s.presence : "Option", ["Obligatoire", "Par défaut", "Option", "Règle"])}
      <label>Option</label><select id="s-opt"><option value="">—</option>${opt.map(o => `<option ${s && s.option === o ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>
      <label>Alarme</label><label style="text-align:left"><input type="checkbox" id="s-al" ${s && s.alarme ? "checked" : ""}> alarme</label>
      <label>Source physique</label><input id="s-src" value="${esc(s ? s.source : "")}" placeholder="ex. ES_FDC_OUV">
      <label>Logique à programmer</label><textarea id="s-log" rows="3">${esc(s ? s.logique : "")}</textarea>
    </div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">${nouveau ? "Ajouter au brouillon" : "Enregistrer dans le brouillon"}</button></div>`);
  const q = x => m.querySelector(x);
  q("#m-ok").onclick = async () => {
    const champs = {information: q("#s-info").value, es: q("#s-es").value, type_logique: q("#s-tl").value, presence: q("#s-pres").value,
                    option: q("#s-opt").value, alarme: q("#s-al").checked, source: q("#s-src").value, logique: q("#s-log").value};
    try {
      await api("/api/referentiel/cycle/action", nouveau ? {action: "editer", modification: "ajouter_signal", champs: {...champs, type: t.code, famille: q("#s-fam").value, code: q("#s-code").value}}
                                                       : {action: "editer", modification: "modifier_signal", cible: s.id, champs});
      fermerModale(); toast(nouveau ? "Signal ajouté au brouillon." : "Signal modifié dans le brouillon."); await chargerReferentiel(); vueReferentiel();
    } catch (e) { q("#m-err").textContent = e.message; }
  };
}
function modaleRegleRef(t, g) {
  const nouveau = !g;
  const m = ouvrirModale(`<div class="boite-tete"><h2>${nouveau ? "Nouvelle règle pour " + esc(t.code) : "Modifier la règle " + esc(g.id)}</h2>
    <p>Une règle « proposition » fait proposer des informations que l'automaticien retient ou écarte, équipement par équipement.</p></div>
    <div class="boite-corps"><div class="champs">
      ${nouveau ? `<label>Identifiant</label><input id="g-id" value="${esc(t.code)}-" style="text-transform:uppercase">` : ""}
      <label>Libellé</label><input id="g-lib" value="${esc(g ? g.libelle : "")}">
      <label>Si (toutes présentes, séparées par ;)</label><input id="g-si" value="${esc(g ? (g.si || []).join("; ") : "")}" placeholder="ES_FDC_OUV; ES_FDC_FER">
      <label>Propose (séparées par ;)</label><input id="g-pr" value="${esc(g ? (g.propose || []).join("; ") : "")}" placeholder="TS_DISC">
      <label>Mode</label><select id="g-mode"><option value="proposition" ${!g || g.mode !== "auto" ? "selected" : ""}>proposition (à décider)</option><option value="auto" ${g && g.mode === "auto" ? "selected" : ""}>automatique</option></select>
      <label>Logique à programmer</label><textarea id="g-log" rows="4">${esc(g ? g.logique : "")}</textarea>
    </div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Enregistrer dans le brouillon</button></div>`);
  const q = x => m.querySelector(x);
  q("#m-ok").onclick = async () => {
    const champs = {libelle: q("#g-lib").value, si: q("#g-si").value, propose: q("#g-pr").value, mode: q("#g-mode").value, logique: q("#g-log").value};
    try {
      await api("/api/referentiel/cycle/action", nouveau ? {action: "editer", modification: "ajouter_regle", champs: {...champs, id: q("#g-id").value, type: t.code}}
                                                       : {action: "editer", modification: "modifier_regle", cible: g.id, champs});
      fermerModale(); toast("Règle enregistrée dans le brouillon."); await chargerReferentiel(); vueReferentiel();
    } catch (e) { q("#m-err").textContent = e.message; }
  };
}
function modaleTypeCatalogue(t) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Modifier le type ${esc(t.code)}</h2></div>
    <div class="boite-corps"><div class="champs"><label>Désignation</label><input id="ty-des" value="${esc(t.designation)}">
      <label>Domaine</label><input id="ty-dom" value="${esc(t.domaine || "")}">
      <label>Options (séparées par ;)</label><input id="ty-opt" value="${esc(t.options.join("; "))}"></div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Enregistrer dans le brouillon</button></div>`);
  const q = x => m.querySelector(x);
  q("#m-ok").onclick = async () => {
    try { await api("/api/referentiel/cycle/action", {action: "editer", modification: "modifier_type", cible: t.code, champs: {designation: q("#ty-des").value, domaine: q("#ty-dom").value, options: q("#ty-opt").value}});
      fermerModale(); toast("Type modifié dans le brouillon."); await chargerReferentiel(); vueReferentiel(); }
    catch (e) { q("#m-err").textContent = e.message; }
  };
}
const ACTION_DIFF = {ajout: ["b-ok", "ajout"], suppression: ["b-err", "suppression"], modification: ["b-n", "modification"], ordre: ["b-n", "ordre"]};
const champsDiff = d => Object.entries(d.champs || {}).map(([c, [a, b]]) => `<div><small>${esc(c)}</small> <s>${esc(JSON.stringify(a))}</s> → <b>${esc(JSON.stringify(b))}</b></div>`).join("");
function tableDifferences(diffs) {
  return diffs.length ? `<table data-o-tableau><thead><tr><th>Changement</th><th>Élément</th><th>Détail</th><th>Conséquence</th></tr></thead><tbody>${diffs.map(d => `<tr>
    <td><span class="badge ${(ACTION_DIFF[d.action] || ["b-n"])[0]}">${esc(d.action)}</span></td><td><small>${esc(d.objet)}</small><br><span class="mono">${esc(d.id)}</span></td>
    <td>${champsDiff(d)}</td><td class="justif">${esc(d.consequence || "")}</td></tr>`).join("")}</tbody></table>` : '<div class="vide-bloc">Aucune différence.</div>';
}
/* Lot 5f : commandes du bandeau au ruban. Révision publiée : Révision (créer ou reprendre le brouillon, récupérer)
   et Consultation (historique, export) ; brouillon : Brouillon (contrôler et publier, voir la révision publiée,
   importer, exporter, supprimer), commandes jusqu'ici cachées sous « Autres actions ». */
function rubanReferentiel() {
  const id = x => document.getElementById(x);
  const groupes = E.ref.source === "brouillon"
    ? [{nom: "Brouillon", commandes: [{el: id("rf-pub"), icone: "valider", grand: true}, {el: id("rf-voir-pub"), icone: "referentiel", grand: true},
        {el: id("rf-exp-b"), icone: "importer", libelle: "Exporter pour modifier (Excel)"}, {el: id("rf-imp"), icone: "importer", libelle: "Importer le fichier modifié"},
        {el: id("rf-abandon"), icone: "supprimer", libelle: "Supprimer le brouillon"}]}]
    : [{nom: "Révision", commandes: [{el: id("rf-creer"), icone: "modifier", grand: true, libelle: "Modifier (brouillon)"}, {el: id("rf-ouvrir-b"), icone: "modifier", grand: true, libelle: "Reprendre le brouillon"},
        {el: id("rf-imp"), icone: "importer", libelle: "Importer le fichier modifié"}, {el: id("rf-recuperer"), icone: "importer"}]},
       {nom: "Consultation", commandes: [{el: id("rf-hist"), icone: "referentiel", grand: true, libelle: "Historique"},
        {el: id("rf-exp"), icone: "importer", grand: true, libelle: "Exporter pour modifier (Excel)"}]}];
  groupes.push({nom: "Référentiels", commandes: [{el: id("rc-gerer"), icone: "referentiel", libelle: "Gérer les référentiels"}]});
  Coque.ruban(groupes.map(g => ({...g, commandes: g.commandes.filter(c => c.el)})).filter(g => g.commandes.length));
  document.querySelectorAll("#vue .bandeau-ref .v31-actions-more").forEach(x => { if (!x.querySelector("button")) x.remove(); });
  document.querySelectorAll("#vue .bandeau-ref .actions").forEach(x => { if (!x.querySelector("button")) x.remove(); });
}
function vuePublicationReferentiel() {
  Coque.ruban(null);   // lot 5f : écran sans commandes de ruban
  const c = E.cycle, b = c.brouillon, ctl = c.controles || {erreurs: [], alertes: []};
  $("#vue").innerHTML = `<section class="contenu publication-ref">
    <div class="fil"><button class="lien" id="rf-retour">Brouillon (basé sur R${String(b.base_revision).padStart(4, "0")})</button> › Contrôle et publication</div>
    <h1>Comparer la révision publiée et le brouillon, puis publier R${String(c.revision + 1).padStart(4, "0")}</h1>
    <div class="grille-pub"><div>
      <div class="bloc"><div class="bloc-tete"><h2>1. Contrôles du brouillon</h2><span class="aide">${ctl.erreurs.length} erreur(s) bloquante(s) · ${ctl.alertes.length} point(s) à arbitrer</span></div>
        <ul class="liste-controles">${ctl.erreurs.map(m => `<li class="c-err">${esc(m)}</li>`).join("")}
        ${ctl.erreurs.length ? "" : '<li class="c-ok">Structure, identifiants, sources des règles, types logiques : aucun blocage. Aucun paramètre d\'installation dans un modèle.</li>'}
        ${ctl.alertes.slice(0, 12).map(m => `<li class="c-al">${esc(m)}</li>`).join("")}${ctl.alertes.length > 12 ? `<li class="aide">… ${ctl.alertes.length - 12} autre(s)</li>` : ""}</ul></div>
      <div class="bloc"><div class="bloc-tete"><h2>2. Différences avec R${String(c.revision).padStart(4, "0")}</h2><span class="aide">${(c.differences || []).length} changement(s)</span></div>${tableDifferences(c.differences || [])}</div>
      <div class="bloc"><div class="bloc-tete"><h2>3. Conséquences sur les ouvrages</h2></div><p style="padding:0 14px">Aucun ouvrage n'est modifié à la publication. Chacun garde son référentiel figé ; sa fiche signalera la nouvelle révision et ne l'appliquera qu'après accord (équipements concernés à revalider, adresses conservées).</p></div>
    </div><aside>
      <div class="bloc formulaire-pub"><h2>4. Valider puis publier</h2>
        ${b.etat === "validé" ? '<p class="c-ok">Brouillon validé. Toute modification annule la validation.</p>' : `<button id="rf-valider" ${ctl.erreurs.length || b.perime ? "disabled" : ""}>Valider le brouillon</button>`}
        <label for="rf-motif">Motif de la révision (obligatoire)</label><textarea id="rf-motif" rows="3"></textarea>
        <label class="case"><input type="checkbox" id="rf-relu"> J'ai relu les différences et leurs conséquences sur les ouvrages.</label>
        <button class="prim" id="rf-publier" ${b.etat === "validé" ? "" : "disabled"}>Publier R${String(c.revision + 1).padStart(4, "0")}</button>
        <p class="aide">La publication est refusée si le brouillon a changé depuis sa validation (empreinte).</p></div>
      ${blocHistorique(c.revisions)}
    </aside></div></section>`;
  $("#rf-retour").onclick = () => { E.refEcran = ""; vueReferentiel(); };
  if ($("#rf-valider")) $("#rf-valider").onclick = () => actionRef({action: "valider"}, "Brouillon validé.");
  $("#rf-publier").onclick = () => {
    if (!$("#rf-motif").value.trim()) return toast("Indiquez le motif de la révision.", true);
    if (!$("#rf-relu").checked) return toast("Confirmez avoir relu les différences et leurs conséquences.", true);
    confirmer(`Publier R${String(c.revision + 1).padStart(4, "0")} ?`, "La révision publiée actuelle est archivée et reste consultable. Les ouvrages ne changent pas.", "Publier",
      async () => { await agir(api("/api/referentiel/cycle/action", {action: "publier", motif: $("#rf-motif").value, empreinte: b.empreinte_validee}), "Révision publiée.");
        E.refEcran = ""; E.refSource = ""; await chargerReferentiel(); vueReferentiel(); });
  };
  brancherHistorique();
}
function blocHistorique(revs) {
  return `<div class="bloc"><div class="bloc-tete"><h2>Historique des révisions</h2></div>
    ${revs.map(r => `<div class="rev"><b class="mono">R${String(r.numero).padStart(4, "0")}</b><span>${esc(r.motif)}<br><small>${esc(r.date)}${r.auteur ? " · " + esc(r.auteur) : ""}</small></span>
      <span class="droite"><button class="lien rf-rexp" data-n="${r.numero}">Excel</button><button class="lien rf-rest" data-n="${r.numero}">Restaurer en brouillon</button></span></div>`).join("") || '<div class="vide-bloc">Aucune révision : la première est créée avec le premier brouillon.</div>'}
    <p class="aide" style="padding:0 14px 10px">Restaurer crée un nouveau brouillon : l'historique n'est jamais réécrit.</p></div>`;
}
function brancherHistorique() {
  document.querySelectorAll(".rf-rexp").forEach(b => b.onclick = () => telecharger("referentiel&source=R" + b.dataset.n));
  document.querySelectorAll(".rf-rest").forEach(b => b.onclick = () => confirmer(`Restaurer R${String(b.dataset.n).padStart(4, "0")} en brouillon ?`, "Un nouveau brouillon reprend son contenu ; il faudra le contrôler et le publier.", "Restaurer",
    async () => { await agir(api("/api/referentiel/cycle/action", {action: "restaurer", numero: Number(b.dataset.n)}), "Brouillon créé à partir de la révision."); E.refEcran = ""; E.refSource = ""; await chargerReferentiel(); vueReferentiel(); }));
}
function vueHistoriqueReferentiel() {
  Coque.ruban(null);   // lot 5f : écran sans commandes de ruban
  $("#vue").innerHTML = `<section class="contenu"><div class="fil"><button class="lien" id="rf-retour">Référentiel</button> › Historique</div><h1>Historique des révisions</h1>
    ${E.cycle.brouillon ? '<div class="avert">Un brouillon est en cours : terminez-le ou abandonnez-le avant une restauration.</div>' : ""}${blocHistorique(E.cycle.revisions)}</section>`;
  $("#rf-retour").onclick = () => { E.refEcran = ""; vueReferentiel(); };
  brancherHistorique();
}
/* ------------------------------------------------------------------ étape 2 : liste des E/S */
/* ------------------------------------------------------------------ étape 2 : liste des E/S (contenu) */
// Pastille d'indicateur cliquable (filtre) commune aux écrans E/S et Matériel.
function pastille(cle, val, lib, grav, filtre) {
  return `<button type="button" class="chiffre cliquable ${filtre === cle ? "on" : ""}" data-f="${esc(cle)}"><b class="${grav || ""}">${val}</b><span>${esc(lib)}</span></button>`;
}
function texteSens(p) {
  if (!["EA", "SA"].includes(p.point)) return esc(p.sens);
  const a = p.analogique;
  return a ? `${esc(a.signal_min)}–${esc(a.signal_max)} ${a.signal_type === 'tension' ? 'V' : 'mA'} → ${esc(a.phys_min)}–${esc(a.phys_max)} ${esc(a.unite)}` : '<span class="vide">échelle à renseigner</span>';
}
// Validation groupée (contenu à l'étape 2, voie à l'étape 3) avec confirmation.
async function validerES(points, niveau, valide = true) {
  if (!points.length) return;
  if (niveau === "contenu" && valide) {
    const errones = points.filter(erreurContenuES);
    if (errones.length) { toast(`${errones.length} E/S ont un sens de contact ou une échelle manquants : corrigez-les avant validation.`, true); return; }
  }
  const r = await agir(api("/api/es/valider", {niveau, valide, paires: points.map(p => ({ident_eq: p.ident_eq, cle: p.cle}))}));
  toast(`${r.n} E/S ${valide ? "validée(s)" : "repassée(s) à valider"}.`);
  if (E.esSelection instanceof Set) E.esSelection.clear();
  E.vue === "materiel" ? rechargerMateriel() : rechargerES();
}
// Étape 2 — la nature, le sens, l'échelle et les désignations précèdent l'affectation des voies.
// La liste reste une vue des points réels fournis par /api/es : aucune adresse n'est calculée ici.
const cleVueES = p => `${p.ident_eq}|${p.cle}`;
const typesTOR = new Set(["ET", "ST"]);
const typesANA = new Set(["EA", "SA"]);
function erreurContenuES(p) {
  if (typesTOR.has(p.point) && !String(p.sens || "").trim()) return "Sens du contact non renseigné";
  if (typesANA.has(p.point) && p.raccordement !== "Communication" && !p.analogique)
    return "Échelle analogique non renseignée";
  return "";
}
function etatContenuES(p) {
  const erreur = erreurContenuES(p);
  if (erreur) return `<span class="badge b-err" title="${esc(erreur)}">erreur</span>`;
  return p.contenu_valide ? '<span class="badge b-ok">validé</span>' : '<span class="badge b-al">à valider</span>';
}
function localisationES(p) {
  if (p.raccordement === "Communication") return "Point par communication";
  return p.adresse ? `${esc(p.module || "Carte non précisée")} · voie ${esc(p.voie || "?")} · ${esc(p.adresse)}`
                   : "À l’étape Matériel";
}
function filtreVueES(points) {
  const q = (E.rechercheES || "").trim().toLocaleLowerCase("fr");
  return points.filter(p => (!q || [p.nom, p.pcf, p.cle, p.designation, p.commentaire, p.information, p.uf]
      .some(x => String(x || "").toLocaleLowerCase("fr").includes(q)))
    && (!E.filtreES || (E.filtreES === "VAL" ? !p.contenu_valide : E.filtreES === "OK" ? p.contenu_valide
      : E.filtreES === "ERR" ? !!erreurContenuES(p) : p.point === E.filtreES))
    && (!E.esUF || (p.uf || "Sans UF") === E.esUF)
    && (!E.esEquip || p.pcf === E.esEquip));
}
function vueES() {
  const d = E.es, b = d.bilan, tous = d.points;
  if (!(E.esSelection instanceof Set)) E.esSelection = new Set();
  const visibles = filtreVueES(tous);
  const eqs = [...new Map(tous.filter(p => !E.esUF || (p.uf || "Sans UF") === E.esUF)
    .map(p => [p.pcf, {pcf: p.pcf, uf: p.uf || "Sans UF"}])).values()];
  const ufs = [...new Set(tous.map(p => p.uf || "Sans UF"))].sort((a, b) => a.localeCompare(b));
  const actif = E.esSelectionPoint ? tous.find(p => cleVueES(p) === E.esSelectionPoint) : null;
  const p = actif && (visibles.includes(actif) || E.esPanneauOuvert) ? actif : null;
  const nb = n => b.par_point[n] || 0;
  const indices = new Map(tous.map((p, i) => [cleVueES(p), i]));
  const invalides = tous.filter(x => !x.contenu_valide).length;
  const erreurs = tous.filter(erreurContenuES).length;
  const compteurs = [
    ["ET", nb("ET"), "Entrées TOR", ""], ["ST", nb("ST"), "Sorties TOR", ""],
    ["EA", nb("EA"), "Entrées ANA", ""], ["SA", nb("SA"), "Sorties ANA", ""],
    ["VAL", invalides, "À valider", invalides ? "al" : "ok"],
    ["OK", tous.length - invalides, "Validées", "ok"]
  ].filter(x => x[1] > 0);
  // Le compteur d'erreurs est distinct du compteur "à valider" : la nature est une information fonctionnelle.
  if (erreurs) compteurs.push(["ERR", erreurs, "Erreurs", "err"]);
  const a = p && p.analogique;
  const analogique = p && typesANA.has(p.point);
  Coque.ruban(null);                      // lot 5b : retire les anciennes commandes avant de redessiner l'écran
  $("#vue").innerHTML = `<section class="contenu es-page poste-travail" data-poste="es">
    <div class="titre"><div><div class="fil">Ouvrage › Étape 2 / 5</div><h1>Liste des E/S physiques</h1>
      <div class="sous">Contrôlez chaque signal avant la configuration du matériel ; la voie ne se renseigne pas ici.</div></div>
      <span class="es-progression ${invalides ? "al" : "ok"}">${invalides ? `${invalides} E/S à valider` : "Contenu validé"}</span></div>
    <div class="es-ruban" aria-label="Outils de la liste des E/S">
      <div class="es-ruban-onglets"><span class="on">Général</span><span>Affichage</span><span>Outils</span></div>
      <div class="es-ruban-actions"><div class="es-ruban-groupe"><button type="button" id="x-val-tout" ${visibles.some(x => !x.contenu_valide) ? "" : "disabled"} title="Valider les E/S visibles après contrôle">${V31.icon("check",14)} Valider les affichées</button>
        <button type="button" id="x-val" class="prim" disabled>${V31.icon("check",14)} Valider la sélection</button><span>Validation du contenu</span></div>
        <div class="es-ruban-groupe"><button type="button" id="es-export">⇩ Exporter la liste</button><span>Échanges de données</span></div>
        <div class="es-ruban-groupe"><button type="button" id="es-materiel" data-nav="#/materiel" ${invalides ? "disabled title=\"Validez le contenu avant le calcul du matériel\"" : ""}><span aria-hidden="true">${V31.icon("cpu", 14)}</span> Matériel</button><span>Étape suivante</span></div></div>
    </div>
    <div class="es-compteurs" role="group" aria-label="Filtres par nature et par validation">
      ${compteurs.map(([code, nb, label, grav]) => pastille(code, nb, label, grav, E.filtreES)).join("")}</div>
    ${d.sans_es.length ? `<div class="avert">${d.sans_es.length} équipement(s) sans E/S physique (ex. ${esc(d.sans_es.slice(0, 4).join(", "))}).</div>` : ""}
    <div class="es-filtres"><label class="es-recherche">Rechercher<input id="x-q" type="search" placeholder="Repère, nom automate, clé, désignation…" value="${esc(E.rechercheES || "")}" aria-label="Rechercher un signal E/S"></label>
      <label>Unité fonctionnelle<select id="x-uf" data-uf="1" aria-label="Filtrer par unité fonctionnelle"><option value="">Toutes les UF</option>
        ${ufs.map(x => `<option value="${esc(x)}" ${E.esUF === x ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label>
      <label>Équipement<select id="x-equip" aria-label="Filtrer par équipement"><option value="">Tous les équipements</option>
        ${eqs.map(x => `<option value="${esc(x.pcf)}" ${E.esEquip === x.pcf ? "selected" : ""}>${esc(x.pcf)}</option>`).join("")}</select></label>
      <button id="es-effacer" type="button" class="lien">Effacer les filtres</button>
    </div>
    <div class="es-corps"><div class="bloc es-table"><div class="bloc-tete es-table-tete"><h2>Points physiques</h2><span class="aide">${visibles.length} / ${tous.length} E/S · ${invalides} à valider</span>
       ${p ? '<button type="button" id="es-detail-toggle">' + (E.esPanneauOuvert ? 'Masquer le détail' : 'Afficher le détail') + '</button>' : ''}</div>
       <div class="es-scroll"><table class="t-es" data-o-tableau="sans-selection" data-o-cle="liste-es" aria-label="Liste des E/S physiques"><thead><tr>
       <th><input type="checkbox" id="x-coche-tout" aria-label="Sélectionner les E/S affichées"></th>
       <th>Équipement</th><th>Variable automate</th><th>Point</th><th>Désignation</th><th>Sens / Échelle</th><th>Raccordement</th><th>Voie</th><th>État</th></tr></thead><tbody>
       ${visibles.map(x => {const sid = cleVueES(x), i = indices.get(sid);return `<tr data-i="${i}" role="button" tabindex="0" aria-label="Ouvrir le détail de ${esc(x.nom)}" class="es-ligne ${p && p === x ? "es-active" : ""}">
         <td><input type="checkbox" class="x-coche" value="${i}" ${E.esSelection.has(sid) ? "checked" : ""} aria-label="Sélectionner ${esc(x.nom)}"></td>
         <td class="mono es-pc" title="${esc(x.pcf)}">${esc(x.pcf)}</td><td class="mono es-nom" title="${esc(x.nom + " · clé " + x.cle)}">${esc(x.nom)} <small class="mono es-code">${esc(x.cle)}</small></td>
         <td><span class="tag p-${esc(x.point)}">${esc(x.point)}</span></td>
         <td class="es-des" title="${esc(x.designation || x.commentaire || x.information)}">${esc(x.designation || x.commentaire || x.information)}</td><td class="es-sens">${texteSens(x)}</td>
         <td>${esc(x.raccordement === "Communication" ? "Communication" : "Câblé")}</td><td class="es-voie">${localisationES(x)}</td>
         <td>${etatContenuES(x)}</td></tr>`;}).join("")}</tbody></table>
       ${!visibles.length ? '<div class="vide-bloc">Aucune E/S correspondant aux filtres.</div>' : ''}</div></div>
    ${p && E.esPanneauOuvert ? `<aside class="es-panneau" aria-label="Détail du signal sélectionné"><div class="es-panneau-tete"><div><small>${esc(p.pcf)} · ${esc(p.cle)}</small><h2 class="mono">${esc(p.nom)}</h2></div>
       <button type="button" id="es-fermer-detail" aria-label="Fermer le panneau">${V31.icon("close",14)}</button></div>
       <form id="es-form" class="es-form"><div class="es-form-meta"><span class="tag p-${esc(p.point)}">${esc(p.point)}</span> ${etatContenuES(p)}</div>
       <label>Désignation<input id="es-designation" value="${esc(p.designation || "")}" placeholder="${esc(p.commentaire || p.information)}" maxlength="200"></label>
       ${typesTOR.has(p.point) ? `<label>Sens du contact<input id="es-sens" value="${esc(p.sens || "")}" placeholder="ex. 1 = Ouvert"></label>` : ""}
       ${analogique ? `<fieldset class="es-echelle"><legend>Échelle analogique (signal → unité physique)</legend>
         <label>Type de signal<select id="es-signal-type"><option value="courant" ${a?.signal_type !== "tension" ? "selected" : ""}>Courant (4-20 mA)</option><option value="tension" ${a?.signal_type === "tension" ? "selected" : ""}>Tension (0-10 V)</option></select></label>
         <div><label>Signal min. (<span class="es-unite-signal">${a?.signal_type === "tension" ? "V" : "mA"}</span>)<input id="es-signal-min" inputmode="decimal" type="number" step="any" value="${esc(a?.signal_min ?? "")}" placeholder="${a?.signal_type === "tension" ? "0" : "4"}"></label>
              <label>Signal max. (<span class="es-unite-signal">${a?.signal_type === "tension" ? "V" : "mA"}</span>)<input id="es-signal-max" inputmode="decimal" type="number" step="any" value="${esc(a?.signal_max ?? "")}" placeholder="${a?.signal_type === "tension" ? "10" : "20"}"></label></div>
         <div><label>Physique min.<input id="es-phys-min" inputmode="decimal" type="number" step="any" value="${esc(a?.phys_min ?? "")}"></label>
              <label>Physique max.<input id="es-phys-max" inputmode="decimal" type="number" step="any" value="${esc(a?.phys_max ?? "")}"></label></div>
         <label>Unité<input id="es-unite" value="${esc(a?.unite || "")}" maxlength="24" placeholder="m³/h, bar…"></label>
         <p>Valeurs brutes du module : renseignées dans le paramétrage de l’équipement, conservées ici sans modification.</p></fieldset>` : ""}
       <label>Raccordement<select id="es-rac"><option value="Câblé" ${p.raccordement === "Câblé" ? "selected" : ""}>Câblé</option><option value="Communication" ${p.raccordement === "Communication" ? "selected" : ""}>Communication</option></select></label>
       <label>Commentaire<textarea id="es-note" rows="3" maxlength="500" placeholder="Note de conception…">${esc(p.note || "")}</textarea></label>
       <div class="es-lecture-seule"><b>Voie / Adresse (lecture seule)</b><span>${localisationES(p)}</span></div>
       <div class="erreur-form" id="es-erreur" aria-live="polite"></div><div class="es-actions">
       <button type="button" id="es-enregistrer">Enregistrer</button><button type="submit" class="prim" id="es-valider">Valider le contenu</button>
       ${p.contenu_valide ? '<button type="button" id="es-invalider" class="lien">Repasser à valider</button>' : ''}</div></form></aside>` : ""}</div></section>`;
  brancherVueES(visibles, p);
}
function brancherVueES(visibles, actif) {
  const d = E.es;
  const rerendre = () => rendre();          // pied d'étape et barre de commandes reconstruits avec la liste
  const avantPerteES = () => {
    if (!E.esFormDirty) return true;
    if (!window.confirm("Les modifications du point E/S ne sont pas enregistrées. Les abandonner ?")) return false;
    E.esFormDirty = false;
    return true;
  };
  const selectionActuelle = () => visibles.filter(p => E.esSelection.has(cleVueES(p)));
  const majBouton = () => {
    const n = selectionActuelle().length, b = $("#x-val");
    b.disabled = !n || !selectionActuelle().some(p => !p.contenu_valide);
    const ic = b.querySelector(".o-ico");                // icône du ruban (lot 5b) conservée
    b.textContent = n ? `Valider la sélection (${n})` : "Valider la sélection";
    if (ic) b.prepend(ic);
    const tout = $("#x-coche-tout");
    if (tout) { tout.checked = !!visibles.length && n === visibles.length; tout.indeterminate = n > 0 && n < visibles.length; }
  };
  const filtrer = () => {
    E.esSelection.clear();
    if (E.esSelectionPoint && !filtreVueES(d.points).some(p => cleVueES(p) === E.esSelectionPoint)) {
      E.esSelectionPoint = "";
      E.esPanneauOuvert = false;
    }
    rerendre();
  };
  const texte = $("#x-q");
  texte.oninput = ev => { if (!avantPerteES()) { ev.target.value = E.rechercheES || ""; return; }
    const pos = ev.target.selectionStart; E.rechercheES = ev.target.value; filtrer();
    const n = $("#x-q"); n.focus(); n.setSelectionRange(pos, pos); };
  $("#x-uf").onchange = ev => { if (!avantPerteES()) { ev.target.value = E.esUF || ""; return; } E.esUF = ev.target.value; E.esEquip = ""; filtrer(); };
  $("#x-equip").onchange = ev => { if (!avantPerteES()) { ev.target.value = E.esEquip || ""; return; } E.esEquip = ev.target.value; filtrer(); };
  $("#es-effacer").onclick = () => { if (!avantPerteES()) return; E.rechercheES = ""; E.esUF = ""; E.esEquip = ""; E.filtreES = ""; filtrer(); };
  document.querySelectorAll(".es-compteurs [data-f]").forEach(x => x.onclick = () => {
    if (!avantPerteES()) return;
    E.filtreES = E.filtreES === x.dataset.f ? "" : x.dataset.f; filtrer();
  });
  document.querySelectorAll(".es-ligne").forEach(tr => {
    const p = d.points[+tr.dataset.i], ouvrir = () => { if (!avantPerteES()) return; E.esSelectionPoint = cleVueES(p); E.esPanneauOuvert = true; rerendre(); $("#es-designation")?.focus(); };
    tr.onclick = ev => { if (!ev.target.closest('input[type="checkbox"]')) ouvrir(); };
    tr.onkeydown = ev => { if (ev.target === tr && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); ouvrir(); } };
  });
  document.querySelectorAll(".x-coche").forEach(c => {
    c.onclick = ev => ev.stopPropagation();
    c.onchange = ev => { const p = d.points[+ev.target.value]; if (ev.target.checked) E.esSelection.add(cleVueES(p));
                       else E.esSelection.delete(cleVueES(p)); majBouton(); };
  });
  $("#x-coche-tout").onchange = ev => { visibles.forEach(p => {
    if (ev.target.checked) E.esSelection.add(cleVueES(p)); else E.esSelection.delete(cleVueES(p));
  }); document.querySelectorAll(".x-coche").forEach(x => x.checked = ev.target.checked); majBouton(); };
  $("#x-val").onclick = () => {
    const points = selectionActuelle().filter(p => !p.contenu_valide);
    confirmer(`Valider ${points.length} E/S sélectionnées ?`, "Vous attestez leur nature, leur sens, leur échelle et leur désignation.", "Valider", () => validerES(points, "contenu"));
  };
  $("#x-val-tout").onclick = () => {
    const points = visibles.filter(p => !p.contenu_valide);
    confirmer(`Valider ${points.length} E/S affichées ?`, "Seules les E/S visibles après filtrage seront validées. Vérifiez leur contenu.", "Valider", () => validerES(points, "contenu"));
  };
  $("#es-export").onclick = () => telecharger("liste_es");
  if ($("#es-detail-toggle")) $("#es-detail-toggle").onclick = () => { E.esPanneauOuvert = !E.esPanneauOuvert; rerendre(); };
  if ($("#es-fermer-detail")) $("#es-fermer-detail").onclick = () => { if (!avantPerteES()) return; E.esPanneauOuvert = false; rerendre(); };
  if (actif && E.esPanneauOuvert) {
    $("#es-form").addEventListener("input", () => { E.esFormDirty = true; });
    $("#es-form").addEventListener("change", () => { E.esFormDirty = true; });
    if ($("#es-signal-type")) $("#es-signal-type").addEventListener("change", ev => {      // 4-20 mA ou 0-10 V
      const tension = ev.target.value === "tension";
      document.querySelectorAll(".es-unite-signal").forEach(x => { x.textContent = tension ? "V" : "mA"; });
      $("#es-signal-min").placeholder = tension ? "0" : "4"; $("#es-signal-max").placeholder = tension ? "10" : "20";
    });
    const demander = async (validation) => {
      const val = id => $("#" + id)?.value ?? "";
      const données = {ident_eq: actif.ident_eq, cle: actif.cle, designation: val("es-designation"),
        note: val("es-note"), raccordement: val("es-rac")};
      if (typesTOR.has(actif.point)) données.sens = val("es-sens");
      if (typesANA.has(actif.point)) {
        const champs = ["es-signal-min", "es-signal-max", "es-phys-min", "es-phys-max", "es-unite"];
        const remplis = champs.filter(x => String(val(x)).trim() !== "").length;
        if (remplis && remplis !== champs.length) { $("#es-erreur").textContent = "Renseignez les cinq champs de l’échelle analogique."; return; }
        if (remplis) données.analogique = {signal_type: val("es-signal-type"), signal_min: val("es-signal-min"), signal_max: val("es-signal-max"),
          phys_min: val("es-phys-min"), phys_max: val("es-phys-max"), unite: val("es-unite"),
          ...(actif.analogique?.brut_min !== undefined ? {brut_min: actif.analogique.brut_min, brut_max: actif.analogique.brut_max} : {})};
        if (validation && données.raccordement !== "Communication" && !remplis && !actif.analogique) {
          $("#es-erreur").textContent = "L’échelle analogique doit être renseignée avant validation."; return;
        }
      }
      if (validation && typesTOR.has(actif.point) && !données.sens.trim()) {
        $("#es-erreur").textContent = "Précisez le sens du contact avant validation."; return;
      }
      if (validation && !données.designation.trim() && !String(actif.commentaire || actif.information).trim()) {
        $("#es-erreur").textContent = "Précisez la désignation avant validation."; return;
      }
      if (actif.adresse && données.raccordement !== actif.raccordement &&
          !window.confirm("Changer le raccordement peut libérer une adresse ou une voie déjà affectée. Confirmer ?")) return;
      if (validation) données.valider_contenu = true;
      const boutons = [$("#es-enregistrer"), $("#es-valider")]; boutons.forEach(x => x.disabled = true);
      try { await api("/api/es/definir", données); toast(validation ? "Contenu validé." : "Contenu enregistré : à valider.");
            E.esFormDirty = false; E.esSelection.clear(); await rechargerES(); }
      catch (e) { $("#es-erreur").textContent = e.message; boutons.forEach(x => x.disabled = false); }
    };
    $("#es-form").onsubmit = ev => { ev.preventDefault(); demander(true); };
    $("#es-enregistrer").onclick = () => demander(false);
    if ($("#es-invalider")) $("#es-invalider").onclick = () => { if (avantPerteES()) validerES([actif], "contenu", false); };
  }
  majBouton();
  rubanES();
}
/* Lot 5b : ruban de la Liste des E/S. Les commandes de l'ancien bandeau « es-ruban » (dont les onglets Général,
   Affichage, Outils n'agissaient pas) passent au ruban de l'écran ; le bandeau disparaît. Boutons déplacés,
   jamais recréés. */
function rubanES() {
  const id = x => document.getElementById(x);
  // Les libellés se mettent à jour (compte de la sélection) : on garde le texte posé par l'écran, sans libellé court.
  [id("x-val"), id("x-val-tout")].forEach(b => b && b.querySelector(".v31-icon")?.remove());
  Coque.ruban([
    {nom: "Validation du contenu", commandes: [{el: id("x-val"), icone: "valider", grand: true},
      {el: id("x-val-tout"), icone: "valider", libelle: "Valider les affichées"}]},
    {nom: "Affichage", commandes: [{el: id("es-detail-toggle"), icone: "groupe"}]},
    {nom: "Échanges", commandes: [{el: id("es-export"), icone: "importer", libelle: "Exporter la liste (Excel)"}]},
    {nom: "Étape suivante", commandes: [{el: id("es-materiel"), icone: "carte", grand: true, libelle: "Matériel"}]}]);
  document.querySelector("#vue .es-ruban")?.remove();
}

// Recherche, filtres, sélection et validation : communs aux tableaux des étapes 2 et 3.
function brancherListeES(pts, niveau) {
  const d = E.es, vue = niveau === "contenu" ? vueES : vueMateriel, fait = p => niveau === "contenu" ? p.contenu_valide : p.validee;
  $("#x-q").oninput = ev => { E.rechercheES = ev.target.value; vue(); $("#x-q").focus(); $("#x-q").setSelectionRange(99, 99); };
  document.querySelectorAll("#vue [data-f]").forEach(x => x.onclick = () => { E.filtreES = E.filtreES === x.dataset.f ? "" : x.dataset.f; vue(); });
  if ($("#x-tout")) $("#x-tout").onclick = () => { E.filtreES = ""; vue(); };
  const coches = () => [...document.querySelectorAll(".x-coche:checked")].map(x => d.points[+x.value]);
  const maj = () => { const n = coches().length, b = $("#x-val"), ic = b.querySelector(".o-ico"); b.disabled = !n;
    b.textContent = n ? `Valider la sélection (${n})` : "Valider la sélection"; if (ic) b.prepend(ic); };
  document.querySelectorAll(".x-coche").forEach(x => { x.onchange = maj; x.onclick = ev => ev.stopPropagation(); });
  if ($("#x-coche-tout")) $("#x-coche-tout").onchange = ev => { document.querySelectorAll(".x-coche").forEach(x => x.checked = ev.target.checked); maj(); };
  $("#x-val").onclick = () => validerES(coches(), niveau);
  $("#x-val-tout").onclick = () => { const a = pts.filter(p => !fait(p) && (niveau === "contenu" || p.adresse));
    confirmer(`Valider ${a.length} E/S ?`, niveau === "contenu" ? "Vous attestez que leur nature, leur sens et leur désignation correspondent à l'installation prévue."
      : "Vous attestez leur carte, leur voie et leur adresse. Une E/S validée ne sera plus déplacée.", "Valider", () => validerES(a, niveau)); };
  document.querySelectorAll("#vue tr[data-i]").forEach(tr => tr.onclick = ev => { if (!ev.target.closest("input")) modaleES(d.points[+tr.dataset.i], niveau); });
}

/* ------------------------------------------------------------------ étape 3 : matériel */
function racksAffiches(m, modules) {
  // Racks retenus ; à défaut (cartes déclarées à la main), racks déduits des cartes.
  if (m.racks && m.racks.length) return m.racks;
  const parRack = {};
  modules.forEach(x => { const [r, pos] = x.module.split(".").map(Number); parRack[r] = Math.max(parRack[r] ?? 0, pos + 1); });
  return Object.entries(parRack).map(([r, n]) => ({numero: +r, reference: "rack déclaré", positions: n, cpu: []}));
}
function vueRack(rack, modules, plusieurs) {
  const cases = [];
  let spans = 0;                                    // emplacements supplémentaires occupés par un module double
  const occ = Object.fromEntries((rack.occupation || []).map(o => [o.position, o]));
  const poste = String(rack.reference).startsWith("S4W");
  // Rack retenu (M340 / M580) : chaque emplacement s'équipe d'un clic, selon ce qu'il peut recevoir.
  const equipable = !poste && Array.isArray(rack.occupation);
  const cle = pos => `${rack.numero}.${pos}`;
  const actif = (role, pos, titre) => equipable ? ` role="button" tabindex="0" data-emplacement="${esc(cle(pos))}" data-role="${role}" title="${esc(titre)}"` : ` title="${esc(titre)}"`;
  if (!poste && rack.alimentation !== undefined) {
    const choisie = rack.alimentation && !/à choisir/.test(rack.alimentation);
    cases.push(`<div class="emplacement alim ${choisie ? "" : "a-choisir"}"${actif("alimentation", "CPS", "Emplacement CPS réservé à l'alimentation — cliquer pour la choisir")}><span class="pos">CPS</span><b>${esc(choisie ? rack.alimentation : "Alimentation")}</b><small>${choisie ? "alimentation" : "à choisir"}</small></div>`);
  }
  for (let pos = 0; pos < rack.positions; pos++) {
    const carte = modules.find(x => x.module === `${rack.numero}.${pos}`);
    const o = occ[pos];
    // Retour du 16/11 (15 h 08) : un processeur M580 (BME P58…) est UN module double largeur qui occupe les
    // emplacements 00 et 01 (règle du catalogue). Il s'affiche comme un seul module sur deux emplacements.
    const largeur = o && o.role === "processeur" && occ[pos + 1] && occ[pos + 1].role === "processeur"
      && occ[pos + 1].reference === o.reference ? 2 : 1;
    if (o) { const role = o.role === "processeur" ? "Processeur" : "Communication";
      const libPos = largeur === 2 ? `${pos}–${pos + 1}` : pos;
      if (largeur === 2) { spans += 1; pos += 1; }
      cases.push(`<div class="emplacement ${o.role === "processeur" ? "cpu" : "com"} ${/à choisir/.test(o.reference) ? "a-choisir" : ""}"${largeur === 2 ? ' style="grid-column:span 2" data-double="1"' : ""}${actif(o.role, pos - largeur + 1, `Emplacement${largeur === 2 ? "s " + libPos + " : processeur double largeur (un seul module)" : " " + pos + " réservé : " + role.toLowerCase()} — cliquer pour ${o.role === "processeur" ? "choisir le processeur" : "changer ou retirer le module"}`)}><span class="pos">${libPos}</span><b>${esc(/à choisir/.test(o.reference) ? role : o.reference)}</b><small>${/à choisir/.test(o.reference) ? "à choisir" : role.toLowerCase()}</small></div>`); continue; }
    if (rack.cpu.includes(pos)) {
      if (rack.cpu.includes(pos + 1) && !occ[pos + 1] && !modules.some(x => x.module === `${rack.numero}.${pos + 1}`)) {
        cases.push(`<div class="emplacement cpu" style="grid-column:span 2" data-double="1" title="Positions ${pos}–${pos + 1} : processeur double largeur"><span class="pos">${pos}–${pos + 1}</span><b>CPU</b></div>`);
        spans += 1; pos += 1; continue;
      }
      cases.push(`<div class="emplacement cpu" title="Position ${pos} : processeur"><span class="pos">${pos}</span><b>CPU</b></div>`); continue; }
    if (!carte) { cases.push(`<div class="emplacement libre"${actif("libre", pos, `Emplacement ${pos} libre — cliquer pour y installer une carte d'E/S ou un module de communication`)}><span class="pos">${pos}</span><span>libre</span>${equipable ? '<small class="ajout">+ installer</small>' : ""}</div>`); continue; }
    const taux = carte.voies ? carte.occupees / carte.voies : 0;
    const etat = carte.occupees > carte.voies ? "err" : carte.sous_seuil && carte.occupees ? "al" : "ok";
    cases.push(`<button type="button" class="emplacement carte n-${carte.nature}" data-carte="${esc(carte.module)}" title="${esc(carte.reference)} — ${carte.occupees}/${carte.voies} voies occupées, réserve ${carte.reserve}">
      <span class="pos">${pos}</span><span class="tag p-${carte.nature}">${carte.nature}</span><b>${esc(carte.reference || "carte " + carte.nature)}</b>
      <span class="jauge ${etat}"><i style="width:${Math.min(100, Math.round(taux * 100))}%"></i></span><small>${carte.occupees}/${carte.voies} voies · réserve ${Math.round(carte.taux * 100)} %</small></button>`);
  }
  if (!poste && plusieurs) cases.push(`<div class="emplacement ext" title="Emplacement XBE : module d'extension de rack"><span class="pos">XBE</span><b>BMX XBE 1000</b><small>extension</small></div>`);
  return `<div class="rack ${poste ? "v31-platform-sofrel" : ""}"><div class="rack-tete"><b>${poste ? "Poste de télégestion" : "Rack " + rack.numero}</b><span>${esc(rack.reference)} · ${poste ? `voies intégrées + ${Math.max(0, modules.filter(x => x.reference.startsWith("Module")).length)} module(s) d'extension` : `${rack.positions} positions${rack.numero === 0 ? " · rack local" : " · extension"}`}</span></div>
    <div class="rack-corps" style="grid-template-columns:repeat(${cases.length + spans},minmax(96px,1fr))">${cases.join("")}</div></div>`;
}
// Composition de l'automate (M340 / M580) : alimentation, processeur, communication, carte par nature.
function blocComposition(m) {
  if (!["M340", "M580"].includes(m.plateforme)) return "";
  const c = m.config || {}, cartes = c.cartes || {};
  const opt = (liste, val, vide) => `<option value="">${vide}</option>` + liste.map(x => `<option value="${esc(x.reference)}" ${x.reference === val ? "selected" : ""}>${esc(x.reference)} — ${esc(x.description || ((x.entree || "") + (x.puissance_w ? ", " + x.puissance_w + " W" : "") + (x.redondante ? ", redondante" : "")))}</option>`).join("");
  const parNature = n => m.cartes_catalogue.filter(x => x.nature === n);
  const nat = {ET: "Entrées TOR", ST: "Sorties TOR", EA: "Entrées analogiques", SA: "Sorties analogiques"};
  return `<div class="bloc"><div class="bloc-tete"><h2>Choix par défaut du calcul automatique</h2><span class="aide">utilisés par « Recalculer le matériel » ; pour un emplacement précis, cliquez-le dans le rack. Ce qui n'est pas choisi reste « à choisir », jamais deviné.</span></div>
    <div class="grille-compo">
      <label>Alimentation (emplacement CPS)<select data-cfg="alimentation">${opt(m.alimentations || [], c.alimentation, "— à choisir —")}</select></label>
      <label>Processeur<select data-cfg="processeur">${opt(m.processeurs || [], c.processeur, "— d'après la fiche ouvrage —")}</select></label>
      <fieldset><legend>Modules de communication</legend>${(m.communications || []).length ? m.communications.map(x => `<label class="case"><input type="checkbox" data-cfg-com value="${esc(x.reference)}" ${(c.communication || []).includes(x.reference) ? "checked" : ""}> <span class="mono">${esc(x.reference)}</span> <small>${esc(x.description)}</small></label>`).join("") : '<small>Aucun module décrit pour cette gamme.</small>'}</fieldset>
      ${["ET", "ST", "EA", "SA"].map(n => `<label>${nat[n]}<select data-cfg-carte="${n}"><option value="">Selon la densité choisie</option>${parNature(n).map(x => `<option value="${esc(x.reference)}" ${cartes[n] === x.reference ? "selected" : ""}>${esc(x.reference)} — ${esc(x.description)}</option>`).join("")}</select></label>`).join("")}
    </div>
    <details class="catalogue-cartes"><summary>Catalogue des cartes (${m.cartes_catalogue.length} + ${(m.cartes_speciales || []).length} spéciales)</summary>
      <table><thead><tr><th>Référence</th><th>Nature</th><th>Voies</th><th>Signal</th><th>Raccordement</th></tr></thead><tbody>
      ${m.cartes_catalogue.map(x => `<tr><td class="mono">${esc(x.reference)}</td><td>${esc(x.nature)}</td><td>${x.voies}</td><td>${esc(x.signal || x.description)}</td><td>${esc(x.raccordement || "")}${/à confirmer/.test(x.source || "") ? ' <span class="badge b-al">à confirmer</span>' : ""}</td></tr>`).join("")}
      ${(m.cartes_speciales || []).map(x => `<tr><td class="mono">${esc(x.reference)}</td><td>mixte / comptage</td><td>—</td><td>${esc(x.description)}</td><td>${esc(x.raccordement || "")}</td></tr>`).join("")}</tbody></table>
      <p class="aide-bloc">${esc(m.remarque_speciales || "")}</p></details></div>`;
}
function blocNomenclature(m) {
  if (!(m.nomenclature || []).length) return "";
  return `<div class="bloc"><div class="bloc-tete"><h2>Nomenclature de commande</h2><span class="aide">matériel retenu · références à confirmer à la commande</span><div class="droite"><button id="m-nomenclature">Exporter (Excel)</button></div></div>
    <table data-o-tableau><thead><tr><th>Référence</th><th>Désignation</th><th class="num">Quantité</th><th>Rôle</th></tr></thead><tbody>
    ${m.nomenclature.map(x => `<tr><td class="mono">${esc(x.reference)}</td><td>${esc(x.designation)}</td><td class="num">${x.quantite}</td><td>${esc(x.role)}</td></tr>`).join("")}</tbody></table></div>`;
}
// Fenêtre d'un emplacement du rack : ce que l'emplacement peut recevoir (réservé ou libre), rien d'autre.
function modaleEmplacement(cle, role) {
  const m = E.mat, d = E.es, [rack, pos] = cle.split(".");
  const opt = (liste, val) => liste.map(x => `<option value="${esc(x.reference)}" ${x.reference === val ? "selected" : ""}>${esc(x.reference)} — ${esc(x.description || ((x.entree || "") + (x.puissance_w ? ", " + x.puissance_w + " W" : "") + (x.redondante ? ", redondante" : "")))}</option>`).join("");
  const r = (m.racks || []).find(x => String(x.numero) === rack) || {};
  const occ = (r.occupation || []).find(o => String(o.position) === pos);
  const parNature = n => m.cartes_catalogue.filter(x => x.nature === n);
  const NAT = {ET: "Entrées TOR", ST: "Sorties TOR", EA: "Entrées analogiques", SA: "Sorties analogiques"};
  let titre, corps, action;
  if (role === "alimentation") {
    titre = `Rack ${rack} — emplacement CPS (alimentation)`;
    corps = `<p class="aide-bloc">Emplacement réservé à l'alimentation. Le choix s'applique à l'emplacement CPS de chaque rack.</p>
      <label for="e-ref">Alimentation</label><select id="e-ref"><option value="">— à choisir —</option>${opt(m.alimentations || [], (m.config || {}).alimentation)}</select>`;
    action = async ref => api("/api/materiel/action", {action: "config", alimentation: ref});
  } else if (role === "processeur") {
    titre = `Rack ${rack} — emplacement ${pos} (processeur)`;
    corps = `<p class="aide-bloc">Emplacement réservé au processeur (00, et 01 pour un M580).</p>
      <label for="e-ref">Processeur</label><select id="e-ref"><option value="">— d'après la fiche ouvrage —</option>${opt(m.processeurs || [], (m.config || {}).processeur)}</select>`;
    action = async ref => api("/api/materiel/action", {action: "config", processeur: ref});
  } else if (role === "communication") {
    titre = `Rack ${rack} — emplacement ${pos} (communication)`;
    corps = `<p>Module installé : <b class="mono">${esc(occ ? occ.reference : "")}</b></p>
      <label for="e-ref">Remplacer par</label><select id="e-ref">${opt(m.communications || [], occ && occ.reference)}</select>
      <p class="aide-bloc">« Libérer l'emplacement » retire le module ; l'emplacement redevient libre.</p>`;
    action = async ref => {
      if (!occ || ref === occ.reference) return;
      await api("/api/materiel/action", {action: "retirer_communication", rack, position: pos});
      try { return await api("/api/materiel/action", {action: "installer_communication", rack, position: pos, reference: ref}); }
      catch (err) { await api("/api/materiel/action", {action: "installer_communication", rack, position: pos, reference: occ.reference}); throw err; }
    };
  } else {
    titre = `Rack ${rack} — emplacement ${pos} libre`;
    corps = `<div class="choix-emplacement" role="radiogroup" aria-label="Type de module">
        <label><input type="radio" name="e-type" value="carte" checked> Carte d'E/S</label>
        ${(m.communications || []).length ? `<label><input type="radio" name="e-type" value="com"> Module de communication</label>` : ""}</div>
      <div id="e-carte"><label for="e-ref">Carte</label><select id="e-ref">${["ET", "ST", "EA", "SA"].map(n => parNature(n).length ? `<optgroup label="${NAT[n]}">${parNature(n).map(x => `<option value="${esc(x.reference)}" data-nature="${x.nature}" data-voies="${x.voies}">${esc(x.reference)} — ${esc(x.signal || x.description)} · ${x.voies} voies</option>`).join("")}</optgroup>` : "").join("")}</select></div>
      <div id="e-com" hidden><label for="e-com-ref">Module</label><select id="e-com-ref">${opt(m.communications || [], "")}</select></div>
      <p class="aide-bloc">Les emplacements CPS (alimentation), du processeur et des modules de communication sont réservés : une carte ne peut pas y être posée.</p>`;
    action = async () => {
      const type = document.querySelector('input[name="e-type"]:checked')?.value;
      if (type === "com") return api("/api/materiel/action", {action: "installer_communication", rack, position: pos, reference: $("#e-com-ref").value});
      const o = $("#e-ref").selectedOptions[0];
      return api("/api/modules", {action: "ajouter", rack, position: pos, nature: o.dataset.nature, voies: o.dataset.voies, reference: o.value});
    };
  }
  const mod = ouvrirModale(`<div class="boite-tete"><h2>${esc(titre)}</h2><p>Toute modification remet le matériel « à valider ».</p></div>
    <div class="boite-corps"><div class="champs-emplacement">${corps}</div><div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied">${role === "communication" ? '<button class="danger" id="e-liberer">Libérer l\'emplacement</button>' : ""}<span class="gauche"></span><button data-fermer>Annuler</button><button class="prim" id="e-ok">${role === "libre" ? "Installer" : "Appliquer"}</button></div>`, true);
  mod.querySelectorAll('input[name="e-type"]').forEach(x => x.onchange = () => { const com = x.value === "com" && x.checked; mod.querySelector("#e-carte").hidden = com; mod.querySelector("#e-com").hidden = !com; });
  const fin = async msg => { fermerModale(); toast(msg); E.es = await api("/api/es"); rechargerMateriel(); };
  mod.querySelector("#e-ok").onclick = async () => { try { await action(mod.querySelector("#e-ref")?.value || ""); fin("Emplacement " + cle + " mis à jour : matériel à valider."); } catch (err) { mod.querySelector("#m-err").textContent = err.message; } };
  if (mod.querySelector("#e-liberer")) mod.querySelector("#e-liberer").onclick = async () => {
    try { await api("/api/materiel/action", {action: "retirer_communication", rack, position: pos}); fin("Emplacement " + cle + " libéré."); }
    catch (err) { mod.querySelector("#m-err").textContent = err.message; } };
}
function liaisonsComposition() {
  document.querySelectorAll("[data-emplacement]").forEach(x => {
    const ouvrir = () => modaleEmplacement(x.dataset.emplacement, x.dataset.role);
    // Poste de travail : un clic sélectionne (ou installe l'élément choisi dans le catalogue), le double-clic ou
    // Entrée ouvre la fenêtre de l'emplacement.
    const poste = !!document.querySelector("#pt-inspecteur");
    x.onclick = () => poste ? cliquerEmplacement(x) : ouvrir();
    x.ondblclick = () => { if (poste) ouvrir(); };
    x.onkeydown = ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); ouvrir(); } };
  });
  const envoyer = corps => agir(api("/api/materiel/action", {action: "config", ...corps}), "Choix enregistré : recalculez le matériel pour l'appliquer.").then(rechargerMateriel);
  document.querySelectorAll("[data-cfg]").forEach(x => x.onchange = () => envoyer({[x.dataset.cfg]: x.value}));
  document.querySelectorAll("[data-cfg-com]").forEach(x => x.onchange = () => envoyer({communication: [...document.querySelectorAll("[data-cfg-com]:checked")].map(y => y.value)}));
  document.querySelectorAll("[data-cfg-carte]").forEach(x => x.onchange = () => {
    const cartes = {}; document.querySelectorAll("[data-cfg-carte]").forEach(y => { if (y.value) cartes[y.dataset.cfgCarte] = y.value; });
    envoyer({cartes});
  });
  if ($("#m-nomenclature")) $("#m-nomenclature").onclick = () => telecharger("nomenclature");
}
// Îlot Advantys STB : composition dans l'ordre du logiciel Advantys (emplacement / nœud) et image d'E/S.
function blocIlotsSTB(prop) {
  return prop.racks.map(r => {
    const img = Object.fromEntries((r.image_es || []).map(x => [x.noeud, x]));
    const regs = x => !x ? "—" : !x.connu ? "format d'image non documenté" : [x.entree.length ? "entrées " + x.entree[0] + (x.entree.length > 1 ? "–" + x.entree[x.entree.length - 1] : "") : "", x.sortie.length ? "sorties " + x.sortie[0] + (x.sortie.length > 1 ? "–" + x.sortie[x.sortie.length - 1] : "") : ""].filter(Boolean).join(" · ") || "aucun registre";
    return `<div class="bloc"><div class="bloc-tete"><h2>Îlot ${r.numero} — ${esc(r.nim)}</h2><span class="aide">à saisir dans Advantys dans cet ordre, puis à télécharger dans le NIM</span></div>
      <table><thead><tr><th>Emplacement / nœud</th><th>Référence</th><th>Rôle</th><th>Embase</th><th>Registres Modbus (image d'E/S)</th></tr></thead><tbody>
      ${(r.composition || []).map(c => `<tr><td class="mono">${c.emplacement}/${c.noeud == null ? "-" : c.noeud}</td><td class="mono">${esc(c.reference)}</td><td>${esc(c.role)}</td><td class="mono">${esc(c.embase || "—")}</td><td class="mono">${c.noeud && c.noeud !== 127 ? esc(regs(img[c.noeud])) : "—"}</td></tr>`).join("")}</tbody></table>
      <p class="aide-bloc">Proposition indicative : la correspondance des registres avec les %MW de l'automate maître (scrutation BMX NOC) reste à établir ; aucune adresse n'est proposée.</p></div>`;
  }).join("");
}
// Règles de répartition (B3, B4) : groupes de secours proposés puis confirmés, rien n'est appliqué sans confirmation.
function blocRepartition(r) {
  const membres = g => g.map(x => `<span class="mono">${esc(x.repere)}</span>`).join(" / ");
  return `<div class="bloc"><div class="bloc-tete"><h2>Répartition des E/S</h2><span class="aide">bonnes pratiques : continuité de service et extension</span></div>
    <div class="champs-ligne"><label><input type="checkbox" id="rp-sep" ${r.separation_secours ? "checked" : ""}> Équipements secourus sur cartes distinctes</label>
      <label>Emplacements libres par rack <input type="number" id="rp-libres" min="0" max="6" value="${r.emplacements_libres_rack}" style="width:60px"></label></div>
    ${r.separation_secours ? `${r.groupes_secours.length ? `<h3>Groupes de secours confirmés</h3><ul class="rp-liste">${r.groupes_secours.map(g => `<li>${membres(g)} <button class="lien" data-rp-retirer="${esc(JSON.stringify(g.map(x => x.ident)))}">Retirer</button></li>`).join("")}</ul>` : `<p class="aide-bloc">Aucun groupe de secours confirmé.</p>`}
    ${r.groupes_secours_proposes.length ? `<h3>Groupes probables à confirmer</h3><ul class="rp-liste">${r.groupes_secours_proposes.map(g => `<li>${membres(g.membres)} <small>${esc(g.designation || g.type)}</small>
        <button data-rp-confirmer="${esc(JSON.stringify(g.membres.map(x => x.ident)))}">Confirmer</button><button class="lien" data-rp-refuser="${esc(JSON.stringify(g.membres.map(x => x.ident)))}">Refuser</button></li>`).join("")}</ul>` : ""}` : `<p class="aide-bloc">Séparation désactivée pour cet ouvrage.</p>`}
    <p class="aide-bloc">Les E/S déjà placées et validées ne sont jamais déplacées ; recalculez le matériel ou implantez les E/S sans voie pour appliquer les règles.</p></div>`;
}
function liaisonsRepartition() {
  const act = (corps, msg) => agir(api("/api/materiel/action", corps), msg).then(rechargerMateriel);
  if ($("#rp-sep")) $("#rp-sep").onchange = ev => act({action: "regles_repartition", separation_secours: ev.target.checked});
  if ($("#rp-libres")) $("#rp-libres").onchange = ev => act({action: "regles_repartition", emplacements_libres_rack: Number(ev.target.value)});
  document.querySelectorAll("[data-rp-confirmer]").forEach(b => b.onclick = () => act({action: "confirmer_groupe_secours", membres: JSON.parse(b.dataset.rpConfirmer)}, "Groupe de secours confirmé."));
  document.querySelectorAll("[data-rp-refuser]").forEach(b => b.onclick = () => act({action: "refuser_groupe_secours", membres: JSON.parse(b.dataset.rpRefuser)}, "Proposition écartée."));
  document.querySelectorAll("[data-rp-retirer]").forEach(b => b.onclick = () => act({action: "retirer_groupe_secours", membres: JSON.parse(b.dataset.rpRetirer)}, "Groupe retiré."));
}
/* Poste de travail matériel (16/11, 12 h) — comme les logiciels d'ingénierie (TIA Portal, Control Expert) :
   éditeur au centre (rack), catalogue à droite, inspecteur en bas (propriétés, voies, contrôles) de ce qui est
   sélectionné. On installe un élément du catalogue par clic puis clic sur un emplacement compatible, ou par
   glisser-déposer. Les commandes passent par les mêmes appels que la fenêtre de l'emplacement. */
const CAT_TYPES = {alim: "Alimentations", cpu: "Processeurs", com: "Communication", ET: "Entrées TOR", ST: "Sorties TOR", EA: "Entrées analogiques", SA: "Sorties analogiques"};
function elementsCatalogue(m) {
  const desc = x => x.description || [x.entree, x.puissance_w ? x.puissance_w + " W" : ""].filter(Boolean).join(", ");
  const g = [["alim", m.alimentations || []], ["cpu", m.processeurs || []], ["com", m.communications || []]]
    .map(([t, l]) => [t, l.map(x => ({type: t, reference: x.reference, description: desc(x)}))]);
  ["ET", "ST", "EA", "SA"].forEach(n => g.push([n, (m.cartes_catalogue || []).filter(x => x.nature === n)
    .map(x => ({type: "carte", nature: n, voies: x.voies, reference: x.reference, description: desc(x) || `${x.voies} voies`}))]));
  return g.filter(([, l]) => l.length);
}
const ROLE_CIBLE = {alim: ["alimentation"], cpu: ["processeur"], com: ["libre", "communication"], carte: ["libre"]};
function compatible(el, item) { return !!item && !!el.dataset.emplacement && (ROLE_CIBLE[item.type] || []).includes(el.dataset.role); }
async function installerDepuisCatalogue(el, item) {
  const [rack, position] = el.dataset.emplacement.split(".");
  try {
    if (item.type === "alim") await api("/api/materiel/action", {action: "config", alimentation: item.reference});
    else if (item.type === "cpu") await api("/api/materiel/action", {action: "config", processeur: item.reference});
    else if (item.type === "com") {
      const occ = el.dataset.role === "communication" ? el.querySelector("b")?.textContent : "";
      if (occ) await api("/api/materiel/action", {action: "retirer_communication", rack, position});
      try { await api("/api/materiel/action", {action: "installer_communication", rack, position, reference: item.reference}); }
      catch (err) { if (occ) await api("/api/materiel/action", {action: "installer_communication", rack, position, reference: occ}); throw err; }
    } else await api("/api/modules", {action: "ajouter", rack, position, nature: item.nature, voies: item.voies, reference: item.reference});
    E.catArme = null; E.selMat = el.dataset.emplacement;
    toast(`${item.reference} installé en ${el.dataset.emplacement} : matériel à valider.`);
    E.es = await api("/api/es"); rechargerMateriel();
  } catch (err) { toast(err.message, true); }
}
function cliquerEmplacement(el) {
  if (E.catArme && compatible(el, E.catArme)) return installerDepuisCatalogue(el, E.catArme);
  if (E.catArme) toast(`${E.catArme.reference} ne se pose pas sur cet emplacement (${el.dataset.role}).`, true);
  E.selMat = el.dataset.emplacement || el.dataset.carte; majSelectionMateriel();
}
function majCibles() {
  document.querySelectorAll(".rack .emplacement").forEach(x => x.classList.toggle("cible", compatible(x, E.catArme)));
  document.querySelectorAll("#pt-catalogue .cat-item").forEach(b => b.setAttribute("aria-pressed", String(!!E.catArme && b.dataset.ref === E.catArme.reference && b.dataset.type === E.catArme.type)));
  const aide = $("#pt-cat-aide");
  if (aide) aide.textContent = E.catArme ? `${E.catArme.reference} → cliquez un emplacement en surbrillance (Échap : annuler).` : "Choisissez un élément puis un emplacement, ou glissez-le sur le rack.";
}
function posteMateriel() {
  const m = E.mat, cat = $("#pt-catalogue"), ins = $("#pt-inspecteur");
  if (!cat || !ins) return;
  const equipable = !!document.querySelector(".rack [data-emplacement]");
  const groupes = annoterCatalogue(elementsCatalogue(m));
  // Le rack d'abord (comme la vue des appareils) ; plateforme et réserve juste en dessous.
  const bandeau = document.querySelector("#pt-editeur .bandeau-materiel"), onglets = $("#onglets-mat");
  if (bandeau && onglets) onglets.before(bandeau);
  cat.innerHTML = `<div class="pt-tete"><h2>Catalogue</h2><span class="aide">${esc(m.plateforme || "")}</span></div>
    <label class="pt-recherche"><input type="search" id="pt-cat-q" placeholder="Filtrer : référence, description…" aria-label="Filtrer le catalogue" value="${esc(E.catQ || "")}"></label>
    <p class="pt-cat-aide" id="pt-cat-aide"></p>
    <div class="pt-cat-liste">${groupes.length ? groupes.map(([t, l]) => `<details class="cat-groupe" ${E.catFerme && E.catFerme[t] ? "" : "open"} data-groupe="${t}"><summary>${CAT_TYPES[t]} <span class="pt-compte">${l.length}</span></summary>
      ${l.map(x => `<button type="button" class="cat-item" draggable="${equipable}" data-type="${x.type}" data-ref="${esc(x.reference)}" ${x.nature ? `data-nature="${x.nature}" data-voies="${x.voies}"` : ""} aria-pressed="false" title="${esc(x.reference + " — " + x.description)}">
        <b class="mono">${esc(x.reference)}</b>${badgeCatalogue(x)}<small>${esc(x.description)}</small></button>`).join("")}</details>`).join("")
      : '<div class="vide-bloc">Aucun catalogue matériel pour cette plateforme.</div>'}</div>
    ${equipable ? "" : '<p class="pt-cat-aide">Catalogue en consultation : ce rack ne s\'équipe pas emplacement par emplacement.</p>'}`;
  const item = b => ({type: b.dataset.type, reference: b.dataset.ref, nature: b.dataset.nature, voies: b.dataset.voies});
  const filtrer = () => { const q = (E.catQ || "").toLowerCase();
    cat.querySelectorAll(".cat-item").forEach(b => b.hidden = !!q && !b.title.toLowerCase().includes(q)); };
  cat.querySelector("#pt-cat-q").oninput = ev => { E.catQ = ev.target.value; filtrer(); };
  cat.querySelectorAll(".cat-groupe").forEach(g => g.ontoggle = () => { (E.catFerme ||= {})[g.dataset.groupe] = !g.open; });
  cat.querySelectorAll(".cat-item").forEach(b => {
    b.onclick = () => { if (!equipable) return; const it = item(b);
      E.catArme = E.catArme && E.catArme.reference === it.reference && E.catArme.type === it.type ? null : it; majCibles(); };
    b.ondragstart = ev => { E.catArme = item(b); ev.dataTransfer.setData("text/plain", b.dataset.ref); ev.dataTransfer.effectAllowed = "copy"; majCibles(); };
    b.ondragend = () => { document.querySelectorAll(".emplacement.survol").forEach(x => x.classList.remove("survol")); };
  });
  document.querySelectorAll(".rack [data-emplacement]").forEach(el => {
    el.ondragover = ev => { if (compatible(el, E.catArme)) { ev.preventDefault(); el.classList.add("survol"); } };
    el.ondragleave = () => el.classList.remove("survol");
    el.ondrop = ev => { ev.preventDefault(); el.classList.remove("survol"); if (compatible(el, E.catArme)) installerDepuisCatalogue(el, E.catArme); };
  });
  document.querySelectorAll(".rack [data-carte]").forEach(b => b.onclick = () => { E.selMat = b.dataset.carte; E.ongletInsp = "voies"; majSelectionMateriel(); });
  if (!document.body.dataset.echapPoste) { document.body.dataset.echapPoste = "1";
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && E.catArme && $("#modale").hidden) { E.catArme = null; majCibles(); } }); }
  filtrer(); majCibles(); majSelectionMateriel();
}
function majSelectionMateriel() {
  const ins = $("#pt-inspecteur"); if (!ins) return;
  const m = E.mat, d = E.es, cle = E.selMat || "";
  const el = cle ? document.querySelector(`.rack [data-emplacement="${CSS.escape(cle)}"], .rack [data-carte="${CSS.escape(cle)}"]`) : null;
  document.querySelectorAll(".rack .emplacement.selection").forEach(x => x.classList.remove("selection"));
  if (el) el.classList.add("selection");
  const carte = el && el.dataset.carte ? d.modules.find(x => x.module === el.dataset.carte) : null;
  const ligne = (k, v) => ({libelle: k, html: v});       // lot 5c : grille de propriétés (Composants.grille)
  let titre, props, actions = "";
  if (carte) {
    titre = `Carte ${esc(carte.module)} — ${esc(carte.reference)}`;
    const info = (m.cartes_catalogue || []).find(x => x.reference === carte.reference) || {};
    props = [{titre: "Carte d'E/S", proprietes: [ligne("Emplacement", `<span class="mono">${esc(carte.module)}</span>`), ligne("Référence", `<span class="mono">${esc(carte.reference)}</span>`),
      ligne("Nature", `<span class="tag p-${carte.nature}">${carte.nature}</span> ${carte.voies} voies`), ...(info.description ? [ligne("Description", esc(info.description))] : [])]},
      {titre: "Occupation", proprietes: [ligne("Voies occupées", `${carte.occupees} / ${carte.voies}`), ligne("Réserve", `${carte.reserve} voie(s) · ${Math.round(carte.taux * 100)} %${carte.sous_seuil && carte.occupees ? ' <span class="badge b-al">sous le seuil</span>' : ""}`)]}];
    actions = `<button id="pt-carte">Modifier la carte…</button>`;
  } else if (el) {
    const role = el.dataset.role, ref = el.querySelector("b")?.textContent || "";
    const R = {alimentation: "Alimentation (emplacement CPS)", processeur: "Processeur", communication: "Module de communication", libre: "Emplacement libre"};
    titre = `Rack ${esc(cle.split(".")[0])} — ${role === "alimentation" ? "CPS" : "emplacement " + esc(cle.split(".")[1])}`;
    props = [{titre: "Emplacement", proprietes: [ligne("Rôle", R[role] || role), ...(role !== "libre" ? [ligne("Module", `<span class="mono">${esc(ref)}</span>`)] : []),
      ligne("Peut recevoir", role === "libre" ? "carte d'E/S ou module de communication" : role === "communication" ? "module de communication (remplacement) ou rien" : R[role])]}];
    actions = `<button class="${role === "libre" ? "prim" : ""}" id="pt-modifier">${role === "libre" ? "Installer…" : "Changer…"}</button>`;
  } else {
    titre = "Rack";
    const racks = racksAffiches(m, d.modules);
    props = [{titre: "Configuration", proprietes: [ligne("Plateforme", esc(m.plateforme || "")), ligne("Racks", racks.map(r => `<span class="mono">${esc(r.reference)}</span>`).join(", ") || "—"),
      ligne("Cartes d'E/S", String(d.modules.length)), ligne("Matériel", m.materiel_valide ? '<span class="badge b-ok">validé</span>' : '<span class="badge b-al">à valider</span>')]}];
  }
  const v = carte ? voiesCarte(carte.module) : null;
  let onglet = E.ongletInsp || "props";
  if (onglet !== "props" && !v) onglet = "props";
  ins.innerHTML = `<div class="pt-tete"><div class="pt-onglets" role="tablist" aria-label="Inspecteur">
      <button role="tab" data-pt-onglet="props" aria-selected="${onglet === "props"}">Propriétés</button>
      ${v ? `<button role="tab" data-pt-onglet="voies" aria-selected="${onglet === "voies"}">Voies et E/S</button>` : ""}
      </div>
      <h2 class="pt-titre" title="${esc(String(titre).replace(/<[^>]*>/g, ""))}">${titre}</h2><div class="droite">${actions}</div></div>
    <div class="pt-corps">
      <div data-pt-panneau="props" ${onglet === "props" ? "" : "hidden"}><div class="pt-props">${Composants.grille(props)}</div>
        ${!el ? '<p class="pt-cat-aide">Sélectionnez un emplacement du rack pour voir ses propriétés et, pour une carte, ses voies.</p>' : ""}</div>
      ${v ? `<div data-pt-panneau="voies" ${onglet === "voies" ? "" : "hidden"}><p class="pt-resume">${v.resume}</p>${v.table}<div class="erreur-form"></div></div>` : ""}
    </div>`;
  ins.querySelectorAll("[data-pt-onglet]").forEach(t => t.onclick = () => { E.ongletInsp = t.dataset.ptOnglet;
    ins.querySelectorAll("[data-pt-onglet]").forEach(x => x.setAttribute("aria-selected", String(x === t)));
    ins.querySelectorAll("[data-pt-panneau]").forEach(p => p.hidden = p.dataset.ptPanneau !== t.dataset.ptOnglet); });
  Coque.fleches(ins.querySelector(".pt-onglets"));
  if (v) v.brancher(ins.querySelector('[data-pt-panneau="voies"]'), null);
  if ($("#pt-carte")) $("#pt-carte").onclick = () => modaleModules(carte.module);
  if ($("#pt-modifier")) $("#pt-modifier").onclick = () => modaleEmplacement(el.dataset.emplacement, el.dataset.role);
}
/* Matériel pas encore calculé (retour du 16/11, 13 h 40 : « trop d'informations, ça fait peur ») : l'écran
   n'affiche qu'un cadre de démarrage — besoin, plateforme, alimentation, processeur, un bouton. Rack, catalogue,
   inspecteur et onglets n'apparaissent qu'une fois le matériel calculé. Les listes de choix sont celles du bloc
   de composition, déplacées (mêmes éléments, mêmes événements). */
function demarrageMateriel({m, d, prop, cables}) {
  const section = document.querySelector("#vue > .contenu.poste-travail"), ed = $("#pt-editeur");
  if (!section || !ed) return;
  section.classList.add("etat-vide");
  const nat = {ET: "entrée(s) TOR", ST: "sortie(s) TOR", EA: "entrée(s) analogique(s)", SA: "sortie(s) analogique(s)"};
  const parNature = ["ET", "ST", "EA", "SA"].map(n => [n, cables.filter(p => p.point === n).length]).filter(x => x[1]);
  const possible = !!(prop && prop.applicable) && !m.blocage;
  const carte = document.createElement("div");
  carte.className = "demarrage-materiel";
  carte.innerHTML = `<h1>Configurer le matériel</h1>
    <p class="dm-intro">${cables.length ? `OGIAS propose les racks et les cartes pour vos <b>${cables.length} E/S câblées</b> : ${parNature.map(([n, k]) => `${k} ${nat[n]}`).join(", ")}.` : "Aucune E/S câblée pour l'instant."}
      Vous pourrez ensuite tout ajuster sur le rack.</p>
    ${m.blocage ? `<div class="dm-bloque"><b>Pas encore possible :</b> ${esc(m.blocage)} <button class="lien" data-nav="#/es">Aller à la liste des E/S</button></div>` : ""}
    <ol class="dm-etapes">
      <li><span class="dm-num">1</span><div><b>Plateforme</b><span class="dm-valeur mono">${m.automate ? esc(m.plateforme || "—") : "—"}</span>
        ${m.automate ? `<small>d'après la source d'acquisition « ${esc(m.automate)} »</small>`
          : `<small class="dm-al">Source d'acquisition non renseignée : choisissez-la dans la fiche de l'ouvrage. OGIAS ne suppose aucune gamme.</small> <button class="lien" id="dm-source">Renseigner la source</button>`}</div></li>
      <li class="dm-choix" data-dm="alimentation"><span class="dm-num">2</span><div><b>Alimentation</b><small>facultatif : sinon l'emplacement reste « à choisir »</small></div></li>
      <li class="dm-choix" data-dm="processeur"><span class="dm-num">3</span><div><b>Processeur</b><small>facultatif : sinon d'après la fiche de l'ouvrage</small></div></li>
      <li class="dm-choix" data-dm="reserve"><span class="dm-num">4</span><div><b>Réserve de voies par carte</b><small>20 % au moins, pour les extensions futures</small></div></li>
    </ol>
    <div class="dm-action"><button class="prim grand" id="m-demarrer" ${possible ? "" : "disabled"}>Calculer le matériel</button>
      <span class="aide">Rien n'est validé tant que vous ne le décidez pas.</span></div>`;
  ed.prepend(carte);
  // Listes d'alimentation et de processeur : déplacées depuis le bloc de composition
  ["alimentation", "processeur"].forEach(k => { const sel = document.querySelector(`[data-cfg="${k}"]`), li = carte.querySelector(`[data-dm="${k}"]`);
    if (sel && li) li.appendChild(sel); else if (li) li.remove(); });
  const res = document.querySelector("#m-reserve")?.closest(".champ-unite"), liRes = carte.querySelector('[data-dm="reserve"]');
  if (res && liRes) liRes.appendChild(res); else if (liRes) liRes.remove();
  // Répartition (équipements secourus, emplacements libres) : elle oriente le calcul, donc elle reste ici,
  // repliée sauf si des groupes de secours attendent une confirmation.
  const rp = document.querySelector("#rp-sep")?.closest(".bloc");
  if (rp) { const det = document.createElement("details"); det.className = "dm-options";
    const aConfirmer = (m.repartition?.groupes_secours_proposes || []).length;
    det.open = aConfirmer > 0 || E.dmOptionsOuvert === true;
    det.innerHTML = `<summary>Répartition des E/S${aConfirmer ? ` <span class="badge b-al">${aConfirmer} groupe(s) de secours à confirmer</span>` : " (équipements secourus, emplacements libres)"}</summary>`;
    det.appendChild(rp); carte.querySelector(".dm-action").before(det);
    det.ontoggle = () => { E.dmOptionsOuvert = det.open; }; }
  carte.querySelector("#m-demarrer").onclick = () => $("#m-calc").click();
  const src = carte.querySelector("#dm-source");
  if (src) src.onclick = () => { E.ficheOuverte = true; E.sel = {nature: "ouvrage", valeur: ""}; naviguer("#/inventaire"); };
}
/* Retour du 16/11 (11 h 03) : écran matériel trop chargé. Le rack reste en tête ; une seule « prochaine
   action » ; la suite est rangée en trois onglets (voies des E/S, réglages du calcul, nomenclature et
   livrables). Tous les blocs, identifiants et commandes restent dans la page (attribut hidden). */
const ONGLETS_MAT = [{id: "voies", titre: "Voies des E/S"}, {id: "reglages", titre: "Réglages du calcul"}, {id: "livrables", titre: "Nomenclature et livrables"}];
function parcoursMateriel({m, rien, sansVoie, aValider, prop}) {
  const ong = id => () => montrer(id, true);
  let a;
  if (m.blocage) a = null;
  else if (rien) a = {cls: "info", texte: prop && prop.applicable ? "Choisissez si besoin l'alimentation et le processeur (onglet « Réglages du calcul »), puis calculez le matériel." : "Le matériel sera proposé une fois la liste des E/S validée.",
                      bouton: prop && prop.applicable ? ["Calculer le matériel", () => $("#m-calc").click()] : null};
  else if (sansVoie) a = {cls: "al", texte: `${sansVoie} E/S câblée(s) sans voie : implantez-les sur les cartes du rack.`, bouton: ["Implanter les E/S", () => $("#m-impl").click()], disabled: () => $("#m-impl").disabled};
  else if (aValider) a = {cls: "al", texte: `${aValider} voie(s) proposée(s) : vérifiez-les puis validez-les.`, bouton: ["Voir les voies", ong("voies")]};
  else if (!m.materiel_valide) a = {cls: "info", texte: "Toutes les E/S ont une voie validée : validez le matériel.", bouton: ["Valider le matériel", () => $("#m-valider").click()]};
  else a = {cls: "ok", texte: "Matériel validé : nomenclature et livrables disponibles.", bouton: ["Nomenclature et livrables", ong("livrables")]};
  const zone = $("#pa-materiel");
  if (a) { zone.className = `prochaine-action bandeau-synthese pa-${a.cls}`; zone.setAttribute("role", "status");
    zone.innerHTML = `<span class="pa-etiq">${a.cls === "ok" ? "Terminé" : "Prochaine action"}</span><span class="pa-texte">${esc(a.texte)}</span>${a.bouton ? `<button class="${a.cls === "ok" ? "" : "prim"}" id="pa-bouton">${esc(a.bouton[0])}</button>` : ""}`;
    if (a.bouton) { $("#pa-bouton").onclick = a.bouton[1]; if (a.disabled && a.disabled()) $("#pa-bouton").disabled = true; } }
  else zone.remove();
  function montrer(id, choisi) {
    if (choisi) E.ongletMat = id;
    document.querySelectorAll("[data-panneau-mat]").forEach(p => p.hidden = p.dataset.panneauMat !== id);
    document.querySelectorAll("[data-onglet-mat]").forEach(t => { t.classList.toggle("on", t.dataset.ongletMat === id); t.setAttribute("aria-selected", String(t.dataset.ongletMat === id)); });
  }
  document.querySelectorAll("[data-onglet-mat]").forEach(t => t.onclick = ong(t.dataset.ongletMat));
  $("#onglets-mat").onkeydown = ev => {
    if (!["ArrowLeft", "ArrowRight"].includes(ev.key)) return;
    const i = ONGLETS_MAT.findIndex(o => o.id === document.querySelector("[data-onglet-mat].on").dataset.ongletMat);
    const j = ONGLETS_MAT[(i + (ev.key === "ArrowRight" ? 1 : ONGLETS_MAT.length - 1)) % ONGLETS_MAT.length].id;
    montrer(j, true); document.querySelector(`[data-onglet-mat="${j}"]`).focus(); };
  montrer(ONGLETS_MAT.some(o => o.id === E.ongletMat) ? E.ongletMat : (rien ? "reglages" : "voies"), false);
}
function vueMateriel() {
  const d = E.es, m = E.mat, b = d.bilan, prop = m.proposition, f = E.filtreES, q = (E.rechercheES || "").toLowerCase();
  const cables = d.points.filter(p => p.raccordement !== "Communication");
  const places = cables.filter(p => p.adresse), aValider = places.filter(p => !p.validee);
  const pts = cables.filter(p => !q || (p.nom + " " + p.pcf + " " + (p.adresse || "")).toLowerCase().includes(q))
                    .filter(p => !f || (f === "PLACER" ? !p.adresse : f === "VOIE" ? (p.adresse && !p.validee) : p.point === f));
  const rien = !d.modules.length;
  const nature = n => ({ET: "entrées TOR", ST: "sorties TOR", EA: "entrées analogiques", SA: "sorties analogiques"})[n];
  const besoins = prop ? prop.besoins.filter(x => x.es) : [];
  const s4w = m.plateforme === "S4W";
  const differe = prop && prop.applicable && d.modules.length && JSON.stringify(prop.modules.map(x => `${x.rack}.${x.position}:${x.reference}`)) !== JSON.stringify(d.modules.map(x => `${x.module}:${x.reference}`));
  Coque.ruban(null);                      // lot 5c : retire les anciennes commandes avant de redessiner l'écran
  $("#vue").innerHTML = `<section class="contenu poste-travail" data-poste="materiel"><div class="poste-grille"><div class="poste-editeur" id="pt-editeur">
   <div class="titre"><div><h1>Matériel automate</h1><div class="sous">Proposé à partir des E/S validées, ${Math.round(m.reserve_min * 100)} % de réserve par carte · cliquez un emplacement du rack pour l'équiper</div></div>
     <div class="actions">${m.materiel_valide ? '<span class="badge b-ok grand">Matériel validé</span><button id="m-deval">Repasser à valider</button>'
       : `<button class="${rien ? "" : "prim"}" id="m-valider" ${rien ? "disabled" : ""}>Valider le matériel</button>`}</div></div>
   <div class="bandeau-materiel ${s4w ? "v31-platform-sofrel" : ""}">
     <div><span class="etiq">Plateforme</span><b>${esc(m.plateforme)}</b><small>${m.automate ? "fiche ouvrage : " + esc(m.automate) : "automate non renseigné"}</small></div>
     ${s4w ? `<div><span class="etiq">Poste de télégestion</span><b>${esc(prop && prop.racks[0] ? prop.racks[0].reference : "—")}</b><small>boîtier proposé</small></div>`
       : `<div><span class="etiq" title="Modèle de carte retenu par le calcul automatique pour chaque nature d'E/S. Une carte se change ensuite en cliquant son emplacement dans le rack.">Cartes du calcul automatique</span><select id="m-profil" aria-label="Cartes utilisées par le calcul automatique">${m.profils.map(x => `<option value="${esc(x.code)}" ${x.code === m.profil ? "selected" : ""}>${esc(x.libelle)}</option>`).join("")}</select></div>`}
     <div class="reglage-reserve"><label class="etiq" for="m-reserve">Réserve par carte</label><span class="champ-unite"><input type="number" id="m-reserve" min="20" max="90" step="5" value="${Math.round(m.reserve_min * 100)}" aria-describedby="m-reserve-aide"><span>%</span></span><small id="m-reserve-aide">20 % au moins</small></div>
     <div class="droite"><button class="${rien ? "prim" : ""}" id="m-calc" ${prop && prop.applicable ? "" : "disabled"} title="${s4w ? "Proposition indicative pour un poste S4W" : ""}">${rien ? "Calculer le matériel" : "Recalculer le matériel"}</button><button id="m-cartes">Ajuster les cartes…</button></div>
   </div>
   <div id="pa-materiel"></div>
   ${m.remarque_plateforme ? `<div class="avert">${esc(m.remarque_plateforme)}${m.plateforme === "Non décrite" && m.automate ? ` <button type="button" class="lien" id="m-declarer-gamme">Déclarer la gamme de cet automate…</button>` : ""}</div>` : ""}
   ${m.blocage ? `<div class="alerte-bloc"><b>Calcul impossible :</b> ${esc(m.blocage)} <button class="lien" data-nav="#/es">Aller à la liste des E/S</button></div>` : ""}
   ${differe ? `<div class="avert">Les cartes retenues diffèrent de la proposition actuelle (densité ou E/S modifiées). « Recalculer le matériel » applique la proposition.</div>` : ""}
   <div class="bloc"><div class="bloc-tete"><h2>Racks</h2><span class="aide">${rien ? "aucune carte retenue" : `${d.modules.length} carte(s) · cliquez un emplacement pour l'inspecter, double-cliquez pour le changer`}</span>
     <span class="legende"><i class="l-ok"></i>réserve respectée <i class="l-al"></i>sous la réserve <i class="l-err"></i>dépassement</span></div>
     ${s4w && prop && prop.racks.length ? `<p class="aide-bloc"><b>Proposition indicative S4W</b> — voies intégrées au boîtier puis modules d'extension (la CPU est intégrée au boîtier).</p>`
         + prop.racks.map(r => vueRack(r, prop.modules.map(x => ({module: `${x.rack}.${x.position}`, nature: x.nature, voies: x.voies, reference: x.reference, occupees: 0, reserve: x.voies, taux: 1, sous_seuil: false})))).join("") : ""}
     ${rien ? (s4w ? "" : `<div class="vide-bloc">${prop ? "Cliquez sur « Calculer le matériel » : OGIAS propose les racks et les cartes à partir des E/S validées." : "Le matériel sera proposé une fois la liste des E/S validée."}</div>`)
       : (s4w ? `<p class="aide-bloc"><b>Matériel actuellement retenu</b></p>` : "") + racksAffiches(m, d.modules).map((r, _i, t) => vueRack(r, d.modules, t.length > 1)).join("")}
     <p class="note">${esc(m.statut_catalogue)}</p></div>
   ${m.plateforme === "STB" && prop ? blocIlotsSTB(prop) : ""}
   <div class="onglets-ecran" role="tablist" aria-label="Suite du matériel" id="onglets-mat">
     ${ONGLETS_MAT.map((o, i) => `<button role="tab" id="onglet-mat-${o.id}" data-onglet-mat="${o.id}" aria-controls="panneau-mat-${o.id}"><span class="oe-num">${i + 1}</span><span class="oe-titre" title="${esc(o.titre.replace(/<[^>]*>/g, ""))}">${o.titre}</span><span class="oe-etat ${o.id === "voies" && (cables.length > places.length || aValider.length) ? "al" : ""}">${
       o.id === "voies" ? (cables.length > places.length ? `${cables.length - places.length} E/S sans voie` : aValider.length ? `${aValider.length} voie(s) à valider` : `${places.length} E/S placée(s)`)
       : o.id === "reglages" ? "alimentation, processeur, réserve" : `${(m.nomenclature || []).length} référence(s)`}</span></button>`).join("")}</div>
   <div class="panneau-mat" id="panneau-mat-reglages" data-panneau-mat="reglages" role="tabpanel" aria-labelledby="onglet-mat-reglages">
   ${blocComposition(m)}
   <div class="grille-2">
     <div class="bloc"><div class="bloc-tete"><h2>Besoin calculé</h2><span class="aide">${cables.length} E/S câblées · ${b.communication || 0} par communication</span></div>
     ${besoins.length ? `<table data-o-tableau><thead><tr><th>Nature</th><th class="num">E/S</th><th>Carte proposée</th><th class="num">Voies utiles</th><th class="num">Cartes</th><th class="num">Réserve</th></tr></thead><tbody>
       ${besoins.map(x => `<tr><td><span class="tag p-${x.nature}">${x.nature}</span> ${nature(x.nature)}</td><td class="num">${x.es}</td><td>${esc(x.reference)}</td><td class="num">${x.utilisables} / ${x.voies}</td><td class="num"><b>${x.cartes}</b></td><td class="num">${Math.round(x.reserve * 100)} %</td></tr>`).join("")}</tbody></table>`
       : `<div class="vide-bloc">${m.blocage ? "Validez la liste des E/S pour obtenir le besoin." : "Aucune E/S câblée."}</div>`}
     ${prop && prop.remarques.length ? `<ul class="remarques">${prop.remarques.map(r => `<li>${esc(r)}</li>`).join("")}</ul>` : ""}</div>
     ${m.repartition ? blocRepartition(m.repartition) : ""}
   </div></div>
   <div class="panneau-mat" id="panneau-mat-voies" data-panneau-mat="voies" role="tabpanel" aria-labelledby="onglet-mat-voies">
     <div class="bloc"><div class="bloc-tete"><h2>Implantation</h2><span class="aide">voies et adresses des E/S câblées</span></div>
       <div class="chiffres c3">${cables.length > places.length ? pastille("PLACER", cables.length - places.length, "E/S sans voie", "al", f) : ""}${aValider.length ? pastille("VOIE", aValider.length, "voies à valider", "al", f) : ""}${places.length > aValider.length ? pastille("", places.length - aValider.length, "voies validées", "ok", "x") : ""}</div>
       <div class="boutons-ligne"><button class="prim" id="m-impl" ${rien || !(cables.length - places.length) ? "disabled" : ""}>Implanter les E/S sans voie</button><button id="m-lib" ${aValider.length ? "" : "disabled"}>Libérer les voies non validées</button></div>
       <p class="aide-bloc">Les E/S d'un même équipement restent groupées sur une carte. Une E/S validée sur sa voie ne bouge plus.</p></div>
   <div class="bloc"><div class="bloc-tete"><h2>Liste des E/S par voie</h2><input id="x-q" type="search" placeholder="Rechercher une E/S, une adresse…" value="${esc(E.rechercheES || "")}" style="width:260px" aria-label="Rechercher">
     ${f ? '<button class="lien" id="x-tout">Tout afficher</button>' : ""}<span class="aide">${pts.length} / ${cables.length}</span>
     <div class="droite"><button id="x-val-tout" ${pts.some(p => p.adresse && !p.validee) ? "" : "disabled"}>Valider les voies affichées</button><button class="prim" id="x-val" disabled>Valider la sélection</button></div></div>
   ${cables.length ? `<div class="defile"><table class="t-es"><thead><tr><th style="width:28px"><input type="checkbox" id="x-coche-tout" aria-label="Tout sélectionner"></th><th>Repère</th><th>Point</th><th>Nom de l'E/S</th><th>Carte.voie</th><th>Adresse</th><th>Voie</th></tr></thead><tbody>
   ${pts.map(p => { const i = d.points.indexOf(p); return `<tr class="cliquable" data-i="${i}"><td><input type="checkbox" class="x-coche" value="${i}" ${p.adresse ? "" : "disabled"} aria-label="Sélectionner ${esc(p.nom)}"></td><td class="mono">${esc(p.pcf)}</td>
     <td><span class="tag p-${p.point}">${p.point}</span></td><td class="mono">${esc(p.nom)}</td><td class="mono">${p.module ? esc(p.module + "." + String(p.voie).padStart(2, "0")) : '<span class="vide">—</span>'}</td>
     <td class="mono">${p.adresse ? esc(p.adresse) : '<span class="vide">à placer</span>'}</td>
     <td>${!p.adresse ? '<span class="badge b-n">sans voie</span>' : p.validee ? '<span class="badge b-ok">validée</span>' : '<span class="badge b-al">proposée</span>'}</td></tr>`; }).join("")}</tbody></table></div>` : '<div class="vide-bloc">Aucune E/S câblée.</div>'}
   </div></div>
   <div class="panneau-mat" id="panneau-mat-livrables" data-panneau-mat="livrables" role="tabpanel" aria-labelledby="onglet-mat-livrables">
   ${blocNomenclature(m) || '<div class="bloc"><div class="vide-bloc">La nomenclature de commande apparaît une fois le matériel calculé.</div></div>'}
   <div class="bloc livrables"><div class="bloc-tete"><h2>Livrables matériel</h2></div>
     <div class="boutons-ligne"><button id="m-livrables" type="button" data-nav="#/recette">Ouvrir les livrables (Recette)</button>
     <span class="aide">Les fichiers (E/S par carte, liste d'E/S, cartes d'E/S, exports Control Expert) se téléchargent dans Recette et livrables, après les contrôles de la livraison.${places.length < cables.length ? ` ${cables.length - places.length} E/S n'ont pas encore de voie : elles y figureront sans adresse.` : ""}</span></div></div></div>
  </div>
  <aside class="poste-catalogue" id="pt-catalogue" aria-label="Catalogue matériel"></aside>
  <div class="poste-inspecteur" id="pt-inspecteur" aria-label="Inspecteur"></div></div>
  </section>`;
  parcoursMateriel({m, rien, sansVoie: cables.length - places.length, aValider: aValider.length, prop});
  brancherListeES(pts, "voie");
  const appliquer = () => agir(api("/api/materiel/action", {action: "appliquer"})).then(() => { toast("Matériel proposé appliqué : à vérifier puis valider."); rechargerMateriel(); });
  $("#m-calc").onclick = () => rien ? appliquer() : confirmer("Recalculer le matériel ?", "Les cartes actuelles sont remplacées par la proposition. C'est refusé si des E/S occupent déjà des voies : libérez-les d'abord.", "Recalculer", appliquer);
  // Retour du 16/11 (15 h 08) : réserve réglable ici, 20 % au moins (le moteur refuse en dessous).
  if ($("#m-reserve")) $("#m-reserve").onchange = ev => {
    const v = Number(ev.target.value);
    if (!(v >= 20 && v <= 90)) { toast("Réserve par carte : entre 20 et 90 %.", true); ev.target.value = Math.round(m.reserve_min * 100); return; }
    agir(api("/api/modules", {action: "reserve", taux: v / 100}), `Réserve de ${v} % par carte : ${rien ? "elle sera appliquée au calcul" : "recalculez ou réimplantez pour l'appliquer"}.`).then(rechargerMateriel, rechargerMateriel);
  };
  if ($("#m-profil")) $("#m-profil").onchange = ev => agir(api("/api/materiel/action", {action: "profil", profil: ev.target.value})).then(rechargerMateriel);
  $("#m-cartes").onclick = () => modaleModules();
  if ($("#m-declarer-gamme")) $("#m-declarer-gamme").onclick = () => { E.gammePourAutomate = m.automate; location.hash = "#/standards"; };
  document.querySelectorAll("[data-carte]").forEach(x => x.onclick = () => modaleVoiesCarte(x.dataset.carte));
  if ($("#m-valider")) $("#m-valider").onclick = () => agir(api("/api/materiel/action", {action: "valider"})).then(() => { toast("Matériel validé."); rechargerMateriel(); });
  if ($("#m-deval")) $("#m-deval").onclick = () => agir(api("/api/materiel/action", {action: "valider", valide: false})).then(rechargerMateriel);
  $("#m-impl").onclick = async () => {
    const a = await agir(api("/api/modules", {action: "apercu"}));
    const manq = Object.entries(a.manquantes).map(([k, v]) => `${v} ${k}`).join(", ");
    confirmer(`Implanter ${a.affectees} E/S ?`, `Chaque E/S câblée sans voie reçoit une voie proposée, équipement par équipement, en gardant la réserve.` + (manq ? ` Sans voie possible : ${manq} — ajoutez des cartes.` : ""),
      "Implanter", async () => { const r = await agir(api("/api/modules", {action: "implanter"})); toast(`${r.affectees} E/S placée(s).`); rechargerMateriel(); });
  };
  $("#m-lib").onclick = () => confirmer("Libérer les voies non validées ?", "Les E/S dont la voie n'est pas validée perdent leur carte, leur voie et leur adresse. Les voies validées restent.", "Libérer",
    async () => { const r = await agir(api("/api/modules", {action: "liberer"})); toast(`${r.liberees} voie(s) libérée(s).`); rechargerMateriel(); });
  liaisonsRepartition();
  liaisonsComposition();
  posteMateriel();
  if (rien && (["M340", "M580"].includes(m.plateforme) || !m.automate)) demarrageMateriel({m, d, prop, cables});
  // Retour du 18/11 (16 h 21) : les téléchargements sont dans Recette et livrables, seul endroit où l'on livre.
  $("#m-livrables").onclick = () => { location.hash = "#/recette"; };
  rubanMateriel();
}
/* Lot 5c : ruban de l'écran Matériel. Les commandes du titre, du bandeau, de l'onglet des voies et de celui des
   livrables (avant : barre « Autres actions » et boutons dispersés) sont rangées par tâche. Les téléchargements
   sont dans Recette (retour du 18/11) : le groupe « Livrables » n'y renvoie que. Boutons déplacés,
   jamais recréés. Matériel pas encore calculé : pas de ruban, seul le cadre de démarrage s'affiche (13 h 40). */
function rubanMateriel() {
  if (document.querySelector("#vue .etat-vide")) return Coque.ruban(null);
  const id = x => document.getElementById(x);
  Coque.ruban([
    {nom: "Matériel", commandes: [{el: id("m-calc"), icone: "carte", grand: true},
      {el: id("m-valider"), icone: "valider", grand: true}, {el: id("m-deval"), icone: "valider", grand: true},
      {el: id("m-cartes"), icone: "modifier", libelle: "Ajuster les cartes"}]},
    {nom: "Voies des E/S", commandes: [{el: id("m-impl"), icone: "es", libelle: "Implanter les E/S sans voie"},
      {el: id("m-lib"), icone: "supprimer", libelle: "Libérer les voies non validées"},
      {el: id("x-val"), icone: "valider"}, {el: id("x-val-tout"), icone: "valider", libelle: "Valider les voies affichées"}]},
    {nom: "Livrables", commandes: [{el: id("m-livrables"), icone: "recette", grand: true, libelle: "Livrables"}]}]);
  document.querySelectorAll("#vue .boutons-ligne, #vue .bloc-tete .droite").forEach(x => {
    if (!x.querySelector("button")) x.style.display = "none"; });
}
/* Import du référentiel depuis Excel : contrôle, aperçu des différences, application avec motif. */
function modaleImportReferentiel() {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Importer le fichier modifié (référentiel)</h2>
    <p>Classeur exporté depuis OGIAS (« Exporter pour modifier »), puis modifié. Il est entièrement contrôlé (onglet et
    ligne de chaque erreur) et comparé : rien n'est modifié avant « Intégrer au brouillon ». S'il n'y a pas de brouillon,
    il est créé à ce moment-là. La révision publiée et les ouvrages ne changent qu'à la publication.</p></div>
    <div class="boite-corps"><div class="v30-file-select"><label for="rx-f" class="v30-file-button">Choisir un classeur Excel…</label><input type="file" id="rx-f" accept=".xlsx" aria-label="Sélectionner un classeur Excel"><span id="rx-file-name" role="status" aria-live="polite">Aucun fichier sélectionné</span></div><div id="rx-res" style="margin-top:14px"></div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><span class="gauche" id="rx-bilan"></span><button data-fermer>Annuler</button><button class="prim" id="m-ok" disabled>Intégrer au brouillon</button></div>`, true);
  let analyse = null;
  m.querySelector("#rx-f").onchange = async ev => {
    m.querySelector("#rx-file-name").textContent = ev.target.files[0]?.name || "Aucun fichier sélectionné";
    m.querySelector("#m-err").textContent = ""; m.querySelector("#m-ok").disabled = true;
    m.querySelector("#rx-res").innerHTML = '<div class="vide">Lecture et contrôle du classeur…</div>';
    try {
      analyse = await api("/api/referentiel/cycle/action", {action: "importer_apercu", ...(await lireFichier(ev.target))});
      const n = {}; analyse.differences.forEach(d => n[d.action] = (n[d.action] || 0) + 1);
      m.querySelector("#rx-bilan").innerHTML = analyse.erreurs.length ? `<span class="badge b-err">${analyse.erreurs.length} erreur(s) bloquante(s)</span>`
        : Object.entries(n).map(([k, v]) => `<span class="badge ${(ACTION_DIFF[k] || ["b-n"])[0]}">${v} ${k}(s)</span>`).join(" ") || '<span class="badge b-n">aucune différence</span>';
      m.querySelector("#rx-res").innerHTML = (analyse.erreurs.length ? `<div class="bloc"><div class="bloc-tete"><h3>Erreurs bloquantes</h3><span class="aide">corrigez le classeur puis réimportez-le</span></div><ul class="liste-controles">${analyse.erreurs.map(x => `<li class="c-err">${esc(x)}</li>`).join("")}</ul></div>` : "")
        + (analyse.alertes.length ? `<ul class="liste-controles">${analyse.alertes.map(x => `<li class="c-al">${esc(x)}</li>`).join("")}</ul>` : "")
        + (analyse.brouillon_cree && !analyse.erreurs.length ? `<p class="aide">Comparé à la révision publiée : un brouillon sera créé à l'intégration.</p>` : "")
        + ((analyse.erreurs_brouillon || []).length ? `<div class="avert">Après intégration, le brouillon aura ${analyse.erreurs_brouillon.length} erreur(s) à corriger avant validation (ex. ${esc(analyse.erreurs_brouillon[0])}).</div>` : "")
        + (analyse.erreurs.length ? "" : tableDifferences(analyse.differences));
      m.querySelector("#m-ok").disabled = !analyse.integrable || analyse.erreurs.length > 0;
    } catch (e) { m.querySelector("#rx-res").innerHTML = ""; m.querySelector("#m-err").textContent = e.message; }
  };
  m.querySelector("#m-ok").onclick = async () => {
    try { await api("/api/referentiel/cycle/action", {action: "importer_appliquer", empreinte: analyse.empreinte});
      fermerModale(); E.refSource = ""; E.refAnnuler = []; toast("Classeur intégré au brouillon : contrôlez puis publiez."); await chargerReferentiel(); vueReferentiel(); }
    catch (e) { m.querySelector("#m-err").textContent = e.message; }
  };
}
async function telecharger(quoi) {
  indicateurEncours(1);
  try {
    let r;
    try { r = await fetch("/api/export?quoi=" + quoi); }
    catch (_) { return toast("OGIAS ne répond plus : vérifiez que la fenêtre du serveur est ouverte, puis recommencez.", true); }
    if (!r.ok) { const j = await r.json().catch(() => ({})); return toast(j.erreur || messageRefus(r.status), true); }
    const nom = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || quoi + ".xlsx";
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a"); a.href = url; a.download = nom; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    // Lot O2 : dépassement de la limite du logiciel cible, signalé explicitement (jamais de troncature tue).
    let avert = [];
    try { avert = JSON.parse(decodeURIComponent(r.headers.get("X-OGIAS-Avertissements") || "") || "[]"); } catch (_) { avert = []; }
    if (avert.length) toast(`Fichier ${nom} téléchargé, avec avertissement(s) : ${avert.join(" ")}`, false, true);
    const bilan = (r.headers.get("X-OGIAS-Bilan") || "").split(";");
    if (bilan.length === 2) return toast(`Fichier ${nom} téléchargé : ${bilan[0]} pièce(s) produite(s), ${bilan[1]} non produite(s) — motifs dans 00_journal.html.`);
    if (!avert.length) toast(`Fichier ${nom} téléchargé.`);
  } catch (e) {
    toast("Export impossible : " + (e && e.message ? e.message : "erreur inattendue") + " Réessayez ; si cela persiste, consultez Aide › Journal technique.", true);
  } finally { indicateurEncours(-1); }
}
function modaleES(p, niveau = "contenu") {
  const voie = niveau === "voie";
  const m = ouvrirModale(`<div class="boite-tete"><h2 class="mono">${esc(p.nom)}</h2><p>${esc(p.pcf)} · ${esc(p.point)} · ${esc(p.information)}</p></div>
    <div class="boite-corps"><div class="champs">
      <label>Désignation</label><input id="s-des" value="${esc(p.designation)}" placeholder="${esc(p.commentaire)}">
      ${['ET','ST'].includes(p.point) ? `<label>Sens du bit</label><input id="s-sens" value="${esc(p.sens)}" placeholder="ex. 1 = Défaut">` : `<label>Échelle analogique</label><div>${p.analogique ? esc(p.analogique.signal_min + '–' + p.analogique.signal_max + ' mA → ' + p.analogique.phys_min + '–' + p.analogique.phys_max + ' ' + p.analogique.unite) : 'Non définie — retour à la fiche équipement'}</div>`}
      <label>Raccordement</label><select id="s-rac"><option ${p.raccordement === "Câblé" ? "selected" : ""}>Câblé</option><option ${p.raccordement === "Communication" ? "selected" : ""}>Communication</option></select>
      ${voie ? `<label>Carte</label><input id="s-mod" value="${esc(p.module)}" placeholder="rack.position, ex. 0.3">
      <label>Voie</label><input id="s-voie" value="${esc(p.voie)}" placeholder="ex. 5">
      <label>Adresse</label><div class="mono" id="s-adr">${esc(p.adresse || "—")}</div>
      <label></label><label style="text-align:left;color:var(--texte)"><input type="checkbox" id="s-val" ${p.validee ? "checked" : ""}> Voie validée</label>`
      : `<label></label><label style="text-align:left;color:var(--texte)"><input type="checkbox" id="s-val" ${p.contenu_valide ? "checked" : ""}> Contenu validé</label>`}
    </div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Annuler</button><button class="prim" id="m-ok">Enregistrer</button></div>`);
  const q = x => m.querySelector(x);
  const prefixe = {ET: "%I", ST: "%Q", EA: "%IW", SA: "%QW"}[p.point];
  const maj = () => { if (!voie) return; const mo = q("#s-mod").value.trim(), v = q("#s-voie").value.trim();
    q("#s-adr").textContent = q("#s-rac").value === "Communication" ? "par communication (pas d'adresse)" : (mo && v ? `${prefixe}${mo.includes(".") ? mo : "0." + mo}.${+v}` : "—"); };
  if (voie) { ["#s-mod", "#s-voie"].forEach(x => q(x).oninput = maj); q("#s-rac").onchange = maj; maj(); }
  q("#m-ok").onclick = async () => {
    const com = q("#s-rac").value === "Communication";
    const champs = {ident_eq: p.ident_eq, cle: p.cle, designation: q("#s-des").value, raccordement: q("#s-rac").value};
    if (q("#s-sens")) champs.sens = q("#s-sens").value;
    if (voie) Object.assign(champs, {module: com ? "" : q("#s-mod").value, voie: com ? "" : q("#s-voie").value, validee: q("#s-val").checked});
    try { await api("/api/es/definir", champs);
          if (!voie) await api("/api/es/valider", {niveau: "contenu", valide: q("#s-val").checked, paires: [{ident_eq: p.ident_eq, cle: p.cle}]});
          fermerModale(); toast("E/S enregistrée."); voie ? rechargerMateriel() : rechargerES(); }
    catch (err) { q("#m-err").textContent = err.message; }
  };
}
// Retour d'essai 10 : vue des voies d'une carte, avec déplacement d'une E/S vers une voie libre de même nature
// ou placement d'une E/S sans voie. Une E/S validée qui bouge repasse « à valider » (confirmation demandée).
function placeES(p) {
  if (p.module && p.voie !== "" && p.voie != null) return [p.module.includes(".") ? p.module : "0." + p.module, +p.voie];
  const m = /^%(?:I|Q|IW|QW)(\d{1,2})\.(\d{1,2})\.(\d{1,3})$/i.exec(p.adresse || "");
  return m ? [`${+m[1]}.${+m[2]}`, +m[3]] : [null, null];
}
function modaleVoiesCarte(cleCarte) {
  const d = E.es, carte = d.modules.find(x => x.module === cleCarte);
  if (!carte) return modaleModules(cleCarte);
  const v = voiesCarte(cleCarte);
  const m = ouvrirModale(`<div class="boite-tete"><h2>Carte ${esc(cleCarte)} — ${esc(carte.reference)}</h2>
      <p>${v.resume}</p></div>
    <div class="boite-corps">${v.table}<div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button id="cv-carte">Modifier la carte…</button><button class="prim" data-fermer>Fermer</button></div>`, true);
  v.brancher(m, () => modaleVoiesCarte(cleCarte));
}
/* Voies d'une carte : tableau et commandes de réaffectation, affichés dans l'inspecteur du poste matériel
   ou dans une fenêtre (même code, mêmes classes). */
function voiesCarte(cleCarte) {
  const d = E.es, carte = d.modules.find(x => x.module === cleCarte);
  const cables = d.points.filter(p => p.raccordement !== "Communication");
  const occupant = {}, occupees = {};
  cables.forEach(p => { const [k, v] = placeES(p); if (k) { (occupees[k] ||= new Set()).add(v); if (k === cleCarte) occupant[v] = p; } });
  const libres = d.modules.filter(x => x.nature === carte.nature)
    .flatMap(x => Array.from({length: x.voies}, (_, v) => [x.module, v]).filter(([k, v]) => !(occupees[k] || new Set()).has(v)));
  const sansVoie = cables.filter(p => p.point === carte.nature && !placeES(p)[0]);
  const optLibres = `<option value="">Déplacer vers…</option>` + libres.map(([k, v]) => `<option value="${k}|${v}">${k} voie ${v}</option>`).join("");
  const lignes = Array.from({length: carte.voies}, (_, v) => {
    const p = occupant[v];
    return p ? `<tr><td class="mono">${v}</td><td class="mono">${esc(p.nom)}</td><td>${esc(p.pcf)}</td><td>${p.validee ? '<span class="badge b-ok">validée</span>' : '<span class="badge b-al">à valider</span>'}</td>
        <td><select class="cv-deplacer" data-eq="${esc(p.ident_eq)}" data-cle="${esc(p.cle)}" data-validee="${p.validee ? 1 : ""}" aria-label="Déplacer ${esc(p.nom)}">${optLibres}</select></td></tr>`
      : `<tr class="libre"><td class="mono">${v}</td><td colspan="3" class="sec">libre</td>
        <td>${sansVoie.length ? `<select class="cv-placer" data-voie="${v}" aria-label="Placer une E/S sur la voie ${v}"><option value="">Placer une E/S sans voie…</option>${sansVoie.map(p => `<option value="${esc(p.ident_eq)}|${esc(p.cle)}">${esc(p.nom)}</option>`).join("")}</select>` : ""}</td></tr>`;
  }).join("");
  const resume = `${carte.voies} voies ${esc(carte.nature)} · ${carte.occupees} occupée(s) · réserve ${carte.reserve} (${Math.round(carte.taux * 100)} %)${carte.sous_seuil && carte.occupees ? " · sous le seuil" : ""}`;
  const table = `<table class="voies-carte"><thead><tr><th>Voie</th><th>E/S</th><th>Équipement</th><th>État</th><th>Réaffecter</th></tr></thead><tbody>${lignes}</tbody></table>`;
  return {carte, resume, table, brancher: (m, rouvrir) => brancherVoiesCarte(m, cleCarte, rouvrir)};
}
function brancherVoiesCarte(m, cleCarte, rouvrir) {
  const q = x => m.querySelector(x);
  const deplacer = async (ident_eq, cle, cible) => {
    const [module, voie] = cible.split("|");
    try { await api("/api/es/definir", {ident_eq, cle, module, voie}); E.es = await api("/api/es"); toast(`E/S placée sur ${module} voie ${voie} : à valider.`); if (rouvrir) rouvrir(); rechargerMateriel(); }
    catch (e) { const z = q("#m-err") || q(".erreur-form"); if (z) z.textContent = e.message; else toast(e.message, true); }
  };
  m.querySelectorAll(".cv-deplacer").forEach(s => s.onchange = () => {
    if (!s.value) return;
    if (s.dataset.validee && !window.confirm("Cette E/S est validée sur sa voie. La déplacer la repasse « à valider ». Continuer ?")) { s.value = ""; return; }
    deplacer(s.dataset.eq, s.dataset.cle, s.value);
  });
  m.querySelectorAll(".cv-placer").forEach(s => s.onchange = () => {
    if (!s.value) return;
    const [ident_eq, cle] = s.value.split("|");
    deplacer(ident_eq, cle, `${cleCarte}|${s.dataset.voie}`);
  });
  if (q("#cv-carte")) q("#cv-carte").onclick = () => modaleModules(cleCarte);
}
function modaleModules(edition) {
  const d = E.es, x0 = edition ? d.modules.find(x => x.module === edition) : null;
  const posLibre = d.modules.length ? Math.max(...d.modules.map(x => +x.module.split(".")[1])) + 1 : 2;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Cartes d'E/S</h2><p>Ajustez les cartes proposées : référence, nombre de voies, rack, position. Toute modification remet le matériel « à valider ».</p></div>
    <div class="boite-corps">
    ${d.modules.length ? `<table><thead><tr><th>Rack.position</th><th>Nature</th><th>Référence</th><th>Voies</th><th>Occupées</th><th>Réserve</th><th></th></tr></thead><tbody>
      ${d.modules.map(x => `<tr class="${x.module === edition ? "sel-ligne" : ""}"><td class="mono">${esc(x.module)}</td><td>${esc(x.nature)}</td><td>${esc(x.reference)}</td><td>${x.voies}</td><td>${x.occupees}</td>
        <td>${x.reserve} (${Math.round(x.taux * 100)} %)${x.sous_seuil && x.occupees ? ' <span class="badge b-al">sous le seuil</span>' : ""}</td>
        <td style="text-align:right;white-space:nowrap"><button class="lien" data-mmod="${esc(x.module)}">Modifier</button><button class="lien" data-msup="${esc(x.module)}">Supprimer</button></td></tr>`).join("")}</tbody></table>`
      : '<div class="vide-bloc">Aucune carte déclarée.</div>'}
    <div class="bloc-tete" style="margin-top:16px"><h2>${x0 ? "Modifier la carte " + esc(x0.module) : "Ajouter une carte"}</h2></div>
    <div class="champs">
      <label>Modèle de carte</label><select id="c-carte"><option value="">— autre (saisie libre) —</option>${d.cartes.map((c, i) => `<option value="${i}">${esc(c.reference)} — ${c.voies} ${c.nature}</option>`).join("")}</select>
      <label>Référence</label><input id="c-ref" value="${esc(x0 ? x0.reference : "")}" placeholder="ex. BMX DDI 1602">
      <label>Nature</label><select id="c-nat">${["ET", "ST", "EA", "SA"].map(n => `<option ${x0 && x0.nature === n ? "selected" : ""}>${n}</option>`).join("")}</select>
      <label>Nombre de voies</label><input id="c-voies" value="${x0 ? x0.voies : 16}">
      <label>Rack</label><input id="c-rack" value="${x0 ? x0.module.split(".")[0] : 0}">
      <label>Position</label><input id="c-pos" value="${x0 ? x0.module.split(".")[1] : posLibre}">
      <label>Réserve minimale</label><div><input id="c-res" value="${Math.round(d.reserve_min * 100)}" style="width:80px"> % des voies de chaque carte</div>
    </div><div class="erreur-form" id="m-err"></div></div>
    <div class="boite-pied"><button data-fermer>Fermer</button>${x0 ? '<button id="m-annul">Annuler la modification</button>' : ""}
      <button class="prim" id="m-ok">${x0 ? "Enregistrer la carte" : "Ajouter la carte"}</button></div>`, true);
  const q = x => m.querySelector(x);
  const recharge = async ed => { E.es = await api("/api/es"); modaleModules(ed); };
  q("#c-carte").onchange = () => { const c = d.cartes[+q("#c-carte").value]; if (q("#c-carte").value !== "" && c) { q("#c-ref").value = c.reference; q("#c-nat").value = c.nature; q("#c-voies").value = c.voies; } };
  if (!x0) { q("#c-carte").value = "0"; q("#c-carte").onchange(); }
  q("#m-ok").onclick = async () => {
    const champs = {rack: q("#c-rack").value, position: q("#c-pos").value, nature: q("#c-nat").value, voies: q("#c-voies").value, reference: q("#c-ref").value};
    try { await api("/api/modules", x0 ? {action: "modifier", cle: x0.module, ...champs} : {action: "ajouter", ...champs});
          toast(x0 ? "Carte modifiée." : "Carte ajoutée."); recharge(); }
    catch (err) { q("#m-err").textContent = err.message; }
  };
  if (q("#m-annul")) q("#m-annul").onclick = () => modaleModules();
  q("#c-res").onchange = async () => { try { await api("/api/modules", {action: "reserve", taux: (+q("#c-res").value) / 100}); toast("Réserve minimale enregistrée."); recharge(edition); } catch (err) { q("#m-err").textContent = err.message; } };
  m.querySelectorAll("[data-mmod]").forEach(bt => bt.onclick = () => modaleModules(bt.dataset.mmod));
  m.querySelectorAll("[data-msup]").forEach(bt => bt.onclick = async () => { try { await api("/api/modules", {action: "supprimer", cle: bt.dataset.msup}); toast("Carte supprimée."); recharge(); } catch (err) { q("#m-err").textContent = err.message; } });
  E.apresFermeture = () => { if (E.vue === "materiel") rechargerMateriel(); else if (E.vue === "es") rechargerES(); };
}

/* ------------------------------------------------------------------ démarrage */
(async () => {
  try {
    const a = await api("/api/accueil");
    if (!location.hash || !ROUTES[location.hash]) history.replaceState(null, "", a.ouvert ? "#/inventaire" : "#/ouvrages");
    await afficher();
  } catch (e) { document.body.innerHTML = `<p style="padding:30px">Le serveur OGIAS ne répond pas : ${esc(e.message)}</p>`; }
})();
