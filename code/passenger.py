import random

possible_seat_rows = [i for i in range(1,181)]
group_sizes = [10,10,10,30,30,30,30,30]


def reset_pools():
    """Refill the seat and group pools so a new trial starts fresh."""
    possible_seat_rows[:] = range(1, 181)
    group_sizes[:] = [10, 10, 10, 30, 30, 30, 30, 30]


class passenger:
    def __init__(self, index, is_precheck, arrival_time):
        self.index = index
        self.precheck = is_precheck
        self.arrival_time = arrival_time
        self.seat_row = self.generate_seat_row()
        self.group_number = self.generate_group_number()

    def generate_seat_row(self):
        random_row = random.choice(possible_seat_rows)
        possible_seat_rows.remove(random_row)
        return random_row

    def generate_group_number(self):
        random_group = random.randint(0, len(group_sizes)-1)
        while group_sizes[random_group] <= 0:
            random_group = random.randint(0, len(group_sizes)-1)
        group_sizes[random_group] -= 1
        return random_group
