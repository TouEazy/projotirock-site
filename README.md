# Site Projotirock

La carte des groupes de rock, metal et punk présentés sur la chaîne [Projotirock](https://www.youtube.com/@LeProjotirock).

## Comment ça marche

- Les groupes viennent du **Google Sheet** (onglet « Groupes »). Tant qu'il n'est pas branché, le site utilise `data/groupes.csv`.
- Le site se reconstruit **tout seul chaque nuit**, et à chaque modification de ce dépôt.
- Pour forcer une mise à jour tout de suite : onglet **Actions** › « Mise à jour du site » › **Run workflow**.
- La page `/rapport/` du site (non référencée par Google) liste ce qui demande ton attention : villes introuvables, nouvelles vidéos pas encore dans le tableur.

## Ajouter un groupe

Ajoute une ligne en haut de l'onglet « Groupes » du Google Sheet : Groupe, Ville, Genre, et le lien de la vidéo. C'est tout.
Si une ville n'est pas reconnue, remplis les colonnes facultatives `Latitude` et `Longitude` (clic droit sur Google Maps › copier les coordonnées).

## Réglages (`config.json`)

| Champ | Rôle |
|---|---|
| `domaine` | ton nom de domaine, sans https:// |
| `google_sheet_csv_groupes` | lien « Publier sur le web » de l'onglet Groupes, au format CSV |
| `google_sheet_csv_autres` | idem pour l'onglet Autres vidéos |
| `formulaire_proposer_groupe` | lien d'un Google Form « Proposer un groupe » |
| `editeur_nom`, `editeur_contact` | obligatoires pour les mentions légales |

## Pour tester en local

```
python3 build.py
cd dist && python3 -m http.server
```
