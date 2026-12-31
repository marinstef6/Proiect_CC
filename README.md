# Marin Stefania-Florentina, EGOV1-A
# Purdel Richard-Iulian, EGOV1-A

# Popcorn in Actiune – Batalia filmelor!

## 1. Descrierea proiectului

Popcorn in Actiune este o aplicatie web care faciliteaza alegerea
unui film in cadrul unui grup de prieteni. Utilizatorii pot crea
camere virtuale, invita participanti, propune filme si vota
optiunile preferate. Aplicatia gestioneaza automat voturile
si determina filmul castigator.

Proiectul demonstreaza utilizarea tehnologiilor cloud-native
pentru containerizare, orchestrare, autoscaling, persistenta
datelor, observabilitate si gestionarea incidentelor.

Versiunea finala: 1.0.2

## 2. Functionalitati

- Crearea camerelor virtuale.
- Accesarea camerelor prin cod sau link.
- Inregistrarea participantilor folosind nickname-uri.
- Afisarea listei participantilor.
- Adaugarea filmelor cu titlu, gen, an, durata si poster optional.
- Afisarea participantului care a propus filmul.
- Stergerea propunerilor inainte de inceperea votarii.
- Un singur vot per participant in fiecare runda.
- Posibilitatea modificarii votului.
- Actualizarea automata a voturilor.
- Afisarea progresului votarii.
- Inchiderea votarii de catre gazda.
- Determinarea castigatorului si rezolvarea egalitatilor.
- Initierea unei noi runde de votare.

## 3. Arhitectura

Aplicatia utilizeaza o arhitectura cu trei componente:

| Componenta | Tehnologie | Responsabilitate |
|---|---|---|
| Frontend | HTML, CSS, JavaScript, Nginx | Interactiunea cu utilizatorii |
| Backend | Python, FastAPI | Gestionarea camerelor, participantilor si voturilor |
| Database | PostgreSQL 16 | Stocarea persistenta a datelor |

Comunicarea dintre frontend si backend se realizeaza prin HTTP REST API.
Backend-ul comunica cu PostgreSQL pentru stocarea si accesarea datelor.

Componentele sunt orchestrate prin Kubernetes si configurate prin Helm.

### Diagrama de arhitectura

![Diagrama de arhitectura](docs/architecture.png)

### Configuratie Kubernetes

- Frontend Deployment: 1 replica.
- Backend Deployment: minimum 2 si maximum 6 replici.
- PostgreSQL StatefulSet: 1 replica.
- Frontend Service: NodePort 30080.
- Backend Service: ClusterIP, port 8000.
- PostgreSQL Service: port 5432.
- PersistentVolumeClaim: 1 Gi.
- ConfigMap pentru configuratia aplicatiei.
- Secret extern pentru parola bazei de date.
- Readiness si liveness probes.
- Resource requests si limits.
- Rolling updates si rollback.
- Containerele aplicatiei ruleaza ca utilizatori non-root.
- InitContainer pentru configurarea permisiunilor volumului PostgreSQL.

## 4. Structura proiectului

```text
Proiect_CC/
├── services/
│   ├── backend/
│   └── frontend/
├── helm/
│   └── popcorn/
├── observability/
│   ├── dashboards/
│   └── queries/
├── scripts/
├── docs/
└── README.md
```

## 5. Cerinte preliminare

- Docker
- Cluster Kubernetes functional
- kubectl
- Helm 3
- Metrics Server
- Bash
- Python 3
- curl
- StorageClass functional pentru volume persistente

Mediul utilizat pentru dezvoltare si testare:

- Windows cu WSL2 Ubuntu
- Docker Desktop
- Kubernetes integrat in Docker Desktop

Verificarea mediului:

```bash
docker version
kubectl get nodes
helm version
kubectl get storageclass
```

## 6. Imagini Docker

Imaginile aplicatiei sunt publicate pe Docker Hub:

- Backend: https://hub.docker.com/r/stefania6/popcorn-backend
- Frontend: https://hub.docker.com/r/stefania6/popcorn-frontend

Versiunile utilizate:

```text
stefania6/popcorn-backend:1.0.2
stefania6/popcorn-frontend:1.0.2
postgres:16-alpine
```

Versiunea 1.0.1 este utilizata pentru demonstrarea
operatiunilor de upgrade si rollback.

### Construirea locala a imaginilor (optional)

```bash
docker build -t popcorn-backend:1.0.2 ./services/backend
docker build -t popcorn-frontend:1.0.2 ./services/frontend
```

Aplicatia poate fi instalata direct folosind imaginile din Docker Hub,
fara construirea lor manuala.

## 7. Instalarea infrastructurii de monitorizare

### Metrics Server

Daca Metrics Server nu este deja instalat:

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update

helm upgrade --install metrics-server \
  metrics-server/metrics-server \
  --namespace kube-system \
  --version 3.14.0 \
  --set 'args[0]=--kubelet-insecure-tls' \
  --wait --timeout 5m
```

Optiunea kubelet-insecure-tls este utilizata pentru mediul local
Docker Desktop si nu este recomandata pentru productie.

Verificare:

```bash
kubectl top nodes
kubectl top pods -A
```

### Prometheus, Grafana si Alertmanager

```bash
helm repo add prometheus-community \
  https://prometheus-community.github.io/helm-charts

helm repo update

helm upgrade --install kube-prometheus-stack \
  prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --version 96.13.1 \
  --set prometheus-node-exporter.hostRootFsMount.mountPropagation=None \
  --wait --timeout 10m
```

Configuratia mountPropagation este utilizata pentru
compatibilitatea cu mediul Docker Desktop.

```bash
kubectl get pods -n monitoring
```

## 8. Instalarea aplicatiei

### Crearea namespace-ului

```bash
kubectl create namespace popcorn
```

### Crearea Secret-ului

Pentru o instalare noua, cu o baza de date neinitializata:

```bash
python3 -c 'import secrets,sys; sys.stdout.write(secrets.token_hex(32))' | \
kubectl create secret generic popcorn-db-credentials \
  -n popcorn \
  --from-file=DB_PASSWORD=/dev/stdin
```

Parola este generata local si nu este inclusa in repository.

Daca exista deja un volum PostgreSQL initializat,
se reutilizeaza Secret-ul corespunzator acestuia.

### Validarea chart-ului Helm

```bash
helm lint ./helm/popcorn

helm template popcorn ./helm/popcorn \
  -n popcorn > /dev/null
```

### Instalarea

```bash
helm upgrade --install popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-demo.yaml \
  --wait --timeout 5m
```

### Verificarea resurselor

```bash
kubectl get pods,svc,pvc,hpa -n popcorn
helm list -n popcorn
```

## 9. Accesarea aplicatiei

Aplicatia este disponibila in mediul Docker Desktop la:

http://localhost:30080

Alternativ, accesul se poate realiza prin port-forward:

```bash
kubectl port-forward -n popcorn svc/frontend 8080:80
```

http://localhost:8080

Verificarea versiunii backend:

```bash
curl http://localhost:30080/api/info
```

## 10. Testare functionala

Testele automate sunt disponibile in scriptul:

```bash
./scripts/smoke-test.sh
```

Rezultatul obtinut pentru versiunea 1.0.2:

- 13 verificari executate.
- 13 verificari trecute.
- 0 verificari esuate.

Testarea a fost efectuata atat pe instalarea existenta,
cat si pe o instalare noua, intr-un namespace separat,
utilizand o baza de date noua si imaginile din registry.

Scriptul verifica functionalitatile principale, inclusiv
crearea camerelor, participantii, propunerile, votarea,
restrictiile, determinarea castigatorului si rundele noi.

## 11. Observabilitate

Backend-ul expune metrici Prometheus prin endpoint-ul /metrics.

Metricile principale sunt:

- http_requests_total
- http_errors_total
- http_request_duration_seconds
- popcorn_rooms_created_total
- popcorn_votes_total

Dashboard-ul Grafana afiseaza:

- Numarul de cereri pe secunda.
- Latenta p95.
- Rata erorilor HTTP 5xx.
- Contoarele pentru camere create si voturi inregistrate.

Dashboard-ul este provisionat prin chart-ul Helm.

### Accesarea Grafana

```bash
kubectl port-forward -n monitoring \
  svc/kube-prometheus-stack-grafana 3000:80
```

http://localhost:3000

Utilizator: admin

Parola este obtinuta local din Secret-ul Kubernetes:

```bash
kubectl get secret kube-prometheus-stack-grafana \
  -n monitoring \
  -o jsonpath='{.data.admin-password}' | base64 -d
echo
```

Dashboard: Popcorn in Actiune - Overview (Helm)

### Accesarea Prometheus

```bash
kubectl port-forward -n monitoring \
  svc/kube-prometheus-stack-prometheus 9090:9090
```

http://localhost:9090

### SLI si SLO

| Indicator | Obiectiv | Rezultat observat |
|---|---|---|
| Rata cererilor fara erori 5xx | Minimum 99% | 100% |
| Latenta p95 | Sub 500 ms | Aproximativ 9.65 ms |

Indicatorii sunt calculati folosind o fereastra de 5 minute.
Rezultatele reprezinta valorile observate in timpul testarii
si pot varia in functie de trafic si resursele disponibile.

Interogarile PromQL sunt disponibile in:

observability/queries/sli-slo.promql

### Reguli de alertare

- PopcornHighErrorRate: rata erorilor HTTP 5xx depaseste
  5% pentru 30 de secunde.
- PopcornHighLatencyP95: latenta p95 depaseste
  500 ms pentru un minut.

Regulile sunt configurate prin resursa PrometheusRule.

## 12. Autoscaling

Backend-ul utilizeaza Horizontal Pod Autoscaler:

- Minimum: 2 replici.
- Maximum: 6 replici.
- Prag CPU: 50% din CPU request.

Generarea traficului:

```bash
./scripts/load-test.sh http://localhost:30080/api/info 300 20
```

Monitorizarea scalarii, intr-un terminal separat:

```bash
kubectl get hpa -n popcorn -w
```

```bash
kubectl top pods -n popcorn
```

In timpul testarii s-a observat cresterea numarului
de replici de la 2 la 4 si ulterior la 6.

Dupa reducerea traficului, numarul replicilor scade
automat, respectand perioada de stabilizare a HPA.

## 13. Scenariu controlat de defect

Aplicatia implementeaza un mod de simulare a erorilor HTTP 500.

Activarea incidentului:

```bash
./scripts/incident.sh on
```

Generarea traficului:

```bash
./scripts/load-test.sh http://localhost:30080/api/info 120 5
```

Comportament asteptat:

- O parte dintre cereri returneaza HTTP 500.
- Rata erorilor creste in Grafana.
- Alerta PopcornHighErrorRate devine FIRING in Prometheus.

In timpul testarii s-a observat o rata a erorilor
de aproximativ 67%, iar alerta a devenit FIRING.

Dezactivarea incidentului:

```bash
./scripts/incident.sh off
```

Dupa revenirea la configuratia normala si expirarea ferestrei
de evaluare, alerta revine in starea INACTIVE.

## 14. Upgrade si rollback

Pentru demonstrarea instalarii versiunii 1.0.1 se utilizeaza:

```bash
helm upgrade --install popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-v1.0.1.yaml \
  --wait --timeout 5m
```

Upgrade la versiunea 1.0.2:

```bash
helm upgrade popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-demo.yaml \
  --wait --timeout 5m
```

Verificarea versiunii:

```bash
curl http://localhost:30080/api/info
```

Verificarea istoricului:

```bash
helm history popcorn -n popcorn
```

Rollback:

```bash
helm rollback popcorn NUMAR_REVIZIE -n popcorn \
  --wait --timeout 5m
```

NUMAR_REVIZIE se inlocuieste cu numarul reviziei dorite
din istoricul Helm.

Rollback-ul Helm restaureaza configuratia si imaginile
aplicatiei, nu si continutul bazei de date.

## 15. Dezinstalare

```bash
helm uninstall popcorn -n popcorn
```

Dezinstalarea release-ului nu elimina automat volumul persistent
PostgreSQL si Secret-ul creat separat.

Pentru eliminarea completa a mediului, inclusiv a datelor:

```bash
kubectl delete namespace popcorn
```

Atentie: ultima comanda elimina inclusiv datele persistente
asociate namespace-ului.
