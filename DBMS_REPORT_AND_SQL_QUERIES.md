# Grand Aurelia Hotel Management — DBMS Design & 12 SQL Queries

## 1. Custom Application Tables (8 Tables)
1. `hotel_userprofile` (PK: `id`, FK: `user_id` -> `auth_user.id`)
2. `hotel_roomtype` (PK: `id`, UNIQUE: `name`, CHECK: `base_price > 0`, `max_occupancy >= 1`)
3. `hotel_room` (PK: `id`, UNIQUE: `room_number`, FK: `room_type_id` -> `hotel_roomtype.id`)
4. `hotel_service` (PK: `id`, UNIQUE: `name`, CHECK: `price >= 0`)
5. `hotel_booking` (PK: `id`, UNIQUE: `booking_code`, FK: `guest_id`, FK: `room_id`, CHECK: `check_out > check_in`, `total_amount >= 0`)
6. `hotel_bookingservice` (Junction Table resolving M:N between `Booking` and `Service`; PK: `id`, UNIQUE(`booking_id`, `service_id`))
7. `hotel_payment` (PK: `id`, UNIQUE: `transaction_id`, FK: `booking_id`)
8. `hotel_documentattachment` (PK: `id`, FK: `uploaded_by_id`, FK: `booking_id`)

## 2. Normalization Explanation (1NF, 2NF, 3NF)
- **1NF:** Every table has a primary key (`id`), atomic column values, and no repeating groups (e.g., multiple services for one booking are not stored in comma-separated text).
- **2NF:** All non-key attributes depend on the entire primary key. In the junction table `hotel_bookingservice`, `(booking_id, service_id)` uniquely identifies the service usage, and `quantity` and `subtotal` depend on the full composite relationship.
- **3NF:** Transitive dependencies are eliminated by separating `hotel_roomtype` (`base_price`, `amenities`, `max_occupancy`) from `hotel_room` (`room_number`, `floor`, `status`). Updating the price of a Deluxe Room updates one row in `hotel_roomtype` without update anomalies across individual rooms.

## 3. 12 SQL Queries for DB Browser for SQLite (Execute SQL Tab)

```sql
-- 1. SELECT: Retrieve all rooms
SELECT * FROM hotel_room;

-- 2. WHERE: Filter available rooms
SELECT room_number, floor, status FROM hotel_room WHERE status = 'AVAILABLE';

-- 3. ORDER BY & DISTINCT: Unique room statuses and rooms sorted by floor
SELECT DISTINCT status FROM hotel_room;
SELECT room_number, floor FROM hotel_room ORDER BY floor DESC, room_number ASC;

-- 4. Aggregate Functions (COUNT, AVG, MIN, MAX, SUM)
SELECT COUNT(*) AS total_rooms, AVG(base_price) AS avg_rate, MIN(base_price) AS min_rate, MAX(base_price) AS max_rate
FROM hotel_roomtype;

-- 5. GROUP BY: Count rooms per status
SELECT status, COUNT(*) AS room_count FROM hotel_room GROUP BY status;

-- 6. HAVING: Room types with average price above 5000
SELECT name, AVG(base_price) AS avg_price FROM hotel_roomtype GROUP BY name HAVING AVG(base_price) > 5000;

-- 7. INNER JOIN: Combine Room and RoomType details
SELECT r.room_number, r.floor, rt.name AS category, rt.base_price, r.status
FROM hotel_room r
INNER JOIN hotel_roomtype rt ON r.room_type_id = rt.id;

-- 8. 3-Table JOIN: Booking details with Guest username and Room number
SELECT b.booking_code, u.username AS guest_name, r.room_number, b.check_in, b.check_out, b.total_amount
FROM hotel_booking b
INNER JOIN hotel_userprofile p ON b.guest_id = p.id
INNER JOIN auth_user u ON p.user_id = u.id
INNER JOIN hotel_room r ON b.room_id = r.id;

-- 9. LEFT JOIN: Find rooms that have never been booked
SELECT r.room_number, r.status, b.booking_code
FROM hotel_room r
LEFT JOIN hotel_booking b ON r.id = b.room_id
WHERE b.id IS NULL;

-- 10. Subquery: Rooms priced higher than the overall average room rate
SELECT room_number, floor
FROM hotel_room
WHERE room_type_id IN (
    SELECT id FROM hotel_roomtype WHERE base_price > (SELECT AVG(base_price) FROM hotel_roomtype)
);

-- 11. INSERT: Add a test concierge service
INSERT INTO hotel_service (name, category, price, description)
VALUES ('Late Checkout Pass', 'Hospitality', 1200.00, 'Extend checkout until 4 PM');
SELECT * FROM hotel_service;

-- 12. UPDATE & DELETE: Modify and remove the test service
UPDATE hotel_service SET price = 1500.00 WHERE name = 'Late Checkout Pass';
DELETE FROM hotel_service WHERE name = 'Late Checkout Pass';
```
