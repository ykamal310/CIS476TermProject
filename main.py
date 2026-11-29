import sys

from PyQt5.QtWidgets import QApplication
from authentication import AuthenticationService
from database import Database
from mediator import UIMediator


#main program
def main():
    #init app
    app = QApplication(sys.argv)

    #init database and authentication
    database = Database()
    auth = AuthenticationService(database)

    #init mediator
    mediator = UIMediator(auth)
    mediator.start()

    return app.exec_()


#run program
if __name__ == "__main__":
    sys.exit(main())