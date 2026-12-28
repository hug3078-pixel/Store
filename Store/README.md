# Market Store Management System

Modern Django-based POS + inventory + analytics for a small market / shop.

## Features

### Cashier Terminal (POS)
- Product grid with images
- Search by name or barcode
- Barcode scan / quick-add (F2)
- Cart with quantity controls
- Stock validation on checkout
- Automatic stock deduction on sale

### Inventory / Storage
- Filter: All / Low stock / Out of stock / In stock
- Click product → detail panel
- Adjust stock: Add / Remove / Set exact quantity
- Low-stock badges

### Analytics Dashboard
- **Today / Week / Month / All-time** revenue & units sold
- Product & stock overview
- Interactive charts: daily (14d), weekly (8w), monthly (6m)
- Top selling products
- Recent sales feed
- Low-stock alerts

### Product Catalog
- Create / edit / delete products
- Image upload, barcode, price, stock
- Admin panel at `/admin/`

## Quick start

```bash
cd Store
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # if needed
python manage.py runserver
```

Open http://127.0.0.1:8000/

**Demo login (admin panel):**  
- Username: `admin`  
- Password: `admin123`

## Project structure

```
Store/
├── config/          # Django settings & URLs
├── items/           # App: models, views, templates
│   ├── models.py    # Item, Sale
│   ├── views.py     # Dashboard, POS, Inventory, Products
│   └── templates/
├── media/products/  # Uploaded images
├── static/
├── templates/base.html
├── db.sqlite3       # Demo database with sample data
├── manage.py
└── requirements.txt
```

## Tech

- Django 5/6
- SQLite (swap to PostgreSQL in production)
- Chart.js for analytics charts
- Session-based cart
- Clean responsive UI (sidebar layout)

## Notes

- Change `SECRET_KEY` and set `DEBUG = False` before production.
- Set `ALLOWED_HOSTS` appropriately.
- For production use a real media storage (S3 etc.) and a production WSGI server.
