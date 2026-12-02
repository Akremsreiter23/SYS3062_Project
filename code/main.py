import time
import random

from security import security
from passenger import passenger
from precheck import precheck
from servicedesk import servicedesk
from airplane import airplane

START_TIME = 420 * 60
STEP = 30
REAL_SECOND_PER_MINUTE = 1
TOTAL_PASSENGERS = 180

ARRIVAL_RATE = 1 / 75   # Poisson arrivals: 1 person per minute (per second)
PRECHECK_CHANCE = 0.2   # 20% of passengers are precheck, 80% general

BOARDING_START = 10 * 3600            # groups start being called at 10:00
BOARDING_CUTOFF = 10 * 3600 + 30 * 60 # 10:20 - anyone not at the gate yet is denied
NUM_GROUPS = 8

SUMMARY_INTERVAL = 10 * 60   # print a summary every 10 minutes


def clock(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return "{h:02d}:{m:02d}:{s:02d}".format(h=int(h), m=int(m), s=int(s))


def fill_lane(waiting, lane):
    while waiting and lane.has_room():
        lane.add_passenger(waiting.pop(0))


def main():
    random.seed(0)
    simulate()


def simulate():
    pre_waiting = []
    sec_waiting = []
    sec = security()
    pre = precheck()
    desk = servicedesk()
    plane = airplane()
    gate_area = []        # cleared security, waiting for their group to be called
    denied = []           # reached the airport but didn't make it to the gate by the cutoff
    current_group = -1    # highest group called so far (-1 = boarding not started)
    sim_time = START_TIME
    created = 0
    gate_closed = False

    def summary(title):
        not_arrived = TOTAL_PASSENGERS - created if not gate_closed else 0
        never_arrived = TOTAL_PASSENGERS - created if gate_closed else 0
        in_aisle = sum(p is not None for p in plane.aisle)
        print(f"\n===== {title} [{clock(sim_time)}] =====")
        print(f"  Not yet arrived:        {not_arrived}")
        print(f"  Precheck  - waiting:    {len(pre_waiting):3d}   in lane: {len(pre.queue)}")
        print(f"  Security  - waiting:    {len(sec_waiting):3d}   in lane: {len(sec.queue)}")
        print(f"  Gate area (not called): {len(gate_area)}")
        print(f"  Service desk line:      {len(desk.queue)}   (S2 {'on' if desk.s2_on else 'off'})")
        print(f"  Jet bridge:             {len(plane.jet_bridge)}")
        print(f"  In aisle:               {in_aisle}")
        print(f"  Seated:                 {len(plane.seated)}")
        print(f"  Groups called:          {current_group + 1}/{NUM_GROUPS}")
        if gate_closed:
            print(f"  Denied boarding:        {len(denied) + never_arrived}"
                  f"  ({len(denied)} still in line at {clock(BOARDING_CUTOFF)}, {never_arrived} hadn't arrived)")

    # First arrival time
    next_arrival = START_TIME + random.expovariate(ARRIVAL_RATE)

    while ((not gate_closed and created < TOTAL_PASSENGERS) or pre_waiting or sec_waiting
           or sec.queue or pre.queue or gate_area or desk.queue or not plane.is_empty()):

        # Arrivals: anyone whose arrival time has passed joins their line
        while not gate_closed and created < TOTAL_PASSENGERS and next_arrival <= sim_time:
            created += 1
            is_precheck = random.random() < PRECHECK_CHANCE
            p = passenger(created, is_precheck, next_arrival)
            (pre_waiting if is_precheck else sec_waiting).append(p)
            next_arrival += random.expovariate(ARRIVAL_RATE)

        # Move into lanes if there's room
        fill_lane(pre_waiting, pre)
        fill_lane(sec_waiting, sec)

        # Precheck: one passenger every 30s (every step)
        done = pre.process_passenger()
        if done:
            gate_area.append(done)

        # Security: one passenger every 60s
        if sim_time % 60 == 0:
            done = sec.process_passenger()
            if done:
                gate_area.append(done)

        # Boarding: call the next group once the service desk line is empty
        if sim_time >= BOARDING_START and current_group < NUM_GROUPS - 1 and not desk.queue:
            current_group += 1

        # Anyone in the gate area whose group has been called lines up at the desk
        called = [p for p in gate_area if p.group_number <= current_group]
        for p in called:
            gate_area.remove(p)
            desk.add_passenger(p)

        # Service desk: S1 always, S2 when 15+ in line, 15s per passenger each
        for p, attendant in desk.process(STEP):
            plane.add_passenger(p)

        # Airplane: aisle moves every 5s, so run 6 ticks per 30s step
        for _ in range(STEP // airplane.MOVE_TIME):
            plane.tick()

        time.sleep(STEP / 60 * REAL_SECOND_PER_MINUTE)
        sim_time += STEP

        # Boarding cutoff: anyone not in the gate area / desk line / plane is denied
        if not gate_closed and sim_time >= BOARDING_CUTOFF:
            gate_closed = True
            for line in (pre_waiting, sec_waiting, pre.queue, sec.queue):
                denied.extend(line)
                line.clear()

        if sim_time % SUMMARY_INTERVAL == 0:
            summary("Status")

    summary("Final")


if __name__ == "__main__":
    main()
