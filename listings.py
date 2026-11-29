from abc import ABC, abstractmethod
from datetime import datetime


#check dates
def checkDates(start, end):
    try:
        startDate = datetime.strptime(start, "%Y-%m-%d %H:%M")
        endDate = datetime.strptime(end, "%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError("Invalid date or time.")

    if startDate.strftime("%Y-%m-%d %H:%M") != start or endDate.strftime("%Y-%m-%d %H:%M") != end:
        raise ValueError("Invalid date format.")

    if startDate < datetime.now().replace(second=0, microsecond=0):
        raise ValueError("Start date cannot be in the past.")

    if startDate >= endDate:
        raise ValueError("End date must be after start date.")

    return startDate, endDate


#check car availability
def isAvailable(connection, car_id, start, end):
    available = connection.execute("""
        SELECT id FROM availability
        WHERE car_id = ? AND start_time <= ? AND end_time >= ?
    """, (car_id, start, end)).fetchone()

    conflict = connection.execute("""
        SELECT id FROM bookings
        WHERE car_id = ? AND status IN ('pending', 'confirmed')
        AND start_time < ? AND end_time > ?
    """, (car_id, end, start)).fetchone()

    return available is not None and conflict is None


#product
class CarListing:
    def __init__(self, owner_id):
        self.owner_id = owner_id
        self.model = ""
        self.year = 0
        self.mileage = 0
        self.location = ""
        self.price = 0
        self.description = ""


#abstract builder
class CarBuilder(ABC):
    @abstractmethod
    def buildDetails(self, model, year, mileage):
        pass

    @abstractmethod
    def buildRental(self, location, price):
        pass

    @abstractmethod
    def buildDescription(self, description):
        pass

    @abstractmethod
    def getResult(self):
        pass


#concrete builder
class ConcreteCarBuilder(CarBuilder):
    def __init__(self, owner_id):
        self.car = CarListing(owner_id)

    #build car details
    def buildDetails(self, model, year, mileage):
        if not model.strip() or year < 1900 or mileage < 0:
            raise ValueError("Enter valid car details.")

        self.car.model = model.strip()
        self.car.year = year
        self.car.mileage = mileage

    #build rental details
    def buildRental(self, location, price):
        if not location.strip() or price <= 0:
            raise ValueError("Enter a location and valid price.")

        self.car.location = location.strip()
        self.car.price = price

    #build optional description
    def buildDescription(self, description):
        self.car.description = description.strip()

    #get car
    def getResult(self):
        return self.car


#director
class CarDirector:
    def constructCar(self, builder, model, year, mileage, location, price, description=""):
        builder.buildDetails(model, year, mileage)
        builder.buildRental(location, price)
        builder.buildDescription(description)

        return builder.getResult()


#car listing service
class CarService:
    def __init__(self, database, subject=None):
        self.database = database
        self.director = CarDirector()
        self.subject = subject

    #get watch states
    def getWatchStates(self, connection, car_id):
        if self.subject is not None:
            return self.subject.snapshot(connection, car_id)

        return {}

    #notify watchers
    def notifyWatchers(self, connection, car_id, previous):
        if self.subject is not None:
            self.subject.notify(connection, car_id, previous)

    #create car with builder
    def createCar(self, owner_id, model, year, mileage, location, price, start, end, description=""):
        checkDates(start, end)

        builder = ConcreteCarBuilder(owner_id)

        car = self.director.constructCar(
            builder, model, year, mileage, location, price, description
        )

        with self.database.connect() as connection:
            cursor = connection.execute("""
                INSERT INTO cars (owner_id, model, year, mileage, location, price, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (car.owner_id, car.model, car.year, car.mileage,
                  car.location, car.price, car.description))

            car_id = cursor.lastrowid

            #add availability
            connection.execute("""
                INSERT INTO availability (car_id, start_time, end_time)
                VALUES (?, ?, ?)
            """, (car_id, start, end))

            return car_id

    #get owner car
    def getCar(self, owner_id, car_id):
        with self.database.connect() as connection:
            car = connection.execute("""
                SELECT * FROM cars WHERE id = ? AND owner_id = ?
            """, (car_id, owner_id)).fetchone()

            if car is None:
                raise ValueError("Car not found.")

            return car

    #get owner cars
    def getCars(self, owner_id):
        with self.database.connect() as connection:
            return connection.execute("""
                SELECT * FROM cars WHERE owner_id = ? ORDER BY id
            """, (owner_id,)).fetchall()

    #update car
    def updateCar(self, owner_id, car_id, model, year, mileage, location, price, description=""):
        builder = ConcreteCarBuilder(owner_id)

        car = self.director.constructCar(
            builder, model, year, mileage, location, price, description
        )

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            #get old watch states
            previous = self.getWatchStates(connection, car_id)

            cursor = connection.execute("""
                UPDATE cars SET model = ?, year = ?, mileage = ?,
                location = ?, price = ?, description = ?
                WHERE id = ? AND owner_id = ?
            """, (car.model, car.year, car.mileage, car.location,
                  car.price, car.description, car_id, owner_id))

            if cursor.rowcount == 0:
                raise ValueError("Car not found.")

            #notify watchers
            self.notifyWatchers(connection, car_id, previous)

    #get availability
    def getAvailability(self, owner_id, car_id):
        self.getCar(owner_id, car_id)

        with self.database.connect() as connection:
            return connection.execute("""
                SELECT * FROM availability
                WHERE car_id = ? ORDER BY start_time
            """, (car_id,)).fetchall()

    #add availability
    def addAvailability(self, owner_id, car_id, start, end):
        self.getCar(owner_id, car_id)
        checkDates(start, end)

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            #get old watch states
            previous = self.getWatchStates(connection, car_id)

            connection.execute("""
                INSERT INTO availability (car_id, start_time, end_time)
                VALUES (?, ?, ?)
            """, (car_id, start, end))

            #notify watchers
            self.notifyWatchers(connection, car_id, previous)

    #remove availability
    def removeAvailability(self, owner_id, car_id, availability_id):
        self.getCar(owner_id, car_id)

        with self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            period = connection.execute("""
                SELECT id FROM availability
                WHERE id = ? AND car_id = ?
            """, (availability_id, car_id)).fetchone()

            if period is None:
                raise ValueError("Availability not found.")

            #check existing bookings
            conflict = connection.execute("""
                SELECT b.id FROM bookings b
                WHERE b.car_id = ?
                AND b.status IN ('pending', 'confirmed')
                AND NOT EXISTS (
                    SELECT 1 FROM availability a
                    WHERE a.car_id = b.car_id AND a.id != ?
                    AND a.start_time <= b.start_time
                    AND a.end_time >= b.end_time
                )
            """, (car_id, availability_id)).fetchone()

            if conflict is not None:
                raise ValueError("Availability is needed for an existing booking.")

            #get old watch states
            previous = self.getWatchStates(connection, car_id)

            connection.execute(
                "DELETE FROM availability WHERE id = ?",
                (availability_id,)
            )

            #notify watchers
            self.notifyWatchers(connection, car_id, previous)

    #search cars
    def searchCars(self, renter_id, location, start, end,
                   max_price=0, include_unavailable=False):
        checkDates(start, end)

        with self.database.connect() as connection:
            cars = connection.execute("""
                SELECT * FROM cars WHERE owner_id != ?
                AND instr(lower(location), lower(?)) > 0
                AND (? = 0 OR price <= ?)
                ORDER BY price
            """, (renter_id, location.strip(), max_price, max_price)).fetchall()

            results = []

            #check each car
            for car in cars:
                available = isAvailable(
                    connection, car["id"], start, end
                )

                if available or include_unavailable:
                    result = dict(car)
                    result["available"] = available
                    results.append(result)

            return results