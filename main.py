import argparse
import sys

from PyQt5.QtWidgets import QApplication
from authentication import AuthenticationService
from database import Database
from gui import LoginScreen, RegistrationScreen, RecoveryScreen, DashboardScreen


#main program
def main():
    #get screen argument
    parser = argparse.ArgumentParser(description="DriveShare Phase 1")

    parser.add_argument(
        "screen",
        nargs="?",
        default="login",
        choices=["login", "register", "recovery", "dashboard"]
    )

    args = parser.parse_args()

    #init app, database and authentication
    app = QApplication([sys.argv[0]])
    auth = AuthenticationService(Database())

    #select screen
    if args.screen == "register":
        window = RegistrationScreen(auth)

    elif args.screen == "recovery":
        window = RecoveryScreen(auth)

    elif args.screen == "dashboard":
        window = DashboardScreen()

    else:
        window = LoginScreen(auth)

    #show window
    window.show()

    return app.exec_()


#run program
if __name__ == "__main__":
    sys.exit(main())