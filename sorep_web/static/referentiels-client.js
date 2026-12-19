"use strict";
/* Lot 5 du référentiel par client (docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md § 9) : interface des référentiels,
   du rattachement d'un ouvrage, de la migration contrôlée, des packages d'échange et de la politique de sélection
   des matériels. Couche de présentation seulement : chaque action appelle une route du serveur (moteur genvar),
   aucune règle métier ici. Avec le seul référentiel « Atelier (par défaut) », rien ne change dans le parcours :
   aucun écran ni aucune étape en plus, seulement une commande « Gérer les référentiels » à l'écran Référentiel. */

const rev4 = n => (typeof n === "number" && n > 0) ? "R" + String(n).padStart(4, "0") : "—";
const rcEtapes = (etapes, courante) => `<ol class="rc-etapes" aria-label="Étapes">${etapes.map((x, i) =>
  `<li ${i === courante ? 'aria-current="step" class="on"' : i < courante ? 'class="faite"' : ""}><span class="rc-num">${i + 1}</span>${esc(x)}</li>`).join("")}</ol>`;
const rcErreur = (m, texte) => { const z = m.querySelector("#m-err"); if (z) z.textContent = texte; };

/* ------------------------------------------------------------------ écran Référentiel : sélecteur discret */
async function chargerListeReferentiels() {
  try { E.referentiels = await api("/api/referentiels"); } catch (_) { E.referentiels = null; }
  return E.referentiels;
}
function referentielAffiche() {
  const d = E.referentiels;
  return d ? d.referentiels.find(r => r.ident === d.courant) || null : null;
}
// Titre du bandeau : le nom n'apparaît que s'il existe plusieurs référentiels (usage par défaut inchangé).
function nomReferentielBandeau() {
  const d = E.referentiels, r = referentielAffiche();
  return d && r && d.referentiels.length > 1 ? ` · ${esc(r.nom)}` : "";
}
function barreReferentiels() {
  const d = E.referentiels;
  if (!d) return "";
  const courant = referentielAffiche() || {nom: "", statut: "actif"};
  let choix = "";
  if (d.referentiels.length > 1) {
    const visibles = d.referentiels.filter(r => r.statut === "actif" || r.ident === d.courant);
    choix = d.consultation_possible
      ? `<label class="rc-choix" for="rc-choix">Référentiel affiché</label><select id="rc-choix">${visibles.map(r =>
          `<option value="${esc(r.ident)}" ${r.ident === d.courant ? "selected" : ""}>${esc(r.nom)}${r.client ? " · " + esc(r.client) : ""}${r.statut !== "actif" ? " (archivé)" : ""}</option>`).join("")}</select>`
      : `<span class="rc-choix">Référentiel de l'ouvrage ouvert : <b>${esc(courant.nom)}</b> <span class="aide">(un ouvrage ne lit que le sien ; fermez-le pour en afficher un autre)</span></span>`;
  }
  return `<div class="rc-barre">${choix}${courant.statut !== "actif" ? '<span class="pilule al">Archivé : consultation seulement</span>' : ""}
    <button type="button" id="rc-gerer">Gérer les référentiels…</button></div>`;
}
function brancherBarreReferentiels() {
  const choix = document.getElementById("rc-choix");
  if (choix) choix.onchange = async () => {
    try {
      await api("/api/referentiels/action", {action: "choisir", ident: choix.value});
      E.refType = ""; E.refSource = ""; E.refEcran = "";
      await chargerReferentiel(); vueReferentiel();
      toast(`Référentiel affiché : « ${referentielAffiche()?.nom || ""} ».`);
    } catch (e) { toast(e.message, true); await chargerReferentiel(); vueReferentiel(); }
  };
  const gerer = document.getElementById("rc-gerer");
  if (gerer) gerer.onclick = () => modaleReferentiels();
}

/* ------------------------------------------------------------------ gestion des référentiels */
async function modaleReferentiels() {
  const d = await chargerListeReferentiels();
  if (!d) return toast("Liste des référentiels illisible : consultez Aide › Journal technique.", true);
  const statut = r => r.statut === "actif" ? '<span class="badge b-ok">actif</span>'
    : `<span class="badge b-al" title="${esc(r.motif_archivage || "")}">archivé</span>`;
  const actions = r => `${d.consultation_possible && r.ident !== d.courant ? `<button type="button" data-rc-afficher="${esc(r.ident)}" aria-label="Afficher ${esc(r.nom)}">Afficher</button>` : ""}
    <button type="button" data-rc-renommer="${esc(r.ident)}" aria-label="Renommer ${esc(r.nom)}">Renommer…</button>
    ${r.defaut ? "" : `<button type="button" data-rc-fiche="${esc(r.ident)}" aria-label="Fiche client de ${esc(r.nom)} (logo, couleur, pied de page)">Fiche client…</button>`}
    ${r.defaut ? "" : `<button type="button" data-rc-statut="${esc(r.ident)}" aria-label="${r.statut === "actif" ? "Archiver" : "Désarchiver"} ${esc(r.nom)}">${r.statut === "actif" ? "Archiver…" : "Désarchiver…"}</button>`}
    <button type="button" data-rc-journal="${esc(r.ident)}" aria-label="Journal de ${esc(r.nom)}">Journal</button>`;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Référentiels de ce poste</h2>
    <p>Un référentiel par client (ou par standard). Chaque ouvrage reste figé sur la révision de SON référentiel ; rien n'est supprimé : un référentiel se retire par archivage, il reste lisible.
    ${d.consultation_possible ? "" : " Un ouvrage est ouvert : fermez-le pour afficher un autre référentiel."}</p></div>
    <div class="boite-corps"><table data-o-tableau="sans-selection" class="rcl-liste"><thead><tr><th scope="col">Nom</th><th scope="col">Client</th><th scope="col">Statut</th>
      <th scope="col">Dernière révision</th><th scope="col">Provenance</th><th scope="col"><span class="aide">Actions</span></th></tr></thead><tbody>
      ${d.referentiels.map(r => `<tr data-rc="${esc(r.ident)}"><td><b>${esc(r.nom)}</b>${r.defaut ? ' <span class="badge b-n">par défaut</span>' : ""}${r.ident === d.courant ? ' <span class="badge b-ok">affiché</span>' : ""}</td>
        <td>${esc(r.client || "—")}${r.fiche_client ? ` <span class="badge b-ok" title="Fiche client v${esc(r.fiche_client.version)} : logo, couleur et pied de page du cahier de recette">${r.fiche_client.logo ? "logo" : "fiche"} v${esc(r.fiche_client.version)}</span>` : ""}</td><td>${statut(r)}</td>
        <td><span class="mono">${rev4(r.revision)}</span>${r.publie_le ? `<br><small>${esc(r.publie_le)}</small>` : ""}</td>
        <td class="justif">${esc(r.provenance || "—")}</td><td><div class="rc-actions">${actions(r)}</div></td></tr>`).join("")}</tbody></table>
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button><button type="button" class="prim" id="rc-creer">Créer par copie…</button></div>`, true);
  E.apresFermeture = rafraichirApresReferentiels;
  const trouver = i => d.referentiels.find(r => r.ident === i);
  m.querySelector("#rc-creer").onclick = () => rcCreer(d);
  m.querySelectorAll("[data-rc-afficher]").forEach(b => b.onclick = async () => {
    try { await api("/api/referentiels/action", {action: "choisir", ident: b.dataset.rcAfficher}); fermerModale();
      toast(`Référentiel affiché : « ${trouver(b.dataset.rcAfficher).nom} ».`);
      E.refType = ""; E.refSource = ""; E.refEcran = "";
      if (location.hash === "#/referentiel") { await chargerReferentiel(); vueReferentiel(); } else naviguer("#/referentiel");
    } catch (e) { rcErreur(m, e.message); }
  });
  m.querySelectorAll("[data-rc-renommer]").forEach(b => b.onclick = () => rcRenommer(trouver(b.dataset.rcRenommer)));
  m.querySelectorAll("[data-rc-statut]").forEach(b => b.onclick = () => rcStatut(trouver(b.dataset.rcStatut)));
  m.querySelectorAll("[data-rc-journal]").forEach(b => b.onclick = () => rcJournal(trouver(b.dataset.rcJournal)));
  m.querySelectorAll("[data-rc-fiche]").forEach(b => b.onclick = () => rcFicheClient(trouver(b.dataset.rcFiche)));
}
/* Lot O10 : fiche client d'un référentiel. Le logo (et le nom du client, la couleur, le pied de page) appartient au
   CLIENT : chargé une seule fois ici, il est repris par le cahier de recette de chaque ouvrage de ce référentiel.
   Rangée avec le référentiel (versionnée, tracée à son journal, transportée par les packages), jamais envoyée ailleurs.
   Sans fiche, le cahier prend les réglages du poste. */
async function rcFicheClient(r, retour) {
  let f; try { f = await api("/api/fiche-client?ident=" + encodeURIComponent(r.ident)); } catch (e) { return toast(e.message, true); }
  const L = f.limites, ro = !f.modifiable;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Fiche client de « ${esc(f.nom)} »</h2>
    <p>Logo, couleur et pied de page du cahier de recette de tous les ouvrages de ce référentiel. Chargés une seule fois, rangés avec le référentiel sur ce poste (versionnés et tracés à son journal), transportés par les packages d'échange ; rien n'est envoyé ailleurs. Sans fiche, le cahier prend les réglages du poste.</p></div>
    <div class="boite-corps std-formulaire pc-corps"><div class="pc-champs">
      <p class="aide" id="fc-version">${f.existe ? `Fiche v${esc(f.version)} · modifiée le ${esc((f.modifie_le || "").slice(0, 16).replace("T", " "))}${f.modifie_par ? ` par ${esc(f.modifie_par)}` : ""} · empreinte <span class="mono">${esc(f.empreinte.slice(0, 12))}</span>` : "Pas encore de fiche : elle est créée au premier enregistrement ou au premier logo."}${ro ? " · <b>référentiel archivé : consultation seulement</b>" : ""}</p>
      <label for="fc-client">Client (nom affiché sur le cahier)</label><input id="fc-client" maxlength="80" value="${esc(f.client)}" ${ro ? "disabled" : ""}>
      <label for="fc-couleur">Couleur d'accent</label><input type="color" id="fc-couleur" value="${esc(f.couleur || f.couleur_defaut)}" ${ro ? "disabled" : ""}>
      <label for="fc-pied">Pied de page</label><input id="fc-pied" maxlength="${L.pied}" value="${esc(f.pied)}" placeholder="Vide : titre et référence du cahier" ${ro ? "disabled" : ""}>
      <label for="fc-fichier">Logo du client (PNG ou JPEG, ${L.logo_ko % 1024 ? L.logo_ko + " Ko" : L.logo_ko / 1024 + " Mo"} au plus, ${L.cote_min} à ${L.cote_max} pixels de côté)</label>
      <div class="boutons-ligne"><input type="file" id="fc-fichier" accept=".png,.jpg,.jpeg,image/png,image/jpeg" ${ro ? "disabled" : ""}><button type="button" id="fc-retirer" ${f.logo && !ro ? "" : "disabled"}>Retirer le logo</button></div>
      ${f.existe && !ro ? '<div class="boutons-ligne"><button type="button" class="lien" id="fc-supprimer">Retirer la fiche (revenir aux réglages du poste)…</button></div><div id="fc-confirmation"></div>' : ""}
      <div class="erreur-form" id="m-err" role="alert"></div></div>
      <figure class="pc-apercu" id="fc-apercu" aria-label="Aperçu de la page de garde"></figure></div>
    <div class="boite-pied"><button type="button" id="rc-retour">${retour ? "Retour" : "Retour à la liste"}</button><button type="button" class="prim" id="m-ok" ${ro ? "disabled" : ""}>Enregistrer</button></div>`, true);
  E.apresFermeture = retour ? null : rafraichirApresReferentiels;
  m.querySelector("#rc-retour").onclick = () => (retour || modaleReferentiels)();
  const val = id => m.querySelector(id).value;
  const apercu = () => { m.querySelector("#fc-apercu").innerHTML = `<div class="pc-page" style="--pc-accent:${esc(val("#fc-couleur"))}">
      ${f.logo_apercu ? `<img src="${f.logo_apercu}" alt="Logo du client">` : '<span class="pc-sans-logo">Sans logo</span>'}
      <strong class="pc-titre">Cahier de recette entrées-sorties et matériel automatismes</strong>
      <span class="pc-sous">FAT · recette en usine</span><span class="pc-client">Client : ${esc(val("#fc-client") || "—")}</span>
      <span class="pc-pied">${esc(val("#fc-pied") || "Titre et référence du cahier")}</span></div><figcaption class="aide">Aperçu simplifié de la page de garde</figcaption>`; };
  ["#fc-client", "#fc-couleur", "#fc-pied"].forEach(id => m.querySelector(id).oninput = apercu);
  const maj = x => { f = x; m.querySelector("#fc-retirer").disabled = !x.logo; m.querySelector("#fc-version").textContent = `Fiche v${x.version} · empreinte ${x.empreinte.slice(0, 12)}`; apercu(); };
  m.querySelector("#fc-fichier").onchange = async ev => {
    rcErreur(m, "");
    try { const fi = await lireFichier(ev.target); maj(await api("/api/fiche-client/action", {ident: f.ident, action: "logo", nom: fi.nom, contenu: fi.contenu})); toast("Logo du client enregistré."); }
    catch (e) { rcErreur(m, e.message); }
    ev.target.value = "";
  };
  m.querySelector("#fc-retirer").onclick = async () => {
    try { maj(await api("/api/fiche-client/action", {ident: f.ident, action: "retirer_logo"})); toast("Logo du client retiré."); } catch (e) { rcErreur(m, e.message); }
  };
  const sup = m.querySelector("#fc-supprimer");
  if (sup) sup.onclick = () => {
    const z = m.querySelector("#fc-confirmation");
    z.innerHTML = `<div class="avert"><p>Retirer la fiche de ce client ? Ses ouvrages reprendront les réglages du poste. L'opération est inscrite au journal du référentiel.</p>
      <div class="boutons-ligne"><button type="button" id="fc-non">Garder</button><button type="button" class="prim" id="fc-oui">Retirer la fiche</button></div></div>`;
    z.querySelector("#fc-non").onclick = () => { z.innerHTML = ""; };
    z.querySelector("#fc-oui").onclick = async () => {
      try { await api("/api/fiche-client/action", {ident: f.ident, action: "supprimer", confirmer: true}); toast("Fiche client retirée."); (retour || modaleReferentiels)(); }
      catch (e) { rcErreur(m, e.message); }
    };
  };
  m.querySelector("#m-ok").onclick = async () => {
    try { await api("/api/fiche-client/action", {ident: f.ident, action: "enregistrer", client: val("#fc-client"), couleur: val("#fc-couleur"), pied: val("#fc-pied")});
      toast("Fiche client enregistrée : reprise par le cahier de recette de chaque ouvrage de ce référentiel."); (retour || modaleReferentiels)(); }
    catch (e) { rcErreur(m, e.message); }
  };
  apercu();
}
async function rafraichirApresReferentiels() {
  if (E.vue === "referentiel" && location.hash === "#/referentiel") { try { await chargerReferentiel(); vueReferentiel(); } catch (e) { toast(e.message, true); } }
}
// Sous-fenêtres : « Retour à la liste » rouvre la liste ; Échap ferme tout.
function rcPied(ok) {
  return `<div class="boite-pied"><button type="button" id="rc-retour">Retour à la liste</button><button type="button" class="prim" id="m-ok">${esc(ok)}</button></div>`;
}
function rcBrancherRetour(m) {
  E.apresFermeture = rafraichirApresReferentiels;
  m.querySelector("#rc-retour").onclick = () => modaleReferentiels();
}
function rcCreer(d) {
  const sources = [["socle", "Socle livré avec OGIAS (référentiel d'origine)"],
    ...d.referentiels.map(r => [r.ident, `${r.nom} : copie de ${rev4(r.revision)}${r.statut !== "actif" ? " (archivé)" : ""}`])];
  const m = ouvrirModale(`<div class="boite-tete"><h2>Créer un référentiel par copie</h2>
    <p>La copie devient la révision R0001 du nouveau référentiel, avec sa provenance. La source n'est jamais modifiée et aucun ouvrage ne change.</p></div>
    <div class="boite-corps"><div class="champs">
      <label for="rc-nom">Nom *</label><input id="rc-nom" maxlength="80" placeholder="Ex. Client B (eau potable)">
      <label for="rc-client">Client</label><input id="rc-client" maxlength="80">
      <label for="rc-source">Copier depuis</label><select id="rc-source">${sources.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("")}</select>
      <label for="rc-motif">Motif</label><input id="rc-motif" maxlength="200" placeholder="Inscrit au journal du référentiel">
    </div><div class="erreur-form" id="m-err" role="alert"></div></div>${rcPied("Créer le référentiel")}`);
  rcBrancherRetour(m);
  m.querySelector("#m-ok").onclick = async () => {
    const nom = m.querySelector("#rc-nom").value.trim();
    if (!nom) return rcErreur(m, "Indiquez le nom du référentiel.");
    const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
    try {
      const r = await api("/api/referentiels/action", {action: "creer", nom, client: m.querySelector("#rc-client").value,
        source: m.querySelector("#rc-source").value, motif: m.querySelector("#rc-motif").value});
      toast(`Référentiel « ${r.referentiel.nom} » créé (R0001, ${r.referentiel.provenance?.origine === "socle" ? "copie du socle" : "copie"}).`);
      modaleReferentiels();
    } catch (e) { rcErreur(m, e.message); bouton.disabled = false; }
  };
}
function rcRenommer(r) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Renommer « ${esc(r.nom)} »</h2><p>Seuls le nom affiché et le client changent ; l'identifiant du référentiel et les ouvrages restent inchangés.</p></div>
    <div class="boite-corps"><div class="champs"><label for="rc-nom">Nom *</label><input id="rc-nom" maxlength="80" value="${esc(r.nom)}">
      <label for="rc-client">Client</label><input id="rc-client" maxlength="80" value="${esc(r.client || "")}"></div>
      <div class="erreur-form" id="m-err" role="alert"></div></div>${rcPied("Enregistrer")}`);
  rcBrancherRetour(m);
  m.querySelector("#m-ok").onclick = async () => {
    const nom = m.querySelector("#rc-nom").value.trim();
    if (!nom) return rcErreur(m, "Indiquez le nom du référentiel.");
    try { await api("/api/referentiels/action", {action: "renommer", ident: r.ident, nom, client: m.querySelector("#rc-client").value});
      toast("Référentiel renommé."); modaleReferentiels(); }
    catch (e) { rcErreur(m, e.message); }
  };
}
function rcStatut(r) {
  const archiver = r.statut === "actif";
  const m = ouvrirModale(`<div class="boite-tete"><h2>${archiver ? "Archiver" : "Désarchiver"} « ${esc(r.nom)} »</h2>
    <p>${archiver ? "Le référentiel reste lisible : ses ouvrages s'ouvrent, se régénèrent et s'exportent comme avant. Il ne se choisit plus pour un nouvel ouvrage et ne reçoit plus de brouillon. Rien n'est supprimé."
      : "Le référentiel redevient choisissable pour un nouvel ouvrage et peut recevoir un brouillon."}</p></div>
    <div class="boite-corps"><div class="champs"><label for="rc-motif">Motif *</label><input id="rc-motif" maxlength="200" placeholder="Inscrit au journal du référentiel"></div>
      <label class="case rc-confirmation"><input type="checkbox" id="rc-confirme"> Je confirme ${archiver ? "l'archivage" : "le désarchivage"} de « ${esc(r.nom)} ».</label>
      <div class="erreur-form" id="m-err" role="alert"></div></div>${rcPied(archiver ? "Archiver" : "Désarchiver")}`);
  rcBrancherRetour(m);
  m.querySelector("#m-ok").onclick = async () => {
    const motif = m.querySelector("#rc-motif").value.trim();
    if (motif.length < 5) return rcErreur(m, "Indiquez le motif (5 caractères au moins) : il est inscrit au journal.");
    if (!m.querySelector("#rc-confirme").checked) return rcErreur(m, "Cochez la confirmation : rien n'a été modifié.");
    try { await api("/api/referentiels/action", {action: archiver ? "archiver" : "desarchiver", ident: r.ident, motif, confirmer: true});
      toast(archiver ? `« ${r.nom} » archivé : il reste lisible.` : `« ${r.nom} » désarchivé.`); modaleReferentiels(); }
    catch (e) { rcErreur(m, e.message); }
  };
}
async function rcJournal(r) {
  let j; try { j = await api("/api/referentiels/journal?ident=" + encodeURIComponent(r.ident)); } catch (e) { return toast(e.message, true); }
  const m = ouvrirModale(`<div class="boite-tete"><h2>Journal de « ${esc(r.nom)} »</h2>
    <p>Traçabilité des opérations sur ce référentiel (création, copies, publications, renommages, archivages, imports), de la plus récente à la plus ancienne.
    Ce journal détecte une modification accidentelle ; il n'est pas une preuve opposable (aucun compte utilisateur).</p></div>
    <div class="boite-corps">${j.controle.length ? `<ul class="liste-controles">${j.controle.map(x => `<li class="c-err">${esc(x)}</li>`).join("")}</ul>` : '<p class="c-ok">Chaînage du journal intact.</p>'}
    <table data-o-tableau="sans-selection"><thead><tr><th scope="col">N°</th><th scope="col">Date</th><th scope="col">Auteur</th><th scope="col">Action</th><th scope="col">Révision</th><th scope="col">Motif</th></tr></thead><tbody>
    ${j.entrees.map(x => `<tr><td class="num">${esc(x.numero)}</td><td class="mono">${esc(x.date)}</td><td>${esc(x.auteur || "")}</td><td>${esc(x.action)}</td><td class="mono">${rev4(x.revision)}</td><td class="justif">${esc(x.motif || "")}</td></tr>`).join("")
      || '<tr><td colspan="6" class="vide">Journal vide.</td></tr>'}</tbody></table></div>
    <div class="boite-pied"><button type="button" id="rc-retour">Retour à la liste</button><button type="button" data-fermer>Fermer</button></div>`, true);
  E.apresFermeture = rafraichirApresReferentiels;
  m.querySelector("#rc-retour").onclick = () => modaleReferentiels();
}

/* ------------------------------------------------------------------ fiche ouvrage : référence, révision plus récente */
/* Lot O11 (V3, docs/AUDIT_VUES.md § 3.3) : UN seul avis référentiel, sur une ligne, à la place du paragraphe de clés
   brutes et du second bandeau. Le détail clé par clé reste à un clic (« Détails ») et dans « Examiner et appliquer… ». */
function avisReferentielOuvrage(o) {
  if (o.en_conception) return "";
  const ecarts = o.referentiel?.ecarts || [], ra = o.referentiel?.rattachement;
  const recente = !!(ra && ra.plus_recente && ra.revision_publiee);
  if (!ecarts.length && !recente) return (ra?.anomalies || []).length ? `<div class="avert">${ra.anomalies.map(esc).join(" ")}</div>` : "";
  const types = ecarts.map(x => x.type);
  const phrases = [];
  if (ecarts.length) phrases.push(`<span id="ref-ecarts">Référentiel de l'ouvrage : <b>${ecarts.length} type${ecarts.length > 1 ? "s" : ""} utilisé${ecarts.length > 1 ? "s" : ""}</b> ${ecarts.length > 1 ? "ont" : "a"} évolué (${types.map(esc).join(", ")}).</span>`);
  if (recente) phrases.push(`<span id="ref-version-recente">Version plus récente de votre référentiel « ${esc(ra.nom)} » publiée : <b>${rev4(ra.revision_publiee)}</b> (ouvrage figé sur ${ra.revision ? rev4(ra.revision) : "une révision non identifiée"}).</span>`);
  const detail = ecarts.length ? `<details class="avis-ref-details"><summary>Détails</summary><ul>${ecarts.map(x => `<li><b>${esc(x.type)}</b>${x.ajoutees.length ? " : " + esc(x.ajoutees.map(k => "+" + k).join(", ")) : ""}${x.regles.length ? " · règles " + esc(x.regles.join(", ")) : ""}</li>`).join("")}</ul>
      <p>Version figée dans l'ouvrage : ${esc(o.referentiel.version_ouvrage || "version antérieure")}.</p><p>Version proposée par l'outil : ${esc(o.referentiel.version_outil || "")}.</p></details>` : "";
  const action = ecarts.length ? '<button type="button" class="lien" id="ref-adopter">Examiner et appliquer…</button>'
    : '<button type="button" class="lien" id="ref-adopter-revision">Examiner la révision…</button>';
  return `<div class="avert avis-ref" id="avis-referentiel"><div class="avis-ref-ligne">${phrases.join(" ")} <span class="aide">Rien n'est appliqué sans votre accord.</span> ${action}</div>${detail}</div>
    ${(ra?.anomalies || []).length ? `<div class="avert">${ra.anomalies.map(esc).join(" ")}</div>` : ""}`;
}
function ligneReferentielOuvrage(o) {
  const ra = o.referentiel?.rattachement;
  if (!ra || o.creation_en_attente || (o.en_conception && ra.implicite)) return "";
  return `<p class="rc-reference" id="ref-ouvrage"><span>Référentiel <b>« ${esc(ra.nom)} »</b> · ${ra.revision ? "révision " + rev4(ra.revision) : "révision non identifiée"}${ra.empreinte ? ` · empreinte <span class="mono" title="${esc(ra.empreinte)}">${esc(ra.empreinte.slice(0, 12))}</span>` : ""}
 · <span class="aide">référence figée de l'ouvrage</span></span><button type="button" class="lien" id="ref-migrer" hidden>Changer de référentiel ou de client…</button></p>`;
}
async function brancherReferentielOuvrage(c) {
  const b = c.querySelector("#ref-adopter-revision");
  if (b) b.onclick = () => modaleAdoptionRevision();
  const migrer = c.querySelector("#ref-migrer");
  if (!migrer) return;
  migrer.onclick = () => assistantMigration();
  try {
    const r = await api("/api/referentiel/rattachement");
    if (document.body.contains(migrer)) migrer.hidden = !r.referentiels.some(x => x.ident !== r.referentiel_courant);
  } catch (_) { /* le bouton reste masqué : la fiche reste utilisable */ }
}
// Référentiel déterminé par le standard choisi à la création (lecture seule).
function referentielDuStandard(st) {
  const b = st?.briques?.referentiel;
  return b ? (b.source === "atelier" || !b.source ? "Atelier (par défaut)" : String(b.nom || "").replace(/^Référentiel « (.*) »$/, "$1")) : "";
}

/* ------------------------------------------------------------------ adoption d'une révision sans écart de type */
async function modaleAdoptionRevision() {
  let a; try { a = await api("/api/referentiel/adoption-revision"); } catch (e) { return toast(e.message, true); }
  const STAT = {preferee: "Préférée", autorisee: "Autorisée", deconseillee: "Déconseillée", interdite: "Interdite"};
  const st = v => v ? STAT[v] || v : "Autorisée";
  const m = ouvrirModale(`<div class="boite-tete"><h2>Adopter ${rev4(a.revision_apres)} du référentiel « ${esc(a.referentiel.nom)} »</h2>
    <p>Analyse d'impact : cette révision ne modifie aucun type utilisé par l'ouvrage. Les repères, variables, adresses, équipements et essais ne changent pas.
    Une sauvegarde du fichier précède l'adoption ; « Annuler l'adoption » sur la fiche la défait dans cette session.</p></div>
    <div class="boite-corps">${a.raisons.length ? `<ul class="liste-controles">${a.raisons.map(x => `<li class="c-err">${esc(x)}</li>`).join("")}</ul>` : ""}
      <h3>Politique de sélection des matériels</h3>${a.politique.length ? `<table data-o-tableau="sans-selection"><thead><tr><th scope="col">Gamme ou référence</th><th scope="col">Changement</th><th scope="col">Statut</th><th scope="col">Motif</th></tr></thead><tbody>
        ${a.politique.map(x => `<tr><td class="mono">${esc(x.id)}</td><td>${esc(x.action)}</td><td>${x.champs.statut ? `${esc(st(x.champs.statut[0]))} → <b>${esc(st(x.champs.statut[1]))}</b>` : "inchangé"}</td><td class="justif">${esc(x.champs.motif ? x.champs.motif[1] || "" : "")}</td></tr>`).join("")}</tbody></table>
        <p class="aide">Nouvelles affectations seulement : le matériel déjà choisi est conservé ; un écart est signalé par la recette (R-MAT-01).</p>` : '<p class="aide">Aucun changement de politique.</p>'}
      ${a.alertes_apres.length ? `<h3>Alertes après adoption (R-MAT-01)</h3><ul class="liste-controles">${a.alertes_apres.map(x => `<li class="c-al">${esc(x)}</li>`).join("")}</ul>` : ""}
      ${a.types_non_utilises.length ? `<p>Types non utilisés par l'ouvrage mis à jour : <span class="mono">${esc(a.types_non_utilises.join(", "))}</span>.</p>` : ""}
      ${a.modeles_figes_conserves.length ? `<p>Modèles figés conservés tels quels : <span class="mono">${esc(a.modeles_figes_conserves.join(", "))}</span>.</p>` : ""}
      <div class="champs"><label for="ar-motif">Motif</label><input id="ar-motif" maxlength="200" placeholder="Inscrit au journal de l'ouvrage"></div>
      <label class="case"><input type="checkbox" id="ar-relu" ${a.adoptable ? "" : "disabled"}> J'ai lu l'analyse d'impact.</label>
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok" ${a.adoptable ? "" : "disabled"}>Adopter ${rev4(a.revision_apres)}</button></div>`, true);
  E.apresFermeture = () => document.querySelector("#ref-adopter-revision")?.focus();
  m.querySelector("#m-ok").onclick = async () => {
    if (!m.querySelector("#ar-relu").checked) return rcErreur(m, "Cochez « J'ai lu l'analyse d'impact » : rien n'a été adopté.");
    try {
      const r = await api("/api/referentiel/adopter-revision", {empreinte: a.empreinte, confirmer: true, motif: m.querySelector("#ar-motif").value});
      E.apresFermeture = null; fermerModale();
      toast(`Révision ${rev4(r.revision_apres)} adoptée : sauvegarde ${r.sauvegarde}.`); await recharger();
    } catch (e) { rcErreur(m, e.message); }
  };
}

/* ------------------------------------------------------------------ migration contrôlée (changement de référentiel ou de client) */
async function assistantMigration() {
  let r, st;
  try { [r, st] = await Promise.all([api("/api/referentiel/rattachement"), api("/api/standards")]); } catch (e) { return toast(e.message, true); }
  const cibles = r.referentiels.filter(x => x.ident !== r.referentiel_courant);
  if (!cibles.length) return toast("Aucun autre référentiel actif sur ce poste : créez-en un depuis l'écran Référentiel.", true);
  const etat = {cible: cibles[0].ident, standard: "", analyse: null};
  const ETAPES = ["Cible", "Analyse des écarts", "Confirmation", "Compte rendu"];
  const standardsDe = ident => st.standards.filter(s => s.statut === "actif" && (s.briques?.referentiel?.source || "atelier") === ident);
  const etape1 = () => {
    const m = ouvrirModale(`<div class="boite-tete"><h2>Changer de référentiel ou de client</h2>${rcEtapes(ETAPES, 0)}
      <p>Ouvrage rattaché à « ${esc(r.rattachement?.nom || "")} » ${rev4(r.rattachement?.revision)}. Rien n'est modifié avant la confirmation ; l'analyse est faite d'abord.</p></div>
      <div class="boite-corps"><div class="champs">
        <label for="mg-cible">Référentiel cible</label><select id="mg-cible">${cibles.map(x => `<option value="${esc(x.ident)}" ${x.ident === etat.cible ? "selected" : ""}>${esc(x.nom)}${x.client ? " · " + esc(x.client) : ""}</option>`).join("")}</select>
        <label for="mg-standard">Standard cible</label><select id="mg-standard"></select>
      </div><div class="erreur-form" id="m-err" role="alert"></div></div>
      <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok">Analyser</button></div>`, true);
    const remplir = () => { const l = standardsDe(m.querySelector("#mg-cible").value);
      m.querySelector("#mg-standard").innerHTML = `<option value="">— Garder le standard de l'ouvrage —</option>${l.map(s => `<option value="${esc(s.ident)}" ${s.ident === etat.standard ? "selected" : ""}>${esc(s.nom)} (v${esc(String(s.version))})</option>`).join("")}`; };
    m.querySelector("#mg-cible").onchange = () => { etat.standard = ""; remplir(); };
    remplir();
    m.querySelector("#m-ok").onclick = async () => {
      etat.cible = m.querySelector("#mg-cible").value; etat.standard = m.querySelector("#mg-standard").value;
      try { etat.analyse = await api("/api/referentiel/migration/analyse", {referentiel: etat.cible, standard: etat.standard}); etape2(); }
      catch (e) { rcErreur(m, e.message); }
    };
  };
  const etape2 = () => {
    const a = etat.analyse;
    const renommages = a.renommages.filter(x => x.ancienne !== x.nouvelle);
    const m = ouvrirModale(`<div class="boite-tete"><h2>Analyse : « ${esc(a.source.nom)} » vers « ${esc(a.cible.nom)} »</h2>${rcEtapes(ETAPES, 1)}
      <p>Écarts entre le référentiel figé de l'ouvrage et ${rev4(a.cible.revision)} du référentiel cible. Rien n'a été modifié.</p></div>
      <div class="boite-corps">
        ${a.blocages.length ? `<div class="rc-bloc-err"><b>Blocages : la migration est impossible tant qu'ils existent</b><ul class="liste-controles">${a.blocages.map(x => `<li class="c-err">${esc(x)}</li>`).join("")}</ul></div>` : '<p class="c-ok">Aucun blocage.</p>'}
        ${a.avertissements.length ? `<b>Avertissements</b><ul class="liste-controles">${a.avertissements.map(x => `<li class="c-al">${esc(x)}</li>`).join("")}</ul>` : ""}
        <h3>Aperçu</h3><ul>
          <li>${a.types.length} type(s) d'équipement modifié(s) par la cible ; ${a.equipements_a_revalider.length} équipement(s) à revalider${a.equipements_a_revalider.length ? ` : <span class="mono">${esc(a.equipements_a_revalider.slice(0, 12).join(", "))}${a.equipements_a_revalider.length > 12 ? "…" : ""}</span>` : ""}.</li>
          <li>${renommages.length} renommage(s) de variable par les correspondances de la cible${renommages.length ? ` : ${renommages.slice(0, 8).map(x => `<span class="mono">${esc(x.ancienne)}</span> → <span class="mono">${esc(x.nouvelle)}</span>`).join(", ")}${renommages.length > 8 ? "…" : ""}` : ""}.</li>
          <li>Repères, adresses, équipements et résultats d'essais : inchangés (hors renommages affichés).</li>
          ${a.standard_cible ? `<li>Standard cible : « ${esc(a.standard_cible.nom)} » v${esc(String(a.standard_cible.version))}.</li>` : ""}</ul>
        <p class="${a.protege ? "avert" : "aide"}"><b>Recommandation : ${a.voie_par_defaut === "duplication" ? "DUPLICATION" : "changement en place"}.</b>
          ${a.protege ? "L'ouvrage a des livrables exportés (ou un historique d'export inconnu), des essais ou des affectations validées : un nouvel ouvrage est créé sur le référentiel cible et l'ouvrage actuel reste intact." : "L'ouvrage n'a ni livrable, ni essai, ni affectation validée : il peut changer en place (sauvegarde et retour arrière)."}</p>
        <div class="erreur-form" id="m-err" role="alert"></div></div>
      <div class="boite-pied"><button type="button" id="mg-precedent">Précédent</button><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok" ${a.migrable ? "" : "disabled"}>Continuer</button></div>`, true);
    m.querySelector("#mg-precedent").onclick = etape1;
    m.querySelector("#m-ok").onclick = etape3;
  };
  const etape3 = () => {
    const a = etat.analyse;
    const renommages = a.renommages.filter(x => x.ancienne !== x.nouvelle);
    const m = ouvrirModale(`<div class="boite-tete"><h2>Confirmer la migration vers « ${esc(a.cible.nom)} »</h2>${rcEtapes(ETAPES, 2)}</div>
      <div class="boite-corps"><fieldset class="rc-modes"><legend>Voie</legend>
        <label class="case"><input type="radio" name="mg-mode" value="duplication" ${a.voie_par_defaut === "duplication" ? "checked" : ""}> <span><b>Duplication${a.voie_par_defaut === "duplication" ? " (recommandée)" : ""}</b> : nouvel ouvrage sur le référentiel cible, l'ouvrage actuel reste intact.</span></label>
        <label class="case"><input type="radio" name="mg-mode" value="en_place" ${a.voie_par_defaut === "en_place" ? "checked" : ""}> <span><b>Changement en place${a.voie_par_defaut === "en_place" ? " (recommandé)" : ""}</b> : sauvegarde du fichier, puis migration ; retour arrière possible.</span></label></fieldset>
        <label class="case rc-renforcee" id="mg-renforcee-l" hidden><input type="checkbox" id="mg-renforcee"> <span><b>Confirmation renforcée</b> : je modifie EN PLACE un ouvrage qui a des livrables, des essais ou des affectations validées.</span></label>
        ${renommages.length ? `<label class="case"><input type="checkbox" id="mg-renommages"> Je confirme les ${renommages.length} renommage(s) de variable affichés à l'analyse.</label>` : ""}
        <div class="champs"><label for="mg-motif">Motif *</label><input id="mg-motif" maxlength="200" placeholder="Inscrit au journal de l'ouvrage"></div>
        <label class="case"><input type="checkbox" id="mg-relu"> J'ai relu l'analyse et je confirme la migration.</label>
        <div class="erreur-form" id="m-err" role="alert"></div></div>
      <div class="boite-pied"><button type="button" id="mg-precedent">Précédent</button><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok">Migrer</button></div>`, true);
    const mode = () => m.querySelector('input[name="mg-mode"]:checked')?.value || a.voie_par_defaut;
    const majMode = () => { m.querySelector("#mg-renforcee-l").hidden = !(mode() === "en_place" && a.protege); };
    m.querySelectorAll('input[name="mg-mode"]').forEach(x => x.onchange = majMode); majMode();
    m.querySelector("#mg-precedent").onclick = etape2;
    m.querySelector("#m-ok").onclick = async () => {
      const motif = m.querySelector("#mg-motif").value.trim();
      if (motif.length < 5) return rcErreur(m, "Indiquez le motif de la migration (5 caractères au moins).");
      if (!m.querySelector("#mg-relu").checked) return rcErreur(m, "Cochez la confirmation : rien n'a été modifié.");
      if (renommages.length && !m.querySelector("#mg-renommages").checked) return rcErreur(m, "Confirmez les renommages : rien n'a été modifié.");
      if (mode() === "en_place" && a.protege && !m.querySelector("#mg-renforcee").checked) return rcErreur(m, "Cochez la confirmation renforcée pour un changement en place : rien n'a été modifié.");
      const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
      try {
        const res = await api("/api/referentiel/migration/appliquer", {referentiel: etat.cible, standard: etat.standard, empreinte: a.empreinte, confirmer: true,
          mode: mode(), motif, renommages_confirmes: !!renommages.length, confirmation_renforcee: !!m.querySelector("#mg-renforcee")?.checked});
        etape4(res);
      } catch (e) { rcErreur(m, e.message); bouton.disabled = false; }
    };
  };
  const etape4 = res => {
    const dup = res.mode === "duplication", fichier = String(res.chemin || "").split(/[\\/]/).pop();
    const m = ouvrirModale(`<div class="boite-tete"><h2>Migration effectuée</h2>${rcEtapes(ETAPES, 3)}</div>
      <div class="boite-corps">${dup ? `<p class="c-ok">Nouvel ouvrage créé sur « ${esc(etat.analyse.cible.nom)} » : <span class="mono">${esc(fichier)}</span>. L'ouvrage d'origine est intact et reste ouvert.</p>`
        : `<p class="c-ok">L'ouvrage est désormais rattaché à « ${esc(etat.analyse.cible.nom)} » ${rev4(res.rattachement?.revision)}.</p>
           <p>Sauvegarde avant migration : <span class="mono">${esc(res.sauvegarde)}</span>. Le retour arrière rétablit le fichier à l'octet (dans cette session).</p>`}
        <div class="erreur-form" id="m-err" role="alert"></div></div>
      <div class="boite-pied">${dup ? '<button type="button" id="mg-ouvrir">Ouvrir le nouvel ouvrage</button>' : '<button type="button" class="danger" id="mg-annuler">Annuler la migration (retour arrière)</button>'}<button type="button" class="prim" data-fermer>Fermer</button></div>`, true);
    E.apresFermeture = () => recharger().catch(e => toast(e.message, true));
    if (dup) m.querySelector("#mg-ouvrir").onclick = async () => {
      try { await apiOuvrir(res.chemin); E.apresFermeture = null; fermerModale(); E.sel = {nature: "ouvrage", valeur: ""}; toast("Nouvel ouvrage ouvert."); await recharger(); }
      catch (e) { rcErreur(m, e.message); }
    };
    else m.querySelector("#mg-annuler").onclick = () => confirmer("Annuler la migration ?", "Le fichier de l'ouvrage reprend exactement son état d'avant la migration ; l'état migré est gardé en copie à côté.", "Annuler la migration",
      async () => { await agir(api("/api/referentiel/migration/annuler", {}), "Migration annulée : le fichier d'origine est restauré."); await recharger(); });
  };
  etape1();
}

/* ------------------------------------------------------------------ packages d'échange (export, import en deux temps) */
const ETATS_PACKAGE = {nouveau: ["b-ok", "Nouveau"], identique: ["b-n", "Identique"], mise_a_jour: ["b-ok", "Mise à jour"],
  plus_recent_local: ["b-al", "Plus récent sur ce poste"], conflit: ["b-err", "Conflit"], bloque: ["b-err", "Bloqué"]};
const LIBELLES_ACTION = {importer: "Importer", copie: "Importer comme copie", ignorer: "Ignorer"};
const TYPES_PACKAGE = {referentiel: "Référentiel", bibliotheque: "Bibliothèque", brique: "Brique de standard", standard: "Standard", ouvrage: "Ouvrage"};
async function ouvrirEchangePackages(onglet = "exporter") {
  let d; try { d = await api("/api/packages"); } catch (e) { return toast(e.message, true); }
  const ouvert = !!(E.ouvrage?.ouvert && !E.ouvrage.creation_en_attente);
  const courant = E.referentiels?.courant || "atelier";
  const onglets = `<div class="rc-onglets" role="tablist" aria-label="Échanger des packages">
    <button type="button" role="tab" id="pk-tab-exporter" aria-selected="${onglet === "exporter"}">Exporter</button>
    <button type="button" role="tab" id="pk-tab-importer" aria-selected="${onglet === "importer"}">Importer</button></div>`;
  if (onglet === "importer") return importerPackage(d, onglets);
  const m = ouvrirModale(`<div class="boite-tete"><h2>Échanger des packages</h2>${onglets}
    <p>Un package (.zip) transporte un référentiel et ses révisions publiées, un standard ou des ouvrages, avec contrôle d'intégrité. Il ne contient jamais les données d'un autre client.</p></div>
    <div class="boite-corps"><fieldset class="rc-modes"><legend>Contenu du package</legend>
      <label class="case"><input type="radio" name="pk-contenu" value="referentiel" checked> Un référentiel</label>
      <label class="case"><input type="radio" name="pk-contenu" value="standard" ${d.standards.length ? "" : "disabled"}> Un standard d'ingénierie (et son référentiel)</label>
      <label class="case"><input type="radio" name="pk-contenu" value="ouvrages" ${d.ouvrages.length ? "" : "disabled"}> Des ouvrages d'un même référentiel</label>
      ${ouvert ? '<label class="case"><input type="radio" name="pk-contenu" value="ouvrage_ouvert"> L\'ouvrage ouvert</label>' : ""}</fieldset>
      <div class="champs">
        <label for="pk-referentiel" data-pk="referentiel">Référentiel</label><select id="pk-referentiel" data-pk="referentiel">${d.referentiels.map(r => `<option value="${esc(r.ident)}" ${r.ident === courant ? "selected" : ""}>${esc(r.nom)}${r.statut !== "actif" ? " (archivé)" : ""}</option>`).join("")}</select>
        <label for="pk-standard" data-pk="standard" hidden>Standard</label><select id="pk-standard" data-pk="standard" hidden>${d.standards.map(s => `<option value="${esc(s.ident)}">${esc(s.nom)} (v${esc(String(s.version))})</option>`).join("")}</select>
        <label for="pk-motif">Motif</label><input id="pk-motif" maxlength="200" placeholder="Inscrit dans le package et au journal">
      </div>
      <fieldset class="rc-ouvrages" data-pk="ouvrages" hidden><legend>Ouvrages (d'un même référentiel)</legend>
        ${d.ouvrages.map(o => `<label class="case"><input type="checkbox" value="${esc(o.ident)}" data-pk-ouvrage> ${esc(o.libelle || o.fichier)} <span class="aide mono">${esc(o.fichier)}</span></label>`).join("")}</fieldset>
      <label class="case" data-pk="bibliotheques"><input type="checkbox" id="pk-bibliotheques"> Avec les bibliothèques et standards du référentiel (formats appris, modèles de livrables, profils d'import, gammes, attributs)</label>
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button><button type="button" class="prim" id="m-ok">Préparer et télécharger</button></div>`, true);
  m.querySelector("#pk-tab-importer").onclick = () => ouvrirEchangePackages("importer");
  Coque.fleches?.(m.querySelector(".rc-onglets"));
  const contenu = () => m.querySelector('input[name="pk-contenu"]:checked').value;
  const maj = () => { const c = contenu();
    m.querySelectorAll('[data-pk="referentiel"]').forEach(x => x.hidden = c !== "referentiel");
    m.querySelectorAll('[data-pk="standard"]').forEach(x => x.hidden = c !== "standard");
    m.querySelector('[data-pk="ouvrages"]').hidden = c !== "ouvrages";
    m.querySelector('[data-pk="bibliotheques"]').hidden = c === "ouvrage_ouvert"; };
  m.querySelectorAll('input[name="pk-contenu"]').forEach(x => x.onchange = maj); maj();
  m.querySelector("#m-ok").onclick = async () => {
    const c = contenu(), corps = {contenu: c, motif: m.querySelector("#pk-motif").value, bibliotheques: m.querySelector("#pk-bibliotheques").checked};
    if (c === "referentiel") corps.referentiel = m.querySelector("#pk-referentiel").value;
    if (c === "standard") corps.standard = m.querySelector("#pk-standard").value;
    if (c === "ouvrages") { corps.ouvrages = [...m.querySelectorAll("[data-pk-ouvrage]:checked")].map(x => x.value);
      if (!corps.ouvrages.length) return rcErreur(m, "Cochez au moins un ouvrage."); }
    const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
    try {
      const r = await api("/api/packages/export", corps);
      const a = document.createElement("a"); a.href = r.telechargement; a.download = r.nom; document.body.append(a); a.click(); a.remove();
      rcErreur(m, ""); toast(`Package prêt : ${r.nom} (${Math.max(1, Math.round(r.taille / 1024))} Ko).`);
    } catch (e) { rcErreur(m, e.message); }
    bouton.disabled = false;
  };
}
function importerPackage(d, onglets) {
  const m = ouvrirModale(`<div class="boite-tete"><h2>Échanger des packages</h2>${onglets}${rcEtapes(["Fichier", "Aperçu et décisions", "Compte rendu"], 0)}
    <p>Le package est d'abord contrôlé (intégrité, compatibilité) et comparé à ce poste, sans rien écrire. Vous décidez ensuite élément par élément.</p></div>
    <div class="boite-corps"><div class="champs"><label for="pk-fichier">Package (.zip)</label><input type="file" id="pk-fichier" accept=".zip,application/zip"></div>
      ${d.imports.length ? `<p class="aide">Dernier import : ${esc(d.imports.at(-1).le || d.imports.at(-1).date || "")}.</p>` : ""}
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Fermer</button><button type="button" class="prim" id="m-ok">Analyser le package</button></div>`, true);
  m.querySelector("#pk-tab-exporter").onclick = () => ouvrirEchangePackages("exporter");
  m.querySelector("#m-ok").onclick = async () => {
    const f = m.querySelector("#pk-fichier");
    if (!f.files.length) return rcErreur(m, "Choisissez le fichier du package (.zip).");
    const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
    try { const fichier = await lireFichier(f); apercuPackage(await api("/api/packages/import/apercu", {contenu: fichier.contenu}), fichier.nom); }
    catch (e) { rcErreur(m, e.message); bouton.disabled = false; }
  };
}
function apercuPackage(ap, nomFichier) {
  const p = ap.package, res = ap.resume;
  const m = ouvrirModale(`<div class="boite-tete"><h2>Aperçu du package</h2>${rcEtapes(["Fichier", "Aperçu et décisions", "Compte rendu"], 1)}
    <p><span class="mono">${esc(nomFichier)}</span> · créé le ${esc(p.cree_le)}${p.auteur ? " par " + esc(p.auteur) : ""} · OGIAS ${esc(p.ogias_version)} · format ${esc(String(p.version_format))} ·
    intégrité contrôlée (${esc(String(ap.integrite.entrees))} entrée(s), empreinte <span class="mono">${esc(String(ap.integrite.empreinte_globale).slice(0, 12))}</span>). Rien n'a encore été écrit.</p></div>
    <div class="boite-corps"><p class="rc-resume">${Object.entries(res).filter(([, n]) => n).map(([e, n]) => `<span class="badge ${ETATS_PACKAGE[e][0]}">${n} ${esc(ETATS_PACKAGE[e][1].toLowerCase())}</span>`).join(" ")}</p>
      <p class="aide">Aucun élément existant n'est jamais remplacé : un conflit ou un élément plus récent sur ce poste s'importe comme copie (nouvel identifiant, provenance) ou s'ignore.</p>
      <table data-o-tableau="sans-selection" class="rcl-liste"><thead><tr><th scope="col">Élément</th><th scope="col">État</th><th scope="col">Motifs</th><th scope="col">Décision</th></tr></thead><tbody>
      ${ap.elements.map((x, i) => `<tr data-pk-cle="${esc(x.cle)}"><td><small>${esc(TYPES_PACKAGE[x.type] || x.type)}</small><br><b>${esc(x.nom || x.ident || "")}</b></td>
        <td><span class="badge ${(ETATS_PACKAGE[x.etat] || ["b-n"])[0]}">${esc((ETATS_PACKAGE[x.etat] || [, x.etat])[1])}</span></td>
        <td class="justif">${(x.motifs || []).map(esc).join("<br>") || "—"}</td>
        <td><select id="pk-decision-${i}" data-pk-decision="${esc(x.cle)}" aria-label="Décision pour ${esc(x.nom || x.cle)}">${x.actions.map(a => `<option value="${esc(a)}" ${a === x.action_proposee ? "selected" : ""}>${esc(LIBELLES_ACTION[a] || a)}</option>`).join("")}</select></td></tr>`).join("")}</tbody></table>
      <div class="champs"><label for="pk-motif">Motif</label><input id="pk-motif" maxlength="200" placeholder="Inscrit au journal des imports"></div>
      <label class="case"><input type="checkbox" id="pk-confirme"> J'ai vérifié l'aperçu et je confirme l'import des éléments choisis.</label>
      <div class="erreur-form" id="m-err" role="alert"></div></div>
    <div class="boite-pied"><button type="button" data-fermer>Annuler</button><button type="button" class="prim" id="m-ok">Importer les éléments choisis</button></div>`, true);
  m.querySelector("#m-ok").onclick = async () => {
    if (!m.querySelector("#pk-confirme").checked) return rcErreur(m, "Cochez la confirmation : rien n'a été importé.");
    const decisions = Object.fromEntries([...m.querySelectorAll("[data-pk-decision]")].map(s => [s.dataset.pkDecision, s.value]));
    const bouton = m.querySelector("#m-ok"); bouton.disabled = true;
    try { compteRenduPackage(await api("/api/packages/import/appliquer", {jeton: ap.jeton, decisions, empreinte: ap.empreinte, confirmer: true, motif: m.querySelector("#pk-motif").value})); }
    catch (e) { rcErreur(m, e.message); bouton.disabled = false; }
  };
}
function compteRenduPackage(r) {
  const classe = x => x === "échec" ? "b-err" : x === "ignoré" || x === "identique" ? "b-n" : "b-ok";
  ouvrirModale(`<div class="boite-tete"><h2>Compte rendu de l'import</h2>${rcEtapes(["Fichier", "Aperçu et décisions", "Compte rendu"], 2)}
    <p>${Object.entries(r.resume).filter(([, n]) => n).map(([k, n]) => `${n} ${esc(k)}`).join(" · ") || "Aucun élément."} Le journal des imports du poste garde la trace de chaque décision.</p></div>
    <div class="boite-corps"><table data-o-tableau="sans-selection" class="rcl-liste"><thead><tr><th scope="col">Élément</th><th scope="col">Décision</th><th scope="col">Résultat</th><th scope="col">Message</th></tr></thead><tbody>
    ${r.resultats.map(x => `<tr><td><small>${esc(TYPES_PACKAGE[x.type] || x.type)}</small><br><b>${esc(x.nom || x.cle)}</b></td><td>${esc(LIBELLES_ACTION[x.action] || x.action || "")}</td>
      <td><span class="badge ${classe(x.resultat)}">${esc(x.resultat)}</span></td><td class="justif">${esc(x.message || "")}</td></tr>`).join("")}</tbody></table></div>
    <div class="boite-pied"><button type="button" class="prim" data-fermer>Fermer</button></div>`, true);
  E.apresFermeture = () => { chargerListeReferentiels(); if (E.vue === "accueil") afficher(); };
}
window.ouvrirEchangePackages = ouvrirEchangePackages;

/* ------------------------------------------------------------------ politique de sélection des matériels */
const STATUTS_POLITIQUE = [["preferee", "Préférée"], ["autorisee", "Autorisée"], ["deconseillee", "Déconseillée"], ["interdite", "Interdite"]];
const BADGE_POLITIQUE = {preferee: "b-ok", autorisee: "b-n", deconseillee: "b-al", interdite: "b-err"};
const RANG_POLITIQUE = {preferee: 0, autorisee: 1, deconseillee: 2, interdite: 3};
async function vuePolitiqueMateriel() {
  if (typeof Coque !== "undefined") Coque.ruban(null);
  const ed = E.ref.source === "brouillon";
  let p;
  try { p = await api("/api/referentiel/politique-materiel?source=" + (ed ? "brouillon" : "publie")); }
  catch (e) { toast(e.message, true); p = {regles: [], gammes: [], masquees: []}; }
  if (E.vue !== "referentiel" || E.refObjet !== "gammes") return;
  const regleGamme = code => p.regles.find(r => r.gamme === code && !r.reference);
  const lignes = p.gammes.map(g => ({...g, regle: regleGamme(g.code)})).map(g => ({...g, statut: g.regle?.statut || "autorisee"}))
    .sort((a, b) => RANG_POLITIQUE[a.statut] - RANG_POLITIQUE[b.statut] || a.code.localeCompare(b.code));
  const references = p.regles.filter(r => r.reference);
  const masquees = new Set(p.masquees || []);
  const statutCellule = g => ed
    ? `<select data-pol-statut="${esc(g.code)}" aria-label="Statut de la gamme ${esc(g.code)}">${STATUTS_POLITIQUE.map(([v, t]) => `<option value="${v}" ${v === g.statut ? "selected" : ""}>${t}</option>`).join("")}</select>`
    : `<span class="badge ${BADGE_POLITIQUE[g.statut]}">${esc(STATUTS_POLITIQUE.find(x => x[0] === g.statut)[1])}</span>`;
  $("#vue").innerHTML = `${bandeauReferentiel()}${navigationObjetsReferentiel()}
   <section class="contenu rc-politique" aria-labelledby="pol-titre"><div class="bloc"><div class="bloc-tete"><h2 id="pol-titre">Gammes de matériel : politique de sélection</h2>
     <span class="aide">${ed ? "brouillon : publiée avec la prochaine révision" : "révision publiée : créez un brouillon pour modifier"}</span></div>
     <p class="rc-explication"><b>Compatibilité technique</b> : gammes décrites dans OGIAS pour ce référentiel. <b>Statut</b> : choix du client, versionné avec le référentiel (Autorisée par défaut).
       Préférée : proposée en premier. Déconseillée : sélection avec avertissement. Interdite : refusée pour une nouvelle affectation ; les ouvrages existants sont conservés (alerte R-MAT-01 en recette).</p>
     <table data-o-tableau="sans-selection" class="rcl-liste"><thead><tr><th scope="col">Gamme</th><th scope="col">Constructeur</th><th scope="col">Compatibilité technique</th><th scope="col">Statut</th><th scope="col">Motif</th>
       <th scope="col" title="Préférence d'affichage locale à ce poste : sans effet sur le statut, les contrôles ni les générations">Masquer sur ce poste</th></tr></thead><tbody>
     ${lignes.map(g => `<tr data-pol="${esc(g.code)}"><td><b class="mono">${esc(g.code)}</b><br><small>${esc(g.nom || "")}</small></td><td>${esc(g.constructeur || "")}</td>
       <td><span class="badge b-ok">Compatible</span> <small>${g.livree ? "livrée avec OGIAS" : "déclarée pour ce référentiel"}</small></td><td>${statutCellule(g)}</td>
       <td>${ed ? `<input data-pol-motif="${esc(g.code)}" maxlength="200" value="${esc(g.regle?.motif || "")}" aria-label="Motif pour ${esc(g.code)}" placeholder="Motif (facultatif)">` : esc(g.regle?.motif || "")}</td>
       <td><label class="case"><input type="checkbox" data-pol-masquer="${esc(g.code)}" ${masquees.has(g.code) ? "checked" : ""}> <span class="aide">masquée</span></label></td></tr>`).join("")
       || '<tr><td colspan="6" class="vide">Aucune gamme décrite pour ce référentiel.</td></tr>'}</tbody></table>
     <p class="aide rc-explication">« Masquer sur ce poste » est une préférence d'affichage locale, distincte du statut : la gamme reste sélectionnable et rien ne change pour les autres postes ni pour les générations.</p>
     ${references.length ? `<h3 class="rc-sous-titre">Références particulières</h3><table data-o-tableau="sans-selection" class="rcl-liste"><thead><tr><th scope="col">Gamme</th><th scope="col">Référence</th><th scope="col">Statut</th><th scope="col">Motif</th>${ed ? '<th scope="col"><span class="aide">Action</span></th>' : ""}</tr></thead><tbody>
       ${references.map(r => `<tr><td class="mono">${esc(r.gamme)}</td><td class="mono">${esc(r.reference)}</td><td><span class="badge ${BADGE_POLITIQUE[r.statut] || "b-n"}">${esc((STATUTS_POLITIQUE.find(x => x[0] === r.statut) || [, r.statut])[1])}</span></td><td>${esc(r.motif || "")}</td>
         ${ed ? `<td><button type="button" class="lien" data-pol-ref="${esc(r.gamme)}" data-pol-reference="${esc(r.reference)}">Rétablir « Autorisée »</button></td>` : ""}</tr>`).join("")}</tbody></table>` : ""}
   </div></section>`;
  brancherReferentiel(null, ed);
  const definir = async (gamme, statut, motif, reference = "") => {
    try { await api("/api/referentiel/politique-materiel/action", {gamme, statut, motif, reference});
      toast(`${gamme}${reference ? " / " + reference : ""} : ${STATUTS_POLITIQUE.find(x => x[0] === statut)[1]} (brouillon).`); }
    catch (e) { toast(e.message, true); }
    await chargerReferentiel(); vuePolitiqueMateriel();
  };
  const v = $("#vue");
  v.querySelectorAll("[data-pol-statut]").forEach(s => s.onchange = () => definir(s.dataset.polStatut, s.value, v.querySelector(`[data-pol-motif="${CSS.escape(s.dataset.polStatut)}"]`)?.value || ""));
  v.querySelectorAll("[data-pol-motif]").forEach(i => i.onchange = () => {
    const s = v.querySelector(`[data-pol-statut="${CSS.escape(i.dataset.polMotif)}"]`);
    if (s.value === "autorisee") return toast("Le motif accompagne un statut Préférée, Déconseillée ou Interdite.", true);
    definir(i.dataset.polMotif, s.value, i.value);
  });
  v.querySelectorAll("[data-pol-ref]").forEach(b => b.onclick = () => definir(b.dataset.polRef, "autorisee", "", b.dataset.polReference));
  v.querySelectorAll("[data-pol-masquer]").forEach(c => c.onchange = async () => {
    try { await api("/api/materiel/masquage", {gamme: c.dataset.polMasquer, masquer: c.checked});
      toast(c.checked ? `${c.dataset.polMasquer} masquée sur ce poste (préférence d'affichage, statut inchangé).` : `${c.dataset.polMasquer} de nouveau affichée sur ce poste.`); }
    catch (e) { c.checked = !c.checked; toast(e.message, true); }
  });
}

/* ------------------------------------------------------------------ fiche ouvrage et matériel : statuts affichés */
// Source d'acquisition : statut de la gamme annoté, préférées d'abord dans chaque groupe ; gammes masquées sur ce
// poste retirées de la liste (sauf la valeur choisie). La sélection reste contrôlée par le serveur.
async function annoterSourcesAcquisition(c) {
  const s = c.querySelector("#automate");
  if (!s || E.ouvrage?.en_conception) return;
  let sel; try { sel = await api("/api/materiel/gammes"); } catch (_) { return; }
  if (!document.body.contains(s)) return;
  const parSource = Object.fromEntries((sel.automates || []).map(a => [a.automate, a]));
  let masquees = 0;
  s.querySelectorAll("optgroup").forEach(g => {
    const options = [...g.querySelectorAll("option")];
    options.forEach(o => { const a = parSource[o.value]; if (!a || !a.compatible) return;
      o.dataset.statut = a.statut;
      if (a.statut !== "autorisee") o.textContent += ` (${a.libelle.toLowerCase()})`;
      if (a.masquee && !o.selected) { o.hidden = true; masquees++; } });
    options.sort((x, y) => (RANG_POLITIQUE[x.dataset.statut] ?? 1) - (RANG_POLITIQUE[y.dataset.statut] ?? 1)).forEach(o => g.append(o));
  });
  if (masquees) s.insertAdjacentHTML("afterend", `<small class="aide rc-masquees">${masquees} source(s) masquée(s) sur ce poste (préférence d'affichage).</small>`);
}
// Catalogue du matériel : statut de chaque référence de la gamme de l'ouvrage, préférées en tête de chaque groupe.
function statutReference(reference) {
  const refs = E.matPolitique?.references?.references || [];
  const cle = String(reference || "").replace(/\s+/g, "").toUpperCase();
  return refs.find(x => String(x.reference).replace(/\s+/g, "").toUpperCase() === cle) || null;
}
function annoterCatalogue(groupes) {
  return groupes.map(([t, l]) => [t, l.map(x => ({...x, politique: statutReference(x.reference)}))
    .sort((a, b) => (RANG_POLITIQUE[a.politique?.statut] ?? 1) - (RANG_POLITIQUE[b.politique?.statut] ?? 1))]);
}
function badgeCatalogue(x) {
  const st = x.politique?.statut;
  return st && st !== "autorisee" ? ` <span class="badge ${BADGE_POLITIQUE[st]}" title="${esc(x.politique.motif || "")}">${esc(x.politique.libelle)}</span>` : "";
}
async function chargerPolitiqueMateriel() {
  try { E.matPolitique = await api("/api/materiel/gammes"); } catch (_) { E.matPolitique = null; }
}
