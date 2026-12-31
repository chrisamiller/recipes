# Deploying to Google Cloud

The app runs on **Cloud Run**, with recipes in **Firestore** and passwords in **Secret Manager**. You run every
command here yourself.

**Use a new project for this.** Firestore's free allowance covers one database per project, and the spelling app
already uses its project's. A new project gets its own allowance and keeps the two apps apart.

## 1. Set up the terminal

Create a project in the [console](https://console.cloud.google.com/projectcreate) and link billing to it (Cloud Run
requires it, even for free use). Then:

```bash
cp deploy.env.example deploy.env      # put the project ID in it
source env.sh                         # in every new terminal; keeps this project's gcloud login in .gcloud/
gcloud auth login
gcloud auth application-default login
gcloud auth application-default set-quota-project $PROJECT_ID

export SA=recipes-app@$PROJECT_ID.iam.gserviceaccount.com
export IMAGE=$REGION-docker.pkg.dev/$PROJECT_ID/recipes/app
```

Set a budget alert (say $5) under **Billing → Budgets & alerts**.

## 2. Turn on the services and create the database

```bash
gcloud services enable run.googleapis.com artifactregistry.googleapis.com firestore.googleapis.com \
    secretmanager.googleapis.com
gcloud firestore databases create --database='(default)' --location=$REGION --type=firestore-native \
    --delete-protection
gcloud artifacts repositories create recipes --repository-format=docker --location=$REGION
```

## 3. Password, keys and permissions

Run this line by itself, then type the password (nothing shows as you type) and press Return. Pasted together with
the next block, it would take the next command as the password.

```bash
read -s PW
```

```bash
printf '%s' "$PW" | gcloud secrets create recipes-password --data-file=-; unset PW
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create recipes-secret-key --data-file=-    # signs the sign-in cookie
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create recipes-api-token --data-file=-     # lets Claude save recipes

gcloud iam service-accounts create recipes-app --display-name="Recipes app"
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SA" --role=roles/datastore.user
for s in recipes-password recipes-secret-key recipes-api-token; do
  gcloud secrets add-iam-policy-binding $s --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
done
```

Pick a long password: the address is public, and this is all that protects it. (Wrong guesses are limited to 10 per
15 minutes from one address.)

## 4. First deploy

```bash
docker buildx build --platform linux/amd64 -t $IMAGE:v1 --push .
gcloud run deploy recipes --image $IMAGE:v1 --service-account $SA --allow-unauthenticated \
  --cpu 1 --memory 512Mi --min-instances 0 --max-instances 1 \
  --set-env-vars RECIPES_STORE=firestore,RECIPES_FIRESTORE_PROJECT=$PROJECT_ID \
  --set-secrets RECIPES_PASSWORD=recipes-password:latest,RECIPES_SECRET_KEY=recipes-secret-key:latest,RECIPES_API_TOKEN=recipes-api-token:latest
```

- `--allow-unauthenticated` lets browsers reach the app's own sign-in page.
- Keep `--max-instances 1`: the app remembers recipes in memory to save database reads, and a second copy would
  show old data for up to 5 minutes.
- With `--min-instances 0` it's free when idle, and the first visit after a quiet spell takes a few seconds.

It prints the app's address. Open it, sign in, and set up the "Save recipe" bookmark again from the Add page there
(a bookmark made on the Mac copy sends recipes to the Mac copy).

## 5. Bring over the recipes on this Mac

```bash
.venv/bin/python -m app.cli backup migrate-recipes.json
RECIPES_STORE=firestore RECIPES_FIRESTORE_PROJECT=$PROJECT_ID .venv/bin/python -m app.cli restore migrate-recipes.json
rm migrate-recipes.json
```

They appear in the app within 5 minutes.

## 6. Let Claude save recipes from photos

Put two lines in `deploy.env`: `RECIPES_URL` (the app's address) and `RECIPES_API_TOKEN` (printed by
`gcloud secrets versions access latest --secret=recipes-api-token`).

## Later

- **New version:** `./deploy.sh` tests, backs up, builds, pushes and deploys, then prints the rollback command.
- **Backup:** open `/api/backup` in the app while signed in, or run the first command in step 5 with the two
  `RECIPES_…` settings in front. `deploy.sh` also saves one in `backups/` each time.
- **Daily automatic backups (optional, not in the free tier, but tiny at this size):**
  `gcloud firestore backups schedules create --database='(default)' --recurrence=daily --retention=4w`
- **Change the password:** `gcloud secrets versions add recipes-password --data-file=-` as in step 3, then
  `gcloud run services update recipes --update-secrets RECIPES_PASSWORD=recipes-password:latest`. Every device has
  to sign in again.
- **Old images:** Artifact Registry's free allowance is 0.5 GB for the whole billing account, so delete old ones in
  the console now and then.
- **Errors:** `gcloud run services logs read recipes --limit 50`
