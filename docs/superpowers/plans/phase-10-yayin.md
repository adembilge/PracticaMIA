# Faz 10 — Yayın ve uçtan uca doğrulama

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tek HTTPS adresi kabuğu ve API’yi sunar. Haftalık iş A grubunu yeniden tarar ve sağlık ucunu çağırır. Tarayıcı senaryosu kayıt, soru, atıf, geçmiş, silme, kota ve dar ekranı doğrular.

**Architecture:** Tek Docker imajı Node ile kabuğu derler, Python ile API’yi çalıştırır. Cloud Run `europe-west1`, bellek `1Gi`, zaman aşımı `120`, en az `0`, en fazla `2` örnek. Servis herkese açıktır; kimliği uygulama JWT’si kontrol eder.

**Tech Stack:** Docker, Cloud Run, GitHub Actions.

**Önkoşul:** [phase-09-korpus.md](phase-09-korpus.md).

**Sonraki:** Yok. Bu son fazdır.

## Durum (2026-12-07)

Bu fazın yayın tarafı (Task 10.2, Task 10.3 Adım 2) yapılmadı. Kart gerektirmeyen bir bulut bulunamadı: Cloud Run ve Firebase Blaze kart ister, Hugging Face ücretsiz CPU bu hesapta kapalı. Doğrulama yerel imajla, `http://localhost:8080` üzerinde yapıldı. Tek HTTPS adresi ve haftalık işin elle çalıştırılması açıktır.

Yerel doğrulamada bulunan ve düzeltilen hatalar:

- Derleme argümanları boş geldiğinde `frontend/.env.production` değerlerini eziyordu ve kabuk boş sayfa veriyordu. Dockerfile değerleri yalnız doluysa dosyaya yazar.
- `max_tokens=700` yanıtın sonundaki `CITATIONS:` satırını kesiyordu. Sınır `1600` yapıldı.
- Model chunk kimliğini bazen ilk 8 karaktere kısaltıyordu. `validate_citations` tek ve en az 8 karakterlik ön eki kabul eder.

`SERVICE_URL` yoksa haftalık işin sağlık adımı atlanır.

## Global Constraints

- Port `8080`.
- `GROQ_API_KEY` ve `SUPABASE_SERVICE_ROLE_KEY` imaj katmanına ve git deposuna yazılmaz.
- `frontend/.env.production` git’e girmez. İçinde yalnız `VITE_SUPABASE_URL` ve `VITE_SUPABASE_ANON_KEY` vardır.
- Haftalık cron `0 6 * * 1`. İş `batch a` tarar. Groq anahtarı bu işte yoktur.
- İkinci yayın belgesi açılmaz. Adımlar bu dosyadadır.

## Bu fazın dosyaları

- `Dockerfile`
- `.dockerignore`
- `.gcloudignore`
- `.github/workflows/weekly-ingest.yml`

---

### Task 10.1: İmaj

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`
- Create: `.gcloudignore`

**Interfaces:**
- `docker build -t practica-mia .` sonrası `8080` sağlık ve kabuk verir.

- [x] **Step 1: `Dockerfile` yaz**

Depodaki `Dockerfile` geçerlidir. Plandaki ilk taslaktan üç farkı vardır:

- Model `from app.rag.embed import Embedder; Embedder()` ile indirilir. fastembed `intfloat/multilingual-e5-small` adını tanımaz; `TextEmbedding(...)` tek başına hata verir.
- `FASTEMBED_CACHE_PATH=/opt/fastembed` ve `HF_HOME=/opt/fastembed/hf`. Aksi halde model `/tmp` altına iner.
- Süreç `app` kullanıcısıyla çalışır. Model bu kullanıcıyla indirilir; sonradan `chown` modeli ikinci katmana kopyalardı.

- [x] **Step 2: `.dockerignore` ve `.gcloudignore` yaz**

İkisi aynı listeyi tutar. `.gcloudignore` olmazsa `gcloud run deploy --source .` yüklemeyi `.gitignore` ile süzer ve `frontend/.env.production` gitmez; kabuk Supabase adresi olmadan derlenir.

`frontend/.env.production` iki listede de yoktur. `.gitignore` onu depodan uzak tutar. Dosya yerelde durur ve `COPY frontend` ile yalnız derleme aşamasına girer; son imajda yalnız `dist` vardır. İçinde servis rolü bulunmaz.

- [x] **Step 3: Yerel imaj**

```powershell
docker build -t practica-mia .
docker run --rm -p 8080:8080 --env-file .env practica-mia
```

`http://localhost:8080/api/health` JSON döner. `http://localhost:8080/` kabuğu açar.

- [x] **Step 4: Commit**

```powershell
git add Dockerfile .dockerignore .gcloudignore
git commit -m "feat: package the shell and API in one image"
```

---

### Task 10.2: Cloud Run

**Files:**
- Yok. Bu task uzak servisi kurar.

**Interfaces:**
- Servis adı `practica-mia`. Bölge `europe-west1`. Bellek `1Gi`. Zaman aşımı `120`. `min-instances 0`. `max-instances 2`. `--allow-unauthenticated`.

- [ ] **Step 1: Üretim anonim anahtarını yaz**

`frontend/.env.production`:

```text
VITE_SUPABASE_URL=https://<project>.supabase.co
VITE_SUPABASE_ANON_KEY=<anon>
```

`git status` bu dosyayı göstermez. Göstermezse `.gitignore` satırı eksiktir; Faz 1’deki satır durmalıdır.

- [ ] **Step 2: Servisi yayınla**

```powershell
gcloud run deploy practica-mia --source . --region europe-west1 --memory 1Gi --timeout 120 --min-instances 0 --max-instances 2 --allow-unauthenticated
```

- [ ] **Step 3: Ortam değişkenlerini ver**

```powershell
gcloud run services update practica-mia --region europe-west1 --set-env-vars "LLM_MODEL=openai/gpt-oss-120b,EMBEDDING_MODEL=intfloat/multilingual-e5-small,SUPABASE_URL=$env:SUPABASE_URL,SUPABASE_ANON_KEY=$env:SUPABASE_ANON_KEY,SUPABASE_SERVICE_ROLE_KEY=$env:SUPABASE_SERVICE_ROLE_KEY,GROQ_API_KEY=$env:GROQ_API_KEY"
```

Değerler kabuğun ortamından okunur. Komut satırı geçmişine yapıştırmak için dosyaya yazma. `gcloud run services describe` çıktısında servis rolünün değeri düz metin görünebilir. Onu sohbet kaydına kopyalama.

- [ ] **Step 4: Sağlık**

Servis URL’sine `GET /api/health`. Beklenen `{"status":"ok","db":"ok"}`.

---

### Task 10.3: Haftalık iş

**Files:**
- Create: `.github/workflows/weekly-ingest.yml`

**Interfaces:**
- Cron `0 6 * * 1` ve `workflow_dispatch`.
- Secrets: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SERVICE_URL`.

- [x] **Step 1: İş akışını yaz**

Depodaki `.github/workflows/weekly-ingest.yml` geçerlidir. Tarama `backend/` içinden çalışır; `sources.yaml` kurulu pakete girmez. Sağlık adımı gövdede `"db":"ok"` arar.

```yaml
name: weekly-ingest
on:
  schedule:
    - cron: "0 6 * * 1"
  workflow_dispatch:
jobs:
  ingest:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install ./backend
      - run: python -m ingest run --batch a
        env:
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_SERVICE_ROLE_KEY: ${{ secrets.SUPABASE_SERVICE_ROLE_KEY }}
      - run: curl --fail "${{ secrets.SERVICE_URL }}/api/health"
```

- [ ] **Step 2: Elle çalıştır**

GitHub Actions içinden `workflow_dispatch`. Beklenen: yeşil iş. Sağlık gövdesinde `db` değeri `ok`.

- [x] **Step 3: Commit**

```powershell
git add .github/workflows/weekly-ingest.yml
git commit -m "feat: recrawl batch A and wake the service every Monday"
```

---

### Task 10.4: Tarayıcı senaryosu

Kod commit’i yok. Üretim URL’sinde iki hesapla yapılır. Üretim olmadığı için 2026-12-07’de yerel imajda (`localhost:8080`) yapıldı; Adım 5 dar ekranı 390 px’lik iframe ile, Adım 3 için A’nın sohbetine B’nin anahtarıyla erişimin 404 vermesi ile doğrulandı.

- [x] **Step 1: Hesap A**

Kayıt ol. E-postayı doğrula. Gir. Boş sohbette `How do I renew a residence permit?` düğmesine tıkla. Akan metin bitsin. En az bir kart açılsın. Kartın hostu izin listesinde olsun. Sayfayı yenile. Aynı sohbet ve kart duruyor olsun.

- [x] **Step 2: Geçmiş**

`Come cambio residenza?` gönder. Yeni sohbet aç. Kenar çubuğunda iki satır olsun. Birini yeniden adlandır, yenile, ad duruyor olsun. Diğerini sil, listeden kalksın.

- [x] **Step 3: Hesap B**

Başka bir tarayıcı profilinde ikinci hesap aç. A’nın sohbet başlığı listede olmasın.

- [x] **Step 4: Kaynaklar ve gizlilik**

Kaynaklar sayfasında A, B ve C grupları ve en az bir tarih görünsün. Gizlilik metni permit numarası yapıştırmamayı söylesin.

- [x] **Step 5: Dar ekran**

Görünümü `390x844` yap. Kenar çubuğu kapalı gelsin. Menüden sohbet seçilebilsin. Composer görünür kalsın ve bir soru gönderilebilsin.

- [x] **Step 6: Red yolları**

Oturumu kapatıp `/app` aç. Giriş sayfasına dönsün. Kota için test hesabında `usage_daily.request_count` değerini `15` yap ve bir soru gönder. Ekranda yarın yeniden deneme cümlesi görünsün. Yeni asistan satırı oluşmasın.

- [x] **Step 7: Hesap silme**

Hesap B’yi diyalogdan sil. Aynı e-posta ile giriş olmasın. Supabase’de B’nin `conversations` satırı kalmasın.

---

### Task 10.5: Faz çıkışı

- [ ] Tek URL hem `/` hem `/api/health` verir.
- [ ] `gcloud run services describe practica-mia --region europe-west1` içinde `maxScale` `2` olur.
- [ ] Haftalık iş elle çalıştırmada yeşildir.
- [ ] Task 10.4 adımlarının her biri üretimde görülmüştür.
- [x] `git status` içinde `.env` ve `.env.production` yoktur.
- [x] Depo metninde servis rolü yoktur: `Select-String -Path . -Pattern "service_role" -Exclude *.md` uygulama kodunda eşleşme vermez. Eşleşme yalnız ortam örneğindeki boş anahtar adında durabilir. Değer satırı boş olmalıdır.
