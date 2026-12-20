# Django Stock Application

[![Django CI](https://github.com/cavusogluercument/djangostockapplication/actions/workflows/tests.yml/badge.svg)](https://github.com/cavusogluercument/djangostockapplication/actions/workflows/tests.yml)

Django REST Framework ile geliştirilmiş, ürün envanteri, tedarikçi alışları ve satış hareketlerini yöneten REST API projesi.

**Proje durumu:** REST API, stok hareketleri, JWT kimlik doğrulama, dashboard özeti, CSV stok raporu, Docker/PostgreSQL yapılandırması, otomatik testler ve GitHub Actions CI mevcuttur.

## İçindekiler
- [Özellikler](#özellikler)
- [Teknoloji yığını](#teknoloji-yığını)
- [Kurulum](#kurulum)
- [Web yönetim paneli](#web-yönetim-paneli)
- [Kimlik doğrulama ve yetkilendirme](#kimlik-doğrulama-ve-yetkilendirme)
- [Dashboard özeti](#dashboard-özeti)
- [CSV stok raporu](#csv-stok-raporu)
- [Satış analiz raporu](#satış-analiz-raporu)
- [API kaynakları](#api-kaynakları)
- [Örnek istekler](#örnek-istekler)
- [Stok iş kuralları](#stok-iş-kuralları)
- [Testler](#testler)
- [Docker ile çalıştırma](#docker-ile-çalıştırma)
- [Üretime hazırlık](#üretime-hazırlık)

## Özellikler

- **Kategori yönetimi:** kategori CRUD, ürün listesi, kategori başına ürün adedi ve toplam stok.
- **Marka ve firma yönetimi:** görsel alanları, iletişim bilgileri ve arama.
- **Ürün yönetimi:** kategori/marka ilişkileri; stok alanı API'de salt okunur.
- **Alış yönetimi:** firma ve ürün bazında alış kaydı, otomatik toplam tutar ve stok artırımı.
- **Satış yönetimi:** satış kaydı, stok kontrolü ve stok azaltımı.
- **Güvenli stok hareketleri:** oluşturma, güncelleme ve silme sırasında önceki hareketlerin etkisi geri alınır; işlemler veritabanı transaction'ları içinde yürütülür.
- **API özellikleri:** arama, filtreleme, sıralama ve sayfalama.
- **JWT kimlik doğrulama:** access/refresh token alma ve yenileme endpoint'leri.
- **Dashboard API:** toplam stok, ürün/kategori/marka/firma sayıları, alış-satış toplamları ve düşük stok uyarıları.
- **Satış analizleri:** tarih aralığına göre ciro, satılan adet, işlem sayısı, günlük satış ve en çok gelir getiren ürünler.
- **Web yönetim paneli:** JWT girişli, mobil uyumlu dashboard; kategori/marka/tedarikçi ve ürün oluşturma; ürün düzenleme/silme; alış/satış kaydı; son stok hareketleri, düşük stok uyarıları, satış grafiği ve CSV indirme.
- **Yönetim ve kalite:** Django Admin, migration dosyaları, otomatik testler ve GitHub Actions.

## Teknoloji yığını

| Teknoloji | Kullanım |
|---|---|
| Python | Uygulama dili |
| Django 5.x | Web framework |
| Django REST Framework | REST API |
| django-filter | Alan bazlı filtreleme |
| SQLite | Varsayılan yerel geliştirme veritabanı |
| PostgreSQL | Docker Compose ve üretim veritabanı seçeneği |
| Docker Compose | Uygulama ve veritabanını birlikte çalıştırma |
| Pillow | Yüklenen görseller |
| GitHub Actions | Sürekli entegrasyon ve test |

## Kurulum

**Gereksinimler:** Python 3.10 veya üzeri ve pip.

### Windows (PowerShell)

```powershell
git clone https://github.com/cavusogluercument/djangostockapplication.git
cd djangostockapplication

py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

PowerShell sanal ortam etkinleştirmesine izin vermiyorsa yalnızca mevcut terminal oturumu için şu komutu çalıştırabilirsiniz:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

### macOS / Linux

```bash
git clone https://github.com/cavusogluercument/djangostockapplication.git
cd djangostockapplication

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Uygulama adresleri:

- API kökü: http://127.0.0.1:8000/api/
- Django Admin: http://127.0.0.1:8000/admin/
- DRF oturum açma: http://127.0.0.1:8000/api-auth/login/

## Web yönetim paneli

Uygulamayı çalıştırdıktan sonra `http://127.0.0.1:8000/dashboard/` adresini açın. Django kullanıcı adı ve şifrenizle JWT üzerinden giriş yapın. Panel; stok ve ürün özetlerini, düşük stok uyarılarını, tarih aralığına göre satış grafiğini ve ürün listesini gösterir. Ürün araması ve CSV stok raporu indirme panelden kullanılabilir. Arayüz mobil ekranlara uyumludur.

## Kimlik doğrulama ve yetkilendirme

API okuma endpoint'leri herkese açıktır. Yazma işlemleri kullanıcı gruplarıyla sınırlandırılmıştır. Yönetici (staff/superuser) tüm işlemleri yapabilir.

| Django grubu | Kategori / marka / tedarikçi | Ürün | Alış | Satış |
|---|---:|---:|---:|---:|
| `InventoryManager` | Tam yetki | Tam yetki | Tam yetki | Tam yetki |
| `WarehouseStaff` | Okuma | Yazma | Yazma | Okuma |
| `SalesStaff` | Okuma | Okuma | Okuma | Yazma |
| Diğer kullanıcılar | Okuma | Okuma | Okuma | Okuma |

Grup ve kullanıcı eşleştirmesini Django Admin üzerinden **Authentication and Authorization → Groups** bölümünden yapabilirsiniz. Grup adları büyük/küçük harfe duyarlıdır ve yukarıdaki şekilde oluşturulmalıdır.

Yeni grupları komut satırından oluşturmak için:

```bash
python manage.py shell -c "from django.contrib.auth.models import Group; [Group.objects.get_or_create(name=n) for n in ['InventoryManager','WarehouseStaff','SalesStaff']]"
```

JWT, Session ve Basic Authentication etkin durumdadır. API istemcileri için önerilen yöntem JWT'dir. Token almak için:

```http
POST /api/token/
Content-Type: application/json
```

```json
{"username":"your-username","password":"your-password"}
```

Yanıttaki `access` token'ını isteklerde kullanın:

```http
Authorization: Bearer <access-token>
```

Access token süresi dolduğunda `POST /api/token/refresh/` adresine `{"refresh":"<refresh-token>"}` göndererek yenileyin. Tarayıcıda DRF oturum açma sayfası da kullanılabilir. Basic Authentication yalnızca HTTPS üzerinden kullanılmalıdır.

## Dashboard özeti

`GET /api/dashboard/summary/` endpoint'i yalnızca kimliği doğrulanmış kullanıcılara açıktır. Toplam ürün ve stok miktarı, kategori/marka/firma sayıları, alış ve satış kayıt sayıları, parasal toplamlar ve stok eşiği 5 veya altında olan ürünlerin ilk 10 kaydını döndürür. Bu endpoint yönetim paneli grafiklerine veri sağlamak için tasarlanmıştır.

Örnek yanıt alanları:

```json
{
  "total_products": 42,
  "total_stock": 380,
  "total_categories": 6,
  "total_brands": 8,
  "total_firms": 4,
  "purchase_count": 31,
  "sale_count": 19,
  "purchase_total": "12500.00",
  "sales_total": "17300.00",
  "low_stock_threshold": 5,
  "low_stock_count": 3,
  "low_stock_products": []
}
```

Sayılar örnek amaçlıdır; gerçek yanıt veritabanındaki kayıtlara göre oluşturulur.

## CSV stok raporu

`GET /api/reports/stock.csv/` endpoint'i kimliği doğrulanmış kullanıcılara güncel stok listesini Excel ile uyumlu UTF-8 BOM kodlamalı CSV dosyası olarak indirir. Dosya ürün adı, kategori, marka ve stok miktarını içerir.

JWT ile çağırma örneği:

```http
GET /api/reports/stock.csv/
Authorization: Bearer <access-token>
```

## Satış analiz raporu

`GET /api/reports/sales/analytics/` endpoint'i JWT veya oturum açmış kullanıcı gerektirir. Toplam ciro, satılan adet, satış işlem sayısı, ortalama işlem tutarı, günlük satış özeti ve ciroya göre ilk 10 ürünü döndürür.

İsteğe bağlı tarih filtreleri `start_date` ve `end_date` biçimi `YYYY-MM-DD` olacak şekilde verilir:

```http
GET /api/reports/sales/analytics/?start_date=2026-12-01&end_date=2026-12-31
Authorization: Bearer <access-token>
```

Başlangıç tarihi bitiş tarihinden sonra olamaz. Filtre verilmezse tüm satış kayıtları analiz edilir.

## API kaynakları

Tüm kaynaklar için listeleme, detay görüntüleme, oluşturma, güncelleme ve silme uç noktaları router tarafından sağlanır. Yazma işlemleri için giriş yapılmış olmalıdır.

| Kaynak | Endpoint | Arama parametresi | Filtre parametreleri |
|---|---|---|---|
| Kategoriler | `/api/categories/` | `search` (name) | `name` |
| Markalar | `/api/brands/` | `search` (name) | `name` |
| Firmalar | `/api/firms/` | `search` (name) | `name` |
| Ürünler | `/api/products/` | `search` (name) | `category`, `brand` |
| Alışlar | `/api/purchases/` | `search` (firm name) | `firm`, `product` |
| Satışlar | `/api/sales/` | `search` (brand name) | `product`, `product__brand` |

### Sık kullanılan sorgular

```text
GET /api/categories/?search=elektronik
GET /api/products/?search=telefon
GET /api/products/?category=2&brand=1
GET /api/purchases/?search=toptanci
GET /api/purchases/?firm=1&product=3
GET /api/sales/?search=acme
GET /api/sales/?product__brand=1&product=3
```

Liste endpoint'leri sayfalıdır. Varsayılan sayfa boyutu 20 kayıttır:

```text
GET /api/products/?page=2
```

Sıralama için ilgili kaynakta tanımlı alanlar `ordering` parametresiyle kullanılabilir:

```text
GET /api/products/?ordering=-created
GET /api/products/?ordering=name
```

Kategori liste yanıtında kategoriye bağlı ürünler de yer alır. Kategori nesnesi ayrıca `total_products` ve `total_stock` alanlarını döndürür.

## Örnek istekler

Önce kategori ve marka oluşturup dönen ID değerleriyle ürün kaydı oluşturun.

### Ürün oluşturma

```http
POST /api/products/
Content-Type: application/json
```

```json
{
  "name": "Kablosuz Klavye",
  "category": 1,
  "brand": 1
}
```

> `stock` alanı gönderilse bile API tarafından yazılmaz. Başlangıç stoğu alış hareketiyle oluşturulmalıdır.

### Alış oluşturma

```http
POST /api/purchases/
Content-Type: application/json
```

```json
{
  "firm": 1,
  "product": 1,
  "quantity": 10,
  "price": "250.00",
  "note": "İlk tedarik"
}
```

Başarılı alış işlemi ürün stoğunu 10 artırır. `user`, `price_total`, ürün kategorisi ve markası sunucu tarafından belirlenir.

### Satış oluşturma

```http
POST /api/sales/
Content-Type: application/json
```

```json
{
  "product": 1,
  "quantity": 2,
  "price": "325.00",
  "note": "Mağaza satışı"
}
```

Başarılı satış stoğu 2 azaltır. Mevcut stok satış miktarından azsa API `400 Bad Request` yanıtı verir ve satış kaydı oluşturmaz.

## Stok iş kuralları

Stok miktarı, ürün tablosunda tutulan güncel değerdir. Bu değer doğrudan ürün CRUD endpoint'i üzerinden değiştirilemez.

| İşlem | Stok etkisi |
|---|---:|
| Alış oluşturma | Alış miktarı kadar artar |
| Alış miktarını/ürününü güncelleme | Eski alış etkisi geri alınır, yeni alış uygulanır |
| Alış silme | Alış miktarı kadar azalır; negatif stok doğuracaksa silme reddedilir |
| Satış oluşturma | Satış miktarı kadar azalır |
| Satış miktarını/ürününü güncelleme | Eski satış etkisi geri alınır, yeni satış uygulanır |
| Satış silme | Satılan miktar stoğa geri eklenir |

`price_total = quantity × price` hesabı sunucu tarafında yapılır. İstemciden gelen `price_total` ve `user` değerleri esas alınmaz.

Alış ve satış güncellemelerinde ilgili ürün satırları kilitlenerek işlem transaction içinde yürütülür. Bu yaklaşım eşzamanlı stok hareketlerinde tutarsızlık riskini azaltır.

## Testler

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

GitHub Actions, `main` dalına gönderilen her push ve pull request için bu kontrolleri otomatik çalıştırır. Sonuçlar [Actions sekmesinden](https://github.com/cavusogluercument/djangostockapplication/actions) izlenebilir.

## Proje yapısı

```text
djangostockapplication/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── inventory/
│   ├── migrations/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   └── tests.py
├── .github/workflows/tests.yml
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .env.example
├── .gitignore
├── manage.py
└── requirements.txt
```

## Docker ile çalıştırma

Docker Desktop (Windows/macOS) veya Docker Engine + Compose eklentisi gerekir.

1. Depoyu klonlayın ve proje dizinine girin.
2. Ortam dosyasını oluşturun: Windows PowerShell'de `Copy-Item .env.example .env`, macOS/Linux'ta `cp .env.example .env`.
3. `.env` içindeki `SECRET_KEY`, `POSTGRES_PASSWORD` ve `ALLOWED_HOSTS` değerlerini kendinize göre değiştirin.
4. Servisleri başlatın:

```bash
docker compose up --build -d
```

İlk başlatmada web konteyneri migration'ları uygular ve Gunicorn ile uygulamayı başlatır. PostgreSQL healthcheck tamamlanmadan web servisi başlamaz.

- API: http://localhost:8000/api/
- Admin: http://localhost:8000/admin/
- JWT token: http://localhost:8000/api/token/

Yönetici hesabı oluşturmak için:

```bash
docker compose exec web python manage.py createsuperuser
```

Logları izlemek ve servisleri durdurmak için:

```bash
docker compose logs -f web
docker compose down
```

Veritabanı ve medya dosyaları Docker named volume'larında saklanır. `docker compose down -v` komutu volume'ları ve içindeki kalıcı verileri de siler; dikkatli kullanın.

## Üretime hazırlık

Bu depo yerel geliştirme için SQLite ile gelir. Gerçek kullanım öncesinde:

1. PostgreSQL gibi üretime uygun bir veritabanı yapılandırın.
2. Güçlü bir `SECRET_KEY` değerini ortam değişkeni olarak sağlayın.
3. `DEBUG=False` ayarlayın ve `ALLOWED_HOSTS` değerini sınırlandırın.
4. HTTPS kullanın; güvenli cookie ve CSRF ayarlarını yapılandırın.
5. Medya dosyaları için kalıcı ve erişim kontrollü depolama kullanın.
6. Yedekleme, loglama, izleme ve erişim politikalarını yapılandırın.

**Not:** Bu proje bir başlangıç envanter API'sidir. Üretime almadan önce hedef ortama yönelik güvenlik, yük ve eşzamanlılık testleri yapılmalıdır.

---

# English

Django REST Framework API for inventory, supplier purchases and sales.

## Features
- CRUD endpoints for categories, brands, firms, products, purchases and sales.
- Anonymous users have read-only access; authenticated users can write.
- Product stock is read-only through the product API.
- Purchases increase stock; sales decrease stock and cannot oversell.
- Purchase and sale updates reverse the previous stock movement before applying the new one.
- Deleting a sale restores stock. Deleting a purchase is rejected if it would make stock negative.
- Totals and user attribution are handled server-side.
- Search, filtering, ordering, pagination, Django Admin, database migrations and automated tests.
- JWT access/refresh token authentication, protected dashboard summary and sales analytics endpoints.
- Responsive web dashboard with JWT login, inventory overview, low-stock alerts, sales chart, product search and CSV export.
- Dockerfile and Docker Compose deployment with PostgreSQL support.
- GitHub Actions CI runs Django checks, migration consistency checks and tests.

## Quick start

```bash
git clone https://github.com/cavusogluercument/djangostockapplication.git
cd djangostockapplication
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On Windows, activate the environment with `.venv\\Scripts\\Activate.ps1`.

API: http://127.0.0.1:8000/api/  
Admin: http://127.0.0.1:8000/admin/

Run checks and tests with:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```


## Fatura yönetimi

Satış kayıtları, bir veya birden fazla satış seçilerek faturaya dönüştürülebilir. Fatura oluşturulurken ürün adı, miktar, birim fiyat ve satır toplamı fatura satırlarına kopyalanır; böylece satış kaydı sonradan değiştirilmese bile belge geçmişi korunur.

- `POST /api/invoices/`: müşteri bilgileri ve `sale_ids` listesiyle fatura oluşturur.
- `GET /api/invoices/` ve `GET /api/invoices/{id}/`: fatura listesini ve ayrıntısını döndürür.
- `GET /api/invoices/{id}/pdf/`: PDF çıktısı üretir (oturum/JWT gerektirir).
- `POST /api/invoices/{id}/cancel/`: faturayı iptal durumuna alır.
- Aynı satış ikinci kez faturalanamaz.
- Faturalanmış satış kaydı değiştirilemez veya silinemez.
- Fatura iptali satış/stok hareketini otomatik geri almaz; bu işlem ayrı bir iade/ters kayıt sürecidir.

Örnek istek:

```http
POST /api/invoices/
Authorization: Bearer <access-token>
Content-Type: application/json
```

```json
{
  "customer_name": "Örnek Müşteri",
  "tax_number": "1234567890",
  "customer_address": "Ankara",
  "sale_ids": [12, 13]
}
```

Bu modül işletme içi PDF satış belgesi üretir; GİB e-Fatura/e-Arşiv entegrasyonu veya mevzuata uygun resmi belge gönderimi değildir. Resmi kullanım öncesinde mali müşavir ve GİB entegrasyon gereksinimleri ayrıca ele alınmalıdır.


## Cari hesap, tahsilat ve satış iadeleri

- `POST /api/customers/`, `GET /api/customers/`: müşteri kartları.
- `GET /api/customers/{id}/statement/`: müşterinin faturaları, tahsilatları, iadeleri ve güncel bakiyesi.
- `POST /api/payments/`, `GET /api/payments/`: fatura bazlı tahsilat kaydı ve geçmişi.
- `POST /api/returns/`, `GET /api/returns/`: satıştan kısmi/tam ürün iadesi ve iade geçmişi.
- Tahsilat, faturanın kalan tutarını aşamaz.
- İade miktarı, daha önce iade edilmiş adetler düşüldükten sonra kalan satılan miktarı aşamaz.
- İade kaydı oluşturulduğunda ürün stoğu transaction içinde artırılır.
- Faturaya bağlı iadeler, müşteri cari bakiyesinden ve fatura kalanından düşülür.
- Finansal hareketler silinemez veya güncellenemez; düzeltmeler için ters kayıt/iadeye dayalı süreç kullanılmalıdır.

Ödeme yöntemleri: nakit, havale/EFT, kredi kartı ve diğer.


## Gider yönetimi ve finansal raporlama

- `POST /api/expenses/`, `GET /api/expenses/`: işletme gideri oluşturma ve listeleme. Gider girişi `InventoryManager` rolüyle sınırlandırılmıştır.
- `GET /api/reports/financial/`: finansal özet; isteğe bağlı `start_date=YYYY-MM-DD` ve `end_date=YYYY-MM-DD` parametreleri alır.
- Rapor; brüt satış, satış iadeleri, net satış geliri, satılan malın maliyeti, iade maliyeti, brüt kâr, işletme giderleri, faaliyet sonucu, tahsilatlar ve toplam açık alacağı ayrı gösterir.
- Satış anındaki birim maliyet, o ana kadar kaydedilmiş alışların ağırlıklı ortalaması olarak satış kaydına sabitlenir. Eski satışların maliyeti migration sırasında mevcut alış kayıtlarından tahmini olarak doldurulur.
- Alış kaydı olmayan ürünlerde maliyet `0.00` olarak saklanır; bu satışlar için raporlanan brüt kâr gerçeği olduğundan yüksek olabilir. Satış öncesi alış maliyetini kaydetmek gerekir.
- Dönem kârı, tahsilat değildir: tahsilatlar ayrı nakit göstergesi olarak raporlanır. Vergi, amortisman, finansman gideri ve stok değerleme düzeltmeleri bu basit faaliyet sonucu hesabına dahil değildir.


## Tedarikçi cari hesapları ve satın alma ödemeleri

- `POST /api/supplier-payments/`, `GET /api/supplier-payments/`: alış kaydına bağlı tedarikçi ödeme hareketleri.
- `GET /api/supplier-balances/`: tedarikçi bazında toplam alış, ödenen ve kalan borç; alış bazında alt hareketler.
- Ödeme yöntemleri nakit, havale/EFT, kredi kartı ve diğer olarak kaydedilir.
- Ödeme tutarı ilgili alış kaydının kalan borcunu aşamaz.
- Ödeme hareketi bulunan alış kaydı değiştirilemez veya silinemez.
- Tedarikçi finans uç noktaları yalnızca `InventoryManager` veya yönetici kullanıcılar tarafından kullanılabilir.
- Finansal raporda tedarikçilere toplam açık borç `supplier_payables` alanında ayrıca gösterilir.
- Tedarikçi ödeme hareketleri API ve Django Admin üzerinden silinemez; hatalı kayıtlar için kontrollü ters kayıt süreci sonraki geliştirme aşamasıdır.


## Çoklu depo yönetimi

- `GET/POST /api/warehouses/`: depo tanımlama ve listeleme. Depo kodu benzersizdir.
- `GET /api/warehouse-stocks/`: depo ve ürün bazında stok görünümü; `warehouse` ve `product` filtreleri desteklenir.
- `GET/POST /api/stock-transfers/`: depolar arası stok transferi. Kaynak stok yetersizse, depolar aynıysa veya depo pasifse işlem reddedilir.
- Alış ve satış kayıtları `warehouse` alanıyla ilgili depoya bağlanır. Alan gönderilmezse Merkez Depo kullanılır.
- Satış iadeleri, satışı gerçekleştiren depoya geri alınır.
- `Product.stock` toplam stok miktarını korur; `WarehouseStock.quantity` depo bazındaki dağılımın kaynağıdır.
- Önceki ürün stokları `0008_warehouse_management` veri migration'ında Merkez Depo'ya aktarılır.
- Merkez Depo ve stok/hareket kaydı bulunan depolar silinemez; kullanılmayan depolar pasif duruma alınabilir.
- Depo tanımlama yalnızca `InventoryManager`; stok transferi `InventoryManager` ve `WarehouseStaff` rollerine açıktır.


## Modül ekran görüntüleri

Tüm ana modüller için 1200 × 760 boyutlarında SVG arayüz önizlemeleri `docs/screenshots/` klasörüne eklenmiştir.

[**Tüm ekranları galeride görüntüle**](docs/screenshots/README.md)

| Modül | Ekran |
|---|---|
| Genel Bakış | [Önizleme](docs/screenshots/01-genel-bakis.svg) |
| Ürün Envanteri | [Önizleme](docs/screenshots/02-urun-envanteri.svg) |
| Alış ve Satış İşlemleri | [Önizleme](docs/screenshots/03-stok-islemleri.svg) |
| Tedarikçi Finans | [Önizleme](docs/screenshots/04-tedarikci-finans.svg) |
| Depo Yönetimi | [Önizleme](docs/screenshots/05-depo-yonetimi.svg) |
| Müşteri, Tahsilat ve İade | [Önizleme](docs/screenshots/06-musteri-tahsilat-iade.svg) |
| Fatura Yönetimi | [Önizleme](docs/screenshots/07-fatura-yonetimi.svg) |
| Gider Yönetimi | [Önizleme](docs/screenshots/08-gider-yonetimi.svg) |
| Analiz ve Raporlama | [Önizleme](docs/screenshots/09-analiz-raporlama.svg) |
| Barkod ve QR Yönetimi | [Önizleme](docs/screenshots/10-barkod-qr.svg) |
| Kamera ile Barkod Okutma | [Önizleme](docs/screenshots/11-kamera-barkod-okutma.svg) |
| Barkod ve QR Etiket Yazdırma | [Önizleme](docs/screenshots/12-etiket-yazdirma.svg) |

**Görsel doğruluk notu:** Bu dosyalar uygulamanın modül yapısını göstermek için hazırlanmış örnek arayüz taslaklarıdır; canlı veritabanından alınmış gerçek ekran yakalamaları değildir. İçlerindeki örnek veriler temsili amaçlıdır.


## Barkod ve QR ürün etiketleri

- Her yeni ürün için boş bırakılan barkod alanı otomatik olarak `SP` önekli benzersiz bir kodla doldurulur. İstenirse ürün oluşturulurken harici barkod numarası da girilebilir.
- `GET /api/products/lookup/?barcode=...`: barkod numarasına göre tam ürün sorgusu.
- `GET /api/products/{id}/barcode/`: Code 128 barkodunu SVG olarak üretir.
- `GET /api/products/{id}/qr/`: ürün barkodunu taşıyan QR kodunu SVG olarak üretir.
- Ürün envanteri arama kutusu ürün adı yanında barkod numarasıyla da arama yapar. USB barkod okuyucuların klavye girişi olarak gönderdiği değerler bu alanda kullanılabilir.
- Ürün tablosundan barkod ve QR etiketleri ayrı ayrı indirilebilir.
- `0009_product_barcode` migration'ı mevcut ürünlere benzersiz barkod atar.


## Kamera ile barkod ve QR okutma

Ürün envanteri bölümündeki **Kamera ile Oku** düğmesi, tarayıcının yerel `BarcodeDetector` API'sini ve `getUserMedia` kamera erişimini kullanır. Desteklenen barkod biçimleri tarayıcıdan çalışma anında alınır. Okunan değer ürün arama alanına aktarılır ve ürün listesi filtrelenir.

- Kamera erişimi için güvenli bağlam gerekir: HTTPS veya localhost.
- Kamera izni kullanıcı tarafından verilmelidir.
- Tarayıcı `BarcodeDetector` API'sini desteklemiyorsa USB barkod okuyucu veya manuel barkod araması kullanılabilir.
- Kamera akışı tarama kapatıldığında ve sayfadan ayrılırken durdurulur.

- Ürün tablosundaki **Yazdır** işlemi, 50 × 30 mm termal etiket ölçüsünde barkod ve QR etiketlerini ayrı etiketler olarak yazdırma penceresinde hazırlar. Yazdırma penceresinde seçilen yazıcı ve kağıt ayarlarını kontrol edin.
