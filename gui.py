from PyQt5.QtCore import QDateTime
from PyQt5.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton, QFormLayout, QVBoxLayout,
    QHBoxLayout, QMessageBox, QTabWidget, QTableWidget, QHeaderView,
    QDateTimeEdit, QSpinBox, QTextEdit
)


#create hidden password field
def passwordInput():
    field = QLineEdit()
    field.setEchoMode(QLineEdit.Password)
    return field


#login screen
class LoginScreen(QWidget):
    #init login screen
    def __init__(self, auth, mediator):
        super().__init__()
        self.auth = auth
        self.mediator = mediator
        self.setupGUI()

    #setup login gui
    def setupGUI(self):
        self.setWindowTitle("DriveShare - Login")
        self.resize(400, 200)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("DriveShare Login"))

        #create input fields
        form = QFormLayout()
        self.email = QLineEdit()
        self.password = passwordInput()

        form.addRow("Email:", self.email)
        form.addRow("Password:", self.password)
        layout.addLayout(form)

        #create login button
        login = QPushButton("Login")
        login.clicked.connect(self.login)
        self.password.returnPressed.connect(self.login)
        layout.addWidget(login)

        #create register button
        register = QPushButton("Register")
        register.clicked.connect(
            lambda: self.mediator.notify(self, "register")
        )
        layout.addWidget(register)

        #create recovery button
        recovery = QPushButton("Forgot Password")
        recovery.clicked.connect(
            lambda: self.mediator.notify(self, "recovery")
        )
        layout.addWidget(recovery)

    #login user
    def login(self):
        try:
            self.auth.login(
                self.email.text(),
                self.password.text()
            )

        except ValueError as error:
            QMessageBox.warning(self, "Login Failed", str(error))
            return

        self.password.clear()
        QMessageBox.information(self, "Login", "Login successful.")

        #notify mediator
        self.mediator.notify(self, "login")


#registration screen
class RegistrationScreen(QWidget):
    #init registration screen
    def __init__(self, auth, mediator):
        super().__init__()
        self.auth = auth
        self.mediator = mediator
        self.setupGUI()

    #setup registration gui
    def setupGUI(self):
        self.setWindowTitle("DriveShare - Registration")
        self.resize(520, 390)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Create a DriveShare Account"))

        #create input fields
        form = QFormLayout()

        self.email = QLineEdit()
        self.password = passwordInput()
        self.confirm = passwordInput()

        form.addRow("Email:", self.email)
        form.addRow("Password:", self.password)
        form.addRow("Confirm Password:", self.confirm)

        layout.addLayout(form)

        layout.addWidget(
            QLabel("Enter three different security questions and answers.")
        )

        #create security question fields
        questions = QFormLayout()

        self.questions = []
        self.answers = []

        for i in range(3):
            question = QLineEdit()
            answer = passwordInput()

            self.questions.append(question)
            self.answers.append(answer)

            questions.addRow(f"Question {i + 1}:", question)
            questions.addRow(f"Answer {i + 1}:", answer)

        layout.addLayout(questions)

        #create register button
        register = QPushButton("Register")
        register.clicked.connect(self.register)
        layout.addWidget(register)

        #create back button
        back = QPushButton("Back to Login")
        back.clicked.connect(
            lambda: self.mediator.notify(self, "back")
        )
        layout.addWidget(back)

    #register user
    def register(self):
        #check passwords match
        if self.password.text() != self.confirm.text():
            QMessageBox.warning(
                self, "Registration Failed", "Passwords do not match."
            )
            return

        #get questions and answers
        questions = [(question.text(), answer.text())
                     for question, answer in zip(self.questions, self.answers)]

        #create account
        try:
            self.auth.register(
                self.email.text(),
                self.password.text(),
                questions
            )

        except ValueError as error:
            QMessageBox.warning(self, "Registration Failed", str(error))
            return

        QMessageBox.information(
            self, "Registration", "Account created successfully."
        )

        #clear input fields
        for field in [self.email, self.password, self.confirm] + self.questions + self.answers:
            field.clear()

        #notify mediator
        self.mediator.notify(self, "registered")


#password recovery screen
class RecoveryScreen(QWidget):
    #init recovery screen
    def __init__(self, auth, mediator):
        super().__init__()
        self.auth = auth
        self.mediator = mediator
        self.setupGUI()

    #setup recovery gui
    def setupGUI(self):
        self.setWindowTitle("DriveShare - Password Recovery")
        self.resize(520, 340)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Recover Your Password"))

        #create email field
        self.email = QLineEdit()

        form = QFormLayout()
        form.addRow("Email:", self.email)
        layout.addLayout(form)

        #create load questions button
        load = QPushButton("Load Security Questions")
        load.clicked.connect(self.loadQuestions)
        layout.addWidget(load)

        #create question fields
        self.questionLabels = []
        self.answers = []

        questions = QFormLayout()

        for i in range(3):
            label = QLabel(f"Question {i + 1}:")
            label.setWordWrap(True)

            answer = passwordInput()

            self.questionLabels.append(label)
            self.answers.append(answer)

            questions.addRow(label, answer)

        #create new password fields
        self.password = passwordInput()
        self.confirm = passwordInput()

        questions.addRow("New Password:", self.password)
        questions.addRow("Confirm Password:", self.confirm)

        layout.addLayout(questions)

        #create reset button
        self.resetButton = QPushButton("Reset Password")
        self.resetButton.clicked.connect(self.resetPassword)
        layout.addWidget(self.resetButton)

        #create back button
        back = QPushButton("Back to Login")
        back.clicked.connect(
            lambda: self.mediator.notify(self, "back")
        )
        layout.addWidget(back)

        self.email.textChanged.connect(self.clearQuestions)

        self.clearQuestions()

    #clear security questions
    def clearQuestions(self):
        self.loadedEmail = None

        for i, (label, answer) in enumerate(
            zip(self.questionLabels, self.answers), 1
        ):
            label.setText(f"Question {i}:")
            answer.clear()
            answer.setEnabled(False)

        #clear password fields
        for field in (self.password, self.confirm):
            field.clear()
            field.setEnabled(False)

        self.resetButton.setEnabled(False)

    #load user security questions
    def loadQuestions(self):
        self.clearQuestions()

        try:
            questions = self.auth.getQuestions(self.email.text())

        except ValueError as error:
            QMessageBox.warning(self, "Recovery Failed", str(error))
            return

        self.loadedEmail = self.email.text().strip().lower()

        #show questions
        for label, answer, question in zip(
            self.questionLabels, self.answers, questions
        ):
            label.setText(question)
            answer.setEnabled(True)

        #enable password fields
        self.password.setEnabled(True)
        self.confirm.setEnabled(True)
        self.resetButton.setEnabled(True)

    #reset password
    def resetPassword(self):
        #check email
        if self.loadedEmail != self.email.text().strip().lower():
            return

        #check passwords match
        if self.password.text() != self.confirm.text():
            QMessageBox.warning(
                self, "Recovery Failed", "Passwords do not match."
            )
            return

        #check answers and reset password
        try:
            self.auth.resetPassword(
                self.loadedEmail,
                [a.text() for a in self.answers],
                self.password.text()
            )

        except ValueError as error:
            QMessageBox.warning(self, "Recovery Failed", str(error))
            return

        QMessageBox.information(
            self, "Password Recovery", "Password reset successfully."
        )

        self.clearQuestions()

        #notify mediator
        self.mediator.notify(self, "reset")


#main dashboard screen
class DashboardScreen(QWidget):
    #init dashboard
    def __init__(self, mediator):
        super().__init__()
        self.mediator = mediator
        self.setupGUI()

    #setup dashboard gui
    def setupGUI(self):
        self.setWindowTitle("DriveShare - Dashboard")
        self.resize(1000, 650)

        layout = QVBoxLayout(self)

        #create header
        header = QHBoxLayout()
        header.addWidget(QLabel("DriveShare Dashboard"))
        header.addStretch()

        #create user and balance labels
        self.userLabel = QLabel("User: --")
        self.balanceLabel = QLabel("Balance: --")

        header.addWidget(self.userLabel)
        header.addWidget(self.balanceLabel)

        #create logout button
        logout = QPushButton("Logout")
        logout.clicked.connect(
            lambda: self.mediator.notify(self, "logout")
        )
        header.addWidget(logout)

        layout.addLayout(header)

        layout.addWidget(
            QLabel("Dashboard preview - features will be connected in later phases.")
        )

        #create dashboard tabs
        tabs = QTabWidget()

        tabs.addTab(self.searchTab(), "Search Cars")
        tabs.addTab(self.ownerTab(), "My Cars")

        tabs.addTab(
            self.tableTab(
                ["Car", "Start", "End", "Total", "Status", "Paid"],
                ["Confirm Booking", "Cancel Booking", "Make Payment"]
            ),
            "Bookings"
        )

        tabs.addTab(
            self.tableTab(
                ["Car", "Desired Start", "Desired End", "Maximum Price"],
                ["Remove Watch"]
            ),
            "Watchlist"
        )

        tabs.addTab(self.messagesTab(), "Messages")

        tabs.addTab(
            self.tableTab(
                ["Date", "Notification", "Read"],
                ["Mark as Read"]
            ),
            "Notifications"
        )

        layout.addWidget(tabs)

    #set user info
    def setUser(self, email, balance):
        self.userLabel.setText(f"User: {email}")
        self.balanceLabel.setText(f"Balance: ${balance / 100:.2f}")

    #create table
    def makeTable(self, columns):
        table = QTableWidget(0, len(columns))

        table.setHorizontalHeaderLabels(columns)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)

        return table

    #create buttons
    def addButtons(self, layout, names):
        row = QHBoxLayout()

        for name in names:
            button = QPushButton(name)
            button.setEnabled(False)
            row.addWidget(button)

        row.addStretch()
        layout.addLayout(row)

    #create tab with table
    def tableTab(self, columns, buttons):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        layout.addWidget(self.makeTable(columns))
        self.addButtons(layout, buttons)

        return tab

    #create search tab
    def searchTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        form = QFormLayout()

        #create location field
        location = QLineEdit()
        location.setPlaceholderText("City or pickup location")

        #create date fields
        start = QDateTimeEdit(QDateTime.currentDateTime())
        end = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))

        start.setCalendarPopup(True)
        end.setCalendarPopup(True)

        #create price field
        price = QSpinBox()
        price.setRange(0, 10000)
        price.setPrefix("$")
        price.setSpecialValueText("Any price")

        #add fields to form
        form.addRow("Location:", location)
        form.addRow("Start:", start)
        form.addRow("End:", end)
        form.addRow("Maximum Daily Price:", price)

        layout.addLayout(form)

        #create search button
        self.addButtons(layout, ["Search"])

        #create search results table
        layout.addWidget(
            self.makeTable(["Model", "Year", "Mileage", "Location", "Price/Day"])
        )

        #create watch and book buttons
        self.addButtons(layout, ["Watch Car", "Book Car"])

        return tab

    #create owner tab
    def ownerTab(self):
        return self.tableTab(
            ["Model", "Year", "Mileage", "Location", "Price/Day"],
            ["Add Car", "Edit Car", "Manage Availability"]
        )

    #create messages tab
    def messagesTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        #create messages table
        layout.addWidget(
            self.makeTable(["Sender", "Recipient", "Message", "Date"])
        )

        #create message fields
        form = QFormLayout()

        recipient = QLineEdit()
        message = QTextEdit()
        message.setMaximumHeight(100)

        form.addRow("Recipient Email:", recipient)
        form.addRow("Message:", message)

        layout.addLayout(form)

        #create send button
        self.addButtons(layout, ["Send Message"])

        return tab