from PyQt5.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QTableWidget,
    QMessageBox, QInputDialog
)

from dashboard import RentalDashboard, fillTable, selectedId, actionButtons
from history import HistoryService


#final dashboard
class FinalDashboard(RentalDashboard):
    #init dashboard
    def __init__(self, mediator):
        super().__init__(mediator)

        self.historyService = HistoryService(
            mediator.auth.database
        )

        #add tabs
        self.tabs.addTab(self.historyTab(), "Rental History")
        self.tabs.addTab(self.reviewsTab(), "Reviews")

        #clear old search results
        self.searchLocation.textChanged.connect(self.clearSearch)
        self.searchStart.dateTimeChanged.connect(self.clearSearch)
        self.searchEnd.dateTimeChanged.connect(self.clearSearch)
        self.searchPrice.valueChanged.connect(self.clearSearch)
        self.includeUnavailable.toggled.connect(self.clearSearch)

    #clear search results
    def clearSearch(self):
        self.searchTable.setRowCount(0)

    #refresh dashboard
    def refreshDashboard(self):
        if self.userId() is None:
            return

        #update ended rentals
        self.historyService.refreshEndedBookings()

        super().refreshDashboard()

        self.refreshHistory()
        self.refreshReviews()

    #clear user info
    def clearUser(self):
        super().clearUser()

        self.historyTable.setRowCount(0)
        self.reviewTable.setRowCount(0)
        self.ratingLabel.setText("Average Rating: --")

    #change booking status
    def changeBooking(self, status):
        self.historyService.refreshEndedBookings()
        super().changeBooking(status)

        self.refreshDashboard()

    #create history tab
    def historyTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        #create history table
        self.historyTable = self.makeTable([
            "ID", "Car", "Role", "Other User",
            "Start", "End", "Total", "Status", "Reviewed"
        ])

        self.historyTable.setSelectionMode(
            QTableWidget.SingleSelection
        )

        layout.addWidget(self.historyTable)

        #create review button
        actionButtons(layout, [
            ("Leave Review", self.leaveReview)
        ])

        return tab

    #refresh rental history
    def refreshHistory(self):
        bookings = self.historyService.getHistory(self.userId())

        rows = []

        for booking in bookings:
            #get user role
            if booking["owner_id"] == self.userId():
                role = "Owner"
                otherUser = booking["renter_email"]

            else:
                role = "Renter"
                otherUser = booking["owner_email"]

            #check review
            if booking["status"] == "cancelled":
                reviewed = "N/A"

            elif booking["review_id"] is not None:
                reviewed = "Yes"

            else:
                reviewed = "No"

            rows.append((
                booking["id"],
                booking["model"],
                role,
                otherUser,
                booking["start_time"],
                booking["end_time"],
                f"${booking['cost'] / 100:.2f}",
                booking["status"],
                reviewed
            ))

        fillTable(self.historyTable, rows)

    #leave review
    def leaveReview(self):
        try:
            booking_id = selectedId(self.historyTable)

            #get booking
            bookings = self.historyService.getHistory(self.userId())

            booking = next(
                (b for b in bookings if b["id"] == booking_id),
                None
            )

            if booking is None:
                raise ValueError("Booking not found.")

            if booking["status"] != "completed":
                raise ValueError("Only completed rentals can be reviewed.")

            if booking["review_id"] is not None:
                raise ValueError("You have already reviewed this rental.")

            #get rating
            rating, accepted = QInputDialog.getInt(
                self, "Rating", "Enter a rating from 1 to 5:",
                5, 1, 5
            )

            if not accepted:
                return

            #get comment
            comment, accepted = QInputDialog.getMultiLineText(
                self, "Review", "Enter your review (optional):"
            )

            if not accepted:
                return

            #save review
            self.historyService.addReview(
                self.userId(), booking_id, rating, comment
            )

            QMessageBox.information(
                self, "Review", "Review submitted."
            )

            self.refreshDashboard()

        except ValueError as error:
            QMessageBox.warning(self, "Error", str(error))

    #create reviews tab
    def reviewsTab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        #create rating label
        self.ratingLabel = QLabel("Average Rating: --")
        layout.addWidget(self.ratingLabel)

        #create reviews table
        self.reviewTable = self.makeTable([
            "Booking", "Car", "Reviewer", "Reviewed User",
            "Rating", "Comment", "Date"
        ])

        self.reviewTable.setSelectionMode(
            QTableWidget.SingleSelection
        )

        layout.addWidget(self.reviewTable)

        #create read button
        actionButtons(layout, [
            ("Read Review", self.readReview)
        ])

        return tab

    #refresh reviews
    def refreshReviews(self):
        reviews = self.historyService.getReviews(self.userId())

        fillTable(self.reviewTable, [
            (
                review["booking_id"],
                review["model"],
                review["reviewer_email"],
                review["reviewee_email"],
                f"{review['rating']}/5",
                review["comment"],
                review["timestamp"]
            )
            for review in reviews
        ])

        #get average rating
        average, total = self.historyService.getAverageRating(
            self.userId()
        )

        if total == 0:
            self.ratingLabel.setText("Average Rating: No reviews")

        else:
            self.ratingLabel.setText(
                f"Average Rating: {average:.1f}/5 ({total} reviews)"
            )

    #read review
    def readReview(self):
        rows = self.reviewTable.selectionModel().selectedRows()

        if not rows:
            QMessageBox.warning(self, "Error", "Select a review first.")
            return

        row = rows[0].row()

        rating = self.reviewTable.item(row, 4).text()
        comment = self.reviewTable.item(row, 5).text()

        dialog = QMessageBox(self)
        dialog.setWindowTitle("Review")
        dialog.setTextFormat(0)
        dialog.setText(f"Rating: {rating}\n\n{comment}")
        dialog.exec_()