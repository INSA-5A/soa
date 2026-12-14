# Architecture du projet SOA

L’application sépare la gestion des clients, des articles et des commandes en trois microservices Spring Boot. Une API Gateway route les requêtes des consommateurs, Eureka tient le registre des services et Spring Cloud Config fournit leur configuration depuis GitHub.

## Vue d’ensemble

```mermaid
---
config:
  flowchart:
    curve: linear
    nodeSpacing: 28
    rankSpacing: 62
---
flowchart LR
    APPELANT["Consommateur HTTP"] -->|"/api/..."| GATEWAY["API Gateway · 8080"]
    GATEWAY -->|"Routage REST"| METIER
    GATEWAY -.->|"Consulte le registre"| EUREKA["Eureka · 8761"]
    EUREKA <-.->|"Inscription des services"| METIER
    GITHUB["GitHub<br/>INSA-5A/soa-config"] -->|"Fichiers YAML"| CONFIG["Spring Cloud Config · 8888"]
    CONFIG <-->|"Configuration au démarrage"| METIER

    subgraph METIER["Microservices métier et bases MySQL"]
        direction LR
        CLIENT["client-service · 8081"] <-->|"JDBC/TLS"| DBCLIENT[("MySQL clients")]
        ORDER["order-service · 8082"] <-->|"JDBC/TLS"| DBORDER[("MySQL commandes")]
        ARTICLE["article-service · 8083"] <-->|"JDBC/TLS"| DBARTICLE[("MySQL articles")]
    end
```

La Gateway dirige `/api/client/**`, `/api/order/**` et `/api/article/**` vers le microservice correspondant. Chaque base MySQL se trouve sur la ligne de son service.

## Rôle des composants

| Composant | Module | Rôle |
|---|---|---|
| Clients | `client/` | Crée, consulte, modifie et supprime des clients. Fournit une route pour vérifier leur existence. |
| Articles | `article/` | Gère les articles et leurs quantités. Vérifie la disponibilité du stock et traite les restitutions. |
| Commandes | `order/` | Gère les commandes et leurs lignes, suit les quantités demandées et satisfaites, et liste les commandes en attente. |
| API Gateway | `api_gateway/` | Expose les routes sous `/api` et transfère chaque requête à une instance du service métier associé. |
| Découverte | `ms_discovery/` | Héberge Eureka. Le registre associe un nom de service aux adresses et ports de ses instances. |
| Configuration | `ms_config/` | Sert les fichiers YAML du dépôt de configuration aux trois microservices métier. |
| Interface de test | `utilisation/` | Forme les requêtes HTTP à partir des champs saisis et affiche les réponses. Elle utilise actuellement les ports directs `8081`, `8082` et `8083`. |

## Démarrage du microservice client

```mermaid
sequenceDiagram
    participant GH as GitHub
    participant CS as Config Server
    participant MS as client-service
    participant DB as MySQL
    participant EU as Eureka
    participant GW as Gateway

    MS->>CS: Demande de configuration pour client-service
    CS->>GH: Synchronisation du dépôt soa-config
    GH-->>CS: Fichiers YAML
    CS-->>MS: Configuration de client-service
    MS->>DB: Ouverture de la connexion
    DB-->>MS: Connexion établie
    MS->>EU: Enregistrement du nom, de l’adresse et du port
    EU-->>MS: Confirmation
    GW->>EU: Récupération du registre
    EU-->>GW: Liste des instances disponibles
```

## Communications entre les services

```mermaid
flowchart LR
    ORDER["order-service"] -->|"GET · vérifie le client"| CLIENT["client-service"]
    ORDER -->|"PUT · restitue le stock"| ARTICLE["article-service"]
```

Le schéma montre les échanges métier prévus par le code. Leur résolution dépend de l’alignement des identifiants Eureka décrit plus bas.

1. **Entrée par la Gateway.** Une requête comme `GET http://localhost:8080/api/article/42` correspond à la route `/api/article/**`. La Gateway retire le segment `/api` avec `StripPrefix=1`, puis transmet `GET /article/42` à une instance de `article-service`. La cible `lb://article-service` utilise Spring Cloud LoadBalancer et les instances connues d’Eureka. La réponse remonte par la Gateway. [Routes de la Gateway](api_gateway/src/main/resources/application.yaml) · [Spring Cloud Gateway WebFlux](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/global-filters.html)
2. **Création d’une commande.** `order` appelle directement en HTTP la route `GET /client/exists/{id}` avec un `RestClient` configuré pour résoudre un nom de service via Spring Cloud LoadBalancer. Il enregistre la commande dans sa propre base quand le client existe. [Contrôleur des commandes](order/src/main/java/fr/insa/ms/commerce/controller/OrderResource.java)
3. **Restitution de stock.** Si une modification retire des unités déjà satisfaites, `order` enregistre le retour en attente dans sa base, puis appelle `PUT /article/{id}/stock/returns/{returnId}`. Les retours en attente sont retentés périodiquement. `article` enregistre l’identifiant du retour dans sa propre base pour que le même retour soit crédité une seule fois. [Retours côté commandes](order/src/main/java/fr/insa/ms/commerce/service/OrderStockReturns.java) · [Traitement côté articles](article/src/main/java/fr/insa/ms/commerce/controller/ArticleResource.java)

Les commandes référencent les clients et les articles par identifiant. Chaque service accède à son schéma MySQL et les échanges entre services passent par leurs API REST.

## Création d’un client via la Gateway

La Gateway actualise régulièrement sa copie du registre Eureka. Quand elle reçoit `POST /api/client` sur le port `8080`, elle choisit une instance de `client-service` et retire le préfixe `/api`. L’interface de test `utilisation` appelle directement `POST /client` sur le port `8081`.

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant G as Gateway
    participant E as Eureka
    participant C as ClientResource
    participant I as ClientInformations
    participant R as ClientRepository
    participant B as MySQL

    G->>E: Actualisation périodique du registre
    E-->>G: Instances disponibles

    U->>G: POST /api/client + JSON
    G->>C: POST /client + JSON
    C->>C: createClient()
    C->>I: toClient(null)
    I-->>C: Objet Client
    C->>R: save(client)
    R->>B: INSERT INTO client
    B-->>R: Identifiant généré
    R-->>C: Client enregistré avec son identifiant
    C-->>G: HTTP 200 + JSON
    G-->>U: HTTP 200 + JSON
```

## Configuration et rôle de GitHub

- **Dépôt `soa`.** Il versionne le code des six applications, l’interface de test, le lanceur et le workflow GitHub Actions. Le workflow vérifie que les paramètres MySQL sont accessibles comme secrets d’organisation pendant son exécution. Le lanceur Windows alimente les processus locaux depuis son coffre chiffré. [Dépôt de l’application](https://github.com/INSA-5A/soa) · [Workflow](.github/workflows/database-secrets.yml) · [Lanceur](utilisation/lancer-services.ps1)
- **Dépôt `soa-config`.** Spring Cloud Config lit les fichiers YAML associés aux noms des applications métier. Au démarrage, chacune doit joindre Config Server, à `http://localhost:8888` par défaut. Les paramètres de connexion MySQL sont résolus à partir de la configuration et de variables d’environnement `BDD_*`. Les réglages de la Gateway et d’Eureka figurent dans leurs modules. [Config Server](ms_config/src/main/resources/application.yaml) · [Dépôt de configuration](https://github.com/INSA-5A/soa-config)

| Application | Fichier servi par Config Server | Variables MySQL du fichier |
|---|---|---|
| `client-service` | `client-service.yml` | `BDD_011_DATABASE`, `BDD_011_USERNAME`, `BDD_011_KEY` |
| `order-service` | `order-service.yml` | `BDD_012_DATABASE`, `BDD_012_USERNAME`, `BDD_012_KEY` |
| `article-service` | `article-service.yml` | `BDD_010_DATABASE`, `BDD_010_USERNAME`, `BDD_010_KEY` |

La répartition du tableau correspond à la [révision `00594f8` de `soa-config`](https://github.com/INSA-5A/soa-config/tree/00594f8652d3cd4170594d5c53a3de9bb5aac6f3).

## Points d’intégration de la version actuelle

- **Noms Eureka.** La Gateway cible `client-service`, `article-service` et `order-service`. Les appels internes d’`order` demandent encore `client` et `article`, et le lanceur attend les anciens noms dans le registre. La résolution et la vérification du démarrage exigent les mêmes identifiants que ceux annoncés à Eureka. [Appels client](order/src/main/java/fr/insa/ms/commerce/controller/OrderResource.java) · [Appels article](order/src/main/java/fr/insa/ms/commerce/service/OrderStockReturns.java) · [Lanceur](utilisation/lancer-services.ps1)
- **Répartition MySQL.** Le lanceur et la matrice du workflow associent encore `010` à `client`, `011` à `order` et `012` à `article`. Les fichiers servis par Config Server utilisent la répartition du tableau ci-dessus. [Lanceur](utilisation/lancer-services.ps1) · [Workflow](.github/workflows/database-secrets.yml)
- **Ordre de démarrage.** Config Server doit être disponible avant les services métier, et Eureka doit être disponible pour que les instances s’enregistrent. La Gateway peut ensuite router les requêtes vers les instances enregistrées. Le lanceur Windows démarre actuellement Eureka et les trois modules métier. Config Server et la Gateway se lancent depuis leurs modules. [Imports de configuration](client/src/main/resources/application.yaml) · [Lanceur](utilisation/lancer-services.ps1)
