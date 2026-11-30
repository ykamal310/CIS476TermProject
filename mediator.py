from abc import ABC, abstractmethod

from gui import LoginScreen, RegistrationScreen, RecoveryScreen
from final_dashboard import FinalDashboard


#mediator interface
class Mediator(ABC):
    @abstractmethod
    def notify(self, sender, event):
        pass


#concrete mediator
class UIMediator(Mediator):
    #init mediator and screens
    def __init__(self, auth):
        self.auth = auth
        self.session = auth.session

        self.loginScreen = LoginScreen(auth, self)
        self.registrationScreen = RegistrationScreen(auth, self)
        self.recoveryScreen = RecoveryScreen(auth, self)
        self.dashboardScreen = FinalDashboard(self)

        self.currentScreen = None

    #show screen
    def showScreen(self, screen):
        previous = self.currentScreen
        self.currentScreen = screen

        screen.show()

        if previous is not None and previous != screen:
            previous.hide()

    #start on login screen
    def start(self):
        self.showScreen(self.loginScreen)

    #handle screen events
    def notify(self, sender, event):
        if sender == self.loginScreen:
            if event == "register":
                self.loginScreen.password.clear()
                self.showScreen(self.registrationScreen)

            elif event == "recovery":
                self.loginScreen.password.clear()
                self.showScreen(self.recoveryScreen)

            elif event == "login":
                if self.session.isAuthenticated():
                    user = self.auth.database.getUser(
                        self.session.getEmail()
                    )

                    self.dashboardScreen.setUser(
                        user["email"],
                        user["balance"]
                    )

                    self.showScreen(self.dashboardScreen)

        elif sender == self.registrationScreen:
            if event == "back" or event == "registered":

                #clear registration fields
                screen = self.registrationScreen

                for field in [screen.email, screen.password, screen.confirm] + screen.questions + screen.answers:
                    field.clear()

                self.showScreen(self.loginScreen)

        elif sender == self.recoveryScreen:
            if event == "back" or event == "reset":

                #clear recovery fields
                self.recoveryScreen.email.clear()
                self.recoveryScreen.clearQuestions()

                self.showScreen(self.loginScreen)

        elif sender == self.dashboardScreen:
            if event == "logout":
                #clear session
                self.session.setUser(None, None)

                #clear dashboard
                self.dashboardScreen.clearUser()

                #clear login fields
                self.loginScreen.email.clear()
                self.loginScreen.password.clear()

                self.showScreen(self.loginScreen)