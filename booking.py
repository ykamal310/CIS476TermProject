from math import ceil
from listings import checkDates, isAvailable


#booking service
class BookingService:
    def __init__(self, database, subject=None):
        self.database = database
        self.subject = subject

    #get watch states
    def getWatchStates(self, connection, car_id):
        if self.subject is not None:
            return self.subject.snapshot(connection, car_id)

        return {}

    #notify watchers
    def notifyWatchers(self, connection, car_id, previous):
        if self.subject is not None:
            self.subject.notify(connection, car_id, previous)

    #add notification
    def notify(self, connection, user_id, message):
        connection.execute("""
            INSERT INTO notifications (user_id, message)
            VALUES (?, ?)
        """, (user_id, message))

    #create booking
    def bookCar(self, renter_id, car_id, start, end):
        startDate, endDate = checkDates(start, end)

        with self.database.connect() as connection:
            #lock database for booking
            connection.execute("BEGIN IMMEDIATE")

            car = connection.execute(
                "SELECT * FROM cars WHERE id = ?", (car_id,)
            ).fetchone()

            if car is None:
                raise ValueError("Car not found.")

            if car["owner_id"] == renter_id:
                raise ValueError("You cannot rent your own car.")

            #check availability and overlapping bookings
            if not isAvailable(connection, car_id, start, end):
                raise ValueError("Car is not available for these dates.")

            #get old watch states
            previous = self.getWatchStates(connection, car_id)

            #calculate total cost
            days = ceil((endDate - startDate).total_seconds() / 86400)
            cost = days * car["price"]

            cursor = connection.execute("""
                INSERT INTO bookings (car_id, renter_id, start_time, end_time, cost)
                VALUES (?, ?, ?, ?, ?)
            """, (car_id, renter_id, start, end, cost))

            booking_id = cursor.lastrowid

            #notify users
            self.notify(
                connection, car["owner_id"],
                f"Booking request #{booking_id} for {car['model']}."
            )

            self.notify(
                connection, renter_id,
                f"Booking request #{booking_id} sent."
            )

            #notify watchers
            self.notifyWatchers(connection, car_id, previous)

            return cost

    #get user bookings
    def getBookings(self, user_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT b.*, c.model, c.owner_id,
                       owner.email AS owner_email,
                       renter.email AS renter_email
                FROM bookings b
                JOIN cars c ON b.car_id = c.id
                JOIN users owner ON c.owner_id = owner.id
                JOIN users renter ON b.renter_id = renter.id
                WHERE c.owner_id = ? OR b.renter_id = ?
                ORDER BY b.id DESC
            """, (user_id, user_id)).fetchall()

    #confirm or cancel booking
    def updateBooking(self, user_id, booking_id, status):
        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            booking = connection.execute("""
                SELECT b.*, c.owner_id FROM bookings b
                JOIN cars c ON b.car_id = c.id
                WHERE b.id = ?
            """, (booking_id,)).fetchone()

            if booking is None:
                raise ValueError("Booking not found.")

            #check user and booking status
            if status == "confirmed":
                if booking["owner_id"] != user_id or booking["status"] != "pending":
                    raise ValueError("Only the owner can confirm a pending booking.")

            elif status == "cancelled":
                if user_id not in (booking["owner_id"], booking["renter_id"]):
                    raise ValueError("You cannot cancel this booking.")

                if booking["status"] not in ("pending", "confirmed") or booking["paid"]:
                    raise ValueError("This booking cannot be cancelled.")

            else:
                raise ValueError("Invalid booking status.")

            #get old watch states
            previous = self.getWatchStates(
                connection, booking["car_id"]
            )

            #update booking
            connection.execute(
                "UPDATE bookings SET status = ? WHERE id = ?",
                (status, booking_id)
            )

            #notify users
            message = f"Booking #{booking_id} has been {status}."

            self.notify(connection, booking["owner_id"], message)
            self.notify(connection, booking["renter_id"], message)

            #notify watchers
            self.notifyWatchers(
                connection, booking["car_id"], previous
            )

    #get notifications
    def getNotifications(self, user_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT * FROM notifications
                WHERE user_id = ? ORDER BY id DESC
            """, (user_id,)).fetchall()