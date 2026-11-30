import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

from database import Database
from authentication import SessionManager
from listings import CarService
from booking import BookingService
from communication import (
    CarSubject, WatchService, MessageService, NotificationService
)
from payment import RealPaymentService, PaymentProxy
from history import HistoryService


#project tests
class ProjectTests(unittest.TestCase):
    #setup test database
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "test.db")

        self.session = SessionManager.getInstance()
        self.session.setUser(None, None)

        #create test users
        self.owner = self.db.createUser(
            "owner@example.com", "test", []
        )

        self.renter = self.db.createUser(
            "renter@example.com", "test", []
        )

        self.other = self.db.createUser(
            "other@example.com", "test", []
        )

        #init services
        self.subject = CarSubject()

        self.cars = CarService(self.db, self.subject)
        self.bookings = BookingService(self.db, self.subject)
        self.watches = WatchService(self.db, self.subject)
        self.messages = MessageService(self.db)
        self.notifications = NotificationService(self.db)
        self.history = HistoryService(self.db)

        self.payment = PaymentProxy(
            RealPaymentService(self.db), self.session
        )

        #create dates
        now = datetime.now()

        self.start = self.date(now + timedelta(days=1))
        self.end = self.date(now + timedelta(days=2))
        self.later = self.date(now + timedelta(days=3))

        #create car
        self.car = self.cars.createCar(
            self.owner, "Toyota Camry", 2024, 10000,
            "Dearborn", 5000, self.start, self.later
        )

    #delete test database
    def tearDown(self):
        self.session.setUser(None, None)
        self.temp.cleanup()

    #format date
    def date(self, value):
        return value.strftime("%Y-%m-%d %H:%M")

    #get booking id
    def bookingId(self):
        return self.bookings.getBookings(self.renter)[0]["id"]

    #get user balance
    def balance(self, email):
        return self.db.getUser(email)["balance"]

    #set past booking dates
    def endBooking(self, booking_id):
        now = datetime.now()

        start = self.date(now - timedelta(days=2))
        end = self.date(now - timedelta(days=1))

        with self.db.connect() as connection:
            connection.execute("""
                UPDATE bookings SET start_time = ?, end_time = ?
                WHERE id = ?
            """, (start, end, booking_id))

    #test builder and search
    def test_listings(self):
        car = self.cars.getCar(self.owner, self.car)

        self.assertEqual(car["model"], "Toyota Camry")
        self.assertEqual(car["price"], 5000)

        results = self.cars.searchCars(
            self.renter, "dearborn", self.start, self.end
        )

        self.assertEqual(len(results), 1)

        #check price filter
        results = self.cars.searchCars(
            self.renter, "Dearborn", self.start, self.end, 4000
        )

        self.assertEqual(len(results), 0)

        #check owner search
        results = self.cars.searchCars(
            self.owner, "Dearborn", self.start, self.end
        )

        self.assertEqual(len(results), 0)

        #check owner access
        with self.assertRaises(ValueError):
            self.cars.getCar(self.renter, self.car)

    #test booking conflicts
    def test_bookings(self):
        cost = self.bookings.bookCar(
            self.renter, self.car, self.start, self.end
        )

        self.assertEqual(cost, 5000)

        booking_id = self.bookingId()

        #check overlapping booking
        with self.assertRaises(ValueError):
            self.bookings.bookCar(
                self.other, self.car, self.start, self.end
            )

        #check renter confirmation
        with self.assertRaises(ValueError):
            self.bookings.updateBooking(
                self.renter, booking_id, "confirmed"
            )

        #confirm booking
        self.bookings.updateBooking(
            self.owner, booking_id, "confirmed"
        )

        #check back to back booking
        self.bookings.bookCar(
            self.other, self.car, self.end, self.later
        )

        #cancel first booking
        self.bookings.updateBooking(
            self.renter, booking_id, "cancelled"
        )

        #book cancelled period
        self.bookings.bookCar(
            self.other, self.car, self.start, self.end
        )

    #test concurrent bookings
    def test_concurrent_bookings(self):
        def reserve(user_id):
            try:
                self.bookings.bookCar(
                    user_id, self.car, self.start, self.end
                )
                return True

            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                reserve, [self.renter, self.other]
            ))

        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 1)

    #test availability
    def test_availability(self):
        periods = self.cars.getAvailability(
            self.owner, self.car
        )

        period_id = periods[0]["id"]

        #create booking
        self.bookings.bookCar(
            self.renter, self.car, self.start, self.end
        )

        #check removing booked period
        with self.assertRaises(ValueError):
            self.cars.removeAvailability(
                self.owner, self.car, period_id
            )

        #cancel booking
        self.bookings.updateBooking(
            self.renter, self.bookingId(), "cancelled"
        )

        #remove availability
        self.cars.removeAvailability(
            self.owner, self.car, period_id
        )

        results = self.cars.searchCars(
            self.renter, "", self.start, self.end
        )

        self.assertEqual(len(results), 0)

    #test observer
    def test_observer(self):
        watch_id = self.watches.addWatch(
            self.renter, self.car, self.start, self.end, 4000
        )

        #check watch not met
        self.assertEqual(
            len(self.bookings.getNotifications(self.renter)), 0
        )

        #lower car price
        self.cars.updateCar(
            self.owner, self.car, "Toyota Camry",
            2024, 10000, "Dearborn", 3500
        )

        self.assertEqual(
            len(self.bookings.getNotifications(self.renter)), 1
        )

        #check duplicate notification
        self.cars.updateCar(
            self.owner, self.car, "Toyota Camry",
            2024, 10000, "Dearborn", 3400
        )

        self.assertEqual(
            len(self.bookings.getNotifications(self.renter)), 1
        )

        #book watched car
        self.bookings.bookCar(
            self.other, self.car, self.start, self.end
        )

        booking_id = self.bookings.getBookings(self.other)[0]["id"]

        #cancel booking
        self.bookings.updateBooking(
            self.other, booking_id, "cancelled"
        )

        self.assertEqual(
            len(self.bookings.getNotifications(self.renter)), 2
        )

        #remove watch
        self.watches.removeWatch(self.renter, watch_id)

        self.assertEqual(
            len(self.watches.getWatches(self.renter)), 0
        )

    #test messages and notifications
    def test_messages(self):
        self.messages.sendMessage(
            self.renter, "owner@example.com", "Is the car available?"
        )

        messages = self.messages.getMessages(self.owner)

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["message"], "Is the car available?")

        #check other user messages
        self.assertEqual(
            len(self.messages.getMessages(self.other)), 0
        )

        #get notification
        notifications = self.bookings.getNotifications(self.owner)

        notification_id = notifications[0]["id"]

        #check notification access
        with self.assertRaises(ValueError):
            self.notifications.markAsRead(
                self.other, notification_id
            )

        self.notifications.markAsRead(
            self.owner, notification_id
        )

        self.assertEqual(
            self.bookings.getNotifications(self.owner)[0]["is_read"], 1
        )

    #test payment and rental history
    def test_payment_and_history(self):
        self.bookings.bookCar(
            self.renter, self.car, self.start, self.end
        )

        booking_id = self.bookingId()

        #check logged out payment
        with self.assertRaises(ValueError):
            self.payment.pay(self.renter, booking_id)

        #set renter session
        self.session.setUser(
            self.renter, "renter@example.com"
        )

        #check pending payment
        with self.assertRaises(ValueError):
            self.payment.pay(self.renter, booking_id)

        #confirm booking
        self.bookings.updateBooking(
            self.owner, booking_id, "confirmed"
        )

        #pay booking
        self.assertEqual(
            self.payment.pay(self.renter, booking_id), 5000
        )

        self.assertEqual(
            self.balance("renter@example.com"), 95000
        )

        self.assertEqual(
            self.balance("owner@example.com"), 105000
        )

        #check duplicate payment
        with self.assertRaises(ValueError):
            self.payment.pay(self.renter, booking_id)

        #check paid cancellation
        with self.assertRaises(ValueError):
            self.bookings.updateBooking(
                self.renter, booking_id, "cancelled"
            )

        #check early review
        with self.assertRaises(ValueError):
            self.history.addReview(
                self.renter, booking_id, 5
            )

        #simulate ended rental
        self.endBooking(booking_id)
        self.history.refreshEndedBookings()

        history = self.history.getHistory(self.renter)

        self.assertEqual(history[0]["status"], "completed")

        #add reviews
        self.history.addReview(
            self.renter, booking_id, 5, "Great car"
        )

        self.history.addReview(
            self.owner, booking_id, 4, "Good renter"
        )

        self.assertEqual(
            len(self.history.getReviews(self.renter)), 2
        )

        self.assertEqual(
            self.history.getAverageRating(self.owner), (5.0, 1)
        )

        #check duplicate review
        with self.assertRaises(ValueError):
            self.history.addReview(
                self.renter, booking_id, 5
            )

        #check other user review
        with self.assertRaises(ValueError):
            self.history.addReview(
                self.other, booking_id, 5
            )

    #test insufficient balance and expired booking
    def test_failed_payment(self):
        self.bookings.bookCar(
            self.renter, self.car, self.start, self.end
        )

        booking_id = self.bookingId()

        self.bookings.updateBooking(
            self.owner, booking_id, "confirmed"
        )

        self.session.setUser(
            self.renter, "renter@example.com"
        )

        #lower renter balance
        with self.db.connect() as connection:
            connection.execute("""
                UPDATE users SET balance = 100
                WHERE id = ?
            """, (self.renter,))

        #check insufficient balance
        with self.assertRaises(ValueError):
            self.payment.pay(self.renter, booking_id)

        self.assertEqual(
            self.balance("owner@example.com"), 100000
        )

        self.assertEqual(
            self.balance("renter@example.com"), 100
        )

        #simulate expired booking
        self.endBooking(booking_id)

        #check expired payment
        with self.assertRaises(ValueError):
            self.payment.pay(self.renter, booking_id)

        self.history.refreshEndedBookings()

        history = self.history.getHistory(self.renter)

        self.assertEqual(history[0]["status"], "cancelled")


#run tests
if __name__ == "__main__":
    unittest.main()