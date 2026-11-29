from PyQt5.QtCore import QDateTime, QDate
from PyQt5.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton, QFormLayout,
    QVBoxLayout, QHBoxLayout, QMessageBox, QTabWidget,
    QTableWidget, QTableWidgetItem, QDateTimeEdit,
    QSpinBox, QDoubleSpinBox, QDialog
)

from gui import DashboardScreen
from listings import CarService
from booking import BookingService


DATE_FORMAT = "yyyy-MM-dd HH:mm"


#create date fields
def dateFields():
    start = QDateTimeEdit(QDateTime.currentDateTime().addDays(1))
    end = QDateTimeEdit(QDateTime.currentDateTime().addDays(2))

    for field in (start, end):
        field.setCalendarPopup(True)
        field.setDisplayFormat(DATE_FORMAT)

    return start, end


#get date
def getDate(field):
    return field.dateTime().toString(DATE_FORMAT)


#fill table
def fillTable(table, rows):
    table.setRowCount(len(rows))

    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            table.setItem(i, j, QTableWidgetItem(str(value)))

    table.clearSelection()


#get selected id
def selectedId(table):
    rows = table.selectionModel().selectedRows()

    if not rows:
        raise ValueError("Select a row first.")

    return int(table.item(rows[0].row(), 0).text())


#create buttons
def actionButtons(layout, buttons):
    row = QHBoxLayout()

    for text, action in buttons:
        button = QPushButton(text)

        if action is None:
            button.setEnabled(False)
        else:
            button.clicked.connect(action)

        row.addWidget(button)

    row.addStretch()
    layout.addLayout(row)


#add and edit car dialog
class CarDialog(QDialog):
    #init dialog
    def __init__(self, service, owner_id, car=None, parent=None):
        super().__init__(parent)

        self.service = service
        self.owner_id = owner_id
        self.car = car

        self.setupGUI()

    #setup car form
    def setupGUI(self):
        self.setWindowTitle("Add Car" if self.car is None else "Edit Car")
        self.resize(450, 300)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        #create car fields
        self.model = QLineEdit()

        self.year = QSpinBox()
        self.year.setRange(1900, QDate.currentDate().year() + 1)
        self.year.setValue(QDate.currentDate().year())

        self.mileage = QSpinBox()
        self.mileage.setRange(0, 2000000)

        self.location = QLineEdit()

        self.price = QDoubleSpinBox()
        self.price.setRange(0.01, 10000)
        self.price.setPrefix("$")
        self.price.setValue(50)

        self.description = QLineEdit()

        #add fields
        form.addRow("Model:", self.model)
        form.addRow("Year:", self.year)
        form.addRow("Mileage:", self.mileage)
        form.addRow("Pickup Location:", self.location)
        form.addRow("Daily Price:", self.price)
        form.addRow("Description (Optional):", self.description)

        #add dates for new car
        if self.car is None:
            self.start, self.end = dateFields()

            form.addRow("Available From:", self.start)
            form.addRow("Available Until:", self.end)

        else:
            #load existing car
            self.model.setText(self.car["model"])
            self.year.setValue(self.car["year"])
            self.mileage.setValue(self.car["mileage"])
            self.location.setText(self.car["location"])
            self.price.setValue(self.car["price"] / 100)
            self.description.setText(self.car["description"] or "")

        layout.addLayout(form)

        #create buttons
        actionButtons(layout, [
            ("Save", self.saveCar),
            ("Cancel", self.reject)
        ])

    #save car
    def saveCar(self):
        model = self.model.text()
        year = self.year.value()
        mileage = self.mileage.value()
        location = self.location.text()
        price = round(self.price.value() * 100)
        description = self.description.text()

        try:
            #create new car
            if self.car is None:
                self.service.createCar(
                    self.owner_id, model, year, mileage,
                    location, price, getDate(self.start),
                    getDate(self.end), description
                )

            #update existing car
            else:
                self.service.updateCar(
                    self.owner_id, self.car["id"], model, year,
                    mileage, location, price, description
                )

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))
            return

        self.accept()


#availability dialog
class AvailabilityDialog(QDialog):
    #init dialog
    def __init__(self, service, owner_id, car_id, parent=None):
        super().__init__(parent)

        self.service = service
        self.owner_id = owner_id
        self.car_id = car_id

        self.setupGUI()
        self.refresh()

    #setup availability gui
    def setupGUI(self):
        self.setWindowTitle("Manage Availability")
        self.resize(600, 350)

        layout = QVBoxLayout(self)

        #create table
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ID", "Start", "End"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self.table)

        #create date fields
        self.start, self.end = dateFields()

        form = QFormLayout()
        form.addRow("Start:", self.start)
        form.addRow("End:", self.end)

        layout.addLayout(form)

        #create buttons
        actionButtons(layout, [
            ("Add Availability", self.addAvailability),
            ("Remove Selected", self.removeAvailability),
            ("Close", self.accept)
        ])

    #refresh availability
    def refresh(self):
        periods = self.service.getAvailability(
            self.owner_id, self.car_id
        )

        fillTable(self.table, [
            (period["id"], period["start_time"], period["end_time"])
            for period in periods
        ])

    #add availability
    def addAvailability(self):
        try:
            self.service.addAvailability(
                self.owner_id, self.car_id,
                getDate(self.start), getDate(self.end)
            )

            self.refresh()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #remove availability
    def removeAvailability(self):
        try:
            availability_id = selectedId(self.table)

            self.service.removeAvailability(
                self.owner_id, self.car_id, availability_id
            )

            self.refresh()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))


#updated dashboard
class RentalDashboard(DashboardScreen):
    #init dashboard
    def __init__(self, mediator):
        super().__init__(mediator)

        self.carService = CarService(mediator.auth.database)
        self.bookingService = BookingService(mediator.auth.database)

    #get current user id
    def userId(self):
        return self.mediator.session.getUserId()

    #setup dashboard
    def setupGUI(self):
        self.setWindowTitle("DriveShare - Dashboard")
        self.resize(1100, 650)

        layout = QVBoxLayout(self)

        #create header
        header = QHBoxLayout()
        header.addWidget(QLabel("DriveShare Dashboard"))
        header.addStretch()

        self.userLabel = QLabel("User: --")
        self.balanceLabel = QLabel("Balance: --")

        header.addWidget(self.userLabel)
        header.addWidget(self.balanceLabel)

        #create refresh button
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refreshDashboard)
        header.addWidget(refresh)

        #create logout button
        logout = QPushButton("Logout")
        logout.clicked.connect(
            lambda: self.mediator.notify(self, "logout")
        )
        header.addWidget(logout)

        layout.addLayout(header)

        #create dashboard tabs
        self.tabs = QTabWidget()

        self.tabs.addTab(self.searchTab(), "Search Cars")
        self.tabs.addTab(self.ownerTab(), "My Cars")
        self.tabs.addTab(self.bookingsTab(), "Bookings")

        self.tabs.addTab(
            self.tableTab(
                ["Car", "Desired Start", "Desired End", "Maximum Price"],
                ["Remove Watch"]
            ),
            "Watchlist"
        )

        self.tabs.addTab(self.messagesTab(), "Messages")
        self.tabs.addTab(self.notificationsTab(), "Notifications")

        layout.addWidget(self.tabs)

        self.tabs.currentChanged.connect(self.refreshDashboard)

    #set user info
    def setUser(self, email, balance):
        super().setUser(email, balance)

        self.searchTable.setRowCount(0)
        self.searchLocation.clear()
        self.searchPrice.setValue(0)

        self.searchStart.setDateTime(
            QDateTime.currentDateTime().addDays(1)
        )

        self.searchEnd.setDateTime(
            QDateTime.currentDateTime().addDays(2)
        )

        self.refreshDashboard()

    #clear user info
    def clearUser(self):
        self.userLabel.setText("User: --")
        self.balanceLabel.setText("Balance: --")

        self.searchTable.setRowCount(0)
        self.ownerTable.setRowCount(0)
        self.bookingTable.setRowCount(0)
        self.notificationTable.setRowCount(0)

        self.tabs.setCurrentIndex(0)

    #refresh dashboard tables
    def refreshDashboard(self):
        if self.userId() is None:
            return

        self.refreshCars()
        self.refreshBookings()
        self.refreshNotifications()

    #create search tab
    def searchTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form = QFormLayout()

        #create search fields
        self.searchLocation = QLineEdit()
        self.searchLocation.setPlaceholderText("City or pickup location")

        self.searchStart, self.searchEnd = dateFields()

        self.searchPrice = QSpinBox()
        self.searchPrice.setRange(0, 10000)
        self.searchPrice.setPrefix("$")
        self.searchPrice.setSpecialValueText("Any price")

        form.addRow("Location:", self.searchLocation)
        form.addRow("Start:", self.searchStart)
        form.addRow("End:", self.searchEnd)
        form.addRow("Maximum Daily Price:", self.searchPrice)

        layout.addLayout(form)

        #create search button
        actionButtons(layout, [
            ("Search", self.searchCars)
        ])

        #create search table
        self.searchTable = self.makeTable([
            "ID", "Model", "Year", "Mileage",
            "Location", "Price/Day", "Description"
        ])

        self.searchTable.setSelectionMode(QTableWidget.SingleSelection)

        layout.addWidget(self.searchTable)

        #create book and watch buttons
        actionButtons(layout, [
            ("Watch Car", None),
            ("Book Car", self.bookCar)
        ])

        return tab

    #search cars
    def searchCars(self):
        try:
            cars = self.carService.searchCars(
                self.userId(),
                self.searchLocation.text(),
                getDate(self.searchStart),
                getDate(self.searchEnd),
                self.searchPrice.value() * 100
            )

            fillTable(self.searchTable, [
                (
                    car["id"], car["model"], car["year"],
                    car["mileage"], car["location"],
                    f"${car['price'] / 100:.2f}",
                    car["description"]
                )
                for car in cars
            ])

        except ValueError as error:
            self.searchTable.setRowCount(0)
            QMessageBox.warning(self, "Error", str(error))

    #book selected car
    def bookCar(self):
        try:
            car_id = selectedId(self.searchTable)

            cost = self.bookingService.bookCar(
                self.userId(), car_id,
                getDate(self.searchStart),
                getDate(self.searchEnd)
            )

            QMessageBox.information(
                self, "Booking",
                f"Booking request sent.\nTotal: ${cost / 100:.2f}"
            )

            self.refreshDashboard()
            self.searchCars()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #create owner tab
    def ownerTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        #create car table
        self.ownerTable = self.makeTable([
            "ID", "Model", "Year", "Mileage",
            "Location", "Price/Day", "Description"
        ])

        self.ownerTable.setSelectionMode(QTableWidget.SingleSelection)

        layout.addWidget(self.ownerTable)

        #create car buttons
        actionButtons(layout, [
            ("Add Car", self.addCar),
            ("Edit Car", self.editCar),
            ("Manage Availability", self.manageAvailability)
        ])

        return tab

    #refresh owner cars
    def refreshCars(self):
        cars = self.carService.getCars(self.userId())

        fillTable(self.ownerTable, [
            (
                car["id"], car["model"], car["year"],
                car["mileage"], car["location"],
                f"${car['price'] / 100:.2f}",
                car["description"]
            )
            for car in cars
        ])

    #add car
    def addCar(self):
        dialog = CarDialog(
            self.carService, self.userId(), parent=self
        )

        if dialog.exec_() == QDialog.Accepted:
            self.refreshCars()

    #edit car
    def editCar(self):
        try:
            car_id = selectedId(self.ownerTable)

            car = self.carService.getCar(
                self.userId(), car_id
            )

            dialog = CarDialog(
                self.carService, self.userId(), car, self
            )

            if dialog.exec_() == QDialog.Accepted:
                self.refreshCars()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #manage car availability
    def manageAvailability(self):
        try:
            car_id = selectedId(self.ownerTable)

            dialog = AvailabilityDialog(
                self.carService, self.userId(), car_id, self
            )

            dialog.exec_()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #create bookings tab
    def bookingsTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        #create bookings table
        self.bookingTable = self.makeTable([
            "ID", "Car", "Role", "Other User", "Start",
            "End", "Total", "Status", "Paid"
        ])

        self.bookingTable.setSelectionMode(QTableWidget.SingleSelection)

        layout.addWidget(self.bookingTable)

        #create booking buttons
        actionButtons(layout, [
            ("Confirm Booking", lambda: self.changeBooking("confirmed")),
            ("Cancel Booking", lambda: self.changeBooking("cancelled")),
            ("Make Payment", None)
        ])

        return tab

    #refresh bookings
    def refreshBookings(self):
        bookings = self.bookingService.getBookings(self.userId())

        rows = []

        for booking in bookings:
            #get role and other user
            if booking["owner_id"] == self.userId():
                role = "Owner"
                otherUser = booking["renter_email"]

            else:
                role = "Renter"
                otherUser = booking["owner_email"]

            rows.append((
                booking["id"],
                booking["model"],
                role,
                otherUser,
                booking["start_time"],
                booking["end_time"],
                f"${booking['cost'] / 100:.2f}",
                booking["status"],
                "Yes" if booking["paid"] else "No"
            ))

        fillTable(self.bookingTable, rows)

    #change booking status
    def changeBooking(self, status):
        try:
            booking_id = selectedId(self.bookingTable)

            self.bookingService.updateBooking(
                self.userId(), booking_id, status
            )

            self.refreshDashboard()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #create notifications tab
    def notificationsTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.notificationTable = self.makeTable([
            "ID", "Date", "Notification", "Read"
        ])

        layout.addWidget(self.notificationTable)

        actionButtons(layout, [
            ("Mark as Read", None)
        ])

        return tab

    #refresh notifications
    def refreshNotifications(self):
        notifications = self.bookingService.getNotifications(
            self.userId()
        )

        fillTable(self.notificationTable, [
            (
                notification["id"],
                notification["timestamp"],
                notification["message"],
                "Yes" if notification["is_read"] else "No"
            )
            for notification in notifications
        ])