Marin Stefania-Florentina, EGOV1-A

Purdel Richard-Iulian, EGOV1-A 


# Popcorn in Actiune – Batalia filmelor!

**Disciplina:** Cloud Computing  
**Versiune aplicatie:** 1.0.2  
**Tag versiune finala:** v1.0.2-final 
**Repository:** [https://github.com/marinstef6/Proiect_CC]

## 1. Descrierea proiectului

Popcorn in Actiune este o aplicatie web care faciliteaza alegerea unui film
in cadrul unui grup de prieteni. Utilizatorii pot crea camere virtuale,
invita participanti, propune filme si vota optiunile preferate.
Aplicatia gestioneaza automat voturile si determina filmul castigator.

Proiectul demonstreaza utilizarea tehnologiilor cloud-native pentru:

- Arhitectura distribuita.
- Containerizare cu Docker.
- Orchestrare cu Kubernetes.
- Packaging si gestionarea versiunilor cu Helm.
- Persistenta datelor.
- Securitate de baza.
- Observabilitate cu Prometheus si Grafana.
- Scalare automata.
- Gestionarea incidentelor si revenirea la o configuratie functionala.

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

## 3. Arhitectura aplicatiei

Aplicatia utilizeaza o arhitectura distribuita cu trei componente principale:

| Componenta | Tehnologie | Responsabilitate |
|---|---|---|
| Frontend | HTML, CSS, JavaScript, Nginx | Interactiunea cu utilizatorii |
| Backend | Python 3.11, FastAPI | Gestionarea camerelor, participantilor, filmelor si voturilor |
| Database | PostgreSQL 16 | Stocarea persistenta a datelor |

Frontend-ul si backend-ul sunt dezvoltate si containerizate independent,
fiind instalate prin resurse Kubernetes separate.

PostgreSQL este utilizat ca sistem de stocare existent.

### 3.1. Diagrama de arhitectura

![Diagrama de arhitectura](docs/architecture.png)

### 3.2. Fluxul functional

1. Gazda creeaza o camera virtuala si introduce un nickname.
2. Aplicatia genereaza un cod unic pentru camera.
3. Gazda distribuie codul sau linkul camerei.
4. Participantii acceseaza camera si isi introduc nickname-urile.
5. Participantii propun filme si completeaza detaliile acestora.
6. Fiecare participant voteaza un film, avand posibilitatea de a-si modifica votul.
7. Backend-ul valideaza operatiunile si salveaza datele in PostgreSQL.
8. Frontend-ul actualizeaza automat rezultatele si progresul votarii.
9. Gazda inchide votarea, iar aplicatia determina castigatorul.
10. Gazda poate initia o noua runda de votare.

### 3.3. Comunicarea dintre componente

Comunicarea dintre frontend si backend se realizeaza prin HTTP REST,
folosind date in format JSON.

Aceasta abordare permite separarea responsabilitatilor,
dezvoltarea independenta a componentelor si testarea directa a API-ului.

Nginx serveste fisierele frontend si actioneaza ca reverse proxy,
directionand cererile API catre serviciul Kubernetes al backend-ului.

Backend-ul comunica cu PostgreSQL prin intermediul bibliotecii psycopg2.

Replicile backend utilizeaza aceeasi baza de date, ceea ce permite
scalarea orizontala fara dependenta de starea unui singur Pod.

Actualizarea datelor in interfata se realizeaza prin polling periodic,
la fiecare 3 secunde.

### 3.4. Persistenta datelor

Baza de date gestioneaza urmatoarele entitati:

- `rooms`: camerele virtuale si starea rundelor.
- `movies`: filmele propuse si detaliile acestora.
- `room_participants`: participantii inregistrati in camere.
- `participant_votes`: voturile participantilor.

Datele sunt pastrate intr-un PersistentVolumeClaim de 1 Gi,
atasat componentei PostgreSQL StatefulSet.

Persistenta permite pastrarea informatiilor dupa repornirea
sau recrearea Pod-ului PostgreSQL.

Backend-ul utilizeaza tranzactii PostgreSQL pentru gestionarea
operatiunilor asupra datelor, inclusiv inregistrarea voturilor.

Un initContainer configureaza permisiunile volumului persistent,
astfel incat procesul PostgreSQL sa poata rula ca utilizator non-root.

## 4. Containerizarea aplicatiei

Frontend-ul si backend-ul dispun fiecare de:

- Dockerfile propriu.
- Fisier `.dockerignore`.
- Imagine Docker versionata explicit.
- Configuratie pentru rularea procesului ca utilizator non-root.

Backend-ul utilizeaza un build multi-stage bazat pe Python 3.11-slim,
pentru separarea instalarii dependentelor de imaginea runtime.

Frontend-ul utilizeaza o imagine nginx-unprivileged bazata pe Alpine Linux.

Dimensiunile aproximative ale imaginilor construite local:

| Imagine | Dimensiune |
|---|---|
| Backend | 170 MB |
| Frontend | 48.3 MB |

### 4.1. Imagini publicate in registry

Imaginile aplicatiei sunt publicate pe Docker Hub:

- Backend: https://hub.docker.com/r/stefania6/popcorn-backend
- Frontend: https://hub.docker.com/r/stefania6/popcorn-frontend

Imaginile utilizate in versiunea finala:

```text
stefania6/popcorn-backend:1.0.2
stefania6/popcorn-frontend:1.0.2
postgres:16-alpine
```

Versiunea 1.0.1 este utilizata pentru demonstrarea
operatiunilor de upgrade si rollback.

Nu se utilizeaza tag-ul `latest` pentru componentele dezvoltate.

### 4.2. Construirea locala a imaginilor

```bash
docker build -t popcorn-backend:1.0.2 ./services/backend
docker build -t popcorn-frontend:1.0.2 ./services/frontend
```

Alternativ, poate fi utilizat scriptul:

```bash
./scripts/build.sh 1.0.2
```

Construirea locala a imaginilor este optionala.

Instalarea standard utilizeaza imaginile publicate pe Docker Hub.

## 5. Configuratia Kubernetes

Aplicatia utilizeaza un namespace dedicat, denumit `popcorn`.

| Resursa | Configuratie |
|---|---|
| Frontend Deployment | 1 replica |
| Backend Deployment | Minimum 2, maximum 6 replici |
| PostgreSQL StatefulSet | 1 replica |
| Frontend Service | NodePort, port extern 30080 |
| Backend Service | ClusterIP, port 8000 |
| PostgreSQL Service | Headless Service, port 5432 |
| PersistentVolumeClaim | 1 Gi |
| ConfigMap | Configuratii nesensibile |
| Secret | Credențiale PostgreSQL |
| HPA | Scalare automata backend |
| ServiceMonitor | Colectarea metricilor |
| PrometheusRule | Reguli de alertare |

### 5.1. Resource requests si limits

| Componenta | CPU request | CPU limit | Memory request | Memory limit |
|---|---|---|---|---|
| Backend | 100m | 300m | 128Mi | 256Mi |
| Frontend | 50m | 150m | 64Mi | 128Mi |
| PostgreSQL | 100m | 500m | 128Mi | 512Mi |

### 5.2. Securitate si rezilienta

- Procesele aplicatiei ruleaza ca utilizatori non-root.
- Privilege escalation este dezactivata pentru containerele aplicatiei.
- InitContainer-ul PostgreSQL ruleaza temporar ca root pentru configurarea
  permisiunilor volumului.
- Credențialele bazei de date sunt furnizate printr-un Secret extern.
- Parolele nu sunt incluse in repository.
- Componentele utilizeaza readiness si liveness probes.
- Backend-ul utilizeaza strategia RollingUpdate.
- Helm permite revenirea la configuratii si versiuni anterioare.
- Datele PostgreSQL sunt stocate pe un volum persistent.

Endpoint-uri backend:

| Endpoint | Responsabilitate |
|---|---|
| `/health/live` | Verificarea functionarii procesului |
| `/health/ready` | Verificarea disponibilitatii backend-ului si bazei de date |
| `/metrics` | Expunerea metricilor Prometheus |
| `/api/info` | Informatii despre versiune si modul de functionare |

## 6. Configuratia Helm

Chart-ul aplicatiei este disponibil in directorul `helm/popcorn`.

| Fisier sau director | Responsabilitate |
|---|---|
| Chart.yaml | Metadatele si versiunea chart-ului |
| values.yaml | Configuratia implicita |
| values-demo.yaml | Configuratia normala |
| values-incident.yaml | Configuratia scenariului de defect |
| values-v1.0.1.yaml | Configuratia versiunii anterioare |
| templates/ | Resursele Kubernetes |
| dashboards/ | Dashboard-ul Grafana |
| .helmignore | Excluderea fisierelor temporare |

Chart-ul permite configurarea:

- Imaginilor si tag-urilor.
- Numarului de replici.
- Resurselor CPU si memorie.
- Serviciilor si porturilor.
- Persistentei datelor.
- Readiness si liveness probes.
- Configuratiei HPA.
- Integrarii cu infrastructura de monitorizare.
- Modului de simulare a defectelor.

## 7. Structura proiectului

```text
Proiect_CC/
├── services/
│   ├── backend/
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   ├── main.py
│   │   └── requirements.txt
│   └── frontend/
│       ├── Dockerfile
│       ├── .dockerignore
│       ├── index.html
│       ├── app.js
│       ├── style.css
│       └── nginx.conf
├── helm/
│   └── popcorn/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── values-demo.yaml
│       ├── values-incident.yaml
│       ├── values-v1.0.1.yaml
│       ├── dashboards/
│       └── templates/
├── observability/
│   ├── dashboards/
│   └── queries/
├── scripts/
│   ├── build.sh
│   ├── load-test.sh
│   ├── smoke-test.sh
│   ├── incident.sh
│   ├── load-test.ps1
│   └── incident.ps1
├── docs/
│   └── architecture.png
├── .gitignore
└── README.md
```

## 8. Cerinte preliminare

- Docker.
- Cluster Kubernetes functional.
- kubectl.
- Helm 3.
- Bash.
- Python 3.
- curl.
- StorageClass functional.

Mediul utilizat pentru dezvoltare si testare:

- Windows cu WSL2 Ubuntu.
- Docker Desktop.
- Kubernetes integrat in Docker Desktop.

Versiuni utilizate in mediul de testare:

- Kubernetes: 1.36.1.
- Helm: 3.22.2.
- Metrics Server: 0.9.0.
- PostgreSQL: 16.
- Python backend: 3.11.
- Nginx: 1.27.

Verificarea mediului:

```bash
docker version
kubectl get nodes
helm version
kubectl get storageclass
```

## 9. Instalarea infrastructurii de monitorizare

Aceasta etapa este necesara daca infrastructura nu este deja instalata.

### 9.1. Metrics Server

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

Optiunea `kubelet-insecure-tls` este utilizata pentru compatibilitatea
cu mediul local Docker Desktop si nu este recomandata pentru productie.

Verificare:

```bash
kubectl top nodes
kubectl top pods -A
```

### 9.2. Prometheus, Grafana si Alertmanager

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

Configuratia `mountPropagation` este utilizata pentru compatibilitatea
cu mediul Docker Desktop.

Verificare:

```bash
kubectl get pods -n monitoring
helm list -A
```

## 10. Instalarea aplicatiei

Comenzile sunt executate din directorul principal al proiectului.

### 10.1. Crearea namespace-ului

Pentru o instalare noua:

```bash
kubectl create namespace popcorn
```

### 10.2. Crearea Secret-ului

Pentru o baza de date noua, se genereaza local o parola aleatoare:

```bash
python3 -c 'import secrets,sys; sys.stdout.write(secrets.token_hex(32))' | \
kubectl create secret generic popcorn-db-credentials \
  -n popcorn \
  --from-file=DB_PASSWORD=/dev/stdin
```

Parola nu este salvata in repository.

Daca exista deja un volum PostgreSQL initializat, se reutilizeaza
Secret-ul corespunzator acestuia.

### 10.3. Validarea chart-ului

```bash
helm lint ./helm/popcorn

helm template popcorn ./helm/popcorn \
  -n popcorn > /dev/null
```

### 10.4. Instalarea folosind imaginile din Docker Hub

```bash
helm upgrade --install popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-demo.yaml \
  --wait --timeout 5m
```

### 10.5. Instalarea folosind imaginile locale (optional)

Daca imaginile au fost construite local si sunt disponibile clusterului:

```bash
helm upgrade --install popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-demo.yaml \
  --set backend.image.repository=popcorn-backend \
  --set frontend.image.repository=popcorn-frontend \
  --wait --timeout 5m
```

### 10.6. Verificarea resurselor

```bash
kubectl get pods,svc,pvc,hpa -n popcorn
```

```bash
kubectl get deployments,statefulsets,configmaps,secrets -n popcorn
```

```bash
helm list -n popcorn
```

## 11. Accesarea aplicatiei

Aplicatia este disponibila in mediul Docker Desktop la:

http://localhost:30080

Alternativ, accesul local se poate realiza prin port-forward:

```bash
kubectl port-forward -n popcorn svc/frontend 8080:80
```

Aplicatia va fi disponibila la:

http://localhost:8080

Verificarea versiunii backend:

```bash
curl http://localhost:30080/api/info
```

## 12. Testarea functionala

Testele automate sunt disponibile in scriptul:

```bash
./scripts/smoke-test.sh
```

Pentru utilizarea unui alt port:

```bash
./scripts/smoke-test.sh http://localhost:8080
```

### 12.1. Rezultatele testarii

| Nr. | Verificare | Rezultat |
|---|---|---|
| 1 | Disponibilitatea backend-ului | PASS |
| 2 | Crearea camerei | PASS |
| 3 | Inregistrarea a doi participanti | PASS |
| 4 | Adaugarea filmelor cu detalii | PASS |
| 5 | Stergerea unei propuneri | PASS |
| 6 | Prevenirea duplicarii votului | PASS |
| 7 | Modificarea votului | PASS |
| 8 | Blocarea stergerii dupa primul vot | PASS |
| 9 | Egalitatea si progresul votarii | PASS |
| 10 | Restrictiile participantilor | PASS |
| 11 | Inchiderea votarii | PASS |
| 12 | Determinarea castigatorului | PASS |
| 13 | Initierea unei runde noi | PASS |

Rezultat final:

- 13 verificari executate.
- 13 verificari trecute.
- 0 verificari esuate.

Testarea a fost efectuata atat pe instalarea existenta,
cat si pe o instalare noua, intr-un namespace separat,
utilizand o baza de date noua si imaginile din registry.

## 13. Observabilitate

Backend-ul expune metrici proprii prin endpoint-ul `/metrics`.

Prometheus colecteaza metricile folosind resursa ServiceMonitor.

Chart-ul Helm instaleaza automat resursele necesare integrarii:

- ServiceMonitor.
- PrometheusRule.
- ConfigMap pentru dashboard-ul Grafana.

### 13.1. Metrici

| Metrica | Descriere |
|---|---|
| http_requests_total | Numarul cererilor HTTP |
| http_errors_total | Numarul erorilor HTTP 5xx |
| http_request_duration_seconds | Durata cererilor HTTP |
| popcorn_rooms_created_total | Numarul camerelor create |
| popcorn_votes_total | Numarul operatiunilor de vot inregistrate |

### 13.2. Dashboard Grafana

Dashboard-ul afiseaza patru vizualizari principale:

- Numarul cererilor pe secunda (RPS).
- Latenta p95.
- Rata erorilor HTTP 5xx.
- Contoarele pentru camere create si voturi inregistrate.

Dashboard-ul este disponibil in:

`observability/dashboards/popcorn-dashboard.json`

Copia utilizata pentru provisionarea automata prin Helm este disponibila in:

`helm/popcorn/dashboards/popcorn-dashboard.json`

### 13.3. Accesarea Grafana

```bash
kubectl port-forward -n monitoring \
  svc/kube-prometheus-stack-grafana 3000:80
```

http://localhost:3000

Utilizator: `admin`

Parola se obtine local din Secret-ul Kubernetes:

```bash
kubectl get secret kube-prometheus-stack-grafana \
  -n monitoring \
  -o jsonpath='{.data.admin-password}' | base64 -d
echo
```

Dashboard: Popcorn in Actiune - Overview (Helm)

### 13.4. Accesarea Prometheus

```bash
kubectl port-forward -n monitoring \
  svc/kube-prometheus-stack-prometheus 9090:9090
```

http://localhost:9090

Verificarea regulilor de alertare:

http://localhost:9090/alerts

Verificarea target-urilor:

http://localhost:9090/targets

### 13.5. SLI si SLO

SLI 1 reprezinta procentul cererilor HTTP care nu returneaza
erori de tip 5xx.

SLI 2 reprezinta latenta p95 a cererilor HTTP.

Obiectivul este ca, intr-o fereastra de evaluare de 5 minute,
minimum 99% dintre cereri sa nu returneze erori 5xx,
iar latenta p95 sa ramana sub 500 ms.

| Indicator | SLO | Rezultat observat |
|---|---|---|
| Cereri fara erori HTTP 5xx | Minimum 99% | 100% |
| Latenta p95 | Sub 500 ms | Aproximativ 9.65 ms |

Rezultatele reprezinta valorile observate la momentul evaluarii
metricilor si pot varia in functie de trafic si resurse.

Interogarile PromQL sunt disponibile in:

`observability/queries/sli-slo.promql`

### 13.6. Reguli de alertare

| Alerta | Conditie | Durata | Severitate |
|---|---|---|---|
| PopcornHighErrorRate | Rata erorilor 5xx depaseste 5% | 30 secunde | critical |
| PopcornHighLatencyP95 | Latenta p95 depaseste 500 ms | 1 minut | warning |

Regulile sunt disponibile in:

`helm/popcorn/templates/prometheusrule.yaml`

### 13.7. Investigarea incidentelor

Logurile backend:

```bash
kubectl logs -n popcorn -l app=backend \
  --all-containers=true --tail=50
```

Logurile frontend:

```bash
kubectl logs -n popcorn deployment/frontend --tail=50
```

Logurile PostgreSQL:

```bash
kubectl logs -n popcorn postgres-0 -c postgres --tail=50
```

Evenimentele Kubernetes:

```bash
kubectl get events -n popcorn --sort-by=.lastTimestamp
```

Logurile, metricile si evenimentele permit investigarea problemelor
de disponibilitate, conectivitate si pornire a componentelor.

## 14. Autoscaling

Backend-ul utilizeaza Horizontal Pod Autoscaler,
bazat pe consumul CPU furnizat de Metrics Server.

Configuratie:

- Minimum: 2 replici.
- Maximum: 6 replici.
- CPU request: 100m.
- Prag de utilizare CPU: 50%.

### 14.1. Generarea traficului

```bash
./scripts/load-test.sh http://localhost:30080/api/info 300 20
```

Parametrii reprezinta:

- URL-ul testat.
- Durata testului: 300 secunde.
- Numarul workerilor paraleli: 20.

### 14.2. Monitorizarea scalarii

Intr-un terminal separat:

```bash
kubectl get hpa -n popcorn -w
```

```bash
kubectl get pods -n popcorn
```

```bash
kubectl top pods -n popcorn
```

### 14.3. Rezultatele observate

| Etapa | Utilizare CPU | Replici backend |
|---|---|---|
| Initial | 3% | 2 |
| Cresterea traficului | 192% | 2 |
| Activarea scalarii | 143% | 4 |
| Continuarea traficului | 99% | 6 |
| Reducerea traficului | 21% | 6 |
| Revenirea la trafic redus | 3% | 6 |

Dupa oprirea generatorului de trafic, utilizarea CPU scade,
iar HPA reduce ulterior numarul replicilor pana la limita minima,
respectand perioada de stabilizare.

Testul demonstreaza adaptarea capacitatii backend-ului la trafic.

## 15. Scenariu controlat de defect

Aplicatia permite simularea controlata a erorilor HTTP 500.

Defectul este configurat prin variabila de mediu `FAULT_MODE`
si poate fi activat fara modificarea codului sursa sau reconstruirea
imaginilor Docker.

Configuratii utilizate:

- `values-incident.yaml`: defect activat.
- `values-demo.yaml`: functionare normala.

### 15.1. Activarea incidentului

```bash
./scripts/incident.sh on
```

Verificarea configuratiei:

```bash
kubectl exec -n popcorn deployment/backend -- \
  printenv FAULT_MODE APP_VERSION
```

Generarea traficului:

```bash
./scripts/load-test.sh http://localhost:30080/api/info 120 5
```

### 15.2. Comportamentul asteptat

- O parte dintre cereri returneaza HTTP 500.
- Aproximativ 60% dintre cererile eligibile sunt afectate.
- Rata erorilor creste in Grafana.
- Alerta PopcornHighErrorRate devine FIRING in Prometheus.
- Aplicatia ramane partial disponibila.

### 15.3. Dezactivarea incidentului

```bash
./scripts/incident.sh off
```

Verificarea revenirii:

```bash
curl http://localhost:30080/api/info
```

```bash
./scripts/smoke-test.sh
```

### 15.4. Rezultatele testarii

In timpul demonstratiei au fost observate:

- Cresterea ratei erorilor HTTP 5xx la aproximativ 67%.
- Activarea alertei PopcornHighErrorRate in starea FIRING.
- Mentinerea partiala a disponibilitatii serviciului,
  prin coexistenta raspunsurilor HTTP 200 si HTTP 500.
- Revenirea la configuratia normala dupa dezactivarea defectului.
- Revenirea alertei in starea INACTIVE.

Scenariul demonstreaza detectarea incidentului prin observabilitate
si recuperarea controlata a aplicatiei.

## 16. Upgrade si rollback

Pentru demonstrarea gestionarii versiunilor sunt utilizate
versiunile 1.0.1 si 1.0.2 ale aplicatiei.

### 16.1. Instalarea versiunii anterioare

Dupa pregatirea namespace-ului si Secret-ului:

```bash
helm upgrade --install popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-v1.0.1.yaml \
  --wait --timeout 5m
```

Verificare:

```bash
curl http://localhost:30080/api/info
```

### 16.2. Upgrade la versiunea finala

```bash
helm upgrade popcorn ./helm/popcorn \
  -n popcorn \
  -f helm/popcorn/values-demo.yaml \
  --wait --timeout 5m
```

Verificare:

```bash
kubectl rollout status deployment/backend -n popcorn
kubectl rollout status deployment/frontend -n popcorn
```

```bash
curl http://localhost:30080/api/info
```

```bash
./scripts/smoke-test.sh
```

### 16.3. Istoricul Helm

```bash
helm history popcorn -n popcorn
```

### 16.4. Rollback

```bash
helm rollback popcorn NUMAR_REVIZIE \
  -n popcorn \
  --wait --timeout 5m
```

NUMAR_REVIZIE se inlocuieste cu numarul reviziei corespunzatoare
versiunii anterioare, obtinut din istoricul Helm.

Verificare:

```bash
curl http://localhost:30080/api/info
helm history popcorn -n popcorn
```

Rollback-ul Helm restaureaza configuratia si imaginile aplicatiei,
nu si continutul bazei de date.

Operatiunile de upgrade si rollback au fost testate.
Se recomanda evitarea modificarilor de date in timpul tranzitiei
intre versiuni.

## 17. Dezinstalare

```bash
helm uninstall popcorn -n popcorn
```

Verificare:

```bash
helm list -n popcorn
kubectl get pods,svc,pvc -n popcorn
```

Dezinstalarea release-ului nu elimina automat volumul persistent
PostgreSQL si Secret-ul creat separat.

Pentru eliminarea completa a mediului:

```bash
kubectl delete namespace popcorn
```

Atentie: aceasta comanda elimina resursele namespace-ului,
inclusiv PVC-ul, si poate conduce la pierderea datelor persistente.

Infrastructura de monitorizare din namespace-ul `monitoring`
ramane disponibila.

## 18. Scenariul demonstratiei finale

Clusterul Kubernetes, Metrics Server si infrastructura
Prometheus/Grafana sunt pregatite anterior demonstratiei.

La inceputul demonstratiei, aplicatia nu este instalata
in namespace-ul utilizat pentru evaluare.

Etapele demonstratiei:

1. Prezentarea arhitecturii si fluxului functional.
2. Validarea chart-ului prin helm lint si helm template.
3. Instalarea aplicatiei prin Helm.
4. Verificarea Pod-urilor, serviciilor si volumelor.
5. Demonstrarea unui flux functional complet.
6. Prezentarea metricilor si dashboard-ului Grafana.
7. Evaluarea SLI, SLO si a regulilor de alertare.
8. Generarea traficului si demonstrarea HPA.
9. Activarea defectului si revenirea aplicatiei.
10. Upgrade la versiunea 1.0.2.
11. Verificarea istoricului Helm.
12. Rollback la versiunea anterioara.
13. Dezinstalarea aplicatiei.

Pentru demonstrarea upgrade-ului, instalarea initiala se poate realiza
folosind profilul versiunii 1.0.1.

Testele automate complete pentru functionalitatile finale si
scenariul de incident se executa pe versiunea 1.0.2.
Revenirea la versiunea anterioara se realizeaza pe baza istoricului Helm.

## 19. Limitari

- Aplicatia nu utilizeaza conturi autentificate permanente.
- Identitatea participantilor este asociata unui identificator
  gestionat in browser.
- Posterele filmelor sunt furnizate optional prin URL.
- Actualizarea interfetei utilizeaza polling, nu WebSockets.
- PostgreSQL utilizeaza o singura replica, fara configuratie
  de disponibilitate ridicata.
- Contoarele Prometheus se pot reseta la repornirea Pod-urilor.
- Aplicatia a fost dezvoltata si testata intr-un cluster Kubernetes local.
- Accesul prin NodePort si port-forward este destinat mediului de testare.

## 20. Contributii

Contributii individuale:

Marin Stefania-Florentina:
- Dezvoltarea backend-ului.
- Configurarea mediului Kubernetes si Helm.
- Containerizarea, versionarea si publicarea imaginilor Docker.
- Configurarea resurselor Kubernetes, persistentei si securitatii.
- Integrarea si testarea observabilitatii cu Prometheus si Grafana.
- Testarea autoscaling-ului, SLI/SLO si a scenariului controlat de defect.
- Automatizarea testarii si validarea instalarii de la zero.

Purdel Richard-Iulian:
- Dezvoltarea frontend-ului.
- Configurarea mediului Docker.
- Containerizarea aplicatiei.
- Configurarea observabilitatii si autoscaling-ului.
- Implementarea scenariului controlat de defect.

Contributii comune:
- Proiectarea arhitecturii.
- Integrarea componentelor.
- Testarea si validarea aplicatiei.
- Pregatirea demonstratiei finale.
- Elaborarea documentatiei tehnice si pregatirea proiectului pentru predare.


## 21. Concluzii

Proiectul Popcorn in Actiune demonstreaza dezvoltarea si operarea
unei aplicatii cloud-native containerizate, cu o arhitectura distribuita,
persistenta datelor, configurare prin Helm, autoscaling si observabilitate.

Instalarea de la zero a fost validata utilizand imaginile publicate in
registry si o baza de date noua.

Testarea functionala a versiunii finale a obtinut rezultatul 13/13.

Au fost demonstrate scalarea automata, detectarea unui incident,
revenirea la functionarea normala, upgrade-ul si rollback-ul aplicatiei.
