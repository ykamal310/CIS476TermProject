import hashlib
import hmac
import re
import secrets
import sqlite3
from abc import ABC, abstractmethod
from threading import Lock


ITERATIONS = 600000


#hash password or answer
def hashValue(value):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", value.encode(), salt, ITERATIONS
    )

    return f"{ITERATIONS}${salt.hex()}${digest.hex()}"


#check hashed value
def verifyValue(value, stored_hash):
    iterations, salt, digest = stored_hash.split("$")

    actual = hashlib.pbkdf2_hmac(
        "sha256", value.encode(), bytes.fromhex(salt), int(iterations)
    )

    return hmac.compare_digest(actual, bytes.fromhex(digest))


#singleton pattern
class SessionManager:
    _instance = None
    _lock = Lock()

    #create one instance
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._user_id = None
                cls._instance._email = None

            return cls._instance

    #get instance
    @classmethod
    def getInstance(cls):
        return cls()

    #set current user
    def setUser(self, user_id, email):
        self._user_id = user_id
        self._email = email

    #get user id
    def getUserId(self):
        return self._user_id

    #get user email
    def getEmail(self):
        return self._email

    #check if user is logged in
    def isAuthenticated(self):
        return self._user_id is not None


#chain of responsibility pattern
class SecurityHandler(ABC):
    #init handler
    def __init__(self):
        self.nextHandler = None

    #set next handler
    def setNext(self, handler):
        self.nextHandler = handler
        return handler

    #abstract handle method
    @abstractmethod
    def handle(self, answers):
        pass


#concrete security handler
class QuestionHandler(SecurityHandler):
    #init question handler
    def __init__(self, index, answer_hash):
        super().__init__()
        self.index = index
        self.answer_hash = answer_hash

    #check security answer
    def handle(self, answers):
        answer = answers[self.index].strip().casefold()

        if not verifyValue(answer, self.answer_hash):
            return False

        #go to next handler
        if self.nextHandler is not None:
            return self.nextHandler.handle(answers)

        return True


#user authentication
class AuthenticationService:
    #init authentication
    def __init__(self, database):
        self.database = database
        self.session = SessionManager.getInstance()

    #register user
    def register(self, email, password, questions):
        email = email.strip().lower()

        #check email
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise ValueError("Enter a valid email address.")

        #check password
        self.validatePassword(password)

        #check number of questions
        if len(questions) != 3:
            raise ValueError("Exactly three security questions are required.")

        #clean questions and answers
        cleaned = [(question.strip(), answer.strip().casefold())
                   for question, answer in questions]

        #check empty questions and answers
        if any(not question or not answer for question, answer in cleaned):
            raise ValueError("Fill in all three security questions and answers.")

        #check duplicate questions
        if len({question.casefold() for question, answer in cleaned}) != 3:
            raise ValueError("Use three different security questions.")

        #check existing user
        if self.database.getUser(email) is not None:
            raise ValueError("An account with this email already exists.")

        #hash security answers
        hashed_questions = [(question, hashValue(answer))
                            for question, answer in cleaned]

        #create user
        try:
            return self.database.createUser(
                email, hashValue(password), hashed_questions
            )

        except sqlite3.IntegrityError as error:
            raise ValueError(
                "Could not create account. The email may already exist."
            ) from error

    #login user
    def login(self, email, password):
        user = self.database.getUser(email.strip().lower())

        #check login info
        if user is None or not verifyValue(password, user["password_hash"]):
            raise ValueError("Incorrect email or password.")

        #set session
        self.session.setUser(user["id"], user["email"])

        return self.session

    #get user security questions
    def getQuestions(self, email):
        user = self.database.getUser(email.strip().lower())

        if user is None:
            raise ValueError("Account not found.")

        questions = self.database.getSecurityQuestions(user["id"])

        if len(questions) != 3:
            raise ValueError("Account does not have three security questions.")

        return [row["question"] for row in questions]

    #reset user password
    def resetPassword(self, email, answers, new_password):
        self.validatePassword(new_password)

        #check answers
        if len(answers) != 3 or any(not answer.strip() for answer in answers):
            raise ValueError("Answer all three security questions.")

        #get user
        user = self.database.getUser(email.strip().lower())

        if user is None:
            raise ValueError("Account not found.")

        #get security questions
        questions = self.database.getSecurityQuestions(user["id"])

        if len(questions) != 3:
            raise ValueError("Account does not have three security questions.")

        #create handlers
        first = QuestionHandler(0, questions[0]["answer_hash"])
        second = QuestionHandler(1, questions[1]["answer_hash"])
        third = QuestionHandler(2, questions[2]["answer_hash"])

        #build chain
        first.setNext(second).setNext(third)

        #check chain
        if not first.handle(answers):
            raise ValueError("One or more security answers are incorrect.")

        #update password
        self.database.updatePassword(
            user["id"], hashValue(new_password)
        )

    #check password length
    @staticmethod
    def validatePassword(password):
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")