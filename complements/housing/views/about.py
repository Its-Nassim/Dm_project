"""Page À propos : méthode, limites et sources."""
from __future__ import annotations

import streamlit as st


def page() -> None:
    st.title("Comprendre le résultat")
    st.markdown("""
### D'où viennent ces pages
L'application du projet est le **site HousePrice AI** (module M6), relié au **serveur Flask** (module M5). Ces pages
la complètent. Elles ne refont ni la classification ni la lecture de fichiers CSV : elles utilisent le travail des modules.

| Module | Ce que les compléments utilisent |
|---|---|
| M1 | Les ventes brutes et nettoyées |
| M2 | Les classes de prix, les groupes de logements semblables et les exemples |
| M3 | La partition, le contrat d'entrée et la préparation des variables |
| M4 | Le modèle et ses résultats |
| M5 | Le chargement du modèle et le contrôle des logements |
| M6 | Le dernier logement classé sur le site |

### Ce que le modèle juge
Il compare le prix au pied carré d'un logement au prix médian de ses semblables : même code
postal, taille proche.

| Écart avec les semblables | Classe |
|---|---|
| plus de 15 % en dessous | Moins cher que la moyenne |
| entre −15 % et +15 % | Prix raisonnable |
| de +15 % à +40 % | Trop cher |
| +40 % et plus | Beaucoup trop cher |

Le modèle, un SVM à noyau RBF, a appris cette règle sur 17 142 logements. Il retrouve la bonne classe
pour 85 % des 4 286 logements de test. Appliquée directement, la règle fait mieux dans un quartier
connu : la page **Modèles** donne la comparaison.

### Comment ces pages expliquent et conseillent
- **Pourquoi cet avis ?** Les variables sont réunies en sept groupes. L'effet de chaque groupe est une
  valeur de Shapley : son effet moyen quand on passe d'un logement typique au logement étudié.
- **Négocier.** La limite raisonnable est la plus basse entre celle de la règle et celle du modèle.
- **Carte.** Les coordonnées viennent des données brutes. Le modèle ne les utilise pas.
- **Jeu.** Les logements viennent du jeu de test. Les quatre classes ont la même chance d'être tirées,
  donc le score du SVM y est différent de son exactitude générale.

### Ce que le modèle ne dit pas
- Il n'estime pas la valeur d'un bien et ne remplace pas une expertise.
- Il ne tient pas compte de la qualité : un logement au bord de l'eau est souvent classé
  « beaucoup trop cher » alors que son emplacement explique son prix.
- Les ventes datent de mai 2014 à mai 2015, dans le seul comté de King (État de Washington).

### Sources
Données : *House Sales in King County, USA* (Kaggle). Les modules M1 à M4 du dépôt décrivent le
nettoyage, la cible, le prétraitement et la comparaison des modèles.
""")
