# BiblioDesk v2.0 — Guide complet pour la présentation PowerPoint

Ce document contient tout le nécessaire pour créer un PowerPoint professionnel de soutenance pour **BiblioDesk** : plan diapositive par diapositive, textes prêts à copier-coller, visuels recommandés, notes d'orateur, schémas d'architecture et de base de données, scénario de démo en direct et réponses aux questions du jury.

---

## Charte graphique PowerPoint recommandée (identique à l'application)

| Élément | Couleur | Code HEX | Usage sur les diapositives |
|---|---|---|---|
| **Bleu marine profond** | Principal | `#0F2740` | Titres, en-têtes, diapositive de couverture |
| **Ivoire chaud** | Fond général | `#F5F4F0` | Arrière-plan des diapositives de contenu |
| **Blanc pur** | Surface | `#FFFFFF` | Cartes, tableaux, blocs de texte |
| **Émeraude sauge** | Accent positif | `#237364` | Validations, statistiques positives, succès |
| **Or bruni** | Accent prestige | `#C8933A` | Filets décoratifs, mots-clés importants |
| **Cramoisi** | Alerte | `#C64242` | Retards, contraintes de sécurité, risques |
| **Bleu info** | Accent secondaire | `#2563A8` | Actions, graphiques, liens |
| **Gris ardoise** | Secondaire | `#64748B` | Sous-titres, légendes, pieds de page |

- **Typographie recommandée** : `Segoe UI` (ou `Calibri` / `Arial`).
- **Logo** : [logo.png](file:///c:/Users/Alchimiste/Documents/app%20data%20project/bibliodesk/assets/logo.png).
- **Format recommandé** : `16:9` (16–18 diapositives pour une soutenance de 10 à 15 minutes).

---

## Plan détaillé des diapositives (16 slides)

### Slide 1 — Page de garde (Couverture)
- **Fond** : `#0F2740` (bleu marine profond) avec filet horizontal doré `#C8933A`.
- **Contenu à afficher** :
  - Logo **BiblioDesk**
  - **BiblioDesk — Édition Pro v2.0**
  - *Gestion intelligente de votre bibliothèque universitaire*
  - *Application desktop complète en Python, Tkinter et MySQL*
  - Présenté par : `[Votre Nom et Prénom]`
  - Encadrant : `[Nom de l'enseignant]` — Année académique : `2026–2027`
- **Notes orateur** :
  > « Bonjour à toutes et à tous. Je vous présente **BiblioDesk**, une application desktop professionnelle de gestion de bibliothèque universitaire conçue avec Python, Tkinter et MySQL. »

---

### Slide 2 — Contexte & Problématique
- **Contenu à afficher** :
  - **Constats** dans une bibliothèque gérée manuellement ou sur tableurs :
    - Pertes de temps lors de la recherche d'ouvrages et du suivi des stocks.
    - Erreurs de saisie, doublons et retards non détectés.
    - Aucun historique fiable ni tableau de bord décisionnel.
    - Difficulté à importer un fonds documentaire déjà existant.
  - **Question centrale** : *Comment concevoir un logiciel local fiable, sécurisé et simple d'utilisation pour moderniser la gestion quotidienne d'une bibliothèque ?*
- **Visuel recommandé** : Deux colonnes contrastées (*Avant : gestion manuelle* en gris/rouge vs *Après : BiblioDesk* en marine/sauge).
- **Notes orateur** :
  > « Face aux limites des registres papier ou fichiers Excel isolés, l'objectif était de créer un outil centralisé, sans dépendance web, utilisable directement sur un poste de bibliothèque. »

---

### Slide 3 — Objectifs du projet
- **Contenu à afficher** :
  - Centraliser la gestion : **livres, catégories, étudiants, administrateurs, emprunts et réservations**.
  - Garantir la **fiabilité des données** grâce à MySQL et aux transactions atomiques.
  - Offrir une **sécurité réelle** : hachage `bcrypt`, contrôle d'accès par rôle (RBAC) et journal d'audit.
  - Fournir des **outils décisionnels** : tableaux de bord, graphiques Matplotlib et rapports PDF.
  - Faciliter la transition grâce à l'**importation multi-formats** (CSV, Excel, JSON) d'une bibliothèque existante.
- **Visuel recommandé** : 5 blocs numérotés avec icônes issues de `bibliodesk/assets/icons/`.
- **Notes orateur** :
  > « Notre cahier des charges couvre trois piliers : l'ergonomie professionnelle, l'intégrité des données métier et la sécurité applicative. »

---

### Slide 4 — Stack technologique
- **Contenu à afficher (tableau prêt à copier)** :

| Technologie | Rôle dans BiblioDesk |
|---|---|
| **Python 3.11** | Langage principal et logique métier |
| **Tkinter / ttk / ttkbootstrap** | Interface graphique desktop native et thèmes modernes |
| **MySQL 8.4 (WAMP)** | Base de données relationnelle (`bibliotheque_db`) |
| **mysql-connector-python** | Pool de connexions, requêtes paramétrées et transactions |
| **Matplotlib** | 4 graphiques statistiques dynamiques intégrés |
| **openpyxl** | Import / Export Excel (`.xlsx`) stylisé |
| **ReportLab** | Génération de rapports, reçus, catalogues et relances PDF |
| **bcrypt** | Hachage sécurisé des mots de passe (salage aléatoire) |
| **Pillow** | Logo, 54 icônes vectorielles et avatars circulaires |

- **Notes orateur** :
  > « L'ensemble de la stack repose sur des bibliothèques Python éprouvées, sans framework web : BiblioDesk est une véritable application desktop exécutée localement. »

---

### Slide 5 — Architecture logicielle (MVC en couches)
- **Contenu à afficher** :
  - Séparation stricte des responsabilités :
    - **Models** : représentation des entités (`Utilisateur`, `Livre`, `Categorie`, `Location`).
    - **Views** : 13 écrans graphiques Tkinter + composants réutilisables (`Sidebar`, `Topbar`, `DataTable`, `SearchBar`, `ModalDialog`).
    - **Controllers** : orchestration entre l'interface et la logique métier.
    - **Services** : règles métier, RBAC, transactions SQL, import/export, PDF, audit.
    - **Database** : schéma SQL, pool de connexions et migration automatique non destructive.
  - **Métriques du projet** : **63 fichiers Python** · **12 402 lignes de code** · **54 icônes vectorielles PNG**.
- **Visuel recommandé** : Intégrer le schéma ci-dessous (reproduit en formes PowerPoint).

```mermaid
flowchart LR
    V["Views (Tkinter)\n13 écrans + composants"] --> C["Controllers\nOrchestration"]
    C --> S["Services Métier\nRBAC, Transactions, PDF,\nImport/Export, Audit"]
    S --> D["DatabaseManager\nPool MySQL + Commit/Rollback"]
    D --> M[("MySQL 8.4\nbibliotheque_db")]
    S -.-> U["Utils\nbcrypt, validators, theme"]
```

- **Notes orateur** :
  > « Cette architecture MVC empêche toute logique SQL dans l'interface graphique. Elle facilite la maintenance, l'ajout de fonctionnalités et les tests automatisés. »

---

### Slide 6 — Conception de la base de données (`bibliotheque_db`)
- **Contenu à afficher** :
  - **7 tables relationnelles** normalisées (moteur InnoDB, `utf8mb4_unicode_ci`) :
    - `utilisateurs` (super_admin, admin, etudiant)
    - `categories`
    - `livres` (avec contraintes `CHECK` sur les quantités)
    - `locations` (emprunts et retours avec contrainte sur les dates)
    - `reservations` (demandes d'emprunt avec expiration)
    - `audit_logs` (traçabilité des actions sensibles)
    - `parametres` (règles métier configurables et identité de la bibliothèque)
  - **Intégrité référentielle** : clés étrangères `ON DELETE RESTRICT` pour ne jamais effacer l'historique des emprunts ; `ON DELETE SET NULL` sur `audit_logs`.
- **Visuel recommandé** : Intégrer le diagramme entité-association ci-dessous.

```mermaid
erDiagram
    CATEGORIES ||--o{ LIVRES : "classe"
    UTILISATEURS ||--o{ LOCATIONS : "emprunte"
    LIVRES ||--o{ LOCATIONS : "est emprunte"
    UTILISATEURS ||--o{ RESERVATIONS : "reserve"
    LIVRES ||--o{ RESERVATIONS : "est reserve"
    UTILISATEURS ||--o{ AUDIT_LOGS : "effectue"
```

- **Jeu de données réaliste (> 1 an d'historique)** :
  - **7** catégories · **34** titres (**260** exemplaires) · **29** utilisateurs (`3` admins, `26` étudiants) · **270** locations (`21/10/2025` → `14/12/2026`) · **5** réservations · **8** paramètres.
- **Notes orateur** :
  > « Le stock disponible est toujours mathématiquement cohérent avec les emprunts non retournés grâce aux contraintes CHECK et aux verrous `FOR UPDATE` dans les transactions. »

---

### Slide 7 — Sécurité & Contrôle d'accès (RBAC)
- **Contenu à afficher** :
  - **Authentification** : connexion par email, identifiant ou matricule ; bouton afficher/masquer le mot de passe ; inscription publique **strictement verrouillée au rôle `etudiant`**.
  - **Protection des mots de passe** : hachage **bcrypt** avec sel aléatoire (aucun mot de passe affiché ou stocké en clair).
  - **Contrôle d'accès RBAC** : vérifié dans la navigation, les contrôleurs **et** les services métier (`Super Admin`, `Administrateur`, `Étudiant`).
  - **Sécurité SQL** : 100 % de requêtes paramétrées (protection contre les injections SQL).
  - **Identifiants sensibles isolés** : fichier local `config.local.json` exclu de Git via `.gitignore`.
  - **Garde-fous métier** : impossible de supprimer le dernier administrateur actif, ni de consulter les emprunts d'un autre étudiant.
  - **Journal d'audit** : traçabilité complète (`LOGIN`, `CREATE`, `UPDATE`, `DELETE`, `LOAN`, `RETURN`, `EXTEND`, `IMPORT`, `EXPORT`, `BACKUP`, `SETTINGS`).
- **Visuel recommandé** : Capture d'écran de l'écran de connexion (`LoginView`) + schéma des 3 rôles.
- **Notes orateur** :
  > « Un étudiant ne pourrait pas accéder aux fonctions d'administration même en appelant un service directement, car les permissions sont systématiquement revérifiées côté service. »

---

### Slide 8 — Interface & Expérience Utilisateur (UX/UI)
- **Contenu à afficher** :
  - **Identité sobre et professionnelle** inspirée du storyboard initial.
  - **Navigation latérale persistante** structurée en 3 sections (`Pilotage`, `Gestion`, `Outils & Système`) avec **badges temps réel** (retards en rouge, réservations en or).
  - **Tableaux interactifs** : pagination, tri multi-colonnes (`▲`/`▼`), alternance de lignes, états vides explicites, menus **clic droit** contextuels.
  - **Productivité** : recherche en direct (*placeholders* + bouton `×`), sélecteurs filtrables dans les dialogues, notifications *toast* non bloquantes, confirmations avant suppression.
  - **Raccourcis clavier** : `Ctrl+F` (rechercher) · `F5` (actualiser) · `Échap` (fermer une modale).
- **Visuel recommandé** : Capture d'écran du storyboard côte à côte avec l'application finale.
- **Notes orateur** :
  > « Nous sommes partis du storyboard fourni et nous l'avons enrichi avec un vrai système de design, 54 icônes vectorielles sans emojis et une interface qui s'adapte au redimensionnement. »

---

### Slide 9 — Tableau de bord Administrateur & Rapports
- **Contenu à afficher** :
  - **Bannière d'alerte dynamique** en cas de retards ou de réservations en attente.
  - **6 indicateurs clés temps réel** calculés depuis MySQL :
    - Total des exemplaires (et nombre de titres) · Disponibles · Étudiants · Emprunts en cours · Retards · Réservations en attente.
  - **4 graphiques Matplotlib** intégrés :
    1. Répartition des livres par catégorie (*donut*).
    2. Évolution mensuelle des emprunts.
    3. Livres les plus empruntés (*barres horizontales*).
    4. Comparaison des statuts de location (*en cours, retournées, en retard*).
  - **Vue Rapports dédiée** avec **filtre de période dynamique** (`Ce mois-ci`, `3 / 6 / 12 derniers mois`, `Tout l'historique`) et export PDF en 1 clic.
- **Visuel recommandé** : Capture d'écran de `Tableau de bord` + capture de `Rapports & Stats`.
- **Notes orateur** :
  > « Aucune statistique n'est codée en dur : toutes les courbes et tous les compteurs sont recalculés directement par des agrégations SQL à chaque ouverture ou actualisation. »

---

### Slide 10 — Gestion du Catalogue, des Catégories & des Réservations
- **Contenu à afficher** :
  - **Catalogue des livres** : CRUD complet, recherche multi-critères, filtres (catégorie, disponibilité), unicité de l'ISBN, fiche détaillée, **emprunt rapide** (admin) et **réservation directe** (étudiant).
  - **Gestion des catégories** : CRUD, compteur d'ouvrages et **réaffectation sécurisée** avant suppression d'une catégorie non vide.
  - **Réservations** : workflow complet `En attente` → `Validée` → `Convertie en emprunt` (ou `Annulée` / `Expirée` automatiquement).
- **Visuel recommandé** : Capture d'écran de `Catalogue livres` + capture de `Réservations`.
- **Notes orateur** :
  > « L'intégrité est maintenue jusque dans les suppressions : on ne peut ni supprimer un livre emprunté, ni effacer une catégorie contenant des ouvrages sans réaffecter ceux-ci. »

---

### Slide 11 — Gestion des Étudiants & Administrateurs
- **Contenu à afficher** :
  - **Étudiants** : matricule unique, coordonnées, statut (`Actif`/`Inactif`), nombre d'emprunts en cours, **historique individuel complet** dans une modale dédiée.
  - **Administrateurs** : gestion des rôles (`Super Admin` / `Administrateur`), activation/désactivation, aucun mot de passe affiché, **protection du dernier administrateur actif**.
  - **Profil personnel** : modification des informations, photo de profil recadrée en cercle, changement de mot de passe après vérification de l'ancien.
- **Visuel recommandé** : Capture d'écran de `Étudiants` et de `Mon profil`.
- **Notes orateur** :
  > « Lorsqu'un étudiant possède un historique d'emprunts, le système privilégie sa désactivation plutôt que sa suppression afin de préserver la traçabilité documentaire. »

---

### Slide 12 — Gestion des Emprunts, Retours & Règles métier
- **Contenu à afficher** :
  - **Opérations transactionnelles atomiques** (`START TRANSACTION` + `FOR UPDATE`) :
    - Emprunt impossible si stock = `0` ou si **quota étudiant atteint** (5 livres max configurable).
    - Emprunt : `quantite_disponible - 1`.
    - Retour : `quantite_disponible + 1` (double retour strictement interdit).
  - **Détection automatique des retards** par comparaison avec la date du jour.
  - **Colonne Délai dynamique** : `Dans 6 j`, `Aujourd'hui`, `Retard : 5 j`, `Rendu à temps`.
  - **Prolongation en 1 clic** (`+7 j` configurable).
  - **Documents PDF instantanés** : reçu d'emprunt individuel et avis de relance pour retard.
- **Visuel recommandé** : Capture d'écran de `Locations` montrant les différents statuts colorés.
- **Notes orateur** :
  > « Le cœur critique d'une bibliothèque est la gestion des emprunts et retours. Ici, chaque opération est transactionnelle : en cas d'erreur, la base effectue un rollback automatique. »

---

### Slide 13 — Centre d'Import / Export, PDF & Sauvegardes
- **Contenu à afficher** :
  - **Importation d'une bibliothèque existante** (Livres, Étudiants, Catégories, Locations) :
    - Formats : **CSV** (détection auto `,`/`;` et encodage), **Excel `.xlsx`**, **JSON**.
    - **Auto-mapping intelligent** des colonnes (FR/EN) ajustable manuellement.
    - **Prévisualisation & validation** ligne par ligne avant écriture.
    - Gestion des doublons (*Ignorer* ou *Mettre à jour / Upsert*) et création auto des catégories.
    - **Modèles prêts à remplir** (`.xlsx` / `.csv`).
  - **Exportation multi-formats** : Excel stylisé, CSV, JSON pour toutes les tables.
  - **Documents PDF officiels (ReportLab)** : rapport statistique avec graphique, catalogue imprimable, reçus d'emprunt, relances de retard.
  - **Sauvegarde & Restauration complète JSON** (archive sans mots de passe en clair).
- **Visuel recommandé** : Capture d'écran des 3 onglets de `Import / Export`.
- **Notes orateur** :
  > « C'est un atout majeur pour une mise en production réelle : une bibliothèque existante peut migrer son fichier Excel en quelques clics sans aucune ligne de code. »

---

### Slide 14 — Espace Étudiant, Audit & Paramètres
- **Contenu à afficher** :
  - **Espace Étudiant** (isolation stricte de ses propres données) :
    - Tableau de bord personnel avec bannière d'alerte retard, 4 KPIs, prochaines échéances et derniers emprunts.
    - Consultation du catalogue, création/annulation de réservations et gestion du profil.
  - **Journal d'audit** : recherche et filtrage par type d'action + export Excel.
  - **Paramètres centralisés** : durée d'emprunt, quota étudiant, durée de prolongation, validité des réservations et identité affichée sur les PDF.
- **Visuel recommandé** : Capture d'écran de `Mon tableau de bord` (étudiant) + `Paramètres`.
- **Notes orateur** :
  > « Chaque règle métier (14 jours, quota de 5 livres, prolongation de 7 jours) est modifiable par l'administrateur sans toucher au code source. »

---

### Slide 15 — Tests, Validation & Qualité
- **Contenu à afficher** :
  - **Suite de tests automatisés (`unittest`)** exécutée sur une base de test dédiée (`bibliotheque_test_db`) :
    - **11 / 11 tests réussis** (en ~16 s).
    - Scénarios vérifiés : hachage `bcrypt`, inscription/validation, RBAC, réaffectation de catégories, emprunts/retours/retards, protection du dernier admin, profil/mot de passe, réservations/conversion, quotas/prolongation, import/export Excel/CSV/JSON & sauvegarde, génération PDF & audit.
  - **Validation graphique complète** :
    - **12 vues administrateur** + **5 vues étudiant** + écrans de connexion/inscription vérifiés sans erreur.
- **Visuel recommandé** : Capture du terminal montrant `Ran 11 tests ... OK` + encadré de synthèse `100 % réussi`.
- **Notes orateur** :
  > « Tous nos tests tournent contre un vrai serveur MySQL dans une base dédiée, ce qui valide à la fois la logique Python et les contraintes SQL réelles sans altérer les données de démonstration. »

---

### Slide 16 — Conclusion & Perspectives (Évolutions v3.0)
- **Contenu à afficher** :
  - **Bilan** : BiblioDesk v2.0 est un logiciel complet, sécurisé, documenté et prêt à être exploité.
  - **Perspectives d'évolution (v3.0)** :
    - Codes-barres / QR codes & support douchette USB + cartes de lecteur PDF.
    - Notifications email automatiques (SMTP) pour retards et réservations prêtes.
    - Mode sombre commutable et couvertures de livres.
    - Emprunts par lot (panier) et suivi physique par cote / état d'exemplaire.
    - Packaging exécutable Windows (`.exe` via PyInstaller) et sauvegardes automatiques quotidiennes.
  - **Merci pour votre attention !** — *Questions & Démonstration en direct*
- **Notes orateur** :
  > « Je vous remercie pour votre attention. Je vous propose maintenant une courte démonstration en direct de l'application avant de répondre à vos questions. »

---

## Scénario de démonstration en direct (5 minutes)

> **Avant la soutenance** : vérifiez que **WAMP / MySQL (`wampmysqld64`)** est démarré, puis lancez `python main.py` dans le dossier `bibliodesk/`.

1. **Connexion Admin** (`azaria` / `Azaria@2026` ou `admin` / `Admin@2026`) → montrer l'écran de connexion et l'icône œil du mot de passe.
2. **Tableau de bord** → commenter la bannière d'alerte retards, les 6 KPIs, les 4 graphiques Matplotlib et les dernières locations.
3. **Catalogue livres** → faire une recherche en direct (`Clean`), filtrer par catégorie, ouvrir la fiche d'un livre, montrer le menu clic droit.
4. **Locations** → montrer la colonne *Délai*, enregistrer un nouvel emprunt (sélecteur filtrable), prolonger un emprunt, puis enregistrer un retour et montrer la mise à jour du stock.
5. **Import / Export** → montrer un téléchargement de modèle `.xlsx`, puis l'onglet *Rapports PDF* (générer un rapport PDF en direct).
6. **Rapports & Stats** → changer la période (`6 derniers mois` → `Tout l'historique`).
7. **Journal d'audit** → montrer que toutes les actions effectuées pendant la démo viennent d'être tracées automatiquement !
8. **Déconnexion → Connexion Étudiant** (`ETU001` / `Etudiant@2026`) → montrer que l'étudiant ne voit que **son** espace personnel, **ses** emprunts et peut réserver un livre.

---

## Questions probables du jury & réponses rapides

- **Pourquoi Tkinter et pas une application web (Django/React) ?**
  > Tkinter est imposé par le cahier des charges et répond à un besoin de logiciel desktop local rapide, autonome et utilisable même sans connexion Internet.
- **Comment empêchez-vous les injections SQL ?**
  > Toutes les requêtes utilisent des paramètres `%s` via `mysql-connector-python` ; aucune donnée utilisateur n'est jamais concaténée dans une requête SQL.
- **Que se passe-t-il si deux personnes essaient d'emprunter le dernier exemplaire ?**
  > `LocationService` utilise une transaction MySQL avec verrou de ligne (`SELECT ... FOR UPDATE`) : le second emprunt est bloqué proprement et le stock ne peut jamais devenir négatif (renforcé par une contrainte `CHECK`).
- **Comment sont sécurisés les mots de passe ?**
  > Ils sont hachés avec **bcrypt** (sel aléatoire, coût `12`). Même en accédant à la base MySQL ou au journal d'audit, aucun mot de passe n'apparaît en clair.
- **Comment un étudiant ne peut-il pas accéder à l'espace administrateur ?**
  > Le RBAC est appliqué à trois niveaux : menu latéral/routeur, contrôleurs et services métier (`require_admin`).
- **Comment migrer une bibliothèque déjà existante ?**
  > Via le module **Import / Export**, qui accepte CSV, Excel et JSON, propose un auto-mapping des colonnes, une prévisualisation des anomalies et la gestion des doublons avant toute écriture en base.
