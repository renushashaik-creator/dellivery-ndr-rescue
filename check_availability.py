"""Check the public pilot once per scheduled run through the evaluation period."""
import datetime as dt
import time

from verify_deployment import verify

ORIGIN = "https://dellivery-ndr-rescue-1trh.onrender.com"
END_DATE = dt.date(2027, 1, 31)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def main():
    if dt.datetime.now(IST).date() > END_DATE:
        print("Evaluation period ended; skipping availability check.")
        return
    for attempt in range(3):
        try:
            verify(ORIGIN)
            print("Public pilot is available.")
            return
        except (OSError, ValueError, RuntimeError):
            if attempt == 2:
                raise RuntimeError("Public pilot did not respond after three attempts") from None
            time.sleep(15)


if __name__ == "__main__":
    main()
