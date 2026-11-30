import tempfile
import unittest
from pathlib import Path

from authentication import AuthenticationService, SessionManager, verifyValue
from database import Database


#authentication tests
class AuthenticationTests(unittest.TestCase):

    #setup test database
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.temp.name) / "test.db")
        self.auth = AuthenticationService(self.db)

        self.session = SessionManager.getInstance()
        self.session.setUser(None, None)

        self.email = "test@example.com"

        self.questions = [
            ("Question one?", "Alpha"),
            ("Question two?", "Beta"),
            ("Question three?", "Gamma")
        ]

        self.user_id = self.auth.register(
            self.email,
            "password123",
            self.questions
        )

    #delete test database
    def tearDown(self):
        self.session.setUser(None, None)
        self.temp.cleanup()

    #test password hashing
    def test_database_and_hashes(self):
        user = self.db.getUser(self.email)

        self.assertEqual(user["balance"], 100000)
        self.assertNotEqual(user["password_hash"], "password123")

        self.assertTrue(
            verifyValue("password123", user["password_hash"])
        )

        #check security answers
        questions = self.db.getSecurityQuestions(self.user_id)

        self.assertEqual(len(questions), 3)

        self.assertTrue(
            verifyValue("alpha", questions[0]["answer_hash"])
        )

    #test singleton and login
    def test_singleton_and_login(self):
        self.assertIs(
            SessionManager.getInstance(),
            SessionManager()
        )

        session = self.auth.login(
            self.email, "password123"
        )

        self.assertEqual(session.getUserId(), self.user_id)
        self.assertEqual(session.getEmail(), self.email)
        self.assertTrue(session.isAuthenticated())

        #check incorrect password
        with self.assertRaises(ValueError):
            self.auth.login(self.email, "wrongpassword")

    #test invalid registration
    def test_invalid_registration(self):

        #check duplicate email
        with self.assertRaises(ValueError):
            self.auth.register(
                self.email, "password123", self.questions
            )

        #check invalid email
        with self.assertRaises(ValueError):
            self.auth.register(
                "invalid", "password123", self.questions
            )

        #check short password
        with self.assertRaises(ValueError):
            self.auth.register(
                "new@example.com", "short", self.questions
            )

        #check missing questions
        with self.assertRaises(ValueError):
            self.auth.register(
                "new@example.com", "password123",
                self.questions[:2]
            )

    #test password recovery
    def test_recovery_chain(self):

        #check incorrect answers
        for i in range(3):
            answers = ["Alpha", "Beta", "Gamma"]
            answers[i] = "wrong"

            with self.assertRaises(ValueError):
                self.auth.resetPassword(
                    self.email, answers, "newPassword123"
                )

        #reset password
        self.auth.resetPassword(
            self.email,
            ["Alpha", "Beta", "Gamma"],
            "newPassword123"
        )

        #check old password
        with self.assertRaises(ValueError):
            self.auth.login(self.email, "password123")

        #check new password
        self.auth.login(self.email, "newPassword123")


#run tests
if __name__ == "__main__":
    unittest.main()