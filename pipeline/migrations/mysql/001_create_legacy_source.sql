-- Initialize MySQL with a sample "orders" table and some data
CREATE TABLE IF NOT EXISTS orders (
  order_id INT PRIMARY KEY AUTO_INCREMENT,
  customer_id INT NOT NULL,
  amount DECIMAL(10, 2) NOT NULL,
  order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO orders (order_id, customer_id, amount) VALUES
(1, 1, 100.50),
(2, 2, 250.00),
(3, 3, 75.25),
(4, 4, 500.75),
(5, 5, 13.00)
ON DUPLICATE KEY UPDATE order_id = orders.order_id;

-- Example dimension table for demonstration (not used by default):
CREATE TABLE IF NOT EXISTS customers (
  customer_id INT PRIMARY KEY,
  customer_name VARCHAR(100),
  join_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO customers (customer_id, customer_name) VALUES
(1, 'Alice'),
(2, 'Bob'),
(3, 'Charlie'),
(4, 'Diana'),
(5, 'Eric')
ON DUPLICATE KEY UPDATE customer_id = customers.customer_id;

-- MySQL tables belong to the database selected by MYSQL_DATABASE.
-- The separate legacy batch DAG creates orders_transformed in PostgreSQL.