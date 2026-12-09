# Press Cartacea · laboratorio Git, bundle e CI/CD su Databricks

Un repository piccolo ma organizzato come quello vero. Serve a imparare tre cose, in quest'ordine:

1. **Collegare un repository Git a Databricks** (Git folder)
2. **Gestire tutto da codice**: script, job e ambienti descritti in file, rilasciati con un *bundle*
3. **CI/CD**: test e rilascio automatici a ogni modifica, con GitHub Actions

Il codice "di business" è volutamente semplice (dati finti, sentiment a parole chiave): l'attenzione è su **come è organizzato e come arriva su Databricks**.

> Nota sui nomi: gli strumenti che rilasciano job e codice si chiamavano *Databricks Asset Bundles* (DAB);
> da marzo 2026 si chiamano **Declarative Automation Bundles**. Stessa cosa, stessi comandi (`databricks bundle …`).

---

## Parte 0 · I concetti, in breve

| Concetto | Cos'è | Analogia |
|---|---|---|
| **Repository Git** (GitHub) | La copia ufficiale del codice, con tutta la storia delle modifiche | L'archivio centrale |
| **Git folder** (Databricks) | Una copia del repository dentro il workspace: ci lavori, poi fai *commit* e *push* verso GitHub | La tua scrivania con una copia dei documenti |
| **Bundle** (`databricks.yml` + `resources/`) | La descrizione in YAML di cosa installare su Databricks (job, parametri, orari) e dove (dev, prod) | La ricetta |
| **Deploy** | Databricks legge il bundle e crea o aggiorna davvero job e file | Cucinare la ricetta |
| **Target** (`dev`, `prod`) | Gli ambienti in cui rilasciare lo stesso bundle, con valori diversi | Cucina di prova e ristorante |
| **CI** (*Continuous Integration*) | A ogni proposta di modifica (Pull Request) partono test e controlli automatici | Il controllo qualità |
| **CD** (*Continuous Delivery*) | Quando la modifica entra in `main`, il rilascio in prod parte da solo | La consegna automatica |

Il percorso di una modifica:

```
modifichi il codice (Git folder o PC)
   → commit + push su un branch
   → Pull Request su GitHub  ──► CI: test + "bundle validate"   (se rosso, non si unisce)
   → merge in main           ──► CD: "bundle deploy -t prod" + setup
   → su Databricks il job prod è aggiornato
```

Durante lo sviluppo invece rilasci tu stesso sul target **dev** (dall'interfaccia o dal terminale), quante volte vuoi.

---

## Parte 1 · Com'è organizzato il repository

```
press-cartacea-lab/
├── databricks.yml              ← il bundle: nome, variabili, target dev e prod
├── resources/                  ← le risorse Databricks, una per file
│   ├── press_setup.job.yml     ←   job che crea schemi e tabelle
│   └── press_ingest.job.yml    ←   job principale: 4 task in catena
├── src/
│   ├── press/                  ← LIBRERIA COMUNE (la "lib comune" del documento)
│   │   ├── config.py           ←   parametri e nomi di schemi/tabelle
│   │   ├── regole.py           ←   regole di business: funzioni pure, testabili
│   │   ├── fonte_finta.py      ←   DataStampa finta (poi: client dell'API vera)
│   │   └── runtime.py          ←   accesso a Spark
│   └── tasks/                  ← PUNTI DI INGRESSO: un file per task, corti
│       ├── setup.py
│       ├── acquisizione.py
│       ├── scomposizione.py
│       ├── analisi.py
│       └── controlli.py
├── tests/test_regole.py        ← test unitari (pytest), girano anche senza Databricks
├── .github/workflows/
│   ├── ci.yml                  ← CI: su ogni Pull Request
│   └── deploy.yml              ← CD: su ogni push in main
├── pyproject.toml              ← configurazione di pytest
└── requirements-dev.txt
```

**Le tre regole di questa organizzazione**

1. **La logica sta nella libreria, i task sono sottili.** Un file in `src/tasks/` legge i parametri, chiama funzioni di `src/press/` e scrive le tabelle. Così la stessa regola (es. `instrada`) è scritta una volta sola.
2. **Le regole sono funzioni pure** (niente Spark dentro): si testano in millisecondi con `pytest`, anche su GitHub dove Databricks non c'è.
3. **Il job è un file YAML, non clic nell'interfaccia.** `resources/press_ingest.job.yml` dice: quali task, in che ordine (`depends_on`), con quali parametri, orario, tentativi, notifiche.

**Come si collegano i pezzi**

- Il job passa i parametri a ogni script: `parameters: ["--catalogo", "{{job.parameters.catalogo}}", …]`.
- Lo script li legge con `leggi_parametri()` (in `config.py`).
- I valori dei parametri arrivano dal bundle: `default: ${var.prefisso}`, che vale `dev_` sul target dev e `prod_` sul target prod.
  Stesso codice, schemi diversi: `workspace.dev_silver` contro `workspace.prod_silver`.
- `{{job.run_id}}` è un riferimento dinamico: Databricks ci mette il numero dell'esecuzione. I task lo usano per sapere quali righe sono "di questo giro".

---

## Parte 2 · Collegare Git a Databricks

### 2.1 Metti il codice su GitHub

1. Crea un account su github.com, se non ce l'hai.
2. **New repository** → nome `press-cartacea-lab` → *Private* → **senza** README → **Create repository**.
3. Dal tuo computer, nella cartella estratta dallo zip:
   ```bash
   git init
   git add .
   git commit -m "Primo commit: laboratorio bundle"
   git branch -M main
   git remote add origin https://github.com/<tuo-utente>/press-cartacea-lab.git
   git push -u origin main
   ```
   Il push in `main` fa partire subito il workflow *Deploy prod*, che **fallirà**: è normale, mancano ancora
   le credenziali. Lo sistemi nella Parte 4.

### 2.2 Dai a Databricks l'accesso a GitHub

1. In Databricks: in alto a destra il tuo nome → **Settings** → **Linked accounts**.
2. **Git integration** → provider **GitHub** → collega l'account (app GitHub di Databricks, oppure un *personal access token* di GitHub).

### 2.3 Crea il Git folder

1. **Workspace** → la tua cartella utente → **Create** → **Git folder**.
2. Incolla l'URL del repository → **Create Git folder**.
3. Ora vedi i file del repository dentro Databricks. In alto c'è il nome del branch (`main`): cliccandolo apri il pannello Git,
   da cui fai **pull** (prendi le novità da GitHub), crei branch, fai **commit & push**.

---

## Parte 3 · Rilasciare e far girare da codice (target dev)

### Dall'interfaccia (nessuna installazione)

1. Nel Git folder apri `databricks.yml`.
2. Clicca l'icona dei **deployment** (il razzo) → scegli il target **dev** → **Deploy**.
3. Databricks crea i job `[dev tuonome] press_setup` e `[dev tuonome] press_ingest`. In modalità *development*
   le pianificazioni restano in pausa e i nomi hanno il prefisso, così non disturbi nessuno.
4. Dallo stesso pannello: **Run** su `press_setup` (una volta), poi **Run** su `press_ingest`.
5. Ogni esecuzione di `press_ingest` acquisisce **un giorno nuovo**. Lancialo 2-3 volte e guarda:
   ```sql
   SELECT * FROM workspace.dev_gold.articoli ORDER BY giorno DESC;
   SELECT * FROM workspace.dev_ops.controlli ORDER BY ts DESC;
   ```

### Dal terminale (facoltativo)

Con la [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install) installata e configurata
(`databricks auth login --host https://<tuo-workspace>`):
```bash
databricks bundle validate          # controlla il bundle
databricks bundle deploy            # rilascia sul target di default (dev)
databricks bundle run press_setup
databricks bundle run press_ingest
databricks bundle destroy           # cancella tutto quello che il bundle ha creato
```

### Esercizio: una modifica fatta bene

1. Nel Git folder crea un branch `aggiungi-keyword` (pannello Git → **Create branch**).
2. In `src/tasks/setup.py` aggiungi `enel energia` alla lista delle keyword. Oppure in `resources/press_ingest.job.yml`
   cambia `max_retries` del task `controlli` a 1.
3. **Deploy** su dev e prova.
4. Pannello Git → **Commit & push** con un messaggio chiaro.

---

## Parte 4 · CI/CD con GitHub Actions

I due file in `.github/workflows/` dicono a GitHub cosa fare:

| File | Quando parte | Cosa fa |
|---|---|---|
| `ci.yml` | a ogni Pull Request verso `main` | `pytest` + `databricks bundle validate -t prod` |
| `deploy.yml` | a ogni push/merge in `main` (o a mano) | `pytest` → `bundle deploy -t prod` → `bundle run press_setup -t prod` |

### 4.1 Prepara il target prod

In `databricks.yml`, sotto `targets: prod: workspace: host:`, scrivi l'indirizzo del tuo workspace
(quello che vedi nella barra del browser, es. `https://dbc-1234abcd-5678.cloud.databricks.com`). Commit & push.

### 4.2 Dai a GitHub le credenziali per Databricks

1. In Databricks: **Settings → Developer → Access tokens → Generate new token**. Copialo.
2. Su GitHub, nel repository: **Settings → Secrets and variables → Actions → New repository secret**:
   - `DATABRICKS_HOST` = l'indirizzo del workspace
   - `DATABRICKS_TOKEN` = il token appena creato

> **In un progetto vero (Enel) non si fa così.** Il rilascio in prod lo fa un **service principal** (un'utenza tecnica,
> non una persona), e GitHub si autentica senza token salvati grazie alla *workload identity federation* (OIDC).
> Sulla Free Edition non c'è la console di account per configurarla, quindi qui usiamo il tuo token personale.

### 4.3 Proteggi `main` (consigliato)

GitHub → **Settings → Branches → Add rule** per `main`: *Require a pull request* e *Require status checks to pass*
(seleziona i job della CI). Così in `main` non entra niente che non abbia passato i test.

---

## Parte 5 · Prove

1. **Primo rilascio automatico** – GitHub → scheda **Actions** → *Deploy prod* → **Run workflow**. Quando è verde,
   in Databricks trovi i job `press_setup` e `press_ingest` **senza prefisso** e gli schemi `prod_*`.
2. **Una PR che passa** – crea un branch, cambia qualcosa di innocuo (es. un messaggio `print`), apri una Pull Request:
   la CI gira e diventa verde. **Merge** → parte *Deploy prod* da solo.
3. **Una PR che non passa** – in `src/press/regole.py` cambia `instrada` in modo che `Media Report` non venga più scartato.
   Apri la PR: i test diventano **rossi** e (se hai protetto `main`) il merge è bloccato. È il motivo per cui esistono i test.
4. **Un bundle sbagliato** – in `resources/press_ingest.job.yml` scrivi `depends_on: [{task_key: inesistente}]`:
   `bundle validate` nella CI lo segnala prima che arrivi su Databricks.
5. **Errore a runtime e Repair run** – lancia `press_ingest` con il parametro `simula_errore = si`: il task `controlli`
   fallisce e arriva la mail. Poi **Repair run** rilancia solo il task fallito.

---

## Parte 6 · Cosa cambia nel progetto vero

- **Git**: probabilmente il repository sarà su Bitbucket o Azure DevOps invece che GitHub. I concetti sono identici;
  cambia il file della pipeline CI/CD (es. `bitbucket-pipelines.yml`).
- **Due workspace veri** (Dev e Prod): i target hanno `host` diversi, non solo prefissi diversi.
- **Rilascio con service principal** e `run_as` nel target prod: i job girano con un'utenza tecnica, non con la tua.
- **Credenziali** (DataStampa, GenAI Hub) nel **secret scope** di Databricks, lette dal codice con `dbutils.secrets.get`.
- **App** (React + FastAPI) nello stesso bundle, come risorsa `apps:`.
- **Notebook** solo per esplorare: il codice che gira nei job sta in file `.py` versionati e testati.
