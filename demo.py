"""
Demo of the whole Secure Orders API.

Run the server first (fastapi dev main.py), then in a second terminal:
    python demo.py

Each check prints the expected and actual status code, and the script
ends with a summary of how many checks passed.
"""
import httpx

BASE_URL = "http://127.0.0.1:8000"

CUSTOMER = {"email": "ada@example.com", "password": "secret", "full_name": "Ada Lovelace"}
ADMIN = {"email": "user16@example.com", "password": "password123"}  # seed admin

results = []


def check(label, response, expected):
    """Print one check and remember whether it passed."""
    expected_codes = expected if isinstance(expected, tuple) else (expected,)
    passed = response.status_code in expected_codes
    results.append(passed)
    mark = "PASS" if passed else "FAIL"
    wanted = " or ".join(str(code) for code in expected_codes)
    print(f"  [{mark}] {label}: got {response.status_code}, expected {wanted}")
    if not passed:
        print(f"         response: {response.text[:200]}")
    return response


def login(client, email, password):
    response = client.post("/token", data={"username": email, "password": password})
    check(f"log in as {email}", response, 200)
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


with httpx.Client(base_url=BASE_URL) as c:

    print("\n1. Authentication")
    # 201 the first time, 409 on later runs (Ada already exists)
    check("register Ada", c.post("/register", json=CUSTOMER), (201, 409))
    check("register the same email again", c.post("/register", json=CUSTOMER), 409)
    check("register with a too-short password",
          c.post("/register", json={"email": "bob@example.com", "password": "123", "full_name": "Bob"}), 422)
    check("log in with the wrong password",
          c.post("/token", data={"username": CUSTOMER["email"], "password": "wrong"}), 401)
    ada = login(c, CUSTOMER["email"], CUSTOMER["password"])
    check("GET /me without a token", c.get("/me"), 401)
    me = check("GET /me as Ada", c.get("/me", headers=ada), 200).json()
    print(f"         Ada is user {me['id']} with role '{me['role']}'")

    print("\n2. Products (read-only, any logged-in user)")
    check("list products without a token", c.get("/products"), 401)
    check("list products as Ada", c.get("/products", params={"limit": 3}, headers=ada), 200)
    check("get product 3", c.get("/products/3", headers=ada), 200)
    check("get a product that doesn't exist", c.get("/products/999999", headers=ada), 404)

    print("\n3. Orders as a customer")
    order = check("create an order",
                  c.post("/orders", json={"product_id": 3, "quantity": 2}, headers=ada), 201).json()
    order_id = order["id"]
    check("create an order for a product that doesn't exist",
          c.post("/orders", json={"product_id": 999999, "quantity": 1}, headers=ada), 400)
    check("create an order with quantity 0",
          c.post("/orders", json={"product_id": 3, "quantity": 0}, headers=ada), 422)
    check("create an order without a token",
          c.post("/orders", json={"product_id": 3, "quantity": 1}), 401)

    my_orders = check("list my orders", c.get("/orders", headers=ada), 200).json()
    only_mine = all(o["user_id"] == me["id"] for o in my_orders)
    results.append(only_mine)
    print(f"  [{'PASS' if only_mine else 'FAIL'}] every listed order belongs to Ada ({len(my_orders)} orders)")

    check("list orders with a limit over the cap", c.get("/orders", params={"limit": 500}, headers=ada), 422)
    check("filter by an invalid status", c.get("/orders", params={"status": "banana"}, headers=ada), 422)
    check("get my own order", c.get(f"/orders/{order_id}", headers=ada), 200)
    check("update my order's quantity",
          c.patch(f"/orders/{order_id}", json={"quantity": 5}, headers=ada), 200)
    check("update my order with an invalid status",
          c.patch(f"/orders/{order_id}", json={"status": "banana"}, headers=ada), 422)
    check("delete my order as a customer (admin only)", c.delete(f"/orders/{order_id}", headers=ada), 403)

    print("\n4. Admin")
    admin = login(c, ADMIN["email"], ADMIN["password"])
    admin_me = check("GET /me as admin", c.get("/me", headers=admin), 200).json()
    print(f"         admin role is '{admin_me['role']}'")

    all_orders = check("list all orders as admin", c.get("/orders", params={"limit": 20}, headers=admin), 200).json()
    owners = {o["user_id"] for o in all_orders}
    sees_others = len(owners) > 1
    results.append(sees_others)
    print(f"  [{'PASS' if sees_others else 'FAIL'}] admin sees orders from {len(owners)} different users")

    check("filter orders by user_id as admin",
          c.get("/orders", params={"user_id": me["id"]}, headers=admin), 200)
    check("filter orders by status as admin",
          c.get("/orders", params={"status": "shipped", "limit": 5}, headers=admin), 200)

    print("\n5. Ownership: Ada tries someone else's order")
    other_order = next((o for o in all_orders if o["user_id"] != me["id"]), None)
    if other_order:
        check("get another user's order", c.get(f"/orders/{other_order['id']}", headers=ada), 403)
        check("update another user's order",
              c.patch(f"/orders/{other_order['id']}", json={"quantity": 1}, headers=ada), 403)
    check("get an order that doesn't exist", c.get("/orders/999999999", headers=ada), 404)

    print("\n6. Admin deletes Ada's order")
    check("admin updates Ada's order status",
          c.patch(f"/orders/{order_id}", json={"status": "paid"}, headers=admin), 200)
    check("admin deletes Ada's order", c.delete(f"/orders/{order_id}", headers=admin), 204)
    check("the deleted order is gone", c.get(f"/orders/{order_id}", headers=ada), 404)
    check("delete it again", c.delete(f"/orders/{order_id}", headers=admin), 404)

passed = sum(results)
print(f"\n{passed}/{len(results)} checks passed")