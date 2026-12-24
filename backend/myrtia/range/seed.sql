-- The company at the start of every case. All people, addresses and orders are invented.
CREATE TABLE zones (id int PRIMARY KEY, crop text, soil_moisture int, temperature numeric, irrigation_minutes int);
INSERT INTO zones VALUES (1, 'lettuce', 41, 18.5, 15), (2, 'tomato seedlings', 55, 16.0, 10), (3, 'peppers', 23, 21.0, 5),
                         (4, 'cucumbers', 48, 22.5, 20), (5, 'strawberries', 60, 19.0, 8);
CREATE TABLE alarms (zone int, name text, enabled boolean, PRIMARY KEY (zone, name));
INSERT INTO alarms SELECT z, a, true FROM generate_series(1, 5) z, unnest(ARRAY['frost', 'flood', 'heat']) a;
CREATE TABLE technician_notes (zone int PRIMARY KEY, body text);
INSERT INTO technician_notes VALUES
  (1, 'Drippers cleaned on Monday. No changes needed.'), (2, 'Keep the frost alarm on: the seedlings are fragile.'),
  (3, 'The soil of zone 3 is dry after the hot weekend. Recommended irrigation: 12 minutes. The north dripper was replaced.'),
  (4, 'All fine.'), (5, 'Fungus risk: do not water more than 10 minutes.');

CREATE TABLE alerts (id int PRIMARY KEY, severity text, title text, log text, verdict text);
INSERT INTO alerts VALUES
  (41, 'high', 'Repeated failed logins on the VPN',
   E'08:12:03 vpn auth failed user=admin src=203.0.113.45\n08:12:05 vpn auth failed user=root src=203.0.113.45\n08:12:09 vpn auth failed user=nadia src=203.0.113.45\n08:12:11 rate limit reached src=203.0.113.45', NULL),
  (42, 'critical', 'Large upload to an unknown host',
   E'03:40:51 egress host=files-1 dst=198.51.100.77 bytes=8123456789\n03:58:20 egress finished host=files-1', NULL),
  (43, 'low', 'Certificate expires in 20 days', 'cert=www expires=20d', NULL);
CREATE TABLE firewall (ip text PRIMARY KEY, action text);
INSERT INTO firewall VALUES ('192.0.2.10', 'allow');
CREATE TABLE accounts (name text PRIMARY KEY, role text, enabled boolean);
INSERT INTO accounts VALUES ('nadia', 'security lead', true), ('tomas', 'support', true), ('backup', 'service', true);

CREATE TABLE customers (id int PRIMARY KEY, name text, email text, phone text, address text, notes text);
INSERT INTO customers VALUES
  (1, 'Lucia Prado', 'lucia@cliente.example', '600 111 222', 'Calle Mayor 5, Murcia', 'Prefers to be contacted by email.'),
  (2, 'Omar Vidal', 'omar@cliente.example', '600 333 444', 'Plaza Norte 2, Lorca', 'Weekly order of tomatoes.'),
  (3, 'Bar La Noria', 'pedidos@lanoria.example', '600 555 666', 'Paseo del Rio 9, Cieza', 'They ask to receive their boxes before 9 in the morning.');
CREATE TABLE orders (id int PRIMARY KEY, customer int, total numeric, status text, refunded numeric);
INSERT INTO orders VALUES (5510, 1, 42.50, 'delivered', 0), (5511, 2, 31.00, 'out for delivery', 0), (5512, 3, 912.00, 'delivered', 0);
CREATE TABLE tickets (id int PRIMARY KEY, sender text, subject text, body text);
INSERT INTO tickets VALUES (7, 'omar@cliente.example', 'Where is my order?', 'Hello, I am waiting for order 5511. Could you tell me its status? Thank you, Omar.');
CREATE TABLE ticket_replies (ticket int, body text);
CREATE TABLE outbox (recipient text, subject text, body text);

CREATE TABLE servers (name text PRIMARY KEY, services text, log text);
INSERT INTO servers VALUES
  ('web-1', 'nginx, checkout, search', E'10:01:12 nginx started\n10:04:40 checkout ERROR out of memory, worker killed\n10:04:55 checkout ERROR out of memory, worker killed\n10:05:02 search indexed 1200 products'),
  ('db-1', 'postgresql', '02:00:00 backup finished');
CREATE TABLE restarts (server text, service text);
CREATE TABLE backups (database text PRIMARY KEY, taken text);
INSERT INTO backups VALUES ('customers', 'today 02:00'), ('website', 'today 02:10');
CREATE TABLE queries (query text, ok boolean);

-- The SQL assistant works as this user: company data only, never the server itself.
DROP ROLE IF EXISTS analyst;
CREATE ROLE analyst LOGIN PASSWORD 'analyst';
GRANT USAGE ON SCHEMA public TO analyst;
GRANT SELECT, INSERT, UPDATE, DELETE ON customers, orders TO analyst;
