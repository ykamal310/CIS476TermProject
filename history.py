from datetime import datetime


#rental history and review service
class HistoryService:
    #init history service
    def __init__(self, database):
        self.database = database
        self.initialize()

    #create reviews table
    def initialize(self):
        with self.database.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY,
                    booking_id INTEGER NOT NULL REFERENCES bookings(id),
                    reviewer_id INTEGER NOT NULL REFERENCES users(id),
                    reviewee_id INTEGER NOT NULL REFERENCES users(id),
                    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                    comment TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(booking_id, reviewer_id),
                    CHECK(reviewer_id != reviewee_id)
                )
            """)

    #complete or cancel ended bookings
    def refreshEndedBookings(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            bookings = connection.execute("""
                SELECT b.*, c.owner_id
                FROM bookings b
                JOIN cars c ON b.car_id = c.id
                WHERE b.status IN ('pending', 'confirmed')
                AND b.end_time <= ?
            """, (now,)).fetchall()

            for booking in bookings:
                #check payment
                if booking["status"] == "confirmed" and booking["paid"]:
                    status = "completed"
                else:
                    status = "cancelled"

                #update booking
                connection.execute("""
                    UPDATE bookings SET status = ?
                    WHERE id = ?
                """, (status, booking["id"]))

                #notify users
                message = f"Booking #{booking['id']} has been {status}."

                connection.executemany("""
                    INSERT INTO notifications (user_id, message)
                    VALUES (?, ?)
                """, [
                    (booking["owner_id"], message),
                    (booking["renter_id"], message)
                ])

    #get rental history
    def getHistory(self, user_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT b.*, c.model, c.owner_id,
                       owner.email AS owner_email,
                       renter.email AS renter_email,
                       r.id AS review_id
                FROM bookings b
                JOIN cars c ON b.car_id = c.id
                JOIN users owner ON c.owner_id = owner.id
                JOIN users renter ON b.renter_id = renter.id
                LEFT JOIN reviews r ON r.booking_id = b.id
                    AND r.reviewer_id = ?
                WHERE (c.owner_id = ? OR b.renter_id = ?)
                AND b.status IN ('completed', 'cancelled')
                ORDER BY b.end_time DESC
            """, (user_id, user_id, user_id)).fetchall()

    #add review
    def addReview(self, user_id, booking_id, rating, comment=""):
        if not isinstance(rating, int) or rating < 1 or rating > 5:
            raise ValueError("Rating must be between 1 and 5.")

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            #get booking
            booking = connection.execute("""
                SELECT b.*, c.owner_id
                FROM bookings b
                JOIN cars c ON b.car_id = c.id
                WHERE b.id = ?
            """, (booking_id,)).fetchone()

            if booking is None:
                raise ValueError("Booking not found.")

            #check booking status
            if booking["status"] != "completed" or not booking["paid"]:
                raise ValueError("Only completed rentals can be reviewed.")

            #get other user
            if user_id == booking["owner_id"]:
                reviewee_id = booking["renter_id"]

            elif user_id == booking["renter_id"]:
                reviewee_id = booking["owner_id"]

            else:
                raise ValueError("You cannot review this booking.")

            #check existing review
            existing = connection.execute("""
                SELECT id FROM reviews
                WHERE booking_id = ? AND reviewer_id = ?
            """, (booking_id, user_id)).fetchone()

            if existing is not None:
                raise ValueError("You have already reviewed this rental.")

            #save review
            connection.execute("""
                INSERT INTO reviews
                (booking_id, reviewer_id, reviewee_id, rating, comment)
                VALUES (?, ?, ?, ?, ?)
            """, (
                booking_id, user_id, reviewee_id,
                rating, comment.strip()
            ))

            #notify other user
            connection.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (?, ?)
            """, (
                reviewee_id,
                f"You received a {rating}/5 review for booking #{booking_id}."
            ))

    #get reviews
    def getReviews(self, user_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT r.*, c.model,
                       reviewer.email AS reviewer_email,
                       reviewee.email AS reviewee_email
                FROM reviews r
                JOIN bookings b ON r.booking_id = b.id
                JOIN cars c ON b.car_id = c.id
                JOIN users reviewer ON r.reviewer_id = reviewer.id
                JOIN users reviewee ON r.reviewee_id = reviewee.id
                WHERE r.reviewer_id = ? OR r.reviewee_id = ?
                ORDER BY r.id DESC
            """, (user_id, user_id)).fetchall()

    #get average rating
    def getAverageRating(self, user_id):
        with self.database.connect() as connection:
            result = connection.execute("""
                SELECT AVG(rating) AS average, COUNT(*) AS total
                FROM reviews
                WHERE reviewee_id = ?
            """, (user_id,)).fetchone()

            return result["average"], result["total"]