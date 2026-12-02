#This is the service desk (gate) object for the project.
#S1 is always on. S2 turns on when 15+ people are in line.
#Both attendants take 0.25 minutes (15 seconds) per passenger.

class servicedesk:
    SERVICE_TIME = 15     # seconds per passenger, for both S1 and S2
    S2_THRESHOLD = 15     # S2 works while at least this many people are in line

    def __init__(self):
        self.queue = []
        self.processed_passengers = 0
        self.s2_on = False

    def add_passenger(self, passenger):
        self.queue.append(passenger)

    def process(self, step):
        """Serve passengers for `step` seconds.
        Returns a list of (passenger, attendant_name) that finished."""
        self.s2_on = len(self.queue) >= self.S2_THRESHOLD
        attendants = ["S1", "S2"] if self.s2_on else ["S1"]

        served = []
        for _ in range(step // self.SERVICE_TIME):   # 30s step -> 2 passengers per attendant
            for name in attendants:
                if self.queue:
                    served.append((self.queue.pop(0), name))
        self.processed_passengers += len(served)
        return served
