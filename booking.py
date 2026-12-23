
import logging
from threading import Lock
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, NaiveDatetime

# 1. LOGGING AND APP SETUP

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(message)s"
)

logger = logging.getLogger(__name__)
app = FastAPI(title="Meeting Room Booking")


# 2. MODELS

class BookingRequest(BaseModel):
    employee_id: int = Field(gt=0)
    room_id: int = Field(gt=0)
    start_time: NaiveDatetime
    end_time: NaiveDatetime


class Booking(BookingRequest):
    booking_id: int


# 3. REPOSITORY / STORAGE

class BookingRepository:

    def __init__(self):
        self.rooms = {1, 2}
        self.bookings = {}

    def get_for_room(self, room_id):
        return [
            b for b in self.bookings.values()
            if b.room_id == room_id
        ]

    def save(self, request):
        booking = Booking(
            booking_id=len(self.bookings) + 1,
            **request.model_dump()
        )

        self.bookings[booking.booking_id] = booking
        return booking


repo = BookingRepository()
lock = Lock()


# 4. ERROR HANDLER

def reject(code, message):
    logger.warning(message)
    raise HTTPException(
        status_code=code,
        detail=message
    )


# 5. SERVICE / BUSINESS LOGIC

def book_room(request):

    with lock:

        if request.room_id not in repo.rooms:
            reject(404, "Room not found")

        if request.start_time >= request.end_time:
            reject(400, "Start time must precede end time")

        for booking in repo.get_for_room(request.room_id):

            if (
                request.start_time < booking.end_time
                and request.end_time > booking.start_time
            ):
                reject(409, "Room already booked for this time")

        result = repo.save(request)

        logger.info(
            "Booking %s created for room %s",
            result.booking_id,
            result.room_id
        )

        return result


def list_bookings(room_id):

    with lock:

        if room_id not in repo.rooms:
            reject(404, "Room not found")

        logger.info(
            "Retrieving bookings for room %s",
            room_id
        )

        return sorted(
            repo.get_for_room(room_id),
            key=lambda b: b.start_time
        )


# 6. API ENDPOINTS

@app.post("/bookings", status_code=201)
def create_booking(request: BookingRequest):
    return book_room(request)


@app.get("/bookings/{room_id}")
def get_bookings(room_id: int):
    return list_bookings(room_id)
