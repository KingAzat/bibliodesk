# BiblioDesk v2.0 — Édition Professionnelle

Application desktop complète de gestion de bibliothèque universitaire développée en **Python 3**, **Tkinter / ttkbootstrap**, **MySQL**, **Matplotlib**, **ReportLab**, **openpyxl**, **bcrypt** et **Pillow**, selon une architecture **MVC** modulaire.

## 1. Nouveautés & Fonctionnalités clés (v2.0)

- **Identité visuelle éditoriale** : palette bleu marine profond (`#0F2740`), ivoire chaud (`#F5F4F0`), émeraude sauge (`#237364`), or bruni (`#C8933A`) et cramoisi (`#C64242`), 54 icônes vectorielles Pillow, boutons avec effets de survol, badges de notification sur le menu latéral et raccourcis clavier (`Ctrl+F` rechercher, `F5` actualiser).
- **Centre d'Import / Export & Sauvegardes** :
  - Importation de données d'une bibliothèque existante en **CSV** (détection auto `,` / `;` / UTF-8 / CP1252), **Excel (.xlsx)** et **JSON** pour les **Livres**, **Étudiants**, **Catégories** et **Locations**.
  - **Auto-mapping intelligent** des colonnes (FR/EN) modifiable à la main, **prévisualisation & validation** ligne par ligne avant écriture, mode *Ignorer les doublons* ou *Mettre à jour (Upsert)*, création automatique des catégories manquantes.
  - Génération de **modèles prêts à remplir** (`.xlsx` et `.csv`).
  - Exportation stylisée **Excel (.xlsx)**, **CSV** et **JSON** de toutes les tables.
  - **Sauvegarde et restauration complète JSON** de la bibliothèque.
- **Rapports & Documents PDF officiels (ReportLab)** :
  - Rapport statistique complet avec graphique intégré, catalogue imprimable par catégorie, **reçus d'emprunt individuels** et **lettres de relance pour retards** (unitaires ou groupées).
- **Réservations, Quotas & Prolongations** :
  - Réservation en ligne par les étudiants depuis le catalogue et conversion en emprunt actif en 1 clic côté administrateur.
  - **Quota maximal d'emprunts simultanés** configurable par étudiant.
  - **Prolongation d'échéance** en 1 clic (`+7 j` configurable) et colonne **Délai** dynamique (`Dans 6 j`, `Aujourd'hui`, `Retard : 5 j`).
- **Tableau de bord & Rapports filtrables** : 6 KPIs, bannières d'alerte retards/réservations, 4 graphiques Matplotlib et filtre de période dynamique (`Ce mois-ci`, `3/6/12 derniers mois`, `Tout l'historique`).
- **Journal d'audit & Paramètres** : traçabilité complète des opérations sensibles et configuration centralisée des règles métier et de l'identité de la bibliothèque (utilisée sur les PDF).
- **Ergonomie avancée** : recherche en direct avec textes indicatifs (*placeholders*) et bouton effacer, menus contextuels **clic droit**, tri multi-colonnes (`▲`/`▼`) et sélecteurs filtrables dans les dialogues de prêt et de réservation.

## 2. Installation

```bash
cd bibliodesk
pip install -r requirements.txt
```

Configurez vos accès MySQL dans `config.local.json` (voir `config.example.json`), puis initialisez ou migrez la base :

```bash
python -m database.init_db
```

*(Sans `--reset`, vos données existantes sont conservées et les nouvelles tables v2.0 sont ajoutées automatiquement.)*

## 3. Lancement

```bash
python main.py
```

### Comptes de démonstration

| Rôle | Identifiant / Email | Mot de passe |
|---|---|---|
| Super Admin | `admin` / `admin@bibliodesk.com` | `Admin@2026` |
| Administrateur | `azaria` / `azaria@bibliodesk.com` | `Azaria@2026` |
| Étudiant (`ETU001`) | `ETU001` / `issa@gmail.com` | `Etudiant@2026` |

## 4. Tests automatisés

```bash
python -m unittest discover -s tests -v
```
