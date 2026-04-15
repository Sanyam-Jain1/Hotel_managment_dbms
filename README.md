# Hotel Management System

Simple hotel management system built with Python, Flask and SQLite.

## Features

- Customer registration and login
- Staff login
- View rooms
- Add rooms as staff
- Book rooms as customer
- View customers as staff
- View and cancel bookings

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Open `http://127.0.0.1:5000`

## Default staff login

- Email: `admin@hotel.com`
- Password: `admin123`

## Sample logins

- Customer: `rahul@example.com` / `customer123`
- Customer: `priya@example.com` / `customer123`
- Staff: `riya@hotel.com` / `staff123`
- Staff: `aman@hotel.com` / `staff123`

## Main Endpoints

- `GET, POST /register` - customer registration
- `GET, POST /login` - customer or staff login
- `GET /logout` - logout
- `GET, POST /rooms` - view rooms, add room as staff
- `GET, POST /bookings` - list bookings, create booking
- `POST /bookings/<booking_id>/cancel` - cancel booking
- `GET /customers` - view customers as staff
- `GET /staff` - view staff as staff
- `GET /dashboard` - simple frontend dashboard
- `GET /health` - health check

## Extra endpoints you can add later

- `GET /rooms/<room_id>` - single room details
- `PUT /rooms/<room_id>/status` - update room status by staff
- `GET /customers/<customer_id>/bookings` - booking history of a customer
- `PUT /bookings/<booking_id>/complete` - mark booking as completed
- `DELETE /rooms/<room_id>` - remove a room if needed

## Note

To support secure login, this project adds `password_hash` to `customers` and `staff`, and `email` to `staff`.
