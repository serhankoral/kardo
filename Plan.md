# KARDO — Beyin Yapısı 1–5 Birleşik Özet ve Nihai Ana Proje Planı

**Sürüm:** 1.0 (plan belgesi)  
**Hazırlanma tarihi:** 16 Kasım 2026  
**Proje:** KARDO  
**Çalışma dizini:** `E:\Kardo`  
**Hedef ürün:** Codex tabanlı, tek arayüzden yönetilen, çok sağlayıcılı ve kalıcı hafızalı Windows AI Software Engineering Platform; doğrulanmış `Kardo-Setup-x64.exe` ve **Private** GitHub depo/Release teslimi.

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
| Sprint 05 | IN_PROGRESS | Loopback adapter implemented; live catalog returned 401; see `tasks/SPRINT-05.md` |
| Wry eski callback takılmasının kök nedeni | UNKNOWN | Son denemede tekrar oluşmadı |
| Backend kapanışı | PASS | `shutdown`, `forced=false`, exit 0; süreç ağacı son probe'da doğrulandı |
| Kurulum EXE / tüm sonraki sprintler | Henüz teslim edildiğine dair kanıt yok | Plan/hedef |
| Nihai GitHub Private depo ve Release | Henüz oluşturulduğuna dair kanıt yok | Plan/hedef |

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
| **20 — Windows Distribution & Final GitHub Delivery** | NSIS EXE, varsa MSI; smoke/clean install; özel GitHub repo, README, Release, SHA-256 | Setup kurulum PASS, görev PASS, repo Private, Release ve hash PASS |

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

## 10. Nihai Private GitHub deposu

**Zorunlu teslim:** Tüm sprintler ve kurulum doğrulandığında `Kardo` adlı (veya var olan doğru) **Private** repo. İkinci depo gereksiz açılmamalı.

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

**Release:** `Kardo-Setup-x64.exe`, varsa MSI, sürüm notları, SHA-256. `v1.0.0` yalnız gerçekten kararlıysa. Repo görünürlüğü PRIVATE olarak doğrulanır. API anahtarı, OAuth token, `.env`, kullanıcı DB'si, Mem0/Obsidian özel hafızaları, Docker volumes ve kişisel sohbetler **yüklenmez**. Sadece `.gitignore` yeterli değildir; geçmiş ve staged commit'ler de secrets taramasından geçer.

### GitHub teslim kabulü

- Private repo mevcut ve doğru hesaba bağlı.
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
| GitHub | Private repo/branch/release ve secrets engeli | API ve remote check |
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

Kullanıcının en güncel talebi: Sprint 02'den itibaren **rutin** planlama, kodlama, test, yerel commit, doğrulama, paketleme ve kullanıcı tarafından açıkça istenmiş **nihai Private GitHub depo/Release** işlerini ara onay beklemeden yürütmek. Bu, ilk sprint kapısı kuralını değiştirir.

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
3. [x] Created branch `work/sprint-05-omniroute` and local checkpoint `990d05a`. Reviewed the 81-file staged set; scanned 569 included text files with local secret-pattern checks. The only match was the synthetic test credential in `apps/backend/tests/test_omniroute.py`; no value was logged by the scanner.
4. [ ] The GUI and central Settings shell are not yet verified with real backend integration. Schedule this in the appropriate dependency-ordered sprint; do not count a static mock as done.
5. [~] Added a read-only loopback OmniRoute API contract and catalog/profile validation (`docs/omniroute-integration.md`). Multi-account/quota schema, secure credential store, and desktop Configuration Manager integration remain open.
6. [~] Sprint 02-04 DoD and test results are recorded in task documents and `docs/progress.md`. Sprint 05 evidence and open gates are recorded; HANDOFF is still open.
7. [ ] Clean Windows Setup test, SHA-256, Private repository, and Release remain final-stage work.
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
- [ ] `Kardo` GitHub deposu **Private** ve kaynak/README/güncel belgeler içermektedir.
- [ ] Setup paketi Private GitHub Release'de yayımlanır ve hash eşleşir.
- [ ] Gizli bilgi sızıntısı, kanıtsız PASS veya gizlenmiş BLOCKED yoktur.

**Son ürün tanımı:** KARDO, Codex tabanlı tek merkezli otonom yazılım mühendisliği masaüstü platformudur. Tamamlanma kanıtı yalnız “kod yazıldı” değil; **çalışan ürün + doğrulanmış kurulum paketi + özel GitHub kod deposu ve Release** üçlüsüdür.


## 16. Execution log - 2026-11-16

This section tracks the section 14 actions against local evidence; historical summary rows are not treated as current proof.

- Sprint 00: previously reported complete; GUI tests were not repeated in this session.
- Sprint 01: previous closure report states 10/10 PASS; original Wry callback root cause remains UNKNOWN. No repeat was needed.
- Sprint 02: `tasks/SPRINT-02.md` and `docs/progress.md` record COMPLETED; 16 backend tests reported.
- Sprint 03: `tasks/SPRINT-03.md` and `docs/progress.md` record COMPLETED; 22 backend tests reported.
- Sprint 04: protocol/session foundations COMPLETED; 25 tests reported. Authenticated live model turn NOT TESTED.
- Sprint 05: IN_PROGRESS. Added loopback-only health/catalog client and profile selection. Six targeted tests passed; full backend suite: 31 passed, 0 failed, 0 skipped. Local OmniRoute health reported 3.8.53; catalog returned 401. Existing global encryption-key warning was not changed. Live model catalog/route and process-ownership management remain open.
- Plan conflict: this document suggests GUI as Sprint 02; canonical local Sprint 02 is security. Follow `AGENTS.md` and the local dependency order. GUI work remains open.
- Git checkpoint: branch `work/sprint-05-omniroute`, commit `990d05a`; no remote was configured or contacted.
- No paid model call, global OmniRoute change, system policy change, Git commit/push, Setup build, or GitHub publication was performed.
