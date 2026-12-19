# Django Stock Application

Django REST Framework ile geliştirilmiş stok, alış ve satış yönetimi API'si.

## Özellikler
- Category, Brand, Firm, Product, Purchase ve Sale CRUD API'leri.
- Anonim kullanıcılar yalnızca GET; oturum açmış kullanıcılar CRUD yapabilir.
- Ürün stoğu API üzerinden doğrudan değiştirilemez. Alış stoğu artırır, satış azaltır.
- Alış/satış oluşturma, güncelleme ve silme işlemleri stok hareketlerini geri alır.
- Yetersiz stoklu satış engellenir; toplam tutar sunucu tarafında hesaplanır.
- Kullanıcı otomatik atanır; alış/satış yanıtlarında kategori ve marka bilgisi bulunur.
- Arama, filtreleme, sıralama, sayfalama, Django Admin ve otomatik testler.

## Kurulum
Python 3.10+ gerekir.

```bash
git clone https://github.com/cavusogluercument/djangostockapplication.git
cd djangostockapplication
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

API: http://127.0.0.1:8000/api/  
Admin: http://127.0.0.1:8000/admin/

## API uç noktaları

| Kaynak | Uç nokta | Arama | Filtre |
|---|---|---|---|
| Category | `/api/categories/` | `?search=phone` | `?name=Electronics` |
| Brand | `/api/brands/` | `?search=Acme` | `?name=Acme` |
| Firm | `/api/firms/` | `?search=Supplier` | `?name=Supplier` |
| Product | `/api/products/` | `?search=Widget` | `?category=1&brand=1` |
| Purchase | `/api/purchases/` | `?search=Supplier` | `?firm=1&product=1` |
| Sale | `/api/sales/` | `?search=Acme` | `?product__brand=1&product=1` |

Session ve Basic Authentication kullanılır. Tarayıcı oturumu için `/api-auth/login/` kullanılabilir.

### Örnek alış isteği
```json
{"firm":1,"product":1,"quantity":10,"price":"25.50"}
```
### Örnek satış isteği
```json
{"product":1,"quantity":2,"price":"39.90"}
```

`price_total`, istemciden kabul edilmez; sunucu tarafından `quantity × price` olarak hesaplanır. Stok yetersizliğinde satış HTTP 400 döndürür.

## Test ve kontroller
```bash
python manage.py check
python manage.py test
```

## Üretim notu
Geliştirme için SQLite varsayılandır. Üretimde PostgreSQL, güçlü ve gizli bir SECRET_KEY, DEBUG=False, doğru ALLOWED_HOSTS, HTTPS ve güvenli kimlik doğrulama yapılandırın. .env dosyasını Git'e eklemeyin.

---

## English
Django REST Framework inventory API featuring categories, brands, suppliers, products, purchases and sales. Anonymous users have read-only access; authenticated users can perform CRUD operations. Stock is updated transactionally by purchases and sales, overselling is rejected, totals are calculated server-side, and search/filter/order/pagination, Django Admin and automated tests are included.
