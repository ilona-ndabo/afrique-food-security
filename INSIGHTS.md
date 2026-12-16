# INSIGHTS : cinq conclusions de l'analyse

Données : GRFC (Global Report on Food Crises), éditions 2017 à 2025, 48 pays d'Afrique subsaharienne (l'Afrique du Nord est classée MENA par le GRFC et n'est pas couverte). Indicateur : part de la population analysée en phase 3 ou plus de l'IPC / Cadre Harmonisé (crise, urgence ou catastrophe), et nombre de personnes correspondant.

Tous les chiffres viennent de `notebooks/01_nettoyage_et_eda.ipynb` (section indiquée entre parenthèses). Les données nettoyées du notebook sont identiques à celles de `dbt` et de l'application (contrôle automatique à la section 5 du notebook). Base de travail : **340 lignes pays-année avec estimation, 41 pays, 2016 à 2025**, groupes « réfugiés » exclus.

---

## 1. La part en crise a doublé, et ce n'est pas un effet de couverture ; le nombre de personnes, lui, est gonflé par la couverture

- Part agrégée : **9,7 %** en 2016 (34 pays) → **19,9 %** en 2024 (33 pays), soit x2,05.
- Sur les **26 pays suivis chaque année** : **10,9 % → 19,7 %**. La hausse ne vient donc pas de l'entrée de nouveaux pays dans la base.
- Personnes en phase 3+ : **65 M → 173 M** (x2,64). Cette croissance dépasse celle de la part parce que la **population analysée a augmenté de 29 %** (672 M → 866 M) : on mesure davantage de monde.
- Le plus grand saut est **2019 → 2020 : 13,1 % → 17,0 %** (+3,9 points), puis la part ne redescend jamais sous 16,6 %.

*À retenir* : pour suivre l'évolution, il faut utiliser la part (et l'échantillon constant), pas le total de personnes. (Notebook 6.3)

## 2. Proportion et effectif racontent deux histoires, parce que la taille du pays n'explique pas sa proportion

- Corrélation (Spearman) entre taille du pays et **part** en crise : **-0,10**, soit aucun lien. Entre taille et **effectif** : **0,64**.
- En 2024, **5 pays concentrent 65 % des personnes** en phase 3+ et **10 pays 80 %** : Nigéria 31,8 M, Soudan 25,6 M, RD Congo 25,6 M, Éthiopie 22,0 M, Soudan du Sud 7,1 M.
- Mais le **Nigéria n'est qu'à 16 %** de sa population, alors que le **Soudan du Sud (56 %)** et le **Soudan (54 %)** ont plus de la moitié de la leur touchée. Le Soudan du Sud est n°1 en proportion, 5e en effectif ; le Nigéria est n°1 en effectif, mais loin du top 10 en proportion.

*À retenir* : « le pays le plus touché » n'a pas de sens sans préciser la mesure. L'application propose les deux (filtre « Indicateur »). (Notebook 6.4 et 7)

## 3. L'Afrique de l'Ouest paraît 3 fois moins touchée, mais méthode et région sont une seule variable

- Médianes par sous-région : Afrique centrale et australe **25 %**, Est **20,5 %**, Ouest **7 %**.
- Mais **les 139 lignes d'Afrique de l'Ouest utilisent toutes le Cadre Harmonisé (CH), et aucune autre ligne ne l'utilise**. Médianes par méthode : IPC **24 %**, CH **7 %**, FEWS NET **5 %** (test de Kruskal-Wallis très significatif dans les deux cas, p < 10^-30).
- On ne peut donc pas séparer « l'Ouest va mieux » de « le CH mesure autrement ». À méthode égale (IPC), l'écart entre l'Afrique centrale et australe (26 %) et l'Est (22,5 %) est, lui, modeste.

*À retenir* : la comparaison Ouest contre le reste est à présenter avec cette réserve. Une conclusion régionale solide demanderait des données mesurées par la même méthode. (Notebook 7.1 et 7.2)

## 4. Le conflit explique l'échelle de la crise, pas son intensité

- Médiane de la part selon le facteur principal (GRFC) : climat **19 %**, chocs économiques **13,5 %**, conflit **12 %**. Le facteur **ne change pas significativement le niveau** (Kruskal-Wallis, p = 0,11), et la corrélation entre « le conflit est le facteur principal » et la part est de **-0,03**.
- Pourtant, en 2024, **10 pays où le conflit est le facteur principal concentrent 58 % des personnes** (100 M sur 173 M), contre 35 % pour le climat (14 pays) et 7 % pour les chocs économiques (9 pays).
- Explication : les pays en conflit sont grands (Nigéria, Soudan, RD Congo). Taille et facteur de conflit : corrélation 0,29 avec la population, 0,35 avec l'effectif.

*À retenir* : les crises liées au climat touchent proportionnellement autant (voire plus) de monde ; les crises de conflit pèsent surtout par le nombre. Le facteur est celui que renseigne le GRFC, ce n'est pas une analyse causale. (Notebook 7 et 7.4)

## 5. Les crises sont durables : le classement des pays change très peu d'une année à l'autre

- Corrélation de rangs entre l'année *t* et *t+1* : **0,82 en moyenne** (de 0,73 à 0,94 selon les années). Un pays très touché une année l'est presque toujours la suivante.
- Ce n'est pas un artefact des estimations reconduites : **14 paires sur 259 (5 %)** ont un effectif strictement identique deux années de suite, et en les retirant la corrélation reste à **0,80**.
- Corollaire : la hausse globale de la conclusion 1 se produit **sans bouleversement du classement** : ce sont les mêmes pays qui restent en tête.

*À retenir* : les situations sont structurelles. L'aide d'urgence répond à des crises qui reviennent aux mêmes endroits, ce qui plaide pour suivre les mêmes pays dans la durée. (Notebook 7.3)

---

## Précautions de lecture

- **Couverture inégale** : seulement 344 des 475 lignes africaines ont une estimation, et le nombre de pays varie de 29 à 36 selon l'année. Les pays absents ne sont pas « sans problème » : ils n'ont simplement pas été analysés. Aucune valeur manquante n'a été remplacée par une moyenne.
- **Ce n'est pas un échantillon aléatoire** : le GRFC retient les pays où une crise est suspectée. Les conclusions valent pour ces pays, pas pour toute l'Afrique.
- **2025 est partielle** (29 pays, base de septembre) : elle est affichée mais jamais comparée aux années complètes.
- **Zéros suspects** : la Zambie (2016, 2017) affiche une part de 0 % sans effectif. La valeur est conservée mais marquée `suspect_zero_share` dans le CSV.
- **Corrélation n'est pas causalité** : un même pays apparaît plusieurs années (observations non indépendantes) ; les corrélations donnent un ordre de grandeur, pas un test.
- **Corrélations mécaniques** : la phase 4 fait partie de la phase 3+ (corrélation 0,88 par construction). Ce n'est pas une conclusion.
- **Aucun lien démontré entre couverture et gravité** : la part de population analysée et la part en crise sont corrélées à -0,06. Rien n'indique que les pays les plus touchés soient moins bien couverts.

## Reproduire

```bash
pip install -r requirements-notebook.txt
jupyter lab notebooks/01_nettoyage_et_eda.ipynb      # tout exécuter
```
