# KARDO — Beyin Yapısı 1–5 Birleşik Özet ve Nihai Ana Proje Planı

**Sürüm:** 1.0 (plan belgesi)  
**Hazırlanma tarihi:** 16 Kasım 2026  
**Proje:** KARDO  
**Çalışma dizini:** `E:\Kardo`  
Product target: A working Windows desktop app, unsigned Windows installer tested on Windows, and public GitHub source after secret/privacy scrubbing.

> **Kaynak ve kesinlik notu:** Bu çalışma, Beyin Yapısı 1–5 görüşmelerine ilişkin erişilebilir konuşma özetleri, mevcut konuşmada aktarılan kararlar ve 15 Kasım 2026 tarihli KARDO HANDOFF metni üzerinden birleştirildi. Beş sohbetin tamamının satır satır dökümleri bu işlemde bağımsız olarak erişilebilir değildi. Bu nedenle aşağıdaki **tarihsel özet** kayıp transkriptlerin birebir dökümü değildir. 16 Kasım 2026 Sprint 01 kapanışı, kullanıcının paylaştığı Codex raporuna dayanır; yerel dosyalar bağımsız açılıp test edilmedi. Önerilen yeni sprint kırılımları mevcut yerel planla karşılaştırılmadan kanonik kabul edilmemelidir.

---

## 1. Yönetici özeti

KARDO, Codex CLI/App Server'ın yerine yeni bir harness geliştirmek **değil**, Codex'i ana kod yürütme motoru olarak kullanan merkezi bir masaüstü mühendislik platformu oluşturmaktır. Tauri/Rust/React arayüzü, FastAPI/SQLite backend'i, OmniRoute model ve hesap havuzu, Mem0/Obsidian kalıcı hafızası, Docker çalışma ortamları, Git/GitHub senkronizasyonu ve güvenli otomasyonu **tek KARDO ekranından** yönetir.

**Kullanıcının nihai ürün hedefi:** Başka uygulamalarda manuel ayar dosyası düzenlemeden hesap eklemek, OAuth/API anahtarını test etmek, OmniRoute'a aktarmak, uygun modelle işi yürütmek, kapasite/yetki kalmadığında desteklenen başka sağlayıcıya bağlam kontrollü geçmek; bütün proje geliştirme döngüsünü, kurulum ve güncellemeyi KARDO'dan yapmak. Tamamlandığında Windows NSIS `Kardo-Setup-x64.exe` paketini ve açıklayıcı özel GitHub deposunu üretmek.

### Güncel durum özeti

| Alan | Son bilinen durum | Kanıt niteliği |
|---|---|---|
| Sprint 00 | COMPLETED | Önceki proje raporları; commit `9004484` |
| Sprint 01 GUI lifecycle | 10/10 PASS; kapanış raporlandı | 16 Kasım Codex raporu; bağımsız dosya denetimi yapılmadı |
| Sprint 02 | COMPLETED (2026-11-16) | `tasks/SPRINT-02.md`; 16 backend tests reported |
| Sprint 03 | COMPLETED (2026-11-16) | `tasks/SPRINT-03.md`; 22 backend tests reported |
| Sprint 04 | COMPLETED foundations (2026-11-16) | `tasks/SPRINT-04.md`; 25 tests; live authenticated model turn NOT TESTED |
| Sprint 05 | COMPLETED (2026-11-16) | Authenticated catalog returned 708 models; `kardo-default` resolved to `auto/best-coding`; no inference call; see `tasks/SPRINT-05.md` |
| Sprint 06 | COMPLETED (2026-11-16) | Token budgets/usage ledger; 44 backend tests passed; no inference call; see `tasks/SPRINT-06.md` |
| Sprint 07 | COMPLETED (2026-11-16) | Strict plan schema, approval state machine, separate execute gate; 51 backend tests passed |
| Sprint 08 | COMPLETED | Backend executor/consultant Codex role policies; live model run and UI role/approval flow remain unverified; see `tasks/SPRINT-08.md` |
| Sprint 09 | COMPLETED | Optional loopback Ollama route, Qwen discovery, local-only UI action; local Qwen smoke returned expected text; see `tasks/SPRINT-09.md` |
| Sprint 10 | COMPLETED | Scoped SQLite memory, consented Mem0 search contract, explicit additive Obsidian export; live Mem0/real vault NOT TESTED; see `tasks/SPRINT-10.md` |
| Sprint 11 | COMPLETED | Evidence-backed project experiences with controlled cross-project promotion and failure/conflict retention; see `tasks/SPRINT-11.md` |
| Sprint 12 | COMPLETED | Persisted dry-run memory maintenance schedules, retries, integrity reports, and approval-gated archive copies; see `tasks/SPRINT-12.md` |
| Sprint 13 | COMPLETED | Approval-bound Docker invocation, timeout/cancel, isolation and real local-image smoke passed; WSL execution unavailable on this host and fails closed; see `tasks/SPRINT-13.md` |
| Sprint 14 | COMPLETED | Task event log, service error rendering, keyboard operation, 742 px layout and fail-closed approval state verified in the real Tauri UI; see `tasks/SPRINT-14.md` |
| Sprint 15 | COMPLETED | Optional official Gemini Notebook read-only OAuth connector implemented and fixture/UI verified; live user OAuth remains NOT TESTED; see `tasks/SPRINT-15.md` |
| Sprint 16 | COMPLETED (2026-11-16) | 89 backend tests, integration/load budgets PASS; npm audit 0 vulnerabilities; RustSec has two documented GTK/Linux-only warnings absent from Windows x64 graph; see `tasks/SPRINT-16.md` |
| Sprint 16A | COMPLETED (2026-11-17) | Hosted build/source integrity PASS; authenticated Edge Sandbox download matched the manifest SHA-256, ZIP and extracted EXE both carried ZoneId=3, and normal Shell launch showed no warning/block. SAC was Evaluation, not Enforcement. Evidence: `tasks/SPRINT-16A-WINDOWS-BUILD-RUNNER.md` and `docs/evidence/sprint-16a/sandbox-wsb-cli-20261117/`. |
| Sprint 16B | COMPLETED (2026-11-17 closure review) | Required executor, cancellation, result, usage-provenance, GUI, migration, and test criteria have PASS evidence. Exact provider billing is an allowed UNKNOWN data result; general semantic correctness without declared expected outputs is a documented product limit. See `tasks/SPRINT-16B-AI-PROMPT-ORCHESTRATOR.md`. |
| Sprint 17 | COMPLETED (2026-11-18) | Installer/sidecar lifecycle, clean profile, backend shutdown, SBOM inventory, pinned rustfmt and current test package Edge HTTPS/MOTW/default-security observation passed. The unsigned publisher dialog was canceled; SAC was Evaluation. SmartScreen Enforcement/reputation-specific UI is not claimed. See `tasks/SPRINT-17.md`. |
| Sprint 18 | IN_PROGRESS (2026-11-18) | Final clean Windows acceptance and release readiness; execute only user-configured OAuth/provider scenarios when credentials are supplied, preserve UNKNOWN for unavailable external evidence. See `tasks/SPRINT-18.md`. |
| Wry eski callback takılmasının kök nedeni | UNKNOWN | Son denemede tekrar oluşmadı |
| Backend kapanışı | PASS | `shutdown`, `forced=false`, exit 0; süreç ağacı son probe'da doğrulandı |
| Kurulum EXE / tüm sonraki sprintler | Henüz teslim edildiğine dair kanıt yok | Plan/hedef |
| Final GitHub public source and Release | Authorized; final secret/privacy audit, product acceptance, and batched final commit remain | Final delivery stage |

---

## 2. Beyin Yapısı 1–5: görüşme dizisinin özeti

Aşağıdaki eşleştirme mevcut erişilebilir sohbet özetleri ve kararların tarihsel akışıdır; sohbet başlıkları altındaki her mesajın eksiksiz transkripti değildir.

### Beyin Yapısı 1 — fikir ve kurucu kararlar (11–12 Kasım)

- Adı **KARDO**: Windows'ta Codex CLI tabanlı, mümkün olduğunca düşük token/kota tüketen yardımcı.
- Codex ana yürütücü; planlayıcı ve gerektiğinde danışman ajan; başlangıçta Luna Medium varsayılan, Sol Medium planlama tercihi (sonraki rota kararlarıyla değişti).
- Mem0 + Obsidian kalıcı hafıza; yapılan işlerden beslenme, ama doğrulanmamış deneyimi otomatik kural saymama.
- Docker/yerel ortam seçimi, GitHub otomatik branch/yedek, çoklu sağlayıcı; kurulumun yeniden üretilebilir olması.
- İlk plan 7 sprintlikti (altyapı, yönlendirme, hafıza, GitHub, sağlayıcılar, ortam, kalite/dağıtım); sonra plan genişletildi. **7 sprint planı artık nihai sprint sayısını temsil etmiyor.**
- İlk kullanıcı kuralı: kullanıcı “bütün işlemleri yaptım” demeden sonraki sprinte geçilmezdi. **Sonraki açık talimatla Sprint 02+ için otomatik geçişe çevrildi.**

### Beyin Yapısı 2 — araçlar, yönlendirme, hafıza (12–13 Kasım)

- Codex CLI, OmniRoute, Ollama ve ek sağlayıcıların kullanım modeli tartışıldı.
- `kardo-default`, `kardo-planner`, `kardo-consultant`, `kardo-local` combo adları belirlendi; OmniRoute model erişim testleri yapıldı. Bir dönemde `combo switch` active=null raporu vardı; sonraki rapor `active=kardo-default` doğruladı. Güncel ortamda yeniden okunmalıdır.
- Obsidian+Mem0+SQLite; deneyim ve hafıza bakım mekanizmaları; NotebookLM ikincil araştırma kaynağı olarak tanımlandı.
- Akıllı GitHub senkronizasyonu: yedekleme dalı, main'in korunması; saatlik ve kapanış yedekleri hedefi.
- Windows üzerinde Docker-first / aktif projeye odaklı servis yaklaşımı.
- Google Cloud Vertex AI Express kimlik doğrulama sorunları gözlendi: partner modellerde proje kapsamlı kimlik bilgisi gerektiği, Express API anahtarlarının yalnızca ilgili desteklenen Gemini erişimini sağladığı, devre dışı servis hesabı nedeniyle 401 görüldüğü. Bunlar çözülmüş sayılmaz.

### Beyin Yapısı 3 — kurumsallaşan mimari ve ACM (14 Kasım)

- Tauri 2/Rust/React/Vite, FastAPI+SQLite/WAL, Codex App Server, OmniRoute ve hafıza katmanları belirginleşti.
- Auto Context Manager (ACM) istendi: karar/tamamlandı/açık sorun/teknik ayrıntı ayrı; uzun sohbette HANDOFF; uydurma token doluluk yüzdesi yok; testleri tekrar istememe.
- GUI düzeni ve Sprint 01 lifecycle kabul ölçütleri netleşti.
- Güvenlik, izin, süreç, backend shutdown, rollback ve kanıt odaklı test kuralları benimsendi.

### Beyin Yapısı 4 — Sprint 01 sorun araştırması ve HANDOFF (14–15 Kasım)

- Windows Code Integrity/AppControl ve WebView2 başlangıcı ile ilgili tanılamalar yapıldı.
- İlk `0xc0000139` test EXE Common Controls v6 manifest sorunu giderildi.
- `0x800700AA`, `0x80070005` gözlendi ama nihai kök neden olarak doğrulanmadı.
- Wry 0.57.2 `AddScriptToExecuteOnDocumentCreated` callback beklemesine odaklanıldı; probe-only bypass pencereyi ilerletse de 9 callback `0x80004005` döndürdü.
- BackendRuntime için `RunEvent::Exit → shutdown()` bağlantısı çalıştı; alt süreç doğrulaması başlangıçta UNKNOWN kaldı.
- Yerel vendor Wry patch'inin proje genelinde geçerli olduğu ve üretime doğrudan taşınmaması gerektiği belirlendi.
- HANDOFF dönemi sonunda Sprint 01 OPEN idi; bu **tarihsel durum**, daha yeni kapanış raporuyla güncellendi.

### Beyin Yapısı 5 — Sprint kapanışı ve nihai ürün tanımı (15–16 Kasım)

- Codex raporuna göre GUI lifecycle 10/10 PASS; registry Wry 0.57.2 ile gerçek pencere, doğal exit 0, backend ve gözlenen alt süreçlerin kapanması doğrulandı; eski callback arızasının kök nedeni UNKNOWN kaldı.
- KARDO'nun **tek çatı** olması kararlaştırıldı: Codex/OmniRoute/Docker/GitHub/Mem0/Obsidian/MCP/Skills/Hooks vb. ayarları KARDO arayüzünden yönetilecek.
- ChatGPT, Codex'in yerine yürütücü değil; ihtiyaç halinde ayrı danışman/ikinci görüş katmanı. ChatGPT web özellikleri otomatik devrolmaz.
- OmniRoute **Unified AI Pool / Central Gateway**: API ve desteklenen OAuth sağlayıcıları, çoklu hesap/proje tanımları, combo'lar, kota ve fallback; KARDO görev durumunu sağlayıcıdan bağımsız saklar.
- Google AI Studio, Google Cloud/Vertex AI, Copilot, Antigravity, NVIDIA, OpenRouter, Groq, Cerebras, Cloudflare, Mistral, Hugging Face, Ollama vb. adaylar eklendi; destek ve ücret koşulları uygulanırken doğrulanacak.
- Sprint 02'den son sprinte otomatik uygulama, doğrulanmış Windows Setup.exe ve nihai **Private GitHub Kardo deposu/Release** teslimi istendi.

---

## 3. Değişmez ürün ilkeleri

1. **Tek kullanıcı arayüzü:** Dış servislerde gerekli OAuth onayı haricinde, kullanıcı farklı programlarda yapılandırma dosyası düzenlemez.
2. **Codex ana yürütücü:** Var olan harness/araç/oturum kabiliyetlerini yeniden yazma; desteklenen App Server/CLI yeteneklerini kullan.
3. **OmniRoute merkezi model havuzu:** OmniRoute'un desteklediği sağlayıcı, combo ve fallback özellikleri kullanılır; ikinci rakip gateway yazılmaz.
4. **Gerçek entegrasyon:** Maket/placeholder tamamlandı sayılmaz; çalışmayan erişim BLOCKED/NOT SUPPORTED gösterilir.
5. **Proje bazında kalıcı görev durumu:** SQLite, Mem0, Obsidian ve checkpoint; görev değişimi tekrar kod çalıştırma üretmemeli.
6. **Maliyet kontrolü:** Önce yetkili ücretsiz/mevcut abonelik hakları, sonra açıkça izinli ücretli kullanım; aylık API bütçe varsayılanı 0 USD veya açıkça tanımlanmış sınır.
7. **Çoklu hesap ≠ kota aşma:** Aynı proje/kota alanındaki API anahtarları ayrı kota sanılmaz; sağlayıcı koşullarına aykırı rotasyon yok.
8. **Güvenli otomasyon:** Sıradan geliştirme ve sprint geçişleri otomatik; kullanıcı verisi, güvenlik ve ücretlendirme politikaları denetlenebilir.
9. **Kanıta dayalı kabul:** PASS için log, test ve artifact; önce başarılı testleri gereksiz tekrar etme.
10. **Nihai teslim:** Kullanılabilir Windows Setup.exe, temiz kurulum testi, özel GitHub depo, README, kaynak kod ve Release.

## 4. Hedef sistem mimarisi

```text
                    KARDO Desktop UI (Tauri 2 + Rust + React/Vite)
            Dashboard | Chat | Projects | Tasks | Agents | Settings
                                      |
                         KARDO Backend (FastAPI)
                                      |
        +-----------------------------+-----------------------------+
        |                             |                             |
  Codex CLI/App Server       OmniRoute Central Gateway      Workflow/State Manager
  Agent execution/tools      Providers/accounts/combos       SQLite/WAL/checkpoints
        |                             |                             |
  MCP / Skills / Hooks       API + official OAuth             Mem0 + Obsidian + ACM
        |                  Codex/Copilot/AI Studio/...                 |
        +-----------------------------+-----------------------------+
                                      |
                   Docker / Local runtimes | Git/GitHub | Backup
```

**Entegrasyon sınırı:** Bir OmniRoute combo adının ChatGPT hesabı ile oturum açılmış Codex CLI'de `model` olarak otomatik kabul edileceği varsayılmaz. Desteklenen protokollerle yürütme seçilir; gerekiyorsa KARDO, Codex ve diğer model yürütücülerini aynı görev yöneticisi altında koordine eder.

### 4.1 Çalışma teknolojileri

| Katman | Tercih | Sorumluluk |
|---|---|---|
| Desktop | Tauri 2, Rust, React, Vite, WebView2 | Ana UI, native entegrasyon, lifecycle |
| Backend | Python, FastAPI, SQLite/WAL | Görev/olay/veri/API/sağlık |
| Ana ajan motoru | Codex CLI / App Server | Plan, kod, araç, test, refactor |
| Model gateway | OmniRoute | Hesap, sağlayıcı, model, combo, fallback |
| Yerel modeller | Ollama | Küçük/uygun düşük maliyetli görevler |
| Danışman | Desteklenen ChatGPT/OpenAI modeli/API | İstisnai ikinci görüş; abonelik ≠ API bütçesi |
| Hafıza | Mem0, Obsidian, SQLite | Anlamsal hafıza, bilgi notları, görev kayıtları |
| Araştırma | NotebookLM (opsiyonel) | Belgelerin araştırılması; ana bellek değil |
| Runtime | Docker + gerektiğinde yerel | Aktif projeye odaklı izole çalışma |
| VCS/dağıtım | Git, GitHub, NSIS/MSI | Branch, backup, özel depo, sürümler |

### 4.2 Yetki modeli

Geçmiş tasarımda READ / PROPOSE / EXECUTE / ADMIN / APPROVAL izin seviyeleri bulunur. Nihai kapsamlı otomasyon talimatı rutin işlemleri otomatikleştirir; **sistem politikası atlatma, hesap güvenliği, geri dönülemez veri kaybı ve kontrolsüz ücret** otomatik başarı ölçütü değildir. İşlem günlüğü, geri dönüş noktası ve görev düzeyinde sınırlar zorunlu.

---

## 5. Unified AI Pool: ayrıntılı tasarım

### 5.1 Sağlayıcı aday kataloğu

| Sağlayıcı | Kimlik doğrulama adayı | Entegrasyon notu |
|---|---|---|
| OpenAI / Codex | ChatGPT hesabı/Codex kimlik doğrulama, resmi API | CLI model kimliği ve gateway protokolü ayrımı |
| ChatGPT danışman | Resmi ve desteklenen API | Plus aboneliği API kotası değildir |
| GitHub Copilot | Desteklenen resmi OAuth/SDK | Abonelik model erişimi otomatik genel API hakkı sayılmaz |
| Google Antigravity | Resmi izin verilen bağlantı | Destek/koşullar uygulama anında kontrol |
| Google AI Studio / Gemini API | API key/proje | Kota projenin kapsamında; birden çok anahtar farklı kota değil |
| Google Cloud Vertex AI | Google Cloud proje/kapsamlı yetki, servis hesabı | Express vs tam Vertex erişimini ayır |
| NVIDIA NIM/API Catalog | API key | Deneme/tier/limit değişebilir |
| OpenRouter | API key | Free model/istek sınırları değişebilir |
| GroqCloud | API key | Organizasyon/model sınırları |
| Cerebras | API key | Hesap/model/plan sınırları |
| Cloudflare Workers AI | API token/hesap | Neuron ve plan sınırları |
| Mistral AI | API key | Ücretsiz ve ücretli plan ayrımı |
| Hugging Face Inference Providers | Erişim tokenı | Aylık kredi ve sağlayıcı koşulları |
| Ollama | Yerel endpoint | Ağ, bellek, VRAM ve model uygunluğu |

**Kaynak güncelliği:** Bu tablo *entegrasyon adayları* listesidir. Ücretsiz kota sayıları, erişilebilir modeller, OAuth destekleri ve hizmet koşulları her kurulumda resmi kaynaktan doğrulanmalı; doğrulanmamış sayılar kodda sabitlenmemelidir.

### 5.2 Merkezi bağlantı akışı

1. KARDO → Ayarlar → Sağlayıcılar → sağlayıcı seç.
2. Resmi OAuth/device auth başlat veya API tokenını gizli alana gir.
3. Kimliği Windows korumalı gizli bilgi deposunda sakla; plaintext loglama yok.
4. Kimlik doğrulama, model listeleme ve gerçek küçük bağlantı testini ayrı durumlarla gerçekleştir.
5. Model özelliklerini (tools, context, multimodal, fiyat/tier) kaydet.
6. Erişim/kota alanını (hesap/organizasyon/proje/billing) doğrula.
7. OmniRoute uyumlu kaydı oluştur/güncelle; geri okuma ile doğrula.
8. Modelleri `kardo-default`, `kardo-planner`, `kardo-consultant`, `kardo-local` combolarına öner/ata.
9. Erişilebilirlik, sağlık, hata ve son kota yenilenme bilgilerini göster.
10. Silme/bağlantıyı kesme işlemini KARDO↔OmniRoute tarafında eşitle.

### 5.3 Veri modeli (öneri)

- `provider`: kimlik, tür, bağlantı protokolü, sürüm, durum.
- `account`: kullanıcının etiketi, sahiplik, sağlayıcı, OAuth kapsamları.
- `credential_ref`: gizli anahtarın kendisi değil güvenli depo referansı.
- `quota_scope`: sağlayıcının gerçek limit uyguladığı proje/organizasyon/faturalama alanı.
- `model`: model kimliği, yetenekler, bağlam, tier, veri saklama özellikleri.
- `route_combo`: dört KARDO görev sınıfı ve öncelik/fallback politikası.
- `usage_snapshot`: ölçüm kaynağı, tarih, kesin/tahmini durumu.
- `provider_health`: son hata sınıfı, backoff, kullanılabilirlik.
- `task_checkpoint`: görev/branch/dosya değişikliği/test/sonraki adım.

Kullanıcının aynı sağlayıcıya beş veya daha çok bağlantı kaydetmesi desteklenir; fakat izin verilen kota kapsamlarına göre tüketim tekilleştirilir.

### 5.4 Otomatik seçim ve hata kurtarma

```text
Görev sınıfı → combo → uygun model adayları → yetki/sağlık/tier/kota
          → maliyet ve kalite puanı → model → görev yürütme
          → 429/401/5xx/timeout/unsupported sınıflandırması
          → güvenli checkpoint → uygun fallback → bağlamı yeniden yükle
          → idempotency kontrolü → işleme devam
```

- Başarılı araç işlemi tekrar edilmez; dosya hash/commit/transaction ile doğrulanır.
- Oturum içi gizli model state'i taşınamayabilir; **sıfır kayıp garantisi yok**, ama görev durumu korunur.
- Kota bilinmiyorsa “bilinmiyor” yazılır, kalan hak tahmini gerçekmiş gibi sunulmaz.
- Ücretli geçişte aylık bütçe ve işlem başı sınır ayrı kontrol edilir.

---

## 6. KARDO arayüzü ve merkezi ayarlar

### 6.1 Ana ekranlar

Dashboard, AI Sohbet, Projeler, Dosyalar/Kod, Görevler/Sprintler, Ajanlar, Model Havuzu, Hafıza, Docker, Git/GitHub, Otomasyon, Test/Log, Kota/Maliyet, Yedekleme/Geri Yükleme, Ayarlar.

GUI: açık/koyu tema, TR/EN, klavye kısayolları, erişilebilirlik, gerçek zamanlı işlemler, durdur/yeniden dene, ilerleme, hata mesajları, birden fazla proje ve sohbet.

### 6.2 Ayarlar bilgi mimarisi

- **Genel:** dil, tema, bildirimler, uygulama başlangıcı.
- **Codex:** oturum, desteklenen model/reasoning, App Server, sandbox/onay, CLI sürümü.
- **OmniRoute/AI Pool:** hesaplar, API, OAuth, model havuzu, combo, kota, fallback, bütçe.
- **ChatGPT danışman:** çağrılma koşulu, maliyet, veri paylaşımı sınırı.
- **Ajanlar/görevler:** rol, izin, planlama, test ve otomatik düzeltme.
- **Hafıza:** Mem0, Obsidian, SQLite, NotebookLM, bakım/retention.
- **MCP/Skills/Hooks:** keşif, kurulum, sürüm, etkinlik, çakışma yönetimi.
- **Docker/yerel:** servis durumu, kaynak limiti, proje ortamları.
- **Git/GitHub:** OAuth, depo, branch, backup/sync.
- **Güvenlik:** şifreli secrets, izinler, risk/günlük, ağ erişimi.
- **Performans/maliyet:** gerçek kullanım, maliyet sınırları, model performansı.
- **Yedek/güncelleme:** plan, şifreleme, geri yükleme, release kanalı.

---

## 7. Çalışma, hafıza ve otomasyon politikaları

### 7.1 Ajan ve mühendislik döngüsü

Gereksinim → proje inceleme → plan → görev ayrıştırma → araç/model seçimi → kod → hedefli test → hata düzeltme → inceleme → Git → hafıza → rapor. Basit görevlerde tek ajan, danışman yalnızca karmaşık/güvensiz/çözülemeyen kararlarda.

### 7.2 Kalıcı hafıza

- SQLite/WAL: oturum, task, event, checkpoint, audit, secret **referansları**.
- Mem0: ilgili kalıcı anılar/semantik çıkarımlar.
- Obsidian: teknik kararlar, proje notları, doğrulanmış çözümler.
- NotebookLM: belge sorgulama; kaynak senkronizasyonu yalnız destek varsa ve kullanıcı verisi izniyle.
- Shared Experience ve Memory Maintenance: güven düzeyli deneyimler, dedup, çelişki ve eskime kontrolü; doğrulanmayan bulguları standart prosedür yapma.
- ACM: karar/tamamlandı/açık sorun ayrımı; uzun sohbetlerde HANDOFF, token yüzde tahmini uydurmama.

### 7.3 Docker

Aktif proje odaklı başlatma; yalnız gerekli servisler. Volume/snapshot, log/health, Docker yoksa uygun degrade davranış. Başka projelerin container/volume verisine dokunma.

### 7.4 Git/GitHub

Hedef politikası: otomatik branch, saatlik ve kapanış anı akıllı yedekleme, özel backup dalı; main ana geliştirme akışı korunur. Son kullanıcı onayıyla Sprint 02+ otomatik teknik ilerleme yetkisi genişletildi. Nihai Private repo/Release yüklemesi ayrıca açıkça istendi. Secret taraması zorunlu.

---

## 8. Sprintler: doğrulanmış geçmiş ve ileriye dönük tamamlama yol haritası

> **Önemli:** Eski konuşmalarda 7 sprintlik ilk şema, sonra daha ayrıntılı Sprint 16B ve Sprint 19/20 anılıyor. Aşağıdaki **Sprint 02–20 + 16B** planı, konuşmalardaki hedefleri kapsayan **önerilen bütünleşik uygulama dizisi**dir; yerel `tasks/` sprint planı ile çakışma varsa öncelik yerel doğrulanmış plana ve en güncel açık kullanıcı kararlarına verilir. Sprint numaralarını körlemesine değiştirme.

### Tamamlanan sprintler

| Sprint | Son durum | Kabul notu |
|---|---|---|
| 00 — Temel hazırlık | COMPLETED | Codex App Server/OmniRoute temel testleri, backend tabanları; commit `9004484` |
| 01 — GUI lifecycle | **10/10 PASS (raporlandı)** | Registry Wry, pencere, doğal exit, backend stdin shutdown ve süreç ağacı; önceki hatanın kök nedeni UNKNOWN |
| 02 - Security/Authorization | COMPLETED (2026-11-16) | `tasks/SPRINT-02.md`; 16 backend tests reported |
| 03 - Task management | COMPLETED (2026-11-16) | `tasks/SPRINT-03.md`; 22 backend tests reported |
| 04 - Codex adapter/session foundations | COMPLETED (2026-11-16) | `tasks/SPRINT-04.md`; 25 tests; authenticated live model turn NOT TESTED |

**Authoritative local sequence:** Repository task files define the dependency-ordered implementation. Sprint 16A is the active Windows build/package task (unsigned path only); Sprint 16B is reopened for current acceptance audit; Sprint 17 remains blocked until all dependencies pass. Follow `AGENTS.md`; do not advance based only on roadmap summaries.

### Planlanan sprintler

| Sprint | Ana kapsam | Başlıca kabul kanıtı |
|---|---|---|
| **02 — Desktop Shell & Settings Foundation** | Gerçek KARDO ekranı, navigasyon, chat/proje/görev görünümü, merkezi ayarlar iskeleti, backend bağlantısı | Gerçek GUI akışları; temel gezinme, hata/health ve kapanış PASS |
| **03 — Configuration & Secrets Manager** | Tek ayar deposu; sürümlü config; Windows güvenli credential saklama; rollback | API key log sızıntısı yok, kaydet/oku/güncelle/geri al PASS |
| **04 — Codex Integration** | App Server lifecycle, sohbet/thread/resume, araç akışı, stop/retry, model uyumluluğu | Gerçek Codex görevi ve yeniden bağlanma PASS |
| **05 — OmniRoute Core** | Desteklenen sürümün kurulum/konfigürasyonu, provider/combo API veya CLI köprüsü | KARDO ayarı OmniRoute'a yazılıp geri okunuyor; 4 combo yönetiliyor |
| **06 — Provider Accounts & OAuth/API** | Çoklu hesap, Google AI Studio/Vertex/Copilot/NVIDIA/OpenRouter vb. desteklenen bağlantılar | Her desteklenen sağlayıcı için auth/test/model sync; diğerleri açık BLOCKED |
| **07 — Router, Quotas & Failover** | Havuz sağlık/limit, cost, fallback, provider conflict, retry | Ayrı hata sınıfları; kontrollü failover; bütçe aşımı yok |
| **08 — Context & Workflow Checkpointing** | Task snapshots, change journal, replay/idempotency ve bağlam devri | Yarım kalmış görev güvenli devam; çift işlem yok |
| **09 — Memory Core** | SQLite + Mem0 + Obsidian, proje ayrımı, dedup, unutma/bakım politikası | Kaydet-bul-düzelt-sil ve yeniden başlatmada kalıcılık |
| **10 — NotebookLM/Research** | Desteklenen belge entegrasyonu, kaynak kökeni ve izinler | Belgeli ve güvenli kaynak kullanımı; erişilemeyen yöntem destekleniyor denmez |
| **11 — Agent Orchestration** | Default/planner/consultant/local rolleri, danışman yalnız gerektiğinde | Basit ve karmaşık görevlerde doğru ajan/model seçimi |
| **12 — MCP/Skills/Hooks** | Mevcut Codex envanterini yönetme, çakışma/sürüm/izin | Kurulum/enable/disable ve rollback, mevcut ayarlar korunur |
| **13 — Projects & Docker Runtime** | Proje oluşturma, Docker-first aktif servis, yerel fallback, terminal/log | Örnek proje görev yürütme, container lifecycle ve izolasyon |
| **14 — Git/GitHub Automation** | OAuth/depo, branch, commit, backup dalı, senkronizasyon | Güvenli push/pull, değişiklik ve secrets koruması |
| **15 — Observability, Quotas & Cost** | Sağlık dashboard, token/istek/maliyet, otomasyon logları | Kullanıcıya doğru kullanım; belirsiz değerler UNKNOWN |
| **16 — Quality, Review & Test Automation** | Test seçimi, kod inceleme, güvenli hata düzeltme, regresyon | Etkilenen testler PASS; gereksiz tekrar yok |
| **16B — AI Prompt Orchestrator** | Codex varsayılan plan/prompt/yürütme, Ollama yerel iş, Mem0+Obsidian, danışman escalation | Görev dağıtımı/geri bildirim ve token tasarrufu ölçümleri |
| **17 — Backup, Restore & Recovery** | Kullanıcı/proje/hafıza/SQLite/Docker/konuşma kayıtlarını yedekle ve geri yükle | Gerçek izole restore testi; checksum, parça parça hata raporu |
| **18 — Security, Install & First Run** | Yetki, kod imzalama seçenekleri, ilk kurulum sihirbazı, prereq kontrolü | Temiz cihazda config, login ve hata toleransı |
| **19 — Maintenance & Release Engineering** | Sürüm, güncelleme, rollback, kaldırma, sağlık ve release otomasyonu | Güncelleme ve uninstall testleri; veri korunuyor |
| 20 - Windows Distribution & Final GitHub Delivery | NSIS EXE; clean install; public source after scrub; README and release hash | Installer acceptance PASS, public source audit PASS, release hash PASS |

**Bağımlılıklar:** 03→05/06; 04+05→07; 08→11/16B; 09→16B; 13→17; 18+19→20. Sprint 02–20 kapsamları mevcut gerçek sprint dosyaları incelenip uyarlanır; sayı yapay olarak öncelik kaydırmamalı.

### Her sprint için ortak DoD (Definition of Done)

- Kabul kriterleri önceden tanımlı ve ölçülebilir.
- Kod değişikliği ile test-only/probe ayrımı açık.
- İlgili derleme, hedefli test ve gerçek davranış doğrulaması.
- PASS/FAIL/BLOCKED/NOT TESTED; kanıt dosyası ve zaman damgası.
- Veri/izin/secret etkisi değerlendirildi; rollback noktası.
- `docs/progress.md`, görev belgesi ve gerekiyorsa HANDOFF güncellendi.
- Sonraki sprint yalnızca bağımlı kriterler karşılandığında otomatik başlar.

---

## 9. Windows installer ve ilk kullanım deneyimi

### 9.1 Paketleme

- Tauri 2 + NSIS ile **`Kardo-Setup-x64.exe`**; mümkünse MSI.
- Kullanıcı başka bilgisayarda `E:\Kardo` yolu veya yerel Python/pip kurulu olmadan çalıştırabilmeli.
- Python FastAPI backend'i uygun sidecar/distribution yöntemiyle paketle; backend lifecycle/health korunmalı.
- WebView2 varlık/sürüm kontrolü; resmî bootstrapper veya desteklenen kurulum akışı.
- Docker gibi harici büyük bileşenler için kullanıcıya KARDO içinde tespit ve resmi kurulum/bağlantı seçeneği.
- İmzalama sertifikası yoksa imzasız olduğu açıkça raporlanmalı; güvenlik kontrolleri atlatılmamalı.
- Doğrulama: Windows üzerinde temiz install, ilk açılış, gerçek Codex/OmniRoute görevi, kapanış, yeniden açılış, uninstall.
- SHA-256, boyut, sürüm ve tam dosya konumu belgelenmeli.

### 9.2 First-Run Setup Wizard

1. Sistem ve runtime kontrolü.
2. Codex bağlantısı/oturum.
3. OmniRoute kurulumu ve sağlık.
4. AI sağlayıcı API/OAuth bağlantıları.
5. Dört combo ve model eşleme.
6. Docker/yerel runtime.
7. Mem0/Obsidian/NotebookLM konfigürasyonu.
8. GitHub OAuth ve yedekleme.
9. Gizlilik, onay ve ücret bütçesi.
10. Gerçek bağlantı testleri; tamamlanamayan opsiyoneller daha sonra ayarlanabilir.

### 9.3 Bakım

Güncelleme kanalını ve checksum/imzalama doğrulamasını kullan; release öncesi snapshot al. Kaldırmada kullanıcı verisi otomatik silinmez; silme ayrı açık seçenektir.

---

## 10. Nihai GitHub deposu ve public kaynak yay?n?

**Required delivery:** After sprint and Windows installer acceptance, publish the Kardo source publicly only after removing API keys, credentials, user data, and local operational records. Batch commits at final delivery.

### Depo içeriği

```text
Kardo/
├─ README.md                    # Ürün tanıtımı ve gerçek ekran görüntüleri
├─ CHANGELOG.md                 # Sürüm kayıtları
├─ LICENSE                      # Hak sahipliği ve yayın koşullarına uygun
├─ .gitignore / .gitattributes
├─ apps/                        # Desktop + backend
├─ docs/                        # Mimari, kullanıcı, kurulum, güvenlik, backup
├─ scripts/                     # Build/package/maintenance
├─ tests/                       # Hedefli ve kabul testleri
└─ .github/workflows/           # Uygunsa güvenli build/release
```

README: ürün nedir, neden Codex üstünde, özellikler, gerçek ekran görüntüleri, gereksinimler, Setup kurulumu, ilk kurulum, Codex/OmniRoute, çoklu hesap/kota, danışman, hafıza, Docker/GitHub, yedek/geri yükle, mimari, geliştirme ve sınırlamalar.

**Release:** Publish the unsigned installer only with unsigned status and SHA-256. Publish source publicly only after reviewing tracked files, untracked files, and Git history for credentials, user databases, private memory, local logs, and machine-specific records.

### GitHub teslim kabulü

- Public source repository contains only audited source and documentation; no secrets or private user data.
- Kod ve dokümantasyon gerçek güncel sürümde.
- README kurulum talimatları kullanılarak tekrar edilebilir.
- Kurulum paketi Release'de ve hash eşleşiyor.
- Commit ID, tag ve Release URL nihai raporda.
- Gizli içerik ve kişisel veri aktarılmadı.

---

## 11. Test matrisi ve kritik güvenilirlik senaryoları

| Alan | Zorunlu senaryo | Kanıt |
|---|---|---|
| UI | Gerçek Tauri penceresi ve doğal kapanış | lifecycle trace, exit 0 |
| Backend | Auth/health, stdin shutdown, child processes | HTTP + PID tree |
| Codex | Task, tool, resume, cancel/retry | App Server event log |
| OmniRoute | Provider ekle/test et/senkronize et | Config readback + gerçek çağrı |
| Çoklu hesap | Ayrı hesap/proje kayıtları, aynı kota alanı tekilleştirme | Quota scope fixture |
| Failover | 429/401/5xx/timeout ve context checkpoint | İdempotent continuation |
| Bütçe | 0 USD ek API bütçesi ile ücretli çağrı engeli | Policy test |
| Hafıza | Proje izolasyonu, dedup, restore | DB/Obsidian/Mem0 fixture |
| Docker | Yalnız ilgili proje, volume koruma | Container health + restore |
| GitHub | Public source repository; audited contents and history, no secrets | API and remote check |
| Installer | Temiz sistemde kurulum, launch, uninstall | Setup test raporu |
| Güncelleme | Versiyon geçişi, kullanıcı verisini koruma | Upgrade/rollback testi |

### Önceden bilinen riskler

- Geçmiş WebView2 callback takılmasının kesin kök nedeni bilinmiyor; regresyon testlerinde izle.
- Windows AppControl/Code Integrity aygıt politikasına bağlı engeller farklı bilgisayarda tekrarlanabilir.
- ChatGPT hesabı ile OmniRoute combo adının Codex model alanına doğrudan geçirilmesi desteklenmeyebilir.
- OmniRoute provider OAuth/API adaptörleri ve gerçek kota görüntüleme sağlayıcıya göre farklıdır.
- Google Cloud Vertex Express ile tam Vertex partner modellerinin kimlik yetkileri farklıdır.
- Model geçişi gerçek iç oturum bağlamının birebir taşınması değil, görev checkpoint'inden güvenli devamdır.
- Başlangıç envanteri olmayan kesintiye uğramış rustup eşitlemesinin global etkisi bağımsız kanıtlanamadı.

---

## 12. Yetkilendirme ve yürütme çerçevesi

Latest user decision: continue technical work autonomously, batch commits at final delivery, and publish sanitized source publicly.

Uygulama yine de:

- Ücretli API tüketimini belirlenmiş bütçe içinde tutar (varsayılan yeni ücretli harcama 0).
- Secrets ve kullanıcı dosyalarını korur.
- Riskli sistem politikası atlatma yerine resmi imzalama/izin çözümünü kullanır.
- Veri silmeden önce yedek + bütünlük + rollback sağlar; geri döndürülemez kullanıcı verisi silme yapmaz.
- Mevcut başka repo/volume/hesapları değiştirmez.
- Kanıtsız sonuç üretmez; blokajı açık raporlar.

**CLI oturum sınırı:** Tek promptun tüm sprintleri kesintisiz tamamlaması garanti değildir. Her sprint/oturum sonunda checkpoint, karar günlüğü, test matrisi ve HANDOFF dosyası tut; kaldığı yerden idempotent devam edebilen yürütme oluştur.

---

## 13. Önerilen yerel belge ve kayıt düzeni

```text
E:\Kardo\
  AGENTS.md
  docs\
    architecture.md
    product-requirements.md
    master-plan.md
    progress.md
    decisions.md
    risks.md
    acceptance-matrix.md
    handoff.md
    integrations\
    installation\
    security\
  tasks\
    sprint-02.md ...
  apps\desktop\
  apps\backend\
  scripts\
  tests\
```

Belgelerin mevcut isim ve yollarını otomatik değiştirme; bunları yalnız **hedef mantıksal düzen** olarak değerlendir. Halihazırdaki AGENTS/progress/FOLLOWUP belgeleri ile uyumlu kal.

---

## 14. Immediate start actions

1. [x] Inspected the `E:\Kardo` workspace, `AGENTS.md`, `docs/progress.md`, sprint tasks, and Sprint 01/02-04 evidence. Did not rerun the successful GUI lifecycle test.
2. [x] Compared the canonical local sprint order with this document. Local Sprint 02 is Security/Authorization, while this plan proposes GUI for Sprint 02. Per the plan's own precedence rule, keep canonical `tasks/SPRINT-NN.md` order; track the GUI shell as open work.
3. [x] Existing branch `work/sprint-05-omniroute` and checkpoint commits `990d05a` / `449c277` preserve earlier work. Per the user's latest instruction, defer all further commits and batch them at final delivery; do not rewrite these existing checkpoints.
4. [~] Added and visually inspected the OmniRoute panel, wired through Tauri to the authenticated local backend. Real dev GUI smoke opened with backend Connected and closed naturally with exit 0; React production build passes. The broader GUI shell remains open.
5. [~] Added the loopback OmniRoute client, DPAPI credential flow, authenticated desktop/backend proxy, catalog and profile editing/resolution (`docs/omniroute-integration.md`). Multi-account/quota schema, provider management, and live credential/catalog validation remain open.
6. [x] Sprint 02-04 DoD/test records are in their task documents and `docs/progress.md`. Current decisions, verification results, and next steps are recorded in `docs/handoff.md`.
7. [ ] Clean Windows Setup test, SHA-256, public source repository after scrub, and Release remain final-stage work.
---

## 15. Nihai kabul şartları — proje ne zaman bitti sayılacak?

- [ ] Tüm mevcut kanonik sprintler kanıtlı COMPLETED.
- [ ] KARDO masaüstü gerçek Windows cihazında kurulur, açılır ve kapanır.
- [ ] Codex üzerinden gerçek bir yazılım görevi başarılı çalışır.
- [ ] Kullanıcı dış yapılandırma dosyasına gitmeden ayarları yönetir.
- [ ] OmniRoute bağlantı/test/model combo/senkronizasyonu uygulama içinden çalışır.
- [ ] Birden çok hesap kaydı, gerçek kota kapsamı ve maliyet kontrolü doğru uygulanır.
- [ ] Desteklenen fallback senaryosunda görev checkpoint'inden güvenli sürer.
- [ ] Hafıza, Docker, Git/GitHub ve backup/restore kabul testleri geçer.
- [ ] İlk kurulum, güncelleme ve kaldırma gerçek Windows'ta test edilir.
- [ ] `Kardo-Setup-x64.exe` gerçekten vardır; hash ve boyut doğrulanmıştır.
- [ ] Public Kardo source repository contains current source/docs and passes secret/privacy review.
- [ ] Tested unsigned setup package is published with unsigned status and matching hash.
- [ ] Gizli bilgi sızıntısı, kanıtsız PASS veya gizlenmiş BLOCKED yoktur.

**Son ürün tanımı:** KARDO, Codex tabanlı tek merkezli otonom yazılım mühendisliği masaüstü platformudur. Tamamlanma kanıtı yalnız “kod yazıldı” değil; **çalışan ürün + doğrulanmış kurulum paketi + özel GitHub kod deposu ve Release** üçlüsüdür.


## 16. Execution log - 2026-11-16

This section tracks the section 14 actions against local evidence; historical summary rows are not treated as current proof.

- Sprint 00: previously reported complete; GUI tests were not repeated in this session.
- Sprint 01: previous closure report states 10/10 PASS; original Wry callback root cause remains UNKNOWN. No repeat was needed.
- Sprint 02: `tasks/SPRINT-02.md` and `docs/progress.md` record COMPLETED; 16 backend tests reported.
- Sprint 03: `tasks/SPRINT-03.md` and `docs/progress.md` record COMPLETED; 22 backend tests reported.
- Sprint 04: protocol/session foundations COMPLETED; 25 tests reported. Authenticated live model turn NOT TESTED.
- Sprint 05: IN_PROGRESS. Added loopback health/catalog client, DPAPI-protected user credential storage, authenticated API and Tauri commands, and profile editing/resolution from verified catalog metadata. Full backend suite: 35 passed, 0 failed, 0 skipped; React/Vite build PASS; `cargo check --locked` PASS; Tauri dev GUI smoke PASS (backend connected, healthy local OmniRoute, natural close, runner exit 0). `cargo fmt --check` NOT RUN successfully because rustfmt is not installed. The live catalog returned 401 before a user credential was configured; no inference call was made. Multi-account/quota handling and owned-process lifecycle remain open.
- Plan conflict: this document suggests GUI as Sprint 02; canonical local Sprint 02 is security. Follow `AGENTS.md` and the local dependency order. GUI work remains open.
- Git: branch `work/sprint-05-omniroute`; existing local checkpoint commits `990d05a` and `449c277`. Further changes remain uncommitted until the final batch, per user instruction. No remote was contacted.
- No paid model call, global OmniRoute change, system policy change, intermediate commit after the final-batch instruction, Setup build, or GitHub publication was performed.

## 17. Sprint 14 execution - 2026-11-16

- Sprint 14 completed for the read-only desktop management interface. Added task detail/event-log and orchestration status views, executor/consultant role descriptions, fail-closed approval status, and view settings.
- Locale persistence was moved from WebView localStorage to an authenticated, validated `app_settings` SQLite endpoint using existing schema. In a real Tauri dev window, Turkish selection remained Turkish after app restart; preference was then restored to English.
- Checks: `npm run build` PASS; `cargo check --locked` PASS; project `.venv` backend full suite **83 passed, 0 failures**. An initial system-Python invocation failed to import test modules because global Python lacked `httpx`; it was not used for the passing result.
- Tauri window showed backend schema 11, OmniRoute healthy, Ollama healthy; accessibility tree exposed management navigation/panels. No task was created and no model inference was made.
- Not tested: real task log rendering with a persisted task, UI API-error rendering, keyboard-only operation, narrow-window layout, and interactive approval grants. Approval requests continue to fail closed; no desktop control grants execution.
- Sprint 15 is next by declared dependencies. Commits remain deferred for the final batch; no push or GitHub publication.

## 18. Sprint 15 integration research - 2026-11-16 (deferred; sprint not started)

- Official Google documentation identifies the supported integration as Gemini Notebook API (NotebookLM naming is transitioning). It is Early Access Public Preview; only personal Google Accounts are supported during preview. API keys are not accepted; OAuth is required. Read-only and read/write scopes are distinct.
- Official OAuth setup requires a user-selected Google Cloud project, API enablement, consent screen, and Desktop OAuth client. Google's OAuth guidance says clients cannot be created programmatically and desktop apps should use PKCE and an external system browser. The flow also requires a prior Gemini Notebook sign-in.
- No user credential, `gcloud` ADC login, global credential/config change, API enablement, browser OAuth, or remote API call was performed. No client code was written without a user-owned OAuth project/client configuration.
- Sprint 15 remains NOT STARTED because Sprint 13 and 14 are not closed. Live API/auth behavior is NOT TESTED. When eligible, its optional connector will need user-owned project/client setup. See `tasks/SPRINT-15.md`.

## 19. Sprint advancement gate (2026-11-16)

A later sprint must not start or be marked complete to absorb unresolved acceptance work from an earlier sprint. If any required criterion is missing, failed, unknown, or unverified, keep or reopen the sprint that owns it, complete the gap, run only the affected verification, and update its task, progress, plan, and handoff records before advancing. Record truly excluded scope or external prerequisites explicitly with the owner and dependent-sprint impact; never silently count them as complete.

Historical audit entry: task files `tasks/SPRINT-00.md` through `tasks/SPRINT-14.md` recorded their defined acceptance as complete; this was a document audit, not a fresh rerun of all historical checks. Its Sprint 16B state is superseded by the 2026-11-17 current audit below. Broader product limitations remain: authenticated live Codex execution/approval, live Mem0 or real user-vault use, elapsed real maintenance intervals, WSL workload availability, and Sprint 14's deliberately absent approval-grant UI.


## 2026-11-17 distribution decision (user-approved)

- The user authorizes publishing KARDO source publicly, provided API keys, tokens, credentials, and other important/private operational data are excluded. This supersedes private-only wording for the final source publication; retain the existing private GitHub repository until a sanitized public snapshot is ready.
- Do not expose the current local Git history or operational logs without auditing them. The existing GitHub `serhankoral/kardo` repository is private and empty; the local working tree has uncommitted work and no remote. No visibility change, commit, or push has occurred. Keep commits batched for final delivery.
- Superseded signing exploration: the user later explicitly deferred signing/certification and requested an unsigned EXE test first. Do not pursue MSIX/Store enrollment or signing in the active sprint.
- The earlier machine check predates the unsigned NSIS packaging work below and is not current packaging evidence.
- Sprint 16A is IN_PROGRESS on the unsigned Windows build path; Sprint 17 is BLOCKED until 16A acceptance evidence passes.


## 2026-11-17 signing decision update

- User explicitly deferred code signing/certification. First create and test an unsigned Windows installer; reconsider signing only if a real Windows security warning or block prevents the intended installation/distribution.
- Do not disable, bypass, or weaken SmartScreen, Smart App Control, Defender, or organizational policy. Record the actual default Windows behavior, including whether the user can proceed or the OS blocks execution.
- Microsoft Store/MSIX signing is no longer the active path; it remains a future option only if the unsigned Windows test demonstrates a concrete problem.
- Sprint 16A remains IN_PROGRESS for reproducible Windows build work without signing. Sprint 17 remains BLOCKED until 16A is accepted. No certificate, Store enrollment, or signed package work is authorized by this decision.

## Current plan gate audit - 2026-11-17

- Sprint 16B: IN_PROGRESS (reopened per latest user direction; prior evidence retained). Sprint 16A: IN_PROGRESS. Sprint 17: BLOCKED. Do not advance while any prerequisite criterion is UNKNOWN.
- Local frozen backend smoke, `cargo check --locked`, Tauri NSIS build, unsigned installer install/launch/natural shutdown/uninstall: PASS; exact evidence is in `tasks/SPRINT-16A-WINDOWS-BUILD-RUNNER.md` and `docs/progress.md`.
- Unsigned installer: `dist/Kardo-Setup-x64.exe`, 19,224,611 bytes, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, Authenticode `NotSigned`.
- Local source/artifact manifest now records a code-input tree hash, build recipe hashes, tool/lock versions, artifact hashes, and dirty-worktree status. Hosted CI has not run because commits remain deferred to the final batch; CI reproducibility is UNKNOWN.
- Real GUI/backend natural exit codes are 0 and no observed descendant remains. The app-specific data directory was newly created by this test, but a separate Windows user profile was not used. Browser-downloaded SmartScreen/Smart App Control behavior remains UNKNOWN.
- No code signing/certification, security-policy change, commit, push, or publication was performed.
- Workflow copy-integrity check now compares the NSIS source and staged installer SHA-256; local check PASS and manifest record matches. YAML parsing is UNKNOWN because `actionlint`, `yamllint`, and a YAML parser are unavailable locally. Hosted CI remains UNKNOWN: repository has no remote and commits are intentionally deferred to the final batch.
- A Codex global `legacy_notify` hook failure was diagnosed as a Windows command-line length failure when a large JSON notification payload is passed to the configured computer-use notification executable. It is outside KARDO source scope; global hooks/configuration were not changed. See the dated evidence in `docs/progress.md`.
- SmartScreen/AppControl remains UNKNOWN. Required test environment: disposable Windows 11 VM snapshot with default policies and a browser-downloaded HTTPS artifact; observe and cancel on warning/block without bypassing or changing controls.

## 2026-11-17 GitHub deletion and sprint gate update

- `gh repo view serhankoral/kardo` returned “Could not resolve to a Repository”; the user reports deletion. Do not recreate the repository before final delivery. Local HEAD remains `449c2775e5e1be4d6780654ab638db169ec1d646`; there is no remote; 95 worktree status entries are preserved; no history rewrite, commit, or push.
- Hosted CI/source-to-hosted artifact reproducibility is **BLOCKED**: the workflow must be pushed to a repository to run, while the final-batch commit/push policy is active. Creating an empty private repo without pushing a workflow would not produce CI evidence. Re-evaluate repository creation only at final delivery.
- Sprint 16A remains IN_PROGRESS; hosted CI is BLOCKED and browser-downloaded SmartScreen/MOTW remains UNKNOWN. Sprint 16B remains IN_PROGRESS as directed; its existing task-specific evidence is retained and re-audited below. Sprint 17 remains BLOCKED.
- New-session hook check: a separate ephemeral `codex exec` using the current config returned READY and exit 0. Its successful completion is evidence the new CLI process did not fail on the removed legacy notify hook; it does not change the old long-lived process state. Existing PID 4008 log entries still show `after_agent/legacy_notify` WinError 206 at 2026-11-17 13:47 UTC, after config removal at 13:38 UTC, proving that process retained the old loaded setting. Do not forcibly stop it. Other global hooks remain configured.
## 2026-11-17 authorized Private deployment and source audit

- User approved early creation and safe code transfer solely to unblock Hosted CI. `serhankoral/kardo` was recreated as **Private** and verified through GitHub CLI. `origin` is configured; no source has been pushed yet.
- Local branch `main` was created from existing HEAD `449c2775e5e1be4d6780654ab638db169ec1d646`; the prior work branch and all 95 prior status entries were preserved. No reset or history rewrite.
- Gitleaks 8.30.1 scanned all three reachable commits and the 622 Git-eligible working-tree files. Three historical matches are confined to mock/test redaction fixtures (including a short fake environment-key value and `approval.token` code reference); no real credentials were found. A token-shaped newly added fixture marker was replaced with `token=example-placeholder`; staged-diff scan then reported zero findings. `.gitignore` excludes `.tools`, build output, `dist`, credentials, logs and databases.
- Root README was corrected from stale Sprint 00 wording to describe current implemented foundations, open sprint status, unsigned local installer, no release, and build/security limitations.
- Targeted backend suites after test-fixture/schema updates: `test_ai_orchestrator.py` **14/14 PASS**; `test_codex_adapter.py` **6/6 PASS**. These changes do not alter production code.
- Next: commit the audited source on `main`, push to the verified Private origin, confirm remote SHA/visibility, and run the Windows unsigned workflow. Do not create a stable Release. SmartScreen/MOTW remains UNKNOWN pending safe isolated Windows VM evidence.
## Hosted CI correction in progress - 2026-11-17

First run 44107414091 failed only at Python setup because `3.12.14` is absent from the Windows 2025 runner manifest. Official manifest exposes stable Windows x64 `3.12.10`; workflow is corrected to pin that exact version. Retry must run after a regular CI fix commit/push. Until it passes, Sprint 16A hosted build/artifact acceptance remains FAIL; no later job ran in run 1.
## Hosted CI portability correction - 2026-11-17

Second hosted run 44107926309 reached backend tests after all setup passed, then found 2 test-only failures: expected Windows tempfile paths retained an 8.3 alias while `WorkspaceBoundary` correctly returned a canonical path. The two expectations now use the boundary's canonical root. Local `test_security.py` passed 11/11. Re-run Hosted CI before accepting; no production path-security behavior was weakened.
## Hosted CI manifest correction - 2026-11-17

- Run `44108834610` built the installer and passed signature/hash recording, but failed in manifest generation when the Python script called `powershell.exe`; artifact upload was skipped. Backend 120 tests, frozen backend smoke, frontend build, and Rust check passed.
- Manifest generation now reads a strict three-artifact Authenticode status record created by the existing `pwsh` workflow step; malformed/incomplete status data fails closed. Local execution against the existing binaries passed and reported all three as `NotSigned`.
- Next: stage-review and secret-scan the focused fix, commit/push under the user's explicit CI authorization, then inspect the next hosted run and verify its downloaded artifact against the manifest. Sprint 16A remains IN_PROGRESS until hosted integrity evidence and isolated Windows 11 SmartScreen/MOTW evidence exist; Sprint 16B remains IN_PROGRESS; Sprint 17 remains BLOCKED.

## Artifact source mapping follow-up - 2026-11-17

Hosted run 44112905907 passed and its downloaded installer hash/size matched the manifest and run commit, but the manifest reported a dirty worktree. A follow-up now computes source digest from tracked Git blobs at HEAD and records dirty paths. Verify this with a fresh hosted run before calling exact source mapping PASS; do not close Sprint 16A or start Sprint 17 meanwhile.

## Hosted CI/source fingerprint verified - 2026-11-17

Run 44117365174 passed and the downloaded installer's SHA-256/size matched its manifest. Manifest commit and Git-blob source digest matched local `ceb9da5` across 93 tracked source files. Two Tauri-generated schemas changed after build and are explicitly listed in manifest status; the fingerprint uses committed Git blobs. Sprint 16A CI/artifact criterion is PASS, but Sprint 16A stays IN_PROGRESS because SmartScreen/MOTW is UNKNOWN. Sprint 16B remains IN_PROGRESS and Sprint 17 BLOCKED.

## Sprint 17 installer verification update - 2026-11-17

Sprint 17 remains IN_PROGRESS. Release sidecar SHA-256 verification is implemented and targeted tests pass. Windows Sandbox upgrade, rollback, and uninstall outcomes preserved the test database and marker. A process snapshot observed the GUI and packaged backend processes; graceful app close left no matching process. Clean-profile installation, repair, backend process exit-code proof, current-package MOTW/security behavior, and SBOM/license inventory remain UNKNOWN. See `tasks/SPRINT-17.md` for the acceptance matrix and `docs/progress.md` for commands/results. Sprint 18 has not started.

Sprint 17 repair follow-up - 2026-11-17

Sprint 17 repair outcome is PASS: NSIS `/UPDATE` restored a temporarily isolated packaged sidecar, with database hash and marker retained. Installer exit code, clean-profile install, backend exit code, and current-package MOTW remain UNKNOWN; Sprint 17 stays IN_PROGRESS.

## 2026-11-17 Sprint 17 current evidence checkpoint

Sprint 16A and 16B remain COMPLETED; Sprint 17 IN_PROGRESS; Sprint 18 NOT STARTED. Latest task matrix is authoritative in `tasks/SPRINT-17.md`.

Current test-only 0.1.1 candidate passed clean Windows 11 Sandbox install, GUI/backend startup, normal window close, actual managed backend exit code 0 with stdin shutdown and `forced=false`, and final Kardo process absence. Installer identity/hash: `Kardo-test-0.1.1-jsonl.exe`, 19,238,742 bytes, SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`, source HEAD `c273ed9cb07ea0fb52e17f511ce3f3c87f59f742`, dirty source fingerprint `0dde50a007954eecae6148d46615b3a1555a825b7d1323f2014bb5cfb2a04c3b`. Evidence: `docs/evidence/sprint-17/sandbox-clean-20261117/`.

SBOM/license inventory and reproducibility PASS with five BOMs / 413 components / zero unknown license metadata; full license text bundle/legal review remains UNKNOWN. `cargo fmt --check` FAILS on pre-existing `src/lib.rs` formatting differences; new shutdown code has no rustfmt diff and `build.rs` check passes. Current test package HTTPS Edge/MOTW/SmartScreen/SAC test is BLOCKED/UNKNOWN; do not reuse prior 16A artifact results.

No commit/push/release. Preserve `dist/Kardo-Setup-x64.exe` hash `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`. All prior overwritten release outputs restored and hash-verified. Sprint 18 stays NOT STARTED until Sprint 17 mandatory criteria pass.

## Sprint 17 temporary artifact status - 2026-11-17

Private Actions artifact run `44171085929` passed hash/size validation and uploaded the exact existing test installer. Private temporary branch commit `757aacaaf9741c93d4bee3c6265bebcb585ec892` includes only the test package, identity manifest, and upload workflow; `main` remains unchanged. Host-side download hash matched.

Sandbox Edge is at GitHub signed-out 404 for the private artifact; user sign-in is required before Edge/MOTW/SAC acceptance can be completed. `cargo fmt --check` now PASS after formatting only `src/lib.rs` and `build.rs`. Sprint 17 stays IN_PROGRESS; Sprint 18 NOT STARTED. No production release or `dist` change.

## Current execution checkpoint - 2026-11-18

Sprint 16A and 16B are COMPLETED. Sprint 17 is COMPLETED after the required test-package Edge HTTPS/MOTW and default-security observation; see `tasks/SPRINT-17.md`. Sprint 18 is IN_PROGRESS; its online/offline, installed task/resume, memory persistence, user OAuth and real configured-provider acceptance remains incomplete as shown in `tasks/SPRINT-18.md`.

The private GitHub `main` branch is at `3e6d7e4faeaa2a269963885062b168ca0bb5f2d1`, matching `origin/main`; repository visibility was verified PRIVATE. No stable Release was created. SmartScreen-specific reputation UI and SAC Enforcement were not observed or claimed; the Sandbox was SAC Evaluation and showed a generic unsigned-publisher Windows Shell warning, which was canceled without bypass.

## Sprint 18 Hosted CI checkpoint - 2026-11-18

The latest authorized Private `main` build, run `44178302166`, passed backend, frozen-backend smoke, frontend, Rust, unsigned NSIS, manifest and artifact-upload steps on source HEAD `d946b9954e2940ab065365db31089319b0b836c9`. Artifact `14371807608` installer SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`, 19,785,632 bytes, NotSigned; host-side download matched the manifest. It is not a stable release and has no current Sandbox Edge/MOTW/installation result. Sprint 18 remains IN_PROGRESS. See `tasks/SPRINT-18.md` and `docs/evidence/sprint-18/`.

## Sprint 18 Sandbox artifact checkpoint - 2026-11-18

Run `44178302166` artifact `14371807608` was downloaded in the real Windows Sandbox Edge. ZIP SHA-256 `70AEB9CC0830941C182FCEA8E12CC4717710B4EA794416BCB04E6B5B87CEA3E9`, size 19,773,889, ZoneId=3; Windows Shell extracted EXE SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`, size 19,785,632, ZoneId=3, Authenticode `NotSigned`. Both match the manifest. Screenshot: `docs/evidence/sprint-18/sandbox-run-44178302166/guest-current-desktop.png` (SHA-256 `9F8E5B486F9ED130E8B2C214DC46B277BC0F17F22E945F9D31CA34F3418AC4D1`). User reported no warning during download. SAC state is Evaluation (`VerifiedAndReputablePolicyState=2`); SmartScreen registry policy is unset and no installer verdict has been observed.

The guest already has Kardo 0.1.1 and `%APPDATA%\\app.kardo.desktop\\kardo.sqlite3`; the current CI package is 0.1.0. The installer was not run to avoid an unplanned downgrade/data mutation. Attempting to start a second Windows Sandbox returned `CO_E_APPSINGLEUSE`; no second guest was created. Current package installation, GUI/backend lifecycle and data-retention evidence remain BLOCKED pending a safe fresh guest or a user-approved downgrade test. OAuth, live provider request, installed task/resume, and installed memory persistence remain unverified; no stable release is ready.

The user authorized closing that guest only after host evidence verification. The old Sandbox was stopped, the new guest `7e3ac488-faf5-43d9-8dce-87051cf064b2` started, and a read-only baseline confirmed Windows 11 Enterprise build 26100 with no Kardo install paths, data directories, uninstall entry, or process. The new guest baseline is PASS (`clean-initial-state.txt`). Computer-use windows and `wsb connect` showed only host terminal UI, so no repeated UI attempt will be made. The required manual step is to download run `44178302166` artifact `14371807608` using Edge inside the new Sandbox; then report completion so guest hashes/MOTW can be verified. Source/evidence: `tasks/SPRINT-18.md` and `docs/evidence/sprint-18/sandbox-run-44178302166/`.
### Sprint 18 update - OmniRoute management gap (2026-11-18)

Sprint 18 remains IN_PROGRESS. The clean Windows Sandbox has no OmniRoute runtime. Host OmniRoute 3.8.53 is healthy and reachable by KARDO's existing health adapter. KARDO Settings stores an inference API key only; upstream provider account CRUD/OAuth and automatic credential transfer are absent. This is separate from the Gemini Notebook OAuth connector. See `tasks/SPRINT-18.md` and `docs/omniroute-integration.md`; direct provider management, live user OAuth/provider validation, and installed-package acceptance remain open. Do not treat the host service check as a clean-package integration pass.

### Sprint 18 update - provider management implementation checkpoint (2026-11-18)

The previous gap note is historical and is superseded for API-key provider management: KARDO Settings/backend now implement a tested management-token and provider-account API surface for the six provider types in the UI. The host OmniRoute 3.8.53 health endpoint is healthy; unauthenticated `GET /api/providers` returns 401. Fixture tests and build checks pass. No live credential was used. The management credential requires admin scope and currently must be provisioned once in the OmniRoute panel. Provider OAuth, real authenticated account mutation/inference, provider-secret at-rest encryption verification, and clean install/start/stop of an owned OmniRoute runtime remain open. Sprint 18 stays IN_PROGRESS; Sprint 19 is NOT STARTED. See `tasks/SPRINT-18.md` and `docs/omniroute-integration.md`.

### Sprint 18 update - provider management implementation checkpoint (2026-11-18)

The preceding gap note is historical and is superseded for API-key provider management: KARDO Settings/backend now implement a tested management-token and provider-account API surface for the six provider types in the UI. The host OmniRoute 3.8.53 health endpoint is healthy; unauthenticated `GET /api/providers` returns 401. Fixture tests and build checks pass. No live credential was used. The management credential requires admin scope and currently must be provisioned once in the OmniRoute panel. Provider OAuth, real authenticated account mutation/inference, provider-secret at-rest encryption verification, and clean install/start/stop of an owned OmniRoute runtime remain open. Sprint 18 stays IN_PROGRESS; Sprint 19 is NOT STARTED. See `tasks/SPRINT-18.md` and `docs/omniroute-integration.md`.

### Sprint 18 Hosted build for provider-management commit - 2026-11-18

Commit `50459db247cca5609addd8bd943ae198e7d871ad` is pushed to Private `main`. Hosted Windows run [44320967017](https://github.com/serhankoral/kardo/actions/runs/44320967017) passed backend tests, frozen-backend smoke, frontend build, Rust check, NSIS installer, manifest, and artifact upload. Downloaded installer is 19,798,357 bytes, SHA-256 `51b20eae489c9f6cf66397e35cf9e3764827ab87d220bbf2750e103143eccd45`, NotSigned, matching the run manifest. Evidence: `docs/evidence/sprint-18/run-44320967017/`. It is a test artifact, not installed or released.

A current read-only OmniRoute `doctor --json` check exited 1 and reported the `STORAGE_ENCRYPTION_KEY` warning; no key value/details were displayed. Real provider keys remain blocked until encryption status and any existing credential migration are handled safely. This CI result does not provide a live provider, OAuth, clean OmniRoute runtime or final Sprint 18 acceptance. Sprint 18 remains IN_PROGRESS; Sprint 19 NOT STARTED.

### Sprint 18 OmniRoute acceptance status (2026-11-18)

KARDO now implements tested API-key provider management for six Settings entries through OmniRoute 3.8.53 management API calls. The Hosted Windows build for `50459db` passed. The clean-Sandbox OmniRoute runtime, provider-specific OAuth, panel-free token provisioning, authenticated live synchronization, and real provider request remain unmet or blocked. The host's read-only doctor check reported `STORAGE_ENCRYPTION_KEY`; do not enter real provider secrets until the target service's stored-secret encryption/migration is safe. Sprint 18 remains IN_PROGRESS and Sprint 19 NOT STARTED. The current evidence matrix and safe credential sequence are in `tasks/SPRINT-18.md`.

## Sprint 18 host remediation checkpoint - 2026-11-18

The live host OmniRoute 3.8.53 now has a persistent active-data-dir storage encryption key and loopback-only binding. Post-restart Doctor: encryption decrypt check PASS, database quick_check PASS, 7 OK / 45 warnings / 0 failures; health HTTP 200. All populated provider and API-key secret fields were confirmed encrypted after use of the local provider update API. The active `Test` gateway API key is `manage` scoped, not an `admin` Access Token. No inference was issued. This host checkpoint does not satisfy Kardo Settings live-write synchronization or clean Sandbox installation; Sprint 18 remains IN_PROGRESS and Sprint 19 NOT STARTED. See `tasks/SPRINT-18.md` and `docs/progress.md`.

## Sprint 18 live bridge and local inference checkpoint - 2026-11-18

The Kardo backend bridge now passes a real, reversible local Ollama account cycle (create, rename, health validation, model list, delete) with secrets redacted and final provider count restored. Test key rotation was exercised with a disposable fake-key account. A separate inference-only credential sent one local `ollama/qwen2.5:1.5b` request through Kardo's OmniRouteClient and received the expected response. Regression tests and desktop build pass. This does not verify the packaged desktop UI, clean Sandbox install, OAuth, installed task/resume/memory, or online/offline installer matrix; Sprint 18 remains IN_PROGRESS.

## Sprint 18 provider ownership safety and Sandbox handoff - 2026-11-18

Duplicate provider API keys are rejected before OmniRoute can upsert an existing account; unavailable mask metadata fails closed, and remote-ID collisions cannot delete existing managed accounts. Focused regressions pass. Current Windows Sandbox remains running but minimized, with no documented CUA activation method; current artifact guest download/install checks await visible guest access. OAuth, installed task/resume and memory, installer matrix, and final acceptance remain open.

Supporting memory, task and Codex adapter backend suites passed 22 tests; these do not replace packaged-app persistence verification. The user said they will restore Sandbox visibility and finish the current artifact download.

Installed OmniRoute GitHub device-code routes were audited but are not called by Kardo or reused as Kardo OAuth. The official Copilot SDK remains the documented integration candidate; Antigravity stays excluded.

## Sprint 18 current package/security checkpoint — 2026-11-18

The user confirmed the current unsigned CI artifact download; integrity and MOTW evidence is recorded in `docs/evidence/sprint-18/current-sandbox-artifact-20261118.md`. Install launch has not occurred. Official OmniRoute v3.8.53 package/license and install constraints are audited in `docs/omniroute-integration.md`; Kardo still lacks an owned pinned runtime and safe managed service lifecycle. Sprint 18 remains IN_PROGRESS with installed app acceptance and OmniRoute provisioning unresolved; Sprint 19 NOT STARTED.

## Sprint 18 OAuth status correction — 2026-11-18

Kardo Settings already contains Codex ChatGPT sign-in through the official Codex App Server flow, isolated from global Codex auth and using the OS keyring in Kardo's app-owned home. Fixture coverage and token redaction are present; live sign-in remains untested. GitHub Copilot's official SDK flow is still not integrated, and neither Codex sign-in nor the separate Gemini Notebook connector creates an OmniRoute upstream account. See `tasks/SPRINT-18.md` for the corrected acceptance matrix.

## Sprint 18 current-source package gate — 2026-11-18

The verified Sandbox installer is built from hosted commit `202b498`; local `main` is `05fe51b` with additional provider-bridge edits. The artifact hashes and MOTW pass for that CI run only. They do not satisfy package acceptance for the local source candidate. Rebuild/verify after settling and publishing the current source; do not close Sprint 18 based on the older package. The installer remains unlaunched.

## Sprint 18 local candidate build checkpoint — 2026-11-18

A local unsigned installer was built from current source into ignored `.tools/sprint18-current-candidate`, with the previous `dist/Kardo-Setup-x64.exe` preserved. The current frozen backend passed startup/health/isolation/shutdown smoke. The package is not hosted and has not been launched in Sandbox. Full current candidate acceptance remains open; see `docs/evidence/sprint-18/local-current-candidate-20261118.md`.

## Sprint 18 GitHub Copilot OAuth implementation checkpoint — 2026-11-18

Kardo Settings/backend now implement the official GitHub OAuth device flow with user-owned client ID configuration, an exact verification URL allowlist, server-side polling interval enforcement, separate DPAPI token storage, rotating refresh tokens, and GitHub identity checks. Three new fixture/API tests pass; frontend build and locked Rust check pass. Live authorization requires a user's OAuth App with Device Flow enabled and remains untested. Copilot SDK/runtime packaging and task/model execution are still open; no SDK inference was performed. See `tasks/SPRINT-18.md`.

## Sprint 18 current-source candidate rebuild — 2026-11-18

The local current-source installer was rebuilt after the OAuth changes in isolated `.tools/sprint18-copilot-oauth-candidate/`. A further token-expiry status correction required a second rebuild. Latest installer SHA-256 is `090E4F8A0408BB30FD09003AF023FA957B0BB8593F0143137F70E4BB3A17C6B6` (`NotSigned`), and `dist` remained unchanged. The user transferred the immediately preceding `C8CE…` candidate; the latest package still needs transfer and has not been launched. Clean-Sandbox UI/install acceptance remains open; see `docs/evidence/sprint-18/local-current-candidate-copilot-oauth-20261118.md`.

## Sprint 18 current-source Sandbox transfer — 2026-11-18

The user reports placing the latest local test candidate (expected SHA-256 `090e4f8a0408bb30fd09003af023fa957b0bb8593f0143137f70e4bb3a17c6b6`) on the Sandbox desktop. The guest UI remains unreadable through CUA; guest identity and security state are UNKNOWN, and no launch/install occurred. GitHub Copilot OAuth device-flow UI/backend has fixture coverage, but live authorization and SDK runtime/task execution are not complete. Sprint 18 stays IN_PROGRESS; Sprint 19 NOT STARTED. See `tasks/SPRINT-18.md` and the current candidate evidence.
### Copilot SDK probe update — 2026-11-18

The current source now includes an opt-in, tool-free connectivity probe backed by `github-copilot-sdk==1.0.34`, using only the token from Kardo's own GitHub OAuth connection. Its fixture/API tests are included in the 133-test backend pass. This does not execute Kardo tasks through Copilot and has no live OAuth/request proof. New isolated unsigned candidate SHA-256 `C9EDB080A1DE6728CF0BE48000838E4983E5DFA867FBB3877862A4D0289DFB0F`; it was built after the user's separate candidate hit Sandbox Application Control and has not been transferred or launched. Do not use it to retry the same policy gate. Sprint 18 remains IN_PROGRESS; see `tasks/SPRINT-18.md` and `docs/evidence/sprint-18/copilot-sdk-candidate-20261118.md`.

### Windows installer prerequisite audit — 2026-11-18

Source inspection of Tauri's generated NSIS script (`apps/desktop/src-tauri/target/release/nsis/x64/installer.nsi`) confirms `INSTALLWEBVIEW2MODE="downloadBootstrapper"`. If the WebView2 Runtime registry entry is absent, the installer fetches Microsoft's bootstrapper and aborts on download failure. The pinned local Tauri CLI schema describes `offlineInstaller` as embedding the Evergreen standalone runtime (about 127 MB extra) and requiring no network; Windows 11 normally includes WebView2, but this guest's baseline runtime registration was not captured. Tauri's official installer docs corroborate these modes: https://v2.tauri.app/distribute/windows-installer/ and Microsoft's distribution guidance: https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution.

This is static prerequisite evidence only. No offline install, missing-runtime path, or installer run for the current source candidate has been performed. The online/offline matrix remains UNKNOWN; the default package is not self-contained for offline installation if WebView2 is absent. Copilot SDK's first live probe also requires network to stage its pinned official runtime.


Sprint 18's online/offline installer cases are specified in `docs/evidence/sprint-18/windows-install-matrix-plan-20261118.md`. Source inspection establishes expected branches, while all current-candidate installation cases remain untested because the Sandbox blocked the unsigned package. Do not advance Sprint 19.

### Current candidate uninstall-data source audit — 2026-11-18

The current generated NSIS script preserves `%APPDATA%\app.kardo.desktop` and `%LOCALAPPDATA%\app.kardo.desktop` during normal uninstall and upgrades. It offers an explicit “Delete app data” checkbox; the checkbox is created without the checked bit, its state is read on confirmation, and recursive app-data removal runs only when selected outside update mode. Tauri passes the app data path to the backend, and Copilot OAuth/SDK files live under that same data tree. This supports the default-preservation contract at source level; current-candidate runtime uninstall/data-retention remains untested. See `docs/evidence/sprint-18/current-uninstall-data-audit-20261118.md`.

## Current SDK candidate Sandbox transfer — 2026-11-18

The user reports copying `.tools/sprint18-copilot-sdk-candidate/Kardo-Setup-x64.exe` (expected host SHA-256 `C9EDB080A1DE6728CF0BE48000838E4983E5DFA867FBB3877862A4D0289DFB0F`) to the Windows Sandbox desktop. The user confirmed this is the same Sandbox that blocked the earlier unsigned installer. CUA still exposes only the Windows Sandbox host window, not the guest desktop, so the guest file/hash/policy state is unverified. The user has not reported launching the new file. Do not retry this candidate in the same Sandbox or alter security policy. Resume only with a different policy-approved clean VM or a trusted signed artifact.

### Upstream OmniRoute release recheck — 2026-11-18

The official OmniRoute Releases page now lists v3.8.54 as the latest release, published 2026-11-17; the host remains on 3.8.53 and all live bridge/security evidence is for 3.8.53. No host upgrade or clean-Sandbox install was performed. For an app-owned runtime, do not silently switch the tested 3.8.53 pin to 3.8.54: audit the exact 3.8.54 Windows artifact, license/runtime closure, migrations, management API compatibility, and lifecycle first. Existing v3.8.53 licensing/install-script notes do not automatically transfer to 3.8.54. Source: https://github.com/cheaper-inference/OmniRoute/releases .

## User-requested fresh Sandbox — CUA control unavailable — 2026-11-18

The user asked me in Turkish to open a new Windows Sandbox, then they would copy the candidate. I attempted via the documented CUA app controls. `getState()` lists the Windows Sandbox host window, but `getApp({windowId:4849830})` reports accessibility unavailable; its screenshot returned the Codex window rather than a verifiable guest. `computer.launch_app` with the Windows Sandbox app ID was rejected as not launchable, and using `C:\Windows\System32\WindowsSandbox.exe` returned “launched app did not expose a targetable window.” I did not close the existing guest or run any candidate. No policy/settings were changed. The guest copy remains unverified; the host candidate remains at `.tools/sprint18-copilot-sdk-candidate/Kardo-Setup-x64.exe` SHA-256 `C9EDB080A1DE6728CF0BE48000838E4983E5DFA867FBB3877862A4D0289DFB0F`.

Next step: the user must open a fresh Sandbox from Windows Start (`Start` → search `Windows Sandbox` → open). If the prior Sandbox is open, closing it discards its guest-only contents (the host candidate/evidence remain); then open Windows Sandbox again. A new Sandbox uses the same host policy, so the unsigned candidate may still be blocked. Stop at any Application Control/security message; do not weaken policy. Current-source install/UI acceptance remains blocked/unverified.


## Sprint 18 revalidation update — 2026-11-19

Sprint 18 remains IN_PROGRESS. Developer-host OmniRoute 3.8.53 health is PASS and its active storage key/data ACL/decryption check is PASS; the apparent STORAGE_ENCRYPTION_KEY warning is an ignored package .env value overridden by the user-data .omniroute\.env. The clean-Sandbox OmniRoute 3.8.54 desktop processes start but the expected guest API port refuses connections; release file hash is not locally verified. No management/API/provider credential was entered. Codex connection and SQLite persistence remain proven only within Kardo; task resume, Mem0/Obsidian runtime, provider OAuth/cloud inference, install matrix, upgrade/uninstall retention, and final release acceptance remain open. Sprint 19 stays NOT STARTED. Full evidence: docs/evidence/sprint-18/revalidation-2026-11-19-omniroute-host-and-sandbox.md.



### OmniRoute desktop-window follow-up — 2026-11-19

After the initial local-port refusal, the OmniRoute title window appeared in Sandbox with a blank black WebView; waiting and Ctrl+R did not make the dashboard usable. The three background processes are not evidence of a healthy service. Guest port 20128 remains unverified/unavailable; do not mark the install/connectivity criterion PASS. Full evidence: `docs/evidence/sprint-18/revalidation-2026-11-19-omniroute-host-and-sandbox.md`.

## Revalidation after user-installed OmniRoute — 2026-11-19

The currently visible Sandbox OmniRoute v3.8.54 dashboard is usable. A guest-browser GET to `http://127.0.0.1:20128/api/monitoring/health` returned `{"status":"healthy","setupComplete":true}`. This supersedes the earlier guest connection refusal for the currently running instance. The file hash of the installed desktop executable was not verified, so artifact identity remains UNKNOWN.

Kardo's visible Settings page still showed OmniRoute `Unavailable` after pressing `Check service`, with the message “OmniRoute health could not be read. Check that its local service is running.” The same Kardo window showed v0.1.1, while the current project source declares v0.1.3. This version discrepancy and the Kardo health failure remain unresolved; the healthy browser response alone does not prove Kardo can connect. No credentials or tokens were entered or created, and no provider mutation/inference or policy change occurred.

Sprint 18 remains IN_PROGRESS; Sprint 19 NOT STARTED. Next: verify the exact installed Kardo build/backend and diagnose why its OmniRoute health call fails despite the guest health endpoint being healthy. Before any provider-secret setup, verify encryption on that exact guest instance. Do not copy developer-host keys into the Sandbox. Evidence is this UI observation plus the health JSON shown in the guest browser; no screenshot artifact was saved.

## Kardo OmniRoute diagnostic build prepared — 2026-11-19

The older Kardo window that showed v0.1.1 was closed. The Sandbox Start menu opened the installed v0.1.3 app; its local backend reported `Connected · database schema 14` and Codex remained `connected · chatgpt`. With that correct app open, the guest OmniRoute browser health endpoint still returned healthy, but Kardo's Check service continued to show the generic health-read error.

Source inspection found `checkOmniRoute` grouped the health, management-status, and provider-list calls in one catch, clearing successful health state if a later call failed. `apps/desktop/src/App.tsx` now handles those stages separately with non-secret messages. `npm run build` passed. No provider credential, management token, or API key was created or entered.

A new local test installer was built and staged at `work/sandbox-sdk-test/Kardo-Setup-0.1.3-omniroute-diagnostic.exe`, size 134,793,027 bytes, SHA-256 `6BB79530E3422CCFA6904B51F755A87262C4B8D4C5130B85589A36968CCC1FF6`, Authenticode `NotSigned`. The compiled bundle contains the new diagnostic message. Tauri emitted a non-fatal warning that it could not add the bundle type because `__TAURI_BUNDLE_TYPE` was absent; it warns updater-plugin updates may not work for this package. The installer has NOT been run. Its action-time confirmation is pending. Stop if any security/Application Control warning appears.

Sprint 18 remains IN_PROGRESS; Sprint 19 NOT STARTED. After approval and install, rerun Check service and use the now-separated message to identify whether health, management status, or provider listing is failing. This test build does not configure any credentials and does not prove provider inference.
