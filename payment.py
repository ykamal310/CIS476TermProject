from abc import ABC, abstractmethod
from datetime import datetime


#payment interface
class PaymentService(ABC):
    @abstractmethod
    def pay(self, user_id, booking_id):
        pass


#real payment service
class RealPaymentService(PaymentService):
    #init payment service
    def __init__(self, database):
        self.database = database

    #process payment
    def pay(self, user_id, booking_id):
        with self.database.connect() as connection:
            #lock database
            connection.execute("BEGIN IMMEDIATE")

            #get booking
            booking = connection.execute("""
                SELECT b.*, c.owner_id, c.model
                FROM bookings b
                JOIN cars c ON b.car_id = c.id
                WHERE b.id = ?
            """, (booking_id,)).fetchone()

            if booking is None:
                raise ValueError("Booking not found.")

            #check booking renter
            if booking["renter_id"] != user_id:
                raise ValueError("Only the renter can make payment.")

            #check booking status
            if booking["status"] != "confirmed":
                raise ValueError("Booking must be confirmed first.")

            #check payment status
            if booking["paid"]:
                raise ValueError("This booking has already been paid.")

            #check booking date
            if booking["end_time"] <= datetime.now().strftime("%Y-%m-%d %H:%M"):
                raise ValueError("This booking has ended.")

            cost = booking["cost"]

            if cost <= 0:
                raise ValueError("Invalid payment amount.")

            #subtract renter balance
            cursor = connection.execute("""
                UPDATE users SET balance = balance - ?
                WHERE id = ? AND balance >= ?
            """, (cost, user_id, cost))

            if cursor.rowcount == 0:
                raise ValueError("Insufficient balance.")

            #add owner balance
            connection.execute("""
                UPDATE users SET balance = balance + ?
                WHERE id = ?
            """, (cost, booking["owner_id"]))

            #mark booking as paid
            connection.execute("""
                UPDATE bookings SET paid = 1 WHERE id = ?
            """, (booking_id,))

            #notify renter
            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (
                user_id,
                f"Payment of ${cost / 100:.2f} sent for booking #{booking_id}."
            ))

            #notify owner
            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (
                booking["owner_id"],
                f"Payment of ${cost / 100:.2f} received for booking #{booking_id}."
            ))

            return cost


#payment proxy
class PaymentProxy(PaymentService):
    #init proxy
    def __init__(self, service, session):
        self.service = service
        self.session = session

    #check user and process payment
    def pay(self, user_id, booking_id):
        if not self.session.isAuthenticated():
            raise ValueError("You must be logged in.")

        if self.session.getUserId() != user_id:
            raise ValueError("Invalid user session.")

        if booking_id <= 0:
            raise ValueError("Invalid booking.")

        #call real payment service
        return self.service.pay(user_id, booking_id)