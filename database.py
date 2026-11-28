import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Database:
    #init database
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path(__file__).with_name("driveshare.db")
        self.initialize()

    #connect database, enable foreign keys
    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    #create database tables
    def initialize(self):
        with self.connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    balance INTEGER NOT NULL DEFAULT 100000 CHECK(balance >= 0)
                );

                CREATE TABLE IF NOT EXISTS security_questions (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    question_number INTEGER NOT NULL CHECK(question_number BETWEEN 1 AND 3),
                    question TEXT NOT NULL,
                    answer_hash TEXT NOT NULL,
                    PRIMARY KEY(user_id, question_number)
                );

                CREATE TABLE IF NOT EXISTS cars (
                    id INTEGER PRIMARY KEY,
                    owner_id INTEGER NOT NULL REFERENCES users(id),
                    model TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    mileage INTEGER NOT NULL CHECK(mileage >= 0),
                    location TEXT NOT NULL,
                    price INTEGER NOT NULL CHECK(price > 0),
                    description TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS availability (
                    id INTEGER PRIMARY KEY,
                    car_id INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    CHECK(start_time < end_time)
                );

                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY,
                    car_id INTEGER NOT NULL REFERENCES cars(id),
                    renter_id INTEGER NOT NULL REFERENCES users(id),
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    cost INTEGER NOT NULL CHECK(cost >= 0),
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending', 'confirmed', 'cancelled', 'completed')),
                    paid INTEGER NOT NULL DEFAULT 0 CHECK(paid IN (0, 1)),
                    CHECK(start_time < end_time)
                );

                CREATE TABLE IF NOT EXISTS watches (
                    id INTEGER PRIMARY KEY,
                    renter_id INTEGER NOT NULL REFERENCES users(id),
                    car_id INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
                    start_time TEXT,
                    end_time TEXT,
                    max_price INTEGER CHECK(max_price > 0),
                    CHECK((start_time IS NULL AND end_time IS NULL) OR
                          (start_time IS NOT NULL AND end_time IS NOT NULL AND start_time < end_time)),
                    CHECK(start_time IS NOT NULL OR max_price IS NOT NULL)
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY,
                    sender_id INTEGER NOT NULL REFERENCES users(id),
                    receiver_id INTEGER NOT NULL REFERENCES users(id),
                    message TEXT NOT NULL,
                    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id),
                    message TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0, 1)),
                    timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS booking_car_dates
                    ON bookings(car_id, start_time, end_time);
            """)

    #create user
    def createUser(self, email, password_hash, questions):
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (email, password_hash)
            )

            user_id = cursor.lastrowid

            #add security questions
            connection.executemany(
                "INSERT INTO security_questions VALUES (?, ?, ?, ?)",
                [(user_id, i, question, answer_hash)
                 for i, (question, answer_hash) in enumerate(questions, 1)]
            )

            return user_id

    #get user by email
    def getUser(self, email):
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

    #get security questions
    def getSecurityQuestions(self, user_id):
        with self.connect() as connection:
            return connection.execute(
                "SELECT question, answer_hash FROM security_questions "
                "WHERE user_id = ? ORDER BY question_number", (user_id,)
            ).fetchall()

    #update user password
    def updatePassword(self, user_id, password_hash):
        with self.connect() as connection:
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (password_hash, user_id)
            )