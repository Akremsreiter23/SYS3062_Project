#This is the general security object for the project.
#It has a queue of 10 passengers at a time. Screening times are random (lognormal,
#mean 2 minutes) and are drawn by main.py and passed to serve().

class security:
    MAX_QUEUE_SIZE = 10
    def __init__(self):
        self.queue = []
        self.processed_passengers = 0
        self.free_at = 0             # time the lane finished its last passenger
        self.current_finish = None   # finish time of the person being screened, if any

    def has_room(self):
        return len(self.queue) < self.MAX_QUEUE_SIZE
    
    def add_passenger(self, passenger):
        if len(self.queue) < 10:
            self.queue.append(passenger)
            return True
        return False

    def process_passenger(self):
        if self.queue:
            passenger = self.queue.pop(0)
            self.processed_passengers += 1
            return passenger
        return None

    def serve(self, now, step, draw_time):
        """Screen passengers continuously from `now` until `now + step` seconds.
        The person at the front is being screened; draw_time() gives their
        screening time in seconds. Several people can finish in one step if
        their screenings are short. Returns the passengers who finished."""
        done = []
        end = now + step
        if not self.queue:
            self.current_finish = None
        while self.queue:
            if self.current_finish is None:
                start = max(self.free_at, now)      # lane is free from this moment
                if start >= end:
                    break
                self.current_finish = start + draw_time()
            if self.current_finish > end:
                break                               # still being screened at end of step
            self.free_at = self.current_finish
            self.current_finish = None
            done.append(self.queue.pop(0))
            self.processed_passengers += 1
        return done
