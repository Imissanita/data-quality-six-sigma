-- DEFINE: what counts as a defect.
-- Every rule returns one row for each chance of a defect ("opportunity"):
--   day = date of the order (NULL if the table has no date)
--   bad = 1 if the row breaks the rule, 0 if it is fine
-- Header format:  -- rule: code | type | description

-- rule: M1 | missing | Delivered order has no delivery date
SELECT order_purchase_timestamp AS day, order_delivered_customer_date IS NULL AS bad
FROM orders WHERE order_status = 'delivered';

-- rule: M2 | missing | Delivered order has no carrier pickup date
SELECT order_purchase_timestamp AS day, order_delivered_carrier_date IS NULL AS bad
FROM orders WHERE order_status = 'delivered';

-- rule: M3 | missing | Delivered order has no approval date
SELECT order_purchase_timestamp AS day, order_approved_at IS NULL AS bad
FROM orders WHERE order_status = 'delivered';

-- rule: M4 | missing | Product has no category
SELECT NULL AS day, product_category_name IS NULL AS bad FROM products;

-- rule: M5 | missing | Product has no weight or size
SELECT NULL AS day, (product_weight_g IS NULL OR product_length_cm IS NULL
       OR product_height_cm IS NULL OR product_width_cm IS NULL) AS bad
FROM products;

-- rule: D1 | duplicate | Order ID appears more than once
SELECT order_purchase_timestamp AS day,
       ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_purchase_timestamp) > 1 AS bad
FROM orders;

-- rule: D2 | duplicate | Same item line appears more than once in an order
SELECT o.day, ROW_NUMBER() OVER (PARTITION BY i.order_id, i.order_item_id ORDER BY i.product_id) > 1 AS bad
FROM items i
LEFT JOIN (SELECT order_id, MIN(order_purchase_timestamp) AS day FROM orders GROUP BY order_id) o
       ON o.order_id = i.order_id;

-- rule: D3 | duplicate | Review ID appears more than once
SELECT review_creation_date AS day,
       ROW_NUMBER() OVER (PARTITION BY review_id ORDER BY review_creation_date, order_id) > 1 AS bad
FROM reviews;

-- rule: T1 | date | Carrier picked up before the order was placed
SELECT order_purchase_timestamp AS day, order_delivered_carrier_date < order_purchase_timestamp AS bad
FROM orders WHERE order_delivered_carrier_date IS NOT NULL AND order_purchase_timestamp IS NOT NULL;

-- rule: T2 | date | Delivered before the carrier picked it up
SELECT order_purchase_timestamp AS day, order_delivered_customer_date < order_delivered_carrier_date AS bad
FROM orders WHERE order_delivered_customer_date IS NOT NULL AND order_delivered_carrier_date IS NOT NULL;

-- rule: T3 | date | Carrier picked up before payment was approved
SELECT order_purchase_timestamp AS day, order_delivered_carrier_date < order_approved_at AS bad
FROM orders WHERE order_delivered_carrier_date IS NOT NULL AND order_approved_at IS NOT NULL;

-- rule: L1 | link | Order points to a customer that does not exist
SELECT o.order_purchase_timestamp AS day,
       NOT EXISTS (SELECT 1 FROM customers c WHERE c.customer_id = o.customer_id) AS bad
FROM orders o;

-- rule: L2 | link | Item points to an order that does not exist
SELECT NULL AS day, NOT EXISTS (SELECT 1 FROM orders o WHERE o.order_id = i.order_id) AS bad
FROM items i;

-- rule: L3 | link | Item points to a product that does not exist
SELECT NULL AS day, NOT EXISTS (SELECT 1 FROM products p WHERE p.product_id = i.product_id) AS bad
FROM items i;

-- rule: L4 | link | Item points to a seller that does not exist
SELECT NULL AS day, NOT EXISTS (SELECT 1 FROM sellers s WHERE s.seller_id = i.seller_id) AS bad
FROM items i;

-- rule: L5 | link | Delivered order has no items
SELECT o.order_purchase_timestamp AS day,
       NOT EXISTS (SELECT 1 FROM items i WHERE i.order_id = o.order_id) AS bad
FROM orders o WHERE o.order_status = 'delivered';

-- rule: L6 | link | Delivered order has no payment
SELECT o.order_purchase_timestamp AS day,
       NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id = o.order_id) AS bad
FROM orders o WHERE o.order_status = 'delivered';
