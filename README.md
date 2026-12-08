# Secure Orders API

A secure REST API built with **FastAPI** on top of the shared course **PostgreSQL** database (users, orders, products).
Clients register, log in with JWT, and manage orders through authenticated, role-aware endpoints.

## Features

- **Authentication**: registration with bcrypt-hashed passwords, OAuth2 password login returning a JWT, `GET /me`
- **Authorization**: customers only see and change their own orders; admins can see all orders and delete them
- **Orders CRUD**: create, list (pagination + filtering), get, partial update, delete
- **Products**: read-only reference data for any logged-in user
- **Validation**: Pydantic v2 request/response models, correct HTTP status codes for every error
- **Interactive docs**: Swagger UI at `/docs` with a working **Authorize** button

## Tech stack

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 · PostgreSQL 16 (Docker) · JWT (python-jose) · bcrypt (passlib)

## Project structure

```
SecureRESTAPI/
├── main.py           # FastAPI app and all routes
├── auth.py           # password hashing, JWT creation/decoding, get_current_user, require_admin
├── database.py       # engine, SessionLocal, get_db dependency
├── models.py         # SQLAlchemy ORM models (User, Product, Order) and the Role enum
├── schemas.py        # Pydantic request/response models
├── demo.py           # script that runs the full API flow
├── requirements.txt
├── .env              # DATABASE_URL and SECRET_KEY (not committed)
└── .gitignore
```

## Setup

### 1. Start the database

The API uses the course PostgreSQL database (`schema.sql` + `seed.sql`) running in Docker:

```bash
docker start pg
```

If you don't have the container yet, create it and load the course files:

```bash
docker run -d --name pg -e POSTGRES_PASSWORD=<your-password> -p 5432:5432 pgvector/pgvector:pg16
docker exec -i pg psql -U postgres -d postgres < schema.sql
docker exec -i pg psql -U postgres -d postgres < seed.sql
```

### 2. Create a virtual environment and install dependencies

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Create a `.env` file

```env
DATABASE_URL=postgresql+psycopg2://postgres:<your-password>@localhost:5432/postgres
SECRET_KEY=<a-long-random-string>
```

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

`.env` is listed in `.gitignore` and must never be committed.

### 4. Run the server

```bash
fastapi dev main.py
```

- API: http://127.0.0.1:8000
- Interactive docs: http://127.0.0.1:8000/docs

## Using the API

### Log in through `/docs`

1. Open http://127.0.0.1:8000/docs and click **Authorize**
2. Enter your email as **username** and your password (leave client_id/secret empty)
3. Every protected endpoint now sends your token automatically

### Test accounts

All seed users have the password `password123`.

| Role   | Example account        |
|--------|------------------------|
| admin  | `user16@example.com`   |
| member | most other seed users  |

Users created with `POST /register` get the `customer` role.

### Run the demo script

With the server running, in a second terminal:

```bash
source .venv/bin/activate
python demo.py
```

It registers a user, logs in, creates an order, and shows that the user only sees their own orders.

## Endpoints

| Method | Path | Access | Description | Status codes |
|--------|------|--------|-------------|--------------|
| POST | `/register` | public | Create an account (role `customer`) | 201, 409 duplicate email, 422 invalid input |
| POST | `/token` | public | OAuth2 password login, returns a JWT | 200, 401 wrong credentials |
| GET | `/me` | logged in | Current user | 200, 401 |
| POST | `/orders` | logged in | Create an order for yourself | 201, 400 unknown product, 401, 422 |
| GET | `/orders` | logged in | Your orders (admins: all orders) | 200, 401, 422 |
| GET | `/orders/{id}` | owner or admin | One order | 200, 401, 403, 404 |
| PATCH | `/orders/{id}` | owner or admin | Partial update (`quantity`, `status`) | 200, 401, 403, 404, 422 |
| DELETE | `/orders/{id}` | admin only | Delete an order | 204, 401, 403, 404 |
| GET | `/products` | logged in | List products | 200, 401 |
| GET | `/products/{id}` | logged in | One product | 200, 401, 404 |

### Query parameters

`GET /orders`
- `skip` (default 0), `limit` (default 10, max 100)
- `status`: `pending`, `paid`, `shipped`, `delivered`, `cancelled`
- `product_id`
- `user_id`: admins only, ignored for everyone else

`GET /products`
- `skip`, `limit` (max 100)
- `name`: case-insensitive search

## Security

- Passwords are hashed with **bcrypt** and never returned by the API
- JWTs are signed with HS256, carry the user id in `sub`, and expire after **30 minutes**
- The signing algorithm is pinned when decoding, so tokens signed any other way are rejected
- Every protected route uses the `get_current_user` dependency; admin routes use `require_admin`
- A user's role is always read from the database, never from the request or the token
- `role` cannot be set during registration; new users are always `customer`
- Regular users are always restricted to their own orders; the `user_id` filter is only honoured for admins
- Secrets are loaded from `.env`, which is git-ignored
