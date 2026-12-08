#This is the airplane object for the project.
#The aisle is a queue of 45 slots (one per row, 4 seats per row = 180 seats).
#Every 5 seconds, each passenger moves forward one row if the slot ahead is empty.
#When a passenger reaches their row, they take 15 seconds to sit down and block the aisle meanwhile.
#Nobody can pass anyone else in the aisle.

class airplane:
    NUM_ROWS = 45
    SEATS_PER_ROW = 4
    MOVE_TIME = 5      # seconds per aisle move
    SIT_TIME = 15      # seconds to sit down once at their row

    def __init__(self):
        self.aisle = [None] * self.NUM_ROWS   # aisle[i] = passenger standing at row i+1, or None
        self.jet_bridge = []                  # passengers from the service desk waiting to enter the aisle
        self.seated = []

    def row_of(self, passenger):
        """Aisle index (0-based) of the passenger's row."""
        return (passenger.seat_row - 1) // self.SEATS_PER_ROW

    def add_passenger(self, passenger):
        self.jet_bridge.append(passenger)

    def is_empty(self):
        return not self.jet_bridge and all(p is None for p in self.aisle)

    def tick(self):
        """Advance the plane by one 5-second move.
        Returns a list of (event, passenger) tuples."""
        events = []

        # Go from the front of the plane to the back so people can only move into
        # slots that are already empty -- nobody ever passes anyone.
        for i in range(self.NUM_ROWS - 1, -1, -1):
            p = self.aisle[i]
            if p is None:
                continue

            if i == self.row_of(p):
                # At their row: sitting down blocks the aisle for SIT_TIME
                if not hasattr(p, "sit_remaining"):
                    p.sit_remaining = self.SIT_TIME
                    events.append(("sitting", p))
                p.sit_remaining -= self.MOVE_TIME
                if p.sit_remaining <= 0:
                    self.aisle[i] = None
                    self.seated.append(p)
                    events.append(("seated", p))
            elif self.aisle[i + 1] is None:
                # Not at their row yet: step forward only if the slot ahead is free
                self.aisle[i + 1] = p
                self.aisle[i] = None

        # Next person on the jet bridge steps into the aisle if row 1 is free
        if self.jet_bridge and self.aisle[0] is None:
            p = self.jet_bridge.pop(0)
            self.aisle[0] = p
            events.append(("entered", p))

        return events
