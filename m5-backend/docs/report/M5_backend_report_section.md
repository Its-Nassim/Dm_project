# Section du rapport — Serveur Flask (M5)

## Rôle et architecture

Le serveur Flask relie le site web (M6) aux modèles de M4. Il ne contient aucun apprentissage : il charge
des pipelines scikit-learn déjà ajustés (prétraitement + estimateur, un fichier joblib par modèle) et les
applique à des maisons reçues en JSON ou en CSV.

```
Navigateur ─▶ Flask (validation) ─▶ DataFrame (colonnes d'apprentissage) ─▶ Pipeline joblib ─▶ JSON / CSV
```

Règles d'intégration respectées : le modèle est entraîné hors ligne ; la chaîne complète est enregistrée dans un
seul fichier ; les six fichiers sont lus **une seule fois**, au démarrage ; le prix demandé fait partie des
entrées ; aucune colonne auxiliaire de la cible (`peer_median`, `ratio`…) n'est acceptée ni utilisée ; la version
de scikit-learn est épinglée (`1.9.1`) et comparée à celle du fichier de métadonnées au démarrage.

## Six modèles

M4 a comparé six familles ; le serveur les expose toutes. Le SVM, retenu par M4, est le modèle par défaut ; les
cinq autres sont réajustés par `scripts/export_models.py` avec les meilleurs paramètres trouvés par M4, sur le
découpage d'apprentissage officiel de M3. Les prédictions de ces modèles sur le jeu de test reproduisent exactement
le tableau de M4 (exactitude : SVM 0,852 ; arbre 0,683 ; forêt 0,643 ; K-NN 0,622 ; Bayes naïf 0,598 ; Zero-R 0,586).
Le paramètre `?model=` choisit le modèle, `/predict_all` classe une maison avec tous les modèles pour les comparer
et `/model_info` donne les métriques, les paramètres et, pour les arbres, l'importance des variables.

## Validation des entrées

Le schéma `feature_schema.json` est la seule source des colonnes, des plages et des libellés. Pour chaque maison :
prix obligatoire et strictement positif ; code postal à cinq chiffres ; valeurs numériques non négatives, entières
quand le schéma l'exige, 0 ou 1 pour les indicateurs ; une valeur vide autre que le prix est remplacée par la
médiane d'apprentissage (avec un avertissement). Toutes les erreurs d'une maison sont renvoyées ensemble, avec le
nom du champ, sous le code HTTP 400. Une valeur hors de la plage apprise ou un code postal inconnu donne un
avertissement, pas une erreur : le modèle sait seulement rendre un résultat peu fiable dans ces cas (voir la section
de M4 sur les quartiers inconnus).

Le site de M6 envoie `yr_renovated` (une année) alors que le modèle attend `renovated` (0 ou 1) : le serveur applique
la règle de M1 (`renovated = yr_renovated ≠ 0`). Le prototype initial refusait ce payload.

## Lot de maisons

Le CSV est lu comme du texte (le code postal reste un identifiant), le séparateur `,` ou `;` est détecté. Les colonnes
obligatoires sont vérifiées avant tout calcul ; une ligne invalide est signalée avec son numéro sans bloquer les
autres ; les lignes valides sont classées en **un seul appel** au modèle. Le fichier de résultats reprend le CSV de
l'utilisateur et ajoute la classe, son libellé, les quatre probabilités, les avertissements et l'erreur éventuelle.
Les fichiers sont nommés au hasard, servis seulement si leur nom respecte un motif strict (pas de chemin) et supprimés
après une heure.

## Robustesse et journalisation

Chaque requête est journalisée (méthode, chemin, code, durée) ; les refus de validation le sont au niveau
« warning » ; une exception imprévue renvoie une erreur 500 générique et son détail va dans le journal. Les limites
(5 Mo, 5 000 lignes) évitent qu'un fichier trop gros bloque le serveur.

## Tests et résultats

106 tests automatiques (`python -m pytest m5-backend/tests`, 2 secondes), complétés par des essais `curl` sur le
serveur lancé :

| Cas | Résultat |
|---|---|
| Maison valide, SVM | 200, classe et probabilités, 26 ms |
| Prix égal à 0 | 400, `price: must be greater than 0` |
| Valeurs invalides multiples | 400, un message par champ |
| Modèle inconnu / modèle sans fichier | 400 / 503 |
| CSV de 20 maisons valides | 200, 20 prédites, fichier téléchargeable |
| CSV de 6 maisons dont 3 invalides | 200, 3 prédites, 3 erreurs avec leur numéro de ligne |
| CSV vide, sans ligne, sans fichier, non UTF-8 | 400 avec un message clair |
| CSV avec colonne obligatoire absente | 400, colonnes attendues et trouvées |
| CSV de 5 000 lignes, SVM | 200 en 6,1 s |
| CSV de plus de 5 000 lignes / de plus de 5 Mo | 400 / 413 |
| Nom de fichier de résultats falsifié (`../`) | 404 |

Un essai a révélé un défaut du premier code : la route React `/prediction` commençait par `/predict` et était traitée
comme une route d'API ; la comparaison porte désormais sur le premier segment exact du chemin, avec un test.

## Limites

- Le serveur de développement de Flask traite une requête à la fois par processus ; pour un usage réel, un serveur
  WSGI (gunicorn, waitress) serait nécessaire.
- Les modèles sont chargés à froid : le premier démarrage lit environ 25 Mo de fichiers joblib.
- Un modèle enregistré avec une autre version de scikit-learn peut être refusé ; le serveur le signale au démarrage.
