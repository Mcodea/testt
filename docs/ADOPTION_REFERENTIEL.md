# Adopter une révision du référentiel

Un ouvrage conserve son référentiel figé. Ouvrir un ancien projet ne lui applique
aucune nouvelle nomenclature. L'adoption reste une action volontaire sur la fiche
de l'ouvrage, après son enregistrement.

1. Cliquer sur **Examiner et appliquer…** dans le bandeau du référentiel.
2. Examiner chaque type et chaque équipement : ajouts, retraits, définitions et
   règles modifiées, noms physiques et fonctionnels avant/après. Les adresses
   affichées sont celles de l'ouvrage ; elles ne sont pas réaffectées.
3. Cocher les types souhaités, puis chaque ligne de renommage correspondante.
   Aucune case n'est cochée par défaut. Un type bloqué ne peut pas être choisi.
4. Confirmer **Adopter les types cochés**. Les équipements concernés repassent à
   valider. Le projet est enregistré ; une copie horodatée distincte est conservée
   avant toute application. Si l'ouvrage ou le référentiel a changé depuis
   l'aperçu, fermer et rouvrir la fenêtre avant de confirmer.

La fiche affiche ensuite **Télécharger la sauvegarde du projet** et
**Annuler l'adoption**, même si tous les écarts ont disparu. L'annulation demande
confirmation : elle revient à l'état précédant la dernière adoption, y compris
les modifications réalisées ensuite. Elle sauvegarde l'état courant dans un
autre fichier, puis restaure les octets d'origine par remplacement atomique.
L'état précédant l'annulation peut également être téléchargé.

Le retour arrière en un clic est disponible dans la session courante. Un nouvel
ouvrage, une ouverture de fichier ou un « Enregistrer sous » ne transporte pas
l'annulation vers un autre projet. Les copies sur disque restent disponibles.
Pour reprendre une copie après réouverture de l'application, conserver le fichier
courant puis ouvrir la sauvegarde téléchargée au format JSON comme un ouvrage.

## Adoption par référentiel (lot 2 du référentiel par client, 06/12/2026)

Chaque ouvrage est rattaché à UN référentiel du registre et à une révision publiée (référence `Ouvrage.referentiel`,
voir `docs/ARCHITECTURE_REFERENTIELS.md` § 11). Le bandeau « version plus récente » et l'aperçu d'adoption comparent
l'ouvrage à la dernière révision publiée **de son référentiel**, jamais à celle d'un autre client. Un ouvrage antérieur
au lot 2 (sans référence) est lu comme rattaché à l'Atelier, révision inconnue : le comportement est celui d'avant.

- L'adoption reste volontaire, type par type, avec le même aperçu, la même sauvegarde et le même retour arrière.
- Chaque entrée du journal de l'ouvrage (`journal_referentiel`) écrite par une adoption porte en plus le référentiel
  (`referentiel`) et les révisions avant et après (`revision_avant`, `revision_apres`).
- La référence de l'ouvrage est mise à jour : même référentiel, révision dont le catalogue a été adopté (`None` si elle
  n'est pas identifiable), `partielle: true` si des types gardent leur copie figée. « Annuler l'adoption » rétablit
  aussi la référence.
- Le rapport d'impact du brouillon (`/api/referentiel/impact`) ne liste que les ouvrages rattachés au référentiel
  de l'ouvrage ouvert (l'Atelier sans ouvrage).
- Le journal de traçabilité du référentiel (lot 1) n'est pas modifié par une adoption : elle est tracée dans l'ouvrage.

## Politique de sélection des matériels et adoption (lot 3b, 06/12/2026)

La politique de sélection des matériels (gammes et références Préférées, Autorisées, Déconseillées, Interdites) fait
partie du référentiel et de ses révisions. Un ouvrage applique celle de sa révision de référence : publier une
révision qui interdit une gamme ne change rien aux ouvrages rattachés à une révision antérieure. Après adoption de la
nouvelle révision, l'ouvrage garde intégralement sa gamme et son matériel ; un écart est signalé par la recette
(R-MAT-01, alerte) et seules les nouvelles affectations d'une gamme ou d'une référence interdite sont refusées.
Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 15.

## Changer le client ou le référentiel d'un ouvrage (migration contrôlée)

Ce n'est pas une adoption : c'est une **migration**, en deux temps (API session et serveur ; écran au lot 5).

1. **Analyse** (`Session.analyser_migration(referentiel, standard="")`, `POST /api/referentiel/migration/analyse`) :
   rien n'est modifié. Elle liste par type les ajouts, retraits, modifications et renommages (par les correspondances
   déclarées dans le référentiel cible), les **blocages** (type absent de la cible, clé retirée qui porte des données,
   correspondance qui écraserait une donnée, changement de type, modèle figé dont une clé serait renommée, standard
   cible d'un autre référentiel, charte de nommage différente : les repères changeraient), les avertissements (plan
   d'adressage ou outils du standard cible différents : réglages de l'ouvrage conservés ; modèle figé absent de la
   cible : copie conservée), les données protégées et la voie par défaut, avec une empreinte.
2. **Application** (`Session.migrer_referentiel(...)`, `POST /api/referentiel/migration/appliquer`) : exactement
   l'analyse affichée (empreinte), confirmation explicite (`confirmer`), motif obligatoire, renommages confirmés
   (`renommages_confirmes`), ouvrage enregistré. Deux voies :
   - **duplication** (voie par défaut si l'ouvrage a des livrables exportés ou un historique d'export inconnu, des
     indices livrés, des essais reportés, des affectations ou un matériel validés) : un NOUVEL ouvrage est écrit à côté
     (`<nom>_migration.ouvrage.json`), rattaché au référentiel cible, en statut « Brouillon » (identification à
     reprendre : deux ouvrages ne partagent pas un code), avec un lien de provenance (`provenance` : ouvrage, fichier,
     référentiel et révision d'origine, motif). L'ancien ouvrage n'est pas modifié d'un octet ;
   - **en place** : sauvegarde horodatée du fichier (`<fichier>.avant-migration-<date>-…`), migration, enregistrement.
     Pour un ouvrage protégé, seulement avec `confirmation_renforcee`. Retour arrière :
     `Session.annuler_migration()` / `POST /api/referentiel/migration/annuler` (octets d'origine restaurés, état migré
     gardé en copie, ouvrage rouvert sur son référentiel d'origine).
3. Dans les deux voies : identifiant de projet (en place) et identifiants d'équipements conservés ; repères, variables,
   adresses, voies, commentaires et résultats d'essais ne changent que par les renommages affichés et confirmés (les
   données suivent la nouvelle clé) ; plan mémoire, supervision et charte de l'ouvrage conservés ; les équipements des
   types modifiés repassent « à valider », un ouvrage « Validé » passe « À contrôler ». Le journal de l'ouvrage reçoit
   une entrée « migration » (ou « migration (duplication) » dans le nouvel ouvrage) : référentiels et révisions avant
   et après, voie, motif, sauvegarde, empreinte de l'analyse.

Limite : les correspondances utilisées sont celles du référentiel cible (déclarées pour ses propres évolutions). Deux
référentiels clients qui ont renommé des clés chacun de leur côté demandent une correspondance déclarée dans la cible
avant la migration ; sinon la clé retirée qui porte des données bloque.

## Renommages du 06/12/2026 (FREQ → FRQ, TEMP → TMP)

PM.TM_FREQ, TR_FREQ, RTR_FREQ deviennent TM_FRQ, TR_FRQ, RTR_FRQ et TT.TM_TEMP devient TM_TMP
(`validation/referentiel/decision_2026-12-06.json`). Les correspondances sont déclarées dans le
référentiel : un ouvrage enregistré avec les anciennes clés s'ouvre inchangé, l'aperçu liste ces
renommages et l'adoption ci-dessus reporte adresses %MW, voies, commentaires et unités choisies
(`tests/test_decisions_0612.py`).

## Limites volontaires

- Les signaux d'un **modèle figé** restent ceux de ce modèle : adopter le catalogue
  du type ne les remplace pas. Leur reprise est un acte séparé (moteur, 11/11/2026) :
  `Session.apercu_modele` / `adopter_modele`, routes `GET /api/referentiel/apercu-modele`
  et `POST /api/referentiel/adopter-modele`. Mêmes garanties : aperçu sans effet,
  blocage si une clé qui disparaît porte des données, correspondance du type →
  données reportées, renommages confirmés, sauvegarde, journal, « Annuler l'adoption ».
  L'ancienne action « actualiser le modèle » est refusée dès qu'elle renommerait ou
  ferait disparaître une donnée. L'écran web de cette reprise reste à faire (Codex) ;
  d'ici là, le parcours web continue de bloquer un changement de clé de modèle figé.
- La conversion d'un ancien équipement CT vers FT reste bloquée, en attente de la
  décision R1 sur la conservation de son repère.
- A1 (renommages V1 et 49 ajouts) et D5-b ne sont pas appliqués par ce parcours.
- L'adoption ne constitue pas une qualification des exports dans Control Expert,
  TOPKAPI ou S4W-Tools.

Preuves : `tests/test_adoption_controlee.py`, `tests/test_adoption_modele_fige.py`, `tests_web/test_adoption.py`,
`tests/test_referentiels_lot2.py` (adoption par référentiel, migration) ; captures
dans `validation/interface_v2/adoption/`.
