#This is the general security object for the project.
#It has a queue of 10 passengers at a time and takes 2 minutes to process each passenger.

class security:
    MAX_QUEUE_SIZE = 10
    def __init__(self):
        self.queue = []
        self.processed_passengers = 0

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