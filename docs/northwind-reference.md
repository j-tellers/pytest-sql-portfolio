# Northwind Database Reference

Northwind is a sample database for a trading company, covering customers,
products, orders, suppliers, employees, and shipping. This project tests a
PostgreSQL adaptation from
[`pthom/northwind_psql` at revision `cd0ef28d66369fbe177778e604e4be0f153c9e5c`](https://github.com/pthom/northwind_psql/tree/cd0ef28d66369fbe177778e604e4be0f153c9e5c),
under the
[Microsoft Public License](https://github.com/pthom/northwind_psql/blob/cd0ef28d66369fbe177778e604e4be0f153c9e5c/LICENSE).
The [initialization script](../environment/northwind/01-initialize-northwind.sh)
verifies the source checksum and removes the obsolete `default_with_oids`
setting before loading it into PostgreSQL 16.

## Tables

| Table | Purpose |
|---|---|
| `categories` | Groups products by category. |
| `customer_customer_demo` | Connects customers to demographic types. |
| `customer_demographics` | Defines customer demographic types. |
| `customers` | Stores customer companies. |
| `employees` | Stores employees and reporting relationships. |
| `employee_territories` | Connects employees to territories. |
| `order_details` | Lists products, quantities, and prices for orders. |
| `orders` | Stores customer orders and dates. |
| `products` | Stores the product catalog and inventory details. |
| `region` | Defines sales regions. |
| `shippers` | Stores shipping companies. |
| `suppliers` | Stores product suppliers. |
| `territories` | Defines sales territories and their regions. |
| `us_states` | Provides a US state lookup. |

## Test focus

Current tests use **categories**, **customers**, **orders**, **order details**,
and **products**. These five tables connect as follows:

- Customers have orders; orders contain order details.
- Order details reference products; products may belong to categories.

This overview describes the database, not complete test coverage or the
contents of a live database.

## Relationships

| Foreign key | References |
|---|---|
| `products.category_id` | `categories.category_id` |
| `orders.customer_id` | `customers.customer_id` |
| `order_details.order_id` | `orders.order_id` |
| `order_details.product_id` | `products.product_id` |

## Test-relevant columns and rules

| Table | Key columns | Relevant rules |
|---|---|---|
| `categories` | `category_id`, `category_name` | `category_id` is a caller-supplied primary key; names are required, limited to 15 characters, and not unique |
| `customers` | `customer_id`, `company_name` | `customer_id` is a caller-supplied primary key; company name is required |
| `orders` | `order_id`, `customer_id`, `order_date`, `shipped_date` | IDs are caller-supplied; customer and dates may be null |
| `order_details` | `order_id`, `product_id`, `unit_price`, `quantity`, `discount` | Composite primary key `(order_id, product_id)`; price, quantity, and discount are required; `real` values are not exact decimals |
| `products` | `product_id`, `product_name`, `category_id`, `unit_price`, `discontinued` | ID, name, and discontinued are required; category and unit price may be null |

Notes:

- Bind IDs and use inclusive date boundaries.
- Compare join results without discarding duplicates.
- Category names are not unique; nullable foreign keys can be null.
- A category referenced by products cannot be deleted while those references remain.
- `shipped_date >= order_date` is not schema-enforced.
- Seed customer `RICSU` has valid shipments and an order with a null shipped
  date. The integrity test adds controlled orders for an early shipment and a
  null order date; the early shipment is not a claimed Northwind defect.
