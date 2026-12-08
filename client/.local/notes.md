Actions:

Ci: enregistrement client
Ci: suppression client
Ci: mise à jour client

Co: créer commande
Co: mise à jour commande
Co: suppression commande

A: vérification du stock

A: ajout d'article
A: suppression de stock
A: mise à jour de stock

Co: vérification des commandes en attentes d'approvisionnement

Data:

Client:
id
nom
adresse
mail

Commande:
id
client
article[]
nombreDésiré[]
nombreRemplis[]

Article:
id
nom
nombre

Endpoint:
| VERBE  | Resource   | Paramètre |
| ------ | ---------- | --------- |
| GET    | /client/   | PathParam |
| POST   | /client/   | Body      |
| DELETE | /client/   | PathParam |
| PUT    | /client/   | Body      |
| GET    | /commande/ | N/A       |
| POST   | /commande/ | Body      |
| PUT    | /commande/ | Body      |
| DELETE | /commande/ | PathParam |
| GET    | /stock/    | PathParam |
| POST   | /stock/    | PathParam |
| DELETE | /stock/    | PathParam |
| PUT    | /stock/    | Body      |

