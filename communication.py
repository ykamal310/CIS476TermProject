from abc import ABC, abstractmethod
from datetime import datetime

from listings import checkDates, isAvailable


#observer interface
class Observer(ABC):
    @abstractmethod
    def update(self, connection, car, previous):
        pass


#concrete observer
class CarWatcher(Observer):
    #init watcher
    def __init__(self, watch):
        self.watch = watch

    #check watch conditions
    def matches(self, connection, car):
        #check price
        if self.watch["max_price"] is not None:
            if car["price"] > self.watch["max_price"]:
                return False

        #check availability
        if self.watch["start_time"] is not None:
            start = self.watch["start_time"]
            end = self.watch["end_time"]

            if start < datetime.now().strftime("%Y-%m-%d %H:%M"):
                return False

            if not isAvailable(connection, car["id"], start, end):
                return False

        return True

    #notify renter
    def update(self, connection, car, previous):
        if not previous and self.matches(connection, car):
            message = (
                f"Watched car {car['model']} now meets your requirements. "
                f"Daily price: ${car['price'] / 100:.2f}."
            )

            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (self.watch["renter_id"], message))


#subject
class CarSubject:
    #attach observer
    def attach(self, connection, renter_id, car_id, start, end, max_price):
        cursor = connection.execute("""
            INSERT INTO watches
            (renter_id, car_id, start_time, end_time, max_price)
            VALUES (?, ?, ?, ?, ?)
        """, (renter_id, car_id, start, end, max_price))

        return cursor.lastrowid

    #detach observer
    def detach(self, connection, renter_id, watch_id):
        cursor = connection.execute("""
            DELETE FROM watches WHERE id = ? AND renter_id = ?
        """, (watch_id, renter_id))

        if cursor.rowcount == 0:
            raise ValueError("Watch not found.")

    #get observers
    def getObservers(self, connection, car_id):
        watches = connection.execute("""
            SELECT * FROM watches WHERE car_id = ?
        """, (car_id,)).fetchall()

        return [CarWatcher(watch) for watch in watches]

    #get current watch states
    def snapshot(self, connection, car_id):
        car = connection.execute(
            "SELECT * FROM cars WHERE id = ?", (car_id,)
        ).fetchone()

        if car is None:
            return {}

        return {
            observer.watch["id"]: observer.matches(connection, car)
            for observer in self.getObservers(connection, car_id)
        }

    #notify observers
    def notify(self, connection, car_id, previous):
        car = connection.execute(
            "SELECT * FROM cars WHERE id = ?", (car_id,)
        ).fetchone()

        if car is None:
            return

        for observer in self.getObservers(connection, car_id):
            observer.update(
                connection,
                car,
                previous.get(observer.watch["id"], False)
            )


#watch service
class WatchService:
    #init watch service
    def __init__(self, database, subject):
        self.database = database
        self.subject = subject

    #add watch
    def addWatch(self, renter_id, car_id, start=None, end=None, max_price=None):
        if max_price is not None and max_price <= 0:
            raise ValueError("Enter a valid maximum price.")

        if start is not None or end is not None:
            if start is None or end is None:
                raise ValueError("Enter both dates.")

            checkDates(start, end)

        if start is None and max_price is None:
            raise ValueError("Enter dates or a maximum price.")

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            #get car
            car = connection.execute(
                "SELECT * FROM cars WHERE id = ?", (car_id,)
            ).fetchone()

            if car is None:
                raise ValueError("Car not found.")

            if car["owner_id"] == renter_id:
                raise ValueError("You cannot watch your own car.")

            #check duplicate watch
            existing = connection.execute("""
                SELECT id FROM watches
                WHERE renter_id = ? AND car_id = ?
                AND start_time IS ? AND end_time IS ?
                AND max_price IS ?
            """, (renter_id, car_id, start, end, max_price)).fetchone()

            if existing is not None:
                raise ValueError("This watch already exists.")

            #attach observer
            watch_id = self.subject.attach(
                connection, renter_id, car_id,
                start, end, max_price
            )

            #check new watch
            watch = connection.execute(
                "SELECT * FROM watches WHERE id = ?", (watch_id,)
            ).fetchone()

            CarWatcher(watch).update(connection, car, False)

            return watch_id

    #get watches
    def getWatches(self, renter_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT w.*, c.model, c.price, c.location
                FROM watches w
                JOIN cars c ON w.car_id = c.id
                WHERE w.renter_id = ?
                ORDER BY w.id DESC
            """, (renter_id,)).fetchall()

    #remove watch
    def removeWatch(self, renter_id, watch_id):
        with self.database.connect() as connection:
            self.subject.detach(connection, renter_id, watch_id)


#message service
class MessageService:
    #init message service
    def __init__(self, database):
        self.database = database

    #send message
    def sendMessage(self, sender_id, email, message):
        email = email.strip().lower()
        message = message.strip()

        if not email or not message:
            raise ValueError("Enter a recipient and message.")

        with self.database.connect() as connection:
            #get recipient
            receiver = connection.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

            if receiver is None:
                raise ValueError("Recipient not found.")

            if receiver["id"] == sender_id:
                raise ValueError("You cannot message yourself.")

            sender = connection.execute(
                "SELECT email FROM users WHERE id = ?", (sender_id,)
            ).fetchone()

            if sender is None:
                raise ValueError("Sender not found.")

            #save message
            connection.execute("""
                INSERT INTO messages (sender_id, receiver_id, message)
                VALUES (?, ?, ?)
            """, (sender_id, receiver["id"], message))

            #notify recipient
            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (
                receiver["id"],
                f"New message from {sender['email']}."
            ))

    #get user messages
    def getMessages(self, user_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT m.*, sender.email AS sender_email,
                       receiver.email AS receiver_email
                FROM messages m
                JOIN users sender ON m.sender_id = sender.id
                JOIN users receiver ON m.receiver_id = receiver.id
                WHERE m.sender_id = ? OR m.receiver_id = ?
                ORDER BY m.id DESC
            """, (user_id, user_id)).fetchall()


#notification service
class NotificationService:
    #init notification service
    def __init__(self, database):
        self.database = database

    #mark notification as read
    def markAsRead(self, user_id, notification_id):
        with self.database.connect() as connection:
            cursor = connection.execute("""
                UPDATE notifications SET is_read = 1
                WHERE id = ? AND user_id = ?
            """, (notification_id, user_id))

            if cursor.rowcount == 0:
                raise ValueError("Notification not found.")

    #mark all notifications as read
    def markAllAsRead(self, user_id):
        with self.database.connect() as connection:
            connection.execute("""
                UPDATE notifications SET is_read = 1
                WHERE user_id = ?
            """, (user_id,))